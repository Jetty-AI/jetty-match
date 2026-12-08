import pytest
from fastapi.testclient import TestClient

from jetty_match import api, auth


@pytest.fixture
def tokens(tmp_path, monkeypatch):
    monkeypatch.setenv("JETTY_MATCH_TOKENS_FILE", str(tmp_path / "tokens.json"))
    return {r: auth.add_token(f"{r.title()} Person", r) for r in auth.ROLES}


def h(t):
    return {"Authorization": f"Bearer {t}"}


def test_off_without_tokens(tmp_path, monkeypatch):
    monkeypatch.setenv("JETTY_MATCH_TOKENS_FILE", str(tmp_path / "none.json"))
    assert TestClient(api.app, base_url="http://localhost").get("/candidates").status_code == 200


def test_roles_and_signed_in_actor(tokens):
    c = TestClient(api.app, base_url="http://localhost")
    assert c.get("/").status_code == 200 and c.get("/health").json()["auth"] is True
    assert c.get("/candidates").status_code == 401
    assert c.get("/candidates", headers=h("jm_wrong")).status_code == 401
    assert c.get("/candidates", headers=h(tokens["viewer"])).status_code == 200
    assert c.post("/samples/load", headers=h(tokens["viewer"])).status_code == 403
    assert c.post("/samples/load", headers=h(tokens["recruiter"])).status_code == 200
    job = c.post("/match", json={"text": "Backend engineer, Python"}, headers=h(tokens["recruiter"])).json()
    d = c.post("/decisions", headers=h(tokens["recruiter"]), json={
        "job_id": job["job"]["id"], "application_id": job["results"][0]["candidate_id"],
        "decision": "advance", "reviewer": "Someone Else"}).json()
    assert d["reviewer"] == "Recruiter Person"  # the token owner, not the typed name
    assert c.get("/audit", headers=h(tokens["recruiter"])).status_code == 403
    log = c.get("/audit", headers=h(tokens["admin"])).json()
    assert log[0]["actor"] == "Recruiter Person"


def test_token_file_holds_hashes_only(tokens):
    text = auth.tokens_path().read_text()
    assert all(t not in text for t in tokens.values())
