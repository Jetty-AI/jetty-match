"""Real-model test on fixed golden cases, with a spending cap the caller must set.

Golden cases (all made-up people, labels written by hand and kept in the repo):
- eval_parser/: 30 resumes with level, field, years and skills.
- data/: 3 jobs and 20 resumes with the resumes that should rank on top.

The hold-out set is not used: measuring it is a separate step.
`--estimate` makes no call and needs no key. The key is read only by the Anthropic SDK; nothing here prints it.
Every call is recorded with its tokens and cost in a database under real_data/, which git ignores.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .engine import Engine
from .evaluate import DATA, EVAL_AS_OF, evaluate
from .extract import ClaudeModel, ExtractionError, FactParser, ModelReply, instructions_for
from .ingest import read_file

ROOT = Path(__file__).resolve().parent.parent
PARSER_SET = ROOT / "eval_parser"
OUT = ROOT / "real_data" / "real-model-test"
MAX_OUTPUT_TOKENS = 16000  # what ClaudeModel asks for; the most one reply can bill
ASSUMED_OUTPUT_TOKENS = 4000  # for the estimate only: the JSON answer plus thinking, which is billed as output
CHARS_PER_TOKEN = 3.0


class CapReached(RuntimeError):
    pass


class CappedModel:
    """Refuses a call when the money spent plus the most that call could cost would pass the cap."""

    plumbing_only = False

    def __init__(self, model: Any, cap_usd: float) -> None:
        self.model, self.cap, self.spent, self.calls = model, cap_usd, 0.0, 0
        self.name = model.name

    def worst_case(self, instructions: str, document: str) -> float:
        price_in, price_out = ClaudeModel.PRICES_PER_MTOK[self.name][:2]
        tokens_in = (len(instructions) + len(document)) / 2.0  # generous: real text runs about 3 to 4 characters a token
        return (tokens_in * price_in + MAX_OUTPUT_TOKENS * price_out) / 1_000_000

    def complete(self, instructions: str, document: str, schema: Optional[Dict[str, Any]] = None) -> ModelReply:
        if self.spent + self.worst_case(instructions, document) > self.cap:
            raise CapReached(f"Stopped before call {self.calls + 1}: ${self.spent:.4f} spent, cap ${self.cap:.2f}.")
        reply: ModelReply = self.model.complete(instructions, document, schema)
        self.calls += 1
        if reply.cost_usd is None:
            raise CapReached("The model reply had no cost, so the cap cannot be kept. Stopped.")
        self.spent += reply.cost_usd
        return reply


def golden_documents() -> List[Tuple[str, str]]:
    docs = [("resume", read_file(p)) for p in sorted((PARSER_SET / "resumes").glob("*.txt"))]
    docs += [("resume", read_file(p)) for p in sorted((DATA / "resumes").glob("*.txt"))]
    docs += [("job", read_file(p)) for p in sorted((DATA / "jobs").glob("*.txt"))]
    return docs


def estimate(model_name: str = "claude-haiku-5-5") -> Dict[str, Any]:
    docs = golden_documents()
    price_in, price_out = ClaudeModel.PRICES_PER_MTOK[model_name][:2]
    tokens_in = sum(len(instructions_for(k)) + len(t) for k, t in docs) / CHARS_PER_TOKEN
    out = len(docs) * ASSUMED_OUTPUT_TOKENS
    worst = len(docs) * MAX_OUTPUT_TOKENS
    return {"model": model_name, "calls": len(docs), "assumed_input_tokens": int(tokens_in),
            "estimated_usd": round((tokens_in * price_in + out * price_out) / 1_000_000, 4),
            "most_possible_usd": round((tokens_in * price_in + worst * price_out) / 1_000_000, 4)}


def _field_scores(parser: Any) -> Dict[str, Any]:
    labels = json.loads((PARSER_SET / "labels.json").read_text())
    right = {"level": 0, "work_field": 0, "years_within_1": 0}
    tp = fp = fn = 0
    misses: List[Dict[str, Any]] = []
    failed: List[Dict[str, str]] = []
    for doc, want in labels.items():
        try:
            p = parser.parse(read_file(PARSER_SET / "resumes" / f"{doc}.txt"), kind="resume")
        except ExtractionError as e:  # a failed read counts as wrong on every field and is listed, never skipped quietly
            failed.append({"doc": doc, "error": str(e)})
            fn += len(want["skills"])
            continue
        got = {"level": p.seniority == want["level"], "work_field": p.work_field == want["field"],
               "years_within_1": p.years is not None and abs(p.years - want["years"]) <= 1}
        for k, ok in got.items():
            right[k] += ok
        if not all(got.values()):
            misses.append({"doc": doc, "want": want, "got": {"level": p.seniority, "field": p.work_field,
                                                             "years": p.years}})
        have, expected = set(p.skills), set(want["skills"])
        tp, fp, fn = tp + len(have & expected), fp + len(have - expected), fn + len(expected - have)
    n = len(labels) or 1
    return {"resumes": len(labels), **{k: round(v / n, 3) for k, v in right.items()},
            "skill_precision": round(tp / ((tp + fp) or 1), 3), "skill_recall": round(tp / ((tp + fn) or 1), 3),
            "misses": misses, "failed_reads": failed}


def run(cap_usd: float, model: Optional[Any] = None, db_path: Optional[str] = None) -> Dict[str, Any]:
    from .parse import RuleParser
    from .store import Store

    if model is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set. Nothing was called.")
        model = ClaudeModel()
    capped = CappedModel(model, cap_usd)
    OUT.mkdir(parents=True, exist_ok=True)
    store = Store(db_path or str(OUT / "calls.db"))
    real = FactParser(capped, store=store, today=EVAL_AS_OF, fresh=True)
    result: Dict[str, Any] = {"model": capped.name, "cap_usd": cap_usd}
    try:
        result["fields_model"] = _field_scores(real)
        try:
            result["ranking_model"] = evaluate(k=5, engine=Engine(parser=real))
        except ExtractionError as e:  # ranking needs the whole pool, so one failed read means no ranking figure
            result["ranking_model"], result["ranking_failed"] = None, str(e)
        result["finished"] = True
    except CapReached as e:
        result["finished"], result["stopped"] = False, str(e)
    result["fields_rules"] = _field_scores(RuleParser(EVAL_AS_OF))
    result["ranking_rules"] = evaluate(k=5, engine=Engine(parser=RuleParser(EVAL_AS_OF)))
    result["calls"], result["spent_usd"] = capped.calls, round(capped.spent, 4)
    (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str))
    return result
