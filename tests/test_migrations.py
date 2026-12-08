"""Every past database layout, made by the code of that time, must open with its records intact."""
import sqlite3
from pathlib import Path

import pytest

from jetty_match import store as store_module
from jetty_match.store import MIGRATIONS, Store

OLD = sorted((Path(__file__).parent / "old_databases").glob("*.sql"))


def load(dump, path):
    db = sqlite3.connect(path)
    db.executescript(dump.read_text())
    db.close()


def columns(db):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    return {t: {(c[1], c[2]) for c in db.execute(f"PRAGMA table_info({t})")} for t in tables}


def rows(db, cols):
    return {t: [tuple(r) for r in db.execute(f"SELECT {', '.join(sorted(c[0] for c in cs))} FROM {t} ORDER BY rowid")]
            for t, cs in cols.items()}


def test_old_databases_are_present():
    assert len(OLD) >= 9


@pytest.mark.parametrize("dump", OLD, ids=lambda p: p.stem)
def test_every_old_database_migrates_with_its_records(dump, tmp_path):
    path = str(tmp_path / "old.db")
    load(dump, path)
    db = sqlite3.connect(path)
    old_columns = columns(db)
    before = rows(db, old_columns)
    db.close()
    assert sum(map(len, before.values())) >= 8

    s = Store(path)
    assert rows(s.db, old_columns) == before
    assert columns(s.db) == columns(Store(str(tmp_path / "new.db")).db)
    assert s._version() == len(MIGRATIONS)

    # Old records read through today's code.
    assert s.verify_audit()["ok"]
    assert s.latest_score("j1", "a1") == 71.4
    assert [(d["decision"], d["reviewer"], d["reason"], d["ai_score"]) for d in s.decisions("j1")] == [("advance", "Pat", "strong fit", 71.4)]
    assert s.training_rows()[0]["hired"] is True
    assert s.bias_report("team")["groups"][0]["group"] == "north"
    assert s.person_data("a1")["outcomes"][0]["outcome"] == "hired"
    e = s.explanation("j1", "a1")
    assert (e["decision"], e["ai_score"], e["why"], e["parts"]) == ("advance", 71.4, "Python", [])
    if "candidates" in before:
        assert [(c["id"], c["text"]) for c in s.active_candidates()] == [("a1", "Python developer, 6 years")]

    # Today's code writes to it.
    s.save_candidate("a2", "Lee Sample", "Go developer", "upload")
    s.decide("j1", "a2", "hold", "Pat", reason_code="needs_more_info")
    run = s.record_extraction("resume", "a2", "sha", "v", "stand-in", None, 5, "ok", None)
    s.save_facts(run, "resume", "a2", {
        "level": None, "work_field": "software", "software": 1, "domains": ["fintech"], "locations": [],
        "roles": [{"title": "Developer", "title_id": None, "employer": None, "start": None, "end": None, "quote": "Go developer"}],
        "skills": [{"skill_id": "go", "shown": "used", "last_used": None, "quote": "Go developer"}]})
    assert s.claim_write_back("greenhouse", "a2", "note")
    assert s.verify_audit()["ok"]


def test_failed_upgrade_leaves_the_database_as_it_was(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    load(OLD[0], path)
    before = list(sqlite3.connect(path).iterdump())

    def broken(db):
        db.execute("ALTER TABLE scores ADD COLUMN extra TEXT")
        raise RuntimeError("stopped partway")

    monkeypatch.setattr(store_module, "MIGRATIONS", [*MIGRATIONS, broken])
    with pytest.raises(RuntimeError, match="stopped partway"):
        Store(path)
    db = sqlite3.connect(path)
    assert list(db.iterdump()) == before
    assert db.execute("PRAGMA user_version").fetchone()[0] == 0


def test_only_missing_steps_run(tmp_path, monkeypatch):
    path = str(tmp_path / "a.db")
    Store(path)
    ran = []
    monkeypatch.setattr(store_module, "MIGRATIONS", [*MIGRATIONS, lambda db: ran.append(1)])
    assert Store(path)._version() == len(MIGRATIONS) + 1
    Store(path)
    assert ran == [1]
