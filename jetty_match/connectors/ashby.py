"""Ashby API connector (https://developers.ashbyhq.com).

Auth: Basic, API key as the username. Every endpoint is a POST with a JSON body.
Paging: cursor, with moreDataAvailable and nextCursor. The key needs candidatesRead and
jobsRead; candidatesWrite only if you use write-back. If JETTY_MATCH_ASHBY_FIELD holds a
custom field id, the score is also written to that field on the application.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from ..ingest import read_bytes
from .base import AtsApplication, AtsError, AtsJob, Connector


class AshbyConnector(Connector):
    name = "ashby"
    default_base_url = "https://api.ashbyhq.com"

    def _rpc(self, method: str, body: Dict[str, Any]) -> Dict[str, Any]:
        _, data = self._json("POST", "/" + method, body=body)
        if not data.get("success", False):
            raise AtsError(f"ashby {method} failed: {data.get('errors')}")
        return dict(data)

    def _paged(self, method: str, body: Dict[str, Any]) -> Any:
        body = dict(body, limit=100)
        while True:
            data = self._rpc(method, body)
            yield from data.get("results", [])
            if not data.get("moreDataAvailable"):
                return
            body["cursor"] = data["nextCursor"]

    def list_jobs(self) -> List[AtsJob]:
        jobs = []
        for j in self._paged("job.list", {"status": ["Open"]}):
            text = j.get("title", "")
            for pid in j.get("jobPostingIds") or []:
                post = self._rpc("jobPosting.info", {"jobPostingId": pid})["results"]
                text += "\n" + (post.get("descriptionPlain") or "")
            jobs.append(AtsJob(id=j["id"], title=j.get("title", ""), text=text))
        return jobs

    def list_applications(self, job_id: str, since: Optional[float] = None) -> List[AtsApplication]:
        # Ashby filters on creation time, so a changed older application is picked up only by a full sync.
        out = []
        for a in self._paged("application.list", {"jobId": job_id, "status": "Active",
                                                       **({"createdAfter": int(since * 1000)} if since else {})}):
            cand = a.get("candidate") or {}
            info = self._rpc("candidate.info", {"id": cand["id"]})["results"]
            handle = info.get("resumeFileHandle") or {}
            text, fname = "", handle.get("name", "")
            if handle.get("handle"):
                url = self._rpc("file.info", {"fileHandle": handle["handle"]})["results"]["url"]
                text = read_bytes(fname or "resume.pdf", self._download(url, auth=False))
            out.append(AtsApplication(a["id"], cand["id"], info.get("name") or cand.get("name", "Unknown"), text, fname))
        return out

    def write_back(self, app: AtsApplication, note: str, score: Optional[float] = None) -> None:
        self._rpc("candidate.createNote", {"candidateId": app.candidate_id, "note": note, "sendNotifications": False})
        field_id = os.environ.get("JETTY_MATCH_ASHBY_FIELD")
        if field_id and score is not None:
            self._rpc("customField.setValue", {"objectId": app.application_id, "objectType": "Application",
                                               "fieldId": field_id, "fieldValue": score})
