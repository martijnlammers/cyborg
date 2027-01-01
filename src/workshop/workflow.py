"""State transitions for one branch-bound initiative."""

from . import checks
from .repository import encode, fingerprint, git, now, read, require, safe
from .specs import (
    STAGES,
    Specs,
    checkbox,
    documents,
    milestone,
    policy_files,
    task_path,
)

LIMIT = 5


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
        self.pending = self.specs.pending(self.state["approvals"])
        self.writes = {}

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
        self.repo.write(self.writes)
        return entry

    def append(self, path, text):
        target = self.folder / path
        previous = read(target) if target.exists() else ""
        self.writes[target] = previous + f"\n## {now()}\n\n{text}\n"

    def ready(self):
        revision = self.specs.validate()
        require(not self.pending, f"Approval required: {self.pending}")
        require(
            self.state.get("ready") == revision, "Current specification review required"
        )
        require(
            self.state.get("policy") == self.policy, "Current policy approval required"
        )

    def status(self):
        state = self.state
        info = {
            "slug": state["slug"],
            "branch": state["branch"],
            "policy": self.policy,
            "revisions": self.specs.revisions,
            "completed": state["completed"],
            "rounds": state["rounds"],
            "active": None,
        }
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
        if state.get("candidate"):
            folder = self.folder / state["candidate"]["path"]
            spec = Specs(documents(folder), state["completed"])
            info.update(
                candidate=str(folder),
                candidate_revision=spec.revisions.get("tasks"),
                problem=spec.problem,
                next="recover pass/reject",
            )
        elif state.get("blocked"):
            blocker = state["blockers"][state["blocked"]]
            info.update(
                blocker=blocker,
                next="recover begin" if blocker["attempts"] < LIMIT else "escalate",
            )
        elif self.pending:
            info.update(next=f"approve {self.pending}", problem=self.specs.problem)
        elif state.get("ready") != self.specs.validate():
            info["next"] = "spec-review"
        elif state.get("policy") != self.policy:
            info["next"] = "approve policy"
        elif self.active:
            active = self.active
            if active.get("open"):
                info["next"] = "review verdict"
            elif active.get("halt") or state["rounds"].get(active["key"], 0) >= LIMIT:
                info["next"] = "escalate"
            elif not active.get("baseline"):
                info["next"] = "baseline"
            elif active.get("verification") and (
                active["verification"]["passed"] or active["mode"] == "policy"
            ):
                info["next"] = "review begin" if self.fresh() else "verify"
            else:
                info["next"] = "verify"
        elif state.get("policy_pending"):
            info["next"] = "policy-review"
        else:
            task = self.specs.next_task()
            info.update(task=task, next="start" if task else "all tasks checked")
        return info

    def resume(self, reason):
        active = self.active
        require(active and active.get("halt"), "No escalated review to resume")
        require(reason.strip(), "Explain what resolved the interruption")
        require(self.state["rounds"][active["key"]] < LIMIT, "Review budget exhausted")
        self.ready()
        active.pop("halt")
        return self.save("resumed", reason=reason, key=active["key"])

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
        else:
            require(stage == self.pending, f"Expected pending stage: {self.pending}")
            require(
                self.specs.revisions.get(stage) == revision,
                self.specs.problem or "Revision changed",
            )
            require(
                not state["completed"],
                "Use recovery for an initiative with completed work",
            )
            state["approvals"] = {
                s: self.specs.revisions[s] for s in STAGES[: STAGES.index(stage) + 1]
            }
            state.pop("ready", None)
        return self.save("approved", stage=stage, revision=revision)

    def spec_review(self, verdict, revision, reason):
        require(
            not self.active and not self.pending,
            "Finish approvals before specification review",
        )
        require(revision == self.specs.validate(), "Stale specification verdict")
        require(reason.strip(), "Supply a review summary")
        self.state["ready"] = revision if verdict == "ready" else None
        if not policy_files(self.repo.root):
            self.state.setdefault("policy", self.policy)
        return self.save(
            "spec-review", verdict=verdict, revision=revision, reason=reason
        )

    def start(self, number, policy=False):
        self.ready()
        state = self.state
        require(not self.active, "An execution is already active")
        checks.suite(self.repo)
        if policy:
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
            task = self.specs.next_task(number)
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

    def revision(self, files, suite):
        return fingerprint(
            [self.specs.validate(), self.policy, files, suite, self.active["key"]]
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
            require(
                active["baseline"]["revision"] == self.revision(starting_files, suite),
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

    def recover(self, action, revision, reason):
        state = self.state
        number = state.get("blocked")
        require(number and self.active, "No active blocker")
        blocker = state["blockers"][number]
        require(reason.strip(), "Record the recovery rationale or outcome")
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
        else:
            require(state.get("candidate"), "Begin a recorded attempt first")
            candidate = state.pop("candidate")
            name = candidate["path"]
            if action == "pass":
                self.ready()
                require(
                    candidate["base"] == self.specs.validate(), "Approved base changed"
                )
                proposed = Specs(documents(self.folder / name), state["completed"])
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
                state["approvals"] = proposed.revisions
                state["ready"] = revision
                state.pop("blocked")
                self.active.pop("baseline", None)
                self.active.pop("verification", None)
                self.active["restart"] = checks.snapshot(self.repo)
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
