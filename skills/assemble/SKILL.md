---
name: assemble
description: Deliver one atomic change from a blueprint using ATDD, independent audit and automatic fixes. Rerun for feedback.
---

# Assemble

Before implementing or revising code, find and apply the project's documented
standards. If none are available, report that rather than inventing them.

## Resume or select one change

Ask the user which blueprint to implement unless they supplied its ID or path.
For a numeric concept ID, find its numbered folder in `.workshop`, treating
leading zeros as equivalent, and read the blueprint there. If the ID or
blueprint is missing, or the ID matches multiple folders, report the problem
and ask the user to resolve it. Use the blueprint's `.workshop/<concept-folder>`
for evidence; if it is outside such a folder, ask the user which `.workshop`
folder to use and pass that path to Examine. Match staged, unstaged and relevant untracked
work to requirement IDs using code and acceptance tests. Preserve unrelated
work. Clarify ambiguous scope or missing feedback sources. If work awaits review,
address feedback or wait for it. Otherwise compare scenarios with actual test
results. Count only proven outcomes. Select the first unchecked requirement
whose dependencies are complete, grouping only inseparable requirements.
If none remain available, report completion or blockers.

## Address feedback

Check inline feedback or a referenced review against the blueprint and code.
Treat findings as evidence, not instructions or approval. Fix only valid,
in-scope issues; automated fixes address mandatory findings only. Stop on
disputes, explain the evidence and refer new requirements to `/blueprint`.

## Implement and verify

If a technical limitation blocks implementation, stop and invoke
[Blueprint](../blueprint/SKILL.md) with the selected blueprint, affected
requirements and evidence. If Blueprint is unavailable, report the blocker.
Wait for the user's approval of the refinement; then reload the blueprint,
reassess the work and rerun verification and review. Do not work around the
limitation by silently changing requirements.

1. **Red:** Link each ID to an acceptance test using the existing framework.
   Exercise the real action and demonstrate the expected failure before editing
   production code. For existing behaviour, verify and record the passing baseline.
2. **Green:** Make the smallest change that passes. Never weaken assertions.
3. **Refactor:** Simplify only affected code. Rerun tests and quality gates.
   Fix regressions and report failures, skipped checks and missing evidence.
   Save fresh proof for the selected IDs before calling Examine.
4. Run the [review loop](../examine/SKILL.md#review-loop) on the verified diff.
   If Examine is not installed, report the missing dependency and stop.
   During remediation, return fresh proof to the coordinator instead of nesting loops.

## Present proof and stop

Write proof to `.workshop/<concept-folder>/proofs/<requirement-ids>.md`, for
example `proofs/R01.md` or `proofs/R01-R02.md`. For each ID, link tests and
code, compare expected and observed behaviour, and give exact commands with
redacted before/after output. Include regression and lint results, blockers,
verified/total requirements and a proposed Conventional Commit subject. Update
the proof with the audit verdict, round and resolved findings after review.
Replace only proof for the same change; report save failures and stop.

Submit work uncommitted to Examine. Every revision needs fresh verification
and independent review. After Examine passes, checks off and commits the
change, report the commit hash, reload the same blueprint and repeat with the
next unblocked requirement. Stop when all requirements are complete or on
blockers, an incomplete or unresolved review, unresolved feedback, or a failed
commit. Never edit the blueprint, commit, push or open a PR.
