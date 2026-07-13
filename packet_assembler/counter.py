"""Atomic per-day packet sequence, stored in SQLite.

packet_id is BAP-YYYYMMDD-NNN; this module hands out NNN. The awkward bit is
concurrency: two processes assembling at the same instant must never get the
same number.

BEGIN IMMEDIATE takes the write lock at the start of the transaction, so a
second caller blocks (up to busy_timeout) until the first commits. The
increment-and-read then happens in one serialized section, which closes the
usual SELECT-then-UPDATE race where both callers read N and both write N+1.
RETURNING reads the new value in the same round trip.
"""

from __future__ import annotations

import sqlite3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS packet_counter (
    date_key TEXT PRIMARY KEY,
    seq      INTEGER NOT NULL
)
"""


def next_sequence(db_path: str, date_key: str, timeout: float = 30.0) -> int:
    """Allocate and return the next sequence number for ``date_key`` (YYYYMMDD).

    First call for a day returns 1, then 2, and so on. Safe across concurrent
    processes sharing ``db_path``.
    """
    conn = sqlite3.connect(db_path, timeout=timeout, isolation_level=None)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=%d" % int(timeout * 1000))
        conn.execute(_SCHEMA)

        conn.execute("BEGIN IMMEDIATE")  # take the write lock before the read
        try:
            conn.execute(
                "INSERT OR IGNORE INTO packet_counter (date_key, seq) VALUES (?, 0)",
                (date_key,),
            )
            row = conn.execute(
                "UPDATE packet_counter SET seq = seq + 1 WHERE date_key = ? "
                "RETURNING seq",
                (date_key,),
            ).fetchone()
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        return int(row[0])
    finally:
        conn.close()
