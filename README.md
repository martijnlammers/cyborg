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
Replies include a next-step hint. Brainstorm shows it until the concept is saved.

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

Independently review changes, run checks, and report findings. In the Assemble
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