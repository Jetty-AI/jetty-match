# Connecting an ATS

Each connector reads open jobs, active applications, candidates and resumes. It writes nothing unless you pass
`--write-back` (CLI) or `"write_back": true` (API), and then only a note with the score and reason (plus an Ashby
custom field if you set one). `--preview` shows the exact notes and an approval code; `--write-back --approve <code>`
sends only those notes, and the same note is never sent twice.

Keys are read from environment variables, one set per customer. Never commit them, paste them in chat, or print them.
Menu names below are a guide: vendors move settings around, so check the vendor's current help pages.

## Greenhouse (Harvest API)

1. In Greenhouse: Configure, Dev Center, API Credential Management, create a **Harvest** API key.
2. Give it read access to Jobs, Job Posts, Applications and Candidates. For write-back, also allow creating candidate
   notes (activity feed).
3. Set `JETTY_MATCH_GREENHOUSE_KEY`. For write-back, also set `JETTY_MATCH_GREENHOUSE_USER` to the Greenhouse user id
   the notes are posted as (On-Behalf-Of).
4. Try it: `jetty-match ats greenhouse` lists open jobs; `jetty-match ats greenhouse --job <id> --preview`.

## Lever

1. In Lever: Settings, Integrations and API, API Credentials, generate a key.
2. Allow read access to postings and opportunities (including resumes). For write-back, allow creating notes.
3. Set `JETTY_MATCH_LEVER_KEY`; optionally `JETTY_MATCH_LEVER_USER` (the user notes are posted as, `perform_as`).

## Ashby

1. In Ashby: Admin, Integrations, API Keys, create a key.
2. Permissions: Jobs read and Candidates read. For write-back, Candidates write.
3. Set `JETTY_MATCH_ASHBY_KEY`. To also write the score into a custom field on the application, create a number
   field in Ashby and set `JETTY_MATCH_ASHBY_FIELD` to its id.
4. Note: Ashby filters applications by creation time, so `--incremental` picks up new applications only. Run a full
   sync now and then to catch changed ones.

## Workable

1. In Workable: Settings, Integrations, Apps, generate an API access token.
2. Scopes: `r_jobs`, `r_candidates`; for write-back, `w_candidates`.
3. Set `JETTY_MATCH_WORKABLE_KEY` and `JETTY_MATCH_WORKABLE_URL=https://<your-subdomain>.workable.com/spi/v3`.
   For write-back, set `JETTY_MATCH_WORKABLE_USER` to the member id comments are posted as.

## Workday (report export)

Workday has no simple read API for this, so use a custom report:

1. Create an advanced custom report on job applications with one row per application and these columns (names can
   vary; the importer looks for common labels): Candidate ID, Candidate Name, Current Job Title, Current Company,
   Skills, Location, Experience, and Resume Text if your tenant exposes it.
2. Filter it to one job requisition, run it, and export as CSV (or JSON via the report's web service).
3. `jetty-match rank job.txt --import report.csv --format workday`

## Behavior common to all connectors

- **Paging:** every list endpoint is paged until the end.
- **Rate limits:** on 429 or 502 to 504 the request is retried up to 3 times, waiting as long as `Retry-After` says
  (at most 30 seconds), else 1, 2 and 4 seconds.
- **Incremental sync:** `--incremental` fetches only applications changed since the last sync for that job, and ranks
  them against the saved pool so scores stay comparable.
- **Webhooks:** `POST /webhooks/<ats>` re-ranks a job incrementally in the background when the ATS reports a new or
  changed application. Set `JETTY_MATCH_WEBHOOK_SECRET`; calls must carry an HMAC-SHA256 of the body (Greenhouse's
  `Signature: sha256 <hex>`, or `X-Jetty-Signature: <hex>`). Webhooks never write back. Only the Greenhouse format
  has a test; check the others against a sandbox.
- **Audit:** every sync, write-back and decision is written to the hash-chained audit log (`GET /audit/verify`).

## Testing without an account

`jetty-match mock-ats --port 8100` runs mock Greenhouse, Lever, Ashby and Workable servers with the sample resumes.
They copy the request and response shapes above. They are not the real services: check against a sandbox before a
customer goes live.
