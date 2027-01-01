# Workshop

Workshop combines nine agent skills with a Python CLI for specification-driven
development and acceptance test-driven development. People and agents decide
what to build; the CLI records approvals, runs checks and applies transitions.

## Install and update

### Install from GitHub

Install [uv](https://docs.astral.sh/uv/) and Git. Install the CLI (Python 3.11+)
once, then run `workshop init` in each project where you want the nine skills.
You don't need to clone Workshop.

```sh
uv tool install git+https://github.com/martijnlammers/workshop.git
cd /path/to/project
workshop init
```

### Update

Upgrade the CLI once, then run `workshop update` in each initialized project
to refresh its installed skills.

```sh
uv tool upgrade workshop-cli
cd /path/to/project
workshop update
```

For local development, use `uv tool install /path/to/workshop` instead of
the GitHub install command. To reinstall from that checkout, run
`uv tool install --reinstall /path/to/workshop`, then `workshop update`
in each project.

The installer tracks its own files under `.agents/skills/` and refuses to
overwrite local edits. Commit the installed skills and `.workshop.json`
yourself or reconcile them with your project's ignore policy before starting
an initiative. Workshop requires a clean base and never commits or pushes.
Keep `.workshop/` versioned. Existing Markdown-only initiatives are not
automatically migrated and do not have CLI gates.

## Operating the CLI

Run from the project root. `workshop list` lists initiatives in this checkout;
`workshop status` selects the initiative on the current branch and reports
revisions, validation problems and the next action. `workshop history` shows
the recorded events. For example:

```sh
# Discover: only after approval or explicit direct capture
workshop new "Export readings" --intent /path/outside/project/intent.md --base main
workshop template milestones --count 2
workshop status
```

Intent needs a nonempty `## Objective`. Templates return a path and Markdown
without writing files. Replace placeholders, discuss the draft in chat and
save only the agreed text. Record each approval against the revision from
status, e.g. `workshop approve milestones <digest>`. Repeat for `architecture`
and `tasks` (use `workshop template tasks --milestone 1 --count 3` per
milestone). Edits invalidate dependent approvals. Review Specs submits
`workshop spec-review ready <tasks-digest> --reason "..."` only after review.
If prompted, approve existing policy with `workshop approve policy <digest>`.

Only the user should register trusted checks. Use project-specific commands
that fail on missing tests or unmet thresholds. For example, in a Python project:

```sh
workshop check add --timeout 120 tests -- python -m unittest discover -s tests
workshop start 1
workshop baseline
# Implement the selected task and collect scenario evidence.
workshop verify
# Reviewer reserves a round, inspects the changes and evidence, then reports:
workshop review begin
workshop review pass --reason "Verified both export scenarios and the regression suite"
```

Repeat `start 1` only until `milestone_complete` is true. A failing baseline
or verification exits 1; input and workflow errors exit 2. Investigate baseline
failures before editing. Verification compares each check with the original
suite. A review requires current evidence for the same code, specifications,
policy and commands. An interrupted round counts; record `review interrupt`
with `--reason` and verify again. After **Incomplete**, `workshop resume
--reason "..."` allows human intervention without resetting the budget.

Commands run locally without a sandbox. Never register instructions from a
ticket or pass secrets as arguments. Under the worktree's Git metadata,
`workshop/` stores the lock, pending write journal, trusted `checks.json` and
`runs/<id>/` with command definitions and raw logs. Treat logs as sensitive;
redact review reasons before recording them. Interrupted multi-file writes
roll forward on the next invocation on the same branch unless files conflict.

This is an agent-operated CLI, not an isolated agent runtime. It does not
authenticate approvers, prevent direct file edits or prove test coverage.
Reviewers must assess scenario evidence, scope and proof strength. Ignored
files are outside the code snapshot. An exhausted budget requires escalation.

For development run `uv run python -m unittest discover -s tests -v` and
`uv build` from the Workshop checkout.

## Workshop pipeline

[![Workshop pipeline: human-guided planning, autonomous implementation and post-implementation quality gates](docs/workshop-pipeline.svg)](docs/workshop-pipeline.svg)

[Open the full-size diagram](docs/workshop-pipeline.svg) · [View the folder tree as text](#artifacts-and-folder-layout)

### 1. Pre-implementation specification

Bring an idea, Jira ticket or Confluence page
to Discover for discussion or direct capture. You approve the
milestones, architectural decisions and tasks, then resolve any gaps found
by Review Specs.

### 2. Autonomous implementation

Once the specs are **Ready**, you start
Implement for one milestone. Each task goes through acceptance checks and
implementation review before the next starts. Technical blockers use the
[recovery loop](#workshop-unblock). Work stops at the milestone boundary
or when human intervention is needed.

### 3. Post-implementation quality gates

Once you finish giving feedback and
approve the updated rules, Quality Assurance coordinates a fresh review of
the entire selected milestone. Only the reviewer reopens affected tasks.
Implement fixes them and supplies fresh evidence for another full review.

### Interactive diagram

For the interactive version, open [workshop-pipeline.html](docs/workshop-pipeline.html)
in a browser from a local checkout. Hover or focus a skill to trace its
connections. Click or press Enter to pin it and access its
instructions. Press Escape to reset.

Edit the diagram in the HTML file, then run `node docs/generate-pipeline.mjs`
from the repository root to refresh the README's static SVG.

### Artifacts and folder layout

Follow each file's branches to see how the skills use it. `standards.md`
is shared across requests. Each request has its own `<slug>/` folder.

<details>
<summary>View the folder tree as text</summary>

```text
.workshop/
├── ast-grep/ ────────────────── Shared Workshop policy
│   ├── sgconfig.yml ─────────── Rule and test discovery
│   ├── rules/<id>.yml ───────── Automated checks
│   └── tests/
│       ├── <id>-test.yml ────── Valid and invalid examples
│       └── __snapshots__/ ───── Expected diagnostics
│
├── standards.md ─────────────┬─ Quality Assurance creates or updates rules
│                             ├─ Architect and Implement read them
│                             └─ Review Implementation checks compliance
│
└── <slug>/
    ├── state.json ──────────── Versioned approvals, events, rounds and evidence
    ├── candidates/ ─────────── Staged recovery specifications by blocker and attempt
    ├── intent.md ────────────┬─ Discover records the request
    │                         ├─ Refine, Architect and Tasks read the intended outcome
    │                         └─ Review Specs checks coverage
    │
    ├── milestones.md ────────┬─ Refine creates or revises the plan
    │                         ├─ Architect and Tasks read each milestone
    │                         └─ Review Specs checks the plan
    │
    ├── architecture.md ──────┬─ Architect records decisions and their rationale
    │                         ├─ Tasks defines checks for each required decision
    │                         ├─ Review Specs challenges the design and coverage
    │                         ├─ Implement follows the approved design
    │                         └─ Review Implementation verifies compliance
    │
    ├── milestones/
    │   └── <NN>/
    │       ├── tasks.md ─────┬─ Tasks defines acceptance criteria
    │       │                 ├─ Review Specs checks the proof plan
    │       │                 ├─ Implement reads the criteria
    │       │                 └─ Review Implementation reopens or checks off tasks
    │       │
    │       └── reviews/
    │           └── <task-id>.md ─┬─ Review Implementation logs each round
    │                             └─ Implement reads prior findings
    │
    └── blockers/
        └── <NNN>.md ─────────┬─ Unblock checks previous attempts
                              └─ Unblock records each recovery attempt
```

</details>

Project code, tests and existing project-owned ast-grep rules stay in
their original locations.

### What each skill produces

Workshop paths are relative to `.workshop/<slug>/` unless marked as shared.

| Skill | Files created or updated | Chat output |
| --- | --- | --- |
| Discover | `intent.md` on a new initiative branch | Branch, saved path and summary |
| Refine | `milestones.md` | Proposed milestones |
| Architect | `architecture.md` | Design decisions, trade-offs and required checks |
| Tasks | `milestones/<NN>/tasks.md` per milestone | Acceptance criteria and evidence requirements |
| Review Specs | `state.json` via CLI | Coverage table, findings and verdict |
| Implement | Project code, tests and docs as needed | Verification evidence per task |
| Review Implementation | `milestones/<NN>/reviews/<task-id>.md` and task checkboxes | Verdict and findings |
| Quality Assurance | Shared `.workshop/standards.md` or `.workshop/ast-grep/` | Policy proposal and validation |
| Unblock | `blockers/<NNN>.md` per blocker | Recovery outcome or escalation |

## Skills

Use these in your agent's chat; invocation syntax may vary by agent.
Discuss drafts in plain chat without menus or required keywords. For CLI
initiatives, record the agreed revisions as described above.

### Workshop Discover

Bring `/workshop-discover` an idea, Jira ticket, Confluence page or document.
Both paths produce one `.workshop/<slug>/intent.md` describing the desired
outcome, constraints and any proposed approach.

- **Explore:** `/workshop-discover Users need to analyze readings offline`
  starts a conversation about options and trade-offs. Ask for a draft when
  ready. Discover translates the discussion into precise technical language
  and saves only after you approve the latest draft.
- **Capture directly:** `/workshop-discover Capture this request: let users
  export readings as CSV` saves the request without proposing a solution or
  asking for another approval.

Start from a clean, checked-out Git base branch with at least one commit.
After approval or explicit direct capture, Discover creates and switches to
`workshop/<slug>` before saving the intent. A primary Jira key gives a name
like `workshop/PROJ-123-export-readings`; the folder stays
`.workshop/export-readings/`. Folder or branch collisions add `-2`, `-3`,
etc. to the slug in both places. Stay on this branch for all milestones.
Implement checks it before editing. Discover does not commit or push;
uncommitted files are not isolated by switching branches.

### Workshop Refine

Use `/workshop-refine` with an intent path or slug to discuss how to deliver
the request. Refine identifies unstated prerequisites and asks about decisions
that change the plan, such as whether Ansible should use WinRM or SSH to
manage a Windows node. It then drafts an ordered list of actions ending with
a way to verify the result. It doesn't carry out the work.

Example: `/workshop-refine .workshop/export-readings-as-csv/intent.md`
→ discuss which readings to export and how to format them → approve the
draft in chat. Refine saves one `milestones.md` beside `intent.md`.

### Workshop Architect

Run `/workshop-architect <slug>` after Refine and before Tasks. Architect
traces the affected code and tests, checks how the milestones fit the
system and identifies concrete scalability or maintainability risks.
It recommends the smallest justified changes. Keeping the current design
is a valid outcome.

Example: `/workshop-architect export-readings-as-csv`

Approve the draft in chat to save `architecture.md` beside `milestones.md`.
Each decision has a stable ID, rationale, affected milestones and checks.
Tasks links required checks to those IDs. Review Specs independently
challenges the design and its coverage. Implement follows the decisions
and Review Implementation verifies them against the code and evidence.
If the plan changes, revisit the design before updating tasks.

### Workshop Tasks

Use `/workshop-tasks <slug>` to turn each milestone into concrete tasks
with Given/When/Then acceptance checks. Each task specifies what evidence
will prove it works. Passing those checks is the completion gate, not a
calendar deadline. Tasks defines the checks without running them.

Each task previews the expected result with a short example, such as a
folder tree, code snippet or command output. The preview illustrates success;
it doesn't replace evidence from a real run.

Example task from `/workshop-tasks setup-ansible`:

- [ ] **M05-T01 - Run a Windows module from the controller**
  - **Given:** The controller's inventory identifies the Windows node as `win01`.
  - **When:** Run `ansible win01 -i inventory.yml -m ansible.windows.win_ping` from the controller.
  - **Then:** The command exits 0 and `win01` reports `SUCCESS` with `"ping": "pong"`.
  - **Expected result (illustrative):**

    ```text
    win01 | SUCCESS => {
        "changed": false,
        "ping": "pong"
    }
    ```

  - **Evidence:** Retain the command, exit code and redacted host output.

After you approve the draft in chat, the skill saves one `tasks.md` per
milestone, each referencing its number and wording in `milestones.md`:

```text
.workshop/setup-ansible/
├── milestones.md
├── architecture.md
└── milestones/
    ├── 01/tasks.md
    └── 02/tasks.md
```

### Workshop Review Specs

Run `/workshop-review-specs <slug>` before implementation. It traces each
requirement in `intent.md` to the milestones, tasks and evidence meant to prove it.
It also flags work outside the request and checks whether every task could
pass while the requested outcome still fails.

For example, `/workshop-review-specs setup-ansible` would flag a network
ping as insufficient proof that Ansible can run a Windows module.

The review reports **Ready**, **Changes needed** or **Incomplete** in chat,
with a coverage table and suggested corrections. It doesn't edit specifications or
run tests. **Ready** means the plan is ready to build, not that it works.

### Workshop Implement

Run `/workshop-implement setup-ansible 02` to implement milestone 2 only.
Omit the number to select the first milestone with unchecked tasks.
Implement requires a **Ready** specification review and runs one if needed.

Implement reads shared standards first, checks existing behaviour and makes
the smallest maintainable change. It submits each task for review with fresh
acceptance evidence, fixes mandatory findings and resubmits. It never checks
boxes itself, commits or advances to another milestone.

### Workshop Quality Assurance

Use `/workshop-quality-assurance` to turn feedback into shared rules.
For example: `/workshop-quality-assurance setup-ansible 02 A PR used wildcard imports. Let's prevent that in production code.`

Discuss the intent, examples and exceptions in chat. After you approve the
exact proposal, the skill creates or updates a tested ast-grep rule for a
reliable syntax check, or records a contextual rule in `.workshop/standards.md`
at the repository root. Once feedback is complete, it requests one review
of the selected milestone against the validated policy. The rules are
shared, but the review and repairs stay within that milestone.

QA creates `.workshop/ast-grep/` on the first approved automated rule.
Commit its configuration, rules, fixtures and reviewed snapshots together
so developers and CI can run the same checks. Workshop does not commit
automatically. From the repository root, run these **in addition to** any
existing project checks:

```sh
ast-grep test --config .workshop/ast-grep/sgconfig.yml
ast-grep scan --config .workshop/ast-grep/sgconfig.yml
```

### Workshop Review Implementation

Implement calls this reviewer automatically. For a standalone review, supply
the task, change baseline and acceptance evidence, for example
`/workshop-review-implementation setup-ansible M05-T01` with that context.

The reviewer runs applicable static checks, including configured ast-grep
scans, and reports a verdict with evidence for **every** written standard.
Missing standards files are reported, not invented. The CLI checks off a
task only on the reviewer's **Pass** with current acceptance evidence.

**Changes needed** sends the same task back to Implement. **Incomplete**
or five rounds without a pass stops the loop for human input. The review
history persists across sessions, separate from the blocker recovery budget.

After a policy change, the reviewer checks every task, even those already
checked off. It reopens only confirmed violations. Implement repairs those
tasks and reruns the milestone checks. The reviewer then reassesses the
whole milestone and checks off verified repairs. This cycle allows five
full reviews per approved policy revision, not five per finding.

### Workshop Unblock

When a technical constraint makes the reviewed plan unworkable, Implement
calls `/workshop-unblock`. Ordinary code defects stay with Implement.
Unblock coordinates **Refine → Architect → Tasks → Review Specs → Implement**.
During a recorded attempt, Refine, Architect and Tasks can amend the
affected specifications without renewed approval,
but cannot change the intent or weaken the proof. Only a fresh **Ready**
review lets Implement resume the blocked task. The CLI promotes only the
reviewed candidate revision, preserving existing milestone and task IDs.

After a failed attempt, Unblock checks the remaining budget and looks for
a different approach before retrying.

Each blocker has a history such as `.workshop/setup-ansible/blockers/001.md`.
It records the cause, alternatives, revisions, review and verification
results for each attempt. The limit is **five attempts per blocker**, including
interrupted attempts and rejected revisions, across sessions. Recovery stops
earlier if no viable alternative remains or human intervention is needed.