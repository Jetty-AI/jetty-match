"""The matching engine: a candidate pool, hybrid ranking and natural-language search.

Score (0 to 100) = weighted sum of five parts, then two soft penalties:
  semantic   text similarity between the job and the resume's experience (skills lists left out)
  skills     required skills (weight 1) and preferred skills (weight 0.5), each counted by evidence:
             1.0 used in a role, 0.6 claimed in a summary, 0.35 only listed. Repeats add nothing.
  title      same standard title as the job
  level      junior to executive distance between the job and the person
  field      same field of work (engineering, product, data, ...), with a software-context check
  penalties  each missing must-have multiplies by 0.8 (or filters, if hard_must_haves=True);
             fewer years than required multiplies by up to 0.5.
"""
from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Tuple

from . import taxonomy as tx
from .embed import get_embedder
from .ingest import guess_name
from .locking import synchronized
from .models import Candidate, Job, MatchResult, Profile
from .parse import DOMAINS, get_parser, must_haves_from_text, split_resume


# Email and web addresses: their format only. They usually hold the person's name.
CONTACT = re.compile(r"[^\s@]+@[^\s@]+|(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|org|net|io|dev|me)/\S+")


@dataclass
class Weights:
    """How much each part counts in the final score. They are normalized to sum to 1."""

    semantic: float = 0.20
    skills: float = 0.35
    titles: float = 0.10
    seniority: float = 0.15
    field: float = 0.20
    must_have_penalty: float = 0.8  # multiplier per missing must-have

    def normalized(self) -> "Weights":
        total = (self.semantic + self.skills + self.titles + self.seniority + self.field) or 1.0
        return Weights(self.semantic / total, self.skills / total, self.titles / total, self.seniority / total,
                       self.field / total, self.must_have_penalty)


def _id(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:10]


def skill_score(job: Profile, cand: Profile) -> float:
    want = [(s, 1.0) for s in job.skills] + [(s, 0.5) for s in job.preferred_skills]
    if not want:
        return 0.5
    total = sum(w for _, w in want)
    return sum(w * cand.skill_evidence.get(s, 0.0) for s, w in want) / total


def level_fit(job: Optional[str], cand: Optional[str]) -> float:
    j, c = tx.level_rank(job), tx.level_rank(cand)
    if j is None or c is None:
        return 0.5
    return {0: 1.0, 1: 0.6, 2: 0.2}.get(abs(j - c), 0.0)


def field_score(job: Profile, cand: Profile) -> float:
    f = tx.field_fit(job.work_field, cand.work_field)
    # A software job wants software experience: a physical-goods PM or a media seller fits less.
    if f > 0 and job.software and not cand.software and job.work_field not in (None, "finance", "recruiting"):
        f *= 0.4
    return f


def stuffing_flag(p: Profile) -> Optional[str]:
    """A long skills list with little shown use: flag it for the reviewer (the scoring already discounts it)."""
    listed_only = [s for s, w in p.skill_evidence.items() if w < 0.7]
    if len(p.skill_evidence) >= 10 and len(listed_only) / len(p.skill_evidence) >= 0.6:
        return (f"Possible keyword list: {len(listed_only)} of {len(p.skill_evidence)} skills are listed "
                "with no work shown using them.")
    return None


def unread_flag(p: Profile) -> Optional[str]:
    """The reader found too little to score fairly, so a person should read this one."""
    missing = [label for label, value in (("field of work", p.work_field), ("level", p.seniority), ("years", p.years), ("skills", p.skills))
               if value is None or value == []]
    if len(missing) >= 2:
        return f"Read this one yourself: the resume was hard to read. Not found: {', '.join(missing)}."
    return None


def overqualified_factor(job_level: Optional[str], cand_level: Optional[str],
                         cand_years: Optional[float] = None) -> float:
    """A junior role rarely suits someone two or more levels above it, or with 4 or more years of experience."""
    j, c = tx.level_rank(job_level), tx.level_rank(cand_level)
    if j != 0:
        return 1.0
    if (c is not None and c - j >= 2) or (cand_years is not None and cand_years >= 4):
        return 0.7
    return 1.0


def claimed_not_shown(job: Profile, cand: Profile) -> bool:
    """Lists at least half of the required skills but shows none of them in real work."""
    if len(job.skills) < 2:
        return False
    listed = [s for s in job.skills if 0 < cand.skill_evidence.get(s, 0) < 0.7]
    shown = [s for s in job.skills if cand.skill_evidence.get(s, 0) >= 0.7]
    return not shown and len(listed) * 2 >= len(job.skills)


