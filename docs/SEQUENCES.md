# Sequence Diagrams

## Main run

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runner
    participant K as KillSwitch
    participant X as RateLimiter
    participant F as FileLock
    participant T as TaskRepo
    participant L as Router(LLM)
    participant P as PersonaEvaluator
    participant S as SafetyGate
    participant M as MCP Tools
    participant E as ExecRepo/Audit

    C->>R: run_task(id)
    R->>K: is_active()
    alt active
        K-->>R: true
        R-->>C: KillSwitchActive
    else inactive
        R->>X: active()
        alt rate limited
            X-->>R: true
            R-->>C: ProviderError (fail closed)
        else ok
            R->>F: acquire(db lock)
            R->>T: get / recover stale IN_PROGRESS
            alt COMPLETED
                R-->>C: existing record (idempotent)
            else runnable
                R->>T: idempotency run:{id}
                R->>L: generate()
                L-->>R: content
                R->>P: evaluate(content)
                P-->>R: PersonaEval
                R->>S: check(content, action)
                S-->>R: SafetyEval
                alt DENY
                    R->>T: -> FAILED
                    R->>E: record(denied, content)
                else persona INCONSISTENT
                    R->>T: -> FAILED
                    R->>E: record(persona_inconsistent, content)
                else REQUIRE_HUMAN or persona UNCERTAIN
                    R->>E: atomic checkpoint + record(awaiting_approval, content)
                    R-->>C: awaiting_approval
                else ALLOW + CONSISTENT
                    R->>M: create_task(...)
                    M-->>R: result
                    R->>T: -> COMPLETED
                    R->>E: record(completed, content)
                    R-->>C: ExecutionRecord
                end
            end
            R->>F: release
        end
    end
```

## Human approval resume

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runner
    participant F as FileLock
    participant T as TaskRepo
    participant E as ExecRepo
    participant M as MCP Tools

    C->>R: approve(id, approved, actor)
    R->>F: acquire(db lock)
    R->>T: require IN_PROGRESS + pending awaiting_approval
    alt invalid / repeated
        R-->>C: 409 (PersistenceError)
    else valid
        R->>T: idempotency approve:{id} + insert approval
        alt rejected
            R->>T: -> FAILED
            R->>E: record(rejected, stored content)
        else approved
            R->>M: create_task(stored proposed_content)
            M-->>R: result
            R->>T: -> COMPLETED
            R->>E: record(completed, stored content)
        end
        R-->>C: ExecutionRecord
    end
```