"""Append-only JSONL audit log."""

import json
from datetime import datetime, timezone
from pathlib import Path


def append_audit(
    audit_dir: str,
    event_type: str,
    task_id: str | None = None,
    data: dict | None = None,
) -> None:
    directory = Path(audit_dir)
    directory.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = directory / f"audit-{now:%Y-%m-%d}.jsonl"
    record = {
        "ts": now.isoformat(),
        "event": event_type,
        "task_id": task_id,
        "data": data or {},
    }
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")