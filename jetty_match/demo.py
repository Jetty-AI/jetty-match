"""A two-minute walkthrough on the fake sample data. Uses a temporary database and sends nothing."""
from __future__ import annotations

import os
import tempfile

from .embed import TfidfEmbedder
from .engine import Engine
from .evaluate import DATA, EVAL_AS_OF, load_pool
from .ingest import read_file
from .parse import RuleParser
from .store import Store


def run() -> None:
    # Measured as of a fixed date, so the demo prints the same figures every day ("present" roles would grow monthly).
    engine = Engine(parser=RuleParser(EVAL_AS_OF), embedder=TfidfEmbedder())
    load_pool(engine, DATA / "resumes")
    job = engine.make_job(read_file(DATA / "jobs" / "j1_senior_backend_fintech.txt"))
    ranked = engine.rank(job, include_filtered=True)
    print("JJ Match demo. All people and companies here are fictional. Nothing is saved or sent.\n")
    print(f"1. Job: {job.title}")
    print(f"   Read as: {job.profile.seniority} level, {job.profile.years:g}+ years, must have {', '.join(job.must_have)}\n")
    print(f"2. Ranked {len(ranked)} resumes. Top 3, with the reason for each:")
    for i, r in enumerate(ranked[:3], 1):
        print(f"   {i}. {r.name} ({r.score:g} of 100)\n      {r.why}")
    with tempfile.TemporaryDirectory() as folder:
        store = Store(os.path.join(folder, "demo.db"))
        for r in ranked:
            store.save_score(dict(r.to_dict(), job_id=job.id, application_id=r.candidate_id))
        top = ranked[0]
        store.decide(job.id, top.candidate_id, "advance", "Demo Reviewer", reason_code="strong_skills_fit")
        check = store.verify_audit()
        store.db.close()
    print(f"\n3. A person decides: Demo Reviewer advanced {top.name}. The AI does not advance or reject anyone.")
    print(f"4. Audit log check: {'ok' if check['ok'] else 'FAILED'} ({check['checked']} entry).")
    print("\nNext: run `make run`, open http://127.0.0.1:8000 and click Load sample data.")
