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

## Contributing

Enable the commit-message hook in each clone:

```sh
git config core.hooksPath .githooks
```

Commit subjects use `type(scope)!: description`, with scope and `!` optional.
Allowed types are `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`,
`refactor`, `revert`, `style`, and `test`. For example:
`fix(assemble): report missing checks`. The hook requires Python 3.
