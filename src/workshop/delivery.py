"""Independent whole-tree acceptance and restartable GitHub delivery."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import checks
from .dark import grant_path, reserve, revalidate
from .repository import atomic, encode, file_hash, fingerprint, git, require
from .workflow import Workflow


def github_repository():
    url = git("remote", "get-url", "--push", "origin")
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", url
    )
    require(match and git("remote", "get-url", "--all", "origin") == url,
            "Delivery requires matching GitHub origin fetch and push URLs")
    return "github.com/" + match[1]


def gh(*args):
    result = subprocess.run(["gh", *args], capture_output=True, text=True,
                            env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    require(result.returncode == 0, f"gh {args[0]} {args[1]} failed ({result.returncode})")
    return result.stdout.strip()


def candidate_tree(repo, base):
    # Include untracked work without touching the user's index during review.
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        for args in (("read-tree", base),
                     ("add", "-A", "--", ":/", ":(exclude,top).workshop"),
                     ("write-tree",)):
            result = subprocess.run(["git", *args], cwd=repo.root, env=env,
                                    text=True, capture_output=True)
            require(result.returncode == 0, f"Cannot prepare delivery tree: {args[0]}")
        return result.stdout.strip()


def inputs(repo, grant):
    flow = Workflow(repo)
    require(flow.state.get("dark") == grant["approval"], "Incomplete dark consent")
    require(flow.status()["decision"]["action"] == "complete", "Tasks remain open")
    flow.ready()
    base = grant["scope"]["base_commit"]
    tree = candidate_tree(repo, base)
    require(tree != git("rev-parse", f"{base}^{{tree}}"), "No change to deliver")
    require(git("write-tree") in (git("rev-parse", "HEAD^{tree}"), tree),
            "Unrelated staged changes")
    revision = fingerprint([grant["approval"], flow.specs.validate(), tree,
                            checks.snapshot(repo), flow.state["completed"]])
    return {"tree": tree, "inputs": revision}


def current(repo, grant):
    valid = revalidate(repo)
    require(valid and valid["approval"] == grant["approval"]
            and "deliver" in grant["scope"]["policy"]["operations"],
            "Missing delivery authority")
    final = grant["delivery"]
    require(final["inputs"] == inputs(repo, grant)["inputs"], "Delivery inputs changed")
    run = final["checks"]
    require(run["passed"], "Final checks failed")
    require(final["revision"] == fingerprint({key: final[key] for key in ("inputs", "tree", "checks")}),
            "Final evidence changed")
    for index, name in enumerate(sorted(run["checks"])):
        log = repo.local / "runs" / run["id"] / f"{index}.log"
        require(file_hash(log) == run["checks"][name]["output_digest"],
                "Final check log changed")
    return final


def advance_delivery(repo, grant, info, resume):
    info["reviews"] = [event for event in repo.current()["events"]
                       if event["event"] == "review" and event["verdict"] == "pass"]
    final = grant.get("delivery")
    if final and resume and not final["checks"]["passed"]:
        grant.setdefault("failed_checks", []).append(final["checks"])
        del grant["delivery"]
        final = None
    if not final:
        final = inputs(repo, grant)
        reserve(repo, grant, "final-checks")
        final["checks"] = checks.run(repo, checks.suite(repo), final["inputs"])
        final["revision"] = fingerprint(final)
        grant["delivery"] = final
        atomic(grant_path(repo), encode(grant))
    current(repo, grant)
    require("rejected" not in final, final.get("rejected"))
    if "accepted" not in final:
        require(resume or not final.get("pending"), "No final review progress")
        require(len(grant["actions"]) + 2 <= grant["scope"]["policy"]["max_actions"],
                "Insufficient dark action budget for final review")
        final["pending"] = True
        reserve(repo, grant, "final-review", revision=final["revision"])
        info["decision"].update(action="final_review", phase="delivery",
                                specialist="workshop-review-implementation",
                                reason="Review the complete change against the original intent.",
                                revision=final["revision"])
        info["next"] = "final review"
        info["base_commit"] = grant["scope"]["base_commit"]
    else:
        publish(repo, grant, final)
    info["delivery"] = final


def verdict(repo, args):
    grant = revalidate(repo)
    require(grant and not grant.get("stop") and grant.get("delivery", {}).get("pending"),
            "No pending final review")
    final = current(repo, grant)
    require(args.revision == final["revision"], "Stale final review")
    if args.action == "reject":
        require(args.reason.strip(), "Explain the unmet intent")
        grant["stop"] = final["rejected"] = args.reason
    else:
        fields = {key: getattr(args, key).strip() for key in ("evidence", "decisions", "risks")}
        require(all(fields.values()), "Supply final evidence, decisions and risks")
        final["accepted"] = fields
    final.pop("pending")
    reserve(repo, grant, args.action, revision=args.revision)
    return final


def remote_head(scope):
    base, branch = ("refs/heads/" + scope[key] for key in ("base", "branch"))
    refs = {ref: sha for sha, ref in (
        line.split("\t") for line in git("ls-remote", "--refs", "origin", base, branch).splitlines()
    )}
    require(refs.get(base) == scope["base_commit"], "Divergent remote base")
    return refs.get(branch)


def find_pr(name, scope, final):
    fields = "url,state,headRefName,headRefOid,baseRefName,isCrossRepository,body"
    rows = json.loads(gh("pr", "list", "--repo", name, "--head", scope["branch"],
                         "--state", "all", "--json", fields))
    require(isinstance(rows, list) and len(rows) <= 1, "Ambiguous pull request")
    if not rows:
        return None
    pr = rows[0]
    require(final.get("body") and pr["body"].replace("\r\n", "\n").strip() == final["body"]
            and pr["state"] == "OPEN" and not pr["isCrossRepository"]
            and pr["headRefName"] == scope["branch"] and pr["baseRefName"] == scope["base"]
            and pr["headRefOid"] == final["commit"] and pr["url"]
            and final.get("url", pr["url"]) == pr["url"], "Pull request mismatch")
    return pr["url"]


def publish(repo, grant, final):
    scope = grant["scope"]
    name = github_repository()
    base = scope["base_commit"]
    branch = "refs/heads/" + scope["branch"]
    title = scope["slug"].replace("-", " ").capitalize()
    remote = remote_head(scope)
    require(remote is None or remote == final.get("commit"), "Divergent remote head")
    url = find_pr(name, scope, final)
    if not final.get("commit"):
        current(repo, grant)
        reserve(repo, grant, "commit")
        final["commit"] = git("commit-tree", final["tree"], "-p", base, "-m", title,
                              "-m", "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>")
        atomic(grant_path(repo), encode(grant))
    commit = final["commit"]
    require(git("show", "-s", "--format=%T %P", commit) == f"{final['tree']} {base}",
            "Commit does not match accepted tree and base")
    if git("rev-parse", "HEAD") != commit:
        current(repo, grant)
        git("read-tree", final["tree"])
        git("update-ref", branch, commit, base)
    if remote is None:
        require(not url and "body" not in final, "Published remote branch disappeared")
        current(repo, grant)
        reserve(repo, grant, "push")
        git("push", "--no-follow-tags", "origin", f"{commit}:{branch}")
    require(remote_head(scope) == commit, "Unverified remote head")
    if not url:
        require("body" not in final, "Unconfirmed PR creation; reconcile before retrying")
        current(repo, grant)
        report = final["accepted"]
        final["body"] = (
            f"Intent: {scope['intent']}\nCommit: {commit}\n"
            f"Checks passed: {final['checks']['id']}\n\n"
            f"Evidence: {report['evidence']}\n\nDecisions: {report['decisions']}\n\n"
            f"Risks: {report['risks']}\n\nUsage: {len(grant['actions']) + 1} actions; credits unknown"
        )
        reserve(repo, grant, "create-pr")
        gh("pr", "create", "--repo", name, "--base", scope["base"], "--head",
           scope["branch"], "--title", title, "--body", final["body"])
        url = find_pr(name, scope, final)
    require(url and remote_head(scope) == commit, "Could not verify open pull request")
    current(repo, grant)
    final["url"] = url
    atomic(grant_path(repo), encode(grant))
