"""Read-only SQLite access with an authorizer, a timeout and a row limit."""
import sqlite3
import time

from config import ALLOWED_TABLES, DB_PATH, MAX_ROWS, QUERY_TIMEOUT_SEC

_READ_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                 sqlite3.SQLITE_RECURSIVE}


class QueryError(Exception):
    """Raised with a safe message; details go to the log, never to the user."""


def _authorizer(action, arg1, arg2, db_name, trigger):
    if action == sqlite3.SQLITE_READ and arg1 not in ALLOWED_TABLES:
        return sqlite3.SQLITE_DENY                 # e.g. sqlite_master
    if action == sqlite3.SQLITE_FUNCTION and arg2 and arg2.lower() == "load_extension":
        return sqlite3.SQLITE_DENY
    if action in _READ_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY                     # INSERT, UPDATE, DELETE, DROP, ATTACH ...


def connect(db_path=DB_PATH):
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
    con.set_authorizer(_authorizer)
    deadline = time.monotonic() + QUERY_TIMEOUT_SEC
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    return con


def run_query(sql, db_path=DB_PATH, max_rows=MAX_ROWS):
    """Run one read-only query and return (columns, rows)."""
    try:
        con = connect(db_path)
        try:
            cur = con.execute(sql)
            cols = [c[0] for c in cur.description] if cur.description else []
            return cols, cur.fetchmany(max_rows)
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise QueryError(str(exc)) from exc


def schema_description(db_path=DB_PATH):
    """Table and column list given to the language model."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        lines = []
        for table in sorted(ALLOWED_TABLES):
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
            lines.append(f"{table}({', '.join(cols)})")
        return "\n".join(lines)
    finally:
        con.close()
