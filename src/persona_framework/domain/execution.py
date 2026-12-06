"""Execution record value objects."""

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import ApprovalDecision, PersonaDecision, SafetyDecision
from .task import utcnow


class PersonaEval(BaseModel):
    decision: PersonaDecision
    score: float
    explanation: str = ""


class SafetyEval(BaseModel):
    decision: SafetyDecision
    score: float
    reasons: list[str] = Field(default_factory=list)


class Approval(BaseModel):
    required: bool = False
    decision: ApprovalDecision = ApprovalDecision.PENDING
    actor: str | None = None
    decided_at: datetime | None = None


class ExecutionRecord(BaseModel):
    execution_id: str
    task_id: str
    provider: str
    model: str
    component: str
    persona_eval: PersonaEval
    safety_eval: SafetyEval
    approval: Approval
    tool_invocations: list[dict] = Field(default_factory=list)
    status: str
    attempts: int = 0
    errors: list[str] = Field(default_factory=list)
    # Exact generated content this record evaluated/resumed (checkpoint proposal).
    proposed_content: str | None = None
    # Link to the approval row that resolved this execution, when applicable.
    approval_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)