# Workshop

Workshop is an agent skill repository used which support SDD/ATDD methodologies in tandem with agentic workflows.

## Install and update

Install the latest [Node.js](https://nodejs.org/), then install the skills:

```sh
npx skills add martijnlammers/workshop
```

Add `-g` to install for your user instead. To update installed Workshop skills:

```sh
npx skills update --source martijnlammers/workshop
```

## Skills

Use these in your agent's chat; invocation syntax may vary by agent.
Questions and approvals happen in plain chat, without menus, forms or required keywords.
Workshop Intake and Discover have no next-step prompts. The other skills
include a next-step hint; Brainstorm shows it until the concept is saved.

### Workshop Intake

Give `/workshop-intake` a Jira ticket, a Confluence page or your own comments.
It records what was requested in `.workshop/<slug>/intake.md` without asking
for approval, refining the idea or starting implementation.

Example: `/workshop-intake Let users export readings as CSV` could create
`.workshop/export-readings-as-csv/intake.md`.

### Discover

Bring a Jira ticket, Confluence page or rough idea. Discover helps clarify
what you need, challenges assumptions and suggests simpler approaches in
plain chat. If it can't read a linked source, paste the relevant text.

Ask for a draft when you're ready. Discover translates the discussion into
a technical **Objective** and **Proposal** in chat. Only after you approve
the wording does it save `initiative.md` in a new numbered `.workshop`
folder. Discover and Brainstorm share the same ID sequence.

Example: `/discover Our devices send readings faster than we can process them`
→ discuss what should happen during bursts → "Draft the initiative" → "Looks good, save it."

### Brainstorm

Refine an idea through conversation and honest feedback. Brainstorm asks before
drafting an **Objective** and **Proposal** in chat. Only after you approve the
draft does it save `concept.md` in a numbered `.workshop` folder.

Example: `/brainstorm Explore adding search` → say "capture this idea" → "Looks good, save it."

### Blueprint

Turn a concept into ordered, checkable requirements with acceptance criteria.
Supply a concept ID or omit it to use the latest ID. Blueprint can also refine
an existing blueprint; new drafts and refinements require your approval.

Examples: `/blueprint 001` or `/blueprint Refine the requirements for concept 001`.

### Assemble

Implement a selected blueprint one requirement at a time using acceptance tests.
Assemble automatically invokes Examine after each change. When Examine approves,
it checks off the requirement and commits the change; Assemble then continues.
If a technical limitation blocks progress, it asks Blueprint to
refine the requirements and waits for your approval. Install Assemble and
Examine together.

Example: `/assemble 001`

### Examine

Review changes, run checks, and report findings. In the Assemble
workflow, Examine routes mandatory fixes back to Assemble and, after a passing
review, checks off and commits the work without further approval. You can also
request a review without a commit.

Examine can propose a policy update instead of reviewing code. It asks for
approval before applying the rule and, if needed, before installing ast-grep.
After an approved policy change, request a fresh review; the review-round limit
restarts.

Examples:

- `/examine Review requirement R01 of concept 001 without committing`
- `/examine Update the policy to prohibit wildcard imports`
- `/examine Re-review requirement R01 of concept 001 without committing`