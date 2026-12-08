BEGIN TRANSACTION;
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, prev_hash TEXT, hash TEXT);
INSERT INTO "audit_log" VALUES(1,1.796413792798874139e+09,'Pat','match','{"application_id": "a1"}','','ca04f44c9ff1a9ef75766052e615f582cfcb3b8e98a6c5825c6ce505f0cdf10d');
INSERT INTO "audit_log" VALUES(2,1.796413792799941063e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1", "reason_code": null}','ca04f44c9ff1a9ef75766052e615f582cfcb3b8e98a6c5825c6ce505f0cdf10d','83dcfa2ab300fa2728ba3ab492a384251ca5528d8687f8625ad34187437bac50');
INSERT INTO "audit_log" VALUES(3,1.796413792800346136e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}','83dcfa2ab300fa2728ba3ab492a384251ca5528d8687f8625ad34187437bac50','4a3129efcf9c5dacabc2f46fd3bcc03e2a840495b82bd2c4e984a99d5d894938');
INSERT INTO "audit_log" VALUES(4,1.796413792800766945e+09,'Pat','groups_loaded','{"values": 1}','4a3129efcf9c5dacabc2f46fd3bcc03e2a840495b82bd2c4e984a99d5d894938','72fc84b88014871133919d9619dfd3e15bde57fa9731d06c085f32bb5e5f10ff');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413792799332141e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL, reason_code TEXT);
INSERT INTO "decisions" VALUES(1,1.796413792799742938e+09,'j1','a1','advance','Pat','strong fit',71.4,NULL);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413792800555945e+09,'a1','team','north');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.79641379280014205e+09,'j1','a1','hired','Pat');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413792799530983e+09,'greenhouse','j1','a1',71.4,1,'Python');
COMMIT;
PRAGMA user_version = 0;
