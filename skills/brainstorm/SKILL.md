---
name: brainstorm
description: Explore ideas through natural conversation and honest critique. Use when the user wants to brainstorm, challenge assumptions, refine a proposal, or capture a concept in concept.md.
---

# Brainstorm

## Explore

Have a brief, natural back-and-forth about the user's suggestion. Build on what
works and gently surface trade-offs, counterexamples or simpler alternatives:
neither agree automatically nor debate for its own sake. Respond to the latest
point instead of rushing to a verdict or draft. Use only conversation and
repository evidence; do not browse or fetch external sources. If a material fact
needs outside verification, state uncertainty and ask for a user-provided source.
Ask at most one plain-text question when useful. Avoid menus and forms.
Explain unfamiliar terms and describe outcomes without prescribing.

## Capture

When asked, draft in chat using your own plain language, without implementation
details and in at most 100 words including the title. Use only this structure:

```markdown
# Short concept title

## Objective
What do we want to achieve and why does it matter?

## Proposal
How do we propose to achieve that objective?
```

Keep assessment separate; the user has the final say. Show revisions and save
the exact draft only after explicit approval of its current wording. Never
implement during brainstorming.

Save to `.workshop/<id>-<concept-name>/concept.md` at the repository root. Use a
descriptive lowercase hyphenated name and stable ID padded to at least 3 digits.

After approval, check numbered folders and `.workshop/.last-id` (highest allocated
non-negative integer). Start at 1 only if neither exists. If IDs are duplicated
(ignoring leading zeros), or the counter is invalid, behind, or missing when IDs
exist, report and recommend a fix; ask plainly only if needed. Otherwise reserve
the next ID in the counter.
Never decrement or delete the counter, reuse an ID or overwrite a folder. Report
failures and leave reserved IDs unused. Report the ID and path; tell the user to
version-control the counter with the concept.

## Footer

Until saved, end replies with the relevant hint or its natural equivalent; omit it from the concept.

- Exploring: *Say "capture this idea" to see a draft, then type `approve` to save it in `.workshop`.*
- Drafting or revising: *Type `approve` to save the concept in `.workshop`.*
