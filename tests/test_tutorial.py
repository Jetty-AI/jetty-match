"""Every command in docs/ats-tutorial.md runs as written, against the mock server."""
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_ats_tutorial_commands(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = str(s.getsockname()[1])
    text = (ROOT / "docs/ats-tutorial.md").read_text()
    run = f'PYTHONPATH="{ROOT}" "{sys.executable}" -c "from jetty_match.cli import main; main()"'
    steps = [c.strip().replace(".venv/bin/jetty-match", run).replace("8100", port) for c in re.findall(r"```bash\n(.*?)```", text, re.S)]
    assert len(steps) == 5

    def sh(cmd):
        r = subprocess.run(cmd, shell=True, cwd=tmp_path, capture_output=True, text=True, timeout=60, check=False)
        assert r.returncode == 0, r.stderr
        return r.stdout

    server = subprocess.Popen("exec env " + steps[0], shell=True, cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/openapi.json", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        assert sh(steps[1]).startswith("1000\t")
        assert " 1. " in sh(steps[2])
        preview = sh(steps[3])
        assert "nothing was sent" in preview
        send = steps[4].replace("CODE", preview.split()[-1])
        assert sh(send).startswith("Sent 7 notes. 0 were")
        assert sh(send).startswith("Sent 0 notes. 7 were")
    finally:
        server.terminate()
        server.wait(10)
