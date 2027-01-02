"""Worktree-local authority for session-driven Workshop actions."""

import json
import time

from . import checks
from .repository import Stop, atomic, encode, file_hash, fingerprint, git, now, read, require, safe
from .specs import policy_files
from .workflow import Workflow, workflow_status


OPERATIONS = {
    "assess", "publish", "spec-review", "start", "baseline", "verify", "review",
    "escalate", "block", "recover", "clarify", "session", "deliver",
}
READ_ONLY = {"list", "history", "status", "next", "preview", "template"}


def grant_path(repo):
    return safe(repo.local / "dark" / (fingerprint(repo.branch) + ".json"))


def policy(repo):
    rules = json.loads(read(repo.local / "dark-policy.json"))
    require(
        isinstance(rules, dict)
        and set(rules) - {"runner"} == {"paths", "operations", "expires", "max_actions"},
        "Expected dark policy paths, operations, expires and max_actions",
    )
    for name in ("expires", "max_actions"):
        require(type(rules[name]) is int and rules[name] > 0, f"Invalid {name}")
    require(time.time() < rules["expires"], "Dark authorization expired")
    for name in ("paths", "operations"):
        values = rules[name]
        require(
            isinstance(values, list) and values
            and all(isinstance(item, str) and item.strip() for item in values),
            f"Invalid dark {name}",
        )
    require(set(rules["operations"]) <= OPERATIONS, "Unsupported dark operation")
    if "deliver" in rules["operations"]:
        require({"session", "verify", "review"} <= set(rules["operations"]),
                "Delivery requires session, verify and review")
    if "runner" in rules:
        require(rules["runner"] == "copilot-chat" and "session" in rules["operations"],
                "Expected copilot-chat runner with the session operation")
    for name in rules["paths"]:
        parts = name.split("/")
        require(
            not set(parts).intersection({"", ".", "..", ".git", ".workshop"})
            and "\\" not in name and ":" not in name,
            f"Invalid dark path: {name}",
        )
        safe(repo.root / name)
    return rules


def scope(repo, commit=None):
    rules = policy(repo)
    state = repo.current()
    intent = state["approvals"]["intent"]
    require(intent and file_hash(repo.folder / state["slug"] / "intent.md") == intent,
            "Approved intent changed")
    base = state["base_commit"]
    require(
        git("rev-parse", "HEAD") in (base, commit)
        and git("rev-parse", "refs/heads/" + state["base"]) == base,
        "Initiative head or base changed",
    )
    destinations = git("remote", "get-url", "--push", "--all", "origin").splitlines()
    require(len(destinations) == 1 and destinations[0], "Expected one origin push URL")
    return {
        "repository": str(repo.root), "branch": repo.branch, "base": state["base"],
        "base_commit": base, "intent": intent, "slug": state["slug"],
        "destination": fingerprint(destinations[0]),
        "origin": fingerprint(git("remote", "get-url", "--all", "origin")),
        "policy": rules,
        "standards": fingerprint(policy_files(repo.root)),
        "checks": fingerprint(checks.suite(repo)),
    }


def check_paths(repo, allowed):
    # Check the index separately: a worktree edit can mask a staged change.
    for output in (
        git("diff", "--cached", "--no-renames", "--name-only", "-z", "HEAD", "--", ":/"),
        git("diff", "--no-renames", "--name-only", "-z", "--", ":/"),
        git("ls-files", "--full-name", "-zo", "--exclude-standard", "--", ":/",
            ":(exclude,top).workshop"),
    ):
        for name in filter(None, output.split("\0")):
            require(
                any(name == item or name.startswith(item + "/") for item in allowed),
                f"Outside dark scope: {name}",
            )
            safe(repo.root / name)


def check_host(repo, grant):
    if grant["scope"]["policy"].get("runner") == "copilot-chat":
        return
    # Only the enforcing host may provision or revoke this acknowledgement.
    path = safe(repo.local / "dark-host.json")
    require(path.is_file() and json.loads(read(path)) == grant["approval"],
            "Host restrictions not confirmed for this scope")


def consent(flow, args):
    repo = flow.repo
    path = grant_path(repo)
    require(not path.exists(), "Dark authorization already recorded")
    current = scope(repo)
    state = flow.state
    require("dark" not in state, "Missing previous dark authorization record")
    require(not state["active"] and not state["completed"]
            and not state.get("authorized_milestone") and not state.get("suspended")
            and set(state["drafts"]) == {"intent"} and not state.get("assessment"),
            "Authorize dark mode immediately after intent approval")
    check_paths(repo, [])
    token = fingerprint(current)
    grant = {"scope": current, "approval": token}
    if args.action == "preview":
        return grant
    require(args.approval == token, "Preview changed; obtain fresh authorization")
    check_host(repo, grant)
    grant.update(authorized=now(), actions=[])
    atomic(path, encode(grant))
    flow.state["dark"] = token
    flow.save("dark-authorized", approval=token)
    return grant


def revalidate(repo):
    if not repo.branch.startswith("workshop/"):
        return None
    path = grant_path(repo)
    if not path.exists():
        require(
            not any(s["branch"] == repo.branch and "dark" in s for s in repo.records()),
            "Missing dark authorization record",
        )
        return None
    grant = json.loads(read(path))
    current = scope(repo, grant.get("delivery", {}).get("commit"))
    require(grant["scope"] == current and fingerprint(current) == grant["approval"],
            "Dark authorization scope changed")
    check_host(repo, grant)
    check_paths(repo, current["policy"]["paths"])
    return grant


def reserve(repo, grant, cmd, **details):
    rules = grant["scope"]["policy"]
    require(len(grant["actions"]) < rules["max_actions"], "Dark action budget exhausted")
    grant["actions"].append({"command": cmd, "time": now(), **details})
    atomic(grant_path(repo), encode(grant))


def assignment(action):
    if action.startswith("define_"):
        return "publish"
    if action == "review_begin":
        return "review"
    if action.startswith("recover_") or action.endswith("_candidate"):
        return "recover"
    return "spec-review" if action == "spec_review" else action


def advance(repo, grant, resume):
    rules = grant["scope"]["policy"]
    require("session" in rules["operations"], "Session operation not granted")
    require(repo.current().get("dark") == grant["approval"], "Incomplete dark consent")
    prior = grant.get("dispatch")
    if grant.get("stop"):
        require(resume, grant["stop"])
    grant.pop("stop", None)
    while True:
        info = workflow_status(repo, context=True)
        decision = info["decision"]
        action = decision["action"]
        if prior and prior["progress"] == decision.get("progress"):
            require(resume and not prior.get("submitted"), "No workflow progress")
        if action in ("approve_proposal", "approve_policy", "authorize"):
            require("start" in rules["operations"], "Implementation not granted")
            flow = Workflow(repo)
            require(not flow.state.get("suspended"), "Escalated scope needs human review")
            reserve(repo, grant, action, revision=info["revisions"]["tasks"],
                    milestone=decision.get("milestone"))
            if action == "authorize":
                flow.authorize(decision["milestone"])
            elif action == "approve_policy":
                flow.approve("policy", info["policy"])
            else:
                flow.approve("proposal", decision["revision"])
            continue
        grant.pop("dispatch", None)
        if action == "complete":
            if "deliver" in rules["operations"]:
                from .delivery import advance_delivery

                advance_delivery(repo, grant, info, resume)
            else:
                atomic(grant_path(repo), encode(grant))
        else:
            require(not decision["requires_human_input"] and decision["specialist"],
                    decision["reason"])
            require(action not in ("review_verdict", "review_interrupt") or resume,
                    "Unfinished review; resume to interrupt it")
            if action in ("review_verdict", "review_interrupt"):
                reserve(repo, grant, "review", verdict="interrupt")
                Workflow(repo).review("interrupt", "Session interrupted", [])
                continue
            operation = assignment(action)
            require(operation in rules["operations"], f"Operation not granted: {operation}")
            # A reviewer must be able to both open and close its round.
            needed = 3 if action == "review_begin" else 2
            require(len(grant["actions"]) + needed <= rules["max_actions"],
                    "Insufficient dark action budget for handoff")
            grant["dispatch"] = {"action": action, "progress": decision["progress"]}
            reserve(repo, grant, "session", **grant["dispatch"])
        info["session"] = {
            "runner": rules.get("runner", "host"),
            "used": len(grant["actions"]), "limit": rules["max_actions"],
            "paths": rules["paths"], "expires": rules["expires"], "credits": None,
        }
        return info


def pause(repo, reason):
    require(reason.strip(), "Explain why the session stopped")
    path = grant_path(repo)
    grant = json.loads(read(path))
    require("session" in grant["scope"]["policy"]["operations"], "No session grant")
    grant["stop"] = reason
    atomic(path, encode(grant))
    return {"stop": reason}


def step(repo, resume):
    path = grant_path(repo)
    require(path.is_file(), "No dark authorization on this branch")
    try:
        grant = revalidate(repo)
        require(grant, "No dark authorization on this branch")
        return advance(repo, grant, resume)
    except (Stop, OSError, ValueError, KeyError, TypeError) as error:
        # Reload so a stop never refunds actions already reserved on disk.
        grant = json.loads(read(path))
        grant["stop"] = str(error)
        atomic(path, encode(grant))
        raise


def guard(repo, args):
    cmd = args.command
    if cmd in READ_ONLY or (cmd == "check" and args.action == "list"):
        return
    grant = revalidate(repo)
    if grant is None:
        require(not args.dark, "No dark authorization on this branch")
        return
    require(repo.current().get("dark") == grant["approval"], "Incomplete dark consent")
    rules = grant["scope"]["policy"]
    require(cmd in rules["operations"], f"Operation not granted: {cmd}")
    if "session" in rules["operations"]:
        pending = grant.get("dispatch")
        require(pending and not grant.get("stop"), "No active dark assignment")
        action = pending["action"]
        decision = Workflow(repo).status()["decision"]
        closing = (action == "review_begin" and cmd == "review"
                   and decision["action"] in ("review_verdict", "review_interrupt"))
        editing_candidate = (action in ("recover_milestones", "recover_architecture",
                                        "recover_tasks") and decision["action"] == action)
        require(closing or (not pending.get("submitted") and
                            (editing_candidate or decision.get("progress") == pending["progress"])),
                "Stale dark assignment")
        allowed = {assignment(action)}
        if action.startswith("define_"):
            allowed.add("clarify")
        if action == "verify":
            allowed.add("block")
        require(cmd in allowed, "Command outside current assignment")
        if cmd == "publish":
            require(action == f"define_{args.stage}", "Wrong planning stage")
        if cmd == "recover" and args.action == "begin":
            require(args.managed, "Dark recovery requires managed review")
        pending["submitted"] = True
    reserve(repo, grant, cmd)