def years_factor(required: Optional[float], have: Optional[float]) -> float:
    if not required:
        return 1.0
    if have is None:
        return 0.9
    if have >= required:
        return 1.0
    return max(0.5, 1 - 0.6 * (required - have) / required)


def score_breakdown(parts: List[Tuple[str, float]], factors: List[Tuple[str, float]], score: float) -> List[Dict[str, Any]]:
    """Points per part, then points lost to each penalty. Each step is rounded on the running total, so they add up to the score."""
    steps, total = [], 0.0
    for label, value in parts:
        total += value
        steps.append((label, round(total * 100, 1)))
    for label, factor in factors:
        if factor < 1:
            total *= factor
            steps.append((label, round(total * 100, 1)))
    steps[-1] = (steps[-1][0], score)
    before = [0.0] + [t for _, t in steps[:-1]]
    return [{"part": label, "points": round(now - prev, 1)} for (label, now), prev in zip(steps, before)]


@synchronized
class Engine:
    def __init__(self, parser: Any=None, embedder: Any=None, weights: Optional[Weights] = None, hard_must_haves: bool = False) -> None:
        self.lock = threading.RLock()
        self.parser = parser or get_parser()
        self.embedder = embedder or get_embedder()
        self.weights = (weights or Weights()).normalized()
        self.hard_must_haves = hard_must_haves
        self.candidates: Dict[str, Candidate] = {}
        self._vecs: Dict[str, object] = {}
        self._dirty = True

    # ---- pool ----
    def add_candidate(self, text: str, name: Optional[str] = None, cid: Optional[str] = None,
                      source: str = "upload") -> Candidate:
        cid = cid or _id(text)
        if name == cid:  # saved before its name could be recognized
            name = None
        c = Candidate(id=cid, name=name or guess_name(text, cid), text=text,
                      profile=self.parser.parse(text, kind="resume"), source=source)
        self.candidates[cid] = c
        self._dirty = True
        return c

    def make_job(self, text: str, title: Optional[str] = None, must_have: Optional[List[str]] = None,
                 min_years: Optional[float] = None) -> Job:
        prof = self.parser.parse(text, kind="job")
        if must_have is not None:
            must = must_have
        else:
            must = prof.must_have if prof.must_have is not None else must_haves_from_text(text)
        must = sorted({tx.canonical_skill(s) for s in must})
        if min_years is not None:
            prof.years = min_years
        return Job(id=_id(text), title=title or guess_name(text, "Job"), text=text, profile=prof,
                   must_have=must, min_years=prof.years)

    @staticmethod
    def _sem_text(c: Candidate) -> str:
        if c.profile.evidence_text is not None:
            return c.profile.evidence_text
        p = split_resume(c.text)
        text = "\n".join([p["header"], p["summary"], p["experience"]])
        text = CONTACT.sub(" ", text)
        return text.replace(c.name, " ") if c.name else text  # the name plays no part in matching

    def _index(self) -> None:
        if not self._dirty:
            return
        texts = {cid: self._sem_text(c) for cid, c in self.candidates.items()}
        self.embedder.fit(list(texts.values()))
        self._vecs = {cid: self.embedder.embed(t) for cid, t in texts.items()}
        self._dirty = False

    def _semantic(self, text: str) -> Dict[str, float]:
        self._index()
        q = self.embedder.embed(text)
        return {cid: max(0.0, self.embedder.cosine(q, v)) for cid, v in self._vecs.items()}

    def clear(self) -> None:
        self.candidates.clear()
        self._dirty = True

    def remove(self, cid: str) -> None:
        self.candidates.pop(cid, None)
        self._dirty = True

    # ---- ranking ----
    def score(self, job: Job, c: Candidate, sem: float, weights: Optional[Weights] = None) -> MatchResult:
        w, jp, p = weights or self.weights, job.profile, c.profile
        sk = skill_score(jp, p)
        ti = 1.0 if set(jp.titles) & set(p.titles[:1]) else (0.5 if set(jp.titles) & set(p.titles) else
                                                            (0.5 if not jp.titles else 0.0))
        lv = level_fit(jp.seniority, p.seniority)
        fi = field_score(jp, p)
        base = w.semantic * sem + w.skills * sk + w.titles * ti + w.seniority * lv + w.field * fi
        missing = [s for s in job.must_have if p.skill_evidence.get(s, 0) == 0]
        yf = years_factor(job.min_years, p.years)
        of = overqualified_factor(jp.seniority, p.seniority, p.years)
        cf = 0.75 if claimed_not_shown(jp, p) else 1.0
        final = base * (w.must_have_penalty ** len(missing)) * yf * of * cf
        structured = (w.skills * sk + w.titles * ti + w.seniority * lv + w.field * fi) / (1 - w.semantic or 1)
        passed = not (self.hard_must_haves and missing)
        score = round(final * 100, 1)
        breakdown = score_breakdown(
            [("Skills", w.skills * sk), ("Field of work", w.field * fi), ("Text similarity", w.semantic * sem),
             ("Level", w.seniority * lv), ("Title", w.titles * ti)],
            [(f"Missing must-have: {s}", w.must_have_penalty) for s in missing]
            + [("Years of experience not found" if p.years is None else "Below the required years", yf),
               ("Likely overqualified", of), ("Skills listed but not shown in work", cf)], score)
        return MatchResult(
            candidate_id=c.id, name=c.name, score=score, semantic=round(sem, 3),
            structured=round(structured, 3), passed_filters=passed,
            why=explain(job, c, sem, missing, yf, fi),
            matched_skills=sorted(s for s in set(jp.skills) | set(jp.preferred_skills) if p.skill_evidence.get(s)),
            missing_skills=sorted(s for s in jp.skills if not p.skill_evidence.get(s)),
            flags=[f for f in [unread_flag(p), stuffing_flag(p)] if f], breakdown=breakdown,
        )

    def rank(self, job: Job, top_k: Optional[int] = None, include_filtered: bool = False,
             weights: Optional[Weights] = None) -> List[MatchResult]:
        sims = self._semantic(job.text)
        top = max(sims.values(), default=0.0) or 1.0
        results = [self.score(job, c, sims[cid] / top, weights) for cid, c in self.candidates.items()]
        results.sort(key=lambda r: (not r.passed_filters, -r.score, r.candidate_id))  # ties break the same way every run
        if not include_filtered:
            results = [r for r in results if r.passed_filters]
        results = results[:top_k] if top_k else results
        for r in results:
            r.to_ask = self._to_ask(job, self.candidates[r.candidate_id], sims[r.candidate_id] / top, weights)
        return results

    def _to_ask(self, job: Job, c: Candidate, sem: float, weights: Optional[Weights]) -> List[Dict[str, Any]]:
        """Required skills the resume does not show in work, with the job's words, the resume's words if any, and the score
        this person would have if they can show it. The most valuable question comes first."""
        out = []
        for s in job.profile.skills:
            if c.profile.skill_evidence.get(s, 0) < 0.7:
                shown = replace(c, profile=replace(c.profile, skill_evidence={**c.profile.skill_evidence, s: 1.0}))
                out.append({"skill": s, "job_line": job.profile.skill_lines.get(s), "resume_line": c.profile.skill_lines.get(s),
                            "score_if_shown": self.score(job, shown, sem, weights).score})
        return sorted(out, key=lambda q: (-q["score_if_shown"], q["skill"]))

    def rank_jobs(self, c: Candidate, jobs: List[Job]) -> List[Tuple[Job, MatchResult]]:
        """The other way round: the best jobs for one resume. Text similarity is compared across these jobs."""
        text = self._sem_text(c)
        embedder = type(self.embedder)()
        embedder.fit([j.text for j in jobs] + [text])
        mine = embedder.embed(text)
        sims = [max(0.0, embedder.cosine(mine, embedder.embed(j.text))) for j in jobs]
        top = max(sims, default=0.0) or 1.0
        ranked = [(j, self.score(j, c, s / top)) for j, s in zip(jobs, sims)]
        return sorted(ranked, key=lambda x: (-x[1].score, x[0].id))

    # ---- duplicates ----
    def duplicates(self, threshold: float = 0.9) -> List[List[str]]:
        """Groups of candidate ids that look like the same person: same email or phone, or same name with
        near-identical resume text. Shown for a person to merge; nothing is merged automatically."""
        def contacts(t: str) -> Any:
            emails = {e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", t)}
            phones = {re.sub(r"\D", "", p)[-10:] for p in re.findall(r"\+?\d[\d ()-]{8,}\d", t)}
            return emails | {p for p in phones if len(p) == 10}
        self._index()
        ids = list(self.candidates)
        parent = {i: i for i in ids}

        def find(i: Any) -> Any:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        keys: Dict[str, str] = {}
        for i in ids:
            for k in contacts(self.candidates[i].text):
                if k in keys:
                    parent[find(i)] = find(keys[k])
                else:
                    keys[k] = i
        by_name: Dict[str, List[str]] = {}
        for i in ids:
            by_name.setdefault(" ".join(self.candidates[i].name.lower().split()), []).append(i)
        for same in by_name.values():
            for a in range(len(same)):
                for b in range(a + 1, len(same)):
                    if self.embedder.cosine(self._vecs[same[a]], self._vecs[same[b]]) >= threshold:
                        parent[find(same[b])] = find(same[a])
        groups: Dict[str, List[str]] = {}
        for i in ids:
            groups.setdefault(find(i), []).append(i)
        return [sorted(g) for g in groups.values() if len(g) > 1]

    # ---- search ----
    def search(self, query: str, top_k: int = 10, field: Optional[str] = None, level: Optional[str] = None,
               min_years: Optional[float] = None, location: Optional[str] = None) -> List[MatchResult]:
        """Natural-language search, for example 'senior PM with fintech and AI'.

        Filters are the recruiter's explicit choice, so they remove non-matching people
        (unknown years or location count as not matching)."""
        prof = self.parser.parse(query, kind="job")
        q = query.lower()
        prof.domains = sorted(set(prof.domains) | {d for d in DOMAINS if re.search(r"(?<![a-z])" + re.escape(d) + r"(?![a-z])", q)})
        job = Job(id="search", title=query, text=query, profile=prof)
        results = self.rank(job, include_filtered=True)
        for r in results:
            r.to_ask = []  # a search is not a job, so there is nothing to ask about
        if prof.domains:
            for r in results:
                hit = len(set(prof.domains) & set(self.candidates[r.candidate_id].profile.domains)) / len(prof.domains)
                full, r.score = r.score, round(r.score * (0.6 + 0.4 * hit), 1)
                if r.score != full:
                    r.breakdown.append({"part": "Industry not matched", "points": round(r.score - full, 1)})
        def keep(cid: str) -> bool:
            p = self.candidates[cid].profile
            return ((not field or p.work_field == field) and (not level or p.seniority == level)
                    and (min_years is None or (p.years is not None and p.years >= min_years))
                    and (not location or location.lower() in p.locations))
        results = [r for r in results if keep(r.candidate_id)]
        results.sort(key=lambda r: (-r.score, r.candidate_id))
        return results[:top_k]


def explain(job: Job, c: Candidate, sem: float, missing: List[str], years_f: float, field_f: float) -> str:
    """Plain-words reason for a match. Every statement comes from the parsed text; nothing is invented."""
    p, jp = c.profile, job.profile
    parts = []
    if jp.work_field and p.work_field:
        same = tx.field_fit(jp.work_field, p.work_field) >= 1
        thin_software = jp.software and not p.software and field_f > 0
        if same:
            parts.append("Same field of work" + (", but little software work shown." if thin_software else "."))
        elif field_f > 0:
            parts.append("Related field of work" + (", but little software work shown." if thin_software else "."))
        else:
            parts.append(f"Different field: the resume reads as {p.work_field.replace('_', ' ')}.")
    used = [s for s in jp.skills if p.skill_evidence.get(s, 0) >= 0.7]
    listed = [s for s in jp.skills if 0 < p.skill_evidence.get(s, 0) < 0.7]
    old = [s for s in used if p.skill_evidence.get(s, 0) < 1]
    if jp.skills:
        if used:
            parts.append(f"Shows {len(used)} of {len(jp.skills)} required skills in real work: {', '.join(used[:6])}.")
        if old:
            parts.append(f"Last used more than 8 years ago: {', '.join(old[:5])}.")
        if listed:
            parts.append(f"Lists but shows no work using: {', '.join(listed[:5])}.")
        if not used and not listed:
            parts.append("None of the required skills appear.")
    pref = [s for s in jp.preferred_skills if p.skill_evidence.get(s)]
    if pref:
        parts.append(f"Has preferred: {', '.join(pref[:4])}.")
    if p.seniority:
        if jp.seniority and p.seniority != jp.seniority:
            parts.append(f"Level reads as {p.seniority}; the job is {jp.seniority}.")
        elif jp.seniority:
            parts.append(f"Level fits ({p.seniority}).")
    if p.years is not None:
        req = f" against {job.min_years:g} required" if job.min_years else ""
        parts.append(f"About {p.years:g} years of experience{req}.")
    elif job.min_years:
        parts.append("Years of experience not found on the resume.")
    if overqualified_factor(jp.seniority, p.seniority, p.years) < 1:
        parts.append("Likely overqualified for this level.")
    if years_f < 1 and p.years is not None:
        parts.append("Below the required years.")
    shared = sorted(set(jp.domains) & set(p.domains))
    if shared:
        parts.append(f"Industry overlap: {', '.join(shared)}.")
    if claimed_not_shown(jp, p):
        parts.append("Lists most required skills but shows none of them in real work (score lowered).")
    if missing:
        parts.append(f"Missing must-have: {', '.join(missing)} (score lowered, not removed).")
    return " ".join(parts)
