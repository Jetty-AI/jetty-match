"""Greenhouse Harvest API connector (https://developers.greenhouse.io/harvest.html).

Auth: Basic, API key as the username. Paging: per_page and page, with a Link header
holding rel="next". Notes need an On-Behalf-Of user id (set JETTY_MATCH_GREENHOUSE_USER).
The Harvest key needs read access to jobs, applications and candidates, and write access to
candidate notes only if you use write-back.
"""
from __future__ import annotations

import re
from typing import Any, List, Optional

from ..ingest import read_bytes
from .base import AtsApplication, AtsError, AtsJob, Connector, iso


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", " ", s or "")


class GreenhouseConnector(Connector):
    name = "greenhouse"
    default_base_url = "https://harvest.greenhouse.io/v1"
    per_page = 100

    def _paged(self, path: str, params: Any=None) -> Any:
        params = dict(params or {}, per_page=self.per_page, page=1)
        while True:
            headers, data = self._json("GET", path, params=params)
            yield from data
            if 'rel="next"' not in headers.get("link", "") or not data:
                return
            params["page"] += 1

    def list_jobs(self) -> List[AtsJob]:
        jobs = []
        for j in self._paged("/jobs", {"status": "open"}):
            text = j.get("name", "")
            # Job posts carry the description; jobs themselves often do not.
            for post in self._paged(f"/jobs/{j['id']}/job_posts"):
                text += "\n" + _strip_html(post.get("content", ""))
            jobs.append(AtsJob(id=str(j["id"]), title=j.get("name", ""), text=text))
        return jobs

    def list_applications(self, job_id: str, since: Optional[float] = None) -> List[AtsApplication]:
        out = []
        for a in self._paged("/applications", {"job_id": job_id, "status": "active",
                                                      **({"last_activity_after": iso(since)} if since else {})}):
            if a.get("prospect"):
                continue
            cid = str(a["candidate_id"])
            _, c = self._json("GET", f"/candidates/{cid}")
            name = " ".join(x for x in [c.get("first_name"), c.get("last_name")] if x)
            resumes = [x for x in (a.get("attachments") or c.get("attachments") or []) if x.get("type") == "resume"]
            text, fname = "", ""
            if resumes:
                fname = resumes[-1].get("filename", "resume.pdf")
                # Attachment urls are signed and short-lived; they need no API key.
                text = read_bytes(fname, self._download(resumes[-1]["url"], auth=False))
            out.append(AtsApplication(str(a["id"]), cid, name or "Unknown", text, fname))
        return out

    def write_back(self, app: AtsApplication, note: str) -> None:
        if not self.on_behalf_of:
            raise AtsError("Greenhouse notes need a user id. Set JETTY_MATCH_GREENHOUSE_USER.")
        self._json("POST", f"/candidates/{app.candidate_id}/activity_feed/notes",
                   body={"user_id": int(self.on_behalf_of), "body": note, "visibility": "private"},
                   headers={"On-Behalf-Of": str(self.on_behalf_of)})
