"""TTL-based idempotency store."""

import sqlite3
from datetime import datetime, timedelta, timezone


def check_and_set(conn: sqlite3.Connection, key: str, ttl_seconds: int) -> bool:
    """Return True if the key is new (and record it); False if recently seen."""
    now = datetime.now(timezone.utc)
    row = conn.execute("SELECT expires_at FROM idempotency WHERE key=?", (key,)).fetchone()
    if row:
        if datetime.fromisoformat(row["expires_at"]) > now:
            return False
        conn.execute("DELETE FROM idempotency WHERE key=?", (key,))
    conn.execute(
        "INSERT INTO idempotency (key,expires_at) VALUES (?,?)",
        (key, (now + timedelta(seconds=ttl_seconds)).isoformat()),
    )
    conn.commit()
    return True


def clear(conn: sqlite3.Connection, key: str) -> None:
    """Remove a key so a recovered execution can run again."""
    conn.execute("DELETE FROM idempotency WHERE key=?", (key,))
    conn.commit()