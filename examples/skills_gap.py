"""Skills-gap report: for one job, how many of the best-ranked people show each required skill in real work.

Use it to see whether a requirement is rare in your pool, or what to train for. Fictional sample data; saves nothing.
Run: python examples/skills_gap.py [job file] [resume folder]
"""
import sys
from pathlib import Path

from jetty_match.embed import TfidfEmbedder
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA
from jetty_match.ingest import read_file, read_folder
from jetty_match.parse import RuleParser

TOP = 10


def main(job_file=DATA / "jobs" / "j1_senior_backend_fintech.txt", folder=DATA / "resumes"):
    engine = Engine(parser=RuleParser(), embedder=TfidfEmbedder())
    for stem, text in read_folder(Path(folder)):
        engine.add_candidate(text, cid=stem)
    job = engine.make_job(read_file(Path(job_file)))
    best = [engine.candidates[r.candidate_id].profile.skill_evidence for r in engine.rank(job, top_k=TOP, include_filtered=True)]
    print(f"{job.title}: required skills among the top {len(best)} people")
    print(f"{'Skill':<20}{'Shown in work':>15}{'Only listed':>13}{'Not found':>11}")
    rows = []
    for skill in job.profile.skills:
        evidence = [p.get(skill, 0) for p in best]
        shown = sum(e >= 0.7 for e in evidence)
        rows.append((shown, skill, sum(0 < e < 0.7 for e in evidence), evidence.count(0)))
    for shown, skill, listed, none in sorted(rows):
        print(f"{skill:<20}{shown:>15}{listed:>13}{none:>11}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
