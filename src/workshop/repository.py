"""Git worktree boundaries, local coordination and durable file writes."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path


class Stop(Exception):
    """A workflow precondition was not satisfied."""


def require(condition, message):
    if not condition:
        raise Stop(message)


def now():
    return datetime.now(UTC).isoformat()


def encode(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(encode(value).encode())


def git(*args):
    result = subprocess.run(["git", *args], check=False, capture_output=True, text=True)
    require(result.returncode == 0, result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.rstrip("\n")


def safe(path):
    path = Path(path).absolute()
    require(path.resolve() == path, f"Refusing symlink or ambiguous path: {path}")
    return path


def atomic(path, text):
    path = safe(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf-8", newline=""
    ) as tmp:
        try:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def read(path):
    return safe(path).read_bytes().decode("utf-8")


def file_hash(path):
    if not safe(path).exists():
        return None
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Repository:
    def __init__(self):
        self.root = Path(git("rev-parse", "--show-toplevel")).resolve()
        self.local = Path(git("rev-parse", "--absolute-git-dir")) / "workshop"
        self.branch = git("branch", "--show-current")
        self.folder = self.root / ".workshop"
        self.journal = self.local / "pending.json"

    @contextmanager
    def locked(self):
        safe(self.local).mkdir(mode=0o700, exist_ok=True)
        with safe(self.local / "lock").open("a+b") as lock:
            try:
                if os.name == "nt":
                    import msvcrt

                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise Stop("Cannot acquire Workshop worktree lock") from error
            self.branch = git("branch", "--show-current")
            if self.journal.exists():
                self.replay()
            yield

    def write(self, changes, *, expected=None):
        """Publish related files together; interrupted writes roll forward under lock."""
        from .dark import revalidate

        require(self.branch == git("branch", "--show-current"), "Branch changed")
        guards = {}
        for path, text in (expected or {}).items():
            name = safe(path).relative_to(self.root).as_posix()
            guards[name] = digest(text.encode()) if text is not None else None
        entries = []
        for path, text in changes.items():
            name = safe(path).relative_to(self.root).as_posix()
            before = file_hash(path)
            require(guards.pop(name, before) == before, f"Concurrent change: {name}")
            entries.append([name, before, text])
        revalidate(self)
        atomic(
            self.journal,
            encode({"branch": self.branch, "entries": entries, "guards": guards}),
        )
        self.replay()

    def replay(self):
        from .dark import revalidate

        revalidate(self)
        pending = json.loads(read(self.journal))
        require(
            self.branch == pending["branch"],
            "Return to the interrupted Workshop branch",
        )
        # Approval also depends on upstream files that are not being rewritten.
        for name, before in pending.get("guards", {}).items():
            path = safe(self.root / name)
            require(path.is_relative_to(self.folder), "Invalid approval dependency")
            require(
                file_hash(path) == before, f"Concurrent change during recovery: {name}"
            )
        writes = []
        for name, before, text in pending["entries"]:
            path = safe(self.root / name)
            require(
                path.is_relative_to(self.folder)
                or path.is_relative_to(self.root / ".agents/skills"),
                "Invalid transaction path",
            )
            current = file_hash(path)
            if text is None:
                require(
                    path.is_relative_to(self.folder)
                    and path.name == "tasks.md"
                    and before,
                    "Invalid retired task file",
                )
            if current != (digest(text.encode()) if text is not None else None):
                require(current == before, f"Concurrent change during recovery: {name}")
                writes.append((path, text))
        for path, text in writes:
            if text is None:
                path.unlink()
            else:
                atomic(path, text)
        self.journal.unlink()

    def install(self, update):
        target = self.root / ".agents/skills"
        manifest = target / ".workshop.json"
        require(not update or manifest.exists(), "Run workshop init first")
        previous = json.loads(read(manifest)) if manifest.exists() else {}
        changes, installed = {}, {}
        bundle = files("workshop").joinpath("skills")
        if not bundle.is_dir():
            # Editable installs resolve modules in src/ rather than the wheel.
            bundle = Path(__file__).resolve().parents[2] / "skills"
        for skill in bundle.iterdir():
            if skill.name != "workshop" and not skill.name.startswith("workshop-"):
                continue
            text = skill.joinpath("SKILL.md").read_bytes().decode()
            path = target / skill.name / "SKILL.md"
            current = file_hash(path)
            installed[skill.name] = digest(text.encode())
            if current == installed[skill.name]:
                continue
            require(
                current is None or (update and previous.get(skill.name) == current),
                f"Refusing to overwrite {path}; reconcile local edits first",
            )
            changes[path] = text
        require(installed, "No bundled skills found")
        changes[manifest] = encode(installed)
        self.write(changes)
        safe(self.folder).mkdir(exist_ok=True)
        return {"installed": sorted(installed), "directory": str(target)}

    def new(self, title, intent, jira, base):
        return self.submit_intent(title, intent, jira, base, None, manual=True)

    def submit_intent(self, title, intent, jira, base, approval, *, manual=False):
        require(
            self.branch and not self.branch.startswith("workshop/"),
            "Start on a named base branch",
        )
        require(not base or base == self.branch, f"Expected base branch {base}")
        head = git("rev-parse", "--verify", "HEAD")
        require(
            not git("status", "--porcelain=v1", "--untracked-files=all"),
            "Start with a clean worktree, including untracked files",
        )
        for marker in (
            "MERGE_HEAD",
            "CHERRY_PICK_HEAD",
            "REVERT_HEAD",
            "rebase-merge",
            "rebase-apply",
            "BISECT_START",
            "sequencer",
        ):
            require(
                not Path(git("rev-parse", "--git-path", marker)).exists(),
                f"Git operation in progress: {marker}",
            )
        require(
            not jira or re.fullmatch(r"[A-Z][A-Z0-9_]*-[1-9]\d*", jira),
            "Invalid Jira key",
        )
        require(
            re.search(
                r"^## Objective[ \t]*\r?\n\s*(?!#{1,6}[ \t])\S", intent, re.MULTILINE
            )
            and "<replace>" not in intent,
            "Expected an intent with a non-empty ## Objective",
        )
        stem = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")[:80].rstrip("-")
        require(stem, "Supply a title with ASCII letters or digits")
        refs = git(
            "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes"
        ).splitlines()
        index = 1
        while True:
            slug = stem if index == 1 else f"{stem}-{index}"
            branch = "workshop/" + (f"{jira}-" if jira else "") + slug
            folder = safe(self.folder / slug)
            if not folder.exists() and not any(
                r == branch or r.endswith("/" + branch) for r in refs
            ):
                break
            index += 1
        git("check-ref-format", "--branch", branch)
        paths = [f".workshop/{slug}/{name}" for name in ("intent.md", "state.json")]
        revision = digest(intent.encode())
        if not manual:
            token = fingerprint(["intent", self.branch, head, branch, title, revision])
            if approval is None:
                return {"approval": token, "revision": revision, "branch": branch}
            require(
                token == approval,
                "Intent or base changed; preview and obtain approval again",
            )
        state = {
            "version": 1,
            "slug": slug,
            "branch": branch,
            "base": self.branch,
            "base_commit": head,
            "approvals": {"intent": revision},
            "drafts": {"intent": revision},
            "assessment": None,
            "completed": [],
            "rounds": {},
            "blockers": {},
            "events": [],
            "created": now(),
            "active": None,
        }
        git("switch", "--no-track", "-c", branch, head)
        self.branch = branch
        require(
            git("branch", "--show-current") == branch and not folder.exists(),
            "Unexpected branch or existing initiative after switch",
        )
        self.write({folder / "intent.md": intent, folder / "state.json": encode(state)})
        return {
            "slug": slug,
            "branch": branch,
            "base": state["base"],
            "files": paths,
            "revision": revision,
        }

    def records(self):
        for path in sorted(safe(self.folder).glob("*/state.json")):
            state = json.loads(read(path))
            require(
                state["version"] == 1
                and state["slug"] == path.parent.name
                and re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", state["slug"]),
                f"Invalid initiative record: {path}",
            )
            yield state

    def current(self):
        matches = [s for s in self.records() if s["branch"] == self.branch]
        require(
            len(matches) == 1,
            f"Expected one initiative on {self.branch or 'detached HEAD'}",
        )
        return matches[0]
