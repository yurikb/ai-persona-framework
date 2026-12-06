# Security & Privacy

## Threat model (demo scope)

- **Secrets exposure:** credentials must never be committed. The app reads secrets only from environment variables; `.env.example` contains placeholders. `.gitignore` excludes `.env`, `*.key`, `*.pem`, `secrets/`.
- **Prompt injection via content:** generated content is treated as untrusted; the safety gate uses an **independent** evaluator and fails closed.
- **Tool abuse:** the MCP server validates all inputs and enforces an action allowlist; no arbitrary command execution.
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