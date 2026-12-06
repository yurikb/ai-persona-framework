# Architecture

## Layers

```
CLI / API (adapters)
        │
   Pipeline (orchestrator + steps)
        │
 ┌──────┼───────────┬─────────────┬──────────────┐
Router   Evaluators   MCP tools    Persistence   Observability
(LLM)   (persona/    (validated)  (SQLite/      (logging,
        safety)                   JSONL)        kill switch,
        │                         atomic/lock   recovery)
   Providers (Mock default, OpenAI-compatible optional)
```

**Dependency rule:** `domain` imports nothing from infrastructure. `pipeline` depends on domain + interfaces. `api`/`cli` are thin adapters.

## Components

| Package | Responsibility |
|---------|----------------|
| `domain` | `Persona`, `Task` + state machine, `ExecutionRecord`, enums, error hierarchy |
| `providers` | `LLMProvider` interface, `MockProvider`, `OpenAICompatProvider`, `ModelRouter` |
| `evaluation` | `PersonaEvaluator`, `SafetyGate` (independent, fail-closed) |
| `mcp_server` | stdio MCP server + validated task tools (allowlist) |
| `persistence` | SQLite repos, append-only audit, atomic write, file lock, idempotency, DLQ |
| `pipeline` | `Runner` + steps (generate → evaluate → safety → approve → tools → record) |
| `observability` | structured JSON logging, kill switch, recovery/escalation, rate limiter |
| `api` / `cli` | FastAPI and argparse adapters |

## Data flow

`Task` (pending) → `Runner.run_task` (kill switch + rate limiter + `file_lock` + idempotency) →
recover stale `IN_PROGRESS` → generate content → persona evaluation → safety gate →
(deny → failed) | (persona INCONSISTENT → failed) | (REQUIRE_HUMAN or persona UNCERTAIN →
atomic checkpoint + `awaiting_approval`) | (allow + consistent → MCP tool call) →
execution record + audit → task completed. A `COMPLETED` task re-run returns its existing
record (idempotent, no re-execution).

## Reliability mechanisms (integrated)

Each mechanism is wired into a real execution path, not merely implemented.

| Mechanism | Lifecycle / integration | Invariants | Failure modes | Tests |
|-----------|------------------------|------------|---------------|-------|
| Atomic writes (`atomic_write`) | Temp file → `fsync` → `os.replace`, `.bak` kept; writes approval checkpoints + audit mirror | Readers see old or new, never partial | Disk full / crash mid-write leaves temp + prior file | `test_atomic_state.py`, `test_persona_enforcement.py` |
| File locking (`file_lock`) | `run_task`/`approve` hold a lock keyed on db path | One runner mutates a task at a time | Stale lock reclaimed after `stale_after`; timeout → `PersistenceError` | `test_reliability.py::test_lock_*` |
| Idempotency (`idempotency`) | `run:{id}` / `approve:{id}` keys with TTL | Duplicate run/approve is rejected | TTL expiry allows a later legitimate run | `test_idempotency.py`, `test_reliability.py`, `test_approval_flow.py` |
| Dead-letter (`dead_letter`) | Enqueued on retry exhaustion; `retry_eligible()` exposes due rows | Every exhausted task has a DLQ row with `retry_at` | Not-yet-due rows are excluded | `test_reliability.py::test_dead_letter_*` |
| Recovery (`recovery`) | Stale `IN_PROGRESS` recovered at run start; `recover_due_dead_letters` resets due DLQ tasks | Recovery never resurrects a completed task | Unknown task ids are skipped | `test_reliability.py::test_restart_*`, `::test_dead_letter_*` |
| Rate limiting (`ratelimit`) | External-signal limiter checked at run entry | Internal counters never trip it | Active limit → `ProviderError` (fail closed) | `test_reliability.py`, `test_provider_safety.py` |

## Persistence

SQLite (`tasks`, `executions`, `approvals`, `idempotency`, `dead_letter`) plus append-only JSONL audit files. State files use atomic write (temp → `os.replace`) with `.bak` and a stale-aware file lock.

## Error handling

Bounded exponential backoff on transient errors (`ProviderError`, `ModelOutputError`, `PersistenceError`, `AllProvidersFailedError`); exhaustion → `failed` + dead-letter. Safety fails closed (`require_human`), including on evaluator unavailability, malformed output, timeout, or when only the mock provider is available while a real provider was expected. Persona `INCONSISTENT` fails closed; `UNCERTAIN` routes to human approval. Approval is never silently bypassed and resumes the exact stored proposal. Kill switch and rate limiter are checked at run start.