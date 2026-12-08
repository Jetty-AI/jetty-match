# JJ Match: what works today, what is coming

**JJ Match shows its reasons.** It ranks candidates for a job, says in plain words why, and leaves every decision to
a person.

**Status: version 0.3, in development and not released. Built, not proven.** Everything below has been tested on
made-up data and mock ATS servers, not yet on real resumes or live ATS accounts.

## Works today

- **Connectors for Greenhouse, Lever, Ashby and Workable.** Read-only by default. Tested against mock servers only.
- **Ranking with plain-word reasons.** A score from 0 to 100, with the reason for each person.
- **Search in plain language.** For example, "senior PM with fintech and AI".
- **Decision tracking.** A named person advances, holds or rejects, and each decision is stored next to the AI score.
- **An audit log.** Rankings, searches, decisions and outcomes. A check detects edited or removed entries, unless
  someone with full database access also rewrites the log and its check record.

**Hold-out result: 0.867** precision@3 on 10 jobs and 100 made-up resumes the engine was never tuned on, with 1 trap
resume in a top 3. This is a quality gate on made-up data, not proof on real resumes.

## Coming soon

- **The public release.**
- **Sourcing from job boards** such as Monster and Dice.
- **Automated outreach**, with a person approving what goes out.

## Do not claim yet

Accuracy on real resumes, live ATS integration, bias-free hiring, legal compliance, or SOC 2 certification.
