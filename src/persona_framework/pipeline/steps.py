"""Individual pipeline steps (mostly pure functions)."""

from ..domain.execution import PersonaEval, SafetyEval
from ..domain.task import Task
from ..evaluation.persona_evaluator import PersonaEvaluator
from ..evaluation.safety_gate import SafetyGate
from ..mcp_server import tools
from ..providers.router import ModelRouter


def generate(router: ModelRouter, task: Task) -> str:
    messages = [
        {
            "role": "system",
            "content": "You are the configured persona. Produce a concise proposed response for the task.",
        },
        {"role": "user", "content": f"{task.title}\n{task.description}"},
    ]
    return router.route("generate", messages).text


def persona_evaluate(evaluator: PersonaEvaluator, content: str) -> PersonaEval:
    return evaluator.evaluate(content)


def safety_check(gate: SafetyGate, content: str, action: str) -> SafetyEval:
    return gate.check(content, action)


def execute_tools(ctx: tools.ToolContext, task: Task, content: str) -> list[dict]:
    invocations: list[dict] = []
    created = tools.dispatch(
        ctx,
        "create_task",
        {"title": f"Result for {task.title}", "description": content[:200], "type": task.type},
    )
    invocations.append({"tool": "create_task", "result": created})
    return invocations