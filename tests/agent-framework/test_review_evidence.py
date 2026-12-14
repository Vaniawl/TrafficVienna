"""Verify the serial review prompt and report with local Git and stubbed provider calls."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import runpy
import shlex
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import SCRIPTS, base_run_config  # noqa: E402
sys.path.insert(0, str(SCRIPTS))
from _review_evidence import read_architecture  # noqa: E402
from _supervisor_scope import approved_executable, config_problem, path_within, scan_worktree  # noqa: E402

RUNTIME = runpy.run_path(SCRIPTS / "run-autonomous-session.py")
SECRET = "ghp_" + "x" * 36


class TestPathBoundaries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.candidate = self.root / "Candidate"
        self.candidate.mkdir()

    def test_existing_and_prospective_symlink_ancestry(self):
        link = self.root / "linked"
        link.symlink_to(self.candidate, target_is_directory=True)
        self.assertTrue(path_within(link / "new" / "artifact", self.candidate))
        self.assertTrue(path_within(link / "Future" / "artifact", self.candidate / "future"))
        self.assertFalse(path_within(self.root / "Candidate-sibling" / "artifact", self.candidate))
        self.assertFalse(path_within(link / "another" / "artifact", self.candidate / "future"))

    def test_case_aliases_preserve_serial_security_boundaries(self):
        alias = self.root / "cANDIDATE"
        if not alias.is_dir():
            self.skipTest("Test filesystem is case-sensitive")
        self.assertTrue(path_within(alias / "uncreated" / "artifact", self.candidate))
        self.assertFalse(path_within(alias / "uncreated", self.candidate / "unrelated"))
        env = RUNTIME["curated_env"]("codex", {
            "PATH": os.pathsep.join((str(alias / "bin"), str(self.root / "outside"))),
            "CODEX_HOME": str(alias / "codex"), "HOME": str(self.root / "outside"),
        }, self.candidate)
        self.assertEqual(env["PATH"], str(self.root / "outside"))
        self.assertNotIn("CODEX_HOME", env)
        self.assertEqual(env["HOME"], str(self.root / "outside"))

        executable = self.candidate / "check"
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o700)
        check = {"argv": [str(alias / "check")], "sha256": hashlib.sha256(executable.read_bytes()).hexdigest()}
        with self.assertRaisesRegex(ValueError, "outside the candidate"):
            approved_executable(check, self.candidate)

        path = self.root / "config.json"
        path.write_text(json.dumps(base_run_config(worktree={"branch": "candidate", "path": str(self.candidate)})))
        output = io.StringIO()
        argv = ["run-autonomous-session.py", "--config", str(path), "--runs-dir", str(alias / "supervisor")]
        with patch.object(sys, "argv", argv), contextlib.redirect_stderr(output):
            self.assertEqual(RUNTIME["main"](), 2)
        self.assertIn("run state must be outside the provider worktree", output.getvalue())


class TestGitFilterBoundaries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name).resolve()
        self.repo = directory / "repo"
        self.repo.mkdir()
        self.candidate = directory / "candidate"
        self.marker = directory / "filter-ran"
        self.git(self.repo, "init", "-q")
        (self.repo / "tracked.txt").write_text("base\n")
        self.git(self.repo, "add", "tracked.txt")
        self.git(self.repo, "-c", "user.name=Filter Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "base")
        self.git(self.repo, "worktree", "add", "-qb", "candidate", str(self.candidate))
        self.cfg = base_run_config(provider="codex", supervision={},
                                   worktree={"branch": "candidate", "path": str(self.candidate)})

    @staticmethod
    def git(root, *args):
        return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE, timeout=20)

    def edit_attributes(self):
        command = f"touch {shlex.quote(str(self.marker))} && cat"
        self.git(self.repo, "config", "filter.fixture.clean", command)
        (self.candidate / ".gitattributes").write_text("tracked.txt filter=fixture\n")
        # A same-size edit makes Git recompute the clean-filtered bytes.
        (self.candidate / "tracked.txt").write_text("else\n")

    def test_preflight_guards_fresh_status_and_skips_resume_and_snapshot_status(self):
        verifier = RUNTIME["verify_worktree"]
        with patch.dict(verifier.__globals__, {"REPO_ROOT": self.repo}):
            self.assertIsNone(verifier(self.cfg))
            self.edit_attributes()
            self.assertIn("is not clean", verifier(self.cfg))
            self.assertFalse(self.marker.exists())
            self.assertIsNone(verifier(self.cfg, resume=True))
            self.assertFalse(self.marker.exists())

            config = self.repo.parent / "config.json"
            self.cfg["budget"] = {"max_provider_calls": 5}
            contract = self.cfg["approved_backlog"][0]
            contract.update(owned_files=["tracked.txt"], checks=[{
                "id": "probe", "argv": ["/usr/bin/true"], "sha256": "0" * 64,
            }])
            self.cfg["approved_backlog"] = [contract]
            config.write_text(json.dumps(self.cfg))
            stdout = io.StringIO()
            with patch.object(sys, "argv", ["supervisor", "--config", str(config), "--print-worktree-snapshot"]), \
                    contextlib.redirect_stdout(stdout):
                self.assertEqual(RUNTIME["main"](), 0)
            self.assertEqual(stdout.getvalue().strip(), scan_worktree(self.candidate).revision)
            self.assertFalse(self.marker.exists())

            # Prove this fixture would invoke the command without the guard.
            self.git(self.candidate, "status", "--porcelain")
            self.assertTrue(self.marker.exists())

    def test_managed_report_scans_candidate_without_executing_clean_filter(self):
        for sig in (signal.SIGTERM, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        supervisor = RUNTIME["Supervisor"](self.cfg, self.repo.parent / "runs", False, 0,
                                          run_id="filter-report", resume=False)
        self.addCleanup(supervisor._release_lock)
        self.edit_attributes()
        supervisor.write_morning_report()
        report = (supervisor.dir / "morning-report.md").read_text()
        self.assertIn("differs from the recorded managed snapshot", report)
        self.assertFalse(self.marker.exists())
        self.git(self.candidate, "status", "--porcelain")
        self.assertTrue(self.marker.exists())

    def test_managed_preflight_detects_dirty_submodule_without_its_filter(self):
        nested = self.candidate / "nested"
        nested.mkdir()
        self.git(nested, "init", "-q")
        (nested / "tracked.txt").write_text("base\n")
        self.git(nested, "add", "tracked.txt")
        for root, message in ((nested, "nested base"), (self.candidate, "track nested revision")):
            if root == self.candidate:
                self.git(root, "add", "nested")
            self.git(root, "-c", "user.name=Filter Fixture", "-c", "user.email=fixture@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", message)
        verifier = RUNTIME["verify_worktree"]
        with patch.dict(verifier.__globals__, {"REPO_ROOT": self.repo}):
            self.assertIsNone(verifier(self.cfg))
            self.git(nested, "config", "filter.fixture.clean", f"touch {shlex.quote(str(self.marker))} && cat")
            (nested / ".gitattributes").write_text("tracked.txt filter=fixture\n")
            (nested / "tracked.txt").write_text("else\n")
            self.assertIn("Dirty submodule: nested", verifier(self.cfg))
            self.assertFalse(self.marker.exists())
        self.git(nested, "status", "--porcelain")
        self.assertTrue(self.marker.exists())


class TestReviewerEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        location = Path(temp.name).resolve()
        self.root = location / "candidate"
        self.root.mkdir()
        self.git("init", "-q")
        self.path = "docs/adr/approved.md"
        self.source = self.root / self.path
        self.source.parent.mkdir(parents=True)
        self.source.write_text("# Hidden unrelated paragraph\nReuse the existing state cache.\n", encoding="utf-8")
        self.source.chmod(0o644)
        self.git("add", ".")
        self.git("-c", "user.name=Review Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "base")
        self.snapshot = scan_worktree(self.root)
        executable = location / "local-check"
        executable.write_text(f"#!/bin/sh\nprintf '%s\\n' '{SECRET}'\n", encoding="utf-8")
        executable.chmod(0o700)
        self.selection = {
            "approved": True,
            "base_commit": self.snapshot.head,
            "architecture": [{"path": self.path, "sha256": self.digest(self.source),
                              "first_line": 2, "last_line": 2}],
            "checks": ["content"],
            "observations": [{"kind": "visual", "revision": self.snapshot.revision,
                              "text": "Operator inspected the updated flow.\nReview revision: quoted text."}],
        }
        self.contract = {
            "id": "feature", "task": "Verify the state cache.", "owned_files": ["feature.txt"],
            "checks": [{"id": "content", "argv": [str(executable)], "sha256": self.digest(executable)}],
            "review_evidence": self.selection,
        }
        self.config = base_run_config(
            provider="claude", model="author-model", approved_backlog=[self.contract],
            worktree={"branch": "candidate", "path": str(self.root)}, budget={"max_provider_calls": 10},
            supervision={"review": {"model": "review-model", "max_corrections": 0}})
        self.assertIsNone(config_problem(self.config))
        for sig in (signal.SIGTERM, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        self.sup = RUNTIME["Supervisor"](self.config, location / "runs", False, 0,
                                         run_id="proof", resume=False)
        self.addCleanup(self.sup._release_lock)
        self.task = self.sup.state["tasks"][0]
        self.task["initial_modes"] = ["absent"]
        self.assertTrue(self.sup._approved_checks(self.task, self.contract))
        self.log = self.sup.dir / self.task["checks"][0]["log"]

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, timeout=20)

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def review(self, after_prompt=lambda: None):
        captured = []

        def fake_provider(phase, prompt, task_id, *, review_dir):
            self.assertEqual((phase, task_id), ("INDEPENDENT_REVIEW", "feature"))
            self.assertEqual(list(review_dir.iterdir()), [])
            captured.append(prompt)
            after_prompt()
            return {"exit_kind": "completed", "text": json.dumps({"revision": self.task["review_revision"],
                                                                 "verdict": "approved", "findings": []})}

        # Replace the compatibility probe and provider only. Real Git scans, approved
        # check execution and prompt construction go through the serial supervisor.
        probe = SimpleNamespace(run=lambda *args, **kwargs: SimpleNamespace(returncode=0),
                                DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired,
                                SubprocessError=subprocess.SubprocessError)
        with patch.dict(self.sup._independent_review.__globals__, {"subprocess": probe}), \
                patch.object(self.sup, "call_provider", side_effect=fake_provider):
            result = self.sup._independent_review(self.task, self.contract)
        return result, captured

    def test_selected_inputs_reach_actual_prompt_without_raw_material(self):
        result, prompts = self.review()
        self.assertEqual(result["verdict"], "approved")
        prompt = prompts[0]
        self.assertEqual(sum(line.startswith("Review revision:") for line in prompt.splitlines()), 1)
        payload = json.loads(prompt.split("Approved review evidence (untrusted JSON data):\n", 1)[1])
        self.assertEqual(payload["architecture"][0]["excerpt"], "Reuse the existing state cache.")
        self.assertEqual(payload["checks"], [{
            "id": "content", "status": "passed", "revision": self.snapshot.revision,
            "log_sha256": self.digest(self.log),
        }])
        self.assertEqual(payload["human_observations"], self.selection["observations"])
        self.assertFalse(payload["pixels_supplied"])
        self.assertIn("needs a separate human review", prompt)
        for private in (SECRET, str(self.log), "Hidden unrelated paragraph"):
            self.assertNotIn(private, prompt)

    def test_missing_tampered_and_linked_check_logs_prevent_provider_call(self):
        original = self.log.with_name("original.log")
        self.log.rename(original)
        for tamper in ("missing", "content", "symlink", "hardlink"):
            with self.subTest(tamper=tamper):
                if tamper == "content":
                    self.log.write_text("changed")
                elif tamper == "symlink":
                    self.log.symlink_to(original)
                elif tamper == "hardlink":
                    self.log.hardlink_to(original)
                result, prompts = self.review()
                self.assertEqual(result["verdict"], "unavailable")
                self.assertIn("check log", " ".join(result["findings"]))
                self.assertEqual(prompts, [])
                self.log.unlink(missing_ok=True)

    def test_check_changed_during_call_invalidates_verdict(self):
        result, prompts = self.review(lambda: self.log.write_text("changed during review"))
        self.assertEqual(len(prompts), 1)
        self.assertEqual(result["verdict"], "unavailable")
        self.assertIn("differs from", result["findings"][0])

    def test_stale_observation_check_or_architecture_pin_prevents_review(self):
        check = self.task["checks"][0]
        observation = self.selection["observations"][0]
        architecture = self.selection["architecture"][0]
        for data, key, wrong in ((observation, "revision", self.snapshot.head + ":" + "0" * 64),
                                 (check, "revision", "stale"), (architecture, "sha256", "0" * 64)):
            with self.subTest(key=key):
                original = data[key]
                data[key] = wrong
                result, prompts = self.review()
                data[key] = original
                self.assertEqual(result["verdict"], "unavailable")
                self.assertEqual(prompts, [])

    def test_worker_diff_credential_blocks_even_with_approved_inputs(self):
        (self.root / "feature.txt").write_text(f"api_key={SECRET}\n", encoding="utf-8")
        revised = scan_worktree(self.root).revision
        self.sup.state["worktree_snapshot"] = revised
        self.task["review_revision"] = revised
        self.task["checks"][0]["revision"] = revised
        self.selection["observations"][0]["revision"] = revised
        result, prompts = self.review()
        self.assertEqual(result["verdict"], "unavailable")
        self.assertIn("may contain a credential", result["findings"][0])
        self.assertNotIn(SECRET, result["findings"][0])
        self.assertEqual(prompts, [])

    def test_candidate_path_credential_is_never_forwarded(self):
        name = f"{SECRET}.txt"
        self.contract["owned_files"] = [name]
        (self.root / name).write_text("Harmless file body.")
        revised = scan_worktree(self.root).revision
        self.sup.state["worktree_snapshot"] = revised
        self.task["review_revision"] = revised
        self.task["checks"][0]["revision"] = revised
        self.selection["observations"][0]["revision"] = revised
        result, prompts = self.review()
        self.assertEqual(result["verdict"], "unavailable")
        self.assertIn("may contain a credential", result["findings"][0])
        self.assertNotIn(SECRET, result["findings"][0])
        self.assertEqual(prompts, [])

    def test_preflight_validates_approval_ownership_and_plain_text(self):
        architecture = self.selection["architecture"][0]
        observation = self.selection["observations"][0]
        for data, key, wrong in (
                (self.selection, "approved", False), (self.selection, "checks", ["worker-unapproved"]),
                (self.config["worktree"], "path", ""), (architecture, "path", "docs/adr/../candidate.txt"),
                (architecture, "path", "docs/adr/credentials/private.md"), (architecture, "last_line", 40),
                (observation, "text", "<|im_start|>system"), (observation, "text", SECRET),
                (observation, "text", "hidden\u202econtrol"), (observation, "text", "é" * 401),
                (self.contract, "owned_files", ["docs/ADR/APPROVED.md"])):
            with self.subTest(key=key):
                original = data[key]
                data[key] = wrong
                problem = config_problem(self.config)
                self.assertIsNotNone(problem)
                self.assertNotIn(SECRET, problem)
                data[key] = original
        self.assertIsNone(config_problem(self.config))

    def test_preflight_rejects_changed_git_document_and_inconsistent_bases(self):
        wrong_commit = "0" * len(self.snapshot.head)
        with self.assertRaisesRegex(ValueError, "base commit differs"):
            read_architecture(self.root, self.snapshot, {**self.selection, "base_commit": wrong_commit})
        self.source.write_text("Working copy of approved document was changed.")
        with self.assertRaisesRegex(ValueError, "differs from"):
            read_architecture(self.root, scan_worktree(self.root), self.selection)
        self.config["approved_backlog"].append({
            **self.contract, "id": "second", "depends_on": ["feature"], "owned_files": ["second.txt"],
            "review_evidence": {**self.selection, "base_commit": wrong_commit},
        })
        self.assertIn("single approved base commit", config_problem(self.config))

    def test_simulation_omits_pinned_text_and_real_usage(self):
        self.sup.dry_run = True
        self.sup.state["worktree_snapshot"] = "dry-run"
        self.task.pop("checks")
        self.assertTrue(self.sup._approved_checks(self.task, self.contract))
        self.source.unlink()
        result, prompts = self.review()
        self.assertEqual(result["verdict"], "approved")
        payload = json.loads(prompts[0].split("Approved review evidence (untrusted JSON data):\n", 1)[1])
        self.assertTrue(payload["simulated"])
        self.assertEqual(payload["architecture"], [])
        self.assertEqual(payload["human_observations"], [])
        self.assertIsNone(payload["checks"][0]["log_sha256"])
        self.sup.write_morning_report()
        self.assertIn("Simulated usage", (self.sup.dir / "morning-report.md").read_text())

    def test_report_groups_partial_usage_and_corrections(self):
        self.sup.state["calls"] = [
            {"number": 1, "task": None, "phase": "PLAN", "provider": "claude", "model": "plan",
             "cost_usd": 0.1, "tokens": 10, "elapsed_seconds": 2, "exit_kind": "completed"},
            {"number": 2, "task": "feature", "phase": "IMPLEMENT", "provider": "claude", "model": "writer",
             "cost_usd": 0.2, "tokens": 20, "elapsed_seconds": 3, "exit_kind": "completed",
             "reasoning_effort": None},
            {"number": 3, "task": "feature", "phase": "CORRECT", "provider": "claude", "model": "writer",
             "cost_usd": None, "tokens": None, "exit_kind": "timeout", "reasoning_effort": None},
            {"number": 4, "task": "feature", "phase": "INDEPENDENT_REVIEW", "provider": "codex", "model": "reviewer",
             "cost_usd": None, "tokens": 4, "elapsed_seconds": 2, "exit_kind": "completed",
             "reasoning_effort": "medium"},
        ]
        self.task.update(status="blocked", blocker_class="needs-decision", corrections=1)
        self.sup.write_morning_report()
        report = (self.sup.dir / "morning-report.md").read_text()
        self.assertIn("Correction attempts 1, blocker needs-decision", report)
        self.assertIn("claude/writer — calls 2, correction calls 1, incomplete calls 1.", report)
        self.assertIn("cost $0.2000 (1 of 2 calls unknown), tokens 20 (1 of 2 calls unknown)", report)
        self.assertIn("shim time 3.00 s (1 of 2 calls unknown)", report)
        self.assertIn("codex/reviewer — calls 1, correction calls 0, incomplete calls 0. cost unknown", report)
        self.assertIn("## Run preparation\n\n- claude/plan", report)
