# JJ Match

An open-source job matching engine you can run next to your ATS (Greenhouse, Lever, Ashby, Workday exports).
It ranks resumes against a job, says in plain words why each person matched, and lets recruiters search the
candidate pool in natural language ("senior PM with fintech and AI").

![JJ Match web UI ranking sample resumes](docs/screenshot.jpg)

Status: 0.3 in development, built and not yet proven on real resumes. Data is kept in one local SQLite file.
Measured on synthetic labeled sets only; see [CHANGELOG.md](CHANGELOG.md) for the numbers.

**Try it in seconds:** `make demo` runs on fictional data and saves nothing. See [what works today and what is coming](docs/what-works-today.md).

## What it does not do

- It does not decide. A person advances, holds or rejects; nothing is rejected automatically.
- It has not been proven on real applicants. Every quality figure is on made-up resumes: [METRICS.md](METRICS.md).
- It sends no email and writes nothing to your ATS unless you approve the exact notes.
- It does not claim to be free of bias or compliant with any law.

## Run it

**On a Mac, without typing commands:** download the code, then double-click `start.command`. The first start installs what it needs and takes
a minute or two. The page opens in your browser; click **Load sample data**. Close the black window to stop.

Needs Python 3.9 or newer and `make`. No account or key is needed to try it.

```bash
git clone https://github.com/Jetty-AI/jetty-match.git
```

```bash
cd jetty-match && make run
```

That creates `.venv`, installs the package and opens the server at http://127.0.0.1:8000.
Or with Docker:

```bash
docker compose up --build
```

## How to test on localhost

1. `make run`, then open http://127.0.0.1:8000.
2. Click **Load sample data**. This loads 20 synthetic resumes and 3 synthetic jobs (all fictional).
3. Pick a sample job (for example "senior backend fintech") and click **Rank candidates**.
   Each row shows a score from 0 to 100, the reason, and which job skills the person has or lacks.
   Rows marked "fails must-haves" are missing a required skill.
4. Type a search such as `senior PM with fintech and AI` and press Enter.
5. Try your own files: click **Clear**, choose PDF, DOCX or TXT resumes, click **Upload resumes**, paste a job and rank.
6. Check ranking quality: `make eval`. The quality gate is the hold-out set in `eval_holdout/` (10 jobs, 100
   synthetic resumes with keyword stuffers, wrong-field titles, synonym fits, seniority and years traps), written
   apart from the engine and never tuned on. It prints precision@3 on strong fits and how many traps reach the
   top 3. Tuning sets: `eval_traps/`, `eval_dev/`, `eval_dev2/`. The small set in `jetty_match/sample_data/` is a smoke test only.
7. Run the tests: `make test`.

From the command line:

```bash
.venv/bin/jetty-match rank jetty_match/sample_data/jobs/j1_senior_backend_fintech.txt --resumes jetty_match/sample_data/resumes --top 5
```

```bash
.venv/bin/jetty-match search "data scientist healthcare" --resumes jetty_match/sample_data/resumes
```

```bash
.venv/bin/jetty-match rank job.txt --import export.json --format greenhouse
```

With curl, while the server runs:

```bash
curl -s -X POST localhost:8000/samples/load > /dev/null && curl -s -X POST localhost:8000/match -H 'Content-Type: application/json' -d '{"text":"Senior backend engineer. Python, Postgres, Kafka, AWS. Must have: Python", "top_k": 3}'
```

```bash
curl -s "localhost:8000/search?q=senior%20PM%20with%20fintech%20and%20AI&top_k=3"
```

