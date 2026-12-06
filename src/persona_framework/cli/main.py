"""Command-line interface."""

import argparse
import json
import sys

from ..config import get_settings
from ..persistence import task_repo
from ..pipeline.runner import Runner


def _runner() -> Runner:
    return Runner(get_settings())


def cmd_run(args) -> int:
    runner = _runner()
    task = task_repo.create_task(runner.conn, args.title, args.description, "general")
    record = runner.run_task(task.id)
    print(json.dumps(record.model_dump(mode="json"), indent=2))
    return 0


def cmd_tasks(args) -> int:
    runner = _runner()
    for task in task_repo.list_tasks(runner.conn):
        print(f"{task.id}  {task.status.value:14}  {task.title}")
    return 0


def cmd_approve(args) -> int:
    runner = _runner()
    record = runner.approve(args.task_id, args.decision == "approved", args.actor)
    print(json.dumps(record.model_dump(mode="json"), indent=2))
    return 0


def cmd_kill(args) -> int:
    from ..observability import kill_switch

    (kill_switch.activate if args.active else kill_switch.clear)()
    print("kill switch:", "active" if args.active else "cleared")
    return 0


def cmd_recover(args) -> int:
    from ..observability import recovery

    runner = _runner()
    recovered = recovery.recover_due_dead_letters(runner.conn)
    print("recovered:", recovered)
    return 0


def cmd_selftest(args) -> int:
    runner = _runner()
    task = task_repo.create_task(runner.conn, "self-test task", "verify end to end", "general")
    record = runner.run_task(task.id)
    ok = record.status in ("completed", "awaiting_approval")
    print("self-test:", "OK" if ok else "FAIL", f"({record.status})")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="persona-framework")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="create and run a task")
    run.add_argument("--title", required=True)
    run.add_argument("--description", default="")
    run.set_defaults(func=cmd_run)

    tasks = sub.add_parser("tasks", help="list tasks")
    tasks.set_defaults(func=cmd_tasks)

    approve = sub.add_parser("approve", help="approve or reject a paused task")
    approve.add_argument("task_id")
    approve.add_argument("--decision", choices=["approved", "rejected"], default="approved")
    approve.add_argument("--actor", default="cli")
    approve.set_defaults(func=cmd_approve)

    kill = sub.add_parser("kill-switch", help="activate or clear the kill switch")
    kill.add_argument("--active", action="store_true")
    kill.set_defaults(func=cmd_kill)

    recover = sub.add_parser("recover", help="re-run due dead-letter tasks")
    recover.set_defaults(func=cmd_recover)

    selftest = sub.add_parser("self-test", help="run an end-to-end self-test")
    selftest.set_defaults(func=cmd_selftest)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())