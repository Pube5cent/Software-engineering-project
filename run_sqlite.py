"""Runs main.py on SQLite instead of MySQL. Keep next to main.py and schema.sql."""
import re, sqlite3
from datetime import date, datetime
from pathlib import Path
import main

HERE = Path(__file__).parent
DB = HERE / "user_data" / "revision.db"
DB.parent.mkdir(exist_ok=True)

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.create_function("CURDATE", 0, lambda: date.today().isoformat())
    con.create_function("NOW", 0, lambda: datetime.now().isoformat(" ", "seconds"))
    con.create_function("DATEDIFF", 2, lambda a, b: None if a is None else
                        (date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)
    return con

def q(sql, args=()):
    """Same job as q() in main.py, translating the few MySQL-only phrases."""
    sql = sql.replace("%s", "?").replace("UPDATE revision_plan p ", "UPDATE revision_plan AS p ")
    sql = sql.replace("ON DUPLICATE KEY UPDATE", "ON CONFLICT(student_id, topic_id) DO UPDATE SET")
    sql = re.sub(r"=VALUES\((\w+)\)", r"=excluded.\1", sql)
    if sql == "SHOW TABLES":
        sql = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    con = connect()
    try:
        cur = con.execute(sql, args)
        out = [dict(r) for r in cur.fetchall()] if cur.description else cur.lastrowid
        con.commit()
        return out
    finally:
        con.close()

def create_database():
    s = (HERE / "schema.sql").read_text(encoding="utf-8-sig")
    s = s[s.index("CREATE TABLE"):]
    s = s.replace("INT AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    s = re.sub(r"ENUM\([^)]*\)", "TEXT", s)
    s = s.replace("CURDATE() + INTERVAL 12 DAY", "date('now', '+12 day')")
    con = connect()
    con.executescript("BEGIN;" + s + "COMMIT;")
    con.close()

if not DB.exists() or DB.stat().st_size == 0:
    create_database()

main.q = q
main.mysql.connector.IntegrityError = sqlite3.IntegrityError
main.app.run(host="127.0.0.1", port=5000)