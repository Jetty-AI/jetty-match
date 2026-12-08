# How JJ Match scores a candidate

Every score is a ranking aid. A person makes every decision.

## 1. Reading the text

Resumes and jobs are read into typed fields. Without an API key, the offline parser does this. With
`ANTHROPIC_API_KEY` set, Claude Haiku reads them and its answers are mapped onto the same standard lists.

- **Standard lists** (`jetty_match/taxonomy.py`): skills and titles are mapped to one canonical name each, so
  "roadmap ownership" and "roadmapping" are the same skill, "K8s" is Kubernetes, and "PM" is a product manager.
- **Sections:** a resume is split into header, summary, experience, skills list and education.
- **Years:** counted from the date ranges in the experience section, with overlapping jobs counted once. If there
  are no dates, phrases like "8 years of experience" are used. For a job, "5+ years", "at least seven years" and
  "three to five years" (read as 3) give the minimum.
- **Level:** junior, mid, senior, lead or executive, from the current title ("Senior", "Staff", "II", "New Grad").
  A big title on few years is read one step above what the years suggest.
- **Field:** engineering, product, data, design, sales and so on, from the current title.
- **Software work:** whether the resume shows software work (software terms, or two software skills used in a role).

## 2. The score (0 to 100)

| Part | Weight | What it measures |
| --- | --- | --- |
| Skills | 35% | Required skills (weight 1) and preferred skills (weight 0.5), each by evidence |
| Field | 20% | Same field 1.0, related field 0.4, other 0; times 0.4 if a software job meets no software work |
| Text similarity | 20% | Job text against the resume's header, summary and experience (skills lists left out) |
| Level | 15% | Same level 1.0, one step off 0.6, two steps 0.2, more 0 |
| Title | 10% | Same standard title as the job in the current role 1.0, in an earlier role 0.5 |

**Skill evidence:** used in a role in the last 8 years counts 1.0, used in an older role 0.7, claimed in a summary
0.6, only listed 0.35. Saying a skill many times adds nothing.

## 3. Soft penalties

- **Each missing must-have:** score times 0.8. The person stays in the list and the reason names what is missing.
  `hard_must_haves=True` turns this into a filter.
- **Fewer years than required:** score times between 0.5 and 1.0, depending on how far short.
- **Lists but does not show:** lists at least half of the required skills but shows none in real work, score times 0.75.
- **Overqualified for a junior role:** two or more levels above it, or 4 or more years of experience, score times 0.7.

## How the score adds up

**Details** under each person lists the points for each part and the points lost to each penalty. They add up to the score.
It also shows the resume line behind each skill and the years, and what is worth asking about, with the score the person would have if
they can show it. Tick **Compare** on two or more people to see them side by side. The points are saved with the decision:
`GET /decisions/explanation?job_id=...&application_id=...`.

## Reading a score

Measured on the three synthetic labeled sets (23 jobs, 1,770 job-resume pairs), rules parser:

| Label | Pairs | Median score | Middle half | Share at 60 or more | Share under 40 |
| --- | --- | --- | --- | --- | --- |
| Strong fit | 100 | 64.2 | 52.5 to 75.6 | 57% | 5% |
| Plausible | 54 | 42.0 | 31.9 to 50.5 | 13% | 44% |
| Not a fit | 1,616 | 10.3 | 5.8 to 16.3 | 0% | 98% |

So on these sets: 60 or more was almost always a strong fit, under 40 was almost never one, and 40 to 60 is where a
person's judgment matters most. These are synthetic sets; re-measure on a customer's own history with
`jetty-match eval-kit` before relying on any cut-off.

## 4. The reason

Each line of the reason comes from a parsed fact: field, skills shown in work, skills only listed, skills last used
long ago, level, years against the requirement, industry overlap and missing must-haves. Nothing is invented.

## 5. Flags for the reviewer

- **Read this one yourself:** two or more of field, level, years and skills were not found, so the score is unreliable.
- **Possible keyword list:** 10 or more skills, and at least 60% of them listed with no work shown.

## 6. How quality is measured

- `eval_holdout/`: **the gate.** 10 jobs and 100 synthetic resumes, written by a separate agent and never looked
  inside: only its overall score is ever read, and the error report refuses to run on it. Precision@3 must stay at
  or above 0.86 with at most 1 trap in the top 3 (`make eval` or `python -m jetty_match.evaluate --gate`).
- `eval_traps/`, `eval_dev/`, `eval_dev2/`: tuning sets, also written apart from the engine. Misses on these are
  studied with `python -m jetty_match.evaluate --errors --set=<folder>` and fixed in general form.

All sets are synthetic. Quality on real resumes has not been measured yet.
