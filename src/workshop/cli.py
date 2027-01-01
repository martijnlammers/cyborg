"""Workshop command-line entry point."""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from . import checks
from .repository import Repository, Stop, encode, read, require
from .specs import STAGES, template
from .workflow import Workflow


def parser():
    root = argparse.ArgumentParser(prog="workshop", description=__doc__)
    root.add_argument("--version", action="version", version=version("workshop-cli"))
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Install skills under .agents/skills")
    commands.add_parser("update", help="Update unmodified managed skills")
    commands.add_parser("list", help="List initiatives in this checkout")
    commands.add_parser(
        "status", help="Show revisions and the next action on this branch"
    )
    commands.add_parser("history", help="Show recorded workflow events")
    draft = commands.add_parser(
        "template", help="Preview a new document with numbered entries"
    )
    draft.add_argument("stage", choices=STAGES[1:])
    draft.add_argument("--count", type=int, default=1)
    draft.add_argument("--milestone", type=int)
    commands.add_parser(
        "resume", help="Resume an incomplete review after human intervention"
    ).add_argument("--reason", required=True)
    new = commands.add_parser("new", help="Create a branch for an approved intent")
    new.add_argument("title")
    new.add_argument(
        "--intent",
        required=True,
        type=Path,
        help="Approved Markdown file outside the worktree",
    )
    new.add_argument("--jira")
    new.add_argument("--base")
    approve = commands.add_parser(
        "approve", help="Record human approval of an exact revision"
    )
    approve.add_argument("stage", choices=(*STAGES, "policy"))
    approve.add_argument("revision")
    spec = commands.add_parser(
        "spec-review", help="Record the specification reviewer verdict"
    )
    spec.add_argument("verdict", choices=("ready", "changes", "incomplete"))
    spec.add_argument("revision")
    spec.add_argument("--reason", required=True)
    check = commands.add_parser(
        "check", help="Manage trusted local commands"
    ).add_subparsers(dest="action", required=True)
    check.add_parser("list")
    check.add_parser("remove").add_argument("name")
    add = check.add_parser("add")
    add.add_argument("--timeout", type=int, default=300)
    add.add_argument("--expect", help="Required literal output")
    add.add_argument("name")
    add.add_argument("argv", nargs="+")
    for command, help_text in (
        ("start", "Select the next task and capture the worktree"),
        ("policy-review", "Recheck a completed milestone"),
    ):
        sub = commands.add_parser(command, help=help_text)
        sub.add_argument(
            "milestone", type=int, nargs="?" if command == "start" else None
        )
    commands.add_parser("baseline", help="Run trusted checks before implementation")
    commands.add_parser("verify", help="Run trusted checks and record review evidence")
    review = commands.add_parser(
        "review", help="Reserve a review round or record its verdict"
    )
    review.add_argument(
        "verdict", choices=("begin", "pass", "changes", "incomplete", "interrupt")
    )
    review.add_argument("--reason", default="")
    review.add_argument("--affected", nargs="+", default=[])
    commands.add_parser("block", help="Record a technical blocker").add_argument(
        "--reason", required=True
    )
    recover = commands.add_parser(
        "recover", help="Stage and review a recovery candidate"
    )
    recover.add_argument("action", choices=("begin", "pass", "reject", "interrupt"))
    recover.add_argument("revision", nargs="?")
    recover.add_argument("--reason", required=True)
    return root


def dispatch(repo, args):
    cmd = args.command
    if cmd in ("init", "update"):
        return repo.install(cmd == "update")
    if cmd == "list":
        return [
            {k: record[k] for k in ("slug", "branch", "completed")}
            for record in repo.records()
        ]
    if cmd == "new":
        return repo.new(args.title, read(args.intent), args.jira, args.base)
    if cmd == "check":
        return checks.configure(repo, args)
    flow = Workflow(repo)
    if cmd == "status":
        return flow.status()
    if cmd == "template":
        return template(flow.folder, args.stage, args.count, args.milestone)
    if cmd == "history":
        return flow.state["events"]
    if cmd == "resume":
        return flow.resume(args.reason)
    if cmd == "approve":
        return flow.approve(args.stage, args.revision)
    if cmd == "spec-review":
        return flow.spec_review(args.verdict, args.revision, args.reason)
    if cmd in ("start", "policy-review"):
        require(
            args.milestone is None or args.milestone > 0,
            "Use a positive milestone number",
        )
        number = f"{args.milestone:02}" if args.milestone else None
        return flow.start(number, cmd == "policy-review")
    if cmd in ("baseline", "verify"):
        return flow.verify(cmd == "baseline")
    if cmd == "review":
        return flow.review(args.verdict, args.reason, args.affected)
    if cmd == "block":
        return flow.block(args.reason)
    if cmd == "recover":
        return flow.recover(args.action, args.revision, args.reason)
    raise Stop(f"Unknown command: {cmd}")


def main():
    args = parser().parse_args()
    try:
        repo = Repository()
        with repo.locked():
            result = dispatch(repo, args)
        print(encode(result), end="")
        if args.command in ("baseline", "verify") and not result["result"]["passed"]:
            return 1
        return 0
    except (Stop, OSError, ValueError, KeyError, TypeError) as error:
        print(f"workshop: {error}", file=sys.stderr)
        return 2
