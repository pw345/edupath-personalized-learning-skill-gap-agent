import sqlite3
from collections import Counter

ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}

def check_sql(setup, learner, expected):
    db = sqlite3.connect(":memory:")
    db.executescript(setup)
    want = db.execute(expected).fetchall()
    db.set_authorizer(lambda a, *_: sqlite3.SQLITE_OK if a in ALLOWED else sqlite3.SQLITE_DENY)
    steps = [0]
    def stop_long_queries():
        steps[0] += 1
        return steps[0] > 1000
    db.set_progress_handler(stop_long_queries, 1000)
    try:
        got = db.execute(learner).fetchall()
    except (sqlite3.Error, sqlite3.Warning) as e:
        return False, f"Query error: {e}"
    finally:
        db.close()
    return Counter(got) == Counter(want), got
