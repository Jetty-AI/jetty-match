# Known issues

Open problems known today, in plain words. An item leaves only with evidence that it is fixed. Only the basic
quality checks have been run, so this list is not complete.

| Check | What happens | How often | What to do |
| --- | --- | --- | --- |
| Proof | Never run on real resumes or a live ATS account | Always | Provide 10 real resumes and a job, or a sandbox key |
| A4 | The default offline parser uses word and pattern matching to decide skills, titles, levels and fields | Every parse without a key | The replacement is built. The old path is removed once the replacement is approved |
| C2 | CI has not passed on `main`, which is still at the first version | Always | Merge on hold until V1 passes its gate |
| Labels | Eval labels were written by one rater on made-up data | All eval sets | Add a second labeler and real data |
| Real files | The offline parser read no title, level or required years from 2 of 2 real job posts, and missed the main fields on 1 of 11 real resumes | Seen on the first real-file test | Use the model parser |
| Connectors | ATS API shapes are tested against our mocks only | All connectors | Run against sandboxes |
| Readers | Export column names are not checked against real exports | All export readers | Test real exports |
| I1 | 14 known faults in 4 pinned packages (`starlette`, `python-multipart`, `anyio`, `pytest`), found 2026-12-04 | Installs on Python 3.9, or with `requirements.lock` | Use Python 3.12, update the lock file and drop Python 3.9 |
