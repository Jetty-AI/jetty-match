"""Reading real file formats, the command line, and the real HTTP client."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from jetty_match import cli
from jetty_match.connectors.base import Http
from jetty_match.ingest import read_bytes, read_file


def _pdf_with_text(text: str) -> bytes:
    """A minimal one-page PDF with a text stream, built by hand (no PDF library needed to write it)."""
    lines = text.split("\n")
    ops = "BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(f"({ln}) Tj T*" for ln in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(ops)} >>\nstream\n{ops}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def test_reads_pdf():
    text = read_bytes("cv.pdf", _pdf_with_text("Ana Ruiz\nBackend Engineer\nPython and Postgres"))
    assert "Ana Ruiz" in text and "Postgres" in text


def test_reads_docx(tmp_path):
    import docx
    d = docx.Document()
    for line in ["Bo Li", "Product Designer", "Figma and prototyping"]:
        d.add_paragraph(line)
    p = tmp_path / "cv.docx"
    d.save(p)
    text = read_file(p)
    assert text.splitlines()[0] == "Bo Li" and "Figma" in text


def test_reads_text_with_bad_bytes():
    assert "Ana" in read_bytes("cv.txt", b"Ana \xff Ruiz")


def test_cli_rank_search_parse_eval(capsys):
    cli.main(["rank", "jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt", "--resumes", "jetty_match/sample_data/resumes", "--top", "3"])
    out = capsys.readouterr().out
    assert out.splitlines()[0].strip().startswith("1. Avery Quinn")
    cli.main(["search", "senior PM with fintech and AI", "--resumes", "jetty_match/sample_data/resumes", "--json", "--top", "2"])
    assert json.loads(capsys.readouterr().out)[0]["name"] == "Drew Hart"
    cli.main(["parse", "jetty_match/sample_data/resumes/r01_avery.txt"])
    assert json.loads(capsys.readouterr().out)["work_field"] == "engineering"
    cli.main(["eval"])
    assert json.loads(capsys.readouterr().out)["k"] == 5


def test_cli_import_workday(tmp_path, capsys):
    f = tmp_path / "wd.csv"
    f.write_text("Candidate ID,Candidate Name,Current Job Title,Experience\n"
                 "C-1,Ana Ruiz,Backend Engineer,Built Python services on Postgres 2018 - Present\n")
    cli.main(["rank", "jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt", "--import", str(f), "--format", "workday", "--json"])
    assert json.loads(capsys.readouterr().out)[0]["candidate_id"] == "C-1"


def test_cli_ops_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JETTY_MATCH_DB", str(tmp_path / "c.db"))
    monkeypatch.setenv("JETTY_MATCH_TOKENS_FILE", str(tmp_path / "t.json"))
    cli.main(["token", "add", "--name", "Pat Lee", "--role", "admin"])
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1].startswith("jm_") and "jm_" not in (tmp_path / "t.json").read_text()
    cli.main(["retention", "--days", "365", "--actor", "Pat"])
    assert "Nothing was deleted" in capsys.readouterr().out
    cli.main(["backup", str(tmp_path / "b.db"), "--actor", "Pat"])
    assert "Integrity check: ok" in capsys.readouterr().out
    cli.main(["eval-kit", "--out", str(tmp_path / "kit")])
    assert "Wrote 0 jobs" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["ats", "lever", "--preview", "--write-back", "--job", "x", "--base-url", "http://127.0.0.1:9"])


class _Handler(BaseHTTPRequestHandler):
    calls = []

    def do_GET(self):  # noqa: N802
        _Handler.calls.append(self.headers.get("Authorization"))
        if len(_Handler.calls) == 1:
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.end_headers()
            return
        body = json.dumps({"ok": True, "q": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_real_http_client_auth_params_and_retry():
    from jetty_match.connectors.base import Connector
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = Connector(key="secret-key", base_url=f"http://127.0.0.1:{server.server_port}", http=Http())
        c.sleep = lambda s: None
        _, data = c._json("GET", "/x", params={"a": 1})
        assert data == {"ok": True, "q": "/x?a=1"}
        assert len(_Handler.calls) == 2 and _Handler.calls[1].startswith("Basic ")
        status, _, _ = Http().request("GET", f"http://127.0.0.1:{server.server_port}/y")
        assert status == 200
    finally:
        server.shutdown()


def test_cli_ats_errors_are_plain(monkeypatch, capsys):
    monkeypatch.delenv("JETTY_MATCH_LEVER_KEY", raising=False)
    with pytest.raises(SystemExit) as e:
        cli.main(["ats", "lever"])
    assert e.value.code == 2 and "JETTY_MATCH_LEVER_KEY" in capsys.readouterr().err


def _plain_error(capsys, argv, words):
    """The command exits 2 with one line on stderr naming the problem, and ranks nothing."""
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    out, err = capsys.readouterr()
    assert e.value.code == 2 and out == "" and len(err.strip().splitlines()) == 1 and words in err, (out, err)


@pytest.mark.parametrize("text", ["", " \n\t\n"])
def test_cli_rank_empty_job_file(tmp_path, capsys, text):
    (tmp_path / "job.txt").write_text(text)
    _plain_error(capsys, ["rank", str(tmp_path / "job.txt"), "--resumes", "jetty_match/sample_data/resumes"],
                 "the job file is empty")


def test_cli_rank_empty_job_file_with_must_have(tmp_path, capsys):
    (tmp_path / "job.txt").write_text("")
    _plain_error(capsys, ["rank", str(tmp_path / "job.txt"), "--must-have", "python",
                          "--resumes", "jetty_match/sample_data/resumes"], "the job file is empty")


def test_cli_rank_no_resumes_in_folder(tmp_path, capsys):
    (tmp_path / "r").mkdir()
    _plain_error(capsys, ["rank", "jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt", "--resumes", str(tmp_path / "r")],
                 f"no resumes found in {tmp_path / 'r'}")


def test_cli_rank_no_resumes_in_import(tmp_path, capsys):
    (tmp_path / "none.json").write_text("[]")
    _plain_error(capsys, ["rank", "jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt", "--import", str(tmp_path / "none.json")],
                 f"no resumes found in {tmp_path / 'none.json'}")


@pytest.mark.parametrize("query", ["", "   "])
def test_cli_search_empty(capsys, query):
    _plain_error(capsys, ["search", query, "--resumes", "jetty_match/sample_data/resumes"], "the search is empty")


def test_cli_rank_is_logged(tmp_path, monkeypatch, capsys):
    from jetty_match.store import Store
    db = str(tmp_path / "log.db")
    monkeypatch.setenv("JETTY_MATCH_DB", db)
    cli.main(["rank", "jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt", "--resumes", "jetty_match/sample_data/resumes", "--top", "1"])
    cli.main(["search", "python engineer", "--resumes", "jetty_match/sample_data/resumes", "--top", "1"])
    assert [r["action"] for r in Store(db).audit_log()] == ["search", "rank"]


def test_docx_keeps_tables_links_and_headers(tmp_path):
    import docx
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "Header line"
    para = d.add_paragraph("Before link ")
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), d.part.relate_to("https://example.com", RT.HYPERLINK, is_external=True))
    run, t = OxmlElement("w:r"), OxmlElement("w:t")
    t.text = "Linked portfolio"
    run.append(t)
    link.append(run)
    para._p.append(link)
    d.add_table(1, 2).rows[0].cells[1].text = "Python in a table"
    p = tmp_path / "t.docx"
    d.save(p)
    text = read_file(p)
    assert "Header line" in text and "Before link Linked portfolio" in text and text.count("Python in a table") == 1


def test_demo_prints_the_same_figures_every_day(capsys):
    from jetty_match import demo
    demo.run()
    out = capsys.readouterr().out
    assert "Jordan Lake (71.4 of 100)" in out and "About 8.9 years" in out


def test_sample_data_ships_inside_the_package():
    from jetty_match.evaluate import DATA
    assert DATA.parent.name == "jetty_match" and len(list((DATA / "resumes").glob("*.txt"))) == 20


def test_serve_opens_the_page_once_ready(tmp_path):
    """Starts the real server; the stand-in browser writes down the address it was given."""
    import socket
    import subprocess
    import sys
    import time
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = str(s.getsockname()[1])
    seen = tmp_path / "opened"
    browser = tmp_path / "browser"
    browser.write_text(f'#!/bin/sh\necho "$1" > "{seen}"\n')
    browser.chmod(0o755)
    import os
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    cmd = [sys.executable, "-c", "from jetty_match.cli import main; main()", "serve", "--open", "--port", port]
    server = subprocess.Popen(cmd, cwd=tmp_path, env=dict(os.environ, BROWSER=str(browser), PYTHONPATH=str(root)),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if seen.exists() and seen.read_text().strip():
                break
            time.sleep(0.1)
        assert seen.read_text().strip() == f"http://127.0.0.1:{port}"
        busy = subprocess.run(cmd, cwd=tmp_path, capture_output=True, timeout=30, check=False)
        assert busy.returncode != 0
    finally:
        server.terminate()
        server.wait(10)
