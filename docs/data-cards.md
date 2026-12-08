# Data cards

All sets are made up. None contains a real person or company, and none shows quality on real resumes.

| Set | Size | Written by | Use | Known limits |
| --- | --- | --- | --- | --- |
| `jetty_match/sample_data/` | 20 resumes, 3 jobs | Script | Demo and smoke test | Same author as the first engine |
| `eval_traps/` | 80 resumes, 8 jobs | Separate agent | Tuning set; was the first gate | Misses were read during tuning |
| `eval_dev/` | 70 resumes, 7 jobs | Separate agent | Tuning | Brief named some example titles |
| `eval_dev2/` | 80 resumes, 8 jobs | Separate agent | Tuning | Few cross-job grades |
| `eval_holdout/` | 100 resumes, 10 jobs | Separate agent | The gate; only its score is read | One rater; answers are in this repo |
| `eval_parser/` | 30 resumes | Script with known fields | Parser field accuracy | Simple template, so it flatters any parser |
