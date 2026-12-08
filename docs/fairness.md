# Fairness checks and human review

JJ Match ranks and explains. A named person makes every decision. These tools help that person, and the
customer, see whether the process treats groups differently. They are prompts to look closer, not legal findings,
and they do not replace an independent bias audit where the law requires one.

## What the engine does not use

The score uses skills, titles, level, years, field and text similarity. The name, email and web addresses are removed before text similarity.
Photos, gender, age, race, ethnicity, disability and any group data a customer uploads are not used. Group data is used only in the
reports below. Some resume content can still act as a proxy (see "Proxies").

## Group data

The customer decides whether to provide group data and which columns. Upload a CSV with `application_id` and any
columns (`POST /groups`). The data is stored in the local database and used only for these reports.

## Reports

| Report | Endpoint | What it shows |
| --- | --- | --- |
| Decisions by group | `GET /reports/bias?attribute=<column>` | Share of each group that people advanced |
| AI ranking by group | `GET /reports/ranking-bias?attribute=<column>&job_id=<id>&top_n=10` | Share of each group in the AI's top N, before any decision |
| Possible proxies | `GET /reports/proxies?job_id=<id>` | Every uploaded column, worst first, by how much the AI ranking differs |
| Disagreements | `GET /reports/disagreements` | Where people advanced a low-ranked or rejected a top-ranked candidate, with reasons |

Each group report shows the selection rate and the impact ratio: the group's rate divided by the highest group's rate.
For combined groups, join columns with a comma: `attribute=gender,age_band`. A ratio below 0.8 is flagged, following the four-fifths guideline. Every report run is written to the audit log.
All reports export as CSV with `format=csv`.

## Reading the numbers

- `rate_low` and `rate_high` give the range the true rate is likely in (95%). If two groups' ranges overlap a lot, the difference may be chance.
- `small_group` marks groups under 30 people. A group of 3 can swing from 0% to 67% with two decisions.
- The ranking report and the decision report answer different questions: does the AI rank groups differently, and
  do people decide differently. Look at both.
- A flag means look at the individual cases and the reasons, starting with the disagreement report.

## Name and age swap tests

`jetty-match fairness-check --jobs <folder> --resumes <folder>` scores every resume again under eight different names, from several
languages, and with a graduation year of 1985 or 2015. Scores should not change; it exits with an error if any does. It runs on made-up
resumes in the automatic tests. With `--model` it checks the model reader too, which is billed and has not been measured.

On 2026-12-04 it found that accented and non-English names were not recognized and moved scores by up to 0.3 of 100. That is fixed, and
all 1,830 made-up person-and-job pairs now give identical scores. This tests one kind of unfairness. It does not show the ranking is free of bias.

## Proxies

Some resume facts can stand in for protected traits: school, zip code, graduation year (age), gaps (caregiving),
names of clubs or associations. To check one, add it as a column in the group CSV (for example `grad_year_bucket` or
`zip3`) and run `GET /reports/proxies`. If the ranking differs by that column, review which scoring parts drive it.

## Human review tools

- **Blind review:** hides names in the review list.
- **Reason codes:** each decision can carry a fixed reason code, so reasons can be counted.
- **Audit log:** decisions, outcomes, views, searches, syncs, write-backs and report runs, hash-chained so edits are
  detectable (`GET /audit/verify`).
- **Candidate data requests:** export everything held about one person, or archive them on request.
