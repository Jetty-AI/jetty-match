"""Typed records used across the engine."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Profile:
    """Structured fields pulled from a resume or a job description."""

    skills: List[str] = field(default_factory=list)
    titles: List[str] = field(default_factory=list)
    years: Optional[float] = None
    seniority: Optional[str] = None  # junior, mid, senior, lead, executive
    domains: List[str] = field(default_factory=list)
    education: List[str] = field(default_factory=list)
    locations: List[str] = field(default_factory=list)
    # field of work, from the standard title list (engineering, product, data, ...)
    work_field: Optional[str] = None
    # skill -> evidence weight: 1.0 used in a role, 0.6 claimed in a summary, 0.35 only listed
    skill_evidence: Dict[str, float] = field(default_factory=dict)
    # skill -> the line of the document that shows it
    skill_lines: Dict[str, str] = field(default_factory=dict)
    # the lines the years were counted from
    years_lines: List[str] = field(default_factory=list)
    # job side only: skills under preferred or nice-to-have
    preferred_skills: List[str] = field(default_factory=list)
    # true when the text is about software work
    software: bool = False
    # job side, model parser: skills the job marks as must-have (None means not read by the model)
    must_have: Optional[List[str]] = None
    # model parser: the quoted work evidence used for text similarity
    evidence_text: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Candidate:
    id: str
    name: str
    text: str
    profile: Profile = field(default_factory=Profile)
    source: str = "upload"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("text")
        return d


@dataclass
class Job:
    id: str
    title: str
    text: str
    profile: Profile = field(default_factory=Profile)
    must_have: List[str] = field(default_factory=list)  # skills that must appear
    min_years: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("text")
        return d


@dataclass
class MatchResult:
    candidate_id: str
    name: str
    score: float
    semantic: float
    structured: float
    passed_filters: bool
    why: str
    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)  # things a reviewer should look at
    breakdown: List[Dict[str, Any]] = field(default_factory=list)  # {part, points}; the points add up to the score
    to_ask: List[Dict[str, Any]] = field(default_factory=list)  # {skill, job_line, resume_line, score_if_shown}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
