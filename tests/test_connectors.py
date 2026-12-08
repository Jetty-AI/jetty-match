"""Connectors against the mock ATS servers, through the same HTTP shapes the real APIs use."""
import pytest
from fastapi.testclient import TestClient

from jetty_match.connectors import AtsError, Http, get_connector, sync_and_rank
from jetty_match.connectors.mock_ats import build_app
from jetty_match.engine import Engine
from jetty_match.parse import RuleParser
from jetty_match.store import Store

BASE = {"greenhouse": "http://testserver/greenhouse/v1", "lever": "http://testserver/lever/v1",
        "ashby": "http://testserver/ashby", "workable": "http://testserver/workable/spi/v3"}
JOB = {"greenhouse": "1000", "lever": "post-j1_senior_backend_fintech", "ashby": "ab-job-j1_senior_backend_fintech",
       "workable": "WK0"}


class MockHttp(Http):
    """Routes the connector's requests into the mock app instead of the network."""

    def __init__(self, app):
        self.client = TestClient(app)
        self.calls = []

    def request(self, method, url, key=None, params=None, body=None, headers=None):
        h = dict(headers or {})
        if key:
            import base64
            assert "Authorization" not in h
            h["Authorization"] = "Basic " + base64.b64encode(f"{key}:".encode()).decode()
        self.calls.append((method, url))
        r = self.client.request(method, url, params=params, json=body, headers=h)
        return r.status_code, {k.lower(): v for k, v in r.headers.items()}, r.content


@pytest.fixture
def mock():
    app = build_app()
    return app, MockHttp(app)


def approved_write(c, job, **kw):
    """Preview, then send with that preview's approval code."""
    import tempfile
    store = Store(tempfile.mktemp(suffix=".db"))
    preview = sync_and_rank(c, job, Engine(parser=RuleParser()), store=store)
    return sync_and_rank(c, job, Engine(parser=RuleParser()), write_back=True, store=store,
                         approval=preview[0]["approval_code"], **kw)


def conn(name, http, **kw):
    return get_connector(name, key="test-key", base_url=BASE[name], http=http, on_behalf_of="42", **kw)


@pytest.mark.parametrize("ats", ["greenhouse", "lever", "ashby", "workable"])
def test_lists_jobs_with_paging(ats, mock):
    _, http = mock
    jobs = conn(ats, http).list_jobs()
    assert len(jobs) == 3
    assert any("Python" in j.text for j in jobs)


@pytest.mark.parametrize("ats", ["greenhouse", "lever", "ashby", "workable"])
def test_pulls_applications_and_resumes(ats, mock):
    _, http = mock
    apps = conn(ats, http).list_applications(JOB[ats])
    assert len(apps) == 7  # more than one page of 3
    assert all(a.resume_text and "SYNTHETIC" in a.resume_text for a in apps)
    assert {a.name for a in apps} >= {"Avery Quinn", "Jordan Lake"}


@pytest.mark.parametrize("ats", ["greenhouse", "lever", "ashby", "workable"])
def test_rank_is_read_only_by_default(ats, mock, tmp_path):
    app, http = mock
    store = Store(str(tmp_path / "t.db"))
    rows = sync_and_rank(conn(ats, http), JOB[ats], Engine(parser=RuleParser()), store=store)
    assert rows[0]["name"] == "Avery Quinn"
    assert app.state.notes == []
    assert all(m == "GET" for m, _ in http.calls) or ats == "ashby"  # Ashby reads are POSTs by design
    assert store.audit_log()[0]["action"] == "ats_rank"


@pytest.mark.parametrize("ats", ["greenhouse", "lever", "ashby", "workable"])
def test_write_back_posts_score_note(ats, mock, monkeypatch):
    app, http = mock
    monkeypatch.setenv("JETTY_MATCH_ASHBY_FIELD", "field-1")
    rows = approved_write(conn(ats, http), JOB[ats])
    assert len(app.state.notes) == len(rows) == 7
    assert all("A person makes the decision" in n[2] for n in app.state.notes)
    if ats == "ashby":
        assert len(app.state.fields) == 7


def test_missing_key_is_clear(monkeypatch):
    monkeypatch.delenv("JETTY_MATCH_LEVER_KEY", raising=False)
    with pytest.raises(AtsError, match="JETTY_MATCH_LEVER_KEY"):
        get_connector("lever")


def test_bad_key_is_rejected(mock):
    _, http = mock
    with pytest.raises(AtsError):
        get_connector("lever", key="", base_url=BASE["lever"], http=http)


def test_greenhouse_note_needs_user(mock):
    _, http = mock
    c = get_connector("greenhouse", key="k", base_url=BASE["greenhouse"], http=http)
    c.on_behalf_of = None
    with pytest.raises(AtsError, match="user id"):
        approved_write(c, "1000")


def test_retries_after_rate_limit(mock):
    app, http = mock
    app.state.rate_limit_once.add("/workable/spi/v3/jobs")
    c = conn("workable", http)
    waits = []
    c.sleep = waits.append
    assert len(c.list_jobs()) == 3
    assert waits == [1.0]


def test_gives_up_after_max_retries(mock):
    _, http = mock

    class Always429(MockHttp):
        def request(self, *a, **k):
            return 429, {"retry-after": "0"}, b""

    c = conn("lever", Always429(build_app()))
    c.sleep = lambda s: None
    with pytest.raises(AtsError, match="429"):
        c.list_jobs()


def test_preview_note_is_what_write_back_sends(mock):
    app, http = mock
    rows = sync_and_rank(conn("lever", http), JOB["lever"], Engine(parser=RuleParser()))
    assert app.state.notes == [] and all(r["note"].startswith("JJ Match score") for r in rows)
    approved_write(conn("lever", http), JOB["lever"])
    assert sorted(n[2] for n in app.state.notes) == sorted(r["note"] for r in rows)


@pytest.mark.parametrize("ats", ["greenhouse", "lever", "ashby", "workable"])
def test_incremental_sync_fetches_only_changes(ats, mock, tmp_path):
    import time
    app, http = mock
    store = Store(str(tmp_path / "inc.db"))
    first = sync_and_rank(conn(ats, http), JOB[ats], Engine(parser=RuleParser()), store=store, incremental=True)
    assert len(first) == 7
    app.state.updated["r02"] = time.time() + 5  # one application changes after the first sync
    calls_before = len(http.calls)
    second = sync_and_rank(conn(ats, http), JOB[ats], Engine(parser=RuleParser()), store=store, incremental=True)
    assert [r["name"] for r in second] == ["Jordan Lake"]
    # ranked against the saved pool, so the score matches a full run
    full = {r["name"]: r["score"] for r in first}
    assert second[0]["score"] == full["Jordan Lake"]
    assert len(http.calls) - calls_before < 15  # far fewer calls than a full pull


def test_lever_score_band_tags(mock, monkeypatch):
    app, http = mock
    monkeypatch.setenv("JETTY_MATCH_LEVER_TAGS", "1")
    rows = approved_write(conn("lever", http), JOB["lever"])
    tags = {f["lever"]: f["tags"][0] for f in app.state.fields}
    assert len(tags) == 7
    top = rows[0]
    assert tags[top["application_id"]].startswith("JJ Match")


