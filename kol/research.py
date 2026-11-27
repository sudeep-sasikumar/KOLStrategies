"""Read-only SQL for research from the dashboard (login required).

Only SELECT statements run: an SQLite authorizer denies everything except reading tables and calling
functions (no ATTACH, PRAGMA, writes or schema changes), on a connection that is read-only anyway.
"""
from __future__ import annotations

import sqlite3
import time

ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
TIME_LIMIT_S = 60


class ResearchError(Exception):
    pass


def _authorizer(action, arg1, arg2, dbname, source):
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def run_select(conn: sqlite3.Connection, sql: str, limit: int) -> dict:
    if not sql.strip():
        raise ResearchError("empty query")
    deadline = time.monotonic() + TIME_LIMIT_S
    conn.set_authorizer(_authorizer)
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    t0 = time.monotonic()
    try:
        cur = conn.execute(sql)
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(limit + 1)
    except sqlite3.Error as e:
        raise ResearchError(str(e)) from e
    finally:
        conn.set_progress_handler(None, 0)
        conn.set_authorizer(None)
    return {"columns": cols, "rows": [list(r) for r in rows[:limit]], "truncated": len(rows) > limit,
            "seconds": round(time.monotonic() - t0, 3)}
