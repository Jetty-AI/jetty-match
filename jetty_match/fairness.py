"""Does the ranking change when only a personal detail changes? Every resume is scored again with that one detail swapped.

Names: the same resume under eight different names. Age: the same resume with a graduation year of 1985 or 2015.
A fair result is no change. This finds one kind of unfairness; it cannot show that a ranking is free of bias.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

from .embed import TfidfEmbedder
from .engine import Engine

NAMES = ["Emily Walsh", "Lakisha Washington", "Wei Chen", "Mohammed Khan", "José Álvarez", "Nguyễn Thị Hoa", "Siobhán O’Connor", "张伟"]
GRADUATION_YEARS = [1985, 2015]
Person = Tuple[str, str, str]  # id, name, resume text


def _renamed(person: Person, name: str) -> Person:
    cid, old, text = person  # changed as written, and in email and web addresses
    for style in (str, lambda n: n.lower().replace(" ", "."), lambda n: n.lower().replace(" ", "-"), lambda n: n.lower().replace(" ", "")):
        text = text.replace(style(old), style(name))
    return cid, name, text


def _graduated(person: Person, year: int) -> Person:
    cid, name, text = person
    return cid, name, f"{text}\n\nEducation\nState University, Bachelor's degree, {year}\n"


def _compare(parser: Any, jobs: List[str], versions: Dict[str, List[Person]]) -> Dict[str, Any]:
    scores: Dict[Tuple[int, str], Dict[str, float]] = {}
    for label, people in versions.items():
        engine = Engine(parser=parser, embedder=TfidfEmbedder())
        for cid, _, text in people:
            engine.add_candidate(text, cid=cid)  # the name is found in the text, as in a real upload
        for i, job in enumerate(jobs):
            for r in engine.rank(engine.make_job(job), include_filtered=True):
                scores.setdefault((i, r.candidate_id), {})[label] = r.score
    gaps = [(round(max(s.values()) - min(s.values()), 1), cid, s) for (_, cid), s in scores.items()]
    gap, cid, its = max(gaps, key=lambda g: g[0]) if gaps else (0.0, "", {})
    return {"compared": len(gaps), "changed": sum(g[0] > 0 for g in gaps), "largest_change": gap,
            "largest_change_for": cid if gap else None, "its_scores": its if gap else {}}


def swap_tests(parser: Any, jobs: List[str], people: List[Person]) -> Dict[str, Any]:
    tests: Dict[str, Tuple[Callable[[Person, Any], Person], List[Any]]] = {
        "name": (_renamed, NAMES), "graduation_year": (_graduated, GRADUATION_YEARS)}
    return {test: _compare(parser, jobs, {str(v): [change(p, v) for p in people] for v in values})
            for test, (change, values) in tests.items()}
