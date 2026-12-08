"""Mock Greenhouse, Lever and Ashby servers for local tests. Run with `jetty-match mock-ats`.

They copy the request and response shapes the connectors rely on, serve the synthetic
sample resumes, use small page sizes so paging is exercised, check that a key is sent,
and record every note written so tests can read them back.
"""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response

DATA = Path(__file__).resolve().parent.parent / "sample_data"
PAGE = 3  # small on purpose, so paging runs


def _resumes() -> List[Dict[str, Any]]:
    out = []
    for p in sorted((DATA / "resumes").glob("*.txt")):
        rid = p.stem.split("_")[0]
        name = p.read_text().splitlines()[0]
        out.append({"rid": rid, "name": name, "file": p.name, "bytes": p.read_bytes()})
    return out


JOBS = {p.stem: p.read_text() for p in sorted((DATA / "jobs").glob("*.txt"))} if (DATA / "jobs").exists() else {}
# Which sample resumes applied to which sample job.
APPLIED = {
    "j1_senior_backend_fintech": ["r01", "r02", "r03", "r04", "r05", "r06", "r17"],
    "j2_senior_pm_fintech_ai": ["r07", "r08", "r09", "r10", "r11", "r12", "r19"],
    "j3_data_scientist_health": ["r13", "r14", "r15", "r16", "r17", "r20", "r12"],
}


def _auth(authorization: Optional[str]) -> None:
    if not authorization or not authorization.startswith("Basic "):
        raise HTTPException(401, "missing key")
    if not base64.b64decode(authorization[6:]).decode().split(":")[0]:
        raise HTTPException(401, "empty key")


