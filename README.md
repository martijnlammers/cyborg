# Workshop

Skills for building software together with AI: brainstorm an idea, turn it into
a blueprint, build it, and audit the result.

## Install

Install with the [skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add martijnlammers/workshop
```

Select the skills and agents you want. Installation targets the current project
by default; add `-g` to install for your user instead. Review the skills and
their instructions before using them.

The `assemble` and `examine` skills depend on each other for their review and
remediation workflow, so install both together. `brainstorm` and `blueprint`
can be installed independently.

Assemble and Examine use the consuming project's standards and checks rather than
bundling project-specific policy. Make those standards and checks discoverable
in the project, and verify the skills with your chosen agent.

Approved brainstorms are saved as `.workshop/001-concept-name/concept.md` in
the consuming repository. The persistent `.workshop/.last-id` counter prevents
reuse locally; include it in version control. Give Blueprint an ID or path, or let
it use the most recently allocated ID. IDs can collide on parallel
branches; allocation and ID lookup detect duplicates, but merges do not
automatically check them. Resolve duplicates before using an ambiguous ID.
Blueprint saves ordered, checkable requirements beside the concept. Assemble asks
which blueprint to use if none was supplied, then implements requirements in
order. After each independent pass, Examine checks off and commits the change;
Assemble continues until complete or blocked. Later feedback triggers fresh review.
For each change, Assemble saves proof in the concept folder's `proofs/`
directory and Examine saves its review in `reviews/`.
If a technical limitation blocks implementation, Assemble asks Blueprint to
refine the requirements and waits for your approval before continuing.
Existing unnumbered and root `concept.md` files remain supported.

## Contributing

Enable the commit-message hook in each clone:

```sh
git config core.hooksPath .githooks
```

Commit subjects use `type(scope)!: description`, with scope and `!` optional.
Allowed types are `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`,
`refactor`, `revert`, `style`, and `test`. For example:
`fix(assemble): report missing checks`. The hook requires Python 3.
