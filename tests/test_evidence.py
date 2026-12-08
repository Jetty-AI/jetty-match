"""Every skill and years claim points to the resume line behind it."""
import datetime as dt
from pathlib import Path

import pytest

from jetty_match.engine import Engine
from jetty_match.evaluate import DATA, EVAL_AS_OF
from jetty_match.ingest import read_folder
from jetty_match.parse import RuleParser, years_from_dates, years_phrases

ROOT = Path(__file__).resolve().parent.parent
SETS = [DATA, ROOT / "eval_dev", ROOT / "eval_dev2", ROOT / "eval_traps"]


def squash(text):
    return " ".join(text.split())


@pytest.mark.parametrize("folder", SETS, ids=lambda p: p.name)
def test_every_claim_cites_a_line_that_is_in_the_resume(folder):
    claims = 0
    for name, text in read_folder(folder / "resumes"):
        p = RuleParser(EVAL_AS_OF).parse(text)
        assert set(p.skill_lines) == set(p.skills)
        for line in [*p.skill_lines.values(), *p.years_lines]:
            assert line and all(squash(part) in squash(text) for part in line.splitlines()), (name, line)
            claims += 1
        if p.years is not None:  # the years can be worked out again from the cited lines alone
            cited = "\n".join(p.years_lines)
            assert p.years in (years_from_dates(cited, EVAL_AS_OF), max(years_phrases(cited), default=None)), name
    assert claims > 100


def test_questions_name_the_gap_and_what_it_is_worth():
    e = Engine(parser=RuleParser(dt.date(2026, 11, 21)))
    for stem, text in read_folder(DATA / "resumes"):
        e.add_candidate(text, cid=stem)
    job = e.make_job((DATA / "jobs" / "j1_senior_backend_fintech.txt").read_text())
    for r in e.rank(job, include_filtered=True):
        assert {q["skill"] for q in r.to_ask} >= set(r.missing_skills)
        for q in r.to_ask:
            assert q["score_if_shown"] >= r.score and q["job_line"] in job.text
    jordan = next(r for r in e.rank(job, include_filtered=True) if r.name == "Jordan Lake")
    assert [q["skill"] for q in jordan.to_ask] == ["kafka"] and jordan.to_ask[0]["score_if_shown"] > jordan.score