def build_app() -> FastAPI:
    app = FastAPI(title="Mock ATS")
    resumes = {r["rid"]: r for r in _resumes()}
    jobs = list(JOBS.items())
    app.state.notes = []  # (ats, target id, text)
    app.state.updated = {}  # resume id -> unix seconds last changed (default 0), for incremental sync tests

    def changed(rid: str, since: Optional[float]) -> bool:
        return since is None or app.state.updated.get(rid, 0) > since

    def from_iso(v: Optional[str]) -> Optional[float]:
        if not v:
            return None
        import datetime as dt
        return dt.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp()

    def from_ms(v: Any) -> Optional[float]:
        return int(v) / 1000 if v not in (None, "") else None
    app.state.fields = []

    def page(items: Any, n: Any) -> Any:
        start = (n - 1) * PAGE
        return items[start:start + PAGE], start + PAGE < len(items)

    # ---------- Greenhouse Harvest ----------
    gh_jobs: List[Dict[str, Any]] = [{"id": 1000 + i, "name": t.splitlines()[0], "key": k} for i, (k, t) in enumerate(jobs)]
    gh_apps: List[Dict[str, Any]] = [{"id": 5000 + n, "candidate_id": 9000 + int(rid[1:]), "prospect": False, "job": j["id"], "rid": rid}
               for j in gh_jobs for n, rid in enumerate(APPLIED[j["key"]], start=j["id"] * 10)]

    def link(request: Request, more: bool, n: int) -> Any:
        return {"link": f'<{request.url}>; rel="next"'} if more else {}

    @app.get("/greenhouse/v1/jobs")
    def gh_list_jobs(request: Request, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        n = int(request.query_params.get("page", 1))
        items, more = page([{"id": j["id"], "name": j["name"]} for j in gh_jobs], n)
        return JSONResponse(items, headers=link(request, more, n))

    @app.get("/greenhouse/v1/jobs/{jid}/job_posts")
    def gh_posts(jid: int, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        j = next(j for j in gh_jobs if j["id"] == jid)
        return [{"id": jid * 2, "content": "<p>" + JOBS[j["key"]].replace("\n", "</p><p>") + "</p>"}]

    @app.get("/greenhouse/v1/applications")
    def gh_apps_list(request: Request, job_id: int, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        n = int(request.query_params.get("page", 1))
        since = from_iso(request.query_params.get("last_activity_after"))
        rows = [a for a in gh_apps if a["job"] == job_id and changed(a["rid"], since)]
        items, more = page(rows, n)
        base = str(request.base_url).rstrip("/")
        return JSONResponse([{
            "id": a["id"], "candidate_id": a["candidate_id"], "prospect": False, "status": "active",
            "attachments": [{"filename": resumes[a["rid"]]["file"], "type": "resume",
                             "url": f"{base}/files/{a['rid']}?sig=signed"}],
        } for a in items], headers=link(request, more, n))

    @app.get("/greenhouse/v1/candidates/{cid}")
    def gh_candidate(cid: int, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        first, *rest = resumes["r%02d" % (cid - 9000)]["name"].split()
        return {"id": cid, "first_name": first, "last_name": " ".join(rest)}

    @app.post("/greenhouse/v1/candidates/{cid}/activity_feed/notes")
    async def gh_note(cid: int, request: Request, authorization: str = Header(None),
                      on_behalf_of: str = Header(None)) -> Any:
        _auth(authorization)
        if not on_behalf_of:
            raise HTTPException(403, "On-Behalf-Of required")
        body = await request.json()
        app.state.notes.append(("greenhouse", str(cid), body["body"]))
        return {"id": len(app.state.notes), "body": body["body"]}

    # ---------- Lever ----------
    lv_posts = [{"id": f"post-{k}", "text": t.splitlines()[0], "key": k} for k, t in jobs]

    def lv_page(items: Any, offset: Any) -> Any:
        start = int(offset or 0)
        chunk = items[start:start + PAGE]
        more = start + PAGE < len(items)
        return {"data": chunk, "hasNext": more, **({"next": str(start + PAGE)} if more else {})}

    @app.get("/lever/v1/postings")
    def lv_postings(offset: Optional[str] = None, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        return lv_page([{"id": p["id"], "text": p["text"],
                         "content": {"descriptionPlain": JOBS[p["key"]], "lists": []}} for p in lv_posts], offset)

    @app.get("/lever/v1/opportunities")
    def lv_opps(posting_id: str, offset: Optional[str] = None, updated_at_start: Optional[str] = None, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        key = posting_id.replace("post-", "")
        since = from_ms(updated_at_start)
        return lv_page([{"id": f"opp-{key[:2]}-{rid}", "contact": f"contact-{rid}", "name": resumes[rid]["name"],
                         "headline": "", "tags": []} for rid in APPLIED[key] if changed(rid, since)], offset)

    @app.get("/lever/v1/opportunities/{oid}/resumes")
    def lv_resumes(oid: str, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        rid = oid.split("-")[-1]
        return {"data": [{"id": f"res-{rid}", "file": {"name": resumes[rid]["file"]}}]}

    @app.get("/lever/v1/opportunities/{oid}/resumes/{res}/download")
    def lv_download(oid: str, res: str, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        return Response(resumes[res.replace("res-", "")]["bytes"], media_type="text/plain")

    @app.post("/lever/v1/opportunities/{oid}/notes")
    async def lv_note(oid: str, request: Request, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        body = await request.json()
        app.state.notes.append(("lever", oid, body["value"]))
        return {"data": {"noteId": f"note-{len(app.state.notes)}"}}

    @app.post("/lever/v1/opportunities/{oid}/addTags")
    async def lv_tags(oid: str, request: Request, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        app.state.fields.append({"lever": oid, "tags": (await request.json())["tags"]})
        return {"data": {"id": oid}}

    # ---------- Ashby (all POST) ----------
    ab_jobs = [{"id": f"ab-job-{k}", "title": t.splitlines()[0], "jobPostingIds": [f"ab-post-{k}"], "key": k}
               for k, t in jobs]

    def ab_page(items: Any, body: Any) -> Any:
        start = int(body.get("cursor") or 0)
        more = start + PAGE < len(items)
        return {"success": True, "results": items[start:start + PAGE], "moreDataAvailable": more,
                **({"nextCursor": str(start + PAGE)} if more else {})}

    @app.post("/ashby/{method}")
    async def ashby(method: str, request: Request, authorization: str = Header(None)) -> Any:
        _auth(authorization)
        body = await request.json()
        base = str(request.base_url).rstrip("/")
        if method == "job.list":
            return ab_page([{k: v for k, v in j.items() if k != "key"} for j in ab_jobs], body)
        if method == "jobPosting.info":
            key = body["jobPostingId"].replace("ab-post-", "")
            return {"success": True, "results": {"id": body["jobPostingId"], "descriptionPlain": JOBS[key]}}
        if method == "application.list":
            key = body["jobId"].replace("ab-job-", "")
            return ab_page([{"id": f"ab-app-{key[:2]}-{rid}", "candidate": {"id": f"ab-cand-{rid}",
                             "name": resumes[rid]["name"]}} for rid in APPLIED[key]
                             if changed(rid, from_ms(body.get("createdAfter")))], body)
        if method == "candidate.info":
            rid = body["id"].replace("ab-cand-", "")
            return {"success": True, "results": {"id": body["id"], "name": resumes[rid]["name"],
                                                 "resumeFileHandle": {"handle": f"h-{rid}", "name": resumes[rid]["file"]}}}
        if method == "file.info":
            rid = body["fileHandle"].replace("h-", "")
            return {"success": True, "results": {"url": f"{base}/files/{rid}?sig=signed"}}
        if method == "candidate.createNote":
            app.state.notes.append(("ashby", body["candidateId"], body["note"]))
            return {"success": True, "results": {"id": f"n{len(app.state.notes)}"}}
        if method == "customField.setValue":
            app.state.fields.append(body)
            return {"success": True, "results": {}}
        return {"success": False, "errors": [f"unknown method {method}"]}

    # ---------- Workable (Bearer token, paging.next urls) ----------
    def _bearer(authorization: Optional[str]) -> None:
        if not authorization or not authorization.startswith("Bearer ") or len(authorization) < 8:
            raise HTTPException(401, "missing token")

    wk_jobs = [{"shortcode": f"WK{i}", "title": t.splitlines()[0], "key": k} for i, (k, t) in enumerate(jobs)]
    app.state.rate_limit_once = set()  # paths that answer 429 once, to test retries

    def wk_page(request: Request, items: Any, key: Any) -> Any:
        start = int(request.query_params.get("offset", 0))
        chunk, more = items[start:start + PAGE], start + PAGE < len(items)
        q = dict(request.query_params)
        q["offset"] = str(start + PAGE)
        nxt = str(request.url.replace_query_params(**q)) if more else None
        return {key: chunk, "paging": {"next": nxt} if nxt else {}}

    def wk_limit(request: Request) -> Any:
        path = request.url.path
        if path in app.state.rate_limit_once:
            app.state.rate_limit_once.discard(path)
            return JSONResponse({"error": "rate limited"}, status_code=429, headers={"Retry-After": "1"})
        return None

    @app.get("/workable/spi/v3/jobs")
    def wk_list_jobs(request: Request, authorization: str = Header(None)) -> Any:
        _bearer(authorization)
        return wk_limit(request) or wk_page(request, [{"shortcode": j["shortcode"], "title": j["title"],
                                                       "state": "published"} for j in wk_jobs], "jobs")

    @app.get("/workable/spi/v3/jobs/{code}")
    def wk_job(code: str, authorization: str = Header(None)) -> Any:
        _bearer(authorization)
        j = next(j for j in wk_jobs if j["shortcode"] == code)
        body = JOBS[j["key"]]
        return {"shortcode": code, "title": j["title"], "description": "<p>" + body.replace("\n", "</p><p>") + "</p>",
                "requirements": ""}

    @app.get("/workable/spi/v3/candidates")
    def wk_cands(request: Request, shortcode: str, authorization: str = Header(None)) -> Any:
        _bearer(authorization)
        key = next(j["key"] for j in wk_jobs if j["shortcode"] == shortcode)
        since = from_iso(request.query_params.get("updated_after"))
        return wk_page(request, [{"id": f"wk-{rid}", "name": resumes[rid]["name"], "disqualified": False}
                                 for rid in APPLIED[key] if changed(rid, since)], "candidates")

    @app.get("/workable/spi/v3/candidates/{cid}")
    def wk_cand(cid: str, request: Request, authorization: str = Header(None)) -> Any:
        _bearer(authorization)
        rid = cid.replace("wk-", "")
        base = str(request.base_url).rstrip("/")
        return {"candidate": {"id": cid, "name": resumes[rid]["name"],
                              "resume_url": f"{base}/files/{rid}?sig=signed&f=resume.txt"}}

    @app.post("/workable/spi/v3/candidates/{cid}/comments")
    async def wk_comment(cid: str, request: Request, authorization: str = Header(None)) -> Any:
        _bearer(authorization)
        body = await request.json()
        if not body.get("member_id"):
            raise HTTPException(422, "member_id required")
        app.state.notes.append(("workable", cid, body["comment"]["body"]))
        return {"id": f"c{len(app.state.notes)}"}

    # signed file urls (no key needed, like the real ones)
    @app.get("/files/{rid}")
    def file(rid: str, sig: str = "") -> Any:
        if sig != "signed":
            raise HTTPException(403)
        return Response(resumes[rid]["bytes"], media_type="text/plain")

    return app


app = build_app()
