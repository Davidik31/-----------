"""Build and check a fresh SQLite database with synthetic records."""
import sqlite3
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "python"))
from edu_platform import check_admission

db = sqlite3.connect(sys.argv[1] if len(sys.argv)>1 else ":memory:")
db.row_factory = sqlite3.Row
db.executescript((root/"schema.sql").read_text(encoding="utf-8-sig"))
sql = db.execute
db.executescript("""
BEGIN;
INSERT INTO user VALUES(1,'demo','listener',NULL);
INSERT INTO listener VALUES(1,'Тестов','Пример',NULL,'2000-01-01','00000000000','ВО','2026-09-01');
INSERT INTO program VALUES(1,'Основы SQL','ПК',36,70);
INSERT INTO module VALUES(1,1,'Выборка',1,1,60),(2,1,'Соединение',2,3,60);
INSERT INTO study_group VALUES(1,1,'SQL-01',NULL);
INSERT INTO application VALUES(1,1,1,'approved');
INSERT INTO enrollment VALUES(1,1,'У-01','active');
INSERT INTO module_progress VALUES(1,1,1,85);
""")

def check(label, actual, expected):
    if actual != expected:
        raise AssertionError((label, actual, expected))
    print("OK", label, actual)

def admission(label, expected):
    rows = list(map(dict, sql("SELECT * FROM curriculum WHERE enrollment_id=1 ORDER BY module_id")))
    results = [check_admission([r], r["min_score"]) for r in rows]
    progress = check_admission(rows)["progress"]
    check(label, (progress, bool(rows) and all(r["admitted"] for r in results)), expected)

def reject(label, stmt, reason):
    try:
        sql(stmt)
    except sqlite3.IntegrityError as exc:
        check(label, str(exc).split(":")[0], reason)
    else:
        raise AssertionError(label)

admission("missing", (25,False))
sql("INSERT INTO module_progress VALUES(1,2,1,59)")
admission("below", (100,False))
reject("range","UPDATE module_progress SET score=101","CHECK constraint failed")
reject("duplicate","INSERT INTO module_progress VALUES(1,2,1,60)","UNIQUE constraint failed")
reject("orphan","INSERT INTO module_progress VALUES(1,99,1,60)","FOREIGN KEY constraint failed")
sql("UPDATE module_progress SET score=60 WHERE module_id=2")
admission("threshold", (100,True))
sql("INSERT INTO assessment VALUES(1,1,NULL,'Итоговый тест')")
sql("INSERT INTO attempt VALUES(1,1,1,85,85,1)")
sql("INSERT INTO edu_document VALUES(1,1,'DEMO-1','draft','2026-12-10',NULL,NULL)")
reject("skip","UPDATE edu_document SET status='issued', signed_at='2026-12-11', issue_date='2026-12-12'","invalid transition")
sql("UPDATE edu_document SET status='signed',signed_at='2026-12-11'")
reject("dates","UPDATE edu_document SET status='issued',issue_date='2026-12-09'","CHECK constraint failed")
sql("UPDATE edu_document SET status='issued',issue_date='2026-12-12'")
check("issue",sql("SELECT status FROM edu_document").fetchone()[0],"issued")
reject("second","INSERT INTO edu_document VALUES(2,1,'DEMO-2','draft','2026-12-13',NULL,NULL)","UNIQUE constraint failed")
check("foreign_keys",list(sql("PRAGMA foreign_key_check")),[])
check("integrity",sql("PRAGMA integrity_check").fetchone()[0],"ok")
db.commit()
db.close()
