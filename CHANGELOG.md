# Changelog

## 0.3.0 (unreleased, on branch v0.2-hitl-ui)

All measured results: [METRICS.md](METRICS.md).

Built, not proven: quality is measured on synthetic sets only. It has not been run on real resumes or against a live
ATS account.

### Matching quality
- Hold-out gate (`eval_holdout/`, 10 jobs, 100 resumes, never looked inside): precision@3 0.867, 1 trap in the top 3.
  This is the number to quote. The sets below were also used for tuning.
- Trap set (`eval_traps/`, 8 jobs, 80 resumes), the gate until the hold-out set existed: precision@3 0.833 (was 0.458 before
  this release on the same set), traps in the top 3: 1 (was 10). Part of the gain after 0.708 came from two titles
  seen as gate misses; the rest came from changes made on the tuning sets.
- Tuning sets, also written apart from the engine: `eval_dev/` (7 jobs, 70 resumes) 1.0 with 0 traps (saturated);
  `eval_dev2/` (8 jobs incl. operations, people, finance, sales; 80 resumes) 0.833 with 0 traps (was 0.583 and 2).
- Standard skill and title lists instead of exact words.
- Skills weighted by evidence (used in a role, claimed in a summary, only listed) and by recency.
- Soft must-haves and required years: they lower the score and are named in the reason.
- Years from date ranges; level and field read from both sides; software-context check; overqualification for junior roles.
- Keyword-list flag for reviewers. Rank error report: `python -m jetty_match.evaluate --errors`.

### ATS
- Workable connector. Retries with backoff on 429 and 502 to 504. Incremental sync. Write-back preview.
- Lever score-band tags (opt-in). Background rank jobs. Signed webhooks (Greenhouse format tested).

### People decide
- Web UI: decision buttons with reason codes, outcomes, blind review mode, a readout of how the job was understood.
- Hash-chained audit log with verify and CSV export. Fairness check on top-N rankings as well as on decisions.
- Data requests for one person: export everything held, or archive.
- Candidate pool kept across restarts; Clear archives instead of deleting.
- Access tokens with viewer, recruiter and admin roles; the signed-in person is the recorded actor.
- Disagreement report, likely-duplicate detection, retention archive, backups with integrity check.
- Customer eval kit: a labeled set built from recorded outcomes, to measure on real hiring history.
- Web UI: weight sliders, ATS job picker, candidate detail with skill evidence, search filters.
- Docs: install, connectors, scoring, fairness, API reference, draft candidate notice.

### Ranking tools
- The score is shown as points that add up, people can be compared side by side, and the points are saved with each decision.
- Details show the resume line behind each skill and the years, and what to ask about. Rankings can be printed or saved as PDF.
- `jobs-for` finds the best jobs for one resume. The quality report adds recall@10 and nDCG@10.
- A five-minute ATS tutorial that needs no account.
- Fixed: with a model key, saved resumes were read and billed again at every restart, and those calls were not recorded.

### Fairness
- Names in any alphabet are recognized. Before, accented and non-English names could move a score by up to 0.3 of 100.
- `fairness-check` scores every resume under other names and graduation years. It runs in the automatic tests.
- Combined groups, a report of columns that may stand in for a protected trait, and a flag on resumes that were hard to read.
- Group reports show the likely range of each rate and mark small groups.

### Security
- Fixed a way to skip sign-in, and nine other faults. See docs/security-review.md.
- Without a token, the server answers only at localhost or an IP address.

### Upgrades
- The database stores its version and upgrades itself, all or nothing. See UPGRADING.md.

## 0.1.0
- First version: parsing, hybrid ranking, search, CLI, API, web UI, Greenhouse, Lever and Ashby connectors with mocks,
  decisions, outcomes, bias report, audit log.
