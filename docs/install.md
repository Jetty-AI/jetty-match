# Installing JJ Match

## On a laptop (Python 3.9 or newer)

```bash
git clone https://github.com/Jetty-AI/jetty-match.git && cd jetty-match && make run
```

Then open http://127.0.0.1:8000. `make test` runs the tests and `make eval` prints ranking quality.

Optional extras:

- Claude Haiku parsing: `.venv/bin/pip install -e ".[llm]"` and set `ANTHROPIC_API_KEY`.
- Local MiniLM embeddings: `.venv/bin/pip install -e ".[embeddings]"` and set `JETTY_MATCH_EMBEDDER=minilm`
  (downloads a small model the first time).

## With Docker

```bash
docker compose up --build
```

The compose file binds to 127.0.0.1 only and limits the container to 2 CPUs.

## On a server

Turn on sign-in before anyone else uses it: create a token per person.

```bash
.venv/bin/jetty-match token add --name "Pat Lee" --role recruiter
```

The token is shown once; only its hash is stored (`JETTY_MATCH_TOKENS_FILE`, default `./jetty_match_tokens.json`).
Once any token exists, every request needs it, and the audit log records the token owner. Roles: viewer (read),
recruiter (rank, upload, decide, ATS), admin (also reports, audit log, group data, data requests). Still run it on a
private network or behind a proxy with TLS: there is no single sign-on yet.

Without a token, the server answers only at `localhost` or an IP address, and only to its own page. This stops other websites
open in the same browser from reading candidates. A server with a name, such as `match.company.com`, needs a token.

- Data: one SQLite file, set with `JETTY_MATCH_DB` (default `./jetty_match.db`). Back it up like any database file.
  Rows are never deleted by the app; archiving marks them.
- Keys: set ATS keys as environment variables from your secret store. See [connectors.md](connectors.md).
- One worker is enough for a single team; the engine runs in process.

## Several customers

Keep each customer fully separate: one install (or container) per customer, each with its own database file
(`JETTY_MATCH_DB`), its own token file (`JETTY_MATCH_TOKENS_FILE`) and its own ATS keys. Nothing is shared between
installs, so one customer can never see another's data. A shared multi-customer hosted version is on the roadmap
and is not built.

## Settings

| Variable | What it does |
| --- | --- |
| `JETTY_MATCH_DB` | SQLite file path |
| `JETTY_MATCH_PARSER` | `rules` forces the offline parser |
| `ANTHROPIC_API_KEY`, `JETTY_MATCH_LLM_MODEL` | Claude parsing (optional) |
| `JETTY_MATCH_EMBEDDER` | `tfidf` (default) or `minilm` |
| `JETTY_MATCH_<ATS>_KEY`, `_URL`, `_USER` | ATS connector settings |
| `JETTY_MATCH_ASHBY_FIELD` | Ashby custom field id for the score |
