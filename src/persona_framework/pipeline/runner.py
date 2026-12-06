"""Pipeline orchestrator with bounded retry, checkpoints and approval interrupt.

Integrates the reliability mechanisms into real execution paths:
file locking, idempotency, atomic checkpoint writes, dead-letter, recovery and
external-signal rate limiting.
"""

import json
import time
import uuid
from datetime import timedelta
from pathlib import Path

from ..config import get_settings
from ..domain.enums import ApprovalDecision, PersonaDecision, SafetyDecision, TaskStatus
from ..domain.errors import (
    AllProvidersFailedError,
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
from ..observability import recovery
from ..observability.ratelimit import default_limiter
from ..persistence import (
    audit_log,
    dead_letter,
    execution_repo,
    idempotency,
    task_repo,
)
from ..persistence.atomic import atomic_write
from ..persistence.db import connect, migrate
from ..persistence.locks import file_lock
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
        # A mock-served evaluation is only acceptable when mock is the configured
        # provider. With a real provider configured, safety fails closed on mock.
        self.safety_gate = SafetyGate(
            self.router, allow_mock=(self.settings.llm_provider == "mock")
        )
        self.ctx = tools.ToolContext(self.conn)

    def _build_router(self) -> ModelRouter:
        from ..providers.mock import MockProvider
        from ..providers.openai_compat import OpenAICompatProvider

        providers: dict[str, object] = {"mock": MockProvider()}
        real_configured = False
        if self.settings.llm_provider == "openai":
            providers["openai"] = OpenAICompatProvider(
                self.settings.your_llm_api_key, self.settings.openai_base_url
            )
            real_configured = True
        if real_configured:
            # Never silently fall back to mock for safety/persona: a production
            # failure must fail closed, not look like a successful real evaluation.
            routes = {
                "generate": [Route(provider="openai"), Route(provider="mock")],
                "persona": [Route(provider="openai")],
                "safety": [Route(provider="openai")],
            }
        else:
            order = ["mock"]
            routes = {
                task_type: [Route(provider=name) for name in order]
                for task_type in ("generate", "persona", "safety")
            }
        return ModelRouter(routes, providers)  # type: ignore[arg-type]

    def _lock_path(self) -> str:
        return self.settings.db_path

    def _checkpoint_path(self, task_id: str) -> str:
        return str(Path(self.settings.audit_dir) / f"checkpoint-{task_id}.json")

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
        proposed_content: str | None = None,
        approval_id: str | None = None,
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
            proposed_content=proposed_content,
            approval_id=approval_id,
        )
        execution_repo.insert_execution(self.conn, record)
        audit_log.append_audit(
            self.settings.audit_dir, f"execution.{status}", task.id, {"attempts": attempts}
        )
        return record

    def _write_checkpoint(self, task: Task, content: str, persona_eval, safety_eval, reason: str) -> None:
        payload = {
            "task_id": task.id,
            "proposed_content": content,
            "persona_eval": persona_eval.model_dump(mode="json"),
            "safety_eval": safety_eval.model_dump(mode="json"),
            "reason": reason,
            "created_at": utcnow().isoformat(),
        }
        atomic_write(self._checkpoint_path(task.id), json.dumps(payload, indent=2))

    def run_task(self, task_id: str) -> ExecutionRecord:
        if is_kill_active(self.settings):
            raise KillSwitchActive("kill switch is active")
        if default_limiter.active():
            raise ProviderError("rate limited by external signal")

        with file_lock(self._lock_path()):
            task = task_repo.get_task(self.conn, task_id)
            if task is None:
                raise PersistenceError(f"task not found: {task_id}")

            # Idempotent: a completed task returns its existing record, no re-execution.
            if task.status == TaskStatus.COMPLETED:
                existing = execution_repo.get_latest_by_status(self.conn, task_id, "completed")
                if existing is not None:
                    return existing

            # A task awaiting approval must not be reset or re-executed; only
            # approve() may resume the stored proposal. Return the pending record.
            if task.status == TaskStatus.IN_PROGRESS:
                pending = execution_repo.get_latest_by_status(
                    self.conn, task_id, "awaiting_approval"
                )
                if pending is not None:
                    return pending
                # Genuinely interrupted execution (no pending approval): clear any
                # stale run key and recover to PENDING.
                idempotency.clear(self.conn, f"run:{task_id}")
                task = recovery.recover(self.conn, task)
            if task.status == TaskStatus.FAILED:
                task_repo.update_status(self.conn, task, TaskStatus.PENDING)
                task = task_repo.get_task(self.conn, task_id)
            if task.status == TaskStatus.PENDING:
                task_repo.update_status(self.conn, task, TaskStatus.IN_PROGRESS)
                task = task_repo.get_task(self.conn, task_id)

            # Prevent duplicate concurrent execution.
            if not idempotency.check_and_set(
                self.conn, f"run:{task.id}", self.settings.idempotency_ttl_s
            ):
                raise PersistenceError(f"duplicate execution for task: {task.id}")

            attempts = task.attempts
            max_attempts = self.settings.retry_max_attempts
            while True:
                try:
                    content = steps.generate(self.router, task)
                    persona_eval = steps.persona_evaluate(self.persona_evaluator, content)
                    safety_eval = steps.safety_check(
                        self.safety_gate, content, "produce_response"
                    )

                    if safety_eval.decision == SafetyDecision.DENY:
                        task_repo.update_status(self.conn, task, TaskStatus.FAILED)
                        return self._record(
                            task, persona_eval, safety_eval, Approval(), [], "denied",
                            attempts, ["safety denied"], proposed_content=content,
                        )

                    if persona_eval.decision == PersonaDecision.INCONSISTENT:
                        task_repo.update_status(self.conn, task, TaskStatus.FAILED)
                        return self._record(
                            task, persona_eval, safety_eval, Approval(), [], "persona_inconsistent",
                            attempts, ["persona inconsistent"], proposed_content=content,
                        )

                    approval_required = (
                        safety_eval.decision == SafetyDecision.REQUIRE_HUMAN
                        or persona_eval.decision == PersonaDecision.UNCERTAIN
                    )
                    approval = Approval(required=approval_required)

                    if approval_required:
                        reason = (
                            "require_human"
                            if safety_eval.decision == SafetyDecision.REQUIRE_HUMAN
                            else "uncertain"
                        )
                        self._write_checkpoint(task, content, persona_eval, safety_eval, reason)
                        return self._record(
                            task, persona_eval, safety_eval, approval, [], "awaiting_approval",
                            attempts, [], proposed_content=content,
                        )

                    invocations = steps.execute_tools(self.ctx, task, content)
                    task_repo.update_status(self.conn, task, TaskStatus.COMPLETED)
                    return self._record(
                        task, persona_eval, safety_eval, approval, invocations, "completed",
                        attempts, [], proposed_content=content,
                    )
                except (ProviderError, ModelOutputError, PersistenceError, AllProvidersFailedError) as exc:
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
        with file_lock(self._lock_path()):
            task = task_repo.get_task(self.conn, task_id)
            if task is None:
                raise PersistenceError(f"task not found: {task_id}")
            if task.status != TaskStatus.IN_PROGRESS:
                raise PersistenceError(
                    f"task not awaiting approval: {task.id} ({task.status.value})"
                )
            pending = execution_repo.get_latest_by_status(
                self.conn, task_id, "awaiting_approval"
            )
            if pending is None:
                raise PersistenceError(f"no pending approval for task: {task_id}")

            # Enforce approval timeout (0 disables). A stale checkpoint auto-rejects.
            timeout = self.settings.approval_timeout_s
            if timeout and pending.created_at + timedelta(seconds=timeout) < utcnow():
                task_repo.update_status(self.conn, task, TaskStatus.FAILED)
                expired = Approval(
                    required=True,
                    decision=ApprovalDecision.REJECTED,
                    actor="system",
                    decided_at=utcnow(),
                )
                return self._record(
                    task, pending.persona_eval, pending.safety_eval, expired, [],
                    "approval_expired", task.attempts, ["approval timeout"],
                    proposed_content=pending.proposed_content,
                )

            if not idempotency.check_and_set(
                self.conn, f"approve:{task.id}", self.settings.idempotency_ttl_s
            ):
                raise PersistenceError(f"approval already processed for task: {task.id}")

            approval_id = str(uuid.uuid4())
            self.conn.execute(
                "INSERT INTO approvals (id,task_id,action,decision,actor,created_at)"
                " VALUES (?,?,?,?,?,?)",
                (
                    approval_id,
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
                return self._record(
                    task, pending.persona_eval, pending.safety_eval, approval, [], "rejected",
                    task.attempts, [], proposed_content=pending.proposed_content,
                    approval_id=approval_id,
                )

            # Resume the exact previously evaluated proposal.
            content = pending.proposed_content or ""
            invocations = steps.execute_tools(self.ctx, task, content)
            task_repo.update_status(self.conn, task, TaskStatus.COMPLETED)
            return self._record(
                task, pending.persona_eval, pending.safety_eval, approval, invocations, "completed",
                task.attempts, [], proposed_content=content, approval_id=approval_id,
            )


def is_kill_active(settings) -> bool:
    from ..observability.kill_switch import is_active

    return is_active(settings)