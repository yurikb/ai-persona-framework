# Design — AI Persona Automation Framework (Public Edition)

**Feature:** `public-edition`
**Phase:** 2 of 4 (Architecture & Technical Design)
**Status:** AWAITING APPROVAL
**Inputs:** `spec/PRD.md`, `analysis/phase-0/PHASE_0_REPOSITORY_AUDIT.md`, `docs/specs/public-edition/requirements.md`

> Design only. No production code yet. All names below are new and independently authored; nothing is copied from the original project.

---

## 1. Architecture Overview

A modular, layered Python application. Domain logic is provider- and transport-agnostic; infrastructure (LLM providers, MCP, SQLite, filesystem) sits behind interfaces.

```
                    ┌───────────────────────────── CLI (argparse) ─────────────────────────────┐
                    │ run · tasks · approve · self-test · kill-switch                          │
                    └───────────────┬──────────────────────────────────────────────────────────┘
                                    │ calls
┌───────────────────────────────────▼───────────────────────────────────────────────────────────┐
│  Pipeline Runner (orchestrator)                                                                │
│  steps: load persona → generate → persona-evaluate → safety-gate → [approval?] → execute-tool  │
│         → record execution → (retry/backoff on supported failures)                             │
└───────┬───────────────┬───────────────┬───────────────┬─────────────────┬────────────────────┘
        │               │               │               │                 │
   ┌────▼────┐   ┌──────▼─────┐  ┌──────▼─────┐  ┌──────▼──────┐  ┌───────▼────────┐
   │ Router  │   │ Persona    │  │ Safety     │  │ MCP Client  │  │ Persistence    │
   │ (LLM)   │   │ Evaluator  │  │ Gate       │  │ (stdio)     │  │ (SQLite/JSONL) │
   └────┬────┘   └────────────┘  └────────────┘  └──────┬──────┘  └───────┬────────┘
        │ providers (interface)                          │ tools            │
   ┌────▼─────────┬───────────────┐              ┌───────▼────────┐  ┌────▼─────────┐
   │ MockProvider │ OpenAI-compat │              │ MCP Task Server│  │ atomic write │
   │ (default)    │ (optional)    │              │ + validation   │  │ + lock+backup│
   └──────────────┴───────────────┘              └────────────────┘  └──────────────┘

   Cross-cutting: structured logging (decorator, graceful degradation) · kill switch · recovery/escalation ·
                  idempotency/DLQ · external-signal rate limiter · timezone-safe clock
```

**Layering rule:** `domain` has no imports from `providers`/`api`/`mcp_server`/`persistence`. `pipeline` depends on domain + interfaces. `api`/`cli` are thin adapters over `pipeline`.

### Component responsibilities
| Component | Responsibility |
|-----------|----------------|
| `domain` | Persona, Task, ExecutionRecord models; state machine; decision value objects |
| `providers` | `LLMProvider` interface, `MockProvider`, `OpenAICompatProvider`, `ModelRouter` (fallback) |
| `evaluation` | `PersonaEvaluator`, `SafetyGate` (independent evaluators) |
| `mcp_server` | Stdio MCP server exposing task tools with validation + allowlist |
| `persistence` | SQLite repos, append-only audit log, atomic write + file lock, idempotency/DLQ |
| `pipeline` | Step runner with conditional retry, checkpoints, human-in-the-loop interrupt |
| `observability` | Structured logging, kill switch, recovery/escalation, rate limiter |
| `api` | FastAPI adapter (health, tasks, approvals, executions) |
| `cli` | argparse adapter (run, tasks, approve, self-test, kill-switch) |

---

## 2. Files to Create

