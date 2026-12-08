"""Ranking quality on the labeled sample set: precision@k and recall@k per job."""
from __future__ import annotations

import datetime as _dt
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

from .engine import Engine
from .ingest import read_file, read_folder
from .parse import get_parser

# The labeled sets are fixed documents. Their "present" roles are measured as of this date, the day the recorded
# results were taken, so a result does not change when the calendar does. Real ranking uses the real date.
EVAL_AS_OF = _dt.date(2026, 11, 21)


def eval_engine() -> Engine:
    return Engine(parser=get_parser(today=EVAL_AS_OF))

DATA = Path(__file__).resolve().parent / "sample_data"  # shipped inside the package, so the demo works after pip install


def load_pool(engine: Engine, folder: Path) -> None:
    for stem, text in read_folder(folder):
        engine.add_candidate(text, cid=stem.split("_")[0], source="sample")


def evaluate(k: int = 5, data_dir: Optional[Path] = None, engine: Optional[Engine] = None) -> Dict[str, Any]:
    data_dir = Path(data_dir or DATA)
    engine = engine or eval_engine()
    load_pool(engine, data_dir / "resumes")
    labels = json.loads((data_dir / "labels.json").read_text())
    per_job: Dict[str, Any] = {}
    for jid, relevant in labels.items():
        job = engine.make_job(read_file(data_dir / "jobs" / f"{jid}.txt"))
        ranked = [r.candidate_id for r in engine.rank(job, include_filtered=True)][:k]
        hits = len(set(ranked) & set(relevant))
        per_job[jid] = {"top": ranked, "precision": hits / k, "recall": hits / len(relevant)}
    n = len(per_job) or 1
    return {
        "k": k,
        "parser": engine.parser.name,
        "embedder": engine.embedder.name,
        "mean_precision": round(sum(j["precision"] for j in per_job.values()) / n, 3),
        "mean_recall": round(sum(j["recall"] for j in per_job.values()) / n, 3),
        # With 4 relevant resumes per job, a perfect ranking scores 0.8 precision@5.
        "best_possible_precision": round(sum(min(k, len(r)) / k for r in labels.values()) / n, 3),
        "jobs": per_job,
    }


def recall_at(ranked: List[str], grades: Dict[str, int], k: int) -> float:
    """Share of the strong fits (grade 2) that are in the top k."""
    strong = [c for c, g in grades.items() if g >= 2]
    return len(set(ranked[:k]) & set(strong)) / (len(strong) or 1)


def ndcg_at(ranked: List[str], grades: Dict[str, int], k: int) -> float:
    """Order quality in the top k, from 0 to 1. 1 means the best possible order; a strong fit counts 3, a plausible one 1."""
    def gain(gs: List[int]) -> float:
        return sum(((1 << g) - 1) / math.log2(i + 2) for i, g in enumerate(gs[:k]))
    best = gain(sorted(grades.values(), reverse=True))
    return gain([grades.get(c, 0) for c in ranked]) / best if best else 0.0


TRAPS = Path(__file__).resolve().parent.parent / "eval_traps"
HOLDOUT = Path(__file__).resolve().parent.parent / "eval_holdout"
GATE_P3 = 0.83  # floor for the trap set (now a tuning set)
HOLDOUT_P3 = 0.86  # the quality gate: precision@3 on the hold-out set, measured without ever looking inside it


