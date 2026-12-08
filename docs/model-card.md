# Model card

**What it is:** JJ Match 0.3 ranks resumes for one job and gives the reasons. It is a ranking aid for recruiters.
**Not for:** deciding without a person, rejecting people automatically, or ranking people for anything but a job.

## How a resume is read

| Reader | When | What it does |
| --- | --- | --- |
| Offline | No model key is set (default) | Word patterns and lists in `parse.py` and `taxonomy.py` |
| Model | A model key is set | Claude Haiku 5.5 returns typed facts, each with a quote that must be in the resume |

Both give the same kind of facts, and the same formula scores them: [scoring.md](scoring.md). No model decides the score.

## Measured results

Every set is made up and labeled by one rater. **Nothing has been measured on real applicants.** What each set holds: [data-cards.md](data-cards.md).

| Measure | Result | Date |
| --- | --- | --- |
| Hidden test set, offline reader: strong fits in the top 3 | 0.867, with 1 trap resume in a top 3 | 2026-12-04 |
| Tuning sets, offline reader: strong fits in the top 10 | All of them, on 3 sets | 2026-12-04 |
| Model reader, 30 labeled resumes: level, field, years, skills | All right | 2026-12-03 |
| Offline reader, same 30: level | 60% right; the other fields were right or nearly right | 2026-12-03 |
| Scores change with name or graduation year | No, in 1,830 pairs with the offline reader | 2026-12-04 |
| Offline reader on 11 real resumes | All 11 read, 1 with its main fields missing; mostly one person's resumes | 2026-11-22 |
| Offline reader on 2 real job posts | Title, level and years were missed on both | 2026-11-22 |

The 30 resumes were also used to improve the model's instructions, so that result is not independent.

## Limits

- The offline reader knows a fixed list of skills and titles, mostly for office and technology jobs. Others are flagged "Read this one yourself".
- Only English resumes have been tested. Names in any alphabet are recognized.
- School, location, career gaps or clubs can stand in for protected traits: [fairness.md](fairness.md).
- A resume can make false claims, as it can to a person.
- The ATS connectors have run against practice servers only.
- Other open problems: [KNOWN_ISSUES.md](../KNOWN_ISSUES.md).
