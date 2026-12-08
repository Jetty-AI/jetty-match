import csv

import pytest

from jetty_match import cli
from jetty_match.ingest import load_records

CASES = {
    "smartrecruiters": ("Candidate ID", "Candidate Name"), "bamboohr": ("Applicant ID", "Applicant Name"),
    "icims": ("Person ID", "Full Name"), "jobvite": ("Candidate ID", "Candidate Name"), "workable": ("Candidate ID", "Name"),
}


@pytest.mark.parametrize("fmt", CASES)
def test_export_readers(fmt, tmp_path):
    id_col, name_col = CASES[fmt]
    f = tmp_path / "x.csv"
    with f.open("w", newline="") as h:
        w = csv.DictWriter(h, [id_col, name_col, "Current Title", "Skills"])
        w.writeheader()
        w.writerow({id_col: "7", name_col: "Pat Doe", "Current Title": "Data Engineer", "Skills": "Python"})
    assert load_records(f, fmt) == [("7", "Pat Doe", "Data Engineer\nPython")]


def test_reader_joins_first_and_last(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("applicant_id,first_name,last_name,resume\n9,Bo,Li,Python work\n")
    assert load_records(f, "bamboohr") == [("9", "Bo Li", "Python work")]


def test_demo_runs_and_saves_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("JETTY_MATCH_DB", raising=False)
    cli.main(["demo"])
    out = capsys.readouterr().out
    assert "Avery Quinn" in out and "Audit log check: ok" in out and "\u2014" not in out
    assert list(tmp_path.iterdir()) == []
