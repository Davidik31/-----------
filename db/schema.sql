PRAGMA foreign_keys=ON;
BEGIN;
CREATE TABLE organization(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE user(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, role TEXT NOT NULL, organization_id INTEGER REFERENCES organization);
CREATE TABLE listener(id INTEGER PRIMARY KEY REFERENCES user, last_name TEXT NOT NULL, first_name TEXT NOT NULL, middle_name TEXT, birth_date TEXT NOT NULL, snils TEXT NOT NULL UNIQUE CHECK(length(snils)=11 AND snils NOT GLOB '*[^0-9]*'), education_level TEXT NOT NULL, pd_consent_at TEXT NOT NULL);
CREATE TABLE program(id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('ПК','ПП')), hours INTEGER NOT NULL CHECK(hours>0), pass_threshold INTEGER NOT NULL CHECK(pass_threshold BETWEEN 0 AND 100));
CREATE TABLE module(id INTEGER PRIMARY KEY, program_id INTEGER NOT NULL REFERENCES program, title TEXT NOT NULL, position INTEGER NOT NULL, weight REAL NOT NULL CHECK(weight>0), min_score REAL NOT NULL CHECK(min_score BETWEEN 0 AND 100), UNIQUE(program_id,position), UNIQUE(id,program_id));
CREATE TABLE content_item(id INTEGER PRIMARY KEY, module_id INTEGER NOT NULL REFERENCES module, kind TEXT NOT NULL, uri TEXT NOT NULL);
CREATE TABLE study_group(id INTEGER PRIMARY KEY, program_id INTEGER NOT NULL REFERENCES program, name TEXT NOT NULL, organization_id INTEGER REFERENCES organization);
CREATE TABLE application(id INTEGER PRIMARY KEY, listener_id INTEGER NOT NULL REFERENCES listener, group_id INTEGER NOT NULL REFERENCES study_group, status TEXT NOT NULL);
CREATE TABLE contract(id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL UNIQUE REFERENCES application, number TEXT NOT NULL UNIQUE);
CREATE TABLE payment(id INTEGER PRIMARY KEY, contract_id INTEGER NOT NULL REFERENCES contract, amount_kopecks INTEGER NOT NULL CHECK(amount_kopecks>0), paid_at TEXT NOT NULL);
CREATE TABLE enrollment(id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL UNIQUE REFERENCES application, order_number TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE module_progress(enrollment_id INTEGER NOT NULL REFERENCES enrollment, module_id INTEGER NOT NULL REFERENCES module, completed INTEGER NOT NULL CHECK(completed IN (0,1)), score REAL CHECK(score BETWEEN 0 AND 100), PRIMARY KEY(enrollment_id,module_id));
CREATE TABLE assessment(id INTEGER PRIMARY KEY, program_id INTEGER NOT NULL REFERENCES program, module_id INTEGER, title TEXT NOT NULL, FOREIGN KEY(module_id,program_id) REFERENCES module(id,program_id));
CREATE TABLE question(id INTEGER PRIMARY KEY, assessment_id INTEGER NOT NULL REFERENCES assessment, kind TEXT NOT NULL, prompt TEXT NOT NULL, points REAL NOT NULL CHECK(points>0), expected TEXT NOT NULL);
CREATE TABLE attempt(id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL REFERENCES enrollment, assessment_id INTEGER NOT NULL REFERENCES assessment, score REAL NOT NULL CHECK(score BETWEEN 0 AND 100), percent REAL NOT NULL CHECK(percent BETWEEN 0 AND 100), passed INTEGER NOT NULL CHECK(passed IN (0,1)));
CREATE TABLE answer(attempt_id INTEGER NOT NULL REFERENCES attempt, question_id INTEGER NOT NULL REFERENCES question, response TEXT NOT NULL, PRIMARY KEY(attempt_id,question_id));
CREATE TABLE submission(id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL REFERENCES enrollment, module_id INTEGER NOT NULL REFERENCES module, uri TEXT NOT NULL, teacher_id INTEGER REFERENCES user, score REAL CHECK(score BETWEEN 0 AND 100));
CREATE TABLE edu_document(id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL UNIQUE REFERENCES enrollment, reg_number TEXT NOT NULL UNIQUE, status TEXT NOT NULL, prepared_date TEXT NOT NULL, signed_at TEXT, issue_date TEXT,
 CHECK((status='draft' AND signed_at IS NULL AND issue_date IS NULL)
 OR (status='signed' AND signed_at IS NOT NULL AND issue_date IS NULL)
 OR (status='issued' AND signed_at IS NOT NULL AND issue_date IS NOT NULL)),
 CHECK(signed_at>=prepared_date AND issue_date>=signed_at));
CREATE TRIGGER start_draft BEFORE INSERT ON edu_document WHEN NEW.status<>'draft'
 BEGIN SELECT RAISE(ABORT,'draft required'); END;
CREATE TRIGGER next_status BEFORE UPDATE OF status ON edu_document
 WHEN NEW.status<>OLD.status AND NOT ((OLD.status='draft' AND NEW.status='signed') OR (OLD.status='signed' AND NEW.status='issued'))
 BEGIN SELECT RAISE(ABORT,'invalid transition'); END;
CREATE VIEW curriculum AS SELECT e.id enrollment_id,m.id module_id,m.weight,m.min_score,
 coalesce(p.completed,0) completed,p.score
 FROM enrollment e JOIN application a ON a.id=e.application_id
 JOIN study_group g ON g.id=a.group_id JOIN module m ON m.program_id=g.program_id
 LEFT JOIN module_progress p ON p.module_id=m.id AND p.enrollment_id=e.id;
COMMIT;