def evaluate_traps(data_dir: Optional[Path] = None, engine: Optional[Engine] = None, k: int = 3) -> Dict[str, Any]:
    """Quality gate: the independent trap set (written without reading the engine).

    precision@k counts strong fits (grade 2) in the top k, divided by min(k, number of strong fits).
    traps_in_top counts trap resumes graded 0 that reach the top k.
    """
    data_dir = Path(data_dir or TRAPS)
    labels = json.loads((data_dir / "labels.json").read_text())
    traps = json.loads((data_dir / "traps.json").read_text()) if (data_dir / "traps.json").exists() else {}
    engine = engine or eval_engine()
    for p in sorted((data_dir / "resumes").glob("*.txt")):
        engine.add_candidate(read_file(p), cid=p.stem, source="eval")
    per_job, p_sum, trap_hits, recall, ndcg = {}, 0.0, 0, 0.0, 0.0
    for jid, grades in labels.items():
        job = engine.make_job(read_file(data_dir / "jobs" / f"{jid}.txt"))
        ranked = [r.candidate_id for r in engine.rank(job, include_filtered=True)]
        top = ranked[:k]
        recall, ndcg = recall + recall_at(ranked, grades, 10), ndcg + ndcg_at(ranked, grades, 10)
        strong = [c for c, g in grades.items() if g >= 2]
        hits = sum(1 for c in top if grades.get(c, 0) >= 2)
        prec = hits / (min(k, len(strong)) or 1)
        bad = [c for c in top if c in traps.get(jid, {}) and grades.get(c, 0) == 0]
        p_sum += prec
        trap_hits += len(bad)
        per_job[jid] = {"top": top, "precision": round(prec, 3), "traps_in_top": bad}
    mean = round(p_sum / (len(per_job) or 1), 3)
    job_count = len(per_job)
    if data_dir.resolve() == HOLDOUT.resolve():
        per_job = {}  # the hold-out set reports its score only, never which people ranked where
    return {"k": k, "jobs_count": job_count, "resumes": len(engine.candidates), "parser": engine.parser.name,
            "embedder": engine.embedder.name, "mean_precision": mean, "traps_in_top": trap_hits,
            "mean_recall_at_10": round(recall / (job_count or 1), 3), "mean_ndcg_at_10": round(ndcg / (job_count or 1), 3),
            "gate": GATE_P3, "passes_gate": mean >= GATE_P3, "jobs": per_job}


def error_report(data_dir: Optional[Path] = None, engine: Optional[Engine] = None, k: int = 3,
                 allow_holdout: bool = False) -> Dict[str, Any]:
    """For each job: who wrongly reached the top k, and where each missed strong fit landed, with reasons."""
    data_dir = Path(data_dir or TRAPS)
    if data_dir.resolve() == HOLDOUT.resolve() and not allow_holdout:
        raise ValueError("The hold-out set is the gate: report only its score, never its misses.")
    labels = json.loads((data_dir / "labels.json").read_text())
    traps = json.loads((data_dir / "traps.json").read_text()) if (data_dir / "traps.json").exists() else {}
    engine = engine or eval_engine()
    for p in sorted((data_dir / "resumes").glob("*.txt")):
        engine.add_candidate(read_file(p), cid=p.stem, source="eval")
    out = {}
    for jid, grades in labels.items():
        ranked = engine.rank(engine.make_job(read_file(data_dir / "jobs" / f"{jid}.txt")), include_filtered=True)
        pos = {r.candidate_id: (i + 1, r) for i, r in enumerate(ranked)}
        def row(c: Any, pos: Any=pos, grades: Any=grades, jid: Any=jid) -> Any:
            return {"id": c, "rank": pos[c][0], "grade": grades.get(c, 0), "score": pos[c][1].score,
                    "trap": traps.get(jid, {}).get(c), "why": pos[c][1].why}
        wrong = [row(r.candidate_id) for r in ranked[:k] if grades.get(r.candidate_id, 0) < 2]
        missed = [row(c) for c, g in grades.items() if g >= 2 and pos[c][0] > k]
        if wrong or missed:
            out[jid] = {"wrongly_in_top": wrong, "missed_strong_fits": sorted(missed, key=lambda x: x["rank"])}
    return out


if __name__ == "__main__":
    import sys

    folder = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--set=")), None)
    if "--errors" in sys.argv:
        print(json.dumps(error_report(Path(folder) if folder else None), indent=2))
    elif "--gate" in sys.argv:
        rep = evaluate_traps(HOLDOUT)
        print(json.dumps({k: rep[k] for k in ("jobs_count", "resumes", "mean_precision", "traps_in_top")}, indent=2))
        sys.exit(0 if rep["mean_precision"] >= HOLDOUT_P3 and rep["traps_in_top"] <= 1 else 1)
    elif "--traps" in sys.argv:
        print(json.dumps(evaluate_traps(Path(folder) if folder else None), indent=2))
    else:
        print(json.dumps(evaluate(), indent=2))
