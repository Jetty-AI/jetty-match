import json

import pytest

from jetty_match import cli, real_model_test as rmt
from jetty_match.extract import ModelReply


class Fake:
    """Answers every document with empty facts at a fixed cost; never touches the network."""
    name = "claude-haiku-5-5"
    plumbing_only = True

    def __init__(self, cost):
        self.cost, self.calls = cost, 0

    def complete(self, instructions, document, schema=None):
        self.calls += 1
        empty = {"level": None, "field": None, "roles": [], "skills": [], "software": None, "domains": [],
                 "locations": [], "title": None, "required_years": None, "required_years_quote": None,
                 "requirements": [], "title_id": None}
        return ModelReply(json.dumps(empty), 10, 10, self.cost)


def test_estimate_makes_no_call_and_counts_every_golden_document(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    cli.main(["real-model-test", "--estimate"])
    e = json.loads(capsys.readouterr().out)
    assert e["calls"] == 53 and 0 < e["estimated_usd"] < e["most_possible_usd"]


def test_cap_stops_before_a_call_that_could_pass_it(tmp_path):
    f = Fake(0.001)
    capped = rmt.CappedModel(f, cap_usd=0.0)
    with pytest.raises(rmt.CapReached):
        capped.complete("x", "y")
    assert f.calls == 0


def test_unknown_cost_stops_the_run():
    capped = rmt.CappedModel(Fake(None), cap_usd=5)
    with pytest.raises(rmt.CapReached, match="no cost"):
        capped.complete("x", "y")


def test_full_run_with_a_stand_in_finishes_and_records(tmp_path, monkeypatch):
    monkeypatch.setattr(rmt, "OUT", tmp_path)
    r = rmt.run(1.0, model=Fake(0.0001), db_path=str(tmp_path / "c.db"))
    assert r["finished"] and r["calls"] == 53 and r["spent_usd"] == pytest.approx(0.0053)
    assert (tmp_path / "result.json").exists() and r["fields_rules"]["resumes"] == 30


def test_run_stops_at_the_cap_and_still_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(rmt, "OUT", tmp_path)
    r = rmt.run(0.02, model=Fake(0.001), db_path=str(tmp_path / "c.db"))
    assert not r["finished"] and "Stopped before call" in r["stopped"] and r["spent_usd"] <= 0.02


def test_run_without_key_calls_nothing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="not set"):
        rmt.run(1.0)


def test_cli_needs_a_cap(monkeypatch):
    with pytest.raises(SystemExit):
        cli.main(["real-model-test"])


class BadDomain(Fake):
    def complete(self, instructions, document, schema=None):
        reply = super().complete(instructions, document)
        return ModelReply(reply.text.replace('"domains": []', '"domains": ["insurance"]'), 10, 10, self.cost)


def test_a_failed_read_is_counted_and_listed_not_a_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(rmt, "OUT", tmp_path)
    r = rmt.run(1.0, model=BadDomain(0.0001), db_path=str(tmp_path / "c.db"))
    f = r["fields_model"]
    assert r["finished"] and len(f["failed_reads"]) == 30 and f["level"] == 0 and f["skill_recall"] == 0
    assert "'insurance'" in f["failed_reads"][0]["error"]
    assert r["ranking_model"] is None and "insurance" in r["ranking_failed"]
