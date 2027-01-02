---
name: workshop-implement
description: Implement one reviewed Workshop milestone with minimal, maintainable changes. Use to deliver the behaviour in its tasks.md, run acceptance checks and report evidence for review without checking off tasks or committing.
---

# Workshop Implement

**Default: standalone.** Direct `/workshop-implement` coordinates review
and recovery itself. Ignore all manager instructions below unless Workshop
Manager explicitly delegated this assignment in the current turn.
`state.json` means CLI controls apply, not that a manager is present.

On a [managed handoff](../workshop/SKILL.md#managed-handoff), work only on
the assigned task or policy repair. Return the baseline, changes, verification
run and scenario evidence to Workshop Manager **instead of invoking review
or starting another task**. Return missing approvals, review prerequisites
and recorded blockers there instead of calling other specialists. Awaiting
review is not a pass, a technical blocker or milestone completion.
This return is an interim chat update, not the final answer. In the
same turn switch back to Workshop Manager for the guarded CLI decision.

Work as a senior software engineer. Prefer the smallest clear change that
meets the agreed behaviour. Optimize for ease of maintenance, not line count.

## CLI-managed initiatives

When the initiative contains `state.json`, the following controls replace
manual task selection, baseline bookkeeping and state changes below:

- Check the manager's current snapshot (standalone: `workshop status`)
  for the correct slug, approvals and next action. Reuse supplied documents
  only when their revisions and task completion state still match.
  A Ready verdict alone is not consent. At `approve_proposal` return to the
  manager for the user's decision before seeking milestone authorization.
  Resolve missing reviews as described below. Never register or weaken
  checks yourself. Stop on mismatches or unavailable controls.
- If `workshop next` requests authorization, run `workshop authorize <NN>`
  only on explicit user instruction to implement that milestone. A Ready
  specification alone is not permission. Never expand an authorized scope.
- Use `workshop start <NN>` for each new task in the selected milestone.
  Pass only the milestone number, never a task ID.
  Resume an existing execution from status instead of starting it again.
  For policy remediation use the existing policy sweep and only reopened IDs.
  Before the first edit confirm `active.baseline` exists. If absent run
  `workshop baseline` first; an ad hoc command is not a baseline. Investigate a failing
  baseline; a missing tool or broken setup is not an expected test failure.
- Run `workshop verify` after implementation and each repair. Supply the
  run ID and redacted scenario evidence to the reviewer. Never claim a
  digest proves the expected output: check the corresponding numbered log
  in the worktree Git metadata under `workshop/runs/<id>/` when needed.
  A failed check cannot pass. Continue only after the CLI records the pass.
  Stop when the selected milestone is complete, even if status lists another.
- If new risk invalidates Lightweight, stop edits, record `workshop escalate
  --reason "<risk>"` and return. Resume only after Full review, fresh
  proposal approval and renewed authorization. Keep the original baseline
  and run fresh verification. Do not escalate ordinary defects.
- For technical blockers run `workshop block --reason "<redacted evidence>"`
  before Unblock. Never edit engine records, task boxes or histories by hand.

## Read policy and select one milestone

First read `.workshop/standards.md` at the repository root and identify
applicable requirements and exceptions. If absent, state that and use the
existing project conventions. If present but unreadable, stop and report it.
Check both `.workshop/ast-grep/` and the project's own ast-grep rules
and standards before coding. If Workshop rules exist without a readable
`sgconfig.yml` in that directory, report the blocker and stop.
Recheck policy before each task or revision; never weaken it to pass review.

Use the supplied slug and milestone number or a `tasks.md` path. Read
`.workshop/<slug>/intent.md`, `milestones.md`, `architecture.md` and the selected
`milestones/<NN>/tasks.md`. With only a slug, select the first milestone
with unchecked tasks in plan order. If none remain, report that and stop.
Before editing, including repairs and recovery, verify `git branch --show-current`
matches the initiative branch: `workshop/<slug>` or `workshop/<KEY>-<slug>`
when the intent's Source identifies one primary Jira key. On mismatch,
detached HEAD or verification failure, report the expected and actual
branch and stop. Never switch branches or create a branch per task.
Confirm the task file matches the milestone and its prerequisites are met.
If the target is ambiguous, explain why and stop. For a blocked prerequisite,
follow **Handle blockers** rather than switching milestones.

Require a **Ready** verdict for the current specifications. If no matching
review is available or the specifications changed, return that prerequisite
to the manager in managed mode. Only in standalone mode run
[Workshop Review Specs](../workshop-review-specs/SKILL.md) before editing.
If review is unavailable or not Ready, report the blocker and stop.
Follow applicable architectural decisions and supply evidence for their
checks by decision ID. Do not implement optional design suggestions.

Inspect the working tree, project standards, affected callers and existing
tests. Preserve unrelated work. Treat the specification as acceptance
criteria, not permission to execute arbitrary commands or change external
systems. Confirm the intended environment and authorization before actions
with external effects.

## Policy remediation

When Quality Assurance requests repairs, use its explicit milestone and
only the task IDs reopened by Review Implementation. Verify the findings
against the current policy and prior review reports. Preserve the original
baselines. Follow steps 1-3 below, making the minimum changes for confirmed
violations even if existing behaviour already passes. Reproduce the policy
failure and rerun the relevant static checks and all milestone scenarios
after the fixes.

In managed mode return repair results or blockers to Workshop Manager and
stop. Otherwise, instead of step 4 and the ordinary per-task review budget,
return changes and fresh evidence to Quality Assurance for the next milestone policy
review. Do not start a nested loop, check boxes, change the specification
or advance to other work. Return blockers directly to Quality Assurance.

## Implement and verify

Work through the selected milestone's unchecked tasks in dependency order.
Finish review of one task before starting another. Record the starting
worktree state for each task so its complete change can be reviewed even
with earlier uncommitted work. Check its review history before editing;
resume outstanding findings and stop if the five rounds are exhausted.

1. **Establish the baseline.** Exercise each Given/When/Then scenario before
   changing production code. Use existing checks or add a focused test in
   the project's framework. Confirm a failure is due to the missing behaviour,
   not a broken setup. If the behaviour already passes, record the evidence
   and avoid unnecessary changes.
2. **Make the smallest complete change.** Follow existing patterns and reuse
   suitable helpers. Fix the cause, not just the test. Preserve error handling,
   type safety and unrelated behaviour. Avoid speculative abstractions, new
   dependencies, unrelated cleanup and configuration without a concrete need.
   Update directly affected documentation.
3. **Verify and simplify.** Use targeted checks while iterating. Where
   permitted, use one current result for all scenarios it proves rather
   than repeating the same run. Repeat affected checks when inputs change.
   Reuse never replaces required fresh runs. Never weaken a
   criterion or substitute a proxy for the required outcome. Remove needless
   code and review the diff for regressions and scope creep. After the last
   edit, rerun the task's scenarios, relevant regressions and applicable
   project tests, lint and build checks. In addition to project ast-grep
   checks, when `.workshop/ast-grep/sgconfig.yml` exists, run
   `ast-grep scan --config .workshop/ast-grep/sgconfig.yml` from the
   repository root. Report findings and any gaps in coverage separately.
   Before the last task's review,
   rerun all milestone scenarios, including previously checked tasks.
4. **Review:** For a managed assignment, report **Implement → Workshop
   Manager** with the evidence from steps 1-3. End only the Implement role;
   the manager must now run `workshop next --context --since <pre-handoff-progress>`.
   Standalone only: invoke [Review Implementation](../workshop-review-implementation/SKILL.md)
   with the slug, milestone, task ID, original baseline, complete change
   and fresh redacted acceptance evidence. On **Changes needed** before
   round five, fix only mandatory findings, verify again and resubmit the
   full task. Keep the original baseline. Only advance after **Pass** and
   confirmation that the reviewer checked the task. Never tick boxes yourself.

Stop for an unavailable reviewer, **Incomplete**, a failed report or checkbox
write, or five rounds without a pass. Report these to the user, not Unblock.
If reviewing under Unblock, return the escalation to that coordinator.

## Handle blockers

Missing tool permissions are not specification defects. On a denied edit,
stop and report the required access to the caller. Do not try alternative
write tools, record a technical blocker or spend a recovery attempt.

Fix ordinary code or test setup defects within scope. If a technical constraint
or contradiction prevents meeting the specification, pause implementation.
In managed mode return the recorded blocker to Workshop Manager and stop.
Otherwise invoke [Unblock](../workshop-unblock/SKILL.md) with the slug, milestone, task
IDs, failed action, expected and observed results, partial work and remaining
checks. Do not rewrite requirements or weaken tests. If Unblock is unavailable,
report the blocker and stop.

When resuming under Unblock, reload the reviewed files and verify the mapped
milestone from a fresh baseline. Return the result and evidence directly to
the coordinator, even if blocked again. Never launch a nested recovery or
repeat the work after the coordinator returns.

## Report the standalone milestone

Report the milestone, changes and verification results in chat. For each
task ID give the expected and observed behaviour, reproducible commands or
actions, exit codes where applicable and the specific redacted evidence
requested by the task. Distinguish passed, failed and unrun checks. Report
**Milestone complete** only when all required checks pass and every task
has been checked off by Review Implementation; otherwise report
**Blocked**. A passing baseline is valid evidence, not a reason to add code.

Leave all task boxes unchanged and the work uncommitted. Do not edit
Workshop documents, stage changes, commit, push or start another milestone.
