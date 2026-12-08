# Metrics

Every measured result, newest first. All data is made up unless it says real. A failed result stays listed. Rules marked "set before" were
committed before the run; "none" means the run was a measurement with no pass rule.

## Quality gate

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | Strong fits in the top 3, offline reader | Hidden set: 10 jobs, 100 resumes, never looked inside | 0.867, 1 trap resume in a top 3 | At least 0.86 and at most 1 trap (set before) | Pass |
| 2026-12-01 | Same | Same | 0.8, 2 traps: "present" jobs grew a month with no code change. Fixed by measuring as of a fixed date | Same | **Fail**, then fixed |
| 2026-11-20 | Same, first run as the gate | Same | 0.867, 1 trap | Same | Pass |

## Ranking, tuning sets (the engine was tuned on these, so they flatter it)

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | Strong fits in the top 3 | `eval_traps`, `eval_dev`, `eval_dev2` | 0.833, 1.0, 0.833 | 0.83 floor on `eval_traps` (set before) | Pass |
| 2026-12-04 | Strong fits in the top 10, and order quality (nDCG@10) | Same | All of them on all three; nDCG 0.967, 0.97, 0.909 | none | Measured |
| 2026-12-04 | Right job first, for one resume against all jobs | Sample set (12 resumes) | 12 of 12 | At least 10 of 12 (set before, commit 13be706) | Pass |
| 2026-12-04 | Same | The three tuning sets (100 strong fits) | 100 of 100 | none | Measured |
| 2026-11-21 | Same input gives the same ranking; input order does not matter | Sample set | Identical | Identical (set before) | Pass |

## Reading resumes with the model (Claude Haiku 5.5, billed)

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-12-03 | Level, field, years, skills | 30 labeled resumes | All 1.0; ranking 0.8 of 0.8 possible; $0.0302 | At least match the offline reader | Pass |
| 2026-12-03 | Same, earlier runs | Same | Crashed twice: a domain off the list, then a reply that was not JSON. Both fixed | Same | **Fail**, then fixed |
| 2026-12-03 | Same, first run | Same | Level 0.5, field 0.8: level not stated in the resumes, field words undefined. Fixed | Same | **Fail**, then fixed |
| 2026-12-03 | Offline reader on the same 30 | Same | Level 0.6, field 1.0, years 1.0, skills 0.952 | none | Measured |

The 30 resumes were also used to improve the model's instructions, so the 1.0 is not independent.

## Real files

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-11-22 | Read and rank, offline reader | 11 real resumes (9 are one person's), 2 real job posts | All read and ranked; 1 resume and both jobs missed title, level or years | All read | Pass for reading; **fail** for job fields |

No ranking has been graded on real applicants yet.

## Fairness (offline reader)

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | Scores change with name (8 names) or graduation year | 1,830 person-and-job pairs, four sets | No change | No change | Pass |
| 2026-12-04 | Same, first run | Same | Changed by up to 0.3 of 100: accented and non-English names were not recognized. Fixed | No change | **Fail**, then fixed |

## Speed and size

| Date | What | Data | Result | Rule | Pass |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | Memory, time | 10,000 short made-up resumes, one laptop | 0.31 GB; 32 s to read; ranking 1.2 s first, 0.2 s after | Under 2 GB (set before) | Pass |

## Security and supply chain

| Date | What | Result | Pass |
| --- | --- | --- | --- |
| 2026-12-04 | Secrets in the full history (gitleaks, 99 commits) | None found | Pass |
| 2026-12-04 | Known faults in the newest package versions (pip-audit) | None found | Pass |
| 2026-12-04 | Known faults in the pinned package versions (pip-audit) | 14 in 4 packages; needs Python 3.12 to fix | **Fail**, open |
| 2026-12-04 | Security review | 10 faults found and fixed, one critical (signing in could be skipped) | Fixed; see docs/security-review.md |

## Tests

226 automated tests, all passing on 2026-12-04 (`make test`). Also on GitHub for Python 3.9 and 3.12 on every push.
