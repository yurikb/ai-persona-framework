"""FastAPI application factory."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..config import get_settings
from ..domain.enums import ApprovalDecision, TaskStatus
from ..domain.errors import FrameworkError, InvalidTransition
from ..persistence import execution_repo, task_repo
from ..pipeline.runner import Runner
from .schemas import ApprovalRequest, CreateTaskRequest, KillSwitchRequest


def create_app(settings=None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="AI Persona Automation Framework", version="0.1.0")
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    runner = Runner(settings)
    app.state.runner = runner
    app.state.settings = settings

    @app.exception_handler(StarletteHTTPException)
    async def _http_handler(_request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"type": "http", "message": exc.detail, "details": {}}},
        )

    @app.exception_handler(FrameworkError)
    async def _framework_handler(_request, exc: FrameworkError):
        return JSONResponse(
            status_code=500,
            content={"error": {"type": type(exc).__name__, "message": str(exc), "details": {}}},
        )

    @app.get("/health")
    def health():
        return {"status": "ok", "version": app.version, "uptime_s": 0}

    @app.get("/ready")
    def ready():
        return {"ready": True, "checks": {"db": True}}

    @app.post("/tasks", status_code=201)
    def create_task(req: CreateTaskRequest):
        return task_repo.create_task(runner.conn, req.title, req.description, req.type)

    @app.get("/tasks")
    def list_tasks():
        return task_repo.list_tasks(runner.conn)

    @app.get("/tasks/{task_id}")
    def get_task(task_id: str):
        task = task_repo.get_task(runner.conn, task_id)
        if task is None:
            raise HTTPException(404, "task not found")
        return task

    @app.post("/tasks/{task_id}/run")
    def run_task(task_id: str):
        try:
            return runner.run_task(task_id)
        except InvalidTransition as exc:
            raise HTTPException(409, str(exc)) from exc
        except FrameworkError as exc:
            # Duplicate execution / persistence state conflicts are client errors.
            raise HTTPException(409, str(exc)) from exc

    @app.post("/tasks/{task_id}/approve")
    def approve_task(task_id: str, req: ApprovalRequest):
        approved = req.decision == ApprovalDecision.APPROVED.value
        try:
            return runner.approve(task_id, approved, req.actor)
        except FrameworkError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/executions")
    def list_executions():
        return execution_repo.list_executions(runner.conn)

    @app.get("/executions/{execution_id}")
    def get_execution(execution_id: str):
        record = execution_repo.get_execution(runner.conn, execution_id)
        if record is None:
            raise HTTPException(404, "execution not found")
        return record

    @app.post("/admin/kill-switch")
    def kill_switch(req: KillSwitchRequest):
        from ..observability import kill_switch as ks

        (ks.activate if req.active else ks.clear)(settings)
        return {"active": req.active}

    @app.post("/admin/recover")
    def recover():
        from ..observability import recovery

        return {"recovered": recovery.recover_due_dead_letters(runner.conn)}

    return app


app = create_app()