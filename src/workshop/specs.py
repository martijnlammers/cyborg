"""Read Workshop's Markdown conventions without treating prose as commands."""

import re

from .repository import Stop, digest, fingerprint, read, require, safe

STAGES = ("intent", "milestones", "architecture", "tasks")
TASK = re.compile(r"^- \[([ x])\] \*\*(M\d{2,}-T\d{2,}) - (.+?)\*\*\s*$", re.MULTILINE)
REFERENCE = re.compile(r"\bM\d{2,}-T\d{2,}\b")
FIELDS = ("Given", "When", "Then", "Expected result", "Evidence")


def template(folder, stage, count, number):
    require(1 <= count <= 999, "Choose between 1 and 999 entries")
    require(
        (stage == "tasks") == (number is not None), "Specify --milestone only for tasks"
    )
    indices = range(1, count + 1)
    if stage == "milestones":
        name = "milestones.md"
        lines = ["# Delivery plan", "", *(f"{i}. <replace>" for i in indices)]
    elif stage == "architecture":
        name = "architecture.md"
        lines = ["# Architecture", "", "## Current system", "<replace>"]
        for i in indices:
            lines.extend(
                [
                    "",
                    f"## A{i:02}: <replace>",
                    "Milestones: <replace>",
                    "Rationale and alternatives: <replace>",
                    "Required checks: <replace>",
                ]
            )
    else:
        key = f"{number:02}"
        plan = Specs(documents(folder), []).plan
        require(key in plan, "Choose a milestone in the current plan")
        name = task_path(key)
        lines = [
            f"# Milestone {number}: {plan[key]}",
            "",
            f"Source: [Milestone {number}](../../milestones.md) - {plan[key]}",
        ]
        for i in indices:
            lines.extend(["", f"- [ ] **M{key}-T{i:02} - <replace>**"])
            lines.extend(f"  - {field}: <replace>" for field in FIELDS)
    require(not safe(folder / name).exists(), "Use existing document IDs when revising")
    return {"path": str(folder / name), "markdown": "\n".join(lines) + "\n"}


def documents(folder):
    docs = {}
    for name in ("intent.md", "milestones.md", "architecture.md"):
        if safe(folder / name).exists():
            docs[name] = read(folder / name)
    for path in sorted(safe(folder / "milestones").glob("*/tasks.md")):
        docs[path.relative_to(folder).as_posix()] = read(path)
    return docs


def milestone(task):
    return task.split("-")[0][1:]


def task_path(number):
    return f"milestones/{number}/tasks.md"


def lightweight_documents(plan):
    fields = {"title", "approach", *FIELDS}
    require(isinstance(plan, dict) and plan.keys() == fields,
            "Supply title, approach and all acceptance fields")
    require(all(isinstance(v, str) and v.strip() and len(v.splitlines()) == 1
                and v == v.strip() for v in plan.values()),
            "Use one nonempty line per Lightweight field")
    title = plan["title"]
    lines = [
        f"# Milestone 1: {title}", "",
        f"Source: [Milestone 1](../../milestones.md) - {title}", "",
        f"- [ ] **M01-T01 - {title}**",
        "  - [A01](../../architecture.md)",
        *(f"  - {field}: {plan[field]}" for field in FIELDS),
    ]
    return {
        "milestones.md": f"1. {title}\n",
        "architecture.md": f"A01: {plan['approach']}\n",
        task_path("01"): "\n".join(lines) + "\n",
    }


def checkbox(text, task, checked):
    matches = [m for m in TASK.finditer(text) if m[2] == task]
    require(len(matches) == 1, f"Expected exactly one task {task}")
    i = matches[0].start(1)
    return text[:i] + ("x" if checked else " ") + text[i + 1 :]


