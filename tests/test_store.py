import pytest

from jetty_match.store import Store


@pytest.fixture
def store(tmp_path):
    s = Store(str(tmp_path / "s.db"))
    for i in range(1, 11):
        s.save_score({"ats": "lever", "job_id": "j", "application_id": f"a{i}", "score": 50 + i,
                      "passed_filters": True, "why": "x"})
    return s


def test_decision_needs_a_person(store):
    with pytest.raises(ValueError):
        store.decide("j", "a1", "advance", "  ")
    with pytest.raises(ValueError):
        store.decide("j", "a1", "auto-hire", "Pat")
    d = store.decide("j", "a1", "advance", "Pat", "strong backend")
    assert d["ai_score"] == 51
    assert store.audit_log()[0]["actor"] == "Pat"


def test_latest_decision_wins_and_nothing_is_deleted(store):
    store.decide("j", "a1", "reject", "Pat")
    store.decide("j", "a1", "advance", "Lee")
    assert [d["decision"] for d in store.decisions("j")] == ["advance"]
    assert store.db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 2


def test_bias_report_selection_rates(store):
    store.load_groups("application_id,group\n" + "\n".join(
        f"a{i},{'A' if i <= 5 else 'B'}" for i in range(1, 11)), actor="admin")
    for i in range(1, 11):  # A: 4 of 5 advanced, B: 2 of 5 advanced
        adv = (i <= 4) or (i in (6, 7))
        store.decide("j", f"a{i}", "advance" if adv else "reject", "Pat")
    rep = store.bias_report("group", "j")
    g = {x["group"]: x for x in rep["groups"]}
    assert g["A"]["selection_rate"] == 0.8 and g["B"]["selection_rate"] == 0.4
    assert g["B"]["impact_ratio"] == 0.5 and g["B"]["flag"] is True
    assert g["A"]["flag"] is False
    assert "group,decided" in Store.to_csv(rep["groups"])


def test_outcomes_feed_training_rows(store):
    store.decide("j", "a3", "advance", "Pat")
    store.record_outcome("j", "a3", "interviewed", "Pat")
    store.record_outcome("j", "a3", "hired", "Pat")
    with pytest.raises(ValueError):
        store.record_outcome("j", "a3", "promoted", "Pat")
    row = next(r for r in store.training_rows() if r["application_id"] == "a3")
    assert row == {"job_id": "j", "application_id": "a3", "ai_score": 53, "decision": "advance",
                   "interviewed": True, "hired": True, "furthest_outcome": "hired"}


def test_pool_survives_restart_and_archive_keeps_rows(tmp_path):
    path = str(tmp_path / "p.db")
    s = Store(path)
    s.save_candidate("c1", "Ana", "Python engineer", "upload")
    s.save_candidate("c2", "Bo", "Designer", "upload")
    assert [c["id"] for c in Store(path).active_candidates()] == ["c1", "c2"]
    assert s.archive_candidates("Pat") == 2
    assert Store(path).active_candidates() == []
    assert s.db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0] == 2
    s.save_candidate("c1", "Ana", "Python engineer", "upload")
    assert [c["id"] for c in s.active_candidates()] == ["c1"]


def test_audit_chain_detects_edits(store):
    store.decide("j", "a1", "advance", "Pat", reason_code="strong_skills_fit")
    store.record_outcome("j", "a1", "interviewed", "Pat")
    assert store.verify_audit()["ok"] is True
    store.db.execute("UPDATE audit_log SET actor='Mallory' WHERE id=1")
    v = store.verify_audit()
    assert v["ok"] is False and v["first_bad_id"] == 1


def test_old_database_migrates_additively(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.executescript("CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL, "
                     "action TEXT NOT NULL, detail TEXT NOT NULL);"
                     "INSERT INTO audit_log (ts, actor, action, detail) VALUES (1, 'old', 'match', '{}');")
    db.commit()
    s = Store(path)
    s.audit("new", "match", {})
    v = s.verify_audit()
    assert v == {"ok": True, "checked": 1, "unchained": 1}
    assert [r["actor"] for r in s.audit_log()] == ["new", "old"]


def test_reason_codes_are_checked(store):
    with pytest.raises(ValueError):
        store.decide("j", "a1", "reject", "Pat", reason_code="strong_skills_fit")
    assert store.decide("j", "a1", "reject", "Pat", reason_code="level_mismatch")["reason_code"] == "level_mismatch"


def test_ranking_bias_at_top_n(store):
    store.load_groups("application_id,group\n" + "\n".join(f"a{i},{'A' if i % 2 else 'B'}" for i in range(1, 11)), "admin")
    rep = store.ranking_bias_report("group", "j", top_n=4)  # top 4 scores: a10, a9, a8, a7
    g = {x["group"]: x for x in rep["groups"]}
    assert g["A"]["in_top"] == 2 and g["B"]["in_top"] == 2 and not g["A"]["flag"] and not g["B"]["flag"]
    assert store.ranking_bias_report("group", "j", top_n=1)["groups"][0]["flag"] is True  # A has 0 of the top 1


def test_person_data_request(store):
    store.save_candidate("a1", "Ana", "Python", "upload")
    store.decide("j", "a1", "advance", "Pat")
    d = store.person_data("a1")
    assert d["candidates"][0]["name"] == "Ana" and len(d["scores"]) == 1 and len(d["decisions"]) == 1
    assert any(r["action"] == "decision" for r in d["audit_log"])
    store.archive_person("a1", "Pat", "candidate asked")
    assert store.active_candidates() == [] and len(store.person_data("a1")["candidates"]) == 1


def test_disagreements(store):
    # scores a1..a10 are 51..60, so a10 ranks 1st and a1 ranks 10th
    store.decide("j", "a10", "reject", "Pat", "no work authorization", "location_or_authorization")
    store.decide("j", "a1", "advance", "Lee", "strong referral", "referral")
    store.decide("j", "a5", "advance", "Lee")
    rows = {r["application_id"]: r for r in store.disagreements("j")}
    assert set(rows) == {"a10", "a1"}
    assert rows["a10"]["kind"] == "rejected_top_ranked" and rows["a10"]["ai_rank"] == 1
    assert rows["a1"]["kind"] == "advanced_low_ranked" and rows["a1"]["label_grade"] == 2


def test_retention_archives_old_only(store):
    store.save_candidate("old", "Old", "x", "upload")
    store.db.execute("UPDATE candidates SET ts = ts - 400*86400 WHERE id='old'")
    store.save_candidate("new", "New", "y", "upload")
    assert store.apply_retention(365, "admin") == 1
    assert [c["id"] for c in store.active_candidates()] == ["new"]
    assert store.db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0] == 2


