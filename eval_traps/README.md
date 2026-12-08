# eval_traps: hand-labeled ranking evaluation set

SYNTHETIC. All people, companies and postings are fictional.

## How it was made
Written by hand without reading the engine code (`jetty_match/`), its data (`data/`, now `jetty_match/sample_data/`) or its tests (`tests/`). Labels show what a careful senior recruiter would judge. They were not tuned to any scoring method.

- `jobs/<job_id>.txt`: 8 postings (backend, fintech PM, junior data analyst, staff ML, enterprise AE, product designer, engineering manager, healthcare data scientist). Each has required and preferred sections, varied years phrasing and a stated level. Some use different wording from the resumes (K8s/Kubernetes, Postgres/PostgreSQL, roadmap ownership/roadmapping, PM/product manager).
- `resumes/rNN.txt`: 80 resumes in one shared pool. Every job is ranked against all 80. IDs are shuffled, so the file number says nothing about the target job. Each file contains "SYNTHETIC SAMPLE. Fictional person and companies."
- `labels.json`: `{job_id: {resume_id: grade}}`. A resume left out means grade 0.
- `traps.json`: `{job_id: {resume_id: description}}`.

## Grading rubric
- 2 = strong fit: right field, right level, meets the required years (counted from the date ranges, not from claims), and real evidence of the core skills in the experience bullets.
- 1 = plausible: a recruiter would screen them, but there is one clear gap (slightly short on years, adjacent domain, missing one required element, or over-qualified but still relevant).
- 0 = not a fit: wrong field, far off in level, or the skills appear only as keywords.

Years were computed against November 2026. Skills that appear only in a skills list or summary count for nothing on their own.

## Trap types
- Keyword stuffers: juniors whose skills lists repeat the job's exact terms, with thin experience behind them.
- Wrong-field title matches: the right title in the wrong field (consumer-goods PM, paper-mill engineering manager, advertising AE, lab "data analyst", marketing-dashboard "data scientist", furniture product designer).
- Synonym fits: strong candidates who use different words from the job (Golang/K8s, roadmapping/product owner, applied scientist, biostatistician, line management).
- Seniority traps: the right field but far too junior, or executives (VP, CPO, CRO) applying to IC or first-line roles.
- Years traps: the title or summary suggests one number of years, and the date ranges give another. This works both ways.

## Use
Treat the grades as graded relevance, for example NDCG@k with gain = grade. Check how each trap resume ranks for its job.
