"""State transitions for one branch-bound initiative."""

import json
from itertools import pairwise

from . import checks
from .repository import encode, fingerprint, git, now, read, require, safe
from .specs import (
    STAGES,
    Specs,
    checkbox,
    documents,
    lightweight_documents,
    milestone,
    policy_files,
    task_path,
)

LIMIT = 5
PLANNERS = {
    "intent": "workshop-discover",
    "milestones": "workshop-refine",
    "architecture": "workshop-architect",
    "tasks": "workshop-tasks",
}
RECOVERY_STAGES = dict(pairwise((*STAGES[1:], "review")))


def decision(slug, phase, specialist, action, human, reason, **context):
    return {
        "initiative": slug,
        "phase": phase,
        "specialist": specialist,
        "action": action,
        "requires_human_input": human,
        "reason": reason,
        **context,
    }


def unique_task_documents(pairs):
    documents_by_number = dict(pairs)
    require(len(documents_by_number) == len(pairs), "Duplicate milestone in task input")
    return documents_by_number


def workflow_status(repo, *, feedback=False, context=False):
    if (
        repo.branch
        and not repo.branch.startswith("workshop/")
        and not any(record["branch"] == repo.branch for record in repo.records())
        and not any(
            not path.with_name("state.json").is_file()
            for path in repo.folder.glob("*/intent.md")
        )
    ):
        return {
            "slug": None,
            "branch": repo.branch,
            "next": "discover",
            "decision": decision(
                None,
                "specification",
                PLANNERS["intent"],
                "discover",
                True,
                "No initiative exists on the current branch.",
                after_approval="workshop-assess",
            ),
        }
    flow = Workflow(repo)
    info = flow.status(feedback=feedback)
    if context:
        events = flow.state["events"]
        if flow.active:
            info["reviews"] = [
                event
                for event in events
                if event["event"] == "review"
                and event["key"] == flow.active["key"]
                and event["verdict"] != "begin"
            ]
        elif info["decision"]["phase"] == "specification":
            info["clarifications"] = [
                event
                for event in events
                if event["event"] in ("clarification", "resumed") and "key" not in event
            ]
    return info


