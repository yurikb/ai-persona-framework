# Remediation Audit Report

Scope: align documented guarantees with actual behavior. No new product scope.
No publish/push performed.

## 1. Implemented changes

### Priority 1 — Execution correctness
- `Runner.run_task` now enforces persona decisions:
  - `CONSISTENT` → proceed; `INCONSISTENT` → fail closed (`persona_inconsistent`, task FAILED);
  - `UNCERTAIN` → approval checkpoint (`awaiting_approval`).
- Approval checkpoints persist the exact `proposed_content` plus `PersonaEval`/`SafetyEval`
  in the `executions` table and atomically to `audit_dir/checkpoint-<task_id>.json`.
- `Runner.approve` requires `IN_PROGRESS` + a persisted `awaiting_approval` execution;
  resumes the exact stored proposal (never `task.description`); rejects unrelated/
  non-pending/replayed approvals with a typed error (API 409).
- Duplicate execution prevented: `COMPLETED` re-run returns the existing record;
  `run:{id}` idempotency + `file_lock` guard concurrent runs; `approve:{id}` idempotency
  + precondition prevent repeated approval processing.
- `approval_timeout_s` now enforced: a pending checkpoint older than the timeout auto-rejects
  (`approval_expired`, task FAILED); `0` disables.
- MCP task tools restricted: `complete_task` removed and `update_task_status(completed)`
  rejected, so task management cannot bypass safety/approval.

### Priority 2 — Reliability integration (now wired into real paths)
- `atomic_write`: approval checkpoints + audit mirror.
- `file_lock`: serializes `run_task`/`approve` per database.
- `idempotency`: run/approve dedup keys.
- `dead_letter`: enqueued on exhaustion; `retry_eligible()` exposes due rows (fixed to honor `base_delay`).
- `recovery`: stale `IN_PROGRESS` recovered at run start; `recover_due_dead_letters()`
  resets due DLQ tasks (CLI `recover`, API `/admin/recover`).
- `ratelimit`: external-signal limiter checked at run entry (fails closed).

### Priority 3 — Safety & provider behavior
- `MockProvider.is_mock = True`; documented as not a real safety evaluation.
- With a real provider configured, safety/persona routes never fall back to mock;
  production failure fails closed. `SafetyGate(allow_mock=False)` returns `REQUIRE_HUMAN`
  when served by mock.
- `base.complete_json` normalizes malformed JSON / schema errors to `ModelOutputError`.
- Fail-closed preserved for evaluator unavailability, malformed output, timeouts.

### Priority 4 — Tests
- Added `test_persona_enforcement.py`, `test_approval_flow.py`, `test_reliability.py`,
  `test_provider_safety.py` covering all requested scenarios.

### Priority 5 — Docs & CI
- README, ARCHITECTURE (reliability table), SEQUENCES, SECURITY, CASE_STUDY updated.
- `docs/PUBLICATION_CHECKLIST.md` removed.
- `.github/workflows/ci.yml` runs the suite on Python 3.11/3.12.
- Spec: `docs/specs/remediation/REMEDIATION_SPEC.md`.

## 2. Tests executed and results

- `python -m pytest -q` → **52 passed** (was 22).
- CLI `self-test` → OK (completed).
- API smoke (TestClient): run → completed with `proposed_content`; `/admin/recover` → `{"recovered": []}`; unknown task → 404.
- Full flow (clean env): create → run (UNCERTAIN) → checkpoint → approve → resume exact proposal → audit events `[awaiting_approval, completed]`.
- Bypass checks: MCP `complete_task` and `update_task_status(completed)` blocked; API approve on non-pending task → 409.

## 3. Known limitations

- Local demo only; no auth, restricted CORS; not production-hardened.
- LLM evaluation is probabilistic; mock is deterministic and not a real control.
- MCP server requires the optional `mcp` package.
- Rate limiter is process-local and driven only by external signals.

## 4. Remaining technical debt

- No real provider integration test (no credentials by design); openai path covered only via fail-closed tests.
- `audit_log` append is not fsync'd per line (atomic_write covers checkpoints, not the JSONL tail).
- No schema migration/versioning for the SQLite tables beyond `CREATE TABLE IF NOT EXISTS`.

## 5. Features implemented but not integrated

- `observability/logging.trace` decorator exists but is not applied to pipeline steps.
- `observability/recovery.escalate` is a log-only hook (no real escalation channel).
- `Route.model` override is supported but unused by default routes.

## 6. Constraints honored

Independence from the private project preserved; synthetic data + fictional Astra only;
no real personal data or credentials; local-demo limitations explicit; no production-readiness
claim; no publish/push/visibility change.

## 7. Final release-blocker pass

- Fixed `run_task` lifecycle: an `IN_PROGRESS` task with a persisted `awaiting_approval`
  record is returned as-is (never reset/re-executed); only `approve()` resumes the stored
  proposal. Genuine interruptions (no pending approval) still recover, with the stale
  `run:{id}` idempotency key cleared.
- Regression tests added (`tests/test_pending_approval_recovery.py`): second run while
  awaiting does not regenerate/execute; recovery does not reset pending; original proposal
  unchanged; approve-after-restart resumes the exact proposal; genuine interrupt recovers;
  API `/tasks/{id}/run` returns the pending record (200) or 409 without bypass.
- Packaging aligned: `mcp` moved to optional extras (`[mcp]`) in `pyproject.toml` and
  commented optional in `requirements.txt`; README documents `pip install mcp`.
- Suite: 52 passed. CLI self-test OK. API pending-approval regression verified.