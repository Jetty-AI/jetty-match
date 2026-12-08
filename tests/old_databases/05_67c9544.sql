BEGIN TRANSACTION;
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413792906363964e+09,'Pat','match','{"application_id": "a1"}','','2dd06a86691bff2e8db930a087c88e3dd31b1e12f1e345c6f0e5da1f96e58e04');
INSERT INTO "audit_log" VALUES(2,1.796413792907659053e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','2dd06a86691bff2e8db930a087c88e3dd31b1e12f1e345c6f0e5da1f96e58e04','ae357f4a78391c3c3e6ac0cea8fe55b10aa1fffa59a90df836c04c70de326ec1');
INSERT INTO "audit_log" VALUES(3,1.796413792908035994e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','ae357f4a78391c3c3e6ac0cea8fe55b10aa1fffa59a90df836c04c70de326ec1','9eb733fd363474286a2d9afbfb09d24331e0b507462eef234a921185ccf9cb47');
INSERT INTO "audit_log" VALUES(4,1.796413792908453226e+09,'Pat','groups_loaded','{"values": 1}','9eb733fd363474286a2d9afbfb09d24331e0b507462eef234a921185ccf9cb47','5ca7cfe7fb767d45cab8bc5a90d9efdb2f21183793c4df8d8ea126baed00743c');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413792906831027e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413792907476903e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413792908238172e+09,'a1','team','north');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.79641379290702796e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413792907847882e+09,'j1','a1','hired','Pat');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413792907277107e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
COMMIT;
PRAGMA user_version = 0;
