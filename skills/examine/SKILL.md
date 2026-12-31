---
name: examine
description: Audit changes from Assemble with automatic fixes, or turn feedback into approved lint rules or shared standards.
---

# Examine

## Review loop

Resume `review.md` for the same change. Before applying the three-round cap,
compare rule, lint config and standards hashes. Approved policy changes restart
at 1/3 even after a pass or round three; implementation fixes never reset it.

1. Freeze edits. Give a fresh independent agent **One audit** in this worktree
   with scope, IDs, evidence and round. If unavailable, mark incomplete.
2. Report verdict, proof and blockers. Stop on review-only requests, stale
   evidence, changed diffs, incomplete checks, a pass or round three.
3. Automatically route mandatory findings only to [Assemble](../assemble/SKILL.md#address-feedback).
   If Assemble is not installed, report the missing dependency and stop.
   Escalate disputes, blockers or scope changes. After verified fixes, advance
   the round and repeat. Never nest loops or approve commits.

## One audit

Clarify scope. Never fix, commit, push or delegate. Before reading Assemble proof,
derive checks from each selected scenario. Test real behaviour, edge cases and
failures. Temporary checks suffice. Challenge false positives in Assemble tests.
Review staged, unstaged and relevant untracked code against the base and callers.
Check ownership, interfaces and every applicable project standard and exemption.
Find the project's documented standards; report when none are available.
Challenge scope creep, needless abstractions, dependencies and permanent tests
without lasting regression value. Discover and run the project's applicable
acceptance tests and CI checks without fixes. Report unavailable checks as
missing evidence.

Write `# Examine review` to root `review.md`, replacing only an Examine report.
Record round N/3, HEAD, file and policy hashes, per-ID actions, expected vs
actual results, commands, exit codes and redacted proof. Recheck prior IDs.
Separate existing failures. Cite location, basis, impact, evidence and remedy.
Summarize verified/total requirements, gates, standards and findings.
Return **incomplete** for missing evidence, **changes requested** for proven
mandatory violations, else **pass**. Suggestions are optional.

## Update policy

`/examine <feedback>` skips review. Use examples to clarify intent and challenge
overbroad rules. Refine existing policy. Propose scope, rule, exemptions and
enforcement: linter first, then ast-grep with fixtures, else project standards.
End each pending proposal with: *Type `approve` to apply the proposed rule.*
Apply only the explicitly approved proposal. Use the project's standards and
template for judgement; if none exist, propose a location and format for approval.
Test valid and invalid cases; run rule tests and CI scans for automation.
Report evidence, limits and violations. Never fix code, commit or edit `review.md`.
