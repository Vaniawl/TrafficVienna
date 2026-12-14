"""Run parallel waves with real managed supervisors and a local mock provider."""
from __future__ import annotations

import hashlib
import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import REPO_ROOT, SCRIPTS, base_run_config, write_mock_cli  # noqa: E402


class TestParallelSession(unittest.TestCase):
    def setUp(self):
        # The real managed supervisor refuses state under /tmp, including on macOS
        # where Python may select a separate provider-writable temporary root.
        fixture = tempfile.TemporaryDirectory(prefix="af-parallel-fixture-", dir=Path.home())
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name).resolve()
        self.repo = self.root / "repo"
        self.runs = self.root / "runs"
        self.worktrees = self.root / "worktrees"
        self.events = self.root / "events"
        self.events.mkdir()
        self.bin = self.root / "bin"
        scripts = self.repo / "scripts" / "agent-framework"
        scripts.mkdir(parents=True)
        for name in ("run-parallel-session.py", "_parallel_git.py", "run-autonomous-session.py",
                     "_supervisor_scope.py", "_review_evidence.py", "_lib.py", "_project.py", "provider-common.sh", "provider-codex.sh"):
            shutil.copy2(SCRIPTS / name, scripts / name)
        shutil.copytree(REPO_ROOT / "agent-framework" / "schemas", self.repo / "agent-framework" / "schemas")
        self.entrypoint = scripts / "run-parallel-session.py"
        self.project = self.repo / "project.yaml"
        self.project.write_text("agent_framework:\n  team:\n    max_parallel_workers: 2\n")
        (self.repo / "right.txt").write_text("base right\n")
        old_directory = self.repo / "old" / "nested"
        old_directory.mkdir(parents=True)
        (old_directory / "obsolete.txt").write_text("delete in candidate only\n")
        (self.repo / "marker.txt").write_text("primary\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Parallel Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.repo / "marker.txt").write_text("primary uncommitted\n")
        self.git("add", "marker.txt")
        (self.repo / "local-note.txt").write_text("preserve untracked\n")
        self.primary_status = self.git("status", "--porcelain")
        self.primary_index = (self.repo / ".git" / "index").read_bytes()
        self.checker = self.root / "approved-check"
        self.checker.write_text("""#!/bin/sh
set -eu
[ "$PWD" != "$AF_CHECK_WORKTREE" ]
[ -z "${CODEX_API_KEY:-}" ]
case "$1" in
  contains)
    shift
    for value in "$@"; do grep -qx "$value" "$AF_CHECK_WORKTREE/$value.txt"; done ;;
  missing)
    test ! -e "$AF_CHECK_WORKTREE/$2" ;;
  reject)
    exit 7 ;;
  mutate)
    touch "$AF_CHECK_WORKTREE/unapproved.txt" ;;
esac
""")
        self.checker.chmod(0o700)

    def git(self, *args, root=None):
        return subprocess.check_output(["git", "-C", str(root or self.repo), *args], text=True, timeout=20)

    def check(self, check_id, *args):
        return {"id": check_id, "argv": [str(self.checker), *args],
                "sha256": hashlib.sha256(self.checker.read_bytes()).hexdigest(), "timeout_seconds": 5}

    def config(self, *, graph=True, gate=None):
        tasks = [
            {"id": "left", "task": "Write the left file", "owned_files": ["left.txt"],
             "checks": [self.check("left-exists", "contains", "left")]},
            {"id": "right", "task": "Replace the right file", "owned_files": ["right.txt"],
             "independent_review": "routine", "checks": [self.check("right-exists", "contains", "right")]},
        ]
        if graph:
            # Put the dependent first to show the order follows the dependency graph.
            tasks.insert(0, {"id": "downstream", "task": "Read both outputs and write the downstream file",
                             "owned_files": ["downstream.txt"], "depends_on": ["left", "right"],
                             "independent_review": "routine",
                             "checks": [self.check("all-exist", "contains", "left", "right", "downstream")]})
        managed = base_run_config(
            provider="codex", model="fixture-plan", approved_backlog=tasks, max_restarts=0,
            supervision={"review": {"model": "fixture-reviewer", "max_corrections": 0}},
        )
        for field in ("run_id", "worktree", "duration_hours", "budget"):
            del managed[field]
        return {
            "run_id": "test-run", "base_commit": self.base, "max_parallel_workers": 2,
            "budget": {"max_wall_seconds": 100, "max_task_seconds": 135,
                       "max_provider_calls": 15, "max_total_tokens": 300},
            "managed_run": managed, "integration_checks": [gate or self.check("combined", "contains", "left", "right")],
            "task_budgets": {task["id"]: {"max_task_seconds": 45, "max_provider_calls": 5,
                                          "max_total_tokens": 100} for task in tasks},
        }

    def mock_provider(self, mode):
        self.bin.mkdir(exist_ok=True)
        provider = self.bin / "provider.py"
        provider.write_text(r'''
import json, os, re, sys, time
from pathlib import Path

events = Path(EVENTS)
prompt = sys.stdin.read()
phase = os.environ["AF_PHASE"]
result = "PHASE_RESULT: ok"
if phase == "IMPLEMENT":
    task = re.search("Phase IMPLEMENT for task '([^']+)'", prompt)[1]
    (events / (task + "-started")).touch()
    if MODE == "slow":
        time.sleep(20)
        (events / (task + "-escaped-stop")).touch()
    if MODE == "overlap" and task in {"left", "right"}:
        peer = "right" if task == "left" else "left"
        end = time.monotonic() + 8
        while not (events / (peer + "-started")).exists():
            assert time.monotonic() < end, "workers did not overlap"
            time.sleep(0.05)
    if task == "downstream":
        assert Path("left.txt").read_text() == "left\n"
        assert Path("right.txt").read_text() == "right\n"
        assert not Path("old").exists()
        assert Path("nested/helper").stat().st_mode & 0o111
    if MODE == "overlap" and task == "left":
        Path("nested").mkdir()
        Path("nested/helper").write_text("helper\n")
        Path("nested/helper").chmod(0o755)
    if MODE == "overlap" and task == "right":
        Path("old/nested/obsolete.txt").unlink()
    if MODE == "out-of-scope" and task == "right":
        Path("marker.txt").write_text("unauthorized\n")
    if MODE == "stale-peer" and task == "right":
        state_file = Path(RUN_STATE)
        end = time.monotonic() + 30
        while json.loads(state_file.read_text())["tasks"]["left"]["status"] != "candidate-verified":
            assert time.monotonic() < end, "peer never finished verification"
            time.sleep(0.05)
        # Model a concurrent local edit after the child exited and its checks passed.
        (Path.cwd().parent / "left" / "left.txt").write_text("stale\n")
    content = "wrong" if MODE == "child-check-fails" and task == "right" else task
    if MODE == "oversized" and task == "right":
        content += "\n" + ("x" * (1024 * 1024))
    Path(task + ".txt").write_text(content + "\n")
    (events / (task + "-finished")).touch()
elif phase == "INDEPENDENT_REVIEW":
    revision = next(line.split(": ", 1)[1] for line in prompt.splitlines()
                    if line.startswith("Review revision: "))
    result = json.dumps({"revision": revision, "verdict": "approved", "findings": []})
print(json.dumps({"type": "thread.started", "thread_id": "mock-" + phase}))
print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": result}}))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 2, "output_tokens": 1}}))
'''.replace("EVENTS", repr(str(self.events))).replace("MODE", repr(mode))
           .replace("RUN_STATE", repr(str(self.output / "parallel-state.json"))))
        write_mock_cli(self.bin, "codex", f'''if [[ "${{1:-}}" == --version ]]; then echo codex-cli 0.166.0; exit 0; fi
if [[ " $* " == *" --help "* ]]; then exit 0; fi
exec "{sys.executable}" "{provider}"
''')
        return dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", CODEX_API_KEY="fixture-key")

    def launch(self, cfg, mode):
        config = self.root / "approved.json"
        config.write_text(json.dumps(cfg))
        return subprocess.Popen(
            [sys.executable, "-B", str(self.entrypoint), "--config", str(config),
             "--runs-dir", str(self.runs), "--worktrees-dir", str(self.worktrees)],
            cwd=self.repo, env=self.mock_provider(mode), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

    def execute(self, cfg, mode="normal"):
        with self.launch(cfg, mode) as proc:
            try:
                stdout, stderr = proc.communicate(timeout=110)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=20)
        return proc.returncode, stdout + stderr

    @property
    def output(self):
        return self.runs / "test-run"

    @property
    def integration(self):
        return self.worktrees / "test-run" / "integration"

    def state(self):
        return json.loads((self.output / "parallel-state.json").read_text())

    def parallel_source(self, name):
        with patch.object(sys, "path", [str(self.entrypoint.parent), *sys.path]):
            return runpy.run_path(str(self.entrypoint.with_name(name)))

    def test_configured_filter_runs_on_neither_ordinary_nor_later_filtered_checkout(self):
        marker = self.root / "filter-ran"
        smudge = self.root / "smudge"
        smudge.write_text(f'#!/bin/sh\ntouch "{marker}"\ncat\n')
        smudge.chmod(0o700)
        self.git("config", "filter.fixture.smudge", str(smudge))
        helper = self.parallel_source("_parallel_git.py")
        setup = helper["add_worktree"]
        ordinary = self.root / "ordinary"
        setup(self.repo, ordinary, "ordinary", self.base)
        self.assertFalse(marker.exists())
        attributes = b"right.txt filter=fixture\n"
        (self.repo / ".gitattributes").write_bytes(attributes)
        self.git("add", ".gitattributes")
        self.git("-c", "user.name=Parallel Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "add a checkout filter")
        filtered = self.git("rev-parse", "HEAD").strip()
        with self.assertRaisesRegex(ValueError, "checkout filter"):
            setup(self.repo, self.root / "filtered", "filtered", filtered)
        self.assertFalse(marker.exists())
        empty_path_baseline = helper["ScopeSnapshot"](self.base, "", {}, {})
        attributes_change = helper["FileChange"](".gitattributes", attributes, 0o644)
        with self.assertRaisesRegex(ValueError, "checkout filter"):
            helper["stage_changes"](ordinary, empty_path_baseline, [attributes_change], {".gitattributes": None})
        self.assertFalse(marker.exists())
        self.git("worktree", "add", "-qb", "unrestricted-control", str(self.root / "unrestricted"), filtered)
        self.assertTrue(marker.exists())

    def test_external_roots_reject_case_aliases_of_existing_and_future_paths(self):
        alias = self.repo.with_name(self.repo.name.upper())
        if not alias.is_dir() or not alias.samefile(self.repo):
            self.skipTest("fixture volume is case-sensitive")
        require_external = self.parallel_source("_parallel_git.py")["require_external_roots"]
        with self.assertRaisesRegex(ValueError, "outside existing checkouts"):
            require_external(self.repo, alias / "new" / "reports", self.worktrees)
        with self.assertRaisesRegex(ValueError, "separate, non-nested"):
            require_external(self.repo, self.root / "Future", self.root / "future" / "worktrees")

    def test_crashed_child_records_actionable_attention_for_unconfirmed_group(self):
        serial = self.entrypoint.with_name("run-autonomous-session.py")
        # A local fixture emulates the last atomic managed checkpoint on abrupt exit.
        serial.write_text("""
import json, sys
from pathlib import Path
cfg = json.loads(Path(sys.argv[2]).read_text())
root = Path(sys.argv[4]) / cfg['run_id']
root.mkdir()
(root / 'run-state.json').write_text(json.dumps({
    'run_id': cfg['run_id'], 'state': 'IMPLEMENT', 'active_group': 999999,
    'calls': [{'exit_kind': 'reserved'}],
}))
sys.exit(9)
""")
        self.primary_status = self.git("status", "--porcelain")
        self.primary_index = (self.repo / ".git" / "index").read_bytes()
        cfg = self.config(graph=False)
        cfg["max_parallel_workers"] = 1
        code, output = self.execute(cfg)
        self.assertEqual(code, 1, output)
        left = self.state()["tasks"]["left"]
        self.assertEqual(left["exit_code"], 9)
        self.assertEqual(left["recorded_process_group"], 999999)
        self.assertIn("999999", left["attention"])
        self.assertIn("inspect", left["attention"].lower())
        self.assertIn(left["attention"], (self.output / "parallel-report.md").read_text())
        self.assert_primary_untouched()

    def test_hung_child_records_group_without_signaling_unverified_pid(self):
        manager = self.parallel_source("run-parallel-session.py")["ParallelRun"]
        runner = manager.__new__(manager)
        runner.root = self.root
        runner.children = {"task": (SimpleNamespace(pid=1234, poll=lambda: None), 0)}
        record = {"status": "running", "state_file": "hung-state.json"}
        runner.state = {"tasks": {"task": record}}
        (self.root / record["state_file"]).write_text(json.dumps({"active_group": 5678}))
        with patch.dict(manager.stop_children.__globals__, CHILD_SHUTDOWN_GRACE_SECONDS=0), \
                patch("os.killpg") as terminate:
            runner.stop_children()
        terminate.assert_called_once_with(1234, signal.SIGTERM)
        self.assertIsNone(record["exit_code"])
        self.assertEqual(record["recorded_process_group"], 5678)
        self.assertIn("Supervisor PID 1234 did not confirm exit", record["attention"])

    def assert_primary_untouched(self):
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), self.base)
        self.assertEqual((self.repo / ".git" / "index").read_bytes(), self.primary_index)
        self.assertEqual(self.git("status", "--porcelain"), self.primary_status)
        self.assertEqual((self.repo / "marker.txt").read_text(), "primary uncommitted\n")
        self.assertEqual((self.repo / "local-note.txt").read_text(), "preserve untracked\n")

    def test_overlapping_workers_dependency_wave_and_reviewed_staged_result(self):
        cfg = self.config()
        _, left, right = cfg["managed_run"]["approved_backlog"]
        left["owned_files"].append("nested/helper")
        right["owned_files"].append("old/nested/obsolete.txt")
        cfg["integration_checks"].append(self.check("pruned-directory", "missing", "old"))
        code, output = self.execute(cfg, "overlap")
        self.assertEqual(code, 0, output + repr(self.state()))
        state = self.state()
        self.assertEqual(state["status"], "ready-for-human-review")
        self.assertEqual([wave["tasks"] for wave in state["waves"]], [["left", "right"], ["downstream"]])
        self.assertEqual(state["waves"][1]["base_commit"], state["waves"][0]["commit"])
        self.assertTrue(all(wave["checks"][0]["status"] == "passed" for wave in state["waves"]))
        left_state = json.loads((self.output / state["tasks"]["left"]["state_file"]).read_text())
        self.assertEqual(left_state["tasks"][0]["status"], "done-verified")
        self.assertEqual(state["tasks"]["left"]["revision"], left_state["tasks"][0]["review_revision"])
        self.assertEqual(state["accepted_tree"], self.git("write-tree", root=self.integration).strip())
        self.assertEqual(self.git("rev-parse", "HEAD", root=self.integration).strip(), self.base)
        self.assertEqual(self.git("diff", "--cached", "--name-only", root=self.integration).splitlines(),
                         ["downstream.txt", "left.txt", "nested/helper", "old/nested/obsolete.txt", "right.txt"])
        self.assertEqual(hashlib.sha256((self.output / "accepted.patch").read_bytes()).hexdigest(),
                         state["accepted_patch_sha256"])
        self.assert_primary_untouched()

    def test_integration_gate_failure_never_unblocks_dependent_task(self):
        code, output = self.execute(self.config(gate=self.check("gate", "reject")))
        self.assertEqual(code, 1, output)
        state = self.state()
        self.assertEqual(state["status"], "failed")
        self.assertIn("failed with exit 7", state["reason"])
        self.assertEqual(state["tasks"]["downstream"]["status"], "pending")
        self.assertEqual(state["waves"][0]["checks"][0]["status"], "failed")
        self.assertTrue((self.integration / "left.txt").is_file())
        self.assertFalse((self.output / "accepted.patch").exists())
        self.assert_primary_untouched()

    def test_integration_gate_modifying_snapshot_fails_even_on_zero_exit(self):
        code, output = self.execute(self.config(graph=False, gate=self.check("gate", "mutate")))
        self.assertEqual(code, 1, output)
        self.assertIn("modified its checked tree or index", self.state()["reason"])
        self.assertFalse((self.output / "accepted.patch").exists())
        self.assert_primary_untouched()

    def test_candidate_changed_after_verification_is_refused_before_staging(self):
        code, output = self.execute(self.config(graph=False), "stale-peer")
        self.assertEqual(code, 1, output)
        state = self.state()
        self.assertEqual(state["tasks"]["left"]["status"], "stale")
        self.assertIn("changed after its verified result was captured", state["reason"])
        self.assertFalse((self.output / "accepted.patch").exists())
        self.assertEqual(self.git("diff", "--cached", "--name-only", root=self.integration), "")
        self.assert_primary_untouched()

    def test_oversized_checked_file_is_refused_before_staging(self):
        code, output = self.execute(self.config(graph=False), "oversized")
        self.assertEqual(code, 1, output)
        state = self.state()
        self.assertEqual(state["tasks"]["right"]["child_stop"], "backlog-exhausted")
        self.assertIn("Candidate file exceeds the 1048576-byte limit: right.txt", state["reason"])
        self.assertFalse((self.output / "accepted.patch").exists())
        self.assertEqual(self.git("diff", "--cached", "--name-only", root=self.integration), "")
        self.assert_primary_untouched()

    def test_failed_or_out_of_scope_child_is_never_integrated(self):
        for index, mode in enumerate(("child-check-fails", "out-of-scope")):
            with self.subTest(mode=mode):
                cfg = self.config(graph=False)
                cfg["run_id"] = f"failure-{index}"
                code, output = self.execute(cfg, mode)
                self.assertEqual(code, 1, output)
                run = self.runs / cfg["run_id"]
                state = json.loads((run / "parallel-state.json").read_text())
                self.assertEqual(state["tasks"]["right"]["status"], "failed")
                expected = "scope-violation" if mode == "out-of-scope" else "blocked-tasks"
                self.assertEqual(state["tasks"]["right"]["child_stop"], expected)
                self.assertFalse((run / "accepted.patch").exists())
                worktree = self.worktrees / cfg["run_id"] / "integration"
                self.assertEqual(self.git("diff", "--cached", "--name-only", root=worktree), "")
                self.assert_primary_untouched()

    def test_refuses_overlap_cycle_budget_and_project_limit_before_writing(self):
        mutations = (
            (lambda cfg: cfg["managed_run"]["approved_backlog"][2]["owned_files"].append("LEFT.txt"), "overlap"),
            (lambda cfg: cfg["managed_run"]["approved_backlog"][1].update(depends_on=["downstream"]), "cycle"),
            (lambda cfg: cfg["budget"].update(max_provider_calls=1), "reservations"),
            (lambda cfg: cfg.update(max_parallel_workers=3), "worker limit"),
            (lambda cfg: cfg["integration_checks"][0].update(sha256="0" * 64), "SHA-256"),
        )
        for mutation, message in mutations:
            with self.subTest(message=message):
                cfg = self.config()
                mutation(cfg)
                code, output = self.execute(cfg)
                self.assertEqual(code, 2, output)
                self.assertIn(message, output)
                self.assertFalse(self.runs.exists())
                self.assertFalse(self.worktrees.exists())
        self.assert_primary_untouched()

    def test_stop_file_interrupts_active_children_and_preserves_a_report(self):
        with self.launch(self.config(graph=False), "slow") as proc:
            try:
                until = time.monotonic() + 10
                while not (self.events / "left-started").exists() or not (self.events / "right-started").exists():
                    self.assertIsNone(proc.poll())
                    self.assertLess(time.monotonic(), until)
                    time.sleep(0.05)
                (self.output / "STOP").touch()
                stdout, stderr = proc.communicate(timeout=12)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=20)
        self.assertEqual(proc.returncode, 1, stdout + stderr)
        state = self.state()
        self.assertEqual((state["status"], state["reason"]), ("stopped", "kill-switch"))
        for task in state["tasks"].values():
            child = json.loads((self.output / task["state_file"]).read_text())
            self.assertEqual(child["stop_reason"], "signal")
            self.assertNotIn("active_group", child)
        self.assertFalse((self.output / "accepted.patch").exists())
        self.assert_primary_untouched()


if __name__ == "__main__":
    unittest.main()
