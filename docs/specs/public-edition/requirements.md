# Requirements — AI Persona Automation Framework (Public Edition)

**Feature:** `public-edition`
**Phase:** 1 of 4 (Discovery & Requirements)
**Status:** AWAITING APPROVAL
**Source PRD:** `spec/PRD.md` (v1.0)
**Phase 0 audit:** `analysis/phase-0/PHASE_0_REPOSITORY_AUDIT.md`

> This document operationalizes the PRD for an independent, public, generic implementation. It is the single source of truth for requirements. No production code exists yet.

---

## Objective

Build an independent, open-source **AI Persona Automation Framework** that demonstrates safe, reusable AI-engineering and agentic patterns using a **fictional persona ("Astra", research/analysis)** and **entirely synthetic data**. The system loads a persona, accepts a task, generates a proposed action, evaluates persona consistency and safety, invokes authorized tools through a custom MCP server, requests human approval for consequential actions, records execution history, and recovers from bounded failures — all reproducible offline with a mock LLM provider.

The public edition **must not** contain or reproduce any private source, secret, prompt, persona, or personal data from the original project.

---

## Decisions Locked (from Phase 1 discovery)

| Decision | Choice |
|----------|--------|
| Stack | Python 3.11+, FastAPI, Pydantic v2, SQLite, MCP stdio server, pytest |
| License | MIT |
| Patterns demonstrated | All ~10 from the Phase 0 audit |
| Interface | CLI + REST API (no mandatory web dashboard) |
| LLM provider | Mock-first; optional real provider via env (`YOUR_LLM_API_KEY`) |
| Fictional persona | **Astra** — calm, analytical research/analysis assistant; precise, objective tone |

---

## User Stories

- **US-1** As a portfolio reviewer, I want to clone and run the project locally with one command, so that I can evaluate it without external services.
- **US-2** As an AI engineer, I want to see a clean provider abstraction with fallback, so that I understand how to swap LLM providers without touching business logic.
- **US-3** As a reviewer, I want to see a persona-consistency evaluator and a safety gate that return structured decisions, so that I can trust the control flow.
- **US-4** As an operator, I want human approval to be explicit and auditable, so that consequential actions are never silently executed.
- **US-5** As a developer, I want a custom MCP task server with validated inputs, so that tool use is least-privilege and testable.
- **US-6** As a reviewer, I want execution history and structured logs, so that every run is traceable.
- **US-7** As a maintainer, I want bounded retries and graceful degradation, so that failures do not cascade.
- **US-8** As a security reviewer, I want a documented threat model and privacy notes, so that I can confirm no sensitive data is present.

---

## Functional Requirements

### Persona & Configuration
- **FR-001** The system shall load a persona definition from a versioned config file (JSON) containing: name, description, communication style, behavioral guidelines, explicit restrictions, response principles, and evaluation criteria. (PRD FR-01)
- **FR-002** The shipped persona shall be the fictional **Astra** (research/analysis) with synthetic data only.
- **FR-003** All credentials shall be read from environment variables or a secret manager; the repo shall contain a `.env.example` with placeholders (e.g. `YOUR_LLM_API_KEY`) and no real values. (PRD §3.2)

### LLM Provider Abstraction & Routing
- **FR-004** Provider-specific integrations shall be isolated behind a common `LLMProvider` interface (e.g. `generate_text`, `generate_json`). (PRD FR-02)
- **FR-005** The system shall ship a `MockProvider` (deterministic, offline) as the default, and an adapter for at least one real provider (e.g. an OpenAI-compatible endpoint) enabled only when its env key is present. (PRD FR-02)
- **FR-006** The router shall select a provider/model per configurable routing rules: primary, fallback, and optional task-type mapping; it shall try providers in order on failure. (PRD FR-03)
- **FR-007** Routing shall be rule-based and documented as such; the system shall not claim autonomous/intelligent routing.

### Persona Consistency Evaluation
- **FR-008** The system shall evaluate generated content against the active persona and return a structured result: `{ decision: CONSISTENT|INCONSISTENT|UNCERTAIN, score: 0..1, explanation: string }`. (PRD FR-04)
- **FR-009** Evaluation shall consider tone, style, behavioral guidelines, and explicit restrictions.
- **FR-010** LLM-based evaluation shall be treated as probabilistic; results shall be logged with the model/provider used.

### Safety Gate
- **FR-011** A safety stage shall run before any consequential action and return `{ decision: ALLOW|DENY|REQUIRE_HUMAN, score: 0..1, reasons: string[] }`. (PRD FR-05)
- **FR-012** The safety evaluator shall not reuse the same unvalidated model output that produced the content; it shall use an independent evaluator (heuristic and/or separate model call).
- **FR-013** Configurable content restrictions shall be defined in config; disallowed actions shall be rejected; decisions shall be auditable.

### MCP Integration (net-new)
- **FR-014** The system shall include a custom **MCP server (stdio)** exposing task-management tools: `create_task`, `list_tasks`, `get_task`, `update_task_status`. Completion is reserved for the execution pipeline (after safety and approval) and MUST NOT be reachable through MCP. (PRD FR-06)
- **FR-015** All MCP tool inputs shall be validated (schema + business rules); invalid inputs shall be rejected with structured errors.
- **FR-016** Tool execution shall be limited to explicitly authorized operations (allowlist); no arbitrary command execution.

### Task Management & Persistence
- **FR-017** Tasks shall have a lifecycle: `pending → in_progress → completed` and `pending|in_progress → failed`; invalid transitions shall be rejected. (PRD FR-07)
- **FR-018** Task state shall persist in SQLite via a documented schema; the DB path shall be configurable.

### Human-in-the-Loop
- **FR-019** Consequential actions (as configured) shall require explicit human approval before execution; approval decisions shall be recorded (who/when/decision). (PRD FR-08)
- **FR-020** The system shall not silently bypass approval after an execution failure.

### Execution History
- **FR-021** The system shall record structured execution records: execution_id, task_id, provider, model, component, tool invocations, validation results, approval decisions, status, and bounded retry attempts/errors. (PRD FR-09)
- **FR-022** History shall not persist secrets or unnecessary personal data.

### Error Handling & Recovery
- **FR-023** The system shall handle: provider timeout, provider unavailability, invalid model output, tool failure, persistence failure, rejected safety evaluation, and interrupted workflows. (PRD FR-10)
- **FR-024** Retries shall be bounded and configurable (max attempts, backoff); exhaustion shall transition the task to `failed` with a recorded reason.
- **FR-025** A kill-switch/stop control shall halt processing and be checked at the start of each run.

### Patterns to Demonstrate (all ~10)
- **FR-026** Provider abstraction + fallback chain.
- **FR-027** Two-stage safety gate + human queue + append-only audit.
- **FR-028** Atomic state write with lock + backup.
- **FR-029** Graph/step pipeline with conditional retry + checkpoints + human-in-the-loop interrupt.
- **FR-030** File-based locking with stale-lock detection.
- **FR-031** External-signal-only rate limiting (or documented analog).
- **FR-032** Decorator-based observability with graceful degradation.
- **FR-033** Kill switch + self-healing recovery + escalation.
- **FR-034** TTL dedup / idempotency / dead-letter with retry-at.
- **FR-035** Timezone-safe scheduling + path-traversal-safe file serving.

### Interface
- **FR-036** A CLI shall support: run a task end-to-end, inspect tasks, approve/reject pending approvals, and run a self-test.
- **FR-037** A REST API (FastAPI) shall expose the same core operations plus health/readiness and execution history.
- **FR-038** The system shall run fully offline with the mock provider; no external side effects during demos.

---

## Non-Functional Requirements

- **NFR-001** Modular architecture with clear separation of domain logic vs. infrastructure (providers, MCP, persistence).
- **NFR-002** Provider-independent core; adding a provider requires no business-logic change.
- **NFR-003** Structured input/output validation at all boundaries (Pydantic).
- **NFR-004** Secure configuration: env-only secrets; no secrets in code, logs, or history.
- **NFR-005** Least-privilege tool execution via MCP allowlist.
- **NFR-006** Structured logging (JSON) + execution history; no PII.
- **NFR-007** Automated tests (pytest) covering core workflows, safety, approval, and MCP validation.
- **NFR-008** Reproducible local setup (single command; documented Python version).
- **NFR-009** Clear documentation: README, architecture, sequence diagrams, security/privacy, limitations/non-goals.
- **NFR-010** No dependency on real personal data; synthetic data only.
- **NFR-011** No automatic publication or external side effects.
- **NFR-012** MIT license; only permissive dependencies; avoid GPL/AGPL and (preferably) LGPL.

---

## Edge Cases

- **EC-1** All providers fail → task transitions to `failed` with recorded reason; no crash.
- **EC-2** LLM returns malformed JSON → validation error handled; retry bounded; then fail gracefully.
- **EC-3** Safety evaluator unavailable → fail closed (REQUIRE_HUMAN or DENY), never auto-allow.
- **EC-4** Approval required but no human responds → task stays pending; no silent bypass; optional timeout policy.
- **EC-5** Invalid task transition (e.g. `completed → in_progress`) → rejected with structured error.
- **EC-6** MCP tool receives out-of-allowlist or invalid input → rejected; no side effect.
- **EC-7** Kill switch active → run aborts at start; no processing.
- **EC-8** SQLite locked/corrupt → structured persistence error; recovery path documented.
- **EC-9** Duplicate task submission (idempotency) → no duplicate side effects within TTL.
- **EC-10** Missing env key for real provider → auto-fallback to mock; warn, not crash.

---

## Acceptance Criteria (Given/When/Then)

- **AC-1** Given a fresh clone, When I run the setup command, Then the app starts offline with the mock provider and no external calls.
- **AC-2** Given the Astra persona config, When I submit a task, Then the system generates a proposal, evaluates consistency and safety, and records a structured execution record.
- **AC-3** Given a consequential action, When the safety gate returns REQUIRE_HUMAN, Then the task pauses for explicit approval and does not execute without it.
- **AC-4** Given the MCP server, When I call any tool with invalid input, Then it is rejected with a structured error and no state change.
- **AC-5** Given a provider failure, When all providers fail, Then retries are bounded and the task ends `failed` with a recorded reason.
- **AC-6** Given the CLI, When I run the self-test, Then all core workflows pass.
- **AC-7** Given the repo, When I scan for secrets/PII, Then none are present and `.env.example` uses placeholders only.
- **AC-8** Given the docs, When I read the README/architecture, Then they accurately reflect implemented functionality and state limitations/non-goals.

---

## Out of Scope (for this feature)

Real persona/identity/handles; private prompts; real content-mix/virality strategy; external SaaS integrations; Playwright posting to real platforms; AI-metadata stripping; Postgres/Celery/Redis; any original files or Git history; automatic publication.

---

*End of Phase 1. Awaiting approval before Phase 2 (Architecture & Technical Design).*