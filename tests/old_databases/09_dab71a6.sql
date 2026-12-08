BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,7,'fa0efdd0e2fea222b83a7346ee122d3002e3a38185d6d165bea89bcfe9e74b60');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413793138053894e+09,'Pat','match','{"application_id": "a1"}','','234ce5ce95fccfe590b7fe11a1c3cfa73a814ff6cec3271b187f59a3cb1a704f');
INSERT INTO "audit_log" VALUES(2,1.796413793138429881e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "old_text_sha256": null, "source": "upload"}','234ce5ce95fccfe590b7fe11a1c3cfa73a814ff6cec3271b187f59a3cb1a704f','17d35caaf43a130e66fe9cb82cac6700675b0491e6412a3809f01c9b01839ba6');
INSERT INTO "audit_log" VALUES(3,1.796413793139073133e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "79fb1adf822d544420a03f77f57b5f13509b2bf266983d22c5c9c9b4aebb2a44", "old_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "source": "upload"}','17d35caaf43a130e66fe9cb82cac6700675b0491e6412a3809f01c9b01839ba6','7f704a5f8852bb5f0b636723d34da7627eabc79f7d2bd83ad21be3d9c6edcac2');
INSERT INTO "audit_log" VALUES(4,1.796413793140252829e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "old_decision": null, "reason_code": null}','7f704a5f8852bb5f0b636723d34da7627eabc79f7d2bd83ad21be3d9c6edcac2','9e52b72632ede886c7f3775468629dea7c23725022815b1d24b6dc843ee6f579');
INSERT INTO "audit_log" VALUES(5,1.796413793140775919e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','9e52b72632ede886c7f3775468629dea7c23725022815b1d24b6dc843ee6f579','3910e63471ea2ebaeee8eb773ea2bb7c748ef7644d8eb484846da470d6248dfc');
INSERT INTO "audit_log" VALUES(6,1.796413793141318799e+09,'Pat','groups_loaded','{"values": 1}','3910e63471ea2ebaeee8eb773ea2bb7c748ef7644d8eb484846da470d6248dfc','645875b2289110b3e576894d912042230ea02c836874eb696ca3bdb16a4c2623');
INSERT INTO "audit_log" VALUES(7,1.796413793143279076e+09,'system','write_back','{"application_id": "a1", "ats": "greenhouse", "note_sha256": "edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8", "status": "sent"}','645875b2289110b3e576894d912042230ea02c836874eb696ca3bdb16a4c2623','fa0efdd0e2fea222b83a7346ee122d3002e3a38185d6d165bea89bcfe9e74b60');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796413793138992072e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413793139280797e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413793140005827e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1796413793.14185,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.796413793142319202e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
INSERT INTO "fact_labels" VALUES(1,1,'domain','fintech');
INSERT INTO "fact_labels" VALUES(2,1,'location','remote');
INSERT INTO "fact_labels" VALUES(3,2,'domain','fintech');
INSERT INTO "fact_labels" VALUES(4,2,'location','remote');
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413793141050816e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT, title_id TEXT, software INTEGER);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years',NULL,1);
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.796413793139493227e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413793140536069e+09,'j1','a1','hired','Pat');
CREATE TABLE resume_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  level TEXT, work_field TEXT, software INTEGER);
INSERT INTO "resume_facts" VALUES(1,'a1','senior','software',1);
CREATE TABLE resume_roles (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  title TEXT NOT NULL, employer TEXT, start_month TEXT, end_month TEXT, quote TEXT NOT NULL, title_id TEXT);
INSERT INTO "resume_roles" VALUES(1,1,'Developer','Fictopay','2020-01',NULL,'Python developer',NULL);
CREATE TABLE resume_skills (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, shown TEXT NOT NULL CHECK (shown IN ('used', 'claimed', 'listed')), quote TEXT NOT NULL, last_used TEXT);
INSERT INTO "resume_skills" VALUES(1,1,'python','used','Python developer',NULL);
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413793139748096e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
CREATE TABLE write_backs (ats TEXT NOT NULL, application_id TEXT NOT NULL, note_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('sending', 'sent', 'failed')), ts REAL NOT NULL,
  PRIMARY KEY (ats, application_id, note_sha256));
INSERT INTO "write_backs" VALUES('greenhouse','a1','edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8','sent',1.796413793143045902e+09);
COMMIT;
PRAGMA user_version = 0;
