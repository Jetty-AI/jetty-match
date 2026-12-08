# ATS tutorial: five minutes, no account needed

You will list jobs, rank the applicants and send approved notes to a pretend Greenhouse on your own computer. Everyone in it is
fictional. First install JJ Match: see [install.md](install.md).

**1. Start the pretend ATS.** Leave it running.

```bash
.venv/bin/jetty-match mock-ats --port 8100
```

**2. In a second terminal, list the open jobs.** The key can be any word here.

```bash
JETTY_MATCH_GREENHOUSE_KEY=practice .venv/bin/jetty-match ats greenhouse --base-url http://127.0.0.1:8100/greenhouse/v1
```

**3. Rank the applicants for the first job.** Nothing is written to the ATS.

```bash
JETTY_MATCH_GREENHOUSE_KEY=practice .venv/bin/jetty-match ats greenhouse --base-url http://127.0.0.1:8100/greenhouse/v1 --job 1000
```

**4. See the exact notes that could be sent.** The last line gives an approval code.

```bash
JETTY_MATCH_GREENHOUSE_KEY=practice .venv/bin/jetty-match ats greenhouse --base-url http://127.0.0.1:8100/greenhouse/v1 --job 1000 --preview
```

**5. Send those notes.** Replace `CODE` with your approval code.

```bash
JETTY_MATCH_GREENHOUSE_USER=1 JETTY_MATCH_GREENHOUSE_KEY=practice .venv/bin/jetty-match ats greenhouse --base-url http://127.0.0.1:8100/greenhouse/v1 --job 1000 --write-back --approve CODE
```

**6. Run step 5 again.** Nothing is sent a second time.

Next: [connect your own ATS](connectors.md). Use a test account first.
