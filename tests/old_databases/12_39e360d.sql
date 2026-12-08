BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,7,'84d98d649a81ce01e89253cc5564d2c52936df506eb53af8a1b114e704ad1a5c');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796428017061440945e+09,'Pat','match','{"application_id": "a1"}','','ebfef91939dd9131d2ac8119db60d71f80395cafb0d0fda873ef0d68429b5f4a');
INSERT INTO "audit_log" VALUES(2,1.796428017061897039e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "old_text_sha256": null, "source": "upload"}','ebfef91939dd9131d2ac8119db60d71f80395cafb0d0fda873ef0d68429b5f4a','3d48b2fb187f1327391778bc625ff2b8a4d1996e99f9da884039792371003218');
INSERT INTO "audit_log" VALUES(3,1.796428017062527895e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "79fb1adf822d544420a03f77f57b5f13509b2bf266983d22c5c9c9b4aebb2a44", "old_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "source": "upload"}','3d48b2fb187f1327391778bc625ff2b8a4d1996e99f9da884039792371003218','cd412877d6d552a7d6847a6ff8a2dbaf3d112d54d09bf7e39a16679e8a63c4be');
INSERT INTO "audit_log" VALUES(4,1.796428017063974858e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "old_decision": null, "reason_code": null}','cd412877d6d552a7d6847a6ff8a2dbaf3d112d54d09bf7e39a16679e8a63c4be','3966bdbc1bb263d9611bfe162322ee095417c062b97ae1b47205535a4a100ced');
INSERT INTO "audit_log" VALUES(5,1.796428017064624787e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','3966bdbc1bb263d9611bfe162322ee095417c062b97ae1b47205535a4a100ced','cb93cd76de471fc5411bda96a2f53cdf02d615e596f36faaa66e4455505b5f88');
INSERT INTO "audit_log" VALUES(6,1.796428017065274953e+09,'Pat','groups_loaded','{"values": 1}','cb93cd76de471fc5411bda96a2f53cdf02d615e596f36faaa66e4455505b5f88','014041e812ae275c6535b93c395a543a488f09a0a2699c6075ecfeb4b65124d3');
INSERT INTO "audit_log" VALUES(7,1.796428017068050862e+09,'system','write_back','{"application_id": "a1", "ats": "greenhouse", "note_sha256": "edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8", "status": "sent"}','014041e812ae275c6535b93c395a543a488f09a0a2699c6075ecfeb4b65124d3','84d98d649a81ce01e89253cc5564d2c52936df506eb53af8a1b114e704ad1a5c');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796428017062446117e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796428017062804938e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT, score_id INTEGER REFERENCES scores(id));
INSERT INTO "decisions" VALUES(1,1.796428017063683033e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL,1);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1796428017.06592,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.796428017066673994e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
INSERT INTO "fact_labels" VALUES(1,1,'domain','fintech');
INSERT INTO "fact_labels" VALUES(2,1,'location','remote');
INSERT INTO "fact_labels" VALUES(3,2,'domain','fintech');
INSERT INTO "fact_labels" VALUES(4,2,'location','remote');
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796428017064926863e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT, title_id TEXT, software INTEGER);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years',NULL,1);
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.796428017063097001e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796428017064294816e+09,'j1','a1','hired','Pat');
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
INSERT INTO "scores" VALUES(1,1.796428017063365936e+09,'greenhouse','j1','a1',71.4,1,'Python',NULL);
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
CREATE TABLE write_backs (ats TEXT NOT NULL, application_id TEXT NOT NULL, note_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('sending', 'sent', 'failed')), ts REAL NOT NULL,
  PRIMARY KEY (ats, application_id, note_sha256));
INSERT INTO "write_backs" VALUES('greenhouse','a1','edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8','sent',1.796428017067685843e+09);
CREATE INDEX score_parts_by_score ON score_parts (score_id);
CREATE INDEX extraction_runs_by_doc ON extraction_runs (doc_sha256);
CREATE INDEX resume_roles_by_run ON resume_roles (run_id);
CREATE INDEX resume_skills_by_run ON resume_skills (run_id);
CREATE INDEX job_requirements_by_run ON job_requirements (run_id);
CREATE INDEX fact_labels_by_run ON fact_labels (run_id);
COMMIT;
PRAGMA user_version = 3;
