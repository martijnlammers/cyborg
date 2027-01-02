# Workshop

Workshop combines a manager and nine specialist skills with a Python CLI for specification-driven
development and acceptance test-driven development. People and agents decide
what to build; the CLI records approvals, runs checks and applies transitions.

## Install and update

### Install from GitHub

Install [uv](https://docs.astral.sh/uv/) and Git. Install the CLI (Python 3.11+)
once, then run `workshop init` in each project where you want the eleven skills.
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
the recorded events. `workshop next` returns just the `decision` object from
`workshop status`: initiative, phase, specialist, action, `requires_human_input`,
reason and applicable milestone/task IDs. Both commands use the same routing
logic. On a base branch such as `main`, both commands offer discovery even
when the checkout contains initiatives from other branches.
`workshop next --context` returns the status with its nested `decision`
in one locked read. It adds planning `clarifications` (questions and
answers) or active-task `reviews` (prior verdicts), not the entire history.
The manager shares this snapshot with specialists and reuses available
documents only while their revisions and completion state match.
A missing document needs drafting, not approval. Stop on errors or
blocked decisions rather than guessing the next specialist. For example:

```sh
# Discover: only after approval or explicit direct capture
workshop new "Export readings" --intent /path/outside/project/intent.md --base main
workshop next
# Full example: use the intent revision returned above
workshop assess <intent-revision> --reason "New export format needs design"
workshop template milestones --count 2
workshop status
```

Pipe UTF-8 Markdown to `workshop preview <stage>`, then send identical
content to `workshop publish <stage> --approval <fingerprint>`. The `approval`
fingerprint binds the content and context, not human consent. For discovery,
show the preview and wait for explicit approval unless capturing directly.
For planning, publish drafts automatically without intermediate approvals. Both commands
take `--title "Export readings" --base main` for a new `intent` (optional
`--jira KEY-123`). For `milestones` and `architecture` send one document;
for `tasks` send a JSON object mapping every milestone number to its full
Markdown, e.g. `{"01":"...","02":"..."}`. Preview writes no draft. Publication
uses the transaction journal for the documents and their workflow record.
After an interruption, the next command on the same branch finishes the
publication. If a target or an upstream specification changed, recovery
stops and identifies the conflicting path. Preserve external edits separately
and reconcile the conflict before retrying.
If context changes, preview again. Never reuse consent for changed content.

Intent needs a nonempty `## Objective`. Templates return Markdown without
writing files. Replace placeholders and publish milestones, architecture
and tasks in order. Review Specs independently checks the complete draft:

```sh
workshop spec-review ready <tasks-digest> --reason "All outcomes covered"
# Only after the user accepts the exact reviewed proposal:
workshop approve proposal <tasks-digest>
# Or, instead of approving:
workshop reject <tasks-digest> --reason "Include export units"
```

Both `spec-review changes` and rejection send feedback to Refine. Keep the
intent, republish each stage and review again. Show changes first, then
the full proposal. When combining milestones, the preview lists retired
task drafts. Publication removes only those from the unchanged rejected
revision. Edits invalidate downstream decisions. For an essential
question use `workshop clarify --reason "..."`. Missing evidence
(`spec-review incomplete`), unchanged proposals and repeated findings also
pause planning. Once resolved use `workshop resume --reason "..."`.
On upgrade, previous stage approvals serve as reusable drafts. Unfinished
plans still need a proposal decision; existing authorized work keeps its scope.
If prompted, approve existing policy with `workshop approve policy <digest>`.

Only the user should register trusted checks. Use project-specific commands
that fail on missing tests or unmet thresholds. For example, in a Python project:

```sh
workshop check add --timeout 120 tests -- python -m unittest discover -s tests
# Only after the user chooses to implement milestone 1:
workshop authorize 1
workshop start 1
workshop baseline
# Implement the selected task and collect scenario evidence.
workshop verify
# Reviewer reserves a round, inspects the changes and evidence, then reports:
workshop review begin
workshop review pass --reason "Verified both export scenarios and the regression suite"
```

Specification readiness is not execution permission. `workshop authorize 1`
records the user's decision once for that milestone. `workshop start` uses
the authorized scope even after a restart; naming another milestone fails.
Permission ends at milestone completion, a new specification or policy
approval, or a non-ready specification verdict. It does not reset retry
budgets. As with approvals, the CLI records rather than authenticates consent.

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

## Session-native dark mode

Interactive initiatives keep their existing gates. `/workshop dark <request>`
runs in the active Copilot Chat session without a custom host when the
human explicitly selects the Chat runner in the policy below.
It does not launch another Copilot process. Use a
fresh initiative after intent approval and before assessment. Register
trusted checks first. The human operator supplies `dark-policy.json` under
the worktree Git metadata directory returned by `git rev-parse --git-path workshop`.
For example, with an illustrative Unix expiry in seconds:

```json
{
  "runner": "copilot-chat",
  "paths": ["src", "tests"],
  "operations": ["session", "assess", "publish", "spec-review", "clarify",
                 "start", "baseline", "verify", "review", "block", "recover",
                 "deliver"],
  "expires": 1893456000,
  "max_actions": 80
}
```

Paths are repository-relative files or directory trees, not globs. Commands
are denied unless listed. `session` opts into isolated handoffs and, with
`start`, automatic approval of independently reviewed proposals, the pinned
standards and successive milestones. Omitting `session` retains manual CLI
operations without automatic progression. Run
`workshop dark preview` and inspect the intent, paths, operations, expiry,
base, branch, checks and policy fingerprints. Confirm the single `origin`
push destination separately; only its fingerprint is recorded.

**Copilot Chat:** The manager delegates to separate specialist contexts.
Copilot's native permissions govern tools outside Workshop. This is not a
sandbox. No host file is needed. A denial or missing specialist stops work;
`workshop dark pause --reason "..."` records an interruption for explicit
resume. Selecting Chat changes the consent fingerprint and cannot convert
an existing grant.

**Existing policies without `runner`:** A trusted host must
isolate workers, enforce the same scope (including ignored files), protect
Git metadata, checks, Workshop records and consent commands from workers,
and restrict review to independent reviewers. Only that host may expose
`dark-host.json` beside the policy, containing the preview fingerprint as
a JSON string while those controls are active. It must revoke the file
when enforcement ends. This is a trust contract, not proof of isolation;
do not create a file by hand to simulate support. Without such a host,
stay in interactive mode.

Only after reviewing the scope, the human authorizes `workshop dark authorize
<approval>` with the exact preview fingerprint. In Chat the manager can run
it on explicit approval of that preview. Session callers must use
`workshop --dark <command>` to reject writes without a grant. On an
authorized branch even unflagged writes are guarded. Attempts consume
budget before dispatch, including failed attempts. Inspect the grant and
action history under `workshop/dark/` in Git metadata. Expiry, drift,
exhaustion or lost host confirmation stop writes; do not delete records
to reset the budget. Read-only status and history remain available.

After consent, invoke `/workshop dark` to start or resume. The manager
calls `workshop dark step --resume` once per explicit invocation and
`workshop dark step` between assignments. These are **not** status commands:
each handoff, automatic approval and attempted worker write costs one
action. The CLI reserves enough capacity for an assignment and its result
before dispatch. `workshop next --context` inspects without advancing.
After an interruption, review findings, checks and consumed actions persist;
an open review is interrupted rather than accepted. Blocked, repeated or
out-of-scope decisions stop the session. Credit accounting remains with
the host; unavailable credit usage is reported as unknown, not zero.

### Verified pull requests

`deliver` explicitly permits one local commit, a push of the initiative
branch and an open GitHub PR. Omit it to stop after task reviews. Delivery
requires `session`, `verify`, `review`, configured Git identity, authenticated
`gh`, and matching `origin` fetch/push URLs for one github.com repository.
The remote base must still match the approved commit. Leave unrelated work
out of the index. Local workflow records are not included in the commit.

After every task passes, `workshop dark step` runs registered checks again
and requests an independent `final_review` of the exact candidate tree
against the approved intent. The reviewer uses `workshop dark accept
<revision> --evidence "..." --decisions "..." --risks "..."` or
`workshop dark reject <revision> --reason "..."`. Only acceptance allows
the next step to publish. Review text is included in the PR; redact it first.
The PR includes the check run ID and action usage. Raw logs stay local.

Resume interrupted delivery with `/workshop dark`. The CLI reconciles the
saved commit, remote head and PR before reporting a URL. A divergent base,
changed evidence, rejected outcome or ambiguous PR stops delivery. If GitHub
did not confirm creation, inspect GitHub rather than submitting another PR
blindly. Workshop never force-pushes, merges or deploys.

## Workshop pipeline

[![Workshop pipeline: human-guided planning, autonomous implementation and post-implementation quality gates](docs/workshop-pipeline.svg)](docs/workshop-pipeline.svg)

[Open the full-size diagram](docs/workshop-pipeline.svg) · [View the folder tree as text](#artifacts-and-folder-layout)

### 1. Pre-implementation specification

Bring an idea, Jira ticket or Confluence page
to Discover for discussion or direct capture. After intent approval, Assess
selects a planning path without a new approval gate. Review findings or your
rejection return to Refine. You decide once on the complete reviewed proposal.

### 2. Autonomous implementation

Once the proposal is **Ready** and approved, you separately authorize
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
| Manager | None of its own | Current workflow position and specialist handoff |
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

### Workshop Manager

Start with `/workshop Users need to analyze readings offline` or use
`/workshop` on an initiative branch to resume. The manager consults
`workshop next --context` and introduces the responsible specialist. In a fresh chat,
it resumes from saved drafts and recorded workflow state, not from
unsaved drafts. For example, after milestone publication, `/workshop` introduces
Architect without requiring you to repeat the initiative name. You can still
invoke any specialist directly. After updating an existing installation,
reload the agent's skills if `/workshop` isn't visible.

During a [managed handoff](skills/workshop/SKILL.md#managed-handoff), the
manager announces who is taking over, why, what to expect and whether you
need to respond. The specialist returns its result, question or blocker to
the manager. These are visible roles in the conversation, not a guarantee
of separate agent processes.

Calling a specialist directly starts a standalone assignment, even after
a manager-led conversation. For example, `/workshop-implement` coordinates
its own review and recovery. Both modes use the same CLI approval gates.

With `/workshop`, respond in ordinary language. Ask for changes to keep
discussing a proposal, or approve the exact draft shown in chat. Workshop
checks the CLI again after saving. Approving specifications never grants
permission to implement a milestone.

Once you authorize one milestone, the manager coordinates implementation,
verification, review and any required repairs without asking between tasks.
It stops at the next authorization gate. Requesting status alone does not
start work.

Bare `/workshop` resumes the authorized milestone even between tasks.
The manager checks `workshop next --context --since <progress>` after automatic
assignments. An unchanged decision with no new evidence stops coordination
rather than repeatedly invoking the same specialist.

After delivery, give `/workshop` feedback and identify the milestone to
recheck. The manager uses `workshop next --context --feedback` to request
QA without reopening work. Policy changes still
require approval; only confirmed violations are reopened for repair.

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

You can ignore `.workshop/` in Git to keep initiative files local. Workshop
can resume them in the same checkout, but a fresh clone will not include
ignored files that were never committed.

### Workshop Assess

Use `/workshop-assess <idea>` for a read-only recommendation before
discovery. In a new initiative, Assess records evidence once against the
approved intent. `workshop status` includes the assessment. Existing
initiatives without this field keep Full planning.

`workshop assess <intent-revision> --reason "..."` selects Lightweight
only with `--clear --isolated --existing-pattern --known-check` and no
`--risk "..."` flags. Missing evidence, uncertainty or material risk means
Full: Refine, Architect, Tasks. Both paths require independent Review Specs.

For Lightweight, Refine sends one JSON object to `preview lightweight`
and `publish lightweight` using the same fingerprint protocol as Full.
Supply `title`, `approach`, `Given`, `When`, `Then`, `Expected result` and
`Evidence` as single-line strings. The CLI writes the milestone, decision
and linked task together. No separate assessment document is needed.

If new evidence rules out Lightweight, `workshop escalate --reason "risk"`
returns the initiative to Full planning. Interrupt any open review or
recovery candidate first. The CLI keeps the intent, edits, baseline and
rounds, and exposes `suspended_task` during replanning. Keep that task
first. A revised plan must pass independent review and receive fresh
proposal approval and separate authorization. Authorization restores the
task directly; verify again before implementation review. Ordinary fixes
and in-scope recovery do not require escalation.

### Workshop Refine

Use `/workshop-refine` with an intent path or slug to discuss how to deliver
the request. Refine identifies unstated prerequisites and asks about decisions
that change the plan, such as whether Ansible should use WinRM or SSH to
manage a Windows node. It then drafts an ordered list of actions ending with
a way to verify the result. It doesn't carry out the work.

Example: `/workshop-refine .workshop/export-readings-as-csv/intent.md`
→ clarify which readings to export if necessary. Refine saves one
`milestones.md` draft beside `intent.md`.

### Workshop Architect

Run `/workshop-architect <slug>` after Refine and before Tasks. Architect
traces the affected code and tests, checks how the milestones fit the
system and identifies concrete scalability or maintainability risks.
It recommends the smallest justified changes. Keeping the current design
is a valid outcome.

Example: `/workshop-architect export-readings-as-csv`

Architect saves `architecture.md` beside `milestones.md`.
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

The skill saves one `tasks.md` draft per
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
run tests. **Ready** means the proposal can be presented for approval.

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

Managed recovery uses `workshop recover begin --managed --reason ...`.
The CLI records `milestones`, `architecture` and `tasks` assessments
against the corresponding `candidate_revisions` from `workshop status`.
Review Specs records `workshop recover ready <revision> --reason ...`;
only that reviewed revision can then be promoted by Unblock. Standalone
recovery retains the existing single-coordinator commands.

After a failed attempt, Unblock checks the remaining budget and looks for
a different approach before retrying.

Each blocker has a history such as `.workshop/setup-ansible/blockers/001.md`.
It records the cause, alternatives, revisions, review and verification
results for each attempt. The limit is **five attempts per blocker**, including
interrupted attempts and rejected revisions, across sessions. Recovery stops
earlier if no viable alternative remains or human intervention is needed.