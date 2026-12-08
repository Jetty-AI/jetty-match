import json

import pytest

from jetty_match import cli, dataset_test
from jetty_match.evaluate import DATA
from jetty_match.parse import RuleParser

JOB = (DATA / "jobs/j1_senior_backend_fintech.txt").read_text()


def line(resume, grade, lang="en_en", job=JOB, jd="jd-1"):
    return json.dumps({"state": f"### JOB DESCRIPTION\n{job}\n\n### CANDIDATE RESUME\n{resume}", "jd_id": jd,
                       "lang_pair": lang, "gold": {"match": {"probabilities": grade}}})


GOOD = "Sam Good\nSenior Backend Engineer, Acme, 2016 - 2025\nBuilt Python, Postgres, Kafka, AWS and Docker services for payments."
BAD = "Lee Other\nPastry Chef, Cafe, 2016 - 2025\nBaked cakes."


def make(tmp_path, *lines):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(lines))
    return str(p)


def test_right_and_reversed_labels(tmp_path):
    good, bad = {"4": 1.0}, {"0": 0.67, "1": 0.33}
    assert dataset_test.run(make(tmp_path, line(GOOD, good), line(BAD, bad)))["pairs_in_labeled_order"] == 1.0
    assert dataset_test.run(make(tmp_path, line(GOOD, bad), line(BAD, good)))["pairs_in_labeled_order"] == 0.0


def test_equal_scores_count_half_and_equal_labels_not_at_all(tmp_path):
    r = dataset_test.run(make(tmp_path, line(BAD, {"4": 1.0}), line(BAD, {"0": 1.0})))
    assert r["pairs_in_labeled_order"] == 0.5
    r = dataset_test.run(make(tmp_path, line(GOOD, {"2": 1.0}), line(BAD, {"2": 1.0})))
    assert r["pairs_compared"] == 0 and r["pairs_in_labeled_order"] is None


def test_other_languages_are_left_out_and_bad_layout_stops(tmp_path):
    r = dataset_test.run(make(tmp_path, line(GOOD, {"4": 1.0}), line(BAD, {"0": 1.0}), line(BAD, {"0": 1.0}, "ja_ja")))
    assert r["cases"] == 2
    with pytest.raises(ValueError, match="No en_en"):
        dataset_test.read_cases(make(tmp_path, line(GOOD, {"4": 1.0}, "ja_ja")))
    with pytest.raises(ValueError, match="Line 1"):
        dataset_test.read_cases(make(tmp_path, json.dumps({"state": "x", "lang_pair": "en_en"})))


def test_repeat_resume_is_read_once(tmp_path):
    class Counting(RuleParser):
        seen = []

        def parse(self, text, kind="resume"):
            self.seen.append((kind, text))
            return super().parse(text, kind)

    p = make(tmp_path, *[line(r, g, job=j, jd=j[:5]) for j in (JOB, "Baker wanted. Pastry.")
                         for r, g in ((GOOD, {"4": 1.0}), (BAD, {"0": 1.0}))])
    dataset_test.run(p, Counting())
    assert len(Counting.seen) == len(set(Counting.seen)) == 4


def test_cli_is_offline_by_default_even_with_a_key(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    monkeypatch.delenv("JETTY_MATCH_PARSER", raising=False)
    p = make(tmp_path, line(GOOD, {"4": 1.0}), line(BAD, {"0": 1.0}))
    cli.main(["dataset-test", p])
    assert json.loads(capsys.readouterr().out)["parser"] == "rules"
    cli.main(["dataset-test", p, "--estimate"])
    assert json.loads(capsys.readouterr().out)["calls"] == 3
