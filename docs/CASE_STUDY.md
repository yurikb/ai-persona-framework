# Engineering Case Study

## Context

This public edition is an **independent** demonstration inspired by common patterns in autonomous AI-persona and agentic automation systems. It is **not** a reproduction of any private project. The original private system (referenced only conceptually) explored LLM-driven persona operation, safety gating, state persistence, and recovery; this project re-implements those *patterns* generically with a fictional persona and synthetic data.

## Problems explored

- How to keep business logic independent of LLM providers.
- How to gate consequential actions with safety + human oversight.
- How to persist state and history reliably under failure.
- How to recover from provider/tool failures without cascading.

## Architecture concepts

Layered design (domain / providers / evaluation / mcp / persistence / pipeline / observability / adapters). Provider fallback chain. Two-stage safety with fail-closed default. Checkpointed pipeline with human-in-the-loop interrupt.

## Component responsibilities

See `docs/ARCHITECTURE.md`.

## LLM integration & routing

`ModelRouter` tries providers in order. With a real provider configured, safety/persona routes never fall back to mock (a production failure fails closed); generation may fall back to mock. Routing is rule-based, not autonomous. The mock provider is deterministic and explicitly not a real safety evaluation.

## Custom MCP architecture

A stdio MCP server exposes four validated task tools with an allowlist; completion is pipeline-only so task management cannot bypass safety/approval. The pipeline calls the same handlers.

## Persona consistency & safety

`PersonaEvaluator` returns a structured decision that the pipeline enforces: `CONSISTENT` proceeds, `INCONSISTENT` fails closed, `UNCERTAIN` requires human approval. `SafetyGate` runs a heuristic pre-check and an independent LLM evaluation, failing closed on unavailability, malformed output, timeout, or mock-only evaluation. Pending approvals auto-reject after `APPROVAL_TIMEOUT_S` (0 = disabled).

## State & task lifecycle

SQLite-backed tasks with an explicit transition table; atomic checkpoint writes with lock + backup; append-only audit. Approvals are bound to a persisted `awaiting_approval` checkpoint and resume the exact stored proposal.

## Failure handling & recovery

Bounded exponential backoff; dead-letter with retry-at and `retry_eligible`; kill switch; recovery of stale in-progress tasks and due dead-letter rows; external-signal-only rate limiting. All are integrated into the run/approve paths.

## Testing & validation

52 automated tests cover domain, router fallback, evaluators, task lifecycle, MCP validation (incl. completion blocked), pipeline, API, CLI, atomic state, idempotency, persona enforcement, approval validity/resume/dedup/timeout, reliability integration (lock, recovery, dead-letter, kill switch, concurrency), provider/safety fail-closed behavior, and the pending-approval recovery invariant.

## Trade-offs & limitations

- Mock provider is deterministic but not a real LLM.
- No authentication; local demo only.
- LLM evaluation is probabilistic.
- MCP server needs the optional `mcp` package.

## Lessons learned

Provider abstraction + fail-closed safety + explicit approval + structured history together make an agentic system auditable and recoverable. Demonstrating the *patterns* (not private specifics) is enough to convey engineering value.