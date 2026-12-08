"""Score breakdown, ranking measures and finding jobs for a resume."""
import json
from pathlib import Path

import pytest

from jetty_match import cli
from jetty_match.embed import TfidfEmbedder
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA, EVAL_AS_OF, load_pool, ndcg_at, recall_at
from jetty_match.ingest import read_file, read_folder
from jetty_match.parse import RuleParser


@pytest.fixture(scope="module")
def engine():
    e = Engine(parser=RuleParser(EVAL_AS_OF), embedder=TfidfEmbedder())
    load_pool(e, DATA / "resumes")
    return e


def test_breakdown_adds_up_to_the_score(engine):
    seen = set()
    results = [r for p in sorted((DATA / "jobs").glob("*.txt")) for r in engine.rank(engine.make_job(read_file(p)), include_filtered=True)]
    results += engine.search("senior PM with fintech and AI", top_k=20)
    for r in results:
        assert round(sum(b["points"] for b in r.breakdown), 1) == r.score
        seen |= {b["part"].split(":")[0] for b in r.breakdown}
    assert len(results) == 80
    assert {"Skills", "Missing must-have", "Below the required years", "Industry not matched"} <= seen


def test_ranking_measures_on_a_known_order():
    grades = {"a": 2, "b": 2, "c": 1}
    assert recall_at(["a", "x", "b", "c"], grades, 2) == 0.5
    assert ndcg_at(["a", "b", "c", "x"], grades, 3) == 1.0
    # gains 3, 0, 3 against the best 3, 3, 1, each divided by log2(position + 1)
    assert ndcg_at(["a", "x", "b", "c"], grades, 3) == pytest.approx((3 + 3 / 2) / (3 + 3 / 1.5849625 + 1 / 2))
    assert ndcg_at(["x"], {}, 3) == 0.0 and recall_at(["x"], {}, 3) == 0.0


def test_finds_the_right_job_for_a_resume(engine):
    """Pass rule, set before the first run: for at least 10 of 12 labeled resumes, the labeled job comes first."""
    jobs = [engine.make_job(text, title=stem) for stem, text in read_folder(DATA / "jobs")]
    right = total = 0
    for job_id, people in json.loads((DATA / "labels.json").read_text()).items():
        for person in people:
            total += 1
            right += engine.rank_jobs(engine.candidates[person], jobs)[0][0].title == job_id
    assert total == 12
    assert right >= 10


def test_jobs_for_command(capsys):
    cli.main(["jobs-for", str(next(Path(DATA / "resumes").glob("r01*"))), "--jobs", str(DATA / "jobs"), "--top", "1"])
    assert capsys.readouterr().out.startswith(" 1. j1_senior_backend_fintech")


def test_explanation_reproduces_the_score_the_reviewer_saw(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from jetty_match import api
    from jetty_match.store import Store
    monkeypatch.setenv("JETTY_MATCH_TOKENS_FILE", str(tmp_path / "none.json"))
    monkeypatch.setattr(api, "store", Store(str(tmp_path / "s.db")))
    monkeypatch.setattr(api, "engine", Engine(parser=RuleParser(), embedder=TfidfEmbedder()))
    c = TestClient(api.app, base_url="http://localhost")
    jobs = c.post("/samples/load").json()["jobs"]
    first = c.post("/match", json={"text": jobs["j1_senior_backend_fintech"]}).json()
    job_id, person = first["job"]["id"], first["results"][1]
    ask = {"job_id": job_id, "application_id": person["candidate_id"]}
    assert c.get("/decisions/explanation", params=ask).status_code == 404
    c.post("/decisions", json=dict(ask, decision="hold", reviewer="Pat", reason="call first"))
    # A later ranking with other weights must not change what the reviewer saw.
    c.post("/match", json={"text": jobs["j1_senior_backend_fintech"], "weights": {"skills": 1, "field": 0}})
    e = c.get("/decisions/explanation", params=ask).json()
    assert (e["decision"], e["reviewer"], e["reason"], e["parser"], e["why"]) == ("hold", "Pat", "call first", "rules", person["why"])
    assert round(sum(p["points"] for p in e["parts"]), 1) == e["ai_score"] == person["score"]
    assert c.get(f"/people/{ask['application_id']}/data").json()["score_parts"]


def test_examples_run():
    import subprocess
    import sys
    root = Path(__file__).resolve().parent.parent
    for name, want in (("skills_gap.py", "Shown in work"), ("staffing_agency.py", ":"), ("scale_demo.py", "Most memory used")):
        args = ["30"] if name == "scale_demo.py" else []
        r = subprocess.run([sys.executable, str(root / "examples" / name), *args], cwd=root, capture_output=True, text=True, timeout=60,
                           env={"PYTHONPATH": str(root)}, check=False)
        assert r.returncode == 0 and want in r.stdout, r.stderr
