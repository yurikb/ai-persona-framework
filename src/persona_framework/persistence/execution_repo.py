"""Execution record repository."""

import sqlite3

from ..domain.execution import ExecutionRecord


def insert_execution(conn: sqlite3.Connection, record: ExecutionRecord) -> ExecutionRecord:
    conn.execute(
        "INSERT INTO executions (id,task_id,provider,model,component,status,record_json,created_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (
            record.execution_id,
            record.task_id,
            record.provider,
            record.model,
            record.component,
            record.status,
            record.model_dump_json(),
            record.created_at.isoformat(),
        ),
    )
    conn.commit()
    return record


def list_executions(conn: sqlite3.Connection) -> list[ExecutionRecord]:
    rows = conn.execute("SELECT record_json FROM executions ORDER BY created_at").fetchall()
    return [ExecutionRecord.model_validate_json(row["record_json"]) for row in rows]


def get_execution(conn: sqlite3.Connection, execution_id: str) -> ExecutionRecord | None:
    row = conn.execute(
        "SELECT record_json FROM executions WHERE id=?", (execution_id,)
    ).fetchone()
    return ExecutionRecord.model_validate_json(row["record_json"]) if row else None


def get_latest_by_status(
    conn: sqlite3.Connection, task_id: str, status: str
) -> ExecutionRecord | None:
    row = conn.execute(
        "SELECT record_json FROM executions WHERE task_id=? AND status=?"
        " ORDER BY created_at DESC LIMIT 1",
        (task_id, status),
    ).fetchone()
    return ExecutionRecord.model_validate_json(row["record_json"]) if row else None