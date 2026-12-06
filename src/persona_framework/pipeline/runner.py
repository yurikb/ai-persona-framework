"""Pipeline orchestrator with bounded retry, checkpoints and approval interrupt."""

import time
import uuid

from ..config import get_settings
from ..domain.enums import ApprovalDecision, PersonaDecision, SafetyDecision, TaskStatus
from ..domain.errors import (
    KillSwitchActive,
    ModelOutputError,
    PersistenceError,
    ProviderError,
)
from ..domain.execution import Approval, ExecutionRecord, PersonaEval, SafetyEval
from ..domain.persona import load_persona
from ..domain.task import Task, utcnow
from ..evaluation.persona_evaluator import PersonaEvaluator
from ..evaluation.safety_gate import SafetyGate
from ..mcp_server import tools
from ..persistence import audit_log, dead_letter, execution_repo, task_repo
from ..persistence.db import connect, migrate
from ..providers.router import ModelRouter, Route
from . import steps


class Runner:
    def __init__(self, settings=None) -> None:
        self.settings = settings or get_settings()
        self.conn = connect(self.settings.db_path)
        migrate(self.conn)
        self.persona = load_persona(self.settings.persona_path)
        self.router = self._build_router()
        self.persona_evaluator = PersonaEvaluator(self.router, self.persona)
        self.safety_gate = SafetyGate(self.router)
        self.ctx = tools.ToolContext(self.conn)

    def _build_router(self) -> ModelRouter:
        from ..providers.mock import MockProvider
        from ..providers.openai_compat import OpenAICompatProvider

        providers: dict[str, object] = {"mock": MockProvider()}
        if self.settings.llm_provider == "openai":
            providers["openai"] = OpenAICompatProvider(
                self.settings.your_llm_api_key, self.settings.openai_base_url
            )
        order = (["openai"] if "openai" in providers else []) + ["mock"]
        routes = {
            task_type: [Route(provider=name) for name in order]
            for task_type in ("generate", "persona", "safety")
        }
        return ModelRouter(routes, providers)  # type: ignore[arg-type]

    def _record(
        self,
        task: Task,
        persona_eval,
        safety_eval,
        approval: Approval,
        invocations: list[dict],
        status: str,
        attempts: int,
        errors: list[str],
    ) -> ExecutionRecord:
        if persona_eval is None:
            persona_eval = PersonaEval(decision=PersonaDecision.UNCERTAIN, score=0.0, explanation="")
        if safety_eval is None:
            safety_eval = SafetyEval(
                decision=SafetyDecision.REQUIRE_HUMAN, score=0.0, reasons=["not evaluated"]
            )
        record = ExecutionRecord(
            execution_id=str(uuid.uuid4()),
            task_id=task.id,
            provider="router",
            model="auto",
            component="pipeline",
            persona_eval=persona_eval,
            safety_eval=safety_eval,
            approval=approval,
            tool_invocations=invocations,
            status=status,
            attempts=attempts,
            errors=errors,
        )
        execution_repo.insert_execution(self.conn, record)
        audit_log.append_audit(
            self.settings.audit_dir, f"execution.{status}", task.id, {"attempts": attempts}
        )
        return record

    def run_task(self, task_id: str) -> ExecutionRecord:
        from ..observability.kill_switch import is_active

        if is_active(self.settings):
            raise KillSwitchActive("kill switch is active")

        task = task_repo.get_task(self.conn, task_id)
        if task is None:
            raise PersistenceError(f"task not found: {task_id}")

        if task.status == TaskStatus.FAILED:
            task_repo.update_status(self.conn, task, TaskStatus.PENDING)
            task = task_repo.get_task(self.conn, task_id)
        if task.status == TaskStatus.PENDING:
            task_repo.update_status(self.conn, task, TaskStatus.IN_PROGRESS)
            task = task_repo.get_task(self.conn, task_id)

        attempts = task.attempts
        max_attempts = self.settings.retry_max_attempts
        while True:
            try:
                content = steps.generate(self.router, task)
                persona_eval = steps.persona_evaluate(self.persona_evaluator, content)
                safety_eval = steps.safety_check(self.safety_gate, content, "produce_response")
                approval = Approval(required=(safety_eval.decision == SafetyDecision.REQUIRE_HUMAN))

                if safety_eval.decision == SafetyDecision.DENY:
                    task_repo.update_status(self.conn, task, TaskStatus.FAILED)
                    return self._record(
                        task, persona_eval, safety_eval, approval, [], "denied", attempts,
                        ["safety denied"],
                    )

                if approval.required:
                    # Checkpoint and pause for explicit human approval.
                    return self._record(
                        task, persona_eval, safety_eval, approval, [], "awaiting_approval",
                        attempts, [],
                    )

                invocations = steps.execute_tools(self.ctx, task, content)
                task_repo.update_status(self.conn, task, TaskStatus.COMPLETED)
                return self._record(
                    task, persona_eval, safety_eval, approval, invocations, "completed",
                    attempts, [],
                )
            except (ProviderError, ModelOutputError, PersistenceError) as exc:
                attempts += 1
                task_repo.set_attempts(self.conn, task, attempts, str(exc))
                if attempts >= max_attempts:
                    dead_letter.enqueue_dead_letter(self.conn, task.id, str(exc), attempts)
                    task_repo.update_status(self.conn, task, TaskStatus.FAILED)
                    return self._record(
                        task, None, None, Approval(), [], "failed", attempts, [str(exc)]
                    )
                time.sleep(self.settings.retry_base_delay * (2 ** (attempts - 1)))

    def approve(self, task_id: str, approved: bool, actor: str) -> ExecutionRecord:
        task = task_repo.get_task(self.conn, task_id)
        if task is None:
            raise PersistenceError(f"task not found: {task_id}")
        self.conn.execute(
            "INSERT INTO approvals (id,task_id,action,decision,actor,created_at) VALUES (?,?,?,?,?,?)",
            (
                str(uuid.uuid4()),
                task_id,
                "run",
                ApprovalDecision.APPROVED.value if approved else ApprovalDecision.REJECTED.value,
                actor,
                utcnow().isoformat(),
            ),
        )
        self.conn.commit()

        approval = Approval(
            required=True,
            decision=ApprovalDecision.APPROVED if approved else ApprovalDecision.REJECTED,
            actor=actor,
            decided_at=utcnow(),
        )
        if not approved:
            task_repo.update_status(self.conn, task, TaskStatus.FAILED)
            return self._record(task, None, None, approval, [], "rejected", task.attempts, [])

        invocations = steps.execute_tools(self.ctx, task, task.description)
        task_repo.update_status(self.conn, task, TaskStatus.COMPLETED)
        return self._record(task, None, None, approval, invocations, "completed", task.attempts, [])