"""Database helpers: SQLite connections plus small query/execute wrappers."""
import sqlite3
from contextlib import contextmanager
from flask import g

_wal_enabled = False


def _enable_wal():
    """Switch the database to WAL journal mode, once at startup.

    WAL is a persistent property of the database file, so it only needs to
    be set once. It lets readers work while another connection writes.
    """
    global _wal_enabled
    con = sqlite3.connect("database.db", timeout=10)
    con.execute("PRAGMA journal_mode = WAL")
    con.close()
    _wal_enabled = True


def get_connection():
    """Open a new SQLite connection with Row rows and a busy timeout."""
    if not _wal_enabled:
        _enable_wal()
    con = sqlite3.connect("database.db", timeout=10)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    # Writers wait up to 10 s for a held lock instead of failing immediately.
    con.execute("PRAGMA busy_timeout = 10000")
    return con


def execute(sql, params=[]):
    """Run a write statement, commit, and record the insert id in flask.g."""
    con = get_connection()
    try:
        result = con.execute(sql, params)
        con.commit()
        g.last_insert_id = result.lastrowid
    finally:
        # Close even on error, so a failed statement can't leave an
        # open transaction (and its write lock) behind.
        con.close()


def last_insert_id():
    """Return the id of the row inserted most recently in this request."""
    return g.last_insert_id


def inserted_id(cursor):
    """Return the row id of a completed INSERT as a plain int.

    sqlite3 types lastrowid as int | None: it is None only for statements
    that insert no row, so a None here means a wrong statement was passed
    in. Raised as sqlite3.DatabaseError so it flows through the same
    error handling as every other database failure.
    """
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("statement did not insert a row")
    return cursor.lastrowid


def query(sql, params=[]):
    """Run a read statement and return all rows."""
    con = get_connection()
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


@contextmanager
def transaction():
    """Connection with all-or-nothing semantics for multi-statement writes."""
    con = get_connection()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
