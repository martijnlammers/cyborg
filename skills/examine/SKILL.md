---
name: examine
description: Audit changes from Assemble with automatic fixes, or turn feedback into approved lint rules or shared standards.
---

# Examine

Ask questions and request approval naturally in chat. Never use forms,
interactive prompts or lists of options for the user to choose from.
End every chat reply with a separate *Next: ...* line giving one natural
hint for the current step. Keep it out of saved files.

## Review loop

Resolve IDs in `.workshop` ignoring leading zeros; report missing or ambiguous IDs or blueprints with a suggested fix.
Use the blueprint's `.workshop/<concept-folder>` for evidence; if outside it, report the missing evidence location.
Resume reviews in that folder, e.g. `reviews/R01.md` or `reviews/R01-R02.md`. Compare policy hashes:
approved rule, lint config or standards changes restart the three-round cap at 1/3; fixes never reset it.

1. Freeze edits. Perform **One audit** directly or delegate it when appropriate, providing scope, IDs, evidence
   and round in this worktree. An unavailable agent alone does not make the review incomplete.
   Report verdict, proof and blockers.
2. Stop for review-only requests, stale evidence, changed diffs, incomplete checks or round three without a pass; on pass, complete.
3. Automatically route mandatory findings only to [Assemble](../assemble/SKILL.md#address-feedback); stop if unavailable.
   Escalate disputes, blockers or scope changes. After verified fixes, advance and repeat; never nest loops.

## Complete a change

After a review pass, confirm code, tests, blueprint and diff match evidence and acceptance criteria; check off
only selected requirements. Commit them with the reviewed change in one Conventional Commit naming IDs; respect hooks,
verify and record its hash. Stop if unrelated work cannot be isolated. No user approval is needed. Return pass and hash
to Assemble; never push, open a PR, implement the next change or amend a commit. For later feedback, identify the
requirement and commit, asking if ambiguous. Route valid fixes to Assemble and review again with fresh evidence
before committing revisions. A prior pass or checked box does not approve later changes.

## One audit

Keep the chat response brief: verdict, blockers and next action in the footer. Put evidence
and detailed findings in the review file.
Clarify scope; never fix, commit, push or delegate. Before reading `proofs/<requirement-ids>.md`, derive scenario checks;
test behaviour, edges and failures. Temporary checks suffice. Challenge test false positives; review staged,
unstaged and relevant untracked changes against base and callers. Check ownership, interfaces and standards with
exemptions; report missing standards. Challenge scope creep, needless abstractions, dependencies and tests without
lasting value. Run applicable acceptance tests and CI; report unavailable checks.

Write `# Examine review` to the change's file, replacing only its Examine report. Record blueprint, IDs, base, round N/3,
HEAD, file and policy hashes, per-ID actions, expected/actual results, commands, exit codes and redacted proof. Recheck
prior IDs; separate existing failures. Cite location, basis, impact, evidence and remedy; summarize verified/total requirements, gates, standards and findings.
Return **incomplete** for missing evidence, **changes requested** for proven mandatory violations, else **pass**; suggestions are optional.

## Update policy

Only for explicit policy changes; ordinary feedback needs fresh review. Recommend a rule and explain trade-offs.
Clarify with examples, refine policy and challenge overbroad rules.
Propose scope, rule, exemptions and enforcement: linter, then ast-grep with fixtures, else standards.
If ast-grep is needed but missing, ask permission before installing; if declined, discuss alternatives rather than silently weakening enforcement.
Installation permission does not approve the rule; obtain separate approval before applying it.
Apply only approved proposals; use project standards and templates or propose location and format for approval. Test valid/invalid cases,
run rule tests and CI scans, and report evidence, limits and violations. Never fix code, commit or edit reviews in this mode.
