# eval_dev2: hand-labeled resume-to-job evaluation set

All content is SYNTHETIC. Every person and company is fictional, and every resume carries the line
"SYNTHETIC SAMPLE. Fictional person and companies." No real company names are used.

## How it was made
- The 8 jobs in `jobs/` were written from scratch for this set, without reference to any other data in the repo.
  They cover engineering, data, product, design, sales, operations, finance and people at junior
  (data_analyst_i), mid (product_manager, product_designer, account_executive_mm), senior
  (senior_backend_engineer, senior_fpa_analyst) and manager/lead (fulfillment_operations_manager,
  lead_people_partner) levels. Required years are phrased differently in each posting.
- About 10 resumes were written with each job in mind (strong fits, near fits, plausible stretches and traps),
  then all 80 were shuffled with a fixed seed (20261119) and numbered e01..e80, so the number gives no hint of the target job.
- Every resume was also graded against the other 7 jobs where it could plausibly fit (e.g. a channel sales partner
  for the AE role, a business-ops manager for FP&A, a business analyst turned PM for the junior analyst role).

## Rubric (careful senior recruiter view)
- 3 strong: right field, right level, years met from the date ranges (as of November 2026), required skills shown in real work.
- 2 good: right field with one notable gap (slightly short years, adjacent domain, slightly over level, adjacent function).
- 1 plausible: worth a screen at best; big stretch on field, level or years.
- 0 not a fit: omitted from `labels.json`.
Years are computed from date ranges, not from summary claims. A skill appearing only in a skills list counts for nothing alone.

## Files
- `jobs/<job_id>.txt`: postings.
- `resumes/eNN.txt`: 80 resumes.
- `labels.json`: {job_id: {eNN: grade}}, grades 1 to 3 only. Each job has 2 grade-3, 3 grade-2 and 2 to 3 grade-1.
- `traps.json`: {job_id: {eNN: description}}, 5 per job: keyword stuffer, wrong field same title, synonym fit,
  seniority trap (too junior or too senior), and years trap (dates disagree with title or summary).

## Use
This is a small dev/tuning set. Because it is small and you may iterate against it, do not treat it as a held-out test set.
