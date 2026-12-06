import pytest

from persona_framework.domain.errors import ToolError
from persona_framework.mcp_server import tools


def test_create_and_get(runner):
    ctx = tools.ToolContext(runner.conn)
    created = tools.dispatch(ctx, "create_task", {"title": "x"})
    fetched = tools.dispatch(ctx, "get_task", {"task_id": created["id"]})
    assert fetched["id"] == created["id"]


def test_invalid_input_rejected(runner):
    ctx = tools.ToolContext(runner.conn)
    with pytest.raises(ToolError):
        tools.dispatch(ctx, "create_task", {"title": ""})


def test_disallowed_tool_rejected(runner):
    ctx = tools.ToolContext(runner.conn)
    with pytest.raises(ToolError):
        tools.dispatch(ctx, "drop_table", {})


def test_invalid_transition_rejected(runner):
    ctx = tools.ToolContext(runner.conn)
    created = tools.dispatch(ctx, "create_task", {"title": "x"})
    tools.dispatch(ctx, "update_task_status", {"task_id": created["id"], "status": "in_progress"})
    # COMPLETED is reserved for the pipeline and must be rejected here.
    with pytest.raises(ToolError):
        tools.dispatch(ctx, "update_task_status", {"task_id": created["id"], "status": "completed"})


def test_complete_tool_not_exposed(runner):
    ctx = tools.ToolContext(runner.conn)
    with pytest.raises(ToolError):
        tools.dispatch(ctx, "complete_task", {"task_id": "x"})