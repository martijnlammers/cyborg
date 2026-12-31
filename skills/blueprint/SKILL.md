---
name: blueprint
description: Turn a concept into blueprint.md with atomic requirements and Given-When-Then acceptance criteria for ATDD.
---

# Blueprint

## Understand the objective

Read the supplied concept or the repository's `concept.md`. If neither
exists, ask for the idea in plain language. Preserve the objective, but
challenge the proposal when a simpler solution would serve it better.

Inspect relevant code, tests, configuration and documentation. Verify
material technical assumptions with reliable sources. Recommend a direction
and explain trade-offs briefly. Ask only about unresolved decisions that
would change the outcome.

## Draft the blueprint

Show the full draft in chat. Use a title and only these two sections:

```markdown
# Git commit quality gates

## Objective
Prevent commits that fail repository lint checks.

## Requirements

### R01 - Reject lint failures
- Given: Hooks are enabled, a change is staged and the linter will fail.
- When: A developer attempts a commit with a valid message.
- Then: Git rejects the commit and HEAD remains unchanged.
```

Give each behaviour a stable, unique ID starting at R01. Never reuse an ID
for a different behaviour. Each scenario must stand alone: initial conditions,
one action and an observable pass/fail outcome. Cover success, relevant
failures, compatibility and essential constraints as testable requirements.
Check that the scenarios together meet the objective. Omit implementation
plans, code, progress and checkboxes.

## Approval footer

Review and disclose any replacement first. End every reply until saved with:
*After reviewing the draft, type `approve` to create `blueprint.md`.*
Only after explicit approval of the displayed draft, save it in the repository
root without the footer. Write no tests or other files.