```
C:\Code\neon-sombra-public\
├─ README.md
├─ LICENSE                      # MIT
├─ .env.example                 # placeholders only
├─ .gitignore
├─ pyproject.toml               # deps + pytest config
├─ requirements.txt
├─ src/persona_framework/
│  ├─ __init__.py
│  ├─ config.py                 # pydantic-settings Settings (env)
│  ├─ domain/
│  │  ├─ enums.py               # TaskStatus, PersonaDecision, SafetyDecision, ApprovalDecision
│  │  ├─ persona.py             # Persona model + load_persona()
│  │  ├─ task.py                # Task model + TRANSITIONS + can_transition()
│  │  └─ execution.py           # ExecutionRecord, PersonaEval, SafetyEval, Approval
│  ├─ providers/
│  │  ├─ base.py                # LLMProvider ABC + LLMResult
│  │  ├─ mock.py                # MockProvider (deterministic)
│  │  ├─ openai_compat.py       # OpenAICompatProvider (real, optional)
│  │  └─ router.py              # ModelRouter (ordered fallback)
│  ├─ evaluation/
│  │  ├─ persona_evaluator.py   # PersonaEvaluator
│  │  └─ safety_gate.py         # SafetyGate (heuristic + independent LLM)
│  ├─ mcp_server/
│  │  ├─ server.py              # MCP stdio entry (tools/list, tools/call)
│  │  └─ tools.py               # handlers: create/list/get/update/complete + validation
│  ├─ persistence/
│  │  ├─ db.py                  # connect, schema DDL, migrate()
│  │  ├─ task_repo.py           # CRUD + transition enforcement
│  │  ├─ execution_repo.py      # insert/list execution records
│  │  ├─ audit_log.py           # append-only JSONL writer
│  │  ├─ atomic.py              # atomic_write() temp→os.replace + .bak
│  │  ├─ locks.py               # file_lock() context mgr, stale detection
│  │  ├─ idempotency.py         # TTL dedup
│  │  └─ dead_letter.py         # DLQ with retry_at
│  ├─ pipeline/
│  │  ├─ runner.py              # run_task() orchestrator + checkpoints
│  │  └─ steps.py               # generate/evaluate/safety/approve/execute/record
│  ├─ observability/
│  │  ├─ logging.py             # structured JSON logger + @trace decorator
│  │  ├─ kill_switch.py         # activate/check/clear
│  │  ├─ recovery.py            # recover() + escalation hook
│  │  └─ ratelimit.py           # external-signal-only cooldown
│  ├─ api/
│  │  ├─ main.py                # FastAPI app + routers
│  │  └─ schemas.py             # request/response Pydantic models
│  └─ cli/
│     └─ main.py                # argparse CLI
├─ data/personas/astra.json     # fictional persona (synthetic)
├─ data/seed_tasks.json         # synthetic example tasks
└─ tests/
   ├─ conftest.py
   ├─ test_persona.py
   ├─ test_router.py
   ├─ test_persona_evaluator.py
   ├─ test_safety_gate.py
   ├─ test_task_lifecycle.py
   ├─ test_mcp_tools.py
   ├─ test_pipeline.py
   ├─ test_api.py
   ├─ test_cli.py
   ├─ test_atomic_state.py
   └─ test_idempotency.py
```

---

## 3. Interfaces & Types (Pydantic v2 / Python)

### 3.1 Enums (`domain/enums.py`)
```python
class TaskStatus(str, Enum): PENDING="pending"; IN_PROGRESS="in_progress"; COMPLETED="completed"; FAILED="failed"
class PersonaDecision(str, Enum): CONSISTENT="consistent"; INCONSISTENT="inconsistent"; UNCERTAIN="uncertain"
class SafetyDecision(str, Enum): ALLOW="allow"; DENY="deny"; REQUIRE_HUMAN="require_human"
class ApprovalDecision(str, Enum): PENDING="pending"; APPROVED="approved"; REJECTED="rejected"
```

### 3.2 Persona (`domain/persona.py`)
```python
class Persona(BaseModel):
    name: str
    description: str
    communication_style: str
    behavioral_guidelines: list[str]
    explicit_restrictions: list[str]
    response_principles: list[str]
    evaluation_criteria: list[str]
    version: str = "1.0"

def load_persona(path: Path) -> Persona: ...
```

### 3.3 Task + state machine (`domain/task.py`)
```python
class Task(BaseModel):
    id: str
    title: str
    description: str
    type: str = "general"          # routing key
    status: TaskStatus = TaskStatus.PENDING
    payload: dict = {}
    attempts: int = 0
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime

TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    PENDING: {IN_PROGRESS, FAILED},
    IN_PROGRESS: {COMPLETED, FAILED, PENDING},   # PENDING = retry
    COMPLETED: set(),
    FAILED: {PENDING},                            # manual requeue
}
def can_transition(a: TaskStatus, b: TaskStatus) -> bool: ...
```

