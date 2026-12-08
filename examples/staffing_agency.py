"""A staffing agency ranks one candidate pool for three client jobs. Uses fictional sample data; saves nothing."""
from jetty_match.embed import TfidfEmbedder
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA, load_pool
from jetty_match.ingest import read_file
from jetty_match.parse import RuleParser


def main() -> None:
    engine = Engine(parser=RuleParser(), embedder=TfidfEmbedder())
    load_pool(engine, DATA / "resumes")
    for path in sorted((DATA / "jobs").glob("*.txt")):
        job = engine.make_job(read_file(path))
        top = engine.rank(job, top_k=3, include_filtered=True)
        print(f"{job.title}: " + ", ".join(f"{r.name} ({r.score:g})" for r in top))
    print("A recruiter reviews each shortlist and makes every decision.")


if __name__ == "__main__":
    main()
