"""API request schemas."""

from pydantic import BaseModel, Field


class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    type: str = "general"


class ApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    actor: str = "anonymous"


class KillSwitchRequest(BaseModel):
    active: bool