### 3.4 Execution value objects (`domain/execution.py`)
```python
class PersonaEval(BaseModel): decision: PersonaDecision; score: float; explanation: str
class SafetyEval(BaseModel): decision: SafetyDecision; score: float; reasons: list[str]
class Approval(BaseModel): required: bool; decision: ApprovalDecision; actor: str | None; decided_at: datetime | None
class ExecutionRecord(BaseModel):
    execution_id: str; task_id: str; provider: str; model: str; component: str
    persona_eval: PersonaEval; safety_eval: SafetyEval; approval: Approval
    tool_invocations: list[dict]; status: str; attempts: int; errors: list[str]
    created_at: datetime
```

### 3.5 Provider interface (`providers/base.py`)
```python
class LLMResult(BaseModel):
    text: str; provider: str; model: str; attempts: int; latency_ms: int

class LLMProvider(ABC):
    name: str
    @abstractmethod
    def available(self) -> bool: ...
    @abstractmethod
    def complete(self, messages: list[dict], *, temperature: float = 0.7, max_tokens: int = 1024) -> LLMResult: ...
    def complete_json(self, messages, *, schema: type[BaseModel], **kw) -> BaseModel:  # default: parse+validate
        ...
```

### 3.6 Router (`providers/router.py`)
```python
class Route(BaseModel): provider: str; model: str
class ModelRouter:
    def __init__(self, routes: dict[str, list[Route]], providers: dict[str, LLMProvider]): ...
    def route(self, task_type: str, messages: list[dict], **kw) -> LLMResult:
        # try each Route in order; skip unavailable; bounded attempts; raise AllProvidersFailedError
```

### 3.7 Evaluators
```python
class PersonaEvaluator:
    def __init__(self, router: ModelRouter, persona: Persona): ...
    def evaluate(self, content: str) -> PersonaEval: ...

class SafetyGate:
    def __init__(self, router: ModelRouter, config: SafetyConfig): ...
    def check(self, content: str, action: str) -> SafetyEval:   # heuristic first, then independent LLM; fail-closed
```

### 3.8 MCP tools (`mcp_server/tools.py`)
```python
# JSON-Schema-validated handlers, allowlist only
def create_task(args: CreateTaskArgs) -> Task
def list_tasks(args: ListTasksArgs) -> list[Task]
def get_task(args: GetTaskArgs) -> Task
def update_task_status(args: UpdateStatusArgs) -> Task   # enforces TRANSITIONS
def complete_task(args: CompleteTaskArgs) -> Task
```

---

## 4. Data Modeling (SQLite)

`persistence/db.py` runs `migrate()` (idempotent `CREATE TABLE IF NOT EXISTS`).

```sql
CREATE TABLE tasks (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT, type TEXT,
  status TEXT NOT NULL, payload_json TEXT, attempts INTEGER DEFAULT 0,
  last_error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);

CREATE TABLE executions (
  id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
  provider TEXT, model TEXT, component TEXT, status TEXT,
  record_json TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE approvals (
  id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
  action TEXT, decision TEXT NOT NULL, actor TEXT, created_at TEXT NOT NULL);

CREATE TABLE idempotency (
  key TEXT PRIMARY KEY, expires_at TEXT NOT NULL);

CREATE TABLE dead_letter (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, reason TEXT,
  retry_at TEXT, attempts INTEGER);
```
- **Append-only audit:** `audit_log.py` writes JSONL (`audit/YYYY-MM-DD.jsonl`), never updated/deleted.
- **Atomic state + backup:** `atomic.py` writes temp file → `os.replace` → copies prior to `.bak`; guarded by `locks.py`.
- **Time:** all timestamps timezone-aware UTC; a `now()` helper enforces tz (no naive datetimes).

---

## 5. API Contract (FastAPI)

