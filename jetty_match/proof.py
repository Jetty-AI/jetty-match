"""Proof tools: a real-record run with a recruiter's grading sheet, parser accuracy, and an ATS check."""
from __future__ import annotations

import csv
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .engine import Engine
from .ingest import read_file, read_folder
from .parse import RuleParser, get_parser
from .store import csv_safe

COLUMNS = ["rank", "candidate_id", "name", "score", "why", "ranking_ok", "reason_ok", "notes"]
REQUIRED_RECORDS = 10


def _refuse_tracked_path(path: Path) -> None:
    """Real candidate data must never land where git could pick it up."""
    folder = path.resolve().parent
    inside = subprocess.run(["git", "-C", str(_existing(folder)), "rev-parse", "--is-inside-work-tree"],
                            capture_output=True, text=True, check=False).stdout.strip() == "true"
    if not inside:
        return
    ignored = subprocess.run(["git", "-C", str(_existing(folder)), "check-ignore", "-q", str(path.resolve())],
                             capture_output=True, check=False).returncode == 0
    if not ignored:
        raise ValueError(f"{path} is not ignored by git. Put real candidate data under real_data/.")


def _existing(folder: Path) -> Path:
    while not folder.exists():
        folder = folder.parent
    return folder


def run_proof(job_file: str, resume_folder: str, sheet: str, allow_offline: bool = False) -> str:
    parser = RuleParser() if allow_offline else get_parser(prefer_llm=True)
    target = Path(sheet)
    _refuse_tracked_path(target)
    engine = Engine(parser=parser)
    resumes = read_folder(resume_folder)
    if len(resumes) < REQUIRED_RECORDS and not allow_offline:
        raise ValueError(f"A proof run needs at least {REQUIRED_RECORDS} resumes; found {len(resumes)}.")
    for stem, text in resumes:
        engine.add_candidate(text, cid=stem, source="proof")
    ranked = engine.rank(engine.make_job(read_file(job_file)), include_filtered=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        for i, r in enumerate(ranked, 1):
            writer.writerow(csv_safe({"rank": i, "candidate_id": r.candidate_id, "name": r.name, "score": r.score, "why": r.why,
                             "ranking_ok": "", "reason_ok": "", "notes": ""}))
    mode = "DRY RUN with the offline parser: this cannot count as proof. " if allow_offline else ""
    return f"{mode}Ranked {len(ranked)} resumes. A recruiter fills ranking_ok and reason_ok (yes or no) in {target}."


def grade(sheet: str) -> Dict[str, Any]:
    with open(sheet, newline="") as handle:
        rows = list(csv.DictReader(handle))
    allowed = {"yes", "no"}
    graded = [r for r in rows if r["ranking_ok"].strip().lower() in allowed and r["reason_ok"].strip().lower() in allowed]
    passed = sum(r["ranking_ok"].strip().lower() == "yes" and r["reason_ok"].strip().lower() == "yes" for r in graded)
    enough = len(graded) >= REQUIRED_RECORDS
    state = "graded" if enough else f"not proven: needs {REQUIRED_RECORDS} graded records"
    return {"records": len(rows), "graded": len(graded), "passed": passed, "proven": enough,
            "message": f"{passed} of {len(graded)} graded records passed ({len(rows)} in the sheet). {state}."}


def parser_report(folder: str) -> Dict[str, Any]:
    """Compare parsed fields with hand-set labels. Skills are scored by precision and recall."""
    root = Path(folder)
    labels = json.loads((root / "labels.json").read_text())
    parser = get_parser()
    right = {"level": 0, "work_field": 0, "years_within_1": 0}
    true_pos = false_pos = false_neg = 0
    for doc, want in labels.items():
        p = parser.parse(read_file(root / "resumes" / f"{doc}.txt"), kind="resume")
        right["level"] += p.seniority == want["level"]
        right["work_field"] += p.work_field == want["field"]
        right["years_within_1"] += p.years is not None and abs(p.years - want["years"]) <= 1
        got, expected = set(p.skills), set(want["skills"])
        true_pos += len(got & expected)
        false_pos += len(got - expected)
        false_neg += len(expected - got)
    n = len(labels) or 1
    return {"parser": parser.name, "resumes": len(labels), **{k: round(v / n, 3) for k, v in right.items()},
            "skill_precision": round(true_pos / ((true_pos + false_pos) or 1), 3),
            "skill_recall": round(true_pos / ((true_pos + false_neg) or 1), 3)}


def ats_doctor(ats: str, base_url: Any = None, http: Any = None) -> List[Tuple[str, bool, str]]:
    from .connectors import AtsError, get_connector

    env = f"JETTY_MATCH_{ats.upper()}"
    checks: List[Tuple[str, bool, str]] = [("key", bool(os.environ.get(env + "_KEY")), f"{env}_KEY is set"
                                            if os.environ.get(env + "_KEY") else f"{env}_KEY is not set")]
    if not checks[0][1]:
        return checks
    try:
        jobs = get_connector(ats, base_url=base_url, http=http).list_jobs()
        checks.append(("read jobs", True, f"{len(jobs)} open jobs"))
    except AtsError as e:
        checks.append(("read jobs", False, str(e)))
    user = os.environ.get(env + "_USER")
    needs_user = ats in ("greenhouse", "workable")
    checks.append(("write-back user", bool(user) or not needs_user,
                   "set" if user else ("needed for write-back" if needs_user else "optional")))
    return checks
