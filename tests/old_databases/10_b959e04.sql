BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,7,'f52b3968b5526bbd149181e0824c0e5b6e5aa076b785d3037eecc02bc95b31b6');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796415140860042095e+09,'Pat','match','{"application_id": "a1"}','','f6156f69927d121b3c5c1fab93cb76ca84e68cc63a2329c6eda944251932929e');
INSERT INTO "audit_log" VALUES(2,1.796415140860707045e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "old_text_sha256": null, "source": "upload"}','f6156f69927d121b3c5c1fab93cb76ca84e68cc63a2329c6eda944251932929e','20986bf5d198af5a4d53b2a7b000fd6f7171de1da72570fd335e2275b5205670');
INSERT INTO "audit_log" VALUES(3,1.79641514086177802e+09,'system','candidate_saved','{"application_id": "a1", "new_text_sha256": "79fb1adf822d544420a03f77f57b5f13509b2bf266983d22c5c9c9b4aebb2a44", "old_text_sha256": "6a4bb62dd588e274a353b2885c7740e8042b602b6ed85384787cd842ed50167e", "source": "upload"}','20986bf5d198af5a4d53b2a7b000fd6f7171de1da72570fd335e2275b5205670','70ca726559845fe80435ea54b051382ae005d7c007db15692f896b8a823f6bb0');
INSERT INTO "audit_log" VALUES(4,1.796415140864165783e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "old_decision": null, "reason_code": null}','70ca726559845fe80435ea54b051382ae005d7c007db15692f896b8a823f6bb0','0fa3dcd8b44bf2b2b1d1b412256cc495fd67345654f29dad5e84614a5e79a18d');
INSERT INTO "audit_log" VALUES(5,1.79641514086504078e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','0fa3dcd8b44bf2b2b1d1b412256cc495fd67345654f29dad5e84614a5e79a18d','2304c33acf0d77da016e2ca8c0636f72bab9a7d09aa9747f9b1100ece04dd4a5');
INSERT INTO "audit_log" VALUES(6,1.79641514086594987e+09,'Pat','groups_loaded','{"values": 1}','2304c33acf0d77da016e2ca8c0636f72bab9a7d09aa9747f9b1100ece04dd4a5','893f1174d4f67ff983c0bb0602e8b00660e2a29058eeec10bbe00a15c0054288');
INSERT INTO "audit_log" VALUES(7,1.796415140869690895e+09,'system','write_back','{"application_id": "a1", "ats": "greenhouse", "note_sha256": "edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8", "status": "sent"}','893f1174d4f67ff983c0bb0602e8b00660e2a29058eeec10bbe00a15c0054288','f52b3968b5526bbd149181e0824c0e5b6e5aa076b785d3037eecc02bc95b31b6');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796415140861632108e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796415140862199068e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1796415140.8637,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE extraction_runs (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL, doc_id TEXT NOT NULL,
  doc_sha256 TEXT NOT NULL, parser_version TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
  duration_ms INTEGER NOT NULL, cost_usd REAL, status TEXT NOT NULL CHECK (status IN ('ok', 'failed')), error TEXT);
INSERT INTO "extraction_runs" VALUES(1,1.796415140866763114e+09,'resume','a1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
INSERT INTO "extraction_runs" VALUES(2,1.796415140867728948e+09,'job','j1','sha','v','stand-in',NULL,NULL,5,NULL,'ok',NULL);
CREATE TABLE fact_labels (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  label_type TEXT NOT NULL CHECK (label_type IN ('domain', 'location')), value TEXT NOT NULL);
INSERT INTO "fact_labels" VALUES(1,1,'domain','fintech');
INSERT INTO "fact_labels" VALUES(2,1,'location','remote');
INSERT INTO "fact_labels" VALUES(3,2,'domain','fintech');
INSERT INTO "fact_labels" VALUES(4,2,'location','remote');
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796415140865496158e+09,'a1','team','north');
CREATE TABLE job_facts (run_id INTEGER PRIMARY KEY REFERENCES extraction_runs(id), doc_id TEXT NOT NULL,
  title TEXT, level TEXT, work_field TEXT, required_years REAL, required_years_quote TEXT, title_id TEXT, software INTEGER);
INSERT INTO "job_facts" VALUES(2,'j1','Backend Engineer','senior','software',5.0,'5 years',NULL,1);
CREATE TABLE job_requirements (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
  skill_id TEXT NOT NULL, importance TEXT NOT NULL CHECK (importance IN ('must', 'required', 'preferred')), quote TEXT NOT NULL);
INSERT INTO "job_requirements" VALUES(1,2,'python','must','Needs Python');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.796415140862611055e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796415140864613772e+09,'j1','a1','hired','Pat');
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
INSERT INTO "scores" VALUES(1,1.79641514086309719e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
CREATE TABLE write_backs (ats TEXT NOT NULL, application_id TEXT NOT NULL, note_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('sending', 'sent', 'failed')), ts REAL NOT NULL,
  PRIMARY KEY (ats, application_id, note_sha256));
INSERT INTO "write_backs" VALUES('greenhouse','a1','edb465624291e4053c6c5ea4b7eb320dec773e10a57d26b95dcf0564f8e310f8','sent',1.796415140869195939e+09);
COMMIT;
PRAGMA user_version = 1;
