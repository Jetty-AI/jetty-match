# eval_dev: development evaluation set

This is a DEVELOPMENT set for tuning the resume-to-job ranking engine. It is NOT the gate set; do not report gate results from it. Because it will be looked at during development, expect it to overfit over time.

## Contents
- `jobs/<job_id>.txt`: 7 postings (sre_senior, frontend_mid, head_of_data, uxr_senior, swe_newgrad, fpa_senior, csm_saas) with required and preferred sections, levels, and years written as digits or words.
- `resumes/d01.txt .. d70.txt`: 70 synthetic resumes, about 10 written per job, then shuffled with a fixed seed so file numbers give no hint of the target job.
- `labels.json`: `{job_id: {dNN: grade}}`. 2 = strong, 1 = plausible, 0 omitted.
- `traps.json`: `{job_id: {dNN: description}}` for deliberately tricky resumes.

## How it was made
Written by hand (by Claude, as a careful senior recruiter) without reading the engine code, its data, tests, or the existing trap set. Every resume and person and company is fictional and carries the line "SYNTHETIC SAMPLE. Fictional person and companies."

## Rubric
Graded on real fit, as of November 2026:
- Field: the work described must be the posting's field, not just the same title.
- Level: too junior or clearly too senior (executive, no hands-on work) is not a fit.
- Years: computed from the date ranges, not from the title or summary claim.
- Skills: count only when shown in real work bullets; a skill only in a SKILLS list counts for nothing alone.

Grade 2 when all of the above fit; grade 1 when one dimension is a near miss (slightly short on years, adjacent field, partial skills); otherwise 0.

## Trap types (at least 3 per job)
Keyword stuffers, wrong-field same-title, synonym fits (should rank high despite different title wording), seniority traps (too junior / too senior), and years traps (summary or title claims disagree with dates). Synonym-fit traps are graded 2; the others are graded 0.
