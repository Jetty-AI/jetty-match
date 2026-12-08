"""REST API and the local web UI. The candidate pool, scores, decisions and audit log are kept in SQLite."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .engine import Engine
from .evaluate import DATA, load_pool
from .ingest import read_bytes, read_file
from .parse import get_parser
from .store import Store

app = FastAPI(title="JJ Match", version="0.3.0")


@app.middleware("http")
async def access_control(request: Any, call_next: Any) -> Any:
    response = await _checked(request, call_next)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


async def _checked(request: Any, call_next: Any) -> Any:
    from fastapi.responses import JSONResponse as _J

    from . import auth

    # Not request.url.path: that is rebuilt from the Host header, so the caller could choose it.
    path = request.scope["path"]
    if not auth.enabled():
        if not path.startswith("/webhooks/") and not auth.same_site(request.headers.get("host", ""), request.headers.get("origin")):
            return _J({"detail": "Without sign-in, JJ Match answers only its own page, opened at localhost or an IP "
                                 "address. To use another address, add an access token."}, status_code=403)
        return await call_next(request)
    needed = auth.required_role(request.method, path)
    if needed is None:
        return await call_next(request)
    header = request.headers.get("authorization", "")
    user = auth.lookup(header[7:] if header.lower().startswith("bearer ") else None)
    if user is None:
        return _J({"detail": "Sign in with an access token."}, status_code=401)
    if not auth.allowed(user["role"], needed):
        return _J({"detail": f"This needs the {needed} role."}, status_code=403)
    tok = auth.current_user.set(user)
    try:
        return await call_next(request)
    finally:
        auth.current_user.reset(tok)
store = Store()
engine = Engine(parser=get_parser(store=store))
WEB = Path(__file__).parent / "web"


def _restore() -> None:
    """Load the saved active pool into the engine, so a restart keeps everyone."""
    for c in store.active_candidates():
        engine.add_candidate(c["text"], name=c["name"], cid=c["id"], source=c["source"])


def _persist(c: Any) -> Any:
    store.save_candidate(c.id, c.name, c.text, c.source)
    return c


_restore()


class CandidateIn(BaseModel):
    text: str
    name: Optional[str] = None
    id: Optional[str] = None


class JobIn(BaseModel):
    text: str
    title: Optional[str] = None
    must_have: Optional[List[str]] = None
    min_years: Optional[float] = None
    top_k: int = 20
    include_filtered: bool = True
    weights: Optional[Dict[str, Any]] = None  # semantic, skills, titles, seniority, field (any subset)


@app.get("/")
def index() -> Any:
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health() -> Any:
    from . import auth

    return {"ok": True, "auth": auth.enabled(), "parser": engine.parser.name, "embedder": engine.embedder.name,
            "candidates": len(engine.candidates)}


@app.get("/candidates")
def list_candidates(actor: str = "api") -> Any:
    store.audit(actor, "viewed_pool", {"candidates": len(engine.candidates)})
    return [c.to_dict() for c in engine.candidates.values()]


@app.get("/candidates/duplicates")
def duplicates() -> Any:
    """Likely duplicates (same email or phone, or same name and near-identical text), for a person to merge."""
    return [[engine.candidates[i].to_dict() for i in g] for g in engine.duplicates()]


@app.get("/candidates/{cid}")
def candidate_detail(cid: str, actor: str = "api") -> Any:
    """Parsed profile with skill evidence, for the reviewer. The view is logged."""
    c = engine.candidates.get(cid)
    if c is None:  # ranked from an ATS: read the saved copy
        saved = store.get_candidate(cid)
        if saved is None:
            raise HTTPException(404, "Not found")
        from .models import Candidate
        c = Candidate(id=saved["id"], name=saved["name"], text=saved["text"],
                      profile=engine.parser.parse(saved["text"], kind="resume"), source=saved["source"])
    store.audit(actor, "viewed_candidate", {"application_id": cid})
    return dict(c.to_dict(), text=c.text)


@app.post("/candidates")
def add_candidate(c: CandidateIn) -> Any:
    return _persist(engine.add_candidate(c.text, name=c.name, cid=c.id)).to_dict()


@app.post("/candidates/upload")
async def upload_candidates(files: List[UploadFile] = File(...)) -> Any:
    added = []
    for f in files:
        text = read_bytes(f.filename or "file.txt", await f.read())
        if not text.strip():
            raise HTTPException(400, f"No text found in {f.filename}")
        added.append(_persist(engine.add_candidate(text, cid=Path(f.filename or "").stem or None)).to_dict())
    return added


@app.delete("/candidates")
def clear_candidates(actor: str = "api") -> Any:
    """Empty the active pool. Saved rows are archived, never deleted."""
    engine.clear()
    return {"ok": True, "archived": store.archive_candidates(actor)}


@app.post("/samples/load")
def load_samples() -> Any:
    load_pool(engine, DATA / "resumes")
    for c in engine.candidates.values():
        if c.source == "sample":
            _persist(c)
    jobs = {p.stem: read_file(p) for p in sorted((DATA / "jobs").glob("*.txt"))}
    return {"candidates": len(engine.candidates), "jobs": jobs}


@app.post("/match")
def match(job: JobIn) -> Any:
    from .engine import Weights

    j = engine.make_job(job.text, title=job.title, must_have=job.must_have, min_years=job.min_years)
    chosen = None
    if job.weights:
        allowed = {"semantic", "skills", "titles", "seniority", "field"}
        bad = set(job.weights) - allowed
        if bad:
            raise HTTPException(400, f"Unknown weights: {sorted(bad)}. Use {sorted(allowed)}.")
        chosen = Weights(**{**Weights().__dict__, **{k: float(v) for k, v in job.weights.items()}}).normalized()
    results = engine.rank(j, top_k=job.top_k, include_filtered=job.include_filtered, weights=chosen)
    store.save_job(j.id, j.title, j.text, "api")
    for r in results:  # kept so a later human decision can be compared with the AI score
        store.save_score(dict(r.to_dict(), job_id=j.id, application_id=r.candidate_id, parser=engine.parser.name))
    store.audit("api", "match", {"job_id": j.id, "results": len(results), "weights": job.weights})
    return {"job": j.to_dict(), "results": [r.to_dict() for r in results]}


class RediscoverIn(BaseModel):
    text: str
    top_k: int = 20
    exclude_source: Optional[str] = None  # e.g. "lever:<posting id>" to leave out this job's own applicants


@app.post("/rediscover")
def rediscover(r: RediscoverIn) -> Any:
    """Rank everyone saved from earlier jobs and uploads against a new job. Archived people are left out."""
    e = Engine(parser=engine.parser, embedder=type(engine.embedder)(), weights=None)
    for c in store.active_candidates():
        if c["source"] != r.exclude_source:
            e.add_candidate(c["text"], name=c["name"], cid=c["id"], source=c["source"])
    j = e.make_job(r.text)
    results = e.rank(j, top_k=r.top_k, include_filtered=True)
    store.audit("api", "rediscover", {"job_id": j.id, "pool": len(e.candidates)})
    return {"job": j.to_dict(), "pool": len(e.candidates),
            "results": [dict(x.to_dict(), source=e.candidates[x.candidate_id].source) for x in results]}


@app.post("/match/upload")
async def match_upload(job: UploadFile = File(...), must_have: str = Form("")) -> Any:
    text = read_bytes(job.filename or "job.txt", await job.read())
    must = [x.strip().lower() for x in must_have.split(",") if x.strip()] or None
    return match(JobIn(text=text, must_have=must))


@app.get("/search")
def search(q: str, top_k: int = 10, actor: str = "api", field: Optional[str] = None, level: Optional[str] = None,
           min_years: Optional[float] = None, location: Optional[str] = None) -> Any:
    store.audit(actor, "search", {"query": q, "field": field, "level": level, "min_years": min_years,
                                  "location": location})
    return [r.to_dict() for r in engine.search(q, top_k=top_k, field=field or None, level=level or None,
                                               min_years=min_years, location=location or None)]


@app.get("/search/options")
def search_options() -> Any:
    from . import taxonomy as tx
    return {"fields": sorted({f for f, _ in tx.TITLES.values()}), "levels": tx.LEVELS}


# ---------- human in the loop, audit, outcomes, bias report, ATS ----------
from fastapi.responses import PlainTextResponse  # noqa: E402


class DecisionIn(BaseModel):
    job_id: str
    application_id: str
    decision: str  # advance, reject or hold
    reviewer: str  # the person who decided
    reason: str = ""
    reason_code: Optional[str] = None


class OutcomeIn(BaseModel):
    job_id: str
    application_id: str
    outcome: str  # screened, interviewed, offered, hired, declined, withdrew
    recorded_by: str


class AtsRankIn(BaseModel):
    ats: str
    job_id: str
    write_back: bool = False
    incremental: bool = False
    approval: Optional[str] = None  # the code from a preview of these exact notes; required for write_back
    actor: str = "api"


def _guard(fn: Any) -> Any:
    try:
        return fn()
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/decisions")
def decide(d: DecisionIn) -> Any:
    return _guard(lambda: store.decide(d.job_id, d.application_id, d.decision, d.reviewer, d.reason, d.reason_code))


@app.get("/decisions")
def list_decisions(job_id: Optional[str] = None) -> Any:
    return store.decisions(job_id)


@app.get("/decisions/explanation")
def decision_explanation(job_id: str, application_id: str) -> Any:
    """Why one person was ranked and decided as they were: the score the reviewer saw, its points, and the decision."""
    found = store.explanation(job_id, application_id)
    if found is None:
        raise HTTPException(404, "No decision is recorded for this person and job.")
    return found


@app.post("/outcomes")
def outcome(o: OutcomeIn) -> Any:
    return _guard(lambda: store.record_outcome(o.job_id, o.application_id, o.outcome, o.recorded_by))


@app.get("/outcomes/export")
def export_outcomes(format: str = "json") -> Any:
    rows = store.training_rows()
    return PlainTextResponse(store.to_csv(rows), media_type="text/csv") if format == "csv" else rows


@app.post("/groups")
async def upload_groups(file: UploadFile = File(...), actor: str = Form(...)) -> Any:
    return {"values": store.load_groups((await file.read()).decode("utf-8"), actor)}


@app.get("/reports/bias")
def bias(attribute: str, job_id: Optional[str] = None, decision: str = "advance", format: str = "json") -> Any:
    rep = store.bias_report(attribute, job_id, decision)
    store.audit("api", "bias_report", {"attribute": attribute, "job_id": job_id})
    if format == "csv":
        return PlainTextResponse(store.to_csv(rep["groups"]), media_type="text/csv")
    return rep


@app.get("/audit")
def audit(limit: int = 500, since: Optional[float] = None, until: Optional[float] = None, format: str = "json") -> Any:
    rows = store.audit_log(limit, since, until)
    return PlainTextResponse(store.to_csv(rows), media_type="text/csv") if format == "csv" else rows


@app.get("/people/{application_id}/data")
def person_data(application_id: str, actor: str = "api") -> Any:
    store.audit(actor, "person_data_exported", {"application_id": application_id})
    return store.person_data(application_id)


@app.post("/people/{application_id}/archive")
def archive_person(application_id: str, actor: str = Form(...), reason: str = Form(...)) -> Any:
    engine.remove(application_id)
    return store.archive_person(application_id, actor, reason)


@app.get("/audit/verify")
def audit_verify() -> Any:
    return store.verify_audit()


@app.get("/decisions/reason-codes")
def reason_codes() -> Any:
    from .store import REASON_CODES
    return {k: sorted(v) for k, v in REASON_CODES.items()}


@app.get("/reports/disagreements")
def disagreements(job_id: Optional[str] = None, format: str = "json") -> Any:
    rows = store.disagreements(job_id)
    return PlainTextResponse(store.to_csv(rows), media_type="text/csv") if format == "csv" else rows


@app.get("/reports/ranking-bias")
def ranking_bias(attribute: str, job_id: str, top_n: int = 10, format: str = "json") -> Any:
    rep = store.ranking_bias_report(attribute, job_id, top_n)
    store.audit("api", "ranking_bias_report", {"attribute": attribute, "job_id": job_id, "top_n": top_n})
    if format == "csv":
        return PlainTextResponse(store.to_csv(rep["groups"]), media_type="text/csv")
    return rep


@app.get("/reports/proxies")
def proxies(job_id: str, top_n: int = 10) -> Any:
    """Which uploaded columns the AI ranking differs by, worst first."""
    store.audit("api", "proxy_report", {"job_id": job_id, "top_n": top_n})
    return store.proxy_report(job_id, top_n)


@app.get("/ats/{name}/jobs")
def ats_jobs(name: str) -> Any:
    from .connectors import AtsError, get_connector

    try:
        return [{"id": j.id, "title": j.title} for j in get_connector(name).list_jobs()]
    except AtsError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/weights/default")
def default_weights() -> Any:
    from .engine import Weights

    w = Weights()
    return {"semantic": w.semantic, "skills": w.skills, "titles": w.titles, "seniority": w.seniority, "field": w.field}


_jobs: Dict[str, Any] = {}
_pool = None


@app.post("/ats/rank/background")
def ats_rank_background(r: AtsRankIn) -> Any:
    """Start an ATS sync and ranking off the request path (one worker). Poll GET /jobs/{id}."""
    import concurrent.futures
    import uuid

    from . import auth

    global _pool
    if _pool is None:
        _pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    jid = uuid.uuid4().hex[:12]
    user = auth.current_user.get()
    _jobs[jid] = {"id": jid, "status": "queued", "ats": r.ats, "job_id": r.job_id}

    def work() -> None:
        tok = auth.current_user.set(user)
        _jobs[jid]["status"] = "running"
        try:
            _jobs[jid]["result"] = ats_rank(r)
            _jobs[jid]["status"] = "done"
        except HTTPException as e:
            _jobs[jid].update(status="failed", error=e.detail)
        except Exception as e:  # noqa: BLE001
            _jobs[jid].update(status="failed", error=str(e))
        finally:
            auth.current_user.reset(tok)
    _pool.submit(work)
    return {"id": jid, "status": "queued"}


@app.post("/webhooks/{ats}")
async def webhook(ats: str, request: Request) -> Any:
    """An ATS event (new or changed application) starts an incremental re-rank of that job in the background.

    Signed with JETTY_MATCH_WEBHOOK_SECRET: Greenhouse sends `Signature: sha256 <hex>`; other senders may use
    `X-Jetty-Signature: <hex>`, both an HMAC-SHA256 of the raw body. Unsigned or wrongly signed calls are refused.
    The job id is read from Greenhouse's payload.application.jobs[0].id, or a top-level job_id.
    """
    import hashlib
    import hmac
    import json as _json
    import os

    secret = os.environ.get("JETTY_MATCH_WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(503, "Webhooks are off: set JETTY_MATCH_WEBHOOK_SECRET.")
    raw = await request.body()
    sent = request.headers.get("x-jetty-signature") or request.headers.get("signature", "").replace("sha256 ", "")
    want = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not sent or not hmac.compare_digest(sent.encode(), want.encode()):
        raise HTTPException(401, "Bad signature")
    body = _json.loads(raw or b"{}")
    job_id = body.get("job_id")
    if not job_id:
        jobs = ((body.get("payload") or {}).get("application") or {}).get("jobs") or []
        job_id = str(jobs[0]["id"]) if jobs else None
    store.audit("webhook", "webhook_received", {"ats": ats, "job_id": job_id, "action": body.get("action")})
    if not job_id:
        return {"ok": True, "queued": None}
    return {"ok": True, "queued": ats_rank_background(AtsRankIn(ats=ats, job_id=str(job_id), incremental=True,
                                                               actor="webhook"))}


@app.get("/jobs/{jid}")
def job_status(jid: str) -> Any:
    if jid not in _jobs:
        raise HTTPException(404, "No such job")
    return _jobs[jid]


@app.post("/ats/rank")
def ats_rank(r: AtsRankIn) -> Any:
    from .connectors import AtsError, get_connector, sync_and_rank

    try:
        conn = get_connector(r.ats)
        return sync_and_rank(conn, r.job_id, Engine(parser=engine.parser, embedder=type(engine.embedder)()),
                             write_back=r.write_back, store=store, actor=r.actor,
                             incremental=r.incremental, approval=r.approval)
    except AtsError as e:
        raise HTTPException(400, str(e)) from e
