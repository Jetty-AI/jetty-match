# Where candidate data goes

Every place JJ Match stores candidate data or sends it off the computer, read from the code on 2026-12-04 (version 0.3.0).
If a path is not listed here, the code does not have it. Re-check this page when a connector, model or storage path changes.

## Stored on your computer

| What | Where | Set by | Notes |
| --- | --- | --- | --- |
| Candidates, jobs, scores, decisions, outcomes, audit log, model facts and model call records | One SQLite file, `jetty_match.db` in the folder you run from | `JETTY_MATCH_DB` | `store.py`. People are archived, never deleted: `retention` and the archive request set a flag and write an audit entry |
| Access tokens | `jetty_match_tokens.json` | `JETTY_MATCH_TOKENS_FILE` | `auth.py`. Only a hash of each token is stored. With no tokens file, sign-in is off |
| Backups | The path you give `jetty-match backup` | the command | A copy of the database, checked after copying |
| Evaluation kit | The folder you give `jetty-match eval-kit` | the command | Holds real resume and job text from your own hiring history |
| Proof sheet | `real_data/proof/grading.csv` | `proof --sheet` | Refuses any path git would track |
| Real-model test results | `real_data/real-model-test/` | fixed | Made-up test documents only; ignored by git |

## Sent off your computer

| What is sent | To | When | Notes |
| --- | --- | --- | --- |
| The full text of each resume or job read | Anthropic's API | Only when `ANTHROPIC_API_KEY` is set, or `JETTY_MATCH_PARSER=model` | `extract.py`, `ClaudeModel`. Billed per call. Each call is recorded locally with its size and cost, and the same text is not sent again while the model and instructions are unchanged |
| Requests for jobs and applications | Your ATS (Greenhouse, Lever, Ashby, Workable) | Only when that ATS key is set and you run `ats` or `/ats/...` | `connectors/base.py`. Read only |
| Ranking notes written back to applications | Your ATS | Only with `--write-back` plus the approval code from a preview of those exact notes | A note is never sent twice; each send is in the audit log |
| Nothing (download only) | Hugging Face, to fetch the `all-MiniLM-L6-v2` model | Only with `JETTY_MATCH_EMBEDDER=minilm` and the optional `embeddings` extra | `embed.py`. Text is embedded on your computer |

## Received

| What | From | Notes |
| --- | --- | --- |
| ATS webhooks | Your ATS, at `/webhooks/{ats}` | Off unless `JETTY_MATCH_WEBHOOK_SECRET` is set; each must carry a matching signature and is written to the audit log |
| Uploads and API calls | The web page and API | The server listens on `127.0.0.1` (this computer only) unless started with another `--host` |

## Not present

No telemetry, analytics, crash reporting or email. Nothing is sent to the JJ Match authors.
