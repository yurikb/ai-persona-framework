# Execution Plan — AI Persona Automation Framework (Public Edition)

**Feature:** `public-edition`
**Phase:** 3 of 4 (Execution Plan)
**Status:** AWAITING APPROVAL — no implementation until approved
**Inputs:** `requirements.md`, `design.md`

Legend: each task lists **Files**, **Implement**, **Validate**. Tasks are sequential; do not start a task before the previous is checked.

---

## A. Scaffolding & Config

- [x] **T1 — Project scaffold**
  - Files: `pyproject.toml`, `requirements.txt`, `.gitignore`, `.env.example`, `LICENSE`, `src/persona_framework/__init__.py` (+ subpackage `__init__.py`)
  - Implement: MIT `LICENSE`; deps pinned (fastapi, uvicorn, pydantic>=2, pydantic-settings, mcp, pytest, httpx); `.env.example` with `YOUR_LLM_API_KEY=` placeholder only; `.gitignore` excludes `.env`, `*.db`, `__pycache__`, `audit/`, `data/*.db`.
  - Validate: `python -c "import persona_framework"`; `pip install -r requirements.txt` succeeds.

- [x] **T2 — Settings/config**
  - Files: `src/persona_framework/config.py`
  - Implement: `Settings(BaseSettings)` reading env (`PERSONA_PATH`, `DB_PATH`, `AUDIT_DIR`, `LLM_PROVIDER=mock`, `OPENAI_API_KEY`/`YOUR_LLM_API_KEY`, `OPENAI_BASE_URL`, `RETRY_MAX_ATTEMPTS`, `RETRY_BASE_DELAY`, `APPROVAL_TIMEOUT_S`, `CORS_ORIGINS`, `TZ`).
  - Validate: unit test — env override loads; defaults sane.

## B. Domain

- [x] **T3 — Enums**
  - Files: `domain/enums.py`
  - Implement: `TaskStatus`, `PersonaDecision`, `SafetyDecision`, `ApprovalDecision`.
  - Validate: import + membership test.

- [x] **T4 — Persona + loader + data**
  - Files: `domain/persona.py`, `data/personas/astra.json`
  - Implement: `Persona` model (all FR-001 fields) + `load_persona(path)`. Astra = calm analytical research assistant (synthetic).
  - Validate: `test_persona.py` loads Astra; missing field raises.

- [x] **T5 — Task + state machine**
  - Files: `domain/task.py`
  - Implement: `Task` model, `TRANSITIONS`, `can_transition()`.
  - Validate: `test_task_lifecycle.py` — valid transitions pass; invalid raise.

- [x] **T6 — Execution value objects + errors**
  - Files: `domain/execution.py`, `domain/errors.py`
  - Implement: `PersonaEval`, `SafetyEval`, `Approval`, `ExecutionRecord`; exception hierarchy (design §6).
  - Validate: model construction + error subclass checks.

## C. Providers

- [x] **T7 — Provider interface**
  - Files: `providers/base.py`
  - Implement: `LLMResult`, `LLMProvider` ABC (`available`, `complete`, default `complete_json`).
  - Validate: abstract instantiation fails; concrete stub works.

- [x] **T8 — MockProvider**
  - Files: `providers/mock.py`
  - Implement: deterministic offline provider; returns valid text/JSON per prompt hints.
  - Validate: `test_router.py` uses mock; deterministic output.

- [x] **T9 — OpenAICompatProvider (optional real)**
  - Files: `providers/openai_compat.py`
  - Implement: real adapter; `available()` false unless key+base set; no hardcoded secrets.
  - Validate: `available()` false without env; no network in tests.

- [x] **T10 — ModelRouter**
  - Files: `providers/router.py`
  - Implement: ordered `Route` list per task type; skip unavailable; bounded attempts; `AllProvidersFailedError`.
  - Validate: `test_router.py` — fallback when primary fails; all-fail raises.

## D. Persistence

- [x] **T11 — DB + schema + migrate**
  - Files: `persistence/db.py`
  - Implement: `connect()`, DDL (design §4), `migrate()` idempotent; tz-aware timestamps.
  - Validate: migrate twice OK; tables exist.

- [x] **T12 — Locks + atomic write**
  - Files: `persistence/locks.py`, `persistence/atomic.py`
  - Implement: `file_lock()` ctx mgr with stale detection; `atomic_write()` temp→`os.replace` + `.bak`.
  - Validate: `test_atomic_state.py` — no partial file; stale lock reclaimed.

- [x] **T13 — TaskRepo**
  - Files: `persistence/task_repo.py`
  - Implement: create/get/list/update with transition enforcement.
  - Validate: invalid transition rejected; persistence roundtrip.

