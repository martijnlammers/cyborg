import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from workshop import cli, repository
from workshop.workflow import Workflow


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

    def installed_cli(self, *args, code=0, stdin=None):
        binary = Path(sys.executable).with_name(
            "workshop.exe" if os.name == "nt" else "workshop"
        )
        p = subprocess.run(
            [binary, *args],
            check=False,
            cwd=self.repo,
            text=True,
            capture_output=True,
            input=stdin,
        )
        self.assertEqual(p.returncode, code, (args, p.stdout, p.stderr))
        return p.stderr if code == 2 else json.loads(p.stdout)

    def publish(self, stage, text, *args):
        preview = self.cli("preview", stage, *args, stdin=text)
        return self.cli(
            "publish", stage, *args, "--approval", preview["approval"], stdin=text
        )

    def assess(self, *flags):
        decision = self.cli("next")
        self.assertEqual(decision["action"], "assess")
        return self.cli("assess", decision["revision"], "--reason", "Fixture", *flags)

    def dark_setup(self):
        self.git("remote", "add", "origin", "https://github.com/example/export.git")
        self.cli("new", "Export", "--intent", self.intent)
        self.cli("check", "add", "tests", "--", sys.executable, "-c", "pass")
        self.local = self.repo / ".git/workshop"
        self.policy = self.local / "dark-policy.json"
        self.host = self.local / "dark-host.json"
        self.rules = {
            "paths": ["src"],
            "operations": ["assess", "publish"],
            "expires": int(time.time()) + 3600,
            "max_actions": 1,
        }
        self.policy.write_text(json.dumps(self.rules))
        self.revision = self.cli("next")["revision"]

    def test_dark_consent_and_limits(self):
        self.dark_setup()
        self.assertIn("No dark authorization", self.cli(
            "--dark", "assess", self.revision, "--reason", "Fixture", code=2
        ))
        for changes in ({"max_actions": 0}, {"expires": 1}, {"paths": ["../src"]},
                        {"operations": ["check"]}, {"paths": [".workshop"]}):
            self.policy.write_text(json.dumps(self.rules | changes))
            self.cli("dark", "preview", code=2)
        self.policy.write_text(json.dumps(self.rules))
        grant = self.cli("dark", "preview")
        self.assertEqual(grant["scope"]["intent"], self.revision)
        self.cli("dark", "authorize", "stale", code=2)
        self.cli("dark", "authorize", grant["approval"], code=2)
        self.host.write_text(json.dumps(grant["approval"]))
        result = self.cli("dark", "authorize", grant["approval"])
        self.assertEqual(result["approval"], grant["approval"])
        self.cli("dark", "authorize", grant["approval"], code=2)
        self.assertIn("not granted", self.cli("check", "remove", "tests", code=2))
        self.assertIn("tests", self.cli("check", "list"))
        self.assess()
        log = next((self.local / "dark").glob("*.json"))
        self.assertEqual([item["command"] for item in json.loads(log.read_text())["actions"]],
                         ["assess"])
        self.assertIn("budget", self.cli("publish", "milestones", "--approval",
                                         "unused", stdin="1. No", code=2))
        self.assertFalse((self.repo / ".workshop/export/milestones.md").exists())

    def test_dark_drift_blocks_direct_actions(self):
        self.dark_setup()
        token = self.cli("dark", "preview")["approval"]
        self.host.write_text(json.dumps(token))
        self.cli("dark", "authorize", token)
        record = self.repo / ".workshop/export/state.json"
        before = record.read_bytes()

        def denied():
            self.cli("assess", self.revision, "--reason", "Fixture", code=2)
            self.assertEqual(record.read_bytes(), before)

        with chdir(self.repo), patch("workshop.dark.time.time", return_value=self.rules["expires"]):
            from workshop.dark import revalidate

            with self.assertRaisesRegex(repository.Stop, "expired"):
                revalidate(repository.Repository())
        self.host.unlink()
        denied()
        self.host.write_text(json.dumps(token))
        standards = record.parent.parent / "standards.md"
        standards.write_text("New policy")
        denied()
        standards.unlink()
        for path, replacement in (
            (self.host, '"other"'),
            (self.policy, json.dumps(self.rules | {"max_actions": 2})),
            (self.local / "checks.json", "{}"),
            (record.parent / "intent.md", "# Different"),
        ):
            original = path.read_bytes()
            path.write_text(replacement)
            denied()
            path.write_bytes(original)
        log = next((self.local / "dark").glob("*.json"))
        log.rename(log.with_suffix(".missing"))
        denied()
        log.with_suffix(".missing").rename(log)
        self.git("switch", "-q", "main")
        self.cli("--dark", "check", "remove", "tests", code=2)
        self.git("switch", "-q", "workshop/export")
        self.git("remote", "set-url", "--push", "origin", "other")
        denied()
        self.git("config", "--unset", "remote.origin.pushurl")
        outside = self.repo / "src-other"
        outside.write_text("outside")
        denied()
        self.git("add", "src-other")
        denied()
        self.git("rm", "-q", "--cached", "src-other")
        outside.unlink()
        (self.repo / "src").mkdir()
        (self.repo / "src/report").write_text("allowed")
        self.assess()

    def test_dark_base_drift(self):
        self.dark_setup()
        token = self.cli("dark", "preview")["approval"]
        self.host.write_text(json.dumps(token))
        self.cli("dark", "authorize", token)
        self.git("switch", "-q", "main")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "drift", "--allow-empty")
        self.git("switch", "-q", "workshop/export")
        error = self.cli("assess", self.revision, "--reason", "Fixture", code=2)
        self.assertIn("base changed", error)

    def cli(self, *args, code=0, stdin=None):
        # Exercise the real entry point without spawning Python for each handoff.
        out, err = io.StringIO(), io.StringIO()
        with (
            chdir(self.repo),
            patch.object(sys, "argv", ["workshop", *map(str, args)]),
            patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO((stdin or "").encode()))),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            try:
                result = cli.main()
            except SystemExit as exit_status:
                result = exit_status.code
        self.assertEqual(result, code, (args, out.getvalue(), err.getvalue()))
        return err.getvalue() if code == 2 else json.loads(out.getvalue())

    def start_session(self, budget=80, *, chat=False, delivery=False):
        self.dark_setup()
        self.rules.update(max_actions=budget, operations=[
            "session", "assess", "publish", "spec-review", "start", "baseline",
            "verify", "review", "block", "recover", "clarify",
        ])
        if chat:
            self.rules["runner"] = "copilot-chat"
        if delivery:
            self.rules["operations"].append("deliver")
            self.cli("check", "add", "integration", "--", sys.executable, "-c",
                     "from pathlib import Path; raise SystemExit(int(Path('../fail').exists()))")
            self.remote = self.repo.parent / "origin.git"
            self.git("init", "--bare", "-q", self.remote)
            self.git("remote", "set-url", "origin", self.remote)
            self.git("push", "-q", "origin", "main")
            self.git("config", "user.name", "Test")
            self.git("config", "user.email", "test@example.invalid")
        self.policy.write_text(json.dumps(self.rules))
        token = self.cli("dark", "preview")["approval"]
        if not chat:
            self.host.write_text(json.dumps(token))
        self.cli("dark", "authorize", token)
        self.log = next((self.local / "dark").glob("*.json"))

    def step(self, action, *args):
        context = self.cli("dark", "step", *args)
        self.assertEqual(context["decision"]["action"], action)
        return context

    def test_dark_session(self):
        self.start_session(chat=True, delivery=True)
        self.assertFalse(self.host.exists())
        self.cli("assess", self.revision, "--reason", "No dispatch", code=2)
        self.step("assess", "--resume")
        self.assess()
        tasks = {}
        for n in (1, 2):
            tasks[f"{n:02}"] = self.task_text(n)
        for attempt in ("changes", "ready"):
            self.step("define_milestones")
            self.publish("milestones", "# Plan\n\n1. Export.\n2. Import.\n")
            self.step("define_architecture")
            self.publish("architecture", f"# Design\nA01: Stream {attempt}.\n")
            self.step("define_tasks")
            revision = self.publish("tasks", json.dumps(tasks))["revision"]
            self.step("spec_review")
            self.cli("spec-review", attempt, revision, "--reason", "Review")
        for n in ("01", "02"):
            self.assertEqual(self.step("start")["authorized_milestone"], n)
            self.cli("start", n)
            self.step("baseline")
            self.cli("baseline")
            self.step("verify")
            self.cli("verify")
            self.step("review_begin")
            self.cli("review", "begin")
            if n == "01":
                self.cli("review", "changes", "--reason", "Missing output")
                initial = self.step("verify")
                (self.repo / "src").mkdir()
                (self.repo / "src/report").write_text("repair")
                resumed = self.step("verify", "--resume")
                self.assertEqual(initial["active"], resumed["active"])
                self.assertEqual(resumed["active"]["findings"], "Missing output")
                self.assertGreater(resumed["session"]["used"], initial["session"]["used"])
                self.cli("verify")
                self.step("review_begin")
                self.cli("review", "begin")
            else:
                interrupted = self.step("verify", "--resume")
                self.assertNotIn("verification", interrupted["active"])
                self.assertEqual(interrupted["reviews"][-1]["verdict"], "interrupt")
                self.cli("verify")
                self.step("review_begin")
                self.cli("review", "begin")
            self.cli("review", "pass", "--reason", "Observed output")
        (self.repo.parent / "fail").touch()
        self.assertIn("Final checks failed", self.cli("dark", "step", code=2))
        self.assertNotIn("commit", json.loads(self.log.read_text())["delivery"])
        (self.repo.parent / "fail").unlink()
        result = self.step("final_review", "--resume")
        with patch("workshop.delivery.github_repository", return_value="example/export"):
            self.check_delivery(result)
        self.assertEqual(result["completed"], ["M01-T01", "M02-T01"])
        self.assertEqual(result["rounds"], {"M01-T01": 2, "M02-T01": 2})

    def check_delivery(self, context):
        final = context["delivery"]
        self.assertTrue(final["checks"]["passed"])
        self.assertNotEqual(final["checks"]["id"], context["reviews"][-1]["evidence"])
        args = ("dark", "accept", final["revision"], "--evidence", "Export observed",
                "--decisions", "Streamed", "--risks", "Large inputs")
        report = self.repo / "src/report"
        report.write_text("drift")
        self.assertIn("changed", self.cli(*args, code=2))
        report.write_text("repair")
        self.cli(*args)
        ref = "refs/heads/workshop/export"
        self.git("push", "-q", "origin", f"main:{ref}")
        self.assertIn("remote", self.cli("dark", "step", code=2))
        self.git("push", "-q", "origin", "--delete", "workshop/export")
        prs = []
        calls = []

        def github(*cmd):
            calls.append(cmd[:2])
            if cmd[:2] == ("pr", "list"):
                return json.dumps(prs)
            self.assertEqual(cmd[:2], ("pr", "create"))
            sha = subprocess.check_output(
                ["git", "--git-dir", self.remote, "rev-parse", ref], text=True
            ).strip()
            prs.append(dict(state="OPEN", headRefOid=sha, baseRefName="main",
                            headRefName="workshop/export", isCrossRepository=False,
                            url="https://github.com/example/export/pull/1",
                            body=cmd[cmd.index("--body") + 1]))
            raise repository.Stop("lost response")

        def interrupted(*args):
            output = repository.git(*args)
            if args[0] in ("update-ref", "push"):
                raise repository.Stop(f"Interrupted after {args[0]}")
            return output

        with patch("workshop.delivery.gh", side_effect=github):
            with patch("workshop.delivery.git", side_effect=interrupted):
                for operation in ("update-ref", "push"):
                    self.assertIn(f"Interrupted after {operation}",
                                  self.cli("dark", "step", "--resume", code=2))
                    self.assertFalse(prs)
            self.assertIn("lost response", self.cli("dark", "step", "--resume", code=2))
            delivered = self.step("complete", "--resume")["delivery"]
            self.assertEqual(self.step("complete")["delivery"]["url"], prs[0]["url"])
            self.assertEqual(delivered["commit"], prs[0]["headRefOid"])
            self.assertEqual(calls.count(("pr", "create")), 1)
            prs[0]["state"] = "CLOSED"
            self.assertIn("mismatch", self.cli("dark", "step", code=2))
            for detail in ("Export observed", "Streamed", "Large inputs",
                           final["checks"]["id"], "actions", "unknown"):
                self.assertIn(detail, prs[0]["body"])
        with chdir(self.repo):
            self.assertEqual(repository.git("rev-list", "--count", "main..HEAD"), "1")
            self.assertEqual(repository.git("rev-parse", "HEAD^{tree}"), final["tree"])

    def test_delivery_intent_gap(self):
        self.start_session(chat=True, delivery=True)
        self.step("assess")
        self.assess("--clear", "--isolated", "--existing-pattern", "--known-check")
        self.step("define_lightweight")
        plan = self.lightweight_payload()
        revision = self.publish("lightweight", json.dumps(plan))["revision"]
        self.step("spec_review")
        self.cli("spec-review", "ready", revision, "--reason", "Ready")
        self.step("start")
        self.cli("start")
        self.step("baseline")
        self.cli("baseline")
        self.step("verify")
        (self.repo / "src").mkdir()
        (self.repo / "src/report").write_text("incomplete")
        self.cli("verify")
        self.step("review_begin")
        self.cli("review", "begin")
        self.cli("review", "pass", "--reason", "Task passed")
        final = self.step("final_review")["delivery"]
        self.cli("dark", "reject", final["revision"], "--reason", "Missing export")
        self.assertIn("Missing export", self.cli("dark", "step", "--resume", code=2))
        self.assertNotIn("commit", json.loads(self.log.read_text())["delivery"])

    def task_text(self, n):
        title = "Export" if n == 1 else "Import"
        return f"""# Milestone {n}: {title}
Source: [Milestone {n}](../../milestones.md) - {title}.

- [ ] **M{n:02}-T01 - {title} data**
  - Given: a data source
  - When: streaming
  - Then: A01 holds
  - Expected result: complete output
  - Evidence: output
"""

    def test_dark_session_stops(self):
        self.start_session(4)
        self.step("assess")
        self.assertIn("progress", self.cli("dark", "step", code=2))
        self.assertIn("progress", json.loads(self.log.read_text())["stop"])
        self.host.unlink()
        self.policy.write_text(json.dumps(self.rules | {"runner": "copilot-chat"}))
        self.assertIn("scope changed", self.cli("dark", "step", "--resume", code=2))
        self.policy.write_text(json.dumps(self.rules))
        self.assertIn("Host", self.cli("dark", "step", "--resume", code=2))
        self.assertEqual(len(json.loads(self.log.read_text())["actions"]), 1)
        self.host.write_text(json.dumps(json.loads(self.log.read_text())["approval"]))
        self.step("assess", "--resume")
        self.assess()
        self.assertIn("budget", self.cli("dark", "step", code=2))
        self.assertEqual(len(json.loads(self.log.read_text())["actions"]), 3)

    def test_chat_permission_denial(self):
        self.start_session(chat=True)
        self.step("assess")
        self.cli("dark", "pause", "--reason", "Copilot denied tool access")
        self.assertIn("denied", self.cli("dark", "step", code=2))
        self.cli("assess", self.revision, "--reason", "Paused", code=2)
        self.assertEqual(len(json.loads(self.log.read_text())["actions"]), 1)
        self.step("assess", "--resume")
        self.assess()

    def test_dark_session_clarification(self):
        self.start_session()
        self.step("assess")
        self.assess()
        self.step("define_milestones")
        self.cli("clarify", "--reason", "Missing target")
        self.assertIn("Missing target", self.cli("dark", "step", code=2))
        self.assertIn("Missing target", self.cli("dark", "step", "--resume", code=2))

    def lightweight_plan(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assert_route("assess", "workshop-assess", False)
        self.cli("assess", "stale", "--reason", "Old", code=2)
        self.cli("preview", "milestones", stdin="1. Skip", code=2)
        self.assess("--clear", "--isolated", "--existing-pattern", "--known-check")
        self.assert_route("define_lightweight", "workshop-refine", False)
        self.cli("preview", "architecture", stdin="A01: Skip", code=2)
        plan = self.lightweight_payload()
        before = self.specification_snapshot()
        self.cli("preview", "lightweight", stdin="{}", code=2)
        self.assertEqual(self.specification_snapshot(), before)
        return plan, self.publish("lightweight", json.dumps(plan))["revision"]

    def lightweight_payload(self):
        return {
            "title": "Correct the empty export message",
            "approach": "Reuse the existing empty state",
            "Given": "No rows",
            "When": "Export requested",
            "Then": "Explain the empty result",
            "Expected result": "No rows to export",
            "Evidence": "Captured output",
        }

    def test_lightweight_planning(self):
        plan, revision = self.lightweight_plan()
        self.assert_route("spec_review", "workshop-review-specs", False)
        self.cli("approve", "proposal", revision, code=2)
        self.cli("spec-review", "ready", revision, "--reason", "OK")
        self.cli("reject", revision, "--reason", "Clarify output")
        self.assert_route("define_lightweight", "workshop-refine", False)
        plan["Then"] = "Print the message once"
        revised = self.publish("lightweight", json.dumps(plan))["revision"]
        self.cli("spec-review", "ready", revised, "--reason", "OK")
        self.cli("approve", "proposal", revision, code=2)
        self.cli("approve", "proposal", revised)
        self.cli("start", "01", code=2)
        self.cli("check", "add", "tests", "--", sys.executable, "-c", "pass")
        self.cli("authorize", "01")
        self.cli("start", "01")
        self.cli("baseline")
        self.cli("review", "begin", code=2)
        self.cli("verify")
        self.assert_route("review_begin", "workshop-review-implementation", False)

    def test_escalate_during_planning(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assess("--clear", "--isolated", "--existing-pattern", "--known-check")
        self.cli("escalate", "--reason", "External dependency")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.assertEqual(self.cli("status")["assessment"]["risks"], ["External dependency"])
        self.cli("escalate", "--reason", "Again", code=2)
        self.cli("preview", "lightweight", stdin="{}", code=2)

    def test_escalate_active_work(self):
        _, old = self.lightweight_plan()
        self.folder = self.repo / ".workshop/export"
        self.tasks = self.folder / "milestones/01/tasks.md"
        self.cli("spec-review", "ready", old, "--reason", "OK")
        self.cli("approve", "proposal", old)
        self.cli("check", "add", "tests", "--", sys.executable, "-c", "pass")
        self.cli("authorize", "01")
        self.cli("start")
        baseline = self.cli("baseline")["result"]
        (self.repo / "export").write_text("in progress")
        self.cli("verify")
        self.cli("review", "begin")
        self.cli("escalate", "--reason", "Risk", code=2)
        self.cli("review", "changes", "--reason", "Missing boundary")
        self.cli("verify")
        self.cli("block", "--reason", "Dependency")
        self.cli("recover", "begin", "--reason", "Investigate")
        self.cli("escalate", "--reason", "Risk", code=2)
        self.cli("recover", "interrupt", "--reason", "Full planning required")
        self.cli("escalate", "--reason", "Shared data format")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.assertEqual(self.cli("status")["suspended_task"], "M01-T01")
        self.cli("verify", code=2)
        self.cli("recover", "pass", old, "--reason", "Skip", code=2)
        self.cli("authorize", "01", code=2)
        self.publish("milestones", (self.folder / "milestones.md").read_text())
        self.publish("architecture", "A01: Validate shared format first.")
        text = self.tasks.read_text()
        self.cli("preview", "tasks", stdin=json.dumps({"01": text.replace("T01", "T02")}), code=2)
        new = self.publish("tasks", json.dumps({"01": text}))["revision"]
        self.cli("approve", "proposal", new, code=2)
        self.cli("spec-review", "ready", new, "--reason", "Reviewed")
        self.cli("approve", "proposal", old, code=2)
        self.cli("approve", "proposal", new)
        self.cli("verify", code=2)
        self.cli("authorize", "01")
        status = self.cli("status")
        self.assertEqual(status["active"]["baseline"], baseline)
        self.assertEqual(status["active"]["findings"], "Missing boundary")
        self.assertEqual(status["rounds"], {"M01-T01": 1})
        self.assertEqual((self.repo / "export").read_text(), "in progress")
        self.assertNotIn("verification", status["active"])
        self.cli("review", "begin", code=2)
        self.cli("verify")
        self.assertEqual(self.cli("review", "begin")["round"], 2)
        self.cli("review", "pass", "--reason", "Verified")
        self.assert_route("complete", None, False)

    def test_risk_requires_full_planning(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assess("--clear", "--isolated", "--existing-pattern", "--known-check",
                    "--risk", "Permission change")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.assertTrue(self.cli("status")["assessment"]["architecture_required"])
        self.cli("preview", "lightweight", stdin="{}", code=2)

    def test_publish_stages_from_stdin(self):
        folder = self.repo / ".workshop/export"
        intent = self.intent.read_text()
        self.publish("intent", intent, "--title", "Export", "--base", "main")
        self.assess()
        self.assertEqual((folder / "intent.md").read_bytes(), intent.encode())
        for stage, text, action in (
            ("milestones", "1. Export data.\n2. Count rows.\n", "define_architecture"),
            ("architecture", "A01: Stream output.", "define_tasks"),
        ):
            result = self.publish(stage, text)
            self.assertEqual((folder / f"{stage}.md").read_bytes(), text.encode())
            self.assertEqual(result["revision"], self.cli("status")["revisions"][stage])
            self.assertEqual(self.cli("next")["action"], action)
        tasks = {}
        for number in ("01", "02"):
            template = self.cli("template", "tasks", "--milestone", number)
            tasks[number] = template["markdown"].replace("<replace>", "Check " + number)
        self.publish("tasks", json.dumps(tasks))
        for number, text in tasks.items():
            path = folder / "milestones" / number / "tasks.md"
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).digest(),
                hashlib.sha256(text.encode()).digest(),
            )
        state = json.loads((folder / "state.json").read_text())
        self.assertEqual(set(state["approvals"]), {"intent"})
        self.assertEqual(state["drafts"], self.cli("status")["revisions"])
        self.assertEqual(self.cli("next")["action"], "spec_review")
        self.cli(
            "spec-review",
            "changes",
            state["drafts"]["tasks"],
            "--reason",
            "Combine milestones",
        )
        self.publish("milestones", "1. Export data.\n")
        self.assertFalse((folder / "milestones/02/tasks.md").exists())
        self.publish("architecture", "A01: Stream output.")
        self.publish("tasks", json.dumps({"01": tasks["01"]}))
        self.assert_route("spec_review", "workshop-review-specs", False)

    def specification_snapshot(self):
        return {
            path: path.read_bytes()
            for directory in (self.repo / ".workshop", self.repo / ".git/workshop")
            for path in directory.rglob("*")
            if path.is_file()
        }

    def test_displayed_draft_is_bound_to_publication(self):
        self.setup_plan()
        before = self.specification_snapshot()
        displayed = "A01: Stream UTF-8 output.\n"
        altered = displayed.rstrip()
        preview = self.cli("preview", "architecture", stdin=displayed)
        self.cli("preview", "architecture", stdin="A01: Rejected alternative.")
        self.assertEqual(self.specification_snapshot(), before)
        publish = ("publish", "architecture", "--approval", preview["approval"])
        self.assertIn("changed", self.cli(*publish, stdin=altered, code=2))
        self.cli(*publish, stdin="Missing decision", code=2)
        self.assertEqual(self.specification_snapshot(), before)
        self.cli(*publish, stdin=displayed)
        persisted = (self.folder / "architecture.md").read_bytes()
        self.assertEqual(
            hashlib.sha256(persisted).digest(),
            hashlib.sha256(displayed.encode()).digest(),
        )
        self.cli(*publish, stdin=displayed, code=2)

    def test_stale_and_ambiguous_task_publication(self):
        self.setup_plan()
        text = self.tasks.read_text()
        content = json.dumps({"01": text})
        token = self.cli("preview", "tasks", stdin=content)["approval"]
        publish = ("publish", "tasks", "--approval", token)
        before = self.specification_snapshot()
        self.cli(*publish, stdin="{}", code=2)
        self.cli(*publish, stdin='{"01":"discarded",' + content[1:], code=2)
        self.assertEqual(self.specification_snapshot(), before)
        self.publish("architecture", "A01: Changed upstream.")
        before = self.specification_snapshot()
        self.cli(*publish, stdin=content, code=2)
        self.assertEqual(self.specification_snapshot(), before)

    def test_publish_ignored_initiative(self):
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write("\n.workshop/\n")
        intent = self.intent.read_text()
        self.publish("intent", intent, "--title", "Export", "--base", "main")
        folder = self.repo / ".workshop/export"
        self.assertEqual((folder / "intent.md").read_text(), intent)
        self.git("check-ignore", "--quiet", ".workshop/export/state.json")
        self.assertEqual(self.cli("next")["initiative"], "export")

    def test_rejected_intent_leaves_base_untouched(self):
        args = ("intent", "--title", "Export")
        intent = self.intent.read_text()
        token = self.cli("preview", *args, stdin=intent)["approval"]
        self.cli("publish", *args, "--approval", token, stdin=intent + "Extra", code=2)
        self.cli(
            "preview",
            *args,
            stdin="## Objective\n\n## Proposal\nNot an objective",
            code=2,
        )
        self.assertFalse((self.repo / ".workshop").exists())
        self.assertEqual(self.cli("status")["branch"], "main")

    def setup_plan(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assess()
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
        self.publish_plan()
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
        self.cli("authorize", "01")
        self.cli("start")
        self.cli("baseline", code=1)
        (self.repo / "export").write_text("result")
        self.cli("verify")

    def publish_plan(self, ready=True):
        for stage in ("milestones", "architecture"):
            self.publish(stage, (self.folder / f"{stage}.md").read_text())
        tasks = {
            path.parent.name: path.read_text()
            for path in self.folder.glob("milestones/*/tasks.md")
        }
        revision = self.publish("tasks", json.dumps(tasks))["revision"]
        if ready:
            self.cli("spec-review", "ready", revision, "--reason", "Covered")
            self.cli("approve", "proposal", revision)
        return revision

    def assert_route(self, action, specialist, human):
        decision = self.cli("next")
        self.assertEqual(self.cli("status")["decision"], decision)
        self.assertEqual(decision["action"], action)
        self.assertEqual(decision["specialist"], specialist)
        self.assertIs(decision["requires_human_input"], human)
        self.assertTrue(decision["reason"])
        self.assertTrue(decision["phase"])
        return decision

    def test_routing_from_discovery_to_approval(self):
        self.assertIsNone(
            self.assert_route("discover", "workshop-discover", True)["initiative"]
        )
        self.cli("new", "Export", "--intent", self.intent)
        self.assess()
        self.assertEqual(
            self.assert_route("define_milestones", "workshop-refine", False)[
                "initiative"
            ],
            "export",
        )
        self.cli("clarify", "--reason", "Which format?")
        self.assertEqual(
            self.assert_route("blocked", None, True)["reason"], "Which format?"
        )
        self.cli("resume", "--reason", "CSV")
        decision = self.assert_route("define_milestones", "workshop-refine", False)
        context = self.cli("next", "--context")
        self.assertEqual(context["decision"], decision)
        self.assertEqual(
            [event["reason"] for event in context["clarifications"]],
            ["Which format?", "CSV"],
        )
        plan = self.repo / ".workshop/export/milestones.md"
        plan.write_text("1. Export data.")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.publish("milestones", plan.read_text())
        self.assert_route("define_architecture", "workshop-architect", False)
        plan.write_text("invalid")
        self.assert_route("blocked", None, True)

    def test_changed_policy_overrides_ready_verdict(self):
        self.setup_plan()
        (self.repo / ".workshop/standards.md").write_text("Use UTF-8.")
        self.assert_route("approve_policy", "workshop-quality-assurance", True)
        self.cli("authorize", "01", code=2)
        self.cli("approve", "policy", self.cli("status")["policy"])
        self.assert_route("authorize", "workshop-implement", True)

    def test_execution_routing(self):
        self.setup_plan()
        self.cli("authorize", "01")
        self.cli("start")
        self.assert_route("baseline", "workshop-implement", False)
        self.cli("baseline", code=1)
        self.assert_route("verify", "workshop-implement", False)
        (self.repo / "export").touch()
        self.cli("verify")
        self.assert_route("review_begin", "workshop-review-implementation", False)
        self.cli("review", "begin")
        self.assert_route("review_verdict", "workshop-review-implementation", False)
        self.cli("review", "pass", "--reason", "OK")
        self.assert_route("complete", None, False)

    def test_identical_failed_runs_do_not_count_as_progress(self):
        self.setup_plan()
        self.cli("authorize", "01")
        self.cli("start")
        self.cli("baseline", code=1)
        self.cli("verify", code=1)
        previous = self.cli("next")["progress"]
        self.cli("verify", code=1)
        self.assertIn(
            "No workflow progress", self.cli("next", "--since", previous, code=2)
        )
        self.assertIn(
            "No workflow progress",
            self.cli("next", "--context", "--since", previous, code=2),
        )
        (self.repo / "export").touch()
        self.cli("verify")
        self.assertEqual(
            self.cli("next", "--since", previous)["action"], "review_begin"
        )

    def install_skills(self):
        self.cli("init")
        self.git("add", ".agents")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Install skills",
        )

    def test_fresh_session_reconstructs_approved_context_without_writes(self):
        self.install_skills()
        self.assert_route("discover", "workshop-discover", True)
        self.publish("intent", self.intent.read_text(), "--title", "Export")
        self.assess()
        self.publish("milestones", "1. Export data.\n")
        before = self.specification_snapshot()
        decision = self.assert_route("define_architecture", "workshop-architect", False)
        self.assertEqual(decision["initiative"], "export")
        self.assertEqual(self.specification_snapshot(), before)

    def test_authorization_survives_task_boundary_but_not_milestone(self):
        self.setup_plan()
        plan = self.folder / "milestones.md"
        plan.write_text(plan.read_text() + "2. Import data.\n")
        draft = self.cli("template", "tasks", "--milestone", "2")
        second = Path(draft["path"])
        second.parent.mkdir()
        second.write_text(draft["markdown"].replace("<replace>", "Import"))
        task = self.tasks.read_text().split("- [ ]", 1)[1]
        self.tasks.write_text(
            self.tasks.read_text() + "- [ ]" + task.replace("T01", "T02")
        )
        self.publish_plan()
        record = self.folder / "state.json"
        before = record.read_bytes()
        self.cli("start", "01", code=2)
        self.assertEqual(record.read_bytes(), before)
        self.assert_route("authorize", "workshop-implement", True)
        self.cli("authorize", "1")
        (self.repo / "export").touch()
        for key in ("M01-T01", "M01-T02"):
            if key == "M01-T02":
                resumed = self.cli("status")
                self.assertIsNone(resumed["active"])
                self.assertEqual(resumed["authorized_milestone"], "01")
                self.assertEqual(resumed["rounds"], {"M01-T01": 2})
                self.assertEqual(resumed["completed"], ["M01-T01"])
            before = record.read_bytes()
            self.cli("start", "02", code=2)
            self.assertEqual(record.read_bytes(), before)
            self.assertEqual(
                self.assert_route("start", "workshop-implement", False)["tasks"], [key]
            )
            self.assertEqual(self.cli("start")["key"], key)
            baseline = self.cli("baseline")["result"]["id"]
            first = self.cli("verify")["result"]["id"]
            self.assertEqual(self.cli("next", "--context")["reviews"], [])
            if key == "M01-T01":
                self.cli("review", "begin")
                self.cli("review", "changes", "--reason", "Output is empty")
                repair = self.assert_route("verify", "workshop-implement", False)
                self.assertEqual(repair["reason"], "Output is empty")
                self.assertEqual(repair["tasks"], [key])
                self.cli("review", "begin", code=2)
                (self.repo / "export").write_text("result")
                self.assertNotEqual(self.cli("verify")["result"]["id"], first)
                context = self.cli("next", "--context")
                self.assertEqual(context["active"]["baseline"]["id"], baseline)
                self.assertEqual(
                    [(r["evidence"], r["reason"]) for r in context["reviews"]],
                    [(first, "Output is empty")],
                )
            self.assert_route("review_begin", "workshop-review-implementation", False)
            self.cli("review", "begin")
            self.cli("review", "pass", "--reason", "OK")
        self.assertEqual(self.cli("status")["rounds"], {"M01-T01": 2, "M01-T02": 1})
        self.assertIn("[ ]", second.read_text())
        self.assertIsNone(self.cli("status")["authorized_milestone"])
        self.assertEqual(
            self.assert_route("authorize", "workshop-implement", True)["milestone"],
            "02",
        )
        before = record.read_bytes()
        self.cli("start", code=2)
        self.assertEqual(record.read_bytes(), before)
        self.cli("authorize", "02")
        self.assertEqual(self.cli("start")["key"], "M02-T01")

    def test_rejected_proposal_requires_fresh_review_and_consent(self):
        self.setup_plan()
        old = self.publish_plan(ready=False)
        self.cli("approve", "proposal", old, code=2)
        self.cli("spec-review", "ready", old, "--reason", "Covered")
        self.assert_route("approve_proposal", "workshop-review-specs", True)
        self.cli("authorize", "1", code=2)
        self.cli("reject", old, "--reason", "Include units")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.assertEqual(self.cli("status")["feedback"]["reason"], "Include units")
        self.cli("approve", "proposal", old, code=2)
        self.tasks.write_text(
            self.tasks.read_text().replace("A01 holds", "Include units")
        )
        revision = self.publish_plan(ready=False)
        self.cli("spec-review", "ready", old, "--reason", "Stale", code=2)
        self.cli("spec-review", "ready", revision, "--reason", "Rechecked")
        self.cli("approve", "proposal", old, code=2)
        self.cli("approve", "proposal", revision)
        self.assert_route("authorize", "workshop-implement", True)
        self.cli("start", code=2)

    def test_review_feedback_and_pause(self):
        self.setup_plan()
        revision = self.publish_plan(ready=False)
        self.cli("spec-review", "changes", revision, "--reason", "Missing scenario")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.tasks.write_text(self.tasks.read_text() + "\nPartial fix\n")
        revision = self.publish_plan(ready=False)
        self.cli("spec-review", "changes", revision, "--reason", "Missing scenario")
        self.assert_route("blocked", None, True)
        self.cli("resume", "--reason", "Clarified scenario")
        self.assert_route("define_milestones", "workshop-refine", False)
        self.tasks.write_text(self.tasks.read_text() + "\nRevised\n")
        revision = self.publish_plan(ready=False)
        self.cli("spec-review", "incomplete", revision, "--reason", "Need evidence")
        self.assert_route("blocked", None, True)
        self.cli("resume", "--reason", "Evidence supplied")
        self.assert_route("spec_review", "workshop-review-specs", False)

    def test_legacy_resume(self):
        self.setup_plan()
        record = self.folder / "state.json"
        state = json.loads(record.read_text())
        state["approvals"] = self.cli("status")["revisions"]
        state.pop("drafts", None)
        state.pop("assessment")
        record.write_text(json.dumps(state))
        self.assert_route("approve_proposal", "workshop-review-specs", True)
        state["authorized_milestone"] = "01"
        record.write_text(json.dumps(state))
        self.assert_route("start", "workshop-implement", False)
        self.cli("start")
        self.assert_route("baseline", "workshop-implement", False)

    def test_templates_and_dependency_order(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assess()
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
            content = json.dumps({"01": text}) if stage == "tasks" else text
            revision = self.publish(stage, content)["revision"]
        self.cli("spec-review", "ready", revision, "--reason", "Reviewed")
        self.cli("approve", "proposal", revision)
        self.assertEqual(self.cli("status")["task"], "M01-T02")

    def test_changed_check_suite_requires_new_baseline(self):
        self.implement()
        self.cli("check", "add", "extra", "--", sys.executable, "-c", "print('ok')")
        self.cli("review", "begin", code=2)
        self.assertIn("baseline", self.cli("verify", code=2))
        self.cli("check", "remove", "extra")
        result = self.cli("verify")["result"]
        self.assertEqual(result["comparison"], {"tests": "fixed"})

    def test_interrupted_task_publication_checks_upstream_and_replays_once(self):
        self.cli("new", "Export", "--intent", self.intent)
        self.assess()
        folder = self.repo / ".workshop/export"
        self.publish("milestones", "1. Export.\n2. Count.\n")
        architecture = folder / "architecture.md"
        architecture.write_text("A01: Stream data.")
        self.publish("architecture", architecture.read_text())
        documents = {}
        for number in ("01", "02"):
            draft = self.cli("template", "tasks", "--milestone", number)
            documents[number] = draft["markdown"].replace("<replace>", "Output")
        content = json.dumps(documents)
        preview = self.cli("preview", "tasks", stdin=content)
        original_atomic = repository.atomic
        second = folder / "milestones/02/tasks.md"

        def interrupt(path, text):
            if path == second:
                raise InterruptedError
            original_atomic(path, text)

        with chdir(self.repo), patch.object(repository, "atomic", interrupt):
            repo = repository.Repository()
            with repo.locked(), self.assertRaises(InterruptedError):
                Workflow(repo).submit("tasks", content, preview["approval"])
        self.assertEqual(
            (folder / "milestones/01/tasks.md").read_text(), documents["01"]
        )
        self.assertFalse(second.exists())
        record = folder / "state.json"
        before = record.read_bytes()
        architecture.write_text("A01: External change.")
        self.assertIn("architecture.md", self.cli("status", code=2))
        self.assertEqual(architecture.read_text(), "A01: External change.")
        self.assertEqual(record.read_bytes(), before)
        self.assertFalse(second.exists())
        architecture.write_text("A01: Stream data.")
        self.assertEqual(self.cli("status")["revisions"]["tasks"], preview["revision"])
        self.assertEqual(second.read_text(), documents["02"])
        self.assertFalse(repo.journal.exists())
        events = self.cli("history")
        self.assertEqual(
            [e["stage"] for e in events if e["event"] == "drafted"],
            ["milestones", "architecture", "tasks"],
        )
        self.assertEqual(events[-1]["revision"], preview["revision"])
        self.assertEqual(self.cli("next")["action"], "spec_review")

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
        self.cli("authorize", "01")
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
        installed = self.cli("init")["installed"]
        self.assertIn("workshop", installed)
        self.assertIn("workshop-assess", installed)
        self.assertEqual(len(installed), 11)
        skill = self.repo / ".agents/skills/workshop-refine/SKILL.md"
        skill.write_text("user edit")
        self.assertIn("overwrite", self.cli("update", code=2))
        self.assertEqual(skill.read_text(), "user edit")

    def test_update_adds_manager_to_specialist_installation(self):
        skills = self.repo / ".agents/skills"
        manifest = skills / ".workshop.json"
        self.cli("init")
        original = json.loads(manifest.read_text())
        manager = skills / "workshop/SKILL.md"
        manager.unlink()
        manager.parent.rmdir()
        specialists = {k: v for k, v in original.items() if k != "workshop"}
        manifest.write_text(json.dumps(specialists))
        self.cli("update")
        self.assertIn("\nname: workshop\n", manager.read_text())
        for name, expected in original.items():
            actual = (skills / name / "SKILL.md").read_bytes()
            self.assertEqual(hashlib.sha256(actual).hexdigest(), expected)
        self.assertEqual(json.loads(manifest.read_text()), original)
        manager.write_text("local manager")
        self.assertIn("overwrite", self.cli("update", code=2))
        self.assertEqual(manager.read_text(), "local manager")

    def test_branch_collision_and_dirty_worktree(self):
        self.git("branch", "workshop/PROJ-42-export")
        dirty = self.repo / "unrelated"
        dirty.touch()
        args = ("new", "Export!", "--jira", "PROJ-42", "--intent", self.intent)
        self.assertIn("clean worktree", self.cli(*args, code=2))
        dirty.unlink()
        self.assertEqual(self.cli(*args)["branch"], "workshop/PROJ-42-export-2")
        self.git("switch", "-q", "workshop/PROJ-42-export")
        self.assertIn("Expected one initiative", self.cli("status", code=2))
        self.assertIn("Expected one initiative", self.cli("next", code=2))

    def test_discovery_on_base_branch_with_previous_initiative(self):
        previous = self.cli("new", "Export", "--intent", self.intent)
        self.git("switch", "-q", "main")
        before = self.specification_snapshot()
        self.assertIsNone(
            self.assert_route("discover", "workshop-discover", True)["initiative"]
        )
        self.assertEqual(self.specification_snapshot(), before)
        self.git("switch", "-q", previous["branch"])
        self.assertEqual(self.cli("status")["slug"], previous["slug"])

    def test_dependent_approval_and_cycle(self):
        self.setup_plan()
        (self.folder / "architecture.md").write_text("A01: Revised decision.")
        self.assertEqual(self.cli("status")["next"], "define architecture")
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
        self.assert_route("escalate", None, True)
        record = self.folder / "state.json"
        before = record.read_bytes()
        self.cli("review", "begin", code=2)
        self.cli("authorize", "01", code=2)
        self.cli("resume", "--reason", "Retry", code=2)
        self.assertEqual(record.read_bytes(), before)
        self.assertIn("[ ]", self.tasks.read_text())

    def test_review_and_policy_repair(self):
        self.implement()
        self.cli("review", "begin")
        self.cli("review", "pass", "--reason", "Verified")
        self.assertIn("[x]", self.tasks.read_text())
        self.assertEqual(self.cli("status")["next"], "all tasks checked")
        (self.repo / ".workshop/standards.md").write_text("S01: CSV only")
        self.cli("approve", "policy", self.cli("status")["policy"])
        self.assert_route("policy_review", "workshop-quality-assurance", True)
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

    def test_installed_workflow_through_targeted_policy_repair(self):
        self.cli = self.installed_cli
        self.install_skills()
        self.cli(
            "check",
            "add",
            "--expect",
            "42",
            "output",
            "--",
            sys.executable,
            "-c",
            "from pathlib import Path; print(int(Path('reading').read_text()))",
        )
        self.assert_route("discover", "workshop-discover", True)
        self.publish("intent", self.intent.read_text(), "--title", "Export")
        self.assess()
        self.publish("milestones", "1. Export data.\n")
        self.publish("architecture", "A01: Export a decimal reading as text.")
        text = """# Milestone 1: Export data
Source: [Milestone 1](../../milestones.md) - Export data.

- [ ] **M01-T01 - Export the reading**
  - Given: a reading of 42
  - When: inspecting the exported file
  - Then: the root file reading contains decimal text per A01
  - Expected result: 42
  - Evidence: file contents

- [ ] **M01-T02 - Verify decimal round trip**
  - Depends on: M01-T01
  - Given: the exported reading
  - When: parsed as a decimal integer
  - Then: the original value is preserved
  - Expected result: 42
  - Evidence: trusted output check
"""
        self.publish("tasks", json.dumps({"01": text}))
        self.assert_route("spec_review", "workshop-review-specs", False)
        revision = self.cli("status")["revisions"]["tasks"]
        self.cli("spec-review", "ready", revision, "--reason", "Covered")
        self.cli("approve", "proposal", revision)
        self.assert_route("authorize", "workshop-implement", True)
        self.assertEqual(self.cli("next", "--feedback")["action"], "authorize")
        self.cli("authorize", "01")
        reading = self.repo / "reading"
        for key in ("M01-T01", "M01-T02"):
            self.assertEqual(self.cli("start")["key"], key)
            self.cli("baseline", code=1 if key == "M01-T01" else 0)
            if key == "M01-T01":
                reading.write_text("42")
            self.cli("verify")
            self.cli("review", "begin")
            self.cli("review", "pass", "--reason", "Decimal value 42")
        self.assert_route("complete", None, False)
        feedback = self.cli("next", "--feedback")
        self.assertEqual(self.cli("status", "--feedback")["decision"], feedback)
        self.assertEqual(feedback["specialist"], "workshop-quality-assurance")
        self.assertEqual(feedback["action"], "discuss_feedback")
        self.assertTrue(feedback["requires_human_input"])
        self.assert_route("complete", None, False)
        (self.repo / ".workshop/standards.md").write_text(
            "S01: End text files with LF."
        )
        self.assert_route("approve_policy", "workshop-quality-assurance", True)
        self.assertEqual(self.cli("next", "--feedback")["action"], "approve_policy")
        self.cli("approve", "policy", self.cli("status")["policy"])
        self.cli("policy-review", "01")
        self.cli("baseline")
        self.cli("verify")
        self.cli("review", "begin")
        self.cli(
            "review", "changes", "--reason", "S01: Missing LF", "--affected", "M01-T01"
        )
        self.assert_route("verify", "workshop-implement", False)
        self.assertEqual(self.cli("status")["completed"], ["M01-T02"])
        reading.write_text("42\n")
        self.cli("verify")
        sweep = self.assert_route(
            "review_begin", "workshop-review-implementation", False
        )
        self.assertEqual(sweep["tasks"], ["M01-T01", "M01-T02"])
        self.cli("review", "begin")
        self.cli("review", "pass", "--reason", "S01 and decimal output verified")
        self.assert_route("complete", None, False)
        self.assertEqual(self.cli("status")["completed"], sweep["tasks"])
        self.assertEqual(self.cli("status")["revisions"]["tasks"], revision)
        self.assertEqual(reading.read_bytes(), b"42\n")

    def test_recovery_stages_and_validates_candidate(self):
        self.implement()
        self.cli("block", "--reason", "Unsupported API")
        self.assert_route("recover_begin", "workshop-unblock", False)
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

    def test_managed_recovery_requires_fresh_candidate_review(self):
        self.implement()
        self.cli("block", "--reason", "Unsupported API")
        self.cli("recover", "begin", "--managed", "--reason", "Use local library")
        status = self.cli("status")
        architecture = Path(status["candidate"]) / "architecture.md"
        architecture.write_text("A01: Stream via local library")
        self.cli("recover", "tasks", "invalid", "--reason", "Skip", code=2)
        for stage, role in (
            ("milestones", "refine"),
            ("architecture", "architect"),
            ("tasks", "tasks"),
        ):
            self.assert_route(f"recover_{stage}", "workshop-" + role, False)
            rev = self.cli("status")["candidate_revisions"][stage]
            self.cli("recover", stage, rev, "--reason", "Assessed")
        self.assert_route("review_candidate", "workshop-review-specs", False)
        revision = self.cli("status")["candidate_revision"]
        promote = ("recover", "pass", revision, "--reason", "Reviewed")
        self.cli(*promote, code=2)
        self.cli("recover", "ready", revision, "--reason", "Coverage retained")
        self.assert_route("promote_candidate", "workshop-unblock", False)
        original = architecture.read_text()
        architecture.write_text("A01: Unreviewed")
        self.assert_route("blocked", None, True)
        self.cli(*promote, code=2)
        architecture.write_text(original)
        self.cli(*promote)
        self.assert_route("baseline", "workshop-implement", False)
        self.assertEqual(self.cli("status")["authorized_milestone"], "01")
        self.cli("verify", code=2)
