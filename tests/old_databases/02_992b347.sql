BEGIN TRANSACTION;
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL);
INSERT INTO "audit_log" VALUES(1,1.796413792744325877e+09,'Pat','match','{"application_id": "a1"}');
INSERT INTO "audit_log" VALUES(2,1.796413792745488883e+09,'Pat','decision','{"ai_score": 71.4, "application_id": "a1", "decision": "advance", "job_id": "j1"}');
INSERT INTO "audit_log" VALUES(3,1.796413792745893955e+09,'Pat','outcome','{"application_id": "a1", "job_id": "j1", "outcome": "hired"}');
INSERT INTO "audit_log" VALUES(4,1.796413792746294021e+09,'Pat','groups_loaded','{"values": 1}');
CREATE TABLE candidates (id TEXT PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0);
INSERT INTO "candidates" VALUES('a1',1.796413792744837046e+09,'Sam Sample','Python developer, 6 years','upload',0);
CREATE TABLE decisions (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, decision TEXT NOT NULL, reviewer TEXT NOT NULL, reason TEXT,
  ai_score REAL);
INSERT INTO "decisions" VALUES(1,1.796413792745283126e+09,'j1','a1','advance','Pat','strong fit',71.4);
CREATE TABLE groups (id INTEGER PRIMARY KEY, ts REAL NOT NULL, application_id TEXT NOT NULL,
  attribute TEXT NOT NULL, value TEXT NOT NULL);
INSERT INTO "groups" VALUES(1,1.796413792746102094e+09,'a1','team','north');
CREATE TABLE outcomes (id INTEGER PRIMARY KEY, ts REAL NOT NULL, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, outcome TEXT NOT NULL, recorded_by TEXT NOT NULL);
INSERT INTO "outcomes" VALUES(1,1.796413792745689153e+09,'j1','a1','hired','Pat');
CREATE TABLE scores (id INTEGER PRIMARY KEY, ts REAL NOT NULL, ats TEXT, job_id TEXT NOT NULL,
  application_id TEXT NOT NULL, score REAL NOT NULL, passed_filters INTEGER NOT NULL, why TEXT NOT NULL);
INSERT INTO "scores" VALUES(1,1.796413792745050191e+09,'greenhouse','j1','a1',71.4,1,'Python');
COMMIT;
PRAGMA user_version = 0;
