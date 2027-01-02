---
name: workshop-unblock
description: Coordinate recovery when a Workshop implementation cannot proceed under the current specification. Record up to five attempts per blocker, revise milestones and tasks, review the amended specs and return to Implement.
---

# Workshop Unblock

**Default: standalone.** Direct `/workshop-unblock` coordinates recovery
itself. Ignore all manager instructions below unless Workshop Manager
explicitly delegated this assignment in the current turn. A CLI-managed
blocker does not imply a manager handoff.

On a [managed handoff](../workshop/SKILL.md#managed-handoff), return the
blocker, attempt, candidate path and required specialist work to Workshop
Manager instead of invoking specialists below. Reuse an open attempt.
Return the review requirement, recorded recovery outcome or escalation to
the manager; never resume Implement yourself.

Coordinate one recovery loop. Do not implement changes yourself. Start from
Implement's blocked milestone, task IDs, failed action, expected and actual
results, partial work and remaining checks. For a direct invocation, use the
supplied slug and blocker report or existing record. If the target or evidence
is unclear, ask one focused question in chat rather than guessing.

## CLI-managed initiatives

If `state.json` exists, use the CLI instead of the manual file, counter
and live amendment steps below. Confirm the manager's current snapshot
(standalone: `workshop status`) identifies the
blocked task. Use `workshop recover begin --reason "<redacted rationale>"`
once per new attempt. For a manager delegation add `--managed` to `begin`
so the CLI tracks candidate handoffs. In that mode report **Unblock →
Workshop Manager** with the open attempt. End only the Unblock role.
In the same turn the manager must now run `workshop next --context --since
<pre-handoff-progress>` and coordinate the returned action.
On return with a candidate verdict, verify the attempt and revision
before recording it.
If new risk invalidates Lightweight, interrupt any open candidate with
`workshop recover interrupt --reason "<risk>"`, then record `workshop
escalate --reason "<risk>"` and return. Never promote in place of consent.
Give Refine, Architect, Tasks and Review Specs only
the candidate directory from status as the specification root. Preserve
existing task and milestone identities, completed work and original intent.

For managed `reject_candidate` record rejection with the CLI reason.
For `promote_candidate` confirm the recorded Ready revision in history.
After an independent Ready verdict run `workshop recover pass <candidate-revision>
--reason "<review findings>"` with the exact reviewed revision. Return
the outcome to the manager if managed; only standalone recovery resumes
Implement at the new baseline on success. Record rejected or interrupted
attempts with `workshop recover reject` or `workshop recover interrupt` and
`--reason`. Escalate incomplete reviews, exhausted budgets and unsupported
changes. Never edit live specs, counters or histories to bypass the CLI.

## Identify the blocker

Read `intent.md`, the plan, `architecture.md`, relevant task files and existing blocker records.
Distinguish a technical constraint on the plan from an ordinary code defect
that Implement can fix without changing the specs. Identify the underlying
cause from evidence, not just the latest error message.

Use one `.workshop/<slug>/blockers/NNN.md` per blocker, starting at `001.md`.
Match by affected objective and underlying constraint, even if task IDs,
milestone numbers or symptoms change. Reuse the matching history across
sessions. For a new blocker use the next unused number; never overwrite a
record. Record the original stopping point, redacted evidence and root cause.

## Bound and record every attempt

Count all attempts in the record, including failed and interrupted attempts.
Never start attempt 6. Before any recovery work, append `Attempt N/5` with
status **In progress** and the current evidence. On restart, reconcile an
unfinished attempt against the files and available results. Record it as
interrupted if its outcome cannot be verified. Never silently replay it.
If history is ambiguous or a record cannot be read or written, stop and
report the problem rather than starting a fresh counter.

Append progress after each step: alternatives considered, selected approach
and rationale, affected milestone and task IDs, what changed, review verdict
and findings, implementation evidence and final status. Redact secrets.
Record skipped stages and why. Preserve prior entries.

## Run one attempt

Keep the intent, explicit constraints and strength of proof unchanged. Never
bypass policy or authorization, discard partial work, silently invalidate
completed tasks or retry a failed approach without new evidence. If no
viable alternative exists, escalate immediately.

In managed mode return each required handoff below to Workshop Manager
with the relevant inputs. Only standalone Unblock invokes skills.

1. Invoke [Refine](../workshop-refine/SKILL.md) in recovery mode with the
   active record and evidence. Amend only the affected milestones and their
   dependencies. Identify the milestone that replaces the blocked work.
2. Invoke [Architect](../workshop-architect/SKILL.md) in recovery mode with the
   same record, evidence and milestone mapping. Revalidate the design and
   record affected decision IDs. Stop on unresolved conflicts.
3. Invoke [Tasks](../workshop-tasks/SKILL.md) in recovery mode with the
   same record, revised plan and design. Update all affected task files, including
   downstream assumptions, references and acceptance checks. Preserve
   unrelated tasks and completed work.
4. Run [Review Specs](../workshop-review-specs/SKILL.md) on the full saved
   specification against the original intent. Only a fresh **Ready** verdict
   permits implementation. **Changes needed** ends this attempt with the
   findings. **Incomplete** requires escalation.
5. Return the reviewed plan, mapped milestone and partial work to
   [Implement](../workshop-implement/SKILL.md) under this coordinator.
   Resume only the blocked milestone or its replacement. Require fresh
   verification; a passing spec review alone does not resolve a blocker.

Refine, Architect and Tasks may save these amendments without renewed user approval.
This exception applies only to the active recorded attempt. Escalate if a
user decision or changes to completed work are needed, access or a required
skill is unavailable, or a save fails. Identify any partially
applied amendments; never resume implementation on an incomplete revision.

## Close or retry

On **Milestone complete**, append **Resolved** and the verification evidence,
report the record path and return Implement's handoff. Escalate implementation
review stops directly to the user; never use recovery to reset the separate
five-round task review limit. On specification review rejection
or another blocked implementation, append **Failed** and the reason. Only
start a new numbered attempt from Refine if there is a distinct viable
correction and fewer than five attempts have been used. Keep the same budget
throughout recovery, even for new errors. Never nest recovery loops.

After five unsuccessful attempts, or on earlier escalation, append
**Escalated**, report the record path, attempts used, remaining work and
the specific decision or intervention needed. Stop; never reset the limit
automatically.
