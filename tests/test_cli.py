import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class WorkshopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        self.repo.mkdir()
        self.intent = self.repo.parent / "intent.md"
        self.intent.write_text("# Export\n\n## Objective\nExport readings.\n")
        self.git("init", "-q", "-b", "main")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "base",
            "--allow-empty",
        )

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def cli(self, *args, code=0):
        binary = Path(sys.executable).with_name(
            "workshop.exe" if os.name == "nt" else "workshop"
        )
        p = subprocess.run(
            [binary, *args], check=False, cwd=self.repo, text=True, capture_output=True
        )
        self.assertEqual(p.returncode, code, (args, p.stdout, p.stderr))
        return p.stderr if code == 2 else json.loads(p.stdout)

    def setup_plan(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.folder = self.repo / ".workshop/export"
        self.tasks = self.folder / "milestones/01/tasks.md"
        self.tasks.parent.mkdir(parents=True)
        (self.folder / "milestones.md").write_text("# Plan\n\n1. Export data.\n")
        (self.folder / "architecture.md").write_text(
            "# Decisions\nA01: Stream output.\n"
        )
        self.tasks.write_text("""# Milestone 1: Export data
Source: [Milestone 1](../../milestones.md) - Export data.

- [ ] **M01-T01 - Stream the data**
  - Given: a data source
  - When: exported
  - Then: A01 holds
  - Expected result: complete output
  - Evidence: output
""")
        revisions = self.cli("status")["revisions"]
        for stage in ("milestones", "architecture", "tasks"):
            self.cli("approve", stage, revisions[stage])
        self.cli("spec-review", "ready", revisions["tasks"], "--reason", "Covered")
        self.cli(
            "check",
            "add",
            "--expect",
            "ok",
            "tests",
            "--",
            sys.executable,
            "-c",
            "from pathlib import Path; print('ok' if Path('export').exists() else 'missing')",
        )

    def implement(self):
        self.setup_plan()
        self.cli("start")
        self.cli("baseline", code=1)
        (self.repo / "export").write_text("result")
        self.cli("verify")

    def test_templates_and_dependency_order(self):
        self.cli("new", "Export", "--intent", self.intent)
        for stage in ("milestones", "architecture", "tasks"):
            extra = ("--milestone", "1", "--count", "2") if stage == "tasks" else ()
            draft = self.cli("template", stage, *extra)
            path = Path(draft["path"])
            path.parent.mkdir(parents=True, exist_ok=True)
            text = draft["markdown"].replace("<replace>", "Export")
            if stage == "tasks":
                text = text.replace(
                    "  - Given:", "  - Depends on: M01-T02\n  - Given:", 1
                )
            path.write_text(text)
            self.cli("template", stage, *extra, code=2)
            revision = self.cli("status")["revisions"][stage]
            self.cli("approve", stage, revision)
        self.cli("spec-review", "ready", revision, "--reason", "Reviewed")
        self.assertEqual(self.cli("status")["task"], "M01-T02")

    def test_changed_check_suite_requires_new_baseline(self):
        self.implement()
        self.cli("check", "add", "extra", "--", sys.executable, "-c", "print('ok')")
        self.cli("review", "begin", code=2)
        self.assertIn("baseline", self.cli("verify", code=2))
        self.cli("check", "remove", "extra")
        result = self.cli("verify")["result"]
        self.assertEqual(result["comparison"], {"tests": "fixed"})

    def test_interrupted_transaction_replays_only_without_conflicts(self):
        self.cli("init")
        pending = self.repo / ".git/workshop/pending.json"
        target = self.repo / ".workshop/example.md"
        pending.write_text(
            json.dumps(
                {
                    "branch": "main",
                    "entries": [
                        [".workshop/example.md", None, "restored"],
                        [".workshop/conflict.md", None, "second"],
                    ],
                }
            )
        )
        conflict = target.with_name("conflict.md")
        conflict.write_text("local")
        self.assertIn("Concurrent change", self.cli("list", code=2))
        self.assertFalse(target.exists())
        conflict.unlink()
        self.cli("list")
        self.assertEqual(target.read_text(), "restored")
        self.assertFalse(pending.exists())

    def test_incomplete_review_preserves_round(self):
        self.implement()
        self.cli("review", "begin")
        self.cli("review", "incomplete", "--reason", "Missing evidence")
        self.cli("verify", code=2)
        self.cli("resume", "--reason", "Evidence supplied")
        self.cli("verify")
        self.assertEqual(self.cli("review", "begin")["round"], 2)

    def test_recovery_limit(self):
        self.setup_plan()
        self.cli("start")
        self.cli("block", "--reason", "API unavailable")
        for _ in range(5):
            self.cli("recover", "begin", "--reason", "Replan")
            self.cli("recover", "reject", "--reason", "Not equivalent")
        self.assertIn(
            "exhausted", self.cli("recover", "begin", "--reason", "Retry", code=2)
        )
        self.assertEqual(self.cli("status")["next"], "escalate")

    def test_install_preserves_user_changes(self):
        self.assertEqual(len(self.cli("init")["installed"]), 9)
        skill = self.repo / ".agents/skills/workshop-refine/SKILL.md"
        skill.write_text("user edit")
        self.assertIn("overwrite", self.cli("update", code=2))
        self.assertEqual(skill.read_text(), "user edit")

    def test_branch_collision_and_dirty_worktree(self):
        self.git("branch", "workshop/PROJ-42-export")
        dirty = self.repo / "unrelated"
        dirty.touch()
        args = ("new", "Export!", "--jira", "PROJ-42", "--intent", self.intent)
        self.assertIn("clean worktree", self.cli(*args, code=2))
        dirty.unlink()
        self.assertEqual(self.cli(*args)["branch"], "workshop/PROJ-42-export-2")
        self.git("switch", "-q", "main")
        self.assertIn("Expected one initiative", self.cli("status", code=2))

    def test_dependent_approval_and_cycle(self):
        self.setup_plan()
        (self.folder / "architecture.md").write_text("A01: Revised decision.")
        self.assertEqual(self.cli("status")["next"], "approve architecture")
        self.cli("start", code=2)
        self.tasks.write_text(self.tasks.read_text() + "  - Depends on: M01-T01\n")
        self.assertIn("Circular", self.cli("status")["problem"])

    def test_stale_evidence_and_interrupted_budget(self):
        self.implement()
        self.cli("review", "begin")
        (self.repo / "export").write_text("updated")
        self.assertIn("changed", self.cli("review", "pass", "--reason", "OK", code=2))
        self.cli("review", "interrupt", "--reason", "changed")
        for _ in range(4):
            self.cli("verify")
            self.cli("review", "begin")
            self.cli("review", "changes", "--reason", "Needs fixes")
        self.assertEqual(self.cli("status")["next"], "escalate")
        self.cli("review", "begin", code=2)
        self.assertIn("[ ]", self.tasks.read_text())

    def test_review_and_policy_repair(self):
        self.implement()
        self.cli("review", "begin")
        self.cli("review", "pass", "--reason", "Verified")
        self.assertIn("[x]", self.tasks.read_text())
        self.assertEqual(self.cli("status")["next"], "all tasks checked")
        (self.repo / ".workshop/standards.md").write_text("S01: CSV only")
        self.cli("approve", "policy", self.cli("status")["policy"])
        self.cli("policy-review", "1")
        self.cli("baseline")
        self.cli("verify")
        self.cli("review", "begin")
        self.cli("review", "changes", "--reason", "S01", "--affected", "M01-T01")
        self.assertIn("[ ]", self.tasks.read_text())
        self.cli("verify")
        self.cli("review", "begin")
        self.cli("review", "pass", "--reason", "Verified repair")
        self.assertIn("[x]", self.tasks.read_text())
        self.assertEqual(sorted(self.cli("status")["rounds"].values()), [1, 2])

    def test_recovery_stages_and_validates_candidate(self):
        self.implement()
        self.cli("block", "--reason", "Unsupported API")
        self.cli("recover", "begin", "--reason", "Try streaming API")
        self.cli("recover", "begin", "--reason", "Nested", code=2)
        candidate = Path(self.cli("status")["candidate"])
        (candidate / "intent.md").write_text("Changed goal")
        self.cli(
            "recover",
            "pass",
            self.cli("status")["candidate_revision"],
            "--reason",
            "Invalid",
            code=2,
        )
        self.cli("recover", "interrupt", "--reason", "Interrupted")
        self.assertEqual(self.cli("status")["blocker"]["attempts"], 1)
        self.cli("recover", "begin", "--reason", "Use existing library")
        candidate = Path(self.cli("status")["candidate"])
        original = self.folder / "architecture.md"
        (candidate / original.name).write_text("A01: Use the existing library")
        self.assertNotIn("library", original.read_text())
        self.cli(
            "recover",
            "pass",
            self.cli("status")["candidate_revision"],
            "--reason",
            "Covered by current tests",
        )
        self.assertIn("library", original.read_text())
        self.assertEqual(self.cli("status")["next"], "baseline")
