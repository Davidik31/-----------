"""Reproduce the review finding and test the proposed guards in memory."""
import sqlite3
from pathlib import Path

db = sqlite3.connect(":memory:")
with sqlite3.connect((Path(__file__).parent / "example.sqlite3").resolve().as_uri() + "?mode=ro", uri=True) as src:
    src.backup(db)
db.execute("PRAGMA foreign_keys=ON")
db.execute("INSERT INTO program VALUES(2,'Demo','ПК',36,70)")
db.execute("INSERT INTO module VALUES(3,2,'Demo',1,1,60)")
bad = "INSERT INTO module_progress VALUES(1,3,1,90)"
db.execute(bad)
for table in ("module_progress", "curriculum"):
    print(table, db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0])
print("foreign_key_check", db.execute("PRAGMA foreign_key_check").fetchall())
db.execute("DELETE FROM module_progress WHERE module_id=3")
for action in ("INSERT", "UPDATE"):
    db.execute(f"""CREATE TRIGGER check_program_{action}
        BEFORE {action} ON module_progress
        WHEN NOT EXISTS (
            SELECT 1 FROM curriculum WHERE enrollment_id=NEW.enrollment_id
            AND module_id=NEW.module_id)
        BEGIN SELECT RAISE(ABORT,'module outside curriculum'); END""")
for statement in (bad, "UPDATE module_progress SET module_id=3 WHERE module_id=1"):
    try:
        db.execute(statement)
    except sqlite3.IntegrityError as e:
        if str(e) != "module outside curriculum":
            raise
        print(statement.split()[0], e)
    else:
        raise AssertionError(statement)
db.execute("UPDATE module_progress SET score=61 WHERE module_id=2")
if db.execute("SELECT score FROM curriculum WHERE module_id=2").fetchone()[0] != 61:
    raise AssertionError("valid update failed")
print("valid update OK")
db.close()
