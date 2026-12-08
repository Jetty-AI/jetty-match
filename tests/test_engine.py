import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jetty_match import api
from jetty_match.adapters import ashby, greenhouse, lever
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA, EVAL_AS_OF, evaluate, load_pool
from jetty_match.ingest import generic_records, load_records, read_file
from jetty_match.parse import RuleParser


def engine():
    e = Engine(parser=RuleParser())
    load_pool(e, DATA / "resumes")
    return e


def test_sample_data_is_complete():
    assert len(list((DATA / "resumes").glob("*.txt"))) == 20
    assert len(list((DATA / "jobs").glob("*.txt"))) == 3
    for p in (DATA / "resumes").glob("*.txt"):
        assert "SYNTHETIC" in p.read_text()


def test_rule_parser_fields():
    p = RuleParser().parse("Senior Backend Engineer\n8 years of experience in fintech payments. Python, Postgres, k8s. Remote. Bachelor")
    assert {"python", "postgres", "kubernetes"} <= set(p.skills)
    assert p.years == 8 and p.seniority == "senior"
    assert "fintech" in p.domains and "remote" in p.locations


def test_must_haves_filter():
    e = engine()
    job = e.make_job(read_file(DATA / "jobs" / "j1_senior_backend_fintech.txt"))
    assert job.must_have == ["postgres", "python"]
    ranked = e.rank(job)
    assert ranked and all(r.passed_filters for r in ranked)
    assert ranked[0].candidate_id == "r01"
    assert "python" in ranked[0].why.lower()


def test_min_years_is_soft():
    e = engine()
    job = e.make_job("Backend engineer, Python, Postgres", must_have=[], min_years=10)
    ranked = {r.candidate_id: r for r in e.rank(job)}
    assert len(ranked) == 20  # nobody is dropped
    assert ranked["r03"].score > ranked["r02"].score  # 12 years beats 4 years
    assert "Below the required years" in ranked["r02"].why


def test_soft_must_have_and_synonyms():
    e = Engine(parser=RuleParser())
    fit = e.add_candidate("Ana Ruiz\nSenior Product Manager\nExperience\nAcme Payments, Senior Product Manager, 2017 - Present\n"
                          "- Owned the product roadmap for our SaaS payments app and ran A/B tests with engineers\n", cid="fit")
    stuffer = e.add_candidate("Bo Li\nProduct Analyst Intern\nExperience\nShopCo, Intern, Jun 2025 - Present\n- Helped with reports\n"
                              "Skills: product management, roadmapping, a/b testing, sql, user research, roadmapping, jira, agile",
                              cid="stuffer")
    job = e.make_job("Senior Product Manager\nRequirements: 6+ years of product management. Roadmap ownership, "
                     "experimentation, SQL.\nMust have: roadmapping, sql")
    ranked = e.rank(job)
    assert [r.candidate_id for r in ranked] == ["fit", "stuffer"]
    assert fit.profile.skill_evidence["roadmapping"] == 1.0 and stuffer.profile.skill_evidence["roadmapping"] == 0.35
    assert "sql" in ranked[0].why and "not removed" in ranked[0].why  # missing must-have lowers, does not drop
    assert stuffer.profile.seniority == "junior"
    assert job.profile.years == 6 and job.profile.seniority == "senior"


def test_years_from_dates_merge_overlaps():
    import datetime

    from jetty_match.parse import years_from_dates
    t = "Acme, Jan 2015 - Dec 2018\nBeta, Jun 2018 - Dec 2020\n"
    assert years_from_dates(t, datetime.date(2026, 1, 1)) == 6.0


def test_wrong_field_title_scores_lower():
    e = Engine(parser=RuleParser())
    e.add_candidate("Cy Park\nProduct Manager\nExperience\nHomeGoods Inc, Product Manager, 2016 - Present\n"
                    "- Managed packaging and SKU line for kitchen appliances sold in retail stores\n", cid="goods")
    e.add_candidate("Di Fox\nProduct Manager\nExperience\nAppCo, Product Manager, 2016 - Present\n"
                    "- Shipped features in our SaaS web app with engineers, sprint planning, user interviews\n", cid="soft")
    job = e.make_job("Senior Product Manager\nWe build a B2B SaaS platform. Work with engineers on app features.\n"
                     "Requirements: 5+ years in software product management")
    assert [r.candidate_id for r in e.rank(job)] == ["soft", "goods"]


def test_search_finds_fintech_pm():
    top = [r.candidate_id for r in engine().search("senior PM with fintech and AI", top_k=3)]
    assert "r07" in top


