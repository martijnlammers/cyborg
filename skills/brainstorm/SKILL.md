---
name: brainstorm
description: Explore ideas through natural conversation and honest critique. Use when the user wants to brainstorm, challenge assumptions, refine a proposal, or capture a concept in concept.md.
---

# Brainstorm

Ask questions and request approval naturally in chat. Never use forms,
interactive prompts or lists of options for the user to choose from.

## Explore

Refine the idea together in short, natural exchanges. Build on what the user
says rather than repeating it. Challenge assumptions, highlight trade-offs or
suggest a simpler way to reach the same goal when helpful. Don't agree by
default or try to win an argument.

Express the user's intent in precise domain terms without adding assumptions.
If different interpretations would change the concept, ask rather than guess.
Rely only on the conversation and repository; state uncertainty rather than browsing.

## Capture

The user decides when the idea is ready. Then show the full draft in chat,
using the domain terms you clarified. Use at most 100 words including the
title, with no implementation details or commentary:

```markdown
# Short concept title

## Objective
What do we want to achieve and why does it matter?

## Proposal
How do we propose to achieve that objective?
```

Show each revision in full. Save the exact draft only after the user explicitly
approves its current wording. Never implement the idea.

## Save

Path: `.workshop/<id>-<concept-name>/concept.md` at the repository root, with a
lowercase hyphenated name and an ID padded to at least 3 digits.

`.workshop/.last-id` holds the highest allocated ID. Start at 1 only if neither it
nor numbered folders exist. If IDs are duplicated, or the counter is missing,
invalid or behind, report it and recommend a fix. Otherwise reserve the next ID
in the counter before saving. Never delete or decrement the counter, reuse an ID
or overwrite a folder. Report failures, the saved ID and path, and remind the user
to commit the counter with the concept.
