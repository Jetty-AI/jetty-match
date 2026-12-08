"""Rank a large made-up pool on this computer and print the time and memory used. Saves nothing.

Run: python examples/scale_demo.py 10000
Pass rule, set before the first run: 10,000 resumes stay under 2 GB of memory.
"""
import random
import resource
import sys
import time

from jetty_match.embed import TfidfEmbedder
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA
from jetty_match.ingest import read_file
from jetty_match.parse import RuleParser


def made_up_resumes(n):
    """New resumes mixed from the lines of the fictional sample resumes, the same every run."""
    texts = [p.read_text().splitlines() for p in sorted((DATA / "resumes").glob("*.txt"))]
    rng = random.Random(7)
    for i in range(n):
        base, other = rng.sample(texts, 2)
        extra = rng.sample([line for line in other if line.startswith("- ")], 1)
        yield f"Sample Person{i}\n" + "\n".join(base[1:] + extra + [f"- Project {rng.randrange(10**6)} delivered for client {rng.randrange(10**4)}."])


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    engine = Engine(parser=RuleParser(), embedder=TfidfEmbedder())
    job = engine.make_job(read_file(DATA / "jobs" / "j1_senior_backend_fintech.txt"))

    def timed(label, fn):
        start = time.monotonic()
        result = fn()
        print(f"{label}: {time.monotonic() - start:.2f} seconds")
        return result

    timed(f"Read {n:,} resumes", lambda: [engine.add_candidate(t, cid=f"p{i}") for i, t in enumerate(made_up_resumes(n))])
    timed("First ranking", lambda: engine.rank(job, top_k=10))
    timed("Next ranking", lambda: engine.rank(job, top_k=10))
    timed("Search", lambda: engine.search("senior PM with fintech and AI"))
    engine.add_candidate("Sample Newcomer\nPython developer", cid="new")
    timed("Ranking after one new resume", lambda: engine.rank(job, top_k=10))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(f"Most memory used: {peak / (1e9 if sys.platform == 'darwin' else 1e6):.2f} GB")


if __name__ == "__main__":
    main()
