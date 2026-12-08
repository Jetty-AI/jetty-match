"""Local SQLite store: audit log, AI scores, human decisions, outcomes and group data.

Human in the loop: the engine only writes scores. Decisions (advance, reject, hold) are
recorded with the name of the person who made them. Rows are never deleted; a changed
decision is a new row, and the latest one counts.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import sqlite3
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, List, Optional

from .locking import synchronized

DECISIONS = {"advance", "reject", "hold"}
# Fixed reason codes, so decisions can be counted and compared. Free text stays in `reason`.
REASON_CODES = {
    "advance": {"strong_skills_fit", "relevant_experience", "level_fit", "referral", "other"},
    "reject": {"missing_required_skill", "not_enough_experience", "level_mismatch", "field_mismatch",
               "location_or_authorization", "role_filled", "withdrew", "other"},
    "hold": {"needs_more_info", "pending_other_candidates", "other"},
}
OUTCOMES = {"screened", "interviewed", "offered", "hired", "declined", "withdrew"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL);
CREATE TABLE IF NOT EXISTS outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
CREATE TABLE IF NOT EXISTS resume_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  level TEXT, work_field TEXT);
CREATE TABLE IF NOT EXISTS resume_roles (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  title TEXT NOT NULL, employer TEXT, start_month TEXT, end_month TEXT, quote TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS resume_skills (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, shown TEXT NOT NULL CHECK (shown IN ('used', 'claimed', 'listed')), quote TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT);
CREATE TABLE IF NOT EXISTS job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS write_backs (ats TEXT NOT NULL, application_id TEXT NOT NULL, note_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('sending', 'sent', 'failed')), ts REAL NOT NULL,
  PRIMARY KEY (ats, application_id, note_sha256));
CREATE TABLE IF NOT EXISTS sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
"""


def _version_1(db: sqlite3.Connection) -> None:
    """Bring a new database, or any database made before versions existed, to version 1."""
    for statement in SCHEMA.split(";"):
        db.execute(statement)
    for table, col, typ in (("audit_log", "prev_hash", "TEXT"), ("audit_log", "hash", "TEXT"),
                            ("resume_roles", "title_id", "TEXT"), ("resume_skills", "last_used", "TEXT"),
                            ("resume_facts", "software", "INTEGER"), ("job_facts", "title_id", "TEXT"),
                            ("job_facts", "software", "INTEGER"), ("decisions", "reason_code", "TEXT")):
        if col not in {r[1] for r in db.execute(f"PRAGMA table_info({table})")}:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")


def _version_2(db: sqlite3.Connection) -> None:
    """Keep the points behind each score, and which score a person saw when deciding."""
    db.execute("CREATE TABLE score_parts (id INTEGER PRIMARY KEY, score_id INTEGER NOT NULL REFERENCES scores(id), "
               "part TEXT NOT NULL, points REAL NOT NULL)")
    db.execute("CREATE INDEX score_parts_by_score ON score_parts (score_id)")
    db.execute("ALTER TABLE scores ADD COLUMN parser TEXT")
    db.execute("ALTER TABLE decisions ADD COLUMN score_id INTEGER REFERENCES scores(id)")
    db.execute("UPDATE decisions SET score_id = (SELECT MAX(s.id) FROM scores s WHERE s.job_id = decisions.job_id AND "
               "s.application_id = decisions.application_id AND s.ts <= decisions.ts AND s.score = decisions.ai_score)")


def _version_3(db: sqlite3.Connection) -> None:
    """Find a saved reading quickly when thousands of resumes are loaded at start."""
    db.execute("CREATE INDEX extraction_runs_by_doc ON extraction_runs (doc_sha256)")
    for table in ("resume_roles", "resume_skills", "job_requirements", "fact_labels"):
        db.execute(f"CREATE INDEX {table}_by_run ON {table} (run_id)")


# Upgrade steps in order: step 1 makes version 1, and so on. Steps only add or backfill. Never edit a step that has
# been committed (SCHEMA is part of step 1): add the next one. The database stores its version in user_version.
MIGRATIONS: List[Callable[[sqlite3.Connection], None]] = [_version_1, _version_2, _version_3]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _private_file(path: str) -> None:
    """Create the file readable only by this user, if it does not exist yet. Existing files keep their permissions."""
    os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))


def csv_safe(row: Dict[str, Any]) -> Dict[str, Any]:
    """Text that a spreadsheet would run as a formula gets a leading apostrophe, so it is shown as text."""
    return {k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v for k, v in row.items()}


