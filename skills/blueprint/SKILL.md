---
name: blueprint
description: Turn a concept into blueprint.md with atomic requirements and Given-When-Then acceptance criteria for ATDD.
---

# Blueprint

Ask questions and request approval naturally in chat. Never use forms,
interactive prompts or lists of options for the user to choose from.
End every chat reply with a separate *Next: ...* line giving one natural
hint for the current step. Keep it out of saved files.

## Understand the objective

For refinement, read the supplied blueprint and its concept. Otherwise read the
supplied concept ID, path or idea; if absent, use `.workshop/.last-id` as the ID.
If that counter is missing, invalid or behind a folder ID, report it and recommend
a fix. Resolve IDs ignoring leading zeros; report missing/ambiguous folders or
files. For unsaved ideas, use the numbered concept
folder, or report that no concept folder exists.

Preserve the objective; consider simpler solutions and inspect repository code,
tests, config and docs. Do not browse or fetch external sources. State uncertain
assumptions; if outside verification is essential, request a user-provided source.
Recommend a direction and explain trade-offs. Ask for clarification only if blocked.

## Draft the blueprint

Keep discussion concise. For approval, show the full draft and use the footer
to request approval. Use a title and only these two sections:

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

Give new atomic requirements stable IDs from R01 and unchecked boxes; never reuse IDs.
Preserve checked status for unchanged requirements; disclose effects on completed work.
Order prerequisites first; list dependencies by ID or `None`. Avoid cycles; don't infer from order.
Each Given-When-Then stands alone: initial conditions, one action and an observable result.
Cover success, relevant failures, compatibility and constraints; meet the objective. Omit plans and code.

## Approval

Save refinements at the selected path; otherwise save beside the concept or at the
chosen path. Disclose replacements. Only after explicit approval, save the displayed
draft as `blueprint.md` without the approval request and report its path. Write no other files.