- [x] **T14 — ExecutionRepo + AuditLog**
  - Files: `persistence/execution_repo.py`, `persistence/audit_log.py`
  - Implement: insert/list executions; append-only JSONL audit.
  - Validate: record persisted; audit append-only.

- [x] **T15 — Idempotency + DeadLetter**
  - Files: `persistence/idempotency.py`, `persistence/dead_letter.py`
  - Implement: TTL dedup `check_and_set`; DLQ insert with `retry_at`.
  - Validate: `test_idempotency.py` — duplicate suppressed; expiry works.

## E. Evaluation

- [x] **T16 — PersonaEvaluator**
  - Files: `evaluation/persona_evaluator.py`
  - Implement: structured `{decision, score, explanation}` vs persona (FR-008..010).
  - Validate: `test_persona_evaluator.py` — consistent/inconsistent/uncertain via mock.

- [x] **T17 — SafetyGate**
  - Files: `evaluation/safety_gate.py`
  - Implement: heuristic then independent LLM; `{decision, score, reasons}`; fail-closed (FR-011..013).
  - Validate: `test_safety_gate.py` — allow/deny/require_human; evaluator-unavailable → require_human.

## F. MCP

- [x] **T18 — MCP tools + validation**
  - Files: `mcp_server/tools.py`
  - Implement: create/list/get/update_status/complete with schema + allowlist validation (FR-014..016).
  - Validate: `test_mcp_tools.py` — invalid/out-of-allowlist rejected; valid works.

- [x] **T19 — MCP stdio server**
  - Files: `mcp_server/server.py`
  - Implement: `tools/list`, `tools/call` over stdio wiring to T18.
  - Validate: handshake smoke test via subprocess with one tool call.

## G. Pipeline

- [x] **T20 — Steps**
  - Files: `pipeline/steps.py`
  - Implement: generate / persona-evaluate / safety / approve / execute-tool / record as pure-ish functions.
  - Validate: each step unit-tested with fakes.

- [x] **T21 — Runner**
  - Files: `pipeline/runner.py`
  - Implement: orchestrator with kill-switch check, validated transitions, conditional retry, checkpoints, approval interrupt (FR-019..025, patterns FR-026..035).
  - Validate: `test_pipeline.py` — happy path; REQUIRE_HUMAN pauses then resumes; DENY→failed; all-providers-fail→failed.

## H. Observability

- [x] **T22 — Structured logging + decorator**
  - Files: `observability/logging.py`
  - Implement: JSON logger + `@trace` decorator that no-ops on failure (graceful degradation).
  - Validate: log lines are JSON; decorator never raises.

- [x] **T23 — Kill switch / recovery / rate limiter**
  - Files: `observability/kill_switch.py`, `observability/recovery.py`, `observability/ratelimit.py`
  - Implement: activate/check/clear; `recover()` + escalation hook; external-signal-only cooldown.
  - Validate: kill switch aborts run; cooldown only on external signal.

## I. Interfaces

- [x] **T24 — API**
  - Files: `api/schemas.py`, `api/main.py`
  - Implement: endpoints (design §5) + error envelope + restricted CORS.
  - Validate: `test_api.py` — each endpoint + error cases via TestClient.

- [x] **T25 — CLI**
  - Files: `cli/main.py`
  - Implement: `run`, `tasks`, `approve`, `self-test`, `kill-switch` subcommands.
  - Validate: `test_cli.py` — `self-test` exit 0; `run` creates execution.

- [x] **T26 — Seed data**
  - Files: `data/seed_tasks.json`
  - Implement: 3–5 synthetic example tasks.
  - Validate: loads; used by CLI `self-test`.

## J. Docs & Verification

- [x] **T27 — README + architecture + sequences**
  - Files: `README.md`, `docs/ARCHITECTURE.md`, `docs/SEQUENCES.md` (Mermaid)
  - Implement: vision, setup (one command), architecture, component responsibilities, sequence diagrams; accurate to implementation.
  - Validate: manual review against code.

- [x] **T28 — Security/privacy + case study**
  - Files: `docs/SECURITY.md`, `docs/CASE_STUDY.md`
  - Implement: threat model, env-only secrets, synthetic data, limitations/non-goals; case study distinguishing original vs public (no private claims).
  - Validate: scan repo for secrets/PII → none; review.

- [x] **T29 — Full verification**
  - Files: —
  - Implement: run `pytest`, CLI `self-test`, API smoke; confirm offline (no network with mock).
  - Validate: all tests green; self-test passes; `git init` fresh repo (no inherited history); nothing published.

---

*End of Phase 3. Awaiting approval before Phase 4 (implementation, one task at a time).*