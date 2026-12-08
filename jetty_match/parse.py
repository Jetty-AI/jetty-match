"""Turn raw resume or job text into a typed Profile.

Two parsers:
- RuleParser: offline, no network. Maps words to the standard lists in taxonomy.py,
  splits a resume into experience, summary and skills-list parts to weigh evidence,
  computes years from date ranges, and reads level and field from titles.
- FactParser (extract.py): the model reads the document and code keeps typed facts. Used when a key is set.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import taxonomy as tx
from .models import Profile

DOMAINS = {
    "fintech": ["fintech", "payments", "banking", "lending", "credit card", "trading", "neobank", "brokerage"],
    "healthcare": ["healthcare", "health tech", "clinical", "hospital", "patient", "ehr", "medical"],
    "ecommerce": ["ecommerce", "e-commerce", "retail", "marketplace", "checkout"],
    "ai": ["artificial intelligence", "machine learning", "llm", "generative ai"],
    "saas": ["saas", "b2b software", "subscription software"],
    "edtech": ["edtech", "education technology", "learning platform"],
    "logistics": ["logistics", "supply chain", "shipping", "fleet"],
    "security": ["cybersecurity", "security operations", "threat detection"],
    "hr tech": ["hr tech", "recruiting software", "applicant tracking", "talent platform"],
}
DEGREES = ["phd", "ph.d", "master", "m.s.", "mba", "bachelor", "b.s.", "b.a.", "associate degree"]
LOCATIONS = ["remote", "new york", "san francisco", "seattle", "austin", "boston", "chicago", "london",
             "toronto", "bangalore", "berlin", "los angeles", "denver", "atlanta", "hybrid"]
NUM_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())}
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), start=1)}

LIST_HEADERS = r"(?:technical\s+)?skills|technologies|tech stack|tools|core competencies|competencies|languages|keywords|expertise"
SUMMARY_HEADERS = r"summary|profile|about|objective|about me"
EDU_HEADERS = r"education|certifications?|courses"
EXP_HEADERS = r"experience|work experience|employment|professional experience|work history|projects"
PREFERRED_MARK = re.compile(r"preferred|nice[- ]to[- ]have|bonus|\ba plus\b|is a plus|are a plus|pluses|ideally", re.I)
PREF_HEADER = re.compile(r"^\s*(?:preferred|nice[- ]to[- ]haves?|bonus(?: points)?|pluses)\b.*$", re.I)
REQ_HEADER = re.compile(r"^\s*(?:requirements?|required|qualifications|minimum qualifications|must[- ]haves?|what you(?:'ll)? (?:need|bring)|you have|about you|who you are)\b", re.I)


# ---------------------------------------------------------------- sections

def _header(line: str, pattern: str) -> Optional[str]:
    """If the line is a section header of this kind, return any text after the colon."""
    m = re.match(r"^\s*(?:" + pattern + r")\s*[:\-]?\s*(.*)$", line, re.I)
    if not m:
        return None
    rest = m.group(1)
    # a header line is short or carries a list after a colon
    if rest and not re.match(r"^\s*(?:" + pattern + r")\s*[:\-]", line, re.I):
        return None
    return rest


def split_resume(text: str) -> Dict[str, str]:
    """Split resume text into header, summary, experience, skills list and education."""
    parts: Dict[str, List[str]] = {"header": [], "summary": [], "experience": [], "skills": [], "education": []}
    current = "header"
    for i, line in enumerate(text.splitlines()):
        s = line.strip()
        if not s:
            continue
        for name, pat in (("skills", LIST_HEADERS), ("summary", SUMMARY_HEADERS),
                          ("education", EDU_HEADERS), ("experience", EXP_HEADERS)):
            rest = _header(s, pat)
            if rest is not None:
                current = name
                if rest:
                    parts[name].append(rest)
                break
        else:
            if current == "header" and i > 6:
                current = "experience"
            parts[current].append(s)
    return {k: "\n".join(v) for k, v in parts.items()}


# ---------------------------------------------------------------- years

def _num(s: str) -> Optional[float]:
    s = s.lower()
    if s.isdigit():
        return float(s)
    return float(NUM_WORDS[s]) if s in NUM_WORDS else None


YEARS_PHRASE = re.compile(
    r"(?:(at least|minimum of|min\.?|over|more than)\s+)?(\d{1,2}|" + "|".join(NUM_WORDS) +
    r")\s*\+?\s*(?:or more\s+)?(?:full[- ]time\s+)?(?:years?|yrs?)\b", re.I)


RANGE_YEARS = re.compile(r"(\d{1,2}|" + "|".join(NUM_WORDS) + r")\s*(?:-|to|–)\s*(?:\d{1,2}|" + "|".join(NUM_WORDS) +
                         r")\s*\+?\s*(?:years?|yrs?)\b", re.I)


def line_at(text: str, start: int, end: int) -> str:
    stop = text.find("\n", end)
    return text[text.rfind("\n", 0, start) + 1: stop if stop != -1 else len(text)]


def years_phrases(text: str) -> List[float]:
    """Year counts in phrases like '5+ years', 'at least seven years', 'three to five years' (lower bound)."""
    out = []
    for m in RANGE_YEARS.finditer(text):
        n = _num(m.group(1))
        if n is not None and 0 < n <= 40:
            out.append(n)
    text = RANGE_YEARS.sub(" ", text)
    for m in YEARS_PHRASE.finditer(text):
        n = _num(m.group(2))
        if n is not None and 0 < n <= 40:
            out.append(n)
    return out


DATE = r"(?:(?P<{p}m>jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?(?P<{p}y>(?:19|20)\d{{2}})"
RANGE = re.compile(DATE.format(p="a") + r"\s*(?:-|–|—|to|until)\s*(?:" + DATE.format(p="b") +
                   r"|(?P<now>present|current|now|today))", re.I)


def years_from_dates(text: str, today: Optional[_dt.date] = None, field: Optional[str] = None,
                     lines: Optional[List[str]] = None) -> Optional[float]:
    """Total years worked from date ranges, with overlapping jobs counted once.

    With `field`, only roles whose title is in that field or a related one count (a service job before a career
    change does not add to engineering years). Lines with no recognizable title then do not count either.
    The counted lines are added to `lines`."""
    today = today or _dt.date.today()
    spans: List[Tuple[int, int]] = []
    for m in RANGE.finditer(text):
        if field is not None:
            hits = tx.titles_in(line_at(text, m.start(), m.end()))
            if not hits:
                continue
            best = max(hits, key=lambda h: len(h[1]))[1]
            if tx.field_fit(field, tx.field_of(best)) < 0.4:
                continue
        sm = MONTHS.get((m.group("am") or "jan")[:3].lower(), 1)
        start = int(m.group("ay")) * 12 + sm - 1
        if m.group("now"):
            end = today.year * 12 + today.month - 1
        else:
            em = MONTHS.get((m.group("bm") or "dec")[:3].lower(), 12) if m.group("bm") else (6 if not m.group("am") else 12)
            end = int(m.group("by")) * 12 + em - 1
        if end >= start and end - start < 50 * 12:
            spans.append((start, end))
            if lines is not None:
                lines.append(line_at(text, m.start(), m.end()))
    if not spans:
        return None
    spans.sort()
    total, (cs, ce) = 0, spans[0]
    for s, e in spans[1:]:
        if s <= ce:
            ce = max(ce, e)
        else:
            total += ce - cs + 1
            cs, ce = s, e
    total += ce - cs + 1
    return round(total / 12, 1)


# ---------------------------------------------------------------- resume

def _software(text: str) -> bool:
    t = text.lower()
    return sum(1 for w in tx.SOFTWARE_CONTEXT if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t)) >= 2


def _current_title(parts: Dict[str, str]) -> Tuple[Optional[str], Optional[str]]:
    """(canonical title, the line it was found on) for the most recent role."""
    for section in ("header", "experience"):
        for line in parts[section].splitlines():
            hits = tx.titles_in(line)
            if hits:
                # longest match on the line is the most specific title
                return max(hits, key=lambda h: len(h[1]))[1], line
    return None, None


def parse_resume(text: str, today: Optional[_dt.date] = None) -> Profile:
    parts = split_resume(text)
    evidence: Dict[str, float] = {}
    shown: Dict[str, str] = {}

    def found(where: str, weight: float) -> None:
        for s, line in tx.skill_lines(where).items():
            if weight > evidence.get(s, 0.0):
                evidence[s], shown[s] = weight, line

    for section, weight in (("skills", 0.35), ("header", 0.35), ("summary", 0.6)):
        found(parts[section], weight)
    # Experience: full weight, or 0.7 when the role holding the skill ended more than 8 years ago.
    today = today or _dt.date.today()
    this_year = today.year
    weight = 1.0
    for entry in parts["experience"].splitlines():
        m = RANGE.search(entry)
        if m:
            end = this_year if m.group("now") else int(m.group("by"))
            weight = 1.0 if this_year - end <= 8 else 0.7
        found(entry, weight)
    title, line = _current_title(parts)
    field = tx.field_of(title)
    dated = parts["experience"] + "\n" + parts["header"]
    years_lines: List[str] = []
    years = years_from_dates(dated, today, field=field, lines=years_lines) if field else None
    if years is None:
        years = years_from_dates(dated, today, lines=years_lines)
    if years is None:
        phrases = years_phrases(parts["summary"] + "\n" + parts["header"] + "\n" + parts["experience"])
        years = max(phrases) if phrases else None
        years_lines = [ln for s in ("summary", "header", "experience") for ln in parts[s].splitlines() if years in years_phrases(ln)][:1]
    level = tx.level_in(line) if line else None
    by_years = tx.level_from_years(years)
    if level is None:
        level = by_years
    elif by_years and tx.LEVELS.index(level) - tx.LEVELS.index(by_years) >= 2 and level != "executive":
        level = tx.LEVELS[tx.LEVELS.index(by_years) + 1]  # a big title on few years reads one step above the years
    all_titles = []
    for _, t in tx.titles_in(parts["header"] + "\n" + parts["experience"]):
        if t not in all_titles:
            all_titles.append(t)
    low = " " + text.lower() + " "
    return Profile(
        skills=sorted(evidence), titles=all_titles, years=years, seniority=level,
        domains=sorted(d for d, kws in DOMAINS.items() if any(k in low for k in kws)),
        education=[d for d in DEGREES if d in low],
        locations=[x for x in LOCATIONS if re.search(r"(?<![a-z])" + re.escape(x) + r"(?![a-z])", low)],
        work_field=tx.field_of(title), skill_evidence=evidence, skill_lines=shown, years_lines=years_lines,
        software=_software(parts["experience"] + "\n" + parts["summary"])
        or sum(1 for s, w in evidence.items() if w >= 1 and s in tx.SOFTWARE_SKILLS) >= 2,
    )


# ---------------------------------------------------------------- job

def split_job(text: str) -> Tuple[str, str]:
    """(required text, preferred text)."""
    req: List[str] = []
    pref: List[str] = []
    mode = "req"
    for line in text.splitlines():
        if PREF_HEADER.match(line):
            mode = "pref"
        elif REQ_HEADER.match(line):
            mode = "req"
        (pref if mode == "pref" or PREFERRED_MARK.search(line) else req).append(line)
    return "\n".join(req), "\n".join(pref)


def parse_job(text: str) -> Profile:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    req, pref = split_job(text)
    req_lines, pref_lines = tx.skill_lines(req), tx.skill_lines(pref)
    required = sorted(req_lines)
    preferred = sorted(s for s in pref_lines if s not in req_lines)
    req_years = years_phrases(req) or years_phrases(text)
    years = min(req_years) if req_years else None
    hits = tx.titles_in(first) or tx.titles_in("\n".join(lines[:4]))
    title = max(hits, key=lambda h: len(h[1]))[1] if hits else None
    stated = re.search(r"^[^\S\n]*(?:level|seniority)\s*:\s*(.+)$", text, re.I | re.M)
    stated_level = None
    if stated:
        v = stated.group(1)
        stated_level = tx.level_in(v) or ("lead" if re.search(r"\bmanager\b", v, re.I) else None)
    level = stated_level or tx.level_in(first) or tx.level_from_years(years)
    low = " " + text.lower() + " "
    return Profile(
        skills=required, titles=[title] if title else [], years=years, seniority=level,
        domains=sorted(d for d, kws in DOMAINS.items() if any(k in low for k in kws)),
        education=[d for d in DEGREES if d in low],
        locations=[x for x in LOCATIONS if re.search(r"(?<![a-z])" + re.escape(x) + r"(?![a-z])", low)],
        work_field=tx.field_of(title), skill_evidence={s: 1.0 for s in required},
        skill_lines={**pref_lines, **req_lines}, preferred_skills=preferred, software=_software(text) or len(set(required) & tx.SOFTWARE_SKILLS) >= 2,
    )


class RuleParser:
    name = "rules"

    def __init__(self, today: Optional[_dt.date] = None) -> None:
        self.today = today  # None means the real date; a fixed date makes "present" roles measure the same every day

    def parse(self, text: str, kind: str = "resume") -> Profile:
        return parse_job(text) if kind == "job" else parse_resume(text, self.today)


def get_parser(prefer_llm: Optional[bool] = None, today: Optional[_dt.date] = None, store: Any = None) -> Any:
    """The model parser when a key is set or it is forced; otherwise the labeled offline mode. Failures are raised."""
    mode = os.environ.get("JETTY_MATCH_PARSER", "auto")
    if prefer_llm is None:
        prefer_llm = mode == "model" or (mode == "auto" and bool(os.environ.get("ANTHROPIC_API_KEY")))
    if prefer_llm:
        from .extract import ClaudeModel, FactParser
        from .store import Store

        # Always with a store, so every billed call is recorded and no text is paid for twice.
        return FactParser(ClaudeModel(), store=store or Store(), today=today)
    return RuleParser(today)


# kept for callers of the first version
def extract_skills(text: str) -> List[str]:
    return tx.skills_in(text)


def normalize_skill(s: str) -> str:
    return tx.canonical_skill(s)


def seniority_rank(level: Optional[str]) -> Optional[int]:
    return tx.level_rank(level)


def must_haves_from_text(text: str) -> List[str]:
    """Skills on a 'Must have:' line in a job description, mapped to the standard list."""
    out: List[str] = []
    for m in re.finditer(r"must[- ]haves?\s*:([^\n]*)", text, re.I):
        out.extend(tx.skills_in(m.group(1)))
    return sorted(set(out))


def unique(xs: Iterable[str]) -> List[str]:
    return sorted(set(xs))
