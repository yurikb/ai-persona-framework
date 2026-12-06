# Sequence Diagrams

## Main run

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runner
    participant K as KillSwitch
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
        R->>T: PENDING -> IN_PROGRESS
        R->>L: generate()
        L-->>R: content
        R->>P: evaluate(content)
        P-->>R: PersonaEval
        R->>S: check(content, action)
        S-->>R: SafetyEval
        alt DENY
            R->>T: -> FAILED
            R->>E: record(denied)
        else REQUIRE_HUMAN
            R->>E: record(awaiting_approval)
            R-->>C: awaiting_approval
        else ALLOW
            R->>M: create_task(...)
            M-->>R: result
            R->>T: -> COMPLETED
            R->>E: record(completed)
            R-->>C: ExecutionRecord
        end
    end
```

## Human approval resume

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runner
    participant T as TaskRepo
    participant M as MCP Tools
    participant E as ExecRepo/Audit

    C->>R: approve(id, approved, actor)
    R->>T: insert approval decision
    alt rejected
        R->>T: -> FAILED
        R->>E: record(rejected)
    else approved
        R->>M: create_task(...)
        M-->>R: result
        R->>T: -> COMPLETED
        R->>E: record(completed)
    end
    R-->>C: ExecutionRecord
```