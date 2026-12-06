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

`Task` (pending) → `Runner.run_task` → generate content → persona evaluation → safety gate →
(deny → failed) | (require human → checkpoint `awaiting_approval`) | (allow → MCP tool call) →
execution record + audit → task completed.

## Persistence

SQLite (`tasks`, `executions`, `approvals`, `idempotency`, `dead_letter`) plus append-only JSONL audit files. State files use atomic write (temp → `os.replace`) with `.bak` and a stale-aware file lock.

## Error handling

Bounded exponential backoff on transient errors (`ProviderError`, `ModelOutputError`, `PersistenceError`); exhaustion → `failed` + dead-letter. Safety fails closed (`require_human`). Approval is never silently bypassed. Kill switch checked at run start.