"""Command line: jetty-match rank | search | parse | eval | serve."""
from __future__ import annotations

from typing import Any

import argparse
import json
import threading
import time

from .engine import Engine
from .ingest import load_records, read_file, read_folder


def _pool(engine: Engine, args: Any) -> None:
    if args.resumes:
        for stem, text in read_folder(args.resumes):
            engine.add_candidate(text, cid=stem)
    if getattr(args, "import_file", None):
        for rid, name, text in load_records(args.import_file, args.format):
            engine.add_candidate(text, name=name, cid=rid, source=args.format)


def _open_when_ready(server: Any, port: int) -> None:
    import webbrowser

    while not server.started:
        time.sleep(0.1)
    webbrowser.open(f"http://127.0.0.1:{port}")


def main(argv: Any=None) -> None:
    ap = argparse.ArgumentParser(prog="jetty-match", description="Rank and search resumes against jobs.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def pool_args(p: Any) -> None:
        p.add_argument("--resumes", help="folder of PDF, DOCX or TXT resumes")
        p.add_argument("--import", dest="import_file", help="CSV or JSON export to import")
        p.add_argument("--format", default="generic", choices=["generic", "greenhouse", "lever", "ashby", "workday",
                                                             "workable", "smartrecruiters", "bamboohr", "icims", "jobvite"])
        p.add_argument("--top", type=int, default=10)
        p.add_argument("--json", action="store_true", help="print JSON")

    r = sub.add_parser("rank", help="rank candidates for one job")
    r.add_argument("job", help="job description file")
    r.add_argument("--must-have", help="comma separated required skills (overrides the job text)")
    r.add_argument("--min-years", type=float)
    r.add_argument("--all", action="store_true", help="also show candidates that fail must-haves")
    pool_args(r)

    jf = sub.add_parser("jobs-for", help="find the best jobs for one resume in a folder of job descriptions")
    jf.add_argument("resume")
    jf.add_argument("--jobs", required=True, help="folder of PDF, DOCX or TXT job descriptions")
    jf.add_argument("--top", type=int, default=10)

    fc = sub.add_parser("fairness-check", help="check that scores do not change with a person's name or graduation year")
    fc.add_argument("--jobs", required=True, help="folder of job descriptions")
    fc.add_argument("--resumes", required=True, help="folder of resumes")
    fc.add_argument("--model", action="store_true", help="use the model reader; billed for 10 versions of every resume")

    s = sub.add_parser("search", help="natural-language search over the pool")
    s.add_argument("query")
    pool_args(s)

    p = sub.add_parser("parse", help="show parsed fields for a file")
    p.add_argument("file")

    sub.add_parser("demo", help="two-minute walkthrough on fake sample data; saves nothing")
    sub.add_parser("eval", help="ranking quality on the labeled sample set")

    sv = sub.add_parser("serve", help="start the API and web UI")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--open", action="store_true", help="open the page in your browser once it is ready")

    at = sub.add_parser("ats", help="pull a job and its applicants from an ATS and rank them")
    at.add_argument("ats", choices=["greenhouse", "lever", "ashby", "workable"])
    at.add_argument("--job", help="ATS job or posting id; leave out to list open jobs")
    at.add_argument("--write-back", action="store_true", help="post score and reason to the ATS as a note")
    at.add_argument("--approve", help="approval code printed by --preview; required with --write-back")
    at.add_argument("--incremental", action="store_true", help="fetch only applications changed since the last sync")
    at.add_argument("--preview", action="store_true", help="print the exact notes write-back would post; sends nothing")
    at.add_argument("--base-url", help="API base url, for example a mock server")
    at.add_argument("--json", action="store_true")

    tk = sub.add_parser("token", help="create an access token (turns on sign-in for the API and web page)")
    tk.add_argument("action", choices=["add"])
    tk.add_argument("--name", required=True)
    tk.add_argument("--role", required=True, choices=["viewer", "recruiter", "admin"])

    ek = sub.add_parser("eval-kit", help="build a labeled set from recorded outcomes, then measure on it")
    ek.add_argument("--out", required=True, help="folder to write (contains real candidate data)")
    ek.add_argument("--min-people", type=int, default=5)

    bk = sub.add_parser("backup", help="copy the database safely while it runs, and check the copy")
    bk.add_argument("dest")
    bk.add_argument("--actor", required=True)

    mc = sub.add_parser("model-calls", help="show recent model calls with size, time and cost")
    mc.add_argument("--limit", type=int, default=20)

    pf = sub.add_parser("proof", help="real-record proof: rank, write a grading sheet, then count passes")
    pf.add_argument("action", choices=["run", "grade"])
    pf.add_argument("--job")
    pf.add_argument("--resumes")
    pf.add_argument("--sheet", default="real_data/proof/grading.csv")
    pf.add_argument("--allow-offline", action="store_true", help="dry run with the offline parser; never counts as proof")

    pr = sub.add_parser("parser-report", help="field accuracy of the parser on a labeled set")
    pr.add_argument("--set", default="eval_parser")

    dt = sub.add_parser("dataset-test", help="compare rankings with a public labeled dataset file; downloads nothing")
    dt.add_argument("file")
    dt.add_argument("--estimate", action="store_true", help="show the cost of a model run and stop; makes no call")
    dt.add_argument("--model", action="store_true", help="use the model parser; this is billed")

    rm = sub.add_parser("real-model-test", help="golden cases on the real model, with a spending cap; billed")
    rm.add_argument("--estimate", action="store_true", help="show the cost and stop; makes no call, needs no key")
    rm.add_argument("--cap", type=float, help="most dollars this run may spend; required for a run")

    dr = sub.add_parser("ats-doctor", help="check an ATS key, settings and reachability; sends nothing")
    dr.add_argument("ats", choices=["greenhouse", "lever", "ashby", "workable"])
    dr.add_argument("--base-url")

    rt = sub.add_parser("retention", help="archive candidates not updated in N days (never deletes)")
    rt.add_argument("--days", type=float, required=True)
    rt.add_argument("--actor", required=True, help="who is applying the policy")

    mk = sub.add_parser("mock-ats", help="run mock Greenhouse, Lever and Ashby servers")
    mk.add_argument("--port", type=int, default=8100)

    a = ap.parse_args(argv)
    if a.cmd == "token":
        from . import auth

        token = auth.add_token(a.name, a.role)
        print(f"Token for {a.name} ({a.role}). It is shown once and stored only as a hash in {auth.tokens_path()}:")
        print(token)
        return
    if a.cmd == "eval-kit":
        from pathlib import Path

        from .evaluate import evaluate_traps
        from .store import Store

        n = Store().export_eval_kit(a.out, a.min_people)
        print(f"Wrote {n['jobs']} jobs and {n['resumes']} resumes to {a.out}. It holds real candidate data.")
        if n["jobs"]:
            rep = evaluate_traps(Path(a.out))
            print(f"Precision@3 on your own hiring history: {rep['mean_precision']} over {rep['jobs_count']} jobs.")
        return
    if a.cmd == "backup":
        from .store import Store

        done = Store().backup(a.dest, a.actor)
        print(f"Backup written to {done['dest']}. Integrity check: {'ok' if done['integrity_ok'] else 'FAILED'}.")
        return
    if a.cmd == "proof":
        from .proof import grade, run_proof

        if a.action == "run":
            if not a.job or not a.resumes:
                ap.error("proof run needs --job and --resumes")
            print(run_proof(a.job, a.resumes, a.sheet, a.allow_offline))
        else:
            result = grade(a.sheet)
            print(result["message"])
            if not result["proven"]:
                raise SystemExit(1)
        return
    if a.cmd == "parser-report":
        from .proof import parser_report

        print(json.dumps(parser_report(a.set), indent=2))
        return
    if a.cmd == "dataset-test":
        from .dataset_test import estimate, read_cases
        from .dataset_test import run as run_dataset
        from .parse import get_parser

        if a.estimate:
            print(json.dumps(estimate(read_cases(a.file)), indent=2))
        else:
            print(json.dumps(run_dataset(a.file, get_parser(prefer_llm=True) if a.model else None), indent=2))
        return
    if a.cmd == "real-model-test":
        from . import real_model_test as rmt

        if a.estimate:
            print(json.dumps(rmt.estimate(), indent=2))
            return
        if a.cap is None:
            ap.error("real-model-test needs --cap (dollars) for a run, or --estimate")
        res = rmt.run(a.cap)
        print(json.dumps({k: v for k, v in res.items() if not k.startswith(("fields_", "ranking_"))}, indent=2))
        for side in ("model", "rules"):
            f, k = res.get("fields_" + side), res.get("ranking_" + side)
            if f:
                print(f"{side}: level {f['level']}, field {f['work_field']}, years {f['years_within_1']}, "
                      f"skill precision {f['skill_precision']}, recall {f['skill_recall']}")
            if f and f.get("failed_reads"):
                print(f"{side}: {len(f['failed_reads'])} failed reads, counted as wrong: {f['failed_reads']}")
            if side == "model" and res.get("ranking_failed"):
                print(f"model: ranking not measured, a read failed: {res['ranking_failed']}")
            if k:
                print(f"{side}: ranking precision@5 {k['mean_precision']} of {k['best_possible_precision']} possible")
        print(f"Full result: {rmt.OUT / 'result.json'}")
        return
    if a.cmd == "fairness-check":
        from .fairness import swap_tests
        from .ingest import guess_name
        from .parse import RuleParser, get_parser

        people = [(stem, guess_name(text, stem), text) for stem, text in read_folder(a.resumes)]
        found = swap_tests(get_parser(prefer_llm=True) if a.model else RuleParser(), [t for _, t in read_folder(a.jobs)], people)
        print(json.dumps(found, indent=2, ensure_ascii=False))
        if any(t["changed"] for t in found.values()):
            raise SystemExit(1)
        return
    if a.cmd == "ats-doctor":
        from .proof import ats_doctor

        checks = ats_doctor(a.ats, a.base_url)
        for name, ok, detail in checks:
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {detail}")
        if not all(ok for _, ok, _ in checks):
            raise SystemExit(1)
        return
    if a.cmd == "model-calls":
        from .store import Store

        for c in Store().model_calls(a.limit):
            cost = "unknown" if c["cost_usd"] is None else f"${c['cost_usd']:.4f}"
            size = f"{c['input_tokens'] if c['input_tokens'] is not None else 'unknown'} in, " \
                   f"{c['output_tokens'] if c['output_tokens'] is not None else 'unknown'} out"
            print(f"{c['id']}\t{c['status']}\t{c['model']}\t{c['kind']}\t{c['doc_id']}\t{size}\t{c['duration_ms']} ms\t{cost}")
        return
    if a.cmd == "retention":
        from .store import Store

        print(f"Archived {Store().apply_retention(a.days, a.actor)} candidates. Nothing was deleted.")
        return
    if a.cmd == "mock-ats":
        import uvicorn

        uvicorn.run("jetty_match.connectors.mock_ats:app", host="127.0.0.1", port=a.port, workers=1)
        return
    if a.cmd == "ats":
        from .connectors import AtsError, get_connector, sync_and_rank
        from .store import Store

        if a.preview and a.write_back:
            ap.error("--preview and --write-back cannot be used together")
        try:
            conn = get_connector(a.ats, base_url=a.base_url)
            if not a.job:
                for j in conn.list_jobs():
                    print(f"{j.id}\t{j.title}")
                return
            rows = sync_and_rank(conn, a.job, write_back=a.write_back, store=Store(), actor="cli",
                                 incremental=a.incremental, approval=a.approve)
        except AtsError as e:
            ap.exit(2, f"jetty-match: {e}\n")
        if a.preview:
            for x in rows:
                print(f"--- {x['name']} ({x['ats_candidate_id']})\n{x['note']}")
            code = rows[0]["approval_code"] if rows else "none"
            print(f"\nPreview only: {len(rows)} notes, nothing was sent. To send exactly these: --write-back --approve {code}")
            return
        if a.json:
            print(json.dumps(rows, indent=2))
            return
        if a.write_back:
            sent = sum(x["written_back"] for x in rows)
            print(f"Sent {sent} notes. {len(rows) - sent} were already sent earlier and were not sent again.")
            return
        for i, x in enumerate(rows, 1):
            flag = "" if x["passed_filters"] else "  [fails must-haves]"
            print(f"{i:>2}. {x['name']:<22} {x['score']:>5}{flag}\n    {x['why']}")
        return
    if a.cmd == "serve":
        import uvicorn

        from . import auth

        if a.host not in ("127.0.0.1", "localhost", "::1") and not auth.enabled():
            print("Warning: sign-in is off and other computers can reach this server, so anyone on the network can read "
                  "every candidate. Turn it on with: jetty-match token add")
        server = uvicorn.Server(uvicorn.Config("jetty_match.api:app", host=a.host, port=a.port))
        if a.open:
            threading.Thread(target=_open_when_ready, args=(server, a.port), daemon=True).start()
        server.run()
        if not server.started:
            raise SystemExit(3)  # for example, the port is already in use
        return
    if a.cmd == "demo":
        from .demo import run

        run()
        return
    if a.cmd == "eval":
        from .evaluate import evaluate

        print(json.dumps(evaluate(), indent=2))
        return
    engine = Engine()
    if a.cmd == "parse":
        print(json.dumps(engine.parser.parse(read_file(a.file)).to_dict(), indent=2))
        return
    if a.cmd == "jobs-for":
        person = engine.add_candidate(read_file(a.resume))
        best = engine.rank_jobs(person, [engine.make_job(text, title=stem) for stem, text in read_folder(a.jobs)])
        for i, (job, m) in enumerate(best[:a.top], 1):
            print(f"{i:>2}. {job.title:<32} {m.score:>5}\n    {m.why}")
        return
    # Check the inputs before reading resumes: with a model key set, reading them is billed.
    job_text = read_file(a.job) if a.cmd == "rank" else ""
    if a.cmd == "rank" and not job_text.strip():
        ap.exit(2, f"jetty-match: the job file is empty: {a.job}\n")
    if a.cmd == "search" and not a.query.strip():
        ap.exit(2, "jetty-match: the search is empty\n")
    _pool(engine, a)
    if not engine.candidates:
        where = " or ".join(x for x in (a.resumes, a.import_file) if x)
        ap.exit(2, f"jetty-match: no resumes found in {where}\n" if where
                else "jetty-match: no resumes given; use --resumes or --import\n")
    if a.cmd == "rank":
        must = [x.strip().lower() for x in a.must_have.split(",")] if a.must_have else None
        job = engine.make_job(job_text, must_have=must, min_years=a.min_years)
        results = engine.rank(job, top_k=a.top, include_filtered=a.all)
    else:
        results = engine.search(a.query, top_k=a.top)
    from .store import Store

    log = Store()
    log.audit("cli", a.cmd, {"job_id": job.id if a.cmd == "rank" else None,
                             "query": a.query if a.cmd == "search" else None, "results": len(results)})
    log.db.close()
    if a.json:
        print(json.dumps([x.to_dict() for x in results], indent=2))
        return
    for i, m in enumerate(results, 1):
        flag = "" if m.passed_filters else "  [fails must-haves]"
        print(f"{i:>2}. {m.name:<22} {m.score:>5}{flag}\n    {m.why}")


if __name__ == "__main__":
    main()
