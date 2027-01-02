"""Worktree-local authority for session-driven Workshop actions."""

import json
import time

from . import checks
from .repository import atomic, encode, file_hash, fingerprint, git, now, read, require, safe
from .specs import policy_files


OPERATIONS = {
    "assess", "publish", "spec-review", "start", "baseline", "verify", "review",
    "escalate", "block", "recover", "clarify",
}
READ_ONLY = {"list", "history", "status", "next", "preview", "template"}


def grant_path(repo):
    return safe(repo.local / "dark" / (fingerprint(repo.branch) + ".json"))


def policy(repo):
    rules = json.loads(read(repo.local / "dark-policy.json"))
    require(
        isinstance(rules, dict)
        and set(rules) == {"paths", "operations", "expires", "max_actions"},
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
    for name in rules["paths"]:
        parts = name.split("/")
        require(
            not set(parts).intersection({"", ".", "..", ".git", ".workshop"})
            and "\\" not in name and ":" not in name,
            f"Invalid dark path: {name}",
        )
        safe(repo.root / name)
    return rules


def scope(repo):
    rules = policy(repo)
    state = repo.current()
    intent = state["approvals"]["intent"]
    require(intent and file_hash(repo.folder / state["slug"] / "intent.md") == intent,
            "Approved intent changed")
    base = state["base_commit"]
    require(
        git("rev-parse", "HEAD") == base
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


def check_host(repo, approval):
    # Only the enforcing host may provision or revoke this acknowledgement.
    path = safe(repo.local / "dark-host.json")
    require(path.is_file() and json.loads(read(path)) == approval,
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
    check_host(repo, token)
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
    current = scope(repo)
    require(grant["scope"] == current and fingerprint(current) == grant["approval"],
            "Dark authorization scope changed")
    check_host(repo, grant["approval"])
    check_paths(repo, current["policy"]["paths"])
    return grant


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
    require(len(grant["actions"]) < rules["max_actions"], "Dark action budget exhausted")
    # Reserve before dispatch so failed or interrupted attempts cannot be replayed for free.
    grant["actions"].append({"command": cmd, "time": now()})
    atomic(grant_path(repo), encode(grant))
