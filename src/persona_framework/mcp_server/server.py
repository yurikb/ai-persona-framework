"""MCP stdio server exposing the task-management tools.

Requires the optional ``mcp`` package. Falls back to a clear error if missing.
"""

from ..config import get_settings
from ..persistence import connect, migrate
from . import tools


def build_server():
    from mcp.server.fastmcp import FastMCP  # imported lazily

    settings = get_settings()
    conn = connect(settings.db_path)
    migrate(conn)
    ctx = tools.ToolContext(conn)
    server = FastMCP("persona-framework")

    @server.tool()
    def create_task(title: str, description: str = "", type: str = "general") -> dict:
        """Create a new task."""
        return tools.create_task(ctx, {"title": title, "description": description, "type": type})

    @server.tool()
    def list_tasks(status: str | None = None) -> list[dict]:
        """List tasks, optionally filtered by status."""
        return tools.list_tasks(ctx, {"status": status} if status else {})

    @server.tool()
    def get_task(task_id: str) -> dict:
        """Retrieve a task by id."""
        return tools.get_task(ctx, {"task_id": task_id})

    @server.tool()
    def update_task_status(task_id: str, status: str) -> dict:
        """Update a task's status (validated transition)."""
        return tools.update_task_status(ctx, {"task_id": task_id, "status": status})

    @server.tool()
    def complete_task(task_id: str) -> dict:
        """Mark a task as completed."""
        return tools.complete_task(ctx, {"task_id": task_id})

    return server


def main() -> None:
    build_server().run()


if __name__ == "__main__":
    main()