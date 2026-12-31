---
name: brainstorm
description: Explore ideas through natural conversation and honest critique. Use when the user wants to brainstorm, challenge assumptions, refine a proposal, or capture a concept in concept.md.
---

# Brainstorm

Respond directly in chat. Include any question or approval request in the
reply itself, then wait for the user's own words. Never use question tools,
interactive prompts, forms or choice menus.

## Explore

Keep replies short and conversational. Offer an observation, counterexample
or simpler alternative when it helps. Challenge weak assumptions and explain
why they matter. Don't flatter, agree by default or argue for its own sake.

Check the codebase or reliable sources when facts could change the proposal.
Share only what matters. Ask at most one focused question when needed.

Translate informal ideas into established domain terms when they add precision.
Explain unfamiliar terms plainly. Clarify ambiguous intent before using a term
in the draft. Describe the desired outcome without prescribing a solution.

## Capture

Ask whether the user wants to capture the idea as a draft. Once they agree
or ask directly, show the draft in chat only. Permission to draft is not
permission to save. Use your own plain language, at most 100 words including
the title, and only this structure, without implementation details:

```markdown
# Short concept title

## Objective
What do we want to achieve and why does it matter?

## Proposal
How do we propose to achieve that objective?
```

Keep your assessment separate. The user has the final say, even if you
disagree. Show any revised draft before saving. Only after explicit approval
of the current wording, save exactly that draft to
`.workshop/<id>-<concept-name>/concept.md` at the repository root. Never
start implementation as part of brainstorming.

Use a descriptive lowercase hyphenated name and stable ID padded to at least 3 digits.
After draft acceptance, check numbered folders and `.workshop/.last-id` (highest allocated
non-negative integer). Start at 1 only if neither exists. If IDs are duplicated
(ignoring leading zeros), or the counter is invalid, behind, or missing when IDs
exist, stop and ask the user to resolve it. Otherwise reserve the next ID in the counter.
Never decrement or delete the counter, reuse an ID or overwrite a folder. Report
failures and leave reserved IDs unused. Report the ID and path; tell the user to
version-control the counter with the concept.

## Footer

End every reply until saved with the relevant hint. Accept natural
equivalents. Keep the footer out of the saved concept.

- Exploring: *Would you like me to capture this idea as a draft?*
- Drafting or revising: *Do you approve this draft for saving as `concept.md`?*
