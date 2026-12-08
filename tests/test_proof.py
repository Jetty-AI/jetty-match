import csv
import subprocess
import sys

import pytest

from jetty_match import cli
from jetty_match.evaluate import DATA, HOLDOUT, evaluate_traps
from jetty_match.proof import ats_doctor, grade, parser_report, run_proof
from tests.test_connectors import BASE, MockHttp, build_app


def fill(sheet, count, yes):
    rows = list(csv.DictReader(open(sheet)))
    for i, r in enumerate(rows[:count]):
        r["ranking_ok"] = "yes" if i < yes else "no"
        r["reason_ok"] = "yes"
    with open(sheet, "w", newline="") as h:
        w = csv.DictWriter(h, rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def test_proof_sheet_counts_only_graded_records(tmp_path):
    sheet = tmp_path / "s.csv"
    msg = run_proof(str(DATA / "jobs/j1_senior_backend_fintech.txt"), str(DATA / "resumes"), str(sheet), allow_offline=True)
    assert "cannot count as proof" in msg
    assert grade(str(sheet))["proven"] is False
    fill(sheet, 9, 9)
    assert grade(str(sheet))["proven"] is False
    fill(sheet, 10, 8)
    r = grade(str(sheet))
    assert r["proven"] and r["passed"] == 8 and r["graded"] == 10


def test_proof_refuses_a_path_git_would_track(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    with pytest.raises(ValueError, match="not ignored"):
        run_proof(str(DATA / "jobs/j1_senior_backend_fintech.txt"), str(DATA / "resumes"), str(tmp_path / "leak.csv"), allow_offline=True)


def test_parser_report_has_every_field():
    r = parser_report("eval_parser")
    assert r["resumes"] == 30 and r["parser"] == "rules" and 0 <= r["skill_recall"] <= 1


def test_holdout_never_reports_people():
    assert evaluate_traps(HOLDOUT)["jobs"] == {}


def test_ats_doctor(monkeypatch):
    monkeypatch.delenv("JETTY_MATCH_LEVER_KEY", raising=False)
    assert ats_doctor("lever")[0][1] is False
    monkeypatch.setenv("JETTY_MATCH_LEVER_KEY", "secret-value")
    checks = ats_doctor("lever", BASE["lever"], MockHttp(build_app()))
    assert all(ok for _, ok, _ in checks) and "secret-value" not in str(checks)


def test_staffing_example_runs():
    out = subprocess.run([sys.executable, "examples/staffing_agency.py"], capture_output=True, text=True, check=True).stdout
    assert "Senior Backend Engineer" in out


def test_proof_grade_command_fails_when_unproven(tmp_path, capsys):
    sheet = tmp_path / "s.csv"
    run_proof(str(DATA / "jobs/j1_senior_backend_fintech.txt"), str(DATA / "resumes"), str(sheet), allow_offline=True)
    with pytest.raises(SystemExit):
        cli.main(["proof", "grade", "--sheet", str(sheet)])
    assert "not proven" in capsys.readouterr().out
