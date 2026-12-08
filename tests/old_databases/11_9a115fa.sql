BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,7,'1a301126e9ef0018fabd68f5894092026f492fbf85a2a4b1beca5627759047c7');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796427678692164182e+09,'Pat','match','{"application_id": "a1"}','','b13ccd1299411261a63a8764b61b565a6dcecad55107ae79b69445ed180d6d4b');
INSERT INTO "audit_log" VALUES(2,1.796427678692518949e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "old_text_sha256": null, "source": "upload"}','b13ccd1299411261a63a8764b61b565a6dcecad55107ae79b69445ed180d6d4b','df54524e44552ac18e08416d07925904cb348604c48587e0e43a6db79e861c6e');
INSERT INTO "audit_log" VALUES(3,1796427678.69308,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "79fb1adf822d544420a03f77f57b5f13509b2bf266983d22c5c9c9b4aebb2a44", "old_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "source": "upload"}','df54524e44552ac18e08416d07925904cb348604c48587e0e43a6db79e861c6e','bdc8dba8553e9355739ffdb357184133c9c04ae6e1b48aec7fdedb85177c30c8');
INSERT INTO "audit_log" VALUES(4,1.796427678694452047e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "old_decision": null, "reason_code": null}','bdc8dba8553e9355739ffdb357184133c9c04ae6e1b48aec7fdedb85177c30c8','dca2b7a8c1ccba617d25901b2ae61b7ac0859f2d88a4585d796daa4dd10ca64f');
INSERT INTO "audit_log" VALUES(5,1.796427678695021152e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','dca2b7a8c1ccba617d25901b2ae61b7ac0859f2d88a4585d796daa4dd10ca64f','c62550db53d1d9ff13e02c82b734f9212f7a7c21d73113e542058a8e90c59eee');
INSERT INTO "audit_log" VALUES(6,1.796427678695556163e+09,'Pat','groups_loaded','{"values": 1}','c62550db53d1d9ff13e02c82b734f9212f7a7c21d73113e542058a8e90c59eee','cb72e30307156b16abd9f0a31fa1f7045ad8e9d7d9cdd7e84c7bcaf9b1918675');
INSERT INTO "audit_log" VALUES(7,1.796427678697658062e+09,'system','write_back','{"application_id": "a1", "ats": "greenhouse", "note_sha256": "edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8", "status": "sent"}','cb72e30307156b16abd9f0a31fa1f7045ad8e9d7d9cdd7e84c7bcaf9b1918675','1a301126e9ef0018fabd68f5894092026f492fbf85a2a4b1beca5627759047c7');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796427678693009854e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796427678693362951e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT, score_id INTEGER REFERENCES scores(id));
INSERT INTO "decisions" VALUES(1,1.796427678694181919e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL,1);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1.796427678695996999e+09,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.79642767869658494e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
INSERT INTO "fact_labels" VALUES(1,1,'domain','fintech');
INSERT INTO "fact_labels" VALUES(2,1,'location','remote');
INSERT INTO "fact_labels" VALUES(3,2,'domain','fintech');
INSERT INTO "fact_labels" VALUES(4,2,'location','remote');
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796427678695269108e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT, title_id TEXT, software INTEGER);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years',NULL,1);
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.796427678693623065e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796427678694737912e+09,'j1','a1','hired','Pat');
CREATE TABLE resume_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  level TEXT, work_field TEXT, software INTEGER);
INSERT INTO "resume_facts" VALUES(1,'a1','senior','software',1);
CREATE TABLE resume_roles (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  title TEXT NOT NULL, employer TEXT, start_month TEXT, end_month TEXT, quote TEXT NOT NULL, title_id TEXT);
INSERT INTO "resume_roles" VALUES(1,1,'Developer','Fictopay','2020-01',NULL,'Python developer',NULL);
CREATE TABLE resume_skills (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, shown TEXT NOT NULL CHECK (shown IN ('used', 'claimed', 'listed')), quote TEXT NOT NULL, last_used TEXT);
INSERT INTO "resume_skills" VALUES(1,1,'python','used','Python developer',NULL);
CREATE TABLE score_parts (id INTEGER PRIMARY KEY, score_id INTEGER NOT NULL REFERENCES scores(id), part TEXT NOT NULL, points REAL NOT NULL);
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL, parser TEXT);
INSERT INTO "scores" VALUES(1,1.796427678693877936e+09,'greenhouse','j1','a1',71.4,1,'Python',NULL);
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
CREATE TABLE write_backs (ats TEXT NOT NULL, application_id TEXT NOT NULL, note_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('sending', 'sent', 'failed')), ts REAL NOT NULL,
  PRIMARY KEY (ats, application_id, note_sha256));
INSERT INTO "write_backs" VALUES('greenhouse','a1','edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8','sent',1.796427678697376967e+09);
CREATE INDEX score_parts_by_score ON score_parts (score_id);
COMMIT;
PRAGMA user_version = 2;