def test_background_rank_job(monkeypatch):
    import time

    from jetty_match import api
    app = build_app()
    monkeypatch.setenv("JETTY_MATCH_LEVER_KEY", "k")
    monkeypatch.setenv("JETTY_MATCH_LEVER_URL", BASE["lever"])
    import jetty_match.connectors.base as base
    monkeypatch.setattr(base, "Http", lambda: MockHttp(app))
    c = TestClient(api.app, base_url="http://localhost")
    jid = c.post("/ats/rank/background", json={"ats": "lever", "job_id": JOB["lever"]}).json()["id"]
    for _ in range(100):
        st = c.get(f"/jobs/{jid}").json()
        if st["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert st["status"] == "done", st
    assert len(st["result"]) == 7
    assert c.get("/jobs/nope").status_code == 404


def test_webhook_signed_triggers_incremental_rank(monkeypatch):
    import hashlib
    import hmac
    import json
    import time

    from jetty_match import api
    app = build_app()
    monkeypatch.setenv("JETTY_MATCH_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setenv("JETTY_MATCH_GREENHOUSE_KEY", "k")
    monkeypatch.setenv("JETTY_MATCH_GREENHOUSE_URL", BASE["greenhouse"])
    monkeypatch.setenv("JETTY_MATCH_GREENHOUSE_USER", "1")
    import jetty_match.connectors.base as base
    monkeypatch.setattr(base, "Http", lambda: MockHttp(app))
    c = TestClient(api.app, base_url="http://localhost")
    body = json.dumps({"action": "new_candidate_application",
                       "payload": {"application": {"id": 1, "jobs": [{"id": 1000}]}}}).encode()
    assert c.post("/webhooks/greenhouse", content=body, headers={"Signature": "sha256 bad"}).status_code == 401
    sig = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    r = c.post("/webhooks/greenhouse", content=body, headers={"Signature": f"sha256 {sig}"}).json()
    jid = r["queued"]["id"]
    for _ in range(100):
        st = c.get(f"/jobs/{jid}").json()
        if st["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert st["status"] == "done", st
    assert app.state.notes == []  # webhooks never write back


def test_rejected_key_is_a_clear_error(mock):
    _, http = mock

    class NoAuth(MockHttp):
        def request(self, method, url, key=None, params=None, body=None, headers=None):
            h = {k: v for k, v in (headers or {}).items() if k.lower() != "authorization"}
            r = self.client.request(method, url, params=params, json=body, headers=h)
            return r.status_code, {k.lower(): v for k, v in r.headers.items()}, r.content

    for ats in ("greenhouse", "lever", "workable"):
        c = get_connector(ats, key="k", base_url=BASE[ats], http=NoAuth(build_app()))
        with pytest.raises(AtsError, match="401"):
            c.list_jobs()


def test_ashby_failure_reply_is_an_error(mock):
    _, http = mock
    c = conn("ashby", http)
    with pytest.raises(AtsError, match="failed"):
        c._rpc("no.such.method", {})


def test_workable_needs_a_url(monkeypatch):
    monkeypatch.delenv("JETTY_MATCH_WORKABLE_URL", raising=False)
    c = get_connector("workable", key="k")
    with pytest.raises(AtsError, match="JETTY_MATCH_WORKABLE_URL"):
        c.list_jobs()


def test_no_send_without_the_exact_approval_and_no_double_send(mock, tmp_path):
    app, http = mock
    store = Store(str(tmp_path / "w.db"))
    c = conn("lever", http)
    code = sync_and_rank(c, JOB["lever"], Engine(parser=RuleParser()), store=store)[0]["approval_code"]
    for bad in (None, "wrong"):
        with pytest.raises(AtsError, match="approval code"):
            sync_and_rank(c, JOB["lever"], Engine(parser=RuleParser()), write_back=True, store=store, approval=bad)
    other = sync_and_rank(conn("lever", http), "post-j2_senior_pm_fintech_ai", Engine(parser=RuleParser()), store=store)
    assert other[0]["approval_code"] != code
    with pytest.raises(AtsError, match="approval code"):
        sync_and_rank(c, "post-j2_senior_pm_fintech_ai", Engine(parser=RuleParser()), write_back=True, store=store, approval=code)
    assert app.state.notes == []
    for _ in range(2):
        sync_and_rank(c, JOB["lever"], Engine(parser=RuleParser()), write_back=True, store=store, approval=code)
    assert len(app.state.notes) == 7
