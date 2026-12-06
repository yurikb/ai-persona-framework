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

`ModelRouter` tries providers in order (optional OpenAI-compatible primary, mock fallback). Routing is rule-based, not autonomous.

## Custom MCP architecture

A stdio MCP server exposes five validated task tools with an allowlist; the pipeline calls the same handlers.

## Persona consistency & safety

`PersonaEvaluator` returns a structured decision; `SafetyGate` runs a heuristic pre-check and an independent LLM evaluation, failing closed.

## State & task lifecycle

SQLite-backed tasks with an explicit transition table; atomic JSON state with lock + backup; append-only audit.

## Failure handling & recovery

Bounded exponential backoff; dead-letter with retry-at; kill switch; recovery + escalation hook; external-signal-only rate limiting.

## Testing & validation

22 automated tests cover domain, router fallback, evaluators, task lifecycle, MCP validation, pipeline (happy path + kill switch), API, CLI, atomic state, and idempotency.

## Trade-offs & limitations

- Mock provider is deterministic but not a real LLM.
- No authentication; local demo only.
- LLM evaluation is probabilistic.
- MCP server needs the optional `mcp` package.

## Lessons learned

Provider abstraction + fail-closed safety + explicit approval + structured history together make an agentic system auditable and recoverable. Demonstrating the *patterns* (not private specifics) is enough to convey engineering value.