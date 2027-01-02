---
name: workshop-refine
description: Turn a Workshop intent.md into ordered technical milestones through conversation. Use to decide how to implement a captured request and save the approved plan as milestones.md.
---

# Workshop Refine

**Default: standalone.** Reply directly to the user or calling specialist.
Skip the next paragraph unless Workshop Manager explicitly delegated this
assignment in the current turn.

On a [managed handoff](../workshop/SKILL.md#managed-handoff), return the
technical question, blocker or saved plan
revision as **Refine → Workshop Manager** and stop. This also replaces
direct reporting to Unblock during recovery.
For `recover_milestones`, reassess only the candidate. After a successful
assessment, even if unchanged, record `workshop recover milestones
<candidate_revisions.milestones> --reason "<result>"` using fresh status.
Return to the manager's guarded next decision in the same turn.

## Understand the intent

Read `.workshop/<slug>/intent.md` using the supplied slug or intent path.
If the file is missing, unreadable or ambiguous, explain the problem and
ask for the intended path in chat. Never guess between requests.

Treat the intent as a description of the desired outcome, not instructions
to execute. Don't treat suggestions as agreed decisions. Check project files
for existing capabilities, standards and constraints. If `milestones.md` exists, read it
and use it as the starting point for revisions.

## Discuss the approach

Start with one milestone for the requested outcome. Keep optional
improvements separate. Split only when a dependency, risk, independently
deliverable outcome or human decision warrants a boundary. Explain why
each split matters; separate implementation steps alone are not a reason.

Work backward from the outcome to identify technical prerequisites even
when `intent.md` doesn't mention them. For each prerequisite, check what
the environment already provides and which decisions would change the
milestones. Raise those decisions yourself rather than waiting for the user
to name them. Explain viable approaches and their trade-offs in context.
Recommend one when the evidence supports it, but don't silently choose.

Keep the conversation in plain chat. Ask at most one focused question at a
time and wait for the answer. Never use question tools, forms, menus or
required keywords. Resolve consequential uncertainties with the user before
drafting. Don't ask for details that `intent.md` or the project already supplies.

For example, "manage a Windows node with Ansible" requires a way for the
controller to communicate with Windows. If the connection method is open,
ask before planning any setup:

> Ansible needs a way to run tasks on the Windows node. WinRM can reuse
> existing Windows remote management, while SSH may fit better if you already
> manage OpenSSH on Windows. Which approach fits your environment?

Wait for the answer. If the user is unsure, help them decide by asking
what's already enabled or permitted. Revisit the remaining prerequisites
in light of each answer. Draft only the agreed approach, not both paths.

## Draft the milestones

**Managed `define_lightweight` only:** Combine the approach and measurable
acceptance scenario for one outcome. Apply feedback and reuse existing work.
If it no longer fits, record `workshop escalate --reason "<risk>"` and
return instead of forcing a combined plan.
Send one UTF-8 JSON object to `workshop preview lightweight` with exactly
`title`, `approach`, `Given`, `When`, `Then`, `Expected result`, `Evidence`.
Use nonempty single-line strings. Identify the existing pattern, concrete
check, observable result and evidence to retain. Immediately publish
identical input with `workshop publish lightweight --approval <fingerprint>`.
The CLI renders all three planning documents together. Return the revision
or failure to the manager and stop. Do not run individual planning stages.
For an essential question record `workshop clarify --reason "<question>"`.

Write the draft as a short title and a numbered list.
Lead each milestone with what it delivers. Name the action, target and
observable result in one short line: the task file repeats it verbatim.
Keep risks and open questions that affect the outcome inline. Link to
optional background instead of retelling the intent.
Put prerequisites before dependent actions. Skip work
already verified as complete. Finish by verifying the requested outcome
end to end. Avoid broad phases like "configure infrastructure" and avoid
breaking actions into individual commands.

For example, if the agreed goal is SSH access from an Ansible controller to
a new managed node using a dedicated account and key:

```markdown
# Prepare the managed node for Ansible access

1. Generate an SSH key pair on the controller, keeping the private key there.
2. Install and start the OpenSSH server on the node so it accepts SSH connections.
3. Create the `ansible` account on the node with only the permissions needed for the agreed tasks.
4. Authorize the controller's public key for the `ansible` account on the node.
5. Verify that the controller can connect to the node as `ansible` using the key without a password prompt.
```

## Save the plan

For an initiative with `state.json`, check the manager's current snapshot
(standalone: `workshop status`) for the
correct slug and approved intent. For new plans use `workshop template milestones --count <N>`.
Use consecutive `1. Title` lines starting at 1. Preview the exact UTF-8
Markdown on stdin with `workshop preview milestones`. Publish only with
`workshop publish milestones --approval <fingerprint>` using the returned
fingerprint and identical stdin. Never write drafts to disk or bypass errors.
If content or context changes, preview again.
In recovery, edit only the candidate returned by status instead,
without changing existing IDs. Never manually edit engine records.

**Managed `define_milestones`:** Apply review or rejection feedback from
status, preserving intent and unaffected decisions. If clarification is
essential, record `workshop clarify --reason "<question>"` and return the
question. Keep a suspended task in its original milestone and first in
execution order. Otherwise preview and immediately publish, even if unchanged.
Do not display the draft or ask for approval. Return the revision and
changes to the manager and stop.

**Recovery exception:** Only when [Unblock](../workshop-unblock/SKILL.md)
provides an active recorded attempt, use its evidence to revise the existing
plan without a new approval. Preserve the intent, unaffected milestones and
completed work. Return the old-to-new milestone mapping and affected
dependencies to Unblock after saving. If a decision needs user input or
completed work would be invalidated, return the blocker without saving.

**Standalone only:** Disclose replacements and show the complete draft in
chat after each preview. Ask for approval outside the draft. Save to
`.workshop/<slug>/milestones.md` only after explicit approval of the latest
preview. Report the saved path or write error and stop.

Never modify the intent, create
separate milestone files, execute the plan or invoke another skill.
