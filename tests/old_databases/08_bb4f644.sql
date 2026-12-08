BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,4,'3a46a64e96d8058d954ea9548ea09066c045fe0cd06c1147a2f30f4e42691e15');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413793079173089e+09,'Pat','match','{"application_id": "a1"}','','c82bea13ba627bbb1b7687eeec371a99ef24e1f21331aa21a98b05c731c77c1a');
INSERT INTO "audit_log" VALUES(2,1.796413793080768108e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','c82bea13ba627bbb1b7687eeec371a99ef24e1f21331aa21a98b05c731c77c1a','f24e277b1d96a090015ff95661a7184cba67bb8c6c81a6289c911e5b13edc880');
INSERT INTO "audit_log" VALUES(3,1.796413793081243991e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','f24e277b1d96a090015ff95661a7184cba67bb8c6c81a6289c911e5b13edc880','36870a9bd0023e4063157abd7c5021637bed4acc6f2c5ba056f13ea4870d5cc0');
INSERT INTO "audit_log" VALUES(4,1.796413793081777812e+09,'Pat','groups_loaded','{"values": 1}','36870a9bd0023e4063157abd7c5021637bed4acc6f2c5ba056f13ea4870d5cc0','3a46a64e96d8058d954ea9548ea09066c045fe0cd06c1147a2f30f4e42691e15');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796413793079753876e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413793079814911e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413793080526113e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1.796413793082306146e+09,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.796413793082811833e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
INSERT INTO "fact_labels" VALUES(1,1,'domain','fintech');
INSERT INTO "fact_labels" VALUES(2,1,'location','remote');
INSERT INTO "fact_labels" VALUES(3,2,'domain','fintech');
INSERT INTO "fact_labels" VALUES(4,2,'location','remote');
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413793081521987e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT, title_id TEXT, software INTEGER);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years',NULL,1);
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1796413793.08002,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413793081043004e+09,'j1','a1','hired','Pat');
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
INSERT INTO "scores" VALUES(1,1.796413793080301047e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
COMMIT;
PRAGMA user_version = 0;
