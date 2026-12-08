"""ATS connectors: pull a job and its applicants, rank them, optionally write the score back."""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, List, Optional

from ..engine import Engine
from .ashby import AshbyConnector
from .base import AtsApplication, AtsError, AtsJob, Connector, Http, format_note
from .greenhouse import GreenhouseConnector
from .lever import LeverConnector
from .workable import WorkableConnector

CONNECTORS = {"greenhouse": GreenhouseConnector, "lever": LeverConnector, "ashby": AshbyConnector,
              "workable": WorkableConnector}


def get_connector(name: str, **kw: Any) -> Connector:
    if name not in CONNECTORS:
        raise AtsError(f"Unknown ATS {name}. Use one of {', '.join(CONNECTORS)}.")
    return CONNECTORS[name](**kw)


def approval_code(rows: List[Dict[str, Any]]) -> str:
    """A code tied to these exact notes and recipients. Any change to a note needs a new preview."""
    body = [[r["ats"], r["job_id"], r["application_id"], r["note"]] for r in rows]
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def sync_and_rank(conn: Connector, job_id: str, engine: Optional[Engine] = None, write_back: bool = False,
                  store: Any=None, actor: str = "system", incremental: bool = False, approval: Optional[str] = None) -> List[Dict[str, Any]]:
    """Pull one job and its active applicants, rank them, and return rows for a person to review.

    write_back=True posts the previewed notes, only with the approval code from that preview. It never moves or
    rejects anyone, and the same note is never sent twice.
    """
    engine = engine or Engine()
    job = next((j for j in conn.list_jobs() if j.id == str(job_id)), None)
    if job is None:
        raise AtsError(f"Job {job_id} not found among open jobs in {conn.name}.")
    started = time.time()
    if store is not None:
        store.save_job(job.id, job.title, job.text, conn.name)
    source = f"{conn.name}:{job.id}"
    since = store.last_sync(conn.name, job.id) if (incremental and store is not None) else None
    if since is not None:  # rank the changed ones against the saved pool for this job
        for c in store.pool_for(source):
            engine.add_candidate(c["text"], name=c["name"], cid=c["id"], source=source)
    apps = {a.application_id: a for a in conn.list_applications(job.id, since=since)}
    for a in apps.values():
        engine.add_candidate(a.resume_text or a.name, name=a.name, cid=a.application_id, source=source)
        if store is not None:
            store.save_candidate(a.application_id, a.name, a.resume_text or a.name, source)
    results = engine.rank(engine.make_job(job.text, title=job.title), include_filtered=True)
    rows = []
    for r in results:
        if r.candidate_id not in apps:  # unchanged since the last sync: no new row, no new note
            continue
        note = format_note(r.score, r.why)
        rows.append(dict(r.to_dict(), ats=conn.name, job_id=job.id, application_id=r.candidate_id,
                         ats_candidate_id=apps[r.candidate_id].candidate_id, note=note, written_back=False))
    code = approval_code(rows)
    for row in rows:
        row["approval_code"] = code
    if write_back:
        if store is None:
            raise AtsError("Write-back needs the store, so a note cannot be sent twice.")
        if approval != code:
            raise AtsError("Write-back needs the approval code from a preview of these exact notes.")
        store.audit(actor, "write_back_approved", {"ats": conn.name, "job_id": job.id, "approval_code": code})
        for row in rows:
            app = apps[row["application_id"]]
            if not store.claim_write_back(conn.name, row["application_id"], row["note"]):
                continue  # this exact note was already sent
            try:
                if isinstance(conn, (AshbyConnector, LeverConnector)):
                    conn.write_back(app, row["note"], score=row["score"])
                else:
                    conn.write_back(app, row["note"])
            except AtsError:
                store.finish_write_back(conn.name, row["application_id"], row["note"], "failed")
                raise
            store.finish_write_back(conn.name, row["application_id"], row["note"], "sent")
            row["written_back"] = True
    if store is not None:
        store.audit(actor, "ats_rank", {"ats": conn.name, "job_id": job.id, "applications": len(rows),
                                        "write_back": write_back, "incremental": since is not None})
        store.set_last_sync(conn.name, job.id, started)
        for row in rows:
            store.save_score(dict(row, parser=engine.parser.name))
    return rows


__all__ = ["CONNECTORS", "get_connector", "sync_and_rank", "AtsApplication", "AtsJob", "AtsError", "Http"]