| Method | Path | Body → Response |
|--------|------|-----------------|
| GET | `/health` | → `{status, version, uptime_s}` |
| GET | `/ready` | → `{ready: bool, checks: {...}}` |
| POST | `/tasks` | `{title, description, type?}` → `Task` (201) |
| GET | `/tasks` | → `list[Task]` |
| GET | `/tasks/{id}` | → `Task` (404 if missing) |
| POST | `/tasks/{id}/run` | → `ExecutionRecord` (409 if invalid transition; 202-style long op) |
| POST | `/tasks/{id}/approve` | `{decision: approved|rejected, actor}` → `Task` |
| GET | `/executions` | → `list[ExecutionRecord]` |
| GET | `/executions/{id}` | → `ExecutionRecord` |
| POST | `/admin/kill-switch` | `{active: bool}` → `{active}` |

Error envelope (all non-2xx): `{"error": {"type": str, "message": str, "details": {...}}}`.
CORS: restricted to configured origins (default localhost). No auth in demo; documented as local-only.

---

## 6. Error Handling Strategy

**Exception hierarchy (`domain/errors.py` or per-module):**
```
FrameworkError
├─ ProviderError → AllProvidersFailedError
├─ ModelOutputError (invalid JSON/schema)
├─ ToolError (validation/allowlist/execution)
├─ PersistenceError
├─ SafetyRejected
├─ ApprovalRequired
├─ InvalidTransition
└─ KillSwitchActive
```
- **Bounded retry:** `RetryPolicy(max_attempts, base_delay, max_delay)` with exponential backoff; only on transient errors (ProviderError, ModelOutputError, PersistenceError-lock). Exhaustion → task `FAILED` + recorded reason; `dead_letter` insert with `retry_at`.
- **Fail-closed safety:** if SafetyGate cannot evaluate → `REQUIRE_HUMAN` (never auto-allow).
- **Approval:** `ApprovalRequired` pauses the pipeline (checkpoint saved); resume only via explicit `/approve` or CLI `approve`. Failures never auto-bypass approval.
- **Graceful degradation:** logging/observability failures are swallowed (best-effort); `complete_json` falls back to null-safe defaults only where domain permits, else raises.
- **Kill switch:** checked at run start and before each consequential step; `KillSwitchActive` aborts cleanly.
- **Idempotency:** `create_task`/tool calls dedup by key within TTL to prevent duplicate side effects.

---

## 7. Sequence — Main Workflow (`POST /tasks/{id}/run`)

```
Client → API → Runner
Runner → KillSwitch.check()            (abort if active)
Runner → TaskRepo.mark(IN_PROGRESS)    (transition validated)
Runner → Router.route(generate)        → MockProvider (or real)
Runner → PersonaEvaluator.evaluate()   → PersonaEval
Runner → SafetyGate.check()            → SafetyEval
  if REQUIRE_HUMAN → ApprovalRequired (checkpoint) → Client.approve() → resume
  if DENY → Task.FAILED + audit
Runner → MCPClient.call(create/update) → MCP Task Server (validated, allowlisted)
Runner → ExecutionRepo.insert(record) + AuditLog.append()
Runner → TaskRepo.mark(COMPLETED)
API → 200 ExecutionRecord
```

---

## 8. Testing Strategy (maps to NFR-007)

- Unit: persona load, router fallback (mock providers forced to fail), evaluators (deterministic mock), task state machine, MCP validation/allowlist.
- Integration: full pipeline with mock provider; SQLite persistence; approval pause/resume; kill switch.
- API: FastAPI TestClient for each endpoint + error envelopes.
- CLI: `self-test` command runs the integration path.
- Property/edge: malformed JSON, all-providers-fail, invalid transition, duplicate submit.

---

## 9. Security & Privacy Design Notes

- Env-only secrets; `.env.example` placeholders; no secrets in logs/history.
- Synthetic persona + seed data only; no real PII.
- MCP allowlist; input schema validation; no shell/arbitrary exec.
- Path-traversal-safe file access if any file serving is added.
- Restricted CORS; documented "local demo, not production".
- MIT license; permissive deps only.

---

*End of Phase 2. Awaiting approval before Phase 3 (Execution Plan / tasks.md).*