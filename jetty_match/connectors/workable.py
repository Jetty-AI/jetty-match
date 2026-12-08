"""Workable API connector (https://workable.readme.io/reference).

Auth: Bearer token (an API access token with r_jobs and r_candidates; w_candidates only for write-back).
Base URL: https://<subdomain>.workable.com/spi/v3, so set JETTY_MATCH_WORKABLE_URL for each customer.
Paging: each list returns paging.next, a full URL for the next page.
Comments are posted as a member: set JETTY_MATCH_WORKABLE_USER to a Workable member id.
"""
from __future__ import annotations

import re
from typing import Any, List, Optional

from ..ingest import read_bytes
from .base import AtsApplication, AtsError, AtsJob, Connector, iso


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "\n", s or "")


class WorkableConnector(Connector):
    name = "workable"
    default_base_url = ""  # per customer: https://<subdomain>.workable.com/spi/v3
    auth = "bearer"

    def _paged(self, path: str, key: str, params: Any=None) -> Any:
        url: Optional[str] = path
        params = dict(params or {}, limit=100)
        while url:
            _, data = self._json("GET", str(url), params=params)
            yield from data.get(key, [])
            url, params = (data.get("paging") or {}).get("next"), None

    def list_jobs(self) -> List[AtsJob]:
        if not self.base_url:
            raise AtsError("Set JETTY_MATCH_WORKABLE_URL to https://<subdomain>.workable.com/spi/v3")
        jobs = []
        for j in self._paged("/jobs", "jobs", {"state": "published"}):
            _, d = self._json("GET", f"/jobs/{j['shortcode']}")
            text = "\n".join([d.get("title", ""), _strip_html(d.get("description", "")),
                              _strip_html(d.get("requirements", ""))])
            jobs.append(AtsJob(id=j["shortcode"], title=j.get("title", ""), text=text))
        return jobs

    def list_applications(self, job_id: str, since: Optional[float] = None) -> List[AtsApplication]:
        out = []
        for c in self._paged("/candidates", "candidates", {"shortcode": job_id, **({"updated_after": iso(since)} if since else {})}):
            if c.get("disqualified"):
                continue
            _, d = self._json("GET", f"/candidates/{c['id']}")
            cand = d.get("candidate", d)
            text, fname = "", ""
            if cand.get("resume_url"):
                ext = re.search(r"\.(pdf|docx|txt)(?:\?|$)", cand["resume_url"])
                fname = "resume." + (ext.group(1) if ext else "pdf")
                text = read_bytes(fname, self._download(cand["resume_url"], auth=False))
            if not text.strip():
                lines = [cand.get("headline", ""), cand.get("summary", "")]
                for e in cand.get("experience_entries") or []:
                    lines.append(f"{e.get('title', '')}, {e.get('company', '')}, {e.get('start_date', '')} - "
                                 f"{e.get('end_date') or 'Present'}\n{e.get('summary', '')}")
                text = "\n".join(x for x in lines if x)
            out.append(AtsApplication(str(cand["id"]), str(cand["id"]), cand.get("name", "Unknown"), text, fname))
        return out

    def write_back(self, app: AtsApplication, note: str) -> None:
        if not self.on_behalf_of:
            raise AtsError("Workable comments need a member id. Set JETTY_MATCH_WORKABLE_USER.")
        self._json("POST", f"/candidates/{app.candidate_id}/comments",
                   body={"member_id": self.on_behalf_of, "comment": {"body": note}})
