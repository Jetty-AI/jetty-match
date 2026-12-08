# How to challenge a ranking

The score is an aid, and it can be wrong. You decide. If someone looks too high or too low:

1. **Check how the job was read.** Look at the line starting "Job read as" above the results. If it is wrong, fix the job text or the
   must-have skills and rank again.
2. **Open Details on the person.** See which part gave or cost points, and whether each skill was used in work or only listed.
3. **Compare with the resume itself.** The reader can miss a skill, a date or a title, especially with unusual layouts.
4. **Compare people.** Tick **Compare** on two or more to see where they differ.
5. **Try other weights.** Open **Weights** under the job and rank again if, for example, the title matters less to you.
6. **Record your decision.** Enter your name, choose a reason, and choose Advance, Hold or Reject. Your decision stands, whatever the score.

Your disagreement is kept: `GET /reports/disagreements` lists people advanced from the bottom of the ranking or rejected from the top.

**If a candidate asks why:** `GET /decisions/explanation?job_id=...&application_id=...` gives the decision, who made it, the score that
person saw and the points behind it. `GET /people/<id>/data` gives everything stored about them. What you must tell candidates depends
on local law, so check with a lawyer.
