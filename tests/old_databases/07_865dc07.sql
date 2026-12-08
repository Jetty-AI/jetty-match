BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,4,'653164cd2add27e937c168d02b9fdcf8f69a34b1ad8d1e0f43627df2e84dd031');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413793020524025e+09,'Pat','match','{"application_id": "a1"}','','5afa6e57b14f2e8107c307022b7c5829ce858b8aef036f7c8179aa48af9a5f53');
INSERT INTO "audit_log" VALUES(2,1.796413793022128106e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','5afa6e57b14f2e8107c307022b7c5829ce858b8aef036f7c8179aa48af9a5f53','f9a7241374701b91a6d147bb9876a8140f192773f13dc8962fb8d5b62370c340');
INSERT INTO "audit_log" VALUES(3,1.796413793022617101e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','f9a7241374701b91a6d147bb9876a8140f192773f13dc8962fb8d5b62370c340','9457ef22989789b982047634591e0cc702169c1188f7e6aacd8a21494fc6c527');
INSERT INTO "audit_log" VALUES(4,1.796413793023096084e+09,'Pat','groups_loaded','{"values": 1}','9457ef22989789b982047634591e0cc702169c1188f7e6aacd8a21494fc6c527','653164cd2add27e937c168d02b9fdcf8f69a34b1ad8d1e0f43627df2e84dd031');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796413793021193982e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.79641379302125597e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413793021904945e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1.796413793023558856e+09,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.796413793024033069e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413793022876977e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years');
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.796413793021456956e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1796413793.0224,'j1','a1','hired','Pat');
CREATE TABLE resume_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  level TEXT, work_field TEXT);
INSERT INTO "resume_facts" VALUES(1,'a1','senior','software');
CREATE TABLE resume_roles (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  title TEXT NOT NULL, employer TEXT, start_month TEXT, end_month TEXT, quote TEXT NOT NULL);
INSERT INTO "resume_roles" VALUES(1,1,'Developer','Fictopay','2020-01',NULL,'Python developer');
CREATE TABLE resume_skills (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, shown TEXT NOT NULL CHECK (shown IN ('used', 'claimed', 'listed')), quote TEXT NOT NULL);
INSERT INTO "resume_skills" VALUES(1,1,'python','used','Python developer');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.7964137930216918e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
COMMIT;
PRAGMA user_version = 0;
