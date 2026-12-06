# AI Persona Automation Framework (Public Edition)

A generic, open-source demonstration of **AI Persona Automation** and **agentic engineering** patterns. A fictional assistant (**Astra**, research/analysis) loads a persona, receives a task, proposes an action, is checked for **persona consistency** and **safety**, calls authorized tools through a **custom MCP server**, requests **human approval** for consequential actions, records **execution history**, and **recovers** from bounded failures.

> This is an independent implementation using a fictional persona and **synthetic data**. It does not reproduce any private project, prompt, or personal data.

## Highlights (engineering patterns demonstrated)

1. Provider abstraction + ordered fallback chain
2. Two-stage safety gate + human review queue + append-only audit
3. Atomic state writes with file lock + backup (integrated into approval checkpoints)
4. Step pipeline with conditional retry, checkpoints, and human-in-the-loop interrupt
5. File-based locking with stale-lock detection (serializes run/approve)
6. External-signal-only rate limiting (checked at run start, fails closed)
7. Decorator-based structured logging with graceful degradation
8. Kill switch + self-healing recovery + escalation hook (recovery integrated at run start)
9. TTL idempotency + dead-letter with retry-at (integrated into run/approve dedup and recovery)
10. Timezone-safe scheduling + path-traversal-safe design

## Requirements

- Python 3.11+ (developed/tested on 3.15)
- **Mandatory:** `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `httpx` (installed via `requirements.txt`)
- **Optional:** `mcp` (only for the stdio MCP server), a real LLM via `YOUR_LLM_API_KEY` (only for real evaluations)
- No external services required (deterministic mock provider by default)

## Setup

```powershell
python -m pip install -r requirements.txt
copy .env.example .env      # optional; defaults work offline
python -m persona_framework.cli.main self-test
```

## Usage (CLI)

```powershell
python -m persona_framework.cli.main run --title "Summarize a research abstract" --description "..."
python -m persona_framework.cli.main tasks
python -m persona_framework.cli.main approve <task_id> --decision approved --actor you
python -m persona_framework.cli.main kill-switch --active
python -m persona_framework.cli.main recover
python -m persona_framework.cli.main self-test
```

## Usage (API)

```powershell
python -m uvicorn persona_framework.api.main:app --port 8000
```

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health`, `/ready` | Health/readiness |
| POST/GET | `/tasks`, `/tasks/{id}` | Create/list/get tasks |
| POST | `/tasks/{id}/run` | Run the pipeline for a task |
| POST | `/tasks/{id}/approve` | Approve/reject a paused task |
| GET | `/executions`, `/executions/{id}` | Execution history |
| POST | `/admin/kill-switch` | Activate/clear kill switch |
| POST | `/admin/recover` | Re-run due dead-letter tasks |

## MCP server

A stdio MCP server exposes four validated task tools (`create_task`, `list_tasks`, `get_task`, `update_task_status`). Completion is reserved for the execution pipeline (after safety + approval), so MCP task management cannot bypass those guarantees. The server requires the optional `mcp` package (`pip install mcp`, or `pip install -e ".[mcp]"`):

```powershell
python -m persona_framework.mcp_server.server
```

## Configuration

All settings come from environment variables (see `.env.example`). Secrets are **never** hardcoded; the real provider is optional and only activates when `YOUR_LLM_API_KEY` is set. `APPROVAL_TIMEOUT_S` (default `0` = disabled) auto-rejects a pending approval whose checkpoint is older than the timeout.

## Testing

```powershell
python -m pytest
```

The suite (52 tests) includes integration/regression coverage for persona inconsistency,
approval rejection/validity, checkpoint resume, restart recovery, duplicate execution,
provider failure/exhaustion, dead-letter retry, lock contention, kill switch, safety
ALLOW/DENY/REQUIRE_HUMAN, and the pending-approval recovery invariant (no re-execution or
proposal regeneration while an approval is unresolved). CI runs the same suite
(`.github/workflows/ci.yml`).

## Project layout

See `docs/ARCHITECTURE.md`. Key packages: `domain`, `providers`, `evaluation`, `mcp_server`, `persistence`, `pipeline`, `observability`, `api`, `cli`.

## Limitations / Non-goals

- Local demonstration only; not production-hardened (no auth, restricted CORS).
- LLM evaluation is probabilistic, not definitive.
- No real personal data, no external SaaS, no real platform posting.
- MCP server requires the optional `mcp` package.

## License

MIT — see `LICENSE`.