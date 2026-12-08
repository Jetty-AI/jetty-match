# The real-record proof run

JJ Match counts as proven only after a real job and at least 10 real resumes are ranked and checked by a recruiter.

1. Put the files under `real_data/`, which git ignores: `real_data/job.txt` and `real_data/resumes/`.
2. Set `ANTHROPIC_API_KEY`. This run is billed.
3. Run `jetty-match proof run --job real_data/job.txt --resumes real_data/resumes`.
4. A recruiter opens `real_data/proof/grading.csv` and answers `ranking_ok` and `reason_ok` with yes or no for each person.
5. Run `jetty-match proof grade`. It prints the pass count, and is not proven below 10 graded records.
6. Take a screenshot of the ranking and note the pass count. Never commit the resumes or sheet.

`--allow-offline` is a dry run of the steps and never counts as proof.
