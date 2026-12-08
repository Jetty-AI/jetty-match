"""Rank a public labeled dataset file and compare with its labels. Downloads nothing.

Reads the JSON lines layout published by sky9262/laya-jd-resume-ranking-enja (CC BY 4.0): one job and resume per line,
with a spread of votes from 0 (no match) to 4 (excellent). The labels are model opinions on synthetic people, so this
never counts as proof. The offline parser is the default; the billed model parser runs only when asked for by name.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .engine import Engine
from .parse import RuleParser

JOB_MARK, RESUME_MARK = "### JOB DESCRIPTION\n", "\n\n### CANDIDATE RESUME\n"
Case = Tuple[str, str, str, float]  # group, job text, resume text, expected grade


def read_cases(path: str, lang_pair: str = "en_en") -> List[Case]:
    out = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        d = json.loads(line)
        if d["lang_pair"] != lang_pair:
            continue
        state = d["state"]
        if not state.startswith(JOB_MARK) or state.count(RESUME_MARK) != 1:
            raise ValueError(f"Line {n}: the job and resume markers are not as documented.")
        job, resume = state[len(JOB_MARK):].split(RESUME_MARK)
        votes = d["gold"]["match"]["probabilities"]
        out.append((str(d["jd_id"]), job, resume, sum(int(g) * float(p) for g, p in votes.items())))
    if not out:
        raise ValueError(f"No {lang_pair} cases in {path}.")
    return out


def documents(cases: List[Case]) -> Tuple[List[str], List[str]]:
    return list(dict.fromkeys(c[1] for c in cases)), list(dict.fromkeys(c[2] for c in cases))


def estimate(cases: List[Case], output_tokens: int = 2500, chars_per_token: float = 3.0) -> Dict[str, Any]:
    """Cost of one model read per different document, priced from the table in extract.py. Makes no call."""
    from .extract import ClaudeModel, instructions_for

    jobs, resumes = documents(cases)
    chars = sum(len(t) + len(instructions_for("job")) for t in jobs) + sum(
        len(t) + len(instructions_for("resume")) for t in resumes)
    name = "claude-haiku-5-5"
    price_in, price_out = ClaudeModel.PRICES_PER_MTOK[name][:2]
    n, tokens_in = len(jobs) + len(resumes), int(chars / chars_per_token)
    return {"model": name, "jobs": len(jobs), "resumes": len(resumes), "calls": n, "assumed_input_tokens": tokens_in,
            "assumed_output_tokens": n * output_tokens,
            "estimated_usd": round((tokens_in * price_in + n * output_tokens * price_out) / 1_000_000, 4)}


class _Once:
    """Parse each different document once, so a resume used for several jobs is read (and billed) once."""

    def __init__(self, parser: Any) -> None:
        self.parser, self.name, self.done = parser, parser.name, {}  # type: Any, str, Dict[Tuple[str, str], Any]

    def parse(self, text: str, kind: str = "resume") -> Any:
        key = (kind, text)
        if key not in self.done:
            self.done[key] = self.parser.parse(text, kind=kind)
        return self.done[key]


def run(path: str, parser: Optional[Any] = None, lang_pair: str = "en_en") -> Dict[str, Any]:
    """Share of resume pairs, within one job text, put in the labeled order. 0.5 is what guessing scores."""
    parser = _Once(parser or RuleParser())
    cases = read_cases(path, lang_pair)
    groups: Dict[Tuple[str, str], List[Case]] = {}
    for c in cases:
        groups.setdefault((c[0], c[1]), []).append(c)
    right, pairs, used = 0.0, 0, 0
    for members in groups.values():
        comparable = sum(a[3] != b[3] for i, a in enumerate(members) for b in members[i + 1:])
        if not comparable:
            continue
        used += 1
        engine = Engine(parser=parser)
        for i, c in enumerate(members):
            engine.add_candidate(c[2], cid=str(i), source="dataset")
        job = engine.make_job(members[0][1])
        score = {r.candidate_id: r.score for r in engine.rank(job, include_filtered=True)}
        for i, a in enumerate(members):
            for j in range(i + 1, len(members)):
                b = members[j]
                if a[3] == b[3]:
                    continue
                pairs += 1
                sa, sb = score[str(i)], score[str(j)]
                right += 0.5 if sa == sb else float((sa > sb) == (a[3] > b[3]))
    return {"parser": parser.name, "cases": len(cases), "job_texts": len(groups), "job_texts_compared": used,
            "pairs_compared": pairs, "pairs_in_labeled_order": round(right / pairs, 3) if pairs else None,
            "guessing_would_score": 0.5,
            "note": "Synthetic people and model-made labels. Evidence only, never proof."}
