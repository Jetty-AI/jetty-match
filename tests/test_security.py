"""Faults found in the 2026-12-04 security review (docs/security-review.md). Each fault's test fails on the code before its fix."""
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from jetty_match import api, auth
from jetty_match.connectors.base import AtsError, Http
from jetty_match.connectors.workable import WorkableConnector
from jetty_match.parse import RuleParser
from jetty_match.store import Store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JETTY_MATCH_TOKENS_FILE", str(tmp_path / "tokens.json"))
    monkeypatch.setattr(api, "store", Store(str(tmp_path / "s.db")))
    return TestClient(api.app, base_url="http://localhost", raise_server_exceptions=False)


@pytest.mark.parametrize("host", ["x/docs?", "x/health?", "x/webhooks/?", "x/docs#"])
def test_host_header_cannot_skip_sign_in(client, host):
    auth.add_token("Pat", "viewer")
    for path in ("/audit", "/candidates", "/people/a1/data"):
        assert client.get(path, headers={"Host": host}).status_code == 401


def test_without_sign_in_other_websites_are_refused(client):
    assert client.get("/candidates", headers={"Host": "evil.example"}).status_code == 403
    for origin in ("https://evil.example", "null", "http://localhost:9999"):
        assert client.post("/samples/load", headers={"Origin": origin}).status_code == 403
        assert client.post("/people/a1/archive", data={"actor": "x", "reason": "y"}, headers={"Origin": origin}).status_code == 403


@pytest.mark.parametrize("host", ["localhost", "localhost:8000", "127.0.0.1:8000", "[::1]:8000", "192.168.1.20:8000"])
def test_without_sign_in_our_own_page_works(client, host):
    assert client.get("/candidates", headers={"Host": host, "Origin": f"http://{host}"}).status_code == 200
    assert client.get("/candidates", headers={"Host": host}).status_code == 200


def test_with_sign_in_a_named_server_works(client):
    token = auth.add_token("Pat", "viewer")
    h = {"Host": "match.example.com", "Authorization": f"Bearer {token}"}
    assert client.get("/candidates", headers=h).status_code == 200


def test_page_cannot_be_framed(client):
    assert client.get("/").headers["x-frame-options"] == "DENY"


def test_odd_webhook_signature_is_refused(client, monkeypatch):
    monkeypatch.setenv("JETTY_MATCH_WEBHOOK_SECRET", "s")
    assert client.post("/webhooks/greenhouse", headers={"X-Jetty-Signature": b"\xe9"}, content=b"{}").status_code == 401


def test_ids_cannot_write_outside_the_eval_kit(tmp_path):
    s = Store(str(tmp_path / "s.db"))
    bad = "../../escaped"
    s.save_candidate(bad, "Sam", "text", "api")
    s.save_job("../job", "t", "job text", "api")
    for a in (bad, "b", "c", "d", "e"):
        s.record_outcome("../job", a, "hired", "Pat")
    assert s.export_eval_kit(str(tmp_path / "out" / "kit")) == {"jobs": 1, "resumes": 1}
    written = {p.name for p in tmp_path.rglob("*.txt")}
    assert written == {p.name for p in (tmp_path / "out" / "kit").rglob("*.txt")} == {"..%2Fjob.txt", "..%2F..%2Fescaped.txt"}


def test_csv_text_is_not_run_as_a_formula():
    out = Store.to_csv([{"reason": "=HYPERLINK(1)", "score": -1.5}])
    assert out.splitlines()[1] == "'=HYPERLINK(1),-1.5"


def test_new_database_and_backup_are_private(tmp_path):
    s = Store(str(tmp_path / "s.db"))
    s.backup(str(tmp_path / "b.db"), "Pat")
    assert [stat.S_IMODE((tmp_path / n).stat().st_mode) for n in ("s.db", "b.db")] == [0o600, 0o600]


def test_api_key_stays_with_the_ats():
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Authorization")))
            self.send_response(200 if self.path == "/end" else 302)
            if self.path != "/end":
                other = "localhost" if self.path == "/away" else "127.0.0.1"
                self.send_header("Location", f"http://{other}:{self.server.server_port}/end")
            self.end_headers()

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        Http().request("GET", base + "/same", key="k")
        Http().request("GET", base + "/away", key="k")
    finally:
        server.shutdown()
    assert [bool(a) for _, a in seen] == [True, True, True, False]
    with pytest.raises(AtsError):
        Http().request("GET", "file:///etc/hosts")


def test_next_page_on_another_site_gets_no_key():
    calls = []

    class Fake:
        def request(self, method, url, **kw):
            calls.append(url)
            pages = ['"https://www.workable.com/spi/v3/p2"', '"https://evil.example/p3"', "null"]
            return 200, {}, ('{"jobs": [], "paging": {"next": %s}}' % pages[len(calls) - 1]).encode()

    c = WorkableConnector(key="k", base_url="https://acme.workable.com/spi/v3", http=Fake())
    with pytest.raises(AtsError, match="another site"):
        list(c._paged("/jobs", "jobs"))
    assert len(calls) == 2


def test_blank_lines_do_not_stall_job_reading():
    started = time.monotonic()
    RuleParser().parse("\n" * 40000, kind="job")  # took 20 seconds before the fix
    assert time.monotonic() - started < 5
    assert RuleParser().parse("Engineer\n\n  Level: senior", kind="job").seniority == "senior"
