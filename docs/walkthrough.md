# One-job walkthrough on fictional data

1. Run `make demo` to see a ranked list, the reasons, a person's decision and an audit check. It saves nothing.
2. Run `make run`, open http://127.0.0.1:8000 and click **Load sample data**.
3. Choose a sample job and click **Rank candidates**.
4. Open **Details** on a person to see which skills were shown in work.
5. Enter your name and choose **Advance**, **Hold** or **Reject**.

For a report of which required skills are rare in your pool, run `.venv/bin/python examples/skills_gap.py`.
For a speed and memory test, run `.venv/bin/python examples/scale_demo.py 10000`.

For a staffing agency's view across three jobs, run `.venv/bin/python examples/staffing_agency.py`.