class Workflow:
    def __init__(self, repo):
        self.repo = repo
        self.state = repo.current()
        self.folder = repo.folder / self.state["slug"]
        self.record = self.folder / "state.json"
        self.before = read(self.record)
        self.active = self.state["active"]
        self.specs = Specs(documents(self.folder), self.state["completed"])
        self.policy = fingerprint(policy_files(repo.root))
        state = self.state
        if "drafts" not in state:
            self.load_legacy_plan()
        self.pending = self.specs.pending(state["drafts"])
        self.lightweight = (state.get("assessment") or {}).get("tier") == "lightweight"
        self.writes = {}

    def load_legacy_plan(self):
        # Stage approvals are reusable drafts, not a proposal decision.
        state = self.state
        state["drafts"] = state["approvals"].copy()
        if self.active or state["completed"] or state.get("authorized_milestone"):
            state["approvals"]["proposal"] = state.get("ready")
        elif not state.get("ready") and not self.specs.pending(state["drafts"]):
            for event in reversed(state["events"]):
                if event["event"] == "approved" and event["stage"] != "policy":
                    break
                if (
                    event["event"] == "spec-review"
                    and event["revision"] == self.specs.validate()
                ):
                    if event["verdict"] == "changes":
                        self.return_to_refine(event["revision"], event["reason"])
                    elif event["verdict"] == "incomplete":
                        state["spec_pause"] = event["reason"]
                    break

    def save(self, event, **details):
        require(read(self.record) == self.before, "State changed during execution")
        require(
            documents(self.folder) == self.specs.docs,
            "Specifications changed during execution",
        )
        require(
            fingerprint(policy_files(self.repo.root)) == self.policy,
            "Policy changed during execution",
        )
        entry = {"time": now(), "event": event, **details}
        self.state["events"].append(entry)
        self.writes[self.record] = encode(self.state)
        expected = None
        if event in ("drafted", "spec-review", "rejected", "approved"):
            expected = {
                self.folder / name: text for name, text in self.specs.docs.items()
            }
            expected[self.record] = self.before
            for path in self.writes:
                expected.setdefault(path, None)
        self.repo.write(self.writes, expected=expected)
        return entry

    def append(self, path, text):
        target = self.folder / path
        previous = read(target) if target.exists() else ""
        self.writes[target] = previous + f"\n## {now()}\n\n{text}\n"

    def ready(self):
        revision = self.specs.validate()
        require(not self.pending, f"Pending specification: {self.pending}")
        require(
            self.state.get("ready") == revision, "Current specification review required"
        )
        require(
            self.state["approvals"].get("proposal") == revision,
            "Approve the proposal first",
        )
        require(
            self.state.get("policy") == self.policy, "Current policy approval required"
        )

    def status(self, *, feedback=False):
        state = self.state
        info = {
            "slug": state["slug"],
            "branch": state["branch"],
            "policy": self.policy,
            "revisions": self.specs.revisions,
            "completed": state["completed"],
            "authorized_milestone": state.get("authorized_milestone"),
            "rounds": state["rounds"],
            "active": None,
        }
        if state.get("dark"):
            info["dark"] = True
        if self.active:
            info["active"] = {
                k: v for k, v in self.active.items() if k not in ("original", "restart")
            }
        if not self.specs.problem:
            info["milestones"] = {
                n: {
                    "total": sum(milestone(t) == n for t in self.specs.tasks),
                    "completed": sum(milestone(t) == n for t in self.specs.completed),
                }
                for n in self.specs.plan
            }
        current = self.route(info, feedback=feedback)
        if current["specialist"] and not current["requires_human_input"]:
            # Run IDs and timestamps change even when identical evidence is retried.
            verification = (self.active or {}).get("verification", {})
            current["progress"] = fingerprint(
                [
                    current,
                    self.specs.revisions,
                    info.get("candidate_revision"),
                    info.get("blocker"),
                    state["rounds"],
                    verification.get("revision"),
                ]
            )
        info["decision"] = current
        return info

    def route(self, info, *, feedback=False):
        state = self.state
        active = self.active
        phase = "specification"
        context = {}
        if active:
            phase = "quality" if active["mode"] == "policy" else "implementation"
            context.update(milestone=active["milestone"], tasks=active["tasks"])

        def choose(action, specialist, human, reason, label=None):
            info["next"] = label or action.replace("_", " ")
            return decision(
                state["slug"], phase, specialist, action, human, reason, **context
            )

        if state.get("feedback"):
            info["feedback"] = state["feedback"]
        if "assessment" in state:
            info["assessment"] = state["assessment"]
        if state.get("suspended"):
            info["suspended_task"] = state["suspended"]["key"]
        if state.get("spec_pause"):
            info["spec_pause"] = state["spec_pause"]
            return choose("blocked", None, True, state["spec_pause"])
        if self.pending != "intent" and state.get("assessment", {}) is None:
            context["revision"] = self.specs.revisions["intent"]
            return choose("assess", "workshop-assess", False, "Assess the approved intent.")
        if self.pending:
            stage = self.pending
            info["problem"] = self.specs.problem
            if active or state["completed"]:
                return choose(
                    "blocked",
                    None,
                    True,
                    "Restore the approved specifications before continuing.",
                )
            if stage not in self.specs.revisions and f"{stage}.md" in self.specs.docs:
                return choose("blocked", None, True, self.specs.problem)
            if stage == "intent":
                if (
                    state.get("feedback")
                    or state.get("suspended")
                    or stage not in self.specs.revisions
                ):
                    return choose("blocked", None, True, "Restore the original intent.")
                context["after_approval"] = (
                    "workshop-assess" if "assessment" in state else PLANNERS["milestones"]
                )
                return choose(
                    "approve_intent", PLANNERS[stage], True, "Intent changed."
                )
            if self.lightweight:
                return choose("define_lightweight", PLANNERS["milestones"], False,
                              "Prepare the combined plan and acceptance task.")
            return choose(
                f"define_{stage}",
                PLANNERS[stage],
                False,
                f"Prepare the {stage} draft.",
            )
        revision = self.specs.validate()
        if state.get("ready") != revision:
            return choose(
                "spec_review",
                "workshop-review-specs",
                False,
                "Current specifications require review.",
                "spec-review",
            )
        if state["approvals"].get("proposal") != revision:
            context["revision"] = revision
            return choose(
                "approve_proposal",
                "workshop-review-specs",
                True,
                "Approve or reject the independently reviewed proposal.",
            )
        if state.get("policy") != self.policy:
            if active:
                return choose("blocked", None, True, "Policy changed during execution.")
            phase = "quality"
            return choose(
                "approve_policy",
                "workshop-quality-assurance",
                True,
                "Current policy needs approval.",
            )
        if state.get("blocked"):
            info["blocker"] = state["blockers"][state["blocked"]]
        if state.get("candidate"):
            candidate = state["candidate"]
            folder = self.folder / candidate["path"]
            spec = Specs(documents(folder), state["completed"])
            info.update(
                candidate=str(folder),
                candidate_revision=spec.revisions.get("tasks"),
                candidate_revisions=spec.revisions,
                problem=spec.problem,
            )
            stage = candidate.get("stage")
            info["candidate_stage"] = stage
            if stage in RECOVERY_STAGES:
                return choose(
                    f"recover_{stage}",
                    PLANNERS[stage],
                    False,
                    f"Reassess candidate {stage} for the recorded blocker.",
                )
            if stage == "pass":
                if spec.problem or info["candidate_revision"] != candidate["reviewed"]:
                    return choose(
                        "blocked",
                        None,
                        True,
                        "Reviewed candidate changed; interrupt this attempt.",
                    )
                return choose(
                    "promote_candidate",
                    "workshop-unblock",
                    False,
                    "Promote the reviewed candidate.",
                )
            if spec.problem or info["candidate_revision"] == candidate["base"]:
                if stage == "review":
                    return choose(
                        "reject_candidate",
                        "workshop-unblock",
                        False,
                        spec.problem or "No candidate change to review.",
                    )
                return choose(
                    "revise_candidate",
                    "workshop-unblock",
                    False,
                    spec.problem or "Recovery candidate has not changed.",
                )
            return choose(
                "review_candidate",
                "workshop-review-specs",
                False,
                "Review the revised candidate before promotion.",
                "recover ready/reject" if stage else "recover pass/reject",
            )
        if state.get("blocked"):
            blocker = info["blocker"]
            if blocker["attempts"] >= LIMIT:
                return choose("escalate", None, True, "Recovery budget exhausted.")
            return choose("recover_begin", "workshop-unblock", False, blocker["reason"])
        if active:
            reviewer = "workshop-review-implementation"
            if active.get("open"):
                if not self.fresh():
                    return choose(
                        "review_interrupt", reviewer, False, "Review inputs changed."
                    )
                return choose(
                    "review_verdict", reviewer, False, "Review round is open."
                )
            if state["rounds"].get(active["key"], 0) >= LIMIT:
                return choose("escalate", None, True, "Review budget exhausted.")
            if active.get("halt"):
                return choose(
                    "escalate",
                    None,
                    True,
                    active.get("findings") or "Review budget exhausted.",
                )
            worker = "workshop-implement"
            if active["mode"] == "policy" and not active.get("findings"):
                worker = "workshop-quality-assurance"
            if not active.get("baseline"):
                return choose(
                    "baseline", worker, False, "Capture results before editing."
                )
            if (
                active.get("verification")
                and (active["verification"]["passed"] or active["mode"] == "policy")
                and self.fresh()
            ):
                return choose(
                    "review_begin", reviewer, False, "Current evidence is available."
                )
            return choose(
                "verify",
                worker,
                False,
                active.get("findings") or "Current verification required.",
            )
        if state.get("policy_pending"):
            phase = "quality"
            return choose(
                "policy_review",
                "workshop-quality-assurance",
                True,
                "Select the completed milestone to recheck.",
                "policy-review",
            )
        authorized = state.get("authorized_milestone")
        if feedback and not authorized and state["completed"]:
            phase = "quality"
            return choose(
                "discuss_feedback",
                "workshop-quality-assurance",
                True,
                "Discuss feedback and agree on a policy for completed work.",
            )
        phase = "implementation"
        task = self.specs.next_task(authorized)
        info["task"] = task
        if not task:
            if authorized:
                return choose(
                    "blocked",
                    None,
                    True,
                    "No eligible task in the authorized milestone.",
                )
            return choose(
                "complete", None, False, "All tasks checked.", "all tasks checked"
            )
        context.update(milestone=milestone(task), tasks=[task])
        if state["rounds"].get(task, 0) >= LIMIT:
            return choose("escalate", None, True, "Review budget exhausted.")
        if authorized:
            if not checks.registered(self.repo):
                return choose(
                    "blocked",
                    None,
                    True,
                    "Register trusted repository checks before starting.",
                )
            return choose(
                "start", "workshop-implement", False, "Milestone execution authorized."
            )
        return choose(
            "authorize",
            "workshop-implement",
            True,
            "Authorize implementation of the selected milestone.",
        )

    def assess(self, revision, reason, risks, *, clear, isolated, existing_pattern, known_check):
        require(self.status()["decision"]["action"] == "assess", "No assessment pending")
        require(revision == self.specs.revisions["intent"], "Stale intent")
        require(reason.strip() and all(r.strip() for r in risks), "Explain the assessment")
        criteria = {
            "clear": clear,
            "isolated": isolated,
            "existing_pattern": existing_pattern,
            "known_check": known_check,
        }
        light = all(criteria.values()) and not risks
        assessment = {
            "intent": revision,
            "tier": "lightweight" if light else "full",
            "reason": reason,
            "risks": risks,
            "architecture_required": not light,
            "criteria": criteria,
        }
        self.state["assessment"] = assessment
        return self.save("assessed", **assessment)

    def escalate(self, reason):
        state = self.state
        require(
            self.lightweight and not state["completed"],
            "Expected unfinished Lightweight work",
        )
        require(reason.strip(), "Describe the new risk")
        require(self.pending != "intent", "Restore the approved intent")
        require(not state.get("spec_pause"), "Resolve the specification pause first")
        revision = self.specs.revisions.get("tasks")
        if self.active:
            self.ready()
            require(self.active["mode"] == "task", "Cannot escalate a policy review")
            require(not self.active.get("open"), "Interrupt the open review first")
            require(not self.active.get("halt"), "Resolve the halted review first")
            require(not state.get("candidate"), "Interrupt the recovery attempt first")
            if self.active.get("baseline"):
                self.active["baseline_specs"] = revision
            self.active.pop("verification", None)
            state["suspended"] = self.active
            state["active"] = None
            state.pop("blocked", None)
        assessment = state["assessment"]
        assessment.update(
            tier="full", architecture_required=True, reason=reason,
            escalated_from=revision,
        )
        assessment["risks"] = [*assessment["risks"], reason]
        self.return_to_refine(revision, reason)
        return self.save("escalated", reason=reason, revision=revision)

    def clarify(self, reason):
        action = self.status()["decision"]["action"]
        require(
            action in ("define_milestones", "define_architecture", "define_tasks", "define_lightweight"),
            "No automatic draft pending",
        )
        require(reason.strip(), "Supply a clarification question")
        self.state["spec_pause"] = reason
        return self.save("clarification", stage=self.pending, reason=reason)

    def resume(self, reason):
        if self.state.get("spec_pause"):
            require(reason.strip(), "Explain what resolved the specification pause")
            self.state.pop("spec_pause")
            return self.save("resumed", reason=reason)
        active = self.active
        require(active and active.get("halt"), "No escalated review to resume")
        require(reason.strip(), "Explain what resolved the interruption")
        require(self.state["rounds"][active["key"]] < LIMIT, "Review budget exhausted")
        self.ready()
        active.pop("halt")
        return self.save("resumed", reason=reason, key=active["key"])

    def submit(self, stage, content, approval):
        require(
            not self.state.get("spec_pause"), "Resolve the specification pause first"
        )
        require(
            not self.active and not self.state["completed"],
            "Use recovery for an initiative with active or completed work",
        )
        require("assessment" not in self.state or self.state["assessment"],
                "Assess the intent first")
        require(self.lightweight == (stage == "lightweight"), "Wrong planning path")
        if not self.lightweight:
            upstream = STAGES[: STAGES.index(stage)]
            require(self.pending not in upstream, f"Resolve {self.pending} first")
        if self.lightweight:
            require(self.pending != "intent", "Resolve intent first")
            updates = lightweight_documents(
                json.loads(content, object_pairs_hook=unique_task_documents)
            )
            stage = "tasks"
        elif stage == "tasks":
            tasks = json.loads(content, object_pairs_hook=unique_task_documents)
            require(
                isinstance(tasks, dict)
                and tasks.keys() == self.specs.plan.keys()
                and all(isinstance(text, str) for text in tasks.values()),
                "Supply all milestone task documents as a JSON object keyed by milestone number",
            )
            updates = {task_path(n): text for n, text in tasks.items()}
        else:
            updates = {stage + ".md": content}
        proposed = Specs(self.specs.docs | updates, self.state["completed"])
        require(stage in proposed.revisions, proposed.problem)
        if stage == "tasks":
            assessment = self.state.get("assessment") or {}
            require(
                proposed.validate() != assessment.get("escalated_from"),
                "Revise the plan to address the escalation",
            )
            suspended = self.state.get("suspended")
            if suspended:
                require(
                    proposed.next_task() == suspended["key"],
                    "Preserve the suspended task as the next task",
                )
        retired = []
        if stage == "milestones":
            previous = self.state.get("feedback", {}).get("revision")
            if previous and self.specs.revisions.get("tasks") == previous:
                retired = sorted(
                    task_path(n) for n in self.specs.plan.keys() - proposed.plan.keys()
                )
        revision = proposed.revisions[stage]
        token = fingerprint([stage, self.before, self.specs.docs, self.policy, updates])
        if approval is None:
            return {
                "approval": token,
                "revision": revision,
                "files": sorted(updates),
                "retired": retired,
            }
        require(
            approval == token,
            "Content or workflow changed; preview again",
        )
        self.writes.update({self.folder / name: text for name, text in updates.items()})
        for name in retired:
            self.writes[self.folder / name] = None
        self.state["drafts"] = {
            s: proposed.revisions[s] for s in STAGES[: STAGES.index(stage) + 1]
        }
        self.invalidate_proposal()
        if (
            stage == "tasks"
            and self.state.get("feedback", {}).get("revision") == revision
        ):
            self.state["spec_pause"] = "The rejected proposal was not revised."
            self.state["drafts"] = {"intent": self.state["approvals"]["intent"]}
        return self.save("drafted", stage=stage, revision=revision)

    def invalidate_proposal(self):
        self.state["approvals"] = {"intent": self.state["drafts"]["intent"]}
        self.state.pop("ready", None)
        self.state.pop("authorized_milestone", None)

    def require_proposal(self, revision):
        require(
            self.status()["decision"]["action"] == "approve_proposal"
            and self.specs.validate() == revision,
            "Expected the current reviewed proposal",
        )

    def return_to_refine(self, revision, reason):
        self.state["feedback"] = {"revision": revision, "reason": reason}
        self.state["drafts"] = {"intent": self.state["approvals"]["intent"]}
        self.invalidate_proposal()

    def reject(self, revision, reason):
        self.require_proposal(revision)
        require(reason.strip(), "Supply feedback for Refine")
        self.return_to_refine(revision, reason)
        return self.save("rejected", revision=revision, reason=reason)

    def approve(self, stage, revision):
        require(
            not self.active, "Finish the active execution before changing approvals"
        )
        state = self.state
        if stage == "policy":
            require(revision == self.policy, "Policy revision changed")
            require(state.get("policy") != revision, "Policy already approved")
            if state["completed"]:
                state["policy_pending"] = True
            state["policy"] = revision
        elif stage == "proposal":
            self.require_proposal(revision)
            state["approvals"]["proposal"] = revision
            state.pop("feedback", None)
        else:
            require(
                stage == "intent" and self.pending == stage, "Expected pending intent"
            )
            require(
                not state["completed"] and not state.get("feedback") and not state.get("suspended"),
                "Preserve the original intent",
            )
            require(self.specs.revisions.get(stage) == revision, "Intent changed")
            state["approvals"]["intent"] = revision
            if "assessment" in state:
                state["assessment"] = None
            state["drafts"] = {"intent": revision}
            self.invalidate_proposal()
        state.pop("authorized_milestone", None)
        return self.save("approved", stage=stage, revision=revision)

    def spec_review(self, verdict, revision, reason):
        require(
            self.status()["decision"]["action"] == "spec_review", "No review pending"
        )
        require(revision == self.specs.validate(), "Stale specification verdict")
        require(reason.strip(), "Supply a review summary")
        if verdict == "ready":
            self.state["ready"] = revision
            self.state.pop("review_findings", None)
        elif verdict == "changes":
            findings = self.state.setdefault("review_findings", [])
            finding = " ".join(reason.casefold().split())
            if finding in findings:
                self.state["spec_pause"] = f"Repeated finding: {reason}"
            findings.append(finding)
            self.return_to_refine(revision, reason)
        else:
            self.state["spec_pause"] = reason
        if not policy_files(self.repo.root):
            self.state.setdefault("policy", self.policy)
        return self.save(
            "spec-review", verdict=verdict, revision=revision, reason=reason
        )

    def authorize(self, number):
        self.ready()
        state = self.state
        require(not self.active, "An execution is already active")
        require(not state.get("policy_pending"), "Recheck the selected milestone first")
        require(
            not state.get("authorized_milestone"), "A milestone is already authorized"
        )
        task = self.specs.next_task(number)
        require(task, "No eligible task in the selected scope")
        require(state["rounds"].get(task, 0) < LIMIT, "Review budget exhausted")
        if state.get("suspended"):
            require(task == state["suspended"]["key"], "Authorize the suspended task first")
            state["active"] = state.pop("suspended")
        state["authorized_milestone"] = number
        return self.save(
            "authorized",
            milestone=number,
            specs=self.specs.validate(),
            policy=self.policy,
        )

    def start(self, number, policy=False):
        self.ready()
        state = self.state
        require(not self.active, "An execution is already active")
        checks.suite(self.repo)
        if policy:
            require(state.get("policy_pending"), "No pending policy review")
            require(number in self.specs.plan, "Choose an existing milestone")
            tasks = [t for t in self.specs.tasks if milestone(t) == number]
            require(
                self.specs.completed.issuperset(tasks),
                "Policy review requires a completed milestone",
            )
            key = f"policy:{number}:{self.policy}"
        else:
            require(
                not state.get("policy_pending"), "Recheck the selected milestone first"
            )
            authorized = state.get("authorized_milestone")
            require(
                authorized and number in (None, authorized),
                "Authorize the selected milestone first",
            )
            task = self.specs.next_task(authorized)
            require(task, "No eligible task in the selected scope")
            number = milestone(task)
            tasks = [task]
            key = task
        require(state["rounds"].get(key, 0) < LIMIT, "Review budget exhausted")
        self.state["active"] = {
            "key": key,
            "tasks": tasks,
            "milestone": number,
            "mode": "policy" if policy else "task",
            "head": git("rev-parse", "HEAD"),
            "original": checks.snapshot(self.repo),
        }
        return self.save(
            "started",
            tasks=tasks,
            key=key,
            milestone=number,
            head=state["active"]["head"],
            specs=self.specs.validate(),
            policy=self.policy,
        )

    def running(self):
        self.ready()
        require(self.active, "No active task or policy review")
        require(not self.state.get("blocked"), "Resolve the blocker first")
        require(
            not self.active.get("halt"),
            "Execution escalated; human intervention required",
        )
        return self.active

    def revision(self, files, suite, *, specs=None):
        return fingerprint(
            [specs or self.specs.validate(), self.policy, files, suite, self.active["key"]]
        )

    def fresh(self):
        return self.active["verification"]["revision"] == self.revision(
            checks.snapshot(self.repo), checks.suite(self.repo)
        )

    def verify(self, baseline=False):
        active = self.running()
        require(not active.get("open"), "Close the current review first")
        require(
            baseline == ("baseline" not in active), "Run baseline once, then verify"
        )
        suite = checks.suite(self.repo)
        files = checks.snapshot(self.repo)
        starting_files = active.get("restart", active["original"])
        if baseline:
            require(
                files == starting_files,
                "Worktree changed before baseline",
            )
        else:
            # Escalation preserves the original baseline, not the old verification.
            require(
                active["baseline"]["revision"]
                == self.revision(starting_files, suite, specs=active.get("baseline_specs")),
                "Restore the trusted checks used for the baseline before verifying",
            )
        revision = self.revision(files, suite)
        result = checks.run(self.repo, suite, revision)
        require(
            files == checks.snapshot(self.repo) and suite == checks.suite(self.repo),
            "Code or checks changed during verification; results discarded",
        )
        field = "baseline" if baseline else "verification"
        active[field] = result
        if not baseline:
            before = active["baseline"]["checks"]
            result["comparison"] = {
                name: (
                    "unchanged"
                    if check["passed"] == before[name]["passed"]
                    else "fixed"
                    if check["passed"]
                    else "regressed"
                )
                for name, check in result["checks"].items()
            }
        original = active["original"]
        changed = sorted(
            k for k in files.keys() | original.keys() if files.get(k) != original.get(k)
        )
        return self.save(
            field,
            key=active["key"],
            changed=changed,
            result=result,
            policy=self.policy,
            specs=self.specs.validate(),
            suite=fingerprint(suite),
        )

    def history(self, task, text):
        self.append(f"milestones/{milestone(task)}/reviews/{task}.md", text)

    def review(self, verdict, reason, affected):
        active = self.active
        require(active and not self.state.get("blocked"), "No reviewable execution")
        key = active["key"]
        policy = active["mode"] == "policy"
        rounds = self.state["rounds"]
        if verdict == "begin":
            self.running()
            require(not active.get("open"), "Finish or interrupt the open review")
            require(
                active.get("verification") and self.fresh(),
                "Current verification required",
            )
            require(
                policy or active["verification"]["passed"],
                "Passing verification required",
            )
            require(rounds.get(key, 0) < LIMIT, "Review budget exhausted")
            rounds[key] = rounds.get(key, 0) + 1
            active["open"] = True
        else:
            require(
                active.get("open") and reason.strip(),
                "Open a round and supply a reason",
            )
            if verdict != "interrupt":
                self.running()
                require(
                    self.fresh(),
                    "Review inputs changed; interrupt this round and reverify",
                )
            if verdict == "pass":
                require(active["verification"]["passed"], "Cannot pass failed checks")
            active.pop("open")
        count = rounds[key]
        evidence = active["verification"]["id"]
        require(
            not affected or (policy and verdict == "changes"), "Unexpected affected IDs"
        )
        require(len(set(affected)) == len(affected), "Duplicate affected task")
        require(set(affected) <= set(active["tasks"]), "Out-of-scope policy finding")
        if policy and verdict == "changes":
            require(affected, "Identify affected tasks")
        for task in active["tasks"]:
            outcome = verdict
            if policy and verdict == "changes" and task not in affected:
                outcome = "not flagged"
            self.history(
                task,
                f"{key} round {count}/{LIMIT}: {outcome}\n\nEvidence: {evidence}\n\n{reason}",
            )
        if verdict == "pass":
            self.set_completed(active["tasks"], True)
            if policy:
                self.state.pop("policy_pending", None)
            self.state["active"] = None
            if active.get("blocker"):
                self.blocker_event(active["blocker"], "Task passed after recovery")
        elif verdict != "begin":
            if affected:
                self.set_completed(affected, False)
            active.pop("verification")
            active["findings"] = reason
            if verdict == "incomplete" or count == LIMIT:
                active["halt"] = True
        remaining = [
            t
            for t in self.specs.tasks
            if milestone(t) == active["milestone"] and t not in self.state["completed"]
        ]
        if verdict == "pass" and not remaining and not policy:
            self.state.pop("authorized_milestone", None)
        return self.save(
            "review",
            key=key,
            round=count,
            verdict=verdict,
            evidence=evidence,
            reason=reason,
            affected=affected,
            milestone_complete=verdict == "pass" and not remaining,
        )

    def set_completed(self, tasks, checked):
        done = set(self.state["completed"])
        for task in tasks:
            name = task_path(milestone(task))
            path = self.folder / name
            text = self.writes.get(path, self.specs.docs[name])
            self.writes[path] = checkbox(text, task, checked)
            if checked:
                done.add(task)
            else:
                done.discard(task)
        self.state["completed"] = sorted(done)

    def blocker_event(self, number, text):
        self.append(f"blockers/{number}.md", text)

    def block(self, reason):
        active = self.running()
        require(
            active["mode"] == "task" and not active.get("open"),
            "Cannot start recovery during review or policy remediation",
        )
        require(reason.strip(), "Describe the technical constraint")
        blockers = self.state["blockers"]
        number = active.get("blocker")
        if not number:
            number = f"{len(blockers) + 1:03}"
            require(
                not (self.folder / f"blockers/{number}.md").exists(),
                "Untracked blocker history",
            )
            blockers[number] = {"task": active["key"], "attempts": 0, "reason": reason}
            active["blocker"] = number
        self.state["blocked"] = number
        self.blocker_event(number, f"Blocked: {active['key']}\n\n{reason}")
        return self.save("blocked", blocker=number, reason=reason)

    def recover(self, action, revision, reason, managed=False):
        state = self.state
        number = state.get("blocked")
        require(number and self.active, "No active blocker")
        blocker = state["blockers"][number]
        require(reason.strip(), "Record the recovery rationale or outcome")
        require(not managed or action == "begin", "Use --managed only on begin")
        if action == "begin":
            self.ready()
            require(not state.get("candidate"), "Resolve the current attempt first")
            require(blocker["attempts"] < LIMIT, "Recovery budget exhausted")
            blocker["attempts"] += 1
            name = f"candidates/{number}-{blocker['attempts']}"
            folder = safe(self.folder / name)
            require(not folder.exists(), "Candidate already exists")
            for path, text in self.specs.docs.items():
                self.writes[folder / path] = text
            state["candidate"] = {"path": name, "base": self.specs.validate()}
            if managed:
                state["candidate"]["stage"] = "milestones"
        elif action in ("reject", "interrupt"):
            require(state.get("candidate"), "Begin a recorded attempt first")
            name = state.pop("candidate")["path"]
        else:
            require(state.get("candidate"), "Begin a recorded attempt first")
            candidate = state["candidate"]
            name = candidate["path"]
            stage = candidate.get("stage")
            self.ready()
            require(candidate["base"] == self.specs.validate(), "Approved base changed")
            proposed = Specs(documents(self.folder / name), state["completed"])
            if action in RECOVERY_STAGES:
                require(stage == action, "Unexpected recovery stage")
                require(
                    revision and proposed.revisions.get(action) == revision,
                    "Stale candidate stage",
                )
                candidate["stage"] = RECOVERY_STAGES[action]
            elif action == "ready":
                require(stage == "review", "Candidate is not awaiting review")
                require(
                    proposed.validate() == revision and revision != candidate["base"],
                    "Review the changed candidate revision",
                )
                candidate.update(stage="pass", reviewed=revision)
            elif action == "pass":
                require(
                    stage is None
                    or (stage == "pass" and candidate["reviewed"] == revision),
                    "Fresh candidate review required",
                )
                require(
                    proposed.validate() == revision,
                    "Review the exact candidate revision",
                )
                require(revision != candidate["base"], "Candidate has not changed")
                require(
                    proposed.revisions["intent"] == state["approvals"]["intent"],
                    "Recovery cannot change intent",
                )
                require(
                    self.specs.tasks.keys() <= proposed.tasks.keys()
                    and self.specs.plan.keys() <= proposed.plan.keys(),
                    "Preserve milestone and task identities during recovery",
                )
                require(
                    proposed.next_task(self.active["milestone"]) == self.active["key"],
                    "Recovery would change the active task or leave prerequisites unmet",
                )
                for task in state["completed"]:
                    n = milestone(task)
                    require(
                        proposed.tasks[task] == self.specs.tasks[task]
                        and proposed.plan[n] == self.specs.plan[n],
                        f"Recovery would change completed work: {task}",
                    )
                for path, text in proposed.docs.items():
                    if text != self.specs.docs.get(path):
                        self.writes[self.folder / path] = text
                state["drafts"] = proposed.revisions
                state["approvals"]["proposal"] = revision
                state["ready"] = revision
                state.pop("blocked")
                self.active.pop("baseline", None)
                self.active.pop("baseline_specs", None)
                self.active.pop("verification", None)
                self.active["restart"] = checks.snapshot(self.repo)
                state.pop("candidate")
        attempt = blocker["attempts"]
        self.blocker_event(number, f"Attempt {attempt}/{LIMIT}: {action}\n\n{reason}")
        return self.save(
            "recovery",
            blocker=number,
            attempt=attempt,
            action=action,
            candidate=name,
            reason=reason,
            revision=revision,
        )
