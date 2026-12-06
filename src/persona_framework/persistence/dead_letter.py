"""Dead-letter queue with exponential backoff retry timestamps."""

import sqlite3
from datetime import datetime, timedelta, timezone


def enqueue_dead_letter(
    conn: sqlite3.Connection,
    task_id: str,
    reason: str,
    attempts: int,
    base_delay: float = 0.5,
    max_delay: float = 60.0,
) -> str:
    delay = min(2 ** attempts, max_delay)
    retry_at = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
    conn.execute(
        "INSERT INTO dead_letter (task_id,reason,retry_at,attempts) VALUES (?,?,?,?)",
        (task_id, reason, retry_at, attempts),
    )
    conn.commit()
    return retry_at