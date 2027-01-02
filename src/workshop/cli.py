"""Workshop command-line entry point."""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from . import checks, dark
from .repository import Repository, Stop, encode, read, require
from .specs import STAGES, template
from .workflow import Workflow, workflow_status


def parser():
    root = argparse.ArgumentParser(prog="workshop", description=__doc__)
    root.add_argument("--version", action="version", version=version("workshop-cli"))
    root.add_argument("--dark", action="store_true", help="Require dark authority for writes")
    commands = root.add_subparsers(dest="command", required=True)
    consent = commands.add_parser("dark", help="Preview or authorize bounded session work")
    actions = consent.add_subparsers(dest="action", required=True)
    actions.add_parser("preview")
    actions.add_parser("authorize").add_argument("approval")
    accept = actions.add_parser("accept", help="Record independent final acceptance")
    accept.add_argument("revision")
    for field in ("evidence", "decisions", "risks"):
        accept.add_argument(f"--{field}", required=True)
    reject = actions.add_parser("reject", help="Stop delivery on an unmet intent")
    reject.add_argument("revision")
    reject.add_argument("--reason", required=True)
    actions.add_parser("pause", help="Record a session interruption").add_argument(
        "--reason", required=True
    )
    step = actions.add_parser("step", help="Reserve the next isolated session assignment")
    step.add_argument("--resume", action="store_true", help="Resume after an interruption")
    commands.add_parser("init", help="Install skills under .agents/skills")
    commands.add_parser("update", help="Update unmodified managed skills")
    commands.add_parser("list", help="List initiatives in this checkout")
    status = commands.add_parser(
        "status", help="Show revisions and the next action on this branch"
    )
    commands.add_parser("history", help="Show recorded workflow events")
    next_action = commands.add_parser("next", help="Show the current workflow decision")
    for command in (status, next_action):
        command.add_argument(
            "--feedback", action="store_true", help="Request QA for completed work"
        )
    next_action.add_argument(
        "--since", help="Stop if the previous automatic decision has not progressed"
    )
    next_action.add_argument(
        "--context", action="store_true", help="Include status and relevant history"
    )
    draft = commands.add_parser(
        "template", help="Preview a new document with numbered entries"
    )
    draft.add_argument("stage", choices=STAGES[1:])
    draft.add_argument("--count", type=int, default=1)
    draft.add_argument("--milestone", type=int)
    commands.add_parser(
        "resume", help="Resume paused planning or review after human intervention"
    ).add_argument("--reason", required=True)
    commands.add_parser(
        "clarify", help="Pause automatic planning for a necessary decision"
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
    assess = commands.add_parser("assess", help="Record evidence for the approved intent")
    assess.add_argument("revision")
    assess.add_argument("--reason", required=True)
    assess.add_argument("--risk", action="append", default=[])
    for flag in ("clear", "isolated", "existing-pattern", "known-check"):
        assess.add_argument("--" + flag, action="store_true")
    commands.add_parser(
        "escalate", help="Suspend Lightweight work and require Full planning"
    ).add_argument("--reason", required=True)
    for name, help_text in (
        ("preview", "Fingerprint a proposed specification from stdin without saving"),
        ("publish", "Save an approved intent or a previewed planning draft"),
    ):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("stage", choices=(*STAGES, "lightweight"))
        sub.add_argument("--title", help="New initiative title (intent only)")
        sub.add_argument("--base")
        sub.add_argument("--jira")
        if name == "publish":
            sub.add_argument(
                "--approval", required=True, help="Exact preview fingerprint"
            )
    approve = commands.add_parser(
        "approve", help="Record human approval of an exact revision"
    )
    approve.add_argument("stage", choices=("intent", "proposal", "policy"))
    approve.add_argument("revision")
    reject = commands.add_parser("reject", help="Return a reviewed proposal to Refine")
    reject.add_argument("revision")
    reject.add_argument("--reason", required=True)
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
        ("authorize", "Record explicit implementation permission for one milestone"),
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
    recover.add_argument(
        "action", choices=("begin", *STAGES[1:], "ready", "pass", "reject", "interrupt")
    )
    recover.add_argument(
        "--managed", action="store_true", help="Track specialist stages on begin"
    )
    recover.add_argument("revision", nargs="?")
    recover.add_argument("--reason", required=True)
    return root


def dispatch(repo, args):
    cmd = args.command
    if cmd == "dark":
        if args.action in ("accept", "reject"):
            from .delivery import verdict

            return verdict(repo, args)
        if args.action == "pause":
            return dark.pause(repo, args.reason)
        if args.action == "step":
            return dark.step(repo, args.resume)
        return dark.consent(Workflow(repo), args)
    dark.guard(repo, args)
    if cmd in ("init", "update"):
        return repo.install(cmd == "update")
    if cmd == "list":
        return [
            {k: record[k] for k in ("slug", "branch", "completed")}
            for record in repo.records()
        ]
    if cmd == "new":
        return repo.new(args.title, read(args.intent), args.jira, args.base)
    if cmd in ("preview", "publish"):
        approval = args.approval if cmd == "publish" else None
        if args.stage == "intent":
            require(args.title, "Supply --title for the new initiative")
            return repo.submit_intent(
                args.title, args.content, args.jira, args.base, approval
            )
        require(
            not (args.title or args.base or args.jira), "Branch options require intent"
        )
        return Workflow(repo).submit(args.stage, args.content, approval)
    if cmd == "check":
        return checks.configure(repo, args)
    if cmd in ("status", "next"):
        context = cmd == "next" and args.context
        status = workflow_status(repo, feedback=args.feedback, context=context)
        if cmd == "status":
            return status
        decision = status["decision"]
        require(
            args.since is None or args.since != decision.get("progress"),
            f"No workflow progress on {decision['action']}; inspect the specialist result and history before retrying",
        )
        return status if context else decision
    flow = Workflow(repo)
    if cmd == "escalate":
        return flow.escalate(args.reason)
    if cmd == "assess":
        return flow.assess(
            args.revision, args.reason, args.risk,
            clear=args.clear, isolated=args.isolated,
            existing_pattern=args.existing_pattern, known_check=args.known_check,
        )
    if cmd == "template":
        return template(flow.folder, args.stage, args.count, args.milestone)
    if cmd == "history":
        return flow.state["events"]
    if cmd == "resume":
        return flow.resume(args.reason)
    if cmd == "clarify":
        return flow.clarify(args.reason)
    if cmd == "approve":
        return flow.approve(args.stage, args.revision)
    if cmd == "reject":
        return flow.reject(args.revision, args.reason)
    if cmd == "spec-review":
        return flow.spec_review(args.verdict, args.revision, args.reason)
    if cmd in ("authorize", "start", "policy-review"):
        require(
            args.milestone is None or args.milestone > 0,
            "Use a positive milestone number",
        )
        number = f"{args.milestone:02}" if args.milestone else None
        if cmd == "authorize":
            return flow.authorize(number)
        return flow.start(number, cmd == "policy-review")
    if cmd in ("baseline", "verify"):
        return flow.verify(cmd == "baseline")
    if cmd == "review":
        return flow.review(args.verdict, args.reason, args.affected)
    if cmd == "block":
        return flow.block(args.reason)
    if cmd == "recover":
        return flow.recover(args.action, args.revision, args.reason, args.managed)
    raise Stop(f"Unknown command: {cmd}")


def main():
    args = parser().parse_args()
    try:
        if args.command in ("preview", "publish"):
            args.content = sys.stdin.buffer.read().decode("utf-8")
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
