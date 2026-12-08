BEGIN TRANSACTION;
CREATE TABLE audit_anchor (id INTEGER PRIMARY KEY CHECK (id = 1), rows INTEGER NOT NULL, head TEXT NOT NULL);
INSERT INTO "audit_anchor" VALUES(1,4,'b50b0a28773105ec895639c6608c14512ace871fce1f09823779e01e20ea9937');
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413792963349103e+09,'Pat','match','{"application_id": "a1"}','','19936f6019bde53d093e2e467c4723b34131d4dd8d7574bf7287857a9638952e');
INSERT INTO "audit_log" VALUES(2,1796413792.96479,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','19936f6019bde53d093e2e467c4723b34131d4dd8d7574bf7287857a9638952e','b682ed4e00678589cfd94ee005b5000e4781149cef1fe720c16da7877db930bb');
INSERT INTO "audit_log" VALUES(3,1.796413792965235949e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','b682ed4e00678589cfd94ee005b5000e4781149cef1fe720c16da7877db930bb','8cdb2829025f2486901db8ab8f3d6688cf05983c6fb634701c77b5c834fa8705');
INSERT INTO "audit_log" VALUES(4,1.796413792965753079e+09,'Pat','groups_loaded','{"values": 1}','8cdb2829025f2486901db8ab8f3d6688cf05983c6fb634701c77b5c834fa8705','b50b0a28773105ec895639c6608c14512ace871fce1f09823779e01e20ea9937');
CREATE TABLE candidate_versions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, candidate_id TEXT NOT NULL,
  name TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL);
INSERT INTO "candidate_versions" VALUES(1,1.796413792963912963e+09,'a1','Sam Sample','Python developer, 5 years','upload');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413792963981151e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413792964602947e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413792965505123e+09,'a1','team','north');
CREATE TABLE jobs (id TEXT PRIMARY KEY, ts REAL NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
  source TEXT NOT NULL);
INSERT INTO "jobs" VALUES('j1',1.79641379296416092e+09,'Backend Engineer','Needs Python','upload');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413792965040206e+09,'j1','a1','hired','Pat');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413792964396954e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
COMMIT;
PRAGMA user_version = 0;