def test_eval_meets_floor():
    report = evaluate(k=5, engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    assert report["mean_precision"] >= 0.6


def test_adapters_and_import(tmp_path: Path):
    assert greenhouse([{"id": 1, "first_name": "A", "last_name": "B", "title": "Data Scientist"}])[0][1] == "A B"
    assert lever([{"id": "x", "name": "C", "headline": "PM", "tags": ["fintech"]}])[0][2].startswith("PM")
    assert ashby([{"id": "y", "name": "D", "location": {"locationSummary": "Remote"}}])[0][2] == "Remote"
    assert generic_records([{"name": "E", "resume_text": "python"}])[0] == ("1", "E", "python")
    f = tmp_path / "c.csv"
    f.write_text("id,name,resume_text\n7,Zed,Python developer\n")
    assert load_records(f) == [("7", "Zed", "Python developer")]
    j = tmp_path / "c.json"
    j.write_text(json.dumps({"candidates": [{"id": 8, "first_name": "Y", "last_name": "Z", "title": "PM"}]}))
    assert load_records(j, "greenhouse")[0][1] == "Y Z"


def test_api_flow():
    api.engine = Engine(parser=RuleParser())
    c = TestClient(api.app, base_url="http://localhost")
    assert c.get("/").status_code == 200
    jobs = c.post("/samples/load").json()["jobs"]
    res = c.post("/match", json={"text": jobs["j3_data_scientist_health"]}).json()["results"]
    assert res[0]["candidate_id"] in {"r13", "r15", "r20"}
    up = c.post("/candidates/upload", files=[("files", ("new.txt", b"Pat Doe\nPython engineer, 3 years", "text/plain"))])
    assert up.json()[0]["id"] == "new"
    assert c.get("/search", params={"q": "data scientist healthcare"}).json()[0]["candidate_id"] in {"r13", "r15", "r20"}


def test_workday_adapter(tmp_path: Path):
    f = tmp_path / "wd.csv"
    f.write_text("Candidate ID,Candidate Name,Current Job Title,Skills\nC-1,Ana Ruiz,Data Engineer,Python; Spark\n")
    assert load_records(f, "workday") == [("C-1", "Ana Ruiz", "Data Engineer\nPython; Spark")]


def test_decisions_via_api():
    c = TestClient(api.app, base_url="http://localhost")
    c.post("/samples/load")
    job = c.post("/match", json={"text": "Senior backend engineer. Python, Postgres."}).json()
    jid, app_id = job["job"]["id"], job["results"][0]["candidate_id"]
    assert c.post("/decisions", json={"job_id": jid, "application_id": app_id, "decision": "advance", "reviewer": ""}).status_code == 400
    d = c.post("/decisions", json={"job_id": jid, "application_id": app_id, "decision": "advance", "reviewer": "Pat"}).json()
    assert d["ai_score"] is not None
    assert c.post("/outcomes", json={"job_id": jid, "application_id": app_id, "outcome": "interviewed", "recorded_by": "Pat"}).status_code == 200
    assert c.get("/audit").json()[0]["action"] == "outcome"


def test_quality_gate_on_independent_trap_set():
    """The gate: precision@3 on eval_traps/ (written without reading the engine) must not drop."""
    from jetty_match.evaluate import GATE_P3, evaluate_traps
    rep = evaluate_traps(engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    assert rep["jobs_count"] == 8 and rep["resumes"] == 80
    assert rep["mean_precision"] >= GATE_P3, rep
    assert rep["traps_in_top"] <= 1, rep


def test_keyword_stuffing_flag():
    e = Engine(parser=RuleParser())
    e.add_candidate("Bo Li\nIntern\nExperience\nShopCo, Intern, Jun 2025 - Present\n- Helped with reports\nSkills: python, java, "
                    "sql, aws, docker, kubernetes, react, kafka, spark, airflow, terraform, postgres", cid="s")
    e.add_candidate("Ana Ruiz\nBackend Engineer\nExperience\nAcme, Backend Engineer, 2018 - Present\n- Built Python services on "
                    "Postgres and Kafka, deployed with Docker on AWS\n", cid="ok")
    res = {r.candidate_id: r for r in e.rank(e.make_job("Backend Engineer\nPython, Postgres, Kafka"))}
    assert res["s"].flags and "keyword list" in res["s"].flags[0]
    assert res["ok"].flags == []


def test_dev_set_does_not_regress():
    """eval_dev/ is the tuning set (held out from the gate); keep it from sliding back."""
    from jetty_match.evaluate import evaluate_traps
    rep = evaluate_traps(Path(__file__).resolve().parent.parent / "eval_dev", engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    assert rep["mean_precision"] >= 0.9 and rep["traps_in_top"] <= 1, rep


def test_level_words_and_year_ranges():
    from jetty_match.parse import parse_job, years_phrases
    assert years_phrases("Three to five years of React") == [3.0]
    assert parse_job("Frontend Engineer (Mid-Level)\nRequired: 3-5 years").seniority == "mid"
    assert parse_job("Software Engineer, New Grad\nRequired: CS degree").seniority == "junior"


def test_error_report_lists_misses():
    from jetty_match.evaluate import error_report
    rep = error_report(Path(__file__).resolve().parent.parent / "eval_dev", engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    for job in rep.values():
        for r in job["wrongly_in_top"]:
            assert r["rank"] <= 3 and r["grade"] < 2 and r["why"]
        for r in job["missed_strong_fits"]:
            assert r["rank"] > 3 and r["grade"] == 2


def test_old_skills_count_less():
    from jetty_match.parse import parse_resume
    p = parse_resume("Ana Ruiz\nBackend Engineer\nExperience\nAcme, Backend Engineer, 2020 - Present\n- Built Go services\n"
                     "Beta, Developer, 2008 - 2012\n- Wrote Java and Perl tools\n")
    assert p.skill_evidence["go"] == 1.0 and p.skill_evidence["java"] == 0.7


def test_duplicates_found_not_merged():
    e = Engine(parser=RuleParser())
    e.add_candidate("Ana Ruiz\nana.ruiz@example.com\nBackend Engineer at Acme, Python", cid="gh-1")
    e.add_candidate("Ana R.\nANA.RUIZ@example.com\nSenior backend engineer, Go", cid="lever-9")
    e.add_candidate("Bo Li\nDesigner\nFigma, prototyping, design systems at Studio", cid="x1")
    e.add_candidate("Bo Li\nDesigner\nFigma, prototyping, design systems at Studio", cid="x2")
    e.add_candidate("Bo Li\nAccountant\nGAAP, audits, month-end close", cid="x3")
    assert sorted(e.duplicates()) == [["gh-1", "lever-9"], ["x1", "x2"]]
    assert len(e.candidates) == 5


def test_candidate_detail_and_views_are_logged():
    c = TestClient(api.app, base_url="http://localhost")
    c.post("/samples/load")
    d = c.get("/candidates/r01", params={"actor": "Pat"}).json()
    assert d["profile"]["skill_evidence"] and "text" in d
    assert c.get("/candidates/duplicates").status_code == 200
    log = c.get("/audit").json()
    assert log[0]["action"] == "viewed_candidate" and log[0]["actor"] == "Pat"
    assert c.get("/candidates/nobody").status_code == 404


def test_search_filters():
    e = engine()
    all_ = e.search("python engineer", top_k=20)
    eng = e.search("python engineer", top_k=20, field="engineering", min_years=7)
    assert eng and len(eng) < len(all_)
    for r in eng:
        p = e.candidates[r.candidate_id].profile
        assert p.work_field == "engineering" and p.years >= 7
    assert all("remote" in e.candidates[r.candidate_id].profile.locations
               for r in e.search("engineer", location="Remote"))


def test_weights_override_per_request():
    c = TestClient(api.app, base_url="http://localhost")
    c.post("/samples/load")
    text = "Senior Backend Engineer\nPython, Postgres, Kafka"
    base = c.post("/match", json={"text": text}).json()["results"]
    sem_only = c.post("/match", json={"text": text, "weights": {"semantic": 1, "skills": 0, "titles": 0,
                                                              "seniority": 0, "field": 0}}).json()["results"]
    assert [r["score"] for r in base] != [r["score"] for r in sem_only]
    assert c.post("/match", json={"text": text, "weights": {"luck": 1}}).status_code == 400
    assert c.post("/match", json={"text": text}).json()["results"] == base  # defaults restored


def test_minilm_cache_without_model():
    from jetty_match.embed import MiniLMEmbedder
    calls = []

    class FakeModel:
        def encode(self, t, normalize_embeddings=True):
            calls.append(t)
            import array
            return array.array("d", [1.0, 0.0])

    m = MiniLMEmbedder.__new__(MiniLMEmbedder)
    m.model, m._cache = FakeModel(), {}
    assert m.embed("a") == m.embed("a") and len(calls) == 1


def test_dev2_does_not_regress():
    from jetty_match.evaluate import evaluate_traps
    rep = evaluate_traps(Path(__file__).resolve().parent.parent / "eval_dev2", engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    assert rep["mean_precision"] >= 0.8 and rep["traps_in_top"] <= 1, rep


def test_rediscover_uses_saved_pool_not_archived():
    c = TestClient(api.app, base_url="http://localhost")
    c.delete("/candidates", params={"actor": "t"})
    api.store.save_candidate("old-1", "Ana Ruiz", "Ana Ruiz\nBackend Engineer\nExperience\nAcme, Backend Engineer, "
                             "2018 - Present\n- Built Python services on Postgres", "lever:post-x")
    api.store.save_candidate("old-2", "Bo Li", "Bo Li\nDesigner\nExperience\nStudio, Designer, 2019 - Present\n- Figma",
                             "greenhouse:9")
    r = c.post("/rediscover", json={"text": "Backend Engineer\nPython, Postgres"}).json()
    assert r["results"][0]["candidate_id"] == "old-1" and r["results"][0]["source"] == "lever:post-x"
    r2 = c.post("/rediscover", json={"text": "Backend Engineer\nPython", "exclude_source": "lever:post-x"}).json()
    assert all(x["candidate_id"] != "old-1" for x in r2["results"])


def test_quality_gate_on_holdout():
    """The gate: a set never looked inside. Only aggregate numbers are shown, even on failure."""
    from jetty_match.evaluate import HOLDOUT, HOLDOUT_P3, evaluate_traps
    rep = evaluate_traps(HOLDOUT, engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    summary = {k: rep[k] for k in ("jobs_count", "resumes", "mean_precision", "traps_in_top")}
    assert rep["jobs_count"] == 10 and rep["resumes"] == 100, summary
    assert rep["mean_precision"] >= HOLDOUT_P3 and rep["traps_in_top"] <= 1, summary


def test_error_report_refuses_holdout():
    from jetty_match.evaluate import HOLDOUT, error_report
    with pytest.raises(ValueError):
        error_report(HOLDOUT)


def test_request_weights_do_not_touch_shared_engine():
    from jetty_match.engine import Weights
    e = engine()
    job = e.make_job("Backend Engineer\nPython, Postgres")
    saved, base = e.weights, [r.score for r in e.rank(job)]
    other = [r.score for r in e.rank(job, weights=Weights(1, 0, 0, 0, 0).normalized())]
    assert other != base and e.weights is saved and [r.score for r in e.rank(job)] == base


def test_identical_input_gives_identical_results():
    first = None
    for _ in range(100):
        e = engine()
        got = [(r.candidate_id, r.score, r.why) for r in e.rank(e.make_job("Backend Engineer\nPython, Postgres"))]
        first = first or got
        assert got == first


def test_ranking_does_not_depend_on_input_order():
    import random
    source = engine().candidates
    source_items = [(c.id, c.name, c.text) for c in source.values()] + [("tie-b", "Same Text", "Same Text\nDesigner"),
                                                                        ("tie-a", "Same Text", "Same Text\nDesigner")]
    expected = None
    for seed in range(10):
        items = source_items[:]
        random.Random(seed).shuffle(items)
        e = Engine(parser=RuleParser())
        for cid, name, text in items:
            e.add_candidate(text, name=name, cid=cid)
        got = [(r.candidate_id, r.score) for r in e.rank(e.make_job("Backend Engineer\nPython, Postgres"))]
        expected = expected or got
        assert got == expected


def test_labeled_sets_do_not_drift_with_the_calendar():
    """Scores on fixed documents must not change when a month passes ("present" roles grow by a month)."""
    import datetime as dt

    from jetty_match.evaluate import HOLDOUT, evaluate_traps
    a = evaluate_traps(HOLDOUT, engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    b = evaluate_traps(HOLDOUT)
    later = evaluate_traps(HOLDOUT, engine=Engine(parser=RuleParser(dt.date(2027, 6, 1))))
    assert (a["mean_precision"], a["traps_in_top"]) == (b["mean_precision"], b["traps_in_top"])
    assert later["resumes"] == a["resumes"]


def test_present_role_years_follow_the_given_date():
    import datetime as dt

    from jetty_match.parse import parse_resume
    text = "Ana Ruiz\nExperience\nBackend Engineer, Acme, Jan 2020 - Present\n- Python"
    assert parse_resume(text, dt.date(2026, 1, 1)).years < parse_resume(text, dt.date(2027, 1, 1)).years