SMALL_GROUP = 30  # below this, one or two decisions move the rate a lot


def rate_range(selected: int, total: int) -> Dict[str, Any]:
    """A selection rate with its 95% range (Wilson), and a warning when the group is small."""
    if not total:
        return {"selection_rate": 0.0, "rate_low": None, "rate_high": None, "small_group": True}
    z, p = 1.959964, selected / total
    mid = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return {"selection_rate": round(p, 3), "rate_low": round(max(0.0, mid - half), 3), "rate_high": round(min(1.0, mid + half), 3),
            "small_group": total < SMALL_GROUP}


def _signed_in(name: str) -> str:
    from .auth import current_user

    u = current_user.get()
    return u["name"] if u else name


@synchronized
class Store:
    def __init__(self, path: Optional[str] = None) -> None:
        self.lock = threading.RLock()
        self.path = path or os.environ.get("JETTY_MATCH_DB", "jetty_match.db")
        _private_file(self.path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._migrate()

    def _version(self) -> int:
        return int(self.db.execute("PRAGMA user_version").fetchone()[0])

    def _migrate(self) -> None:
        """Run the missing upgrade steps together: either all of them are saved or the database is left as it was."""
        if self._version() >= len(MIGRATIONS):
            return
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")  # another process may be upgrading, so read the version again
            for n in range(self._version(), len(MIGRATIONS)):
                MIGRATIONS[n](self.db)
                self.db.execute(f"PRAGMA user_version = {n + 1}")

    def _rows(self, sql: str, args: Any=()) -> List[Dict[str, Any]]:
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    # ---- audit ----
    @staticmethod
    def _hash(prev: str, ts: float, actor: str, action: str, detail: str) -> str:
        return hashlib.sha256("|".join([prev, repr(ts), actor, action, detail]).encode()).hexdigest()

    def audit(self, actor: str, action: str, detail: Dict[str, Any]) -> None:
        """Append one row, chained to the previous row's hash so any later edit is detectable.
        With access tokens on, the signed-in person is the actor, whatever name was passed."""
        actor = _signed_in(actor)
        if not self.db.in_transaction:  # hold the write lock, so another process cannot fork the chain
            self.db.execute("BEGIN IMMEDIATE")
        last = self.db.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        prev = (last["hash"] if last and last["hash"] else "") or ""
        ts, d = time.time(), json.dumps(detail, sort_keys=True)
        new_hash = self._hash(prev, ts, actor, action, d)
        self.db.execute("INSERT INTO audit_log (ts, actor, action, detail, prev_hash, hash) VALUES (?,?,?,?,?,?)",
                        (ts, actor, action, d, prev, new_hash))
        self.db.execute("INSERT INTO audit_anchor (id, rows, head) VALUES (1, (SELECT COUNT(*) FROM audit_log), ?) "
                        "ON CONFLICT(id) DO UPDATE SET rows=excluded.rows, head=excluded.head", (new_hash,))
        self.db.commit()

    def audit_log(self, limit: int = 500, since: Optional[float] = None, until: Optional[float] = None) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM audit_log WHERE 1=1"
        args: List[Any] = []
        if since is not None:
            sql, args = sql + " AND ts >= ?", args + [since]
        if until is not None:
            sql, args = sql + " AND ts < ?", args + [until]
        return self._rows(sql + " ORDER BY id DESC LIMIT ?", args + [limit])

    def verify_audit(self) -> Dict[str, Any]:
        """Recompute the chain. Rows written before chaining existed are counted, not judged."""
        prev, checked, unchained = "", 0, 0
        for r in self.db.execute("SELECT * FROM audit_log ORDER BY id").fetchall():
            if not r["hash"]:
                unchained += 1
                continue
            if r["prev_hash"] != prev or r["hash"] != self._hash(prev, r["ts"], r["actor"], r["action"], r["detail"]):
                return {"ok": False, "first_bad_id": r["id"], "checked": checked, "unchained": unchained}
            prev, checked = r["hash"], checked + 1
        anchor = self.db.execute("SELECT rows, head FROM audit_anchor WHERE id=1").fetchone()
        if anchor and (anchor["rows"] != checked + unchained or anchor["head"] != prev):
            return {"ok": False, "reason": "newest entries missing or replaced", "expected_rows": anchor["rows"],
                    "checked": checked, "unchained": unchained}
        return {"ok": True, "checked": checked, "unchained": unchained}

    # ---- candidate pool ----
    def save_candidate(self, cid: str, name: str, text: str, source: str) -> None:
        """Insert or refresh a candidate. Re-adding an archived one brings it back; changed text keeps the old version."""
        old = self.db.execute("SELECT name, text, source FROM candidates WHERE id=?", (cid,)).fetchone()
        if old and old["text"] != text:
            self.db.execute("INSERT INTO candidate_versions (ts, candidate_id, name, text, source) VALUES (?,?,?,?,?)",
                            (time.time(), cid, old["name"], old["text"], old["source"]))
        if not old or old["text"] != text or old["name"] != name:
            self.audit("system", "candidate_saved", {"application_id": cid, "old_text_sha256": _sha(old["text"]) if old else None,
                                                     "new_text_sha256": _sha(text), "source": source})
        self.db.execute("INSERT INTO candidates (id, ts, name, text, source, archived) VALUES (?,?,?,?,?,0) "
                        "ON CONFLICT(id) DO UPDATE SET ts=excluded.ts, name=excluded.name, text=excluded.text, "
                        "source=excluded.source, archived=0", (cid, time.time(), name, text, source))
        self.db.commit()

    def get_candidate(self, cid: str) -> Optional[Dict[str, Any]]:
        r = self.db.execute("SELECT id, name, text, source FROM candidates WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None

    def active_candidates(self) -> List[Dict[str, Any]]:
        return self._rows("SELECT id, name, text, source FROM candidates WHERE archived=0 ORDER BY ts")

    def archive_candidates(self, actor: str) -> int:
        """Take everyone out of the active pool. Rows are kept, not deleted."""
        n = self.db.execute("UPDATE candidates SET archived=1 WHERE archived=0").rowcount
        self.db.commit()
        self.audit(actor, "pool_archived", {"candidates": n})
        return n

    def person_data(self, application_id: str) -> Dict[str, Any]:
        """Everything stored about one person, for a data access request."""
        def q(table: str) -> List[Dict[str, Any]]:
            key = "id" if table == "candidates" else "application_id"
            return self._rows(f"SELECT * FROM {table} WHERE {key}=? ORDER BY ts", (application_id,))
        out = {t: q(t) for t in ("candidates", "scores", "decisions", "outcomes", "groups")}
        out["score_parts"] = self._rows("SELECT p.* FROM score_parts p JOIN scores s ON s.id = p.score_id "
                                        "WHERE s.application_id=? ORDER BY p.id", (application_id,))
        out["candidate_versions"] = self._rows("SELECT * FROM candidate_versions WHERE candidate_id=? ORDER BY id",
                                               (application_id,))
        texts = [r["text"] for r in out["candidates"] + out["candidate_versions"]]
        out["model_readings"] = [self._facts("resume", f) for sha in sorted({_sha(t) for t in texts}) for f in self._rows(
            "SELECT f.* FROM extraction_runs r JOIN resume_facts f ON f.run_id = r.id WHERE r.doc_sha256=? ORDER BY r.id", (sha,))]
        out["audit_log"] = [r for r in self._rows("SELECT * FROM audit_log ORDER BY id")
                            if f'"application_id": "{application_id}"' in r["detail"]]
        return out

    def archive_person(self, application_id: str, actor: str, reason: str) -> Dict[str, Any]:
        """Remove one person from active use on request. Rows are archived, not deleted, and the request is logged.

        Deleting for good (for example under a legal erasure request) is a separate, owner-approved step.
        """
        n = self.db.execute("UPDATE candidates SET archived=1 WHERE id=?", (application_id,)).rowcount
        self.db.commit()
        self.audit(actor, "person_archived", {"application_id": application_id, "reason": reason})
        return {"application_id": application_id, "archived": n}

    def apply_retention(self, days: float, actor: str) -> int:
        """Archive candidates not refreshed in `days` days. Archived, never deleted; logged."""
        cutoff = time.time() - days * 86400
        n = self.db.execute("UPDATE candidates SET archived=1 WHERE archived=0 AND ts < ?", (cutoff,)).rowcount
        self.db.commit()
        self.audit(actor, "retention_applied", {"days": days, "archived": n})
        return n

    def save_job(self, job_id: str, title: str, text: str, source: str) -> None:
        self.db.execute("INSERT INTO jobs (id, ts, title, text, source) VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE "
                        "SET ts=excluded.ts, title=excluded.title, text=excluded.text", (job_id, time.time(), title, text, source))
        self.db.commit()

    def export_eval_kit(self, out_dir: str, min_jobs_people: int = 5) -> Dict[str, Any]:
        """Write a labeled set from recorded outcomes, in the eval_traps format, for measuring on real history.

        Grades: hired or offered = 2, interviewed = 1, screened or rejected with no interview = 0.
        Only jobs with at least `min_jobs_people` people who have an outcome or decision are written.
        This contains real candidate data: keep it inside the customer's systems.
        """
        from pathlib import Path

        def name(record_id: str) -> str:  # an id comes from outside, so it must not choose the folder
            return urllib.parse.quote(record_id, safe="")

        out = Path(out_dir)
        (out / "jobs").mkdir(parents=True, exist_ok=True)
        (out / "resumes").mkdir(parents=True, exist_ok=True)
        grades: Dict[str, Dict[str, int]] = {}
        for o in self._rows("SELECT job_id, application_id, outcome FROM outcomes"):
            g = 2 if o["outcome"] in ("hired", "offered") else 1 if o["outcome"] == "interviewed" else 0
            cur = grades.setdefault(o["job_id"], {})
            cur[o["application_id"]] = max(cur.get(o["application_id"], 0), g)
        for d in self.decisions():
            grades.setdefault(d["job_id"], {}).setdefault(d["application_id"], 0)
        labels, written = {}, {"jobs": 0, "resumes": 0}
        for job_id, gs in grades.items():
            job = self.db.execute("SELECT title, text FROM jobs WHERE id=?", (job_id,)).fetchone()
            if job is None or len(gs) < min_jobs_people or not any(v == 2 for v in gs.values()):
                continue
            (out / "jobs" / f"{name(job_id)}.txt").write_text(job["text"])
            written["jobs"] += 1
            labels[name(job_id)] = {name(a): g for a, g in gs.items() if g > 0}
            for app_id in gs:
                c = self.db.execute("SELECT text FROM candidates WHERE id=?", (app_id,)).fetchone()
                if c and not (out / "resumes" / f"{name(app_id)}.txt").exists():
                    (out / "resumes" / f"{name(app_id)}.txt").write_text(c["text"])
                    written["resumes"] += 1
        (out / "labels.json").write_text(json.dumps(labels, indent=2))
        (out / "traps.json").write_text("{}")
        return written

    def backup(self, dest: str, actor: str) -> Dict[str, Any]:
        """Consistent copy of the whole database while it is in use (SQLite online backup), then checked."""
        _private_file(dest)
        target = sqlite3.connect(dest)
        with target:
            self.db.backup(target)
        ok = target.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        rows = target.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        target.close()
        self.audit(actor, "backup", {"dest": os.path.basename(dest), "integrity_ok": ok})
        return {"dest": dest, "integrity_ok": ok, "audit_rows": rows}

    def record_extraction(self, kind: Any, doc_id: Any, sha: Any, version: Any, model: Any, reply: Any, ms: Any, status: Any, error: Any) -> int:
        """One row per model call, with size, time and cost. Unknown figures stay NULL."""
        cur = self.db.execute(
            "INSERT INTO extraction_runs (ts, kind, doc_id, doc_sha256, parser_version, model, input_tokens, "
            "output_tokens, duration_ms, cost_usd, status, error) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (time.time(), kind, doc_id, sha, version, model, getattr(reply, "input_tokens", None),
             getattr(reply, "output_tokens", None), ms, getattr(reply, "cost_usd", None), status, error))
        self.db.commit()
        return int(cur.lastrowid or 0)

    def save_facts(self, run_id: int, kind: str, doc_id: str, f: Dict[str, Any]) -> None:
        """Typed facts for one successful run, written together. Earlier runs are kept."""
        with self.db:
            self._save_labels(run_id, f)
            if kind == "resume":
                self.db.execute("INSERT INTO resume_facts (run_id, doc_id, level, work_field, software) VALUES (?,?,?,?,?)",
                                (run_id, doc_id, f["level"], f["work_field"], f["software"]))
                self.db.executemany("INSERT INTO resume_roles (run_id, title, title_id, employer, start_month, end_month, quote) "
                                    "VALUES (?,?,?,?,?,?,?)", [(run_id, r["title"], r["title_id"], r["employer"], r["start"],
                                                                r["end"], r["quote"]) for r in f["roles"]])
                self.db.executemany("INSERT INTO resume_skills (run_id, skill_id, shown, last_used, quote) VALUES (?,?,?,?,?)",
                                    [(run_id, s["skill_id"], s["shown"], s["last_used"], s["quote"]) for s in f["skills"]])
            else:
                self.db.execute("INSERT INTO job_facts (run_id, doc_id, title, title_id, level, work_field, software, required_years, "
                                "required_years_quote) VALUES (?,?,?,?,?,?,?,?,?)",
                                (run_id, doc_id, f["title"], f["title_id"], f["level"], f["work_field"], f["software"],
                                 f["required_years"], f["required_years_quote"]))
                self.db.executemany("INSERT INTO job_requirements (run_id, skill_id, importance, quote) VALUES (?,?,?,?)",
                                    [(run_id, r["skill_id"], r["importance"], r["quote"]) for r in f["requirements"]])

    def _save_labels(self, run_id: int, f: Dict[str, Any]) -> None:
        self.db.executemany("INSERT INTO fact_labels (run_id, label_type, value) VALUES (?,?,?)",
                            [(run_id, "domain", v) for v in f["domains"]] + [(run_id, "location", v) for v in f["locations"]])

    def saved_facts(self, kind: str, sha: str, version: str, model: str) -> Optional[Dict[str, Any]]:
        """Facts already read from this exact text by this model and version, in the shape given to save_facts."""
        table = "resume_facts" if kind == "resume" else "job_facts"
        row = self.db.execute(f"SELECT f.* FROM extraction_runs r JOIN {table} f ON f.run_id = r.id WHERE r.doc_sha256=? AND r.kind=? "
                              "AND r.parser_version=? AND r.model=? AND r.status='ok' ORDER BY r.id DESC LIMIT 1",
                              (sha, kind, version, model)).fetchone()
        return self._facts(kind, dict(row)) if row else None

    def _facts(self, kind: str, f: Dict[str, Any]) -> Dict[str, Any]:
        run = (f.pop("run_id"),)
        f.pop("doc_id")
        f["software"] = None if f["software"] is None else bool(f["software"])
        for key in ("domain", "location"):
            f[key + "s"] = [r["value"] for r in self._rows("SELECT value FROM fact_labels WHERE run_id=? AND label_type=? ORDER BY id",
                                                           (*run, key))]
        if kind == "resume":
            f["roles"] = self._rows("SELECT title, employer, start_month AS start, end_month AS end, quote, title_id FROM resume_roles "
                                    "WHERE run_id=? ORDER BY id", run)
            f["skills"] = self._rows("SELECT skill_id, shown, quote, last_used FROM resume_skills WHERE run_id=? ORDER BY id", run)
        else:
            f["requirements"] = self._rows("SELECT skill_id, importance, quote FROM job_requirements WHERE run_id=? ORDER BY id", run)
        return f

    def model_calls(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self._rows("SELECT id, ts, kind, doc_id, model, input_tokens, output_tokens, duration_ms, cost_usd, status, "
                          "error FROM extraction_runs ORDER BY id DESC LIMIT ?", (limit,))

    def claim_write_back(self, ats: str, application_id: str, note: str) -> bool:
        """True if this exact note may be sent now. A sent or in-flight note is never sent again."""
        sha = hashlib.sha256(note.encode()).hexdigest()
        cur = self.db.execute("INSERT INTO write_backs VALUES (?,?,?, 'sending', ?) ON CONFLICT(ats, application_id, "
                              "note_sha256) DO UPDATE SET status='sending', ts=excluded.ts WHERE status='failed'",
                              (ats, application_id, sha, time.time()))
        self.db.commit()
        return cur.rowcount == 1

    def finish_write_back(self, ats: str, application_id: str, note: str, status: str) -> None:
        sha = hashlib.sha256(note.encode()).hexdigest()
        self.db.execute("UPDATE write_backs SET status=?, ts=? WHERE ats=? AND application_id=? AND note_sha256=?",
                        (status, time.time(), ats, application_id, sha))
        self.db.commit()
        self.audit("system", "write_back", {"ats": ats, "application_id": application_id, "note_sha256": sha,
                                            "status": status})

    def last_sync(self, ats: str, job_id: str) -> Optional[float]:
        r = self.db.execute("SELECT last_ts FROM sync_state WHERE ats=? AND job_id=?", (ats, job_id)).fetchone()
        return r["last_ts"] if r else None

    def set_last_sync(self, ats: str, job_id: str, ts: float) -> None:
        self.db.execute("INSERT INTO sync_state (ats, job_id, last_ts) VALUES (?,?,?) ON CONFLICT(ats, job_id) "
                        "DO UPDATE SET last_ts=excluded.last_ts", (ats, job_id, ts))
        self.db.commit()

    def pool_for(self, source: str) -> List[Dict[str, Any]]:
        return self._rows("SELECT id, name, text, source FROM candidates WHERE archived=0 AND source=? ORDER BY ts",
                          (source,))

    # ---- AI scores ----
    def save_score(self, row: Dict[str, Any]) -> None:
        cur = self.db.execute("INSERT INTO scores (ts, ats, job_id, application_id, score, passed_filters, why, parser) "
                              "VALUES (?,?,?,?,?,?,?,?)",
                              (time.time(), row.get("ats"), str(row["job_id"]), str(row["application_id"]),
                               row["score"], int(row["passed_filters"]), row["why"], row.get("parser")))
        self.db.executemany("INSERT INTO score_parts (score_id, part, points) VALUES (?,?,?)",
                            [(cur.lastrowid, b["part"], b["points"]) for b in row.get("breakdown", [])])
        self.db.commit()

    def latest_score(self, job_id: str, application_id: str) -> Optional[float]:
        r = self.db.execute("SELECT score FROM scores WHERE job_id=? AND application_id=? ORDER BY id DESC LIMIT 1",
                            (job_id, application_id)).fetchone()
        return r["score"] if r else None

    # ---- human decisions ----
    def decide(self, job_id: str, application_id: str, decision: str, reviewer: str, reason: str = "",
               reason_code: Optional[str] = None) -> Dict[str, Any]:
        if decision not in DECISIONS:
            raise ValueError(f"decision must be one of {sorted(DECISIONS)}")
        if reason_code is not None and reason_code not in REASON_CODES[decision]:
            raise ValueError(f"reason_code for {decision} must be one of {sorted(REASON_CODES[decision])}")
        reviewer = _signed_in(reviewer)
        if not reviewer.strip():
            raise ValueError("A named reviewer is required. The AI does not make decisions.")
        seen = self.db.execute("SELECT id, score FROM scores WHERE job_id=? AND application_id=? ORDER BY id DESC LIMIT 1",
                               (job_id, application_id)).fetchone()
        ai = seen["score"] if seen else None
        prior = self.db.execute("SELECT decision FROM decisions WHERE job_id=? AND application_id=? ORDER BY id DESC LIMIT 1",
                                (job_id, application_id)).fetchone()
        self.db.execute("INSERT INTO decisions (ts, job_id, application_id, decision, reviewer, reason, ai_score, "
                        "reason_code, score_id) VALUES (?,?,?,?,?,?,?,?,?)",
                        (time.time(), job_id, application_id, decision, reviewer, reason, ai, reason_code,
                         seen["id"] if seen else None))
        self.db.commit()
        self.audit(reviewer, "decision", {"job_id": job_id, "application_id": application_id,
                                          "old_decision": prior["decision"] if prior else None,
                                          "decision": decision, "reason_code": reason_code, "ai_score": ai})
        return {"job_id": job_id, "application_id": application_id, "decision": decision, "reviewer": reviewer,
                "reason_code": reason_code, "ai_score": ai}

    def decisions(self, job_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Latest decision per application."""
        sql = ("SELECT d.* FROM decisions d JOIN (SELECT MAX(id) id FROM decisions GROUP BY job_id, application_id) m "
               "ON d.id = m.id")
        return self._rows(sql + (" WHERE d.job_id=?" if job_id else ""), (job_id,) if job_id else ())

    def explanation(self, job_id: str, application_id: str) -> Optional[Dict[str, Any]]:
        """The latest decision on one person for one job, with the score the reviewer saw and the points behind it.

        `parts` is empty for scores saved before points were kept."""
        d = self.db.execute("SELECT * FROM decisions WHERE job_id=? AND application_id=? ORDER BY id DESC LIMIT 1",
                            (job_id, application_id)).fetchone()
        if d is None:
            return None
        s = self.db.execute("SELECT * FROM scores WHERE id=?", (d["score_id"],)).fetchone()
        return {"job_id": job_id, "application_id": application_id, "decision": d["decision"], "reviewer": d["reviewer"],
                "reason": d["reason"], "reason_code": d["reason_code"], "decided_at": d["ts"],
                "ai_score": d["ai_score"], "scored_at": s["ts"] if s else None, "parser": s["parser"] if s else None,
                "why": s["why"] if s else None,
                "parts": self._rows("SELECT part, points FROM score_parts WHERE score_id=? ORDER BY id", (d["score_id"],))}

    # ---- outcomes ----
    def record_outcome(self, job_id: str, application_id: str, outcome: str, recorded_by: str) -> Dict[str, Any]:
        if outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {sorted(OUTCOMES)}")
        recorded_by = _signed_in(recorded_by)
        self.db.execute("INSERT INTO outcomes (ts, job_id, application_id, outcome, recorded_by) VALUES (?,?,?,?,?)",
                        (time.time(), job_id, application_id, outcome, recorded_by))
        self.db.commit()
        self.audit(recorded_by, "outcome", {"job_id": job_id, "application_id": application_id, "outcome": outcome})
        return {"job_id": job_id, "application_id": application_id, "outcome": outcome}

    def training_rows(self) -> List[Dict[str, Any]]:
        """One row per scored application with its latest decision and furthest outcome, for a future model."""
        rank = {o: i for i, o in enumerate(["screened", "interviewed", "offered", "declined", "withdrew", "hired"])}
        scores = self._rows("SELECT s.* FROM scores s JOIN (SELECT MAX(id) id FROM scores GROUP BY job_id, application_id)"
                            " m ON s.id = m.id")
        dec = {(d["job_id"], d["application_id"]): d["decision"] for d in self.decisions()}
        outs: Dict[Any, Any] = {}
        for o in self._rows("SELECT * FROM outcomes ORDER BY id"):
            k = (o["job_id"], o["application_id"])
            outs.setdefault(k, set()).add(o["outcome"])
        rows = []
        for s in scores:
            k = (s["job_id"], s["application_id"])
            got = outs.get(k, set())
            rows.append({"job_id": s["job_id"], "application_id": s["application_id"], "ai_score": s["score"],
                         "decision": dec.get(k), "interviewed": "interviewed" in got or "hired" in got or "offered" in got,
                         "hired": "hired" in got,
                         "furthest_outcome": max(got, key=lambda x: rank[x]) if got else None})
        return rows

    # ---- group data (provided by the customer) ----
    def load_groups(self, csv_text: str, actor: str) -> int:
        """CSV with application_id and one column per attribute the customer chooses to provide."""
        n = 0
        for row in csv.DictReader(io.StringIO(csv_text)):
            app_id = (row.pop("application_id", "") or "").strip()
            if not app_id:
                continue
            for attr, val in row.items():
                if val not in (None, ""):
                    self.db.execute("INSERT INTO groups (ts, application_id, attribute, value) VALUES (?,?,?,?)",
                                    (time.time(), app_id, attr, val.strip()))
                    n += 1
        self.db.commit()
        self.audit(actor, "groups_loaded", {"values": n})
        return n

    def _group_values(self, attribute: str) -> Dict[str, str]:
        """Latest value per person. Several attributes joined by commas give combined groups, for example "gender,age_band".

        Someone missing one of them is left out, and counts as not provided."""
        each = [{r["application_id"]: r["value"] for r in self._rows(
            "SELECT application_id, value FROM groups WHERE attribute=? ORDER BY id", (a.strip(),))} for a in attribute.split(",")]
        return {who: " + ".join(values[who] for values in each) for who in each[0] if all(who in values for values in each)}

    def bias_report(self, attribute: str, job_id: Optional[str] = None, decision: str = "advance") -> Dict[str, Any]:
        """Selection rate by group: share of decided applications that got `decision`.

        impact_ratio is each group's rate divided by the highest group's rate. Under the
        four-fifths guideline, a ratio below 0.8 is a flag for a person to review, not a finding.
        """
        latest_group = self._group_values(attribute)
        counts: Dict[str, Dict[str, int]] = {}
        for d in self.decisions(job_id):
            g = latest_group.get(d["application_id"], "not provided")
            c = counts.setdefault(g, {"decided": 0, "selected": 0})
            c["decided"] += 1
            c["selected"] += int(d["decision"] == decision)
        rates = {g: (c["selected"] / c["decided"] if c["decided"] else 0.0) for g, c in counts.items()}
        top = max((r for g, r in rates.items() if g != "not provided"), default=0.0)
        groups = []
        for g, c in sorted(counts.items()):
            ratio = round(rates[g] / top, 3) if top and g != "not provided" else None
            groups.append({"group": g, "decided": c["decided"], "selected": c["selected"],
                           **rate_range(c["selected"], c["decided"]), "impact_ratio": ratio,
                           "flag": ratio is not None and ratio < 0.8})
        return {"attribute": attribute, "job_id": job_id, "selected_means": decision, "groups": groups,
                "note": "Rates use human decisions recorded here. small_group means under 30 people, so the rate is unreliable. "
                        "A flag means a person should look closer; it is not a legal finding."}

    def disagreements(self, job_id: Optional[str] = None, top_share: float = 0.25) -> List[Dict[str, Any]]:
        """Where people and the AI disagreed: someone advanced from the bottom of the ranking, or
        rejected from its top share. The reviewer's reason comes along, so these can become eval labels."""
        out = []
        for d in self.decisions(job_id):
            scores = sorted((r["score"] for r in self._rows(
                "SELECT s.score FROM scores s JOIN (SELECT MAX(id) id FROM scores WHERE job_id=? GROUP BY "
                "application_id) m ON s.id = m.id", (d["job_id"],))), reverse=True)
            if d["ai_score"] is None or not scores:
                continue
            rank = scores.index(d["ai_score"]) + 1 if d["ai_score"] in scores else None
            if rank is None:
                continue
            cut = max(1, round(len(scores) * top_share))
            kind = ("advanced_low_ranked" if d["decision"] == "advance" and rank > len(scores) - cut else
                    "rejected_top_ranked" if d["decision"] == "reject" and rank <= cut else None)
            if kind:
                out.append({"job_id": d["job_id"], "application_id": d["application_id"], "kind": kind,
                            "ai_rank": rank, "of": len(scores), "ai_score": d["ai_score"], "decision": d["decision"],
                            "reason_code": d.get("reason_code"), "reason": d["reason"], "reviewer": d["reviewer"],
                            # label for a future eval set: the person's call wins
                            "label_grade": 2 if d["decision"] == "advance" else 0})
        return out

    def ranking_bias_report(self, attribute: str, job_id: str, top_n: int = 10) -> Dict[str, Any]:
        """Selection rate by group at a top-N cut of the AI ranking (before any person decides).

        Uses the latest AI score per application for this job. Same four-fifths flag as bias_report.
        """
        scores = self._rows("SELECT s.application_id, s.score FROM scores s JOIN (SELECT MAX(id) id FROM scores "
                            "WHERE job_id=? GROUP BY application_id) m ON s.id = m.id", (job_id,))
        top = {r["application_id"] for r in sorted(scores, key=lambda r: -r["score"])[:top_n]}
        latest_group = self._group_values(attribute)
        counts: Dict[str, Dict[str, int]] = {}
        for r in scores:
            c = counts.setdefault(latest_group.get(r["application_id"], "not provided"), {"ranked": 0, "in_top": 0})
            c["ranked"] += 1
            c["in_top"] += int(r["application_id"] in top)
        rates = {g: c["in_top"] / c["ranked"] for g, c in counts.items()}
        best = max((v for g, v in rates.items() if g != "not provided"), default=0.0)
        groups = []
        for g, c in sorted(counts.items()):
            ratio = round(rates[g] / best, 3) if best and g != "not provided" else None
            groups.append({"group": g, "ranked": c["ranked"], "in_top": c["in_top"],
                           **rate_range(c["in_top"], c["ranked"]), "impact_ratio": ratio,
                           "flag": ratio is not None and ratio < 0.8})
        return {"attribute": attribute, "job_id": job_id, "top_n": top_n, "groups": groups,
                "note": "Rates are for the AI ranking only, before any human decision. small_group means under 30 "
                        "people, so the rate is unreliable. A flag means a person should look closer; it is not a legal finding."}

    def proxy_report(self, job_id: str, top_n: int = 10) -> Dict[str, Any]:
        """Run the ranking check on every uploaded column, worst first, to find facts that may stand in for a protected trait.

        Upload columns such as school, zip3 or grad_year_bucket first."""
        found = []
        for a in self._rows("SELECT DISTINCT attribute FROM groups ORDER BY attribute"):
            groups = [g for g in self.ranking_bias_report(a["attribute"], job_id, top_n)["groups"] if g["impact_ratio"] is not None]
            if len(groups) > 1:
                low = min(groups, key=lambda g: g["impact_ratio"])
                found.append({"attribute": a["attribute"], "groups": len(groups), "lowest_group": low["group"],
                              "impact_ratio": low["impact_ratio"], "small_group": low["small_group"], "flag": low["flag"]})
        return {"job_id": job_id, "top_n": top_n, "attributes": sorted(found, key=lambda f: f["impact_ratio"]),
                "note": "A flag means the ranking differs by this column, so a person should look at why. It is not a legal finding."}

    @staticmethod
    def to_csv(rows: List[Dict[str, Any]]) -> str:
        if not rows:
            return ""
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(map(csv_safe, rows))
        return buf.getvalue()