def test_eval_kit_from_outcomes(store, tmp_path):
    import json

    from jetty_match.engine import Engine
    from jetty_match.evaluate import evaluate_traps
    from jetty_match.parse import RuleParser
    store.save_job("j", "Backend Engineer", "Backend Engineer\nPython, Postgres", "api")
    texts = {f"a{i}": f"Person {i}\nBackend Engineer\nExperience\nAcme, Backend Engineer, 2018 - Present\n- "
             + ("Built Python services on Postgres" if i <= 3 else "Ran the office") for i in range(1, 11)}
    for k, t in texts.items():
        store.save_candidate(k, k, t, "api")
        store.decide("j", k, "advance" if k in ("a1", "a2", "a3") else "reject", "Pat")
    store.record_outcome("j", "a1", "hired", "Pat")
    store.record_outcome("j", "a2", "interviewed", "Pat")
    n = store.export_eval_kit(str(tmp_path / "kit"))
    assert n == {"jobs": 1, "resumes": 10}
    assert json.loads((tmp_path / "kit" / "labels.json").read_text()) == {"j": {"a1": 2, "a2": 1}}
    rep = evaluate_traps(tmp_path / "kit", Engine(parser=RuleParser()))
    assert rep["jobs_count"] == 1 and rep["mean_precision"] == 1.0


def test_backup_and_restore(store, tmp_path):
    store.decide("j", "a1", "advance", "Pat")
    r = store.backup(str(tmp_path / "b.db"), "admin")
    assert r["integrity_ok"]
    restored = Store(str(tmp_path / "b.db"))
    assert restored.decisions("j")[0]["application_id"] == "a1"
    assert restored.verify_audit()["ok"]


def test_audit_detects_removed_newest_row(store):
    store.audit("a", "x", {})
    store.audit("a", "y", {})
    assert store.verify_audit()["ok"]
    store.db.execute("DELETE FROM audit_log WHERE id=(SELECT MAX(id) FROM audit_log)")
    v = store.verify_audit()
    assert v["ok"] is False and "newest" in v["reason"]


def test_reupload_keeps_old_resume(store):
    store.save_candidate("c", "Ana", "old resume", "upload")
    store.save_candidate("c", "Ana", "old resume", "upload")
    store.save_candidate("c", "Ana", "new resume", "upload")
    d = store.person_data("c")
    assert d["candidates"][0]["text"] == "new resume"
    assert [v["text"] for v in d["candidate_versions"]] == ["old resume"]


def test_audit_chain_survives_threads_and_processes(tmp_path):
    import subprocess
    import sys
    import threading
    path = str(tmp_path / "race.db")
    s = Store(path)
    errors = []

    def work(n):
        for i in range(40):
            try:
                s.audit("t", "x", {"n": n, "i": i})
                s.verify_audit() if i % 10 == 0 else None
            except Exception as e:  # noqa: BLE001
                errors.append(repr(e))
    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-5)
    code = "import sys; from jetty_match.store import Store; s = Store(sys.argv[1]); [s.audit('p', 'y', {'i': i}) for i in range(40)]"
    try:
        procs = [subprocess.Popen([sys.executable, "-c", code, path]) for _ in range(2)]
        threads = [threading.Thread(target=work, args=(n,)) for n in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert [p.wait(timeout=60) for p in procs] == [0, 0]
    finally:
        sys.setswitchinterval(old)
    assert errors == []
    v = s.verify_audit()
    assert v["ok"] is True and v["checked"] == 240


def test_changes_are_audited_with_old_and_new(store):
    import json
    store.save_candidate("x", "Ana", "first", "upload")
    store.save_candidate("x", "Ana", "second", "upload")
    d = json.loads(store.audit_log()[0]["detail"])
    assert d["old_text_sha256"] and d["old_text_sha256"] != d["new_text_sha256"]
    store.decide("j", "a1", "hold", "Pat")
    store.decide("j", "a1", "advance", "Pat")
    d = json.loads(store.audit_log()[0]["detail"])
    assert d["old_decision"] == "hold" and d["decision"] == "advance"
