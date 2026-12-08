BEGIN TRANSACTION;
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413792852627992e+09,'Pat','match','{"application_id": "a1"}','','dbd7cee0ee98077e98f33610e3ec430e1511e576ddb0697cae8741860fd2da3d');
INSERT INTO "audit_log" VALUES(2,1.796413792853915929e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','dbd7cee0ee98077e98f33610e3ec430e1511e576ddb0697cae8741860fd2da3d','109b2a44c573c3acdcbc6ff4bc66b2a8f065f68af6399471b027df9932c961c4');
INSERT INTO "audit_log" VALUES(3,1.796413792854354859e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','109b2a44c573c3acdcbc6ff4bc66b2a8f065f68af6399471b027df9932c961c4','275f4ec318f9894405adfed8ef8efc8986447a60b9c5472764a24aa50aa58aad');
INSERT INTO "audit_log" VALUES(4,1.796413792854799033e+09,'Pat','groups_loaded','{"values": 1}','275f4ec318f9894405adfed8ef8efc8986447a60b9c5472764a24aa50aa58aad','950e5091d829c0139dc9cd2a55b4a81efc960db90c2df330e49dd0b944d477f6');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413792853204966e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413792853673935e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413792854572057e+09,'a1','team','north');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413792854146958e+09,'j1','a1','hired','Pat');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413792853455782e+09,'greenhouse','j1','a1',71.4,1,'Python');
CREATE TABLE sync_state (ats TEXT NOT NULL, job_id TEXT NOT NULL, last_ts REAL NOT NULL,
  PRIMARY KEY (ats, job_id));
INSERT INTO "sync_state" VALUES('greenhouse','j1',1.5);
COMMIT;
PRAGMA user_version = 0;
