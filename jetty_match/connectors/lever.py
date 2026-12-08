"""Lever API connector (https://hire.lever.co/developer/documentation).

Auth: Basic, API key as the username. Paging: limit and offset, with hasNext and next.
Notes are posted with perform_as (a Lever user id, JETTY_MATCH_LEVER_USER). With JETTY_MATCH_LEVER_TAGS=1,
write-back also adds a score-band tag such as "JJ Match 60-79".
"""
from __future__ import annotations

import os
from typing import Any, List, Optional

from ..ingest import read_bytes
from .base import AtsApplication, AtsJob, Connector, score_band


class LeverConnector(Connector):
    name = "lever"
    default_base_url = "https://api.lever.co/v1"
    limit = 100

    def _paged(self, path: str, params: Any=None) -> Any:
        params = dict(params or {}, limit=self.limit)
        while True:
            _, data = self._json("GET", path, params=params)
            yield from data.get("data", [])
            if not data.get("hasNext"):
                return
            params["offset"] = data["next"]

    def list_jobs(self) -> List[AtsJob]:
        jobs = []
        for p in self._paged("/postings", {"state": "published"}):
            content = p.get("content") or {}
            parts = [p.get("text", ""), content.get("descriptionPlain", "")]
            for lst in content.get("lists") or []:
                parts.append(lst.get("text", "") + ": " + (lst.get("content") or ""))
            jobs.append(AtsJob(id=p["id"], title=p.get("text", ""), text="\n".join(parts)))
        return jobs

    def list_applications(self, job_id: str, since: Optional[float] = None) -> List[AtsApplication]:
        out = []
        for o in self._paged("/opportunities", {"posting_id": job_id, "archived": "false",
                                                     **({"updated_at_start": int(since * 1000)} if since else {})}):
            _, res = self._json("GET", f"/opportunities/{o['id']}/resumes")
            text, fname = "", ""
            if res.get("data"):
                r = res["data"][-1]
                fname = (r.get("file") or {}).get("name", "resume.pdf")
                text = read_bytes(fname, self._download(
                    f"{self.base_url}/opportunities/{o['id']}/resumes/{r['id']}/download"))
            if not text:
                text = "\n".join([o.get("headline", ""), o.get("location", ""), ", ".join(o.get("tags") or [])])
            out.append(AtsApplication(o["id"], o.get("contact", o["id"]), o.get("name", "Unknown"), text, fname))
        return out

    def write_back(self, app: AtsApplication, note: str, score: Optional[float] = None) -> None:
        params = {"perform_as": self.on_behalf_of} if self.on_behalf_of else None
        self._json("POST", f"/opportunities/{app.application_id}/notes", params=params, body={"value": note})
        # Optional: a score-band tag recruiters can filter on (JETTY_MATCH_LEVER_TAGS=1).
        if score is not None and os.environ.get("JETTY_MATCH_LEVER_TAGS") == "1":
            self._json("POST", f"/opportunities/{app.application_id}/addTags", params=params,
                       body={"tags": [score_band(score)]})
