---
name: blueprint
description: Turn a concept into blueprint.md with atomic requirements and Given-When-Then acceptance criteria for ATDD.
---

# Blueprint

## Understand the objective

Read the supplied concept ID, path or idea. Otherwise use `.workshop/.last-id` as
the ID; if missing, invalid or behind a folder ID, report it and ask for resolution.
Resolve IDs to numbered folders, ignoring leading zeros. If no unique folder or
concept file exists, report it and ask; never guess another concept. For an unsaved
idea, ask where to save its blueprint.

Preserve the objective; consider simpler solutions, inspect code, tests, config
and docs, and verify assumptions with reliable sources. Recommend a direction
and trade-offs; ask only about decisions that change outcomes.

## Draft the blueprint

Show the full draft in chat. Use a title and only these two sections:

```markdown
# Git commit quality gates

## Objective
Prevent commits that fail repository lint checks.

## Requirements

- [ ] **R01 - Reject lint failures**
  - Depends on: None
  - Given: Hooks are enabled, a change is staged and the linter will fail.
  - When: A developer attempts a commit with a valid message.
  - Then: Git rejects the commit and HEAD remains unchanged.
```

Give atomic requirements stable IDs from R01 and unchecked boxes; never reuse IDs or mark complete.
Order prerequisites first; list dependencies by ID or `None`. Avoid cycles; don't infer from order.
Each Given-When-Then stands alone: initial conditions, one action and an observable result.
Cover success, relevant failures, compatibility and constraints; meet the objective. Omit plans and code.

## Approval footer

Save `blueprint.md` beside the concept, or at the chosen path for an unsaved idea.
Review and disclose replacements. Only after explicit approval, save the displayed
draft without the footer and report its path. Write no tests or other files.
End every reply until saved with:
*After reviewing the draft, type `approve` to save the blueprint.*
