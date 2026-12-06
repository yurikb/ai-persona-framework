# Security & Privacy

## Threat model (demo scope)

- **Secrets exposure:** credentials must never be committed. The app reads secrets only from environment variables; `.env.example` contains placeholders. `.gitignore` excludes `.env`, `*.key`, `*.pem`, `secrets/`.
- **Prompt injection via content:** generated content is treated as untrusted; the safety gate uses an **independent** evaluator and fails closed.
- **Mock is not a real control:** the deterministic mock provider is explicitly marked `is_mock` and is never accepted as a real safety evaluation when a production provider is configured. A production-provider failure does not silently fall back to mock for safety/persona; it fails closed.
- **Approval binding:** an approval is valid only for a task that is `IN_PROGRESS` with a persisted `awaiting_approval` checkpoint, and resumes the exact stored proposal. Replayed or unrelated approvals are rejected (HTTP 409).
- **Tool abuse:** the MCP server validates all inputs and enforces an action allowlist; completion is reserved for the pipeline, so MCP cannot mark a task completed or bypass safety/approval. No arbitrary command execution.
- **PII:** only synthetic data is used; no real personal data is stored or logged.
- **Network exposure:** the API is a local demo with restricted CORS and no authentication; not for production.

## Data handling

- Execution history stores no secrets and no unnecessary personal data.
- Audit log is append-only JSONL.
- State writes are atomic with backup and lock.

## Recommendations for production (non-goals here)

Add authentication, authorization, secret manager integration, rate limiting at the edge, and a real safety policy. LLM-based evaluation is probabilistic and must not be the sole control for high-impact actions.

## Dependency posture

MIT-licensed project; only permissive dependencies (MIT/BSD/Apache-2.0). No GPL/AGPL.