class Specs:
    def __init__(self, docs, completed):
        self.docs = docs
        self.completed = set(completed)
        self.plan = {}
        self.tasks = {}
        self.dependencies = {}
        self.revisions = {}
        self.problem = None
        try:
            self.parse()
        except Stop as error:
            self.problem = str(error)

    def parse(self):
        for stage in STAGES[:-1]:
            name = stage + ".md"
            text = self.docs.get(name, "")
            require(text.strip(), f"Missing or empty {name}")
            require("<replace>" not in text, f"Unfilled template in {name}")
            if stage == "intent":
                self.revisions[stage] = digest(text.encode())
                continue
            if stage == "milestones":
                for number, title in re.findall(
                    r"^(\d+)\.[ \t]+(\S.*)$", text, re.MULTILINE
                ):
                    require(
                        int(number) == len(self.plan) + 1,
                        "Expected ordered milestones from 1",
                    )
                    self.plan[f"{int(number):02}"] = title.strip()
                require(self.plan, "Expected a numbered milestone list")
            else:
                self.decisions = set(re.findall(r"\bA\d{2,}\b", text))
                require(
                    self.decisions, "Expected architectural decision IDs such as A01"
                )
            self.revisions[stage] = fingerprint([self.revisions, text])

        expected = {task_path(n) for n in self.plan}
        actual = {name for name in self.docs if name.endswith("/tasks.md")}
        require(
            actual == expected,
            f"Missing or orphaned task files: {sorted(actual ^ expected)}",
        )
        normalized = {}
        for number, title in self.plan.items():
            name = task_path(number)
            text = self.docs[name]
            require("<replace>" not in text, f"Unfilled template in {name}")
            source = f"Source: [Milestone {int(number)}](../../milestones.md) - {title}"
            require(
                source in text.splitlines(),
                f"Missing or stale Source in {name}: {source}",
            )
            matches = list(TASK.finditer(text))
            require(
                matches
                and len(matches) == len(re.findall(r"^- \[.\]", text, re.MULTILINE)),
                f"Invalid task format in {name}",
            )
            for index, match in enumerate(matches):
                task = match[2]
                require(
                    milestone(task) == number
                    and task not in self.tasks
                    and int(task.split("-T")[1]) > 0,
                    f"Invalid or duplicate ID: {task}",
                )
                require(
                    (match[1] == "x") == (task in self.completed),
                    f"Unexpected checkbox change: {task}",
                )
                end = (
                    matches[index + 1].start()
                    if index + 1 < len(matches)
                    else len(text)
                )
                body = text[match.end() : end].strip()
                plain = body.replace("**", "").replace(" (illustrative):", ":")
                for field in FIELDS:
                    value = re.search(
                        rf"^[ \t]*- {field}:\s*(\S.*)", plain, re.MULTILINE
                    )
                    require(
                        value and not value[1].startswith("- "),
                        f"{task}: missing {field}",
                    )
                require(
                    set(re.findall(r"\bA\d{2,}\b", body)) <= self.decisions,
                    f"{task}: unknown architecture decision",
                )
                depends = re.findall(r"^[ \t]*- Depends on:(.*)$", plain, re.MULTILINE)
                deps = [d.strip() for row in depends for d in row.split(",")]
                require(
                    all(REFERENCE.fullmatch(d) for d in deps),
                    f"{task}: invalid dependency",
                )
                self.dependencies[task] = deps
                self.tasks[task] = fingerprint([match[3], body])
            normalized[name] = TASK.sub(lambda m: m[0].replace("[x]", "[ ]", 1), text)
        require(
            self.completed <= self.tasks.keys(), "Completed task removed or renamed"
        )
        remaining = set(self.tasks)
        for task, deps in self.dependencies.items():
            require(
                all(
                    d in remaining and int(milestone(d)) <= int(milestone(task))
                    for d in deps
                ),
                f"{task}: missing or later milestone dependency",
            )
        while remaining:
            ready = {
                t for t in remaining if not remaining.intersection(self.dependencies[t])
            }
            require(ready, f"Circular task dependencies: {sorted(remaining)}")
            remaining -= ready
        self.revisions["tasks"] = fingerprint([self.revisions, normalized])

    def validate(self):
        require(not self.problem, self.problem)
        return self.revisions["tasks"]

    def pending(self, approvals):
        return next(
            (
                s
                for s in STAGES
                if not self.revisions.get(s) or self.revisions[s] != approvals.get(s)
            ),
            None,
        )

    def next_task(self, number=None):
        self.validate()
        for task, deps in self.dependencies.items():
            if number and milestone(task) != number:
                continue
            if task not in self.completed and self.completed.issuperset(deps):
                return task
        return None


def policy_files(root):
    names = [".workshop/standards.md", "sgconfig.yml", "sgconfig.yaml"]
    directory = safe(root / ".workshop/ast-grep")
    if directory.exists():
        require((directory / "sgconfig.yml").is_file(), "Missing Workshop sgconfig.yml")
        for path in sorted(directory.rglob("*")):
            if safe(path).is_file():
                names.append(path.relative_to(root).as_posix())
    return {
        name: digest(safe(root / name).read_bytes())
        for name in names
        if safe(root / name).is_file()
    }
