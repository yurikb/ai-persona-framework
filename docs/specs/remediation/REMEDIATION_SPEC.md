# Remediation Specification — AI Persona Framework (public edition)

Status: remediation of the existing implementation. No new product scope.
Constraints honored: independence from the private project, synthetic data only,
fictional Astra persona, no real personal data or credentials, local-demo security
limitations preserved, no production-readiness claim.

## 1. Problem statement

The documented guarantees (agentic execution, persona/safety enforcement, approval,
persistence, recovery) do not all match runtime behavior. Mechanisms exist as code
but are not integrated into execution paths. This spec defines the corrected behavior
and the integration points.

## 2. Priority 1 — Execution correctness

### 2.1 Persona decision enforcement
`Runner.run_task` must act on the persona decision:
- `CONSISTENT` → proceed to safety + tool execution.
- `INCONSISTENT` → do NOT execute tools; set task `FAILED`; record execution status
  `persona_inconsistent`; fail closed.
- `UNCERTAIN` → treat as requiring human review: create an approval checkpoint
  (`awaiting_approval`) instead of executing.

### 2.2 Approval checkpoint
When an approval is required, persist an immutable checkpoint containing:
- the exact generated `proposed_content`,
- the `PersonaEval` and `SafetyEval` that produced the decision,
- the reason (`require_human` safety or `uncertain` persona).
The checkpoint is written to the `executions` table (status `awaiting_approval`) and
mirrored atomically to `audit_dir/checkpoint-<task_id>.json` via `atomic_write`.

### 2.3 Approval validity and resume
`Runner.approve(task_id, approved, actor)` must:
- require `task.status == IN_PROGRESS`,
- require an existing `awaiting_approval` execution for that task (the pending proposal),
- reject approval of any other task/state with a typed error (HTTP 409 via API),
- on approval, resume the EXACT stored `proposed_content` (never regenerate, never use
  `task.description`),
- record the approval decision and the resumed content in a new execution record.

### 2.4 Duplicate prevention
- `run_task` is idempotent for a `COMPLETED` task: returns the existing completed record
  without re-executing.
- A `run:{task_id}` idempotency key and a `file_lock` prevent concurrent/duplicate runs.
- `approve` uses an `approve:{task_id}` idempotency key and the `awaiting_approval`
  precondition so a second approval is rejected (no repeated processing).

## 3. Priority 2 — Reliability integration

Each mechanism is integrated into a real path, with documented lifecycle, invariants,
failure modes and tests (see `docs/ARCHITECTURE.md` §Reliability):

- **Atomic writes** (`atomic_write`): checkpoint mirror + audit durability.
- **File locking** (`file_lock`): serializes `run_task`/`approve` per database.
- **Idempotency** (`idempotency`): run/approve dedup keys.
- **Dead-letter** (`dead_letter`): enqueued on retry exhaustion; `retry_eligible()`
  exposes due rows; integrated via `recover`.
- **Recovery** (`recovery`): `run_task` recovers a stale `IN_PROGRESS` task to `PENDING`
  before running; `recover` CLI/API re-runs due dead-letter rows.
- **Rate limiting** (`ratelimit`): external-signal limiter checked at `run_task` entry;
  active limit fails closed.

## 4. Priority 3 — Safety and provider behavior

- Mock provider is explicitly deterministic and marked `is_mock = True`; it is NOT a
  valid real safety evaluation.
- When a production provider is configured, safety/persona routes do NOT fall back to
  mock. A production failure therefore fails closed (never an apparently-successful real
  evaluation).
- `SafetyGate` returns `REQUIRE_HUMAN` when the serving provider is mock while a real
  provider was expected.
- Fail-closed preserved for evaluator unavailability, malformed output, timeouts.
- `base.complete_json` normalizes JSON/validation errors to `ModelOutputError`.

## 5. Priority 4 — Tests (integration + regression)

Added scenarios: persona inconsistency, approval rejection, approval of unrelated/
non-pending task, approval after checkpoint persistence, restart/recovery mid-run,
duplicate execution, provider failure/exhaustion, dead-letter retry eligibility,
concurrent state updates (lock contention), kill switch during execution, safety
ALLOW/DENY/REQUIRE_HUMAN, malformed output, provider timeout, evaluator failure.

## 6. Priority 5 — Documentation + CI

README, ARCHITECTURE, SEQUENCES, SECURITY, CASE_STUDY aligned to verified behavior.
`docs/PUBLICATION_CHECKLIST.md` removed. Optional vs mandatory dependencies clarified.
GitHub Actions CI runs the test suite.

## 7. Deliverables

1. This specification.
2. Updated implementation.
3. Regression/integration tests.
4. Updated architecture + sequence diagrams.
5. Updated README + case study.
6. Final audit report (`docs/REMEDIATION_REPORT.md`).

## 8. Non-goals

No new features, no scope expansion, no production-readiness claim, no publish/push.