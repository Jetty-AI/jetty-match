# Security review, 2026-12-04

The server, sign-in, file reading, ATS connectors, database, exports, web page and Docker files were read, and each suspected fault was
tried on a temporary local server with made-up data. Done by Claude, not an outside security firm.

## Fixed, each with a test in `tests/test_security.py`

| Severity | What could happen | Fix |
| --- | --- | --- |
| **Critical** | With sign-in on, anyone who could reach the server could read the audit log and every candidate without a token, by sending a crafted `Host` header | Sign-in now checks the real path, not one rebuilt from the header |
| **High** | With sign-in off (the default on a laptop), a website open in the same browser could read every candidate, record decisions or archive people | Without a token, only our own page at `localhost` or an IP address is answered |
| **High** | If an ATS download redirected to another site, the ATS API key was sent there too. The same could happen with a "next page" link | The key never leaves the ATS's own site |
| **Medium** | A candidate id containing `../` made `eval-kit` write files outside its folder | Ids are encoded in file names |
| **Medium** | Text starting with `=` in a CSV export could run as a spreadsheet formula | Such text is shown as text |
| **Medium** | A Docker image built in a working folder would have included real data, tokens and `.env` | `.dockerignore` added |
| **Low** | Other users of the same computer could read a new database or backup | New files are private to the user. Existing files keep their permissions: run `chmod 600 jetty_match.db` |
| **Low** | A job text of 40,000 blank lines kept the server busy for 20 seconds | Pattern corrected; same results |
| **Low** | An odd webhook signature gave a server error | Refused as a bad signature |
| **Low** | Another site could show our page inside its own and trick a click | Framing is refused |

## Open

| What | Why it is open |
| --- | --- |
| With sign-in off and `--host 0.0.0.0`, anyone on the network can read every candidate | Allowed, but `serve` now prints a warning. The Docker file does this inside the container; `docker-compose.yml` exposes it only to the same computer |
| If the tokens file is deleted or moved, sign-in turns off | Documented behavior; keep the file with the database |
| A resume can contain text aimed at the model | The model has no tools, and every quote must be in the document, but a resume can still make false claims, as it can to a person |
| A very large or hostile PDF or Word file can use a lot of memory | No size limit is set, so that nothing a user uploads is cut |
| The Docker image runs as the root user | Docker is not on this laptop, so a change could not be tested |
| 14 known faults in 4 pinned packages (`starlette`, `python-multipart`, `anyio`, `pytest`), found 2026-12-04 | The fixed `starlette` does not run on Python 3.9, which this laptop has. Until then the GitHub check "pinned versions" fails on purpose. An install on Python 3.10 or newer without the lock file gets the newest versions, which had no known faults on 2026-12-04 |
| No encryption of the database file, and no TLS in the server | Use disk encryption, and a proxy with TLS on a network |
