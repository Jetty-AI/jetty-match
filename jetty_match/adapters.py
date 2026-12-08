"""ATS export adapters.

These are starting points, not full integrations. Each maps an exported record to
(id, name, resume text). Live API sync (webhooks, attachment download, writing scores
back to the ATS) is on the roadmap. Field names follow the public export shapes, but
check them against a real export before relying on them.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Tuple

from .ingest import generic_records

Record = Tuple[str, str, str]


def _join(*parts: Any) -> str:
    return "\n".join(str(p) for p in parts if p)


def greenhouse(rows: Iterable[Dict[str, Any]]) -> List[Record]:
    """Greenhouse Harvest candidates export (first_name, last_name, title, company, ...)."""
    out = []
    for r in rows:
        name = " ".join(x for x in [r.get("first_name"), r.get("last_name")] if x)
        employment = r.get("employments") or []
        jobs = [f"{e.get('title', '')} at {e.get('company_name', '')}" for e in employment if isinstance(e, dict)]
        text = r.get("resume_text") or _join(r.get("title"), r.get("company"), *jobs, r.get("notes"))
        out.append((str(r.get("id", name)), name or "Unknown", text))
    return out


def lever(rows: Iterable[Dict[str, Any]]) -> List[Record]:
    """Lever opportunities export (name, headline, location, tags, ...)."""
    out = []
    for r in rows:
        tags = r.get("tags") or []
        text = r.get("resume_text") or _join(
            r.get("headline"), r.get("location"), ", ".join(tags) if isinstance(tags, list) else tags
        )
        out.append((str(r.get("id", r.get("name"))), r.get("name") or "Unknown", text))
    return out


def ashby(rows: Iterable[Dict[str, Any]]) -> List[Record]:
    """Ashby candidate export (name, position, company, location, ...)."""
    out = []
    for r in rows:
        loc = r.get("location")
        if isinstance(loc, dict):
            loc = loc.get("locationSummary")
        text = r.get("resume_text") or _join(r.get("position"), r.get("company"), loc, r.get("notes"))
        out.append((str(r.get("id", r.get("name"))), r.get("name") or "Unknown", text))
    return out


def workday(rows: Iterable[Dict[str, Any]]) -> List[Record]:
    """Workday report export (CSV or JSON from a custom report).

    Column names depend on how the customer built the report, so this looks for common
    labels such as "Candidate ID", "Candidate Name", "Job Application", "Resume Text".
    """
    out = []
    for i, r in enumerate(rows):
        low = {str(k).strip().lower(): v for k, v in r.items()}
        def pick(*keys: Any, _low: Any=low) -> Any:
            return next((_low[k] for k in keys if _low.get(k)), "")
        rid = str(pick("candidate id", "candidate_id", "job application", "id") or i + 1)
        name = pick("candidate name", "candidate", "name", "full name") or "Candidate " + rid
        text = pick("resume text", "resume", "resume_text") or _join(
            pick("current job title", "job title", "title"), pick("current company", "company"),
            pick("skills"), pick("location"), pick("experience"))
        out.append((rid, str(name), str(text)))
    return out


def _labeled(ids: Any, names: Any, firsts: Any, lasts: Any, resumes: Any, details: Any) -> Any:
    """Build a reader from column labels. Matching ignores case, spaces, underscores and hyphens."""
    def norm(k: Any) -> str:
        return "".join(c for c in str(k).lower() if c.isalnum())

    def read(rows: Iterable[Dict[str, Any]]) -> List[Record]:
        out = []
        for i, r in enumerate(rows):
            low = {norm(k): v for k, v in r.items()}

            def pick(labels: Any, row: Any=low) -> Any:
                return next((str(row[norm(x)]).strip() for x in labels if row.get(norm(x))), "")
            rid = pick(ids) or str(i + 1)
            name = pick(names) or " ".join(x for x in (pick(firsts), pick(lasts)) if x) or "Candidate " + rid
            text = pick(resumes) or _join(*[pick([d]) for d in details])
            out.append((rid, name, text))
        return out
    return read


_FIRST, _LAST = ["First Name", "Firstname"], ["Last Name", "Lastname", "Surname"]
_RESUME = ["Resume Text", "Resume", "CV", "CV Text"]
_DETAILS = ["Headline", "Current Title", "Job Title", "Title", "Current Company", "Company", "Skills", "Location",
            "Experience", "Summary"]
# Starter readers: the labels are common export headings, not checked against each vendor's real export.
smartrecruiters = _labeled(["Candidate ID", "ID"], ["Candidate Name", "Name"], _FIRST, _LAST, _RESUME, _DETAILS)
bamboohr = _labeled(["Applicant ID", "Application ID", "ID"], ["Applicant Name", "Name"], _FIRST, _LAST, _RESUME, _DETAILS)
icims = _labeled(["Person ID", "System ID", "Candidate ID", "ID"], ["Full Name", "Person Name", "Name"], _FIRST, _LAST,
                 _RESUME, _DETAILS)
jobvite = _labeled(["Candidate ID", "Application ID", "ID"], ["Candidate Name", "Name"], _FIRST, _LAST, _RESUME, _DETAILS)
workable_export = _labeled(["Candidate ID", "ID"], ["Name", "Candidate Name"], _FIRST, _LAST, _RESUME, _DETAILS)


ADAPTERS: Dict[str, Callable[[Iterable[Dict[str, Any]]], List[Record]]] = {
    "generic": generic_records,
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "workday": workday,
    "workable": workable_export,
    "smartrecruiters": smartrecruiters,
    "bamboohr": bamboohr,
    "icims": icims,
    "jobvite": jobvite,
}
