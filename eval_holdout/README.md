# Hold-out evaluation set (resume to job ranking)

HOLD-OUT: do not read, tune on, or train with these contents. Engine authors should only see the summary score.

All content is SYNTHETIC. Every person and company is fictional; each resume carries the line "SYNTHETIC SAMPLE. Fictional person and companies."

## Contents
- jobs/<job_id>.txt: 10 postings across engineering, data, product, design, sales, marketing, customer success, operations (director), finance and recruiting, levels junior to director.
- resumes/h001.txt .. h100.txt: 100 resumes, order shuffled with a fixed seed so ids carry no target hint. Varied structure, date formats, title wordings, career changes.
- labels.json: {job_id: {resume_id: grade}}. 2 = strong, 1 = plausible; anything omitted is 0.
- traps.json: {job_id: {resume_id: description}} for deliberate traps: keyword stuffers, wrong-field same titles, synonym fits, seniority above and below, and years claims that disagree with date ranges. Some resumes are graded for two jobs.

## Rubric (careful senior recruiter, as of November 2026)
- Field match from actual work, not titles alone.
- Level match: overleveled executives and underleveled juniors are not strong fits.
- Years computed from date ranges, not from summary claims.
- A skill appearing only in a skills list counts for nothing on its own.
- 2: meets required qualifications with evidence in work history. 1: credible but short on one requirement. 0: not a fit.

## How made
Jobs, resumes and grades written by hand by an independent author as structured specs, rendered to text by a small script, then checked for dashes and the synthetic line. 3 to 6 grade-2 resumes per job.