## API (main endpoints; all 35 are in [docs/api.md](docs/api.md))

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/health` | parser, embedder and pool size |
| POST | `/candidates` | add one resume as text `{text, name?, id?}` |
| POST | `/candidates/upload` | upload PDF, DOCX or TXT files (`files`) |
| GET / DELETE | `/candidates` | list or clear the pool |
| POST | `/samples/load` | load the synthetic sample set |
| POST | `/match` | rank the pool for a job `{text, must_have?, min_years?, top_k?}` |
| POST | `/match/upload` | same, with a job file |
| GET | `/search?q=` | natural-language search |

Try the ATS part with no account: [docs/ats-tutorial.md](docs/ats-tutorial.md). Find jobs for one resume:
`.venv/bin/jetty-match jobs-for resume.pdf --jobs folder-of-jobs`. Disagree with a ranking? See [docs/challenge-a-ranking.md](docs/challenge-a-ranking.md).

Interactive docs at http://127.0.0.1:8000/docs. How scoring works: [docs/scoring.md](docs/scoring.md). Install: [docs/install.md](docs/install.md). ATS setup: [docs/connectors.md](docs/connectors.md). Full API: [docs/api.md](docs/api.md). Fairness: [docs/fairness.md](docs/fairness.md).

## How matching works

1. **Parse.** Each resume and job becomes typed fields: skills with evidence, titles, years, level, field,
   industries, education and locations. Without an API key an offline parser does this. With `ANTHROPIC_API_KEY`
   set and `pip install -e ".[llm]"`, Claude Haiku reads the text and its answers are mapped onto the same lists.
2. **Standard lists.** Skills and titles map to `jetty_match/taxonomy.py`, so "roadmap ownership" and
   "roadmapping" are one skill, and "PM" is a product manager in the product field.
3. **Score.** Skills by evidence (used in a role, claimed in a summary, only listed), field, text similarity,
   level and title, with weights you can change per ranking. Must-haves, required years, overqualification for
   junior roles and "lists but does not show" lower the score and are named in the reason; nobody is dropped
   unless you ask for hard must-haves.
4. **Explain.** Every result gets a plain-words reason built only from what was parsed. Nothing is made up.

Full detail, including a measured guide to reading a score: [docs/scoring.md](docs/scoring.md).

## ATS connectors (Greenhouse, Lever, Ashby, Workable)

Live connectors use each vendor's official API: Greenhouse Harvest, Lever, Ashby and Workable. They pull open jobs,
active applications, candidates and resumes, then rank. They are **read-only by default**. With `--write-back` and the approval code from `--preview`
they post the score and reason as a note (Greenhouse candidate note, Lever opportunity note, Ashby candidate note,
plus an Ashby custom field if `JETTY_MATCH_ASHBY_FIELD` is set). They never move, reject or email anyone.

One key per customer, from the environment:

| ATS | Key | Also needed for write-back |
| --- | --- | --- |
| Greenhouse | `JETTY_MATCH_GREENHOUSE_KEY` (Harvest) | `JETTY_MATCH_GREENHOUSE_USER` (On-Behalf-Of user id) |
| Lever | `JETTY_MATCH_LEVER_KEY` | `JETTY_MATCH_LEVER_USER` (perform_as, optional) |
| Ashby | `JETTY_MATCH_ASHBY_KEY` | `JETTY_MATCH_ASHBY_FIELD` (optional custom field id) |
| Workable | `JETTY_MATCH_WORKABLE_KEY` (Bearer token) and `JETTY_MATCH_WORKABLE_URL` (https://<subdomain>.workable.com/spi/v3) | `JETTY_MATCH_WORKABLE_USER` (member id) |

```bash
.venv/bin/jetty-match ats lever
```

```bash
.venv/bin/jetty-match ats lever --job <posting id>
```

Try them with no real account against the bundled mock servers:

```bash
.venv/bin/jetty-match mock-ats --port 8100
```

```bash
JETTY_MATCH_LEVER_KEY=mock .venv/bin/jetty-match ats lever --base-url http://127.0.0.1:8100/lever/v1 --job post-j2_senior_pm_fintech_ai
```

The mocks copy the request and response shapes the connectors use (Basic auth, paging, signed file URLs).
They are tested against the mocks, not yet against live accounts. Check against a sandbox before a customer goes live.

File exports still work: `jetty_match/adapters.py` maps CSV/JSON exports (generic, Greenhouse, Lever, Ashby).

## A person decides

The AI ranks and explains. Decisions are recorded by a named person and stored with the AI score at that moment,
so the two can be compared. Everything lands in a local SQLite file (`JETTY_MATCH_DB`, default `jetty_match.db`);
rows are never deleted, and a changed decision is a new row.

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/decisions` | `{job_id, application_id, decision: advance/reject/hold, reviewer, reason}` |
| POST | `/outcomes` | `{job_id, application_id, outcome: screened/interviewed/offered/hired/declined/withdrew, recorded_by}` |
| GET | `/outcomes/export?format=csv` | one row per scored application with decision and outcome, for training a future model |
| POST | `/groups` | CSV upload: `application_id` plus any group columns the customer chooses to provide |
| GET | `/reports/bias?attribute=group&format=csv` | selection rate per group and the ratio to the highest group (four-fifths guideline flag) |
| GET | `/audit` | audit log of rankings, decisions, outcomes and reports |
| POST | `/ats/rank` | `{ats, job_id, write_back}` |

The bias report is a prompt for a person to look closer, not a legal finding. Small groups give unstable rates.
Security: [docs/security-review.md](docs/security-review.md) lists the faults found and what stays open (no certification is claimed).
Measured results and limits: [docs/model-card.md](docs/model-card.md). Design: [docs/design.md](docs/design.md).
Known problems: [KNOWN_ISSUES.md](KNOWN_ISSUES.md). Upgrading: [UPGRADING.md](UPGRADING.md).

## Tests

`make test` runs 226 automated tests in about 25 seconds, with no key and no network. `make eval` runs the quality gate.
Every result and its date: [METRICS.md](METRICS.md). Version history and what is new: [CHANGELOG.md](CHANGELOG.md).

## Layout

```
jetty_match/  parse.py  embed.py  engine.py  ingest.py  adapters.py  api.py  cli.py  evaluate.py  web/
jetty_match/sample_data/  resumes/ (20 synthetic)  jobs/ (3 synthetic)  labels.json
tests/        scripts/make_sample_data.py
```

## Learn more

On openjetty.ai, by Ajay Jetty:

- [How JJ Match works: architecture, scoring, guardrails and every result](https://www.openjetty.ai/products/jj-match)

Blog posts:

- [JJ Match: reads jobs and resumes, and never guesses a level](https://www.openjetty.ai/blog/jj-match-reads-jobs-and-never-guesses-level)

## Contact

Questions and security reports: hello@openjetty.ai. See [SECURITY.md](SECURITY.md).

## License

Apache-2.0. See [LICENSE](LICENSE).
