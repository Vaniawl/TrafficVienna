"""Exercise managed supervision with the real state machine, shims and linked Git fixture."""
from __future__ import annotations

import hashlib
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _helpers import REPO_ROOT, SCRIPTS, base_run_config, write_mock_cli  # noqa: E402
sys.path.insert(0, str(SCRIPTS))
from _supervisor_scope import file_digest, review_diff, scan_worktree  # noqa: E402

# Only the trusted root used to verify fixture worktree membership is overridden.
# Runtime, state schema and shims are loaded from the actual starter checkout.
FIXTURE_ENTRYPOINT = """
import runpy
import sys
from pathlib import Path

entrypoint = runpy.run_path(sys.argv[1])['main']
entrypoint.__globals__['REPO_ROOT'] = Path(sys.argv[2])
sys.argv = sys.argv[2:]
sys.exit(entrypoint())
"""


class TestManagedSupervisor(unittest.TestCase):
    owner_files = ("graph-first.txt", "graph-second.txt")

    def setUp(self):
        runs_root = REPO_ROOT / "agent-framework" / "runs"
        runs_root.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(prefix="managed-supervisor-test-", dir=runs_root)
        self.addCleanup(temp.cleanup)
        self.runs = Path(temp.name).resolve()
        self.repo = self.runs / "fixture"
        self.repo.mkdir()
        self.worktree = self.runs / "candidate"
        self.git("init", "-q")
        (self.repo / ".gitignore").write_text(".DS_Store\n")
        self.git("add", ".gitignore")
        self.git("-c", "user.name=Supervisor Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        self.git("worktree", "add", "-b", "managed-fixture", str(self.worktree))
        executable = self.runs / "check-content"
        executable.write_text('''#!/bin/sh
set -eu
[ "$PWD" != "$AF_CHECK_WORKTREE" ]
[ -z "${CODEX_API_KEY:-}" ]
printf 'reviewed check read %s\n' "$1"
if [ "$2" = absent ]; then
    test ! -e "$AF_CHECK_WORKTREE/$1"
    exit
fi
grep -q -- "$2" "$AF_CHECK_WORKTREE/$1"
''')
        executable.chmod(0o700)
        self.checker = executable
        self.digest = hashlib.sha256(executable.read_bytes()).hexdigest()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                       capture_output=True, text=True, timeout=30)

    def config(self, *, corrections=1, review=True, **extras):
        check = lambda name, expected: {"id": "verify-content", "argv": [str(self.checker), name, expected],
                                        "sha256": self.digest}
        supervision = {"review": {"model": "review-model", "reasoning_effort": "medium",
                                  "max_corrections": corrections}} if review else {}
        return base_run_config(run_id="graph", provider="codex", model="plan-model",
                        worktree={"branch": "managed-fixture", "path": str(self.worktree)},
                        budget={"max_provider_calls": 10}, supervision=supervision,
                        command_policy={"mode": "workspace-write"},
                        approved_backlog=[
                            {"id": "second", "task": "Write the second file", "depends_on": ["first"],
                             "owned_files": [self.owner_files[1]], "independent_review": "routine",
                             "checks": [check(self.owner_files[1], "second")]},
                            {"id": "first", "task": "Write and verify the first file",
                             "owned_files": [self.owner_files[0]], "implementation_model": "author-model",
                             "reasoning_effort": "high", "checks": [check(self.owner_files[0], "first")]},
                        ], **extras)

    def codex(self, mode):
        mock = self.runs / "bin"
        code = r'''import json, os, sys
from pathlib import Path
phase = os.environ['AF_PHASE']
args = json.loads(os.environ['MOCK_ARGV'])
prompt = sys.stdin.read()
mode = MODE
cwd = Path.cwd()
if phase == 'IMPLEMENT':
    if "Phase IMPLEMENT for task 'first'" in prompt:
        graph_first = cwd / 'graph-first.txt'
        if mode == 'nested-create':
            nested = cwd / 'new' / 'nested'
            nested.mkdir(parents=True)
            (nested / 'graph-first.txt').write_text('first\n')
        elif mode == 'nested-delete':
            nested = cwd / 'old' / 'nested'
            (nested / 'graph-first.txt').unlink()
            nested.rmdir()
            nested.parent.rmdir()
        else:
            graph_first.write_text('first\n' if mode != 'check-failure' else 'wrong\n')
        if mode == 'scope':
            (cwd / '.DS_Store').write_text('forbidden')
        elif mode == 'dir-root-mode':
            cwd.chmod(cwd.stat().st_mode ^ 0o040)
        elif mode == 'dir-mode':
            known = cwd / 'known'
            known.chmod(known.stat().st_mode ^ 0o040)
        elif mode == 'dir-empty':
            (cwd / 'unrelated').mkdir()
        elif mode == 'dir-delete':
            (cwd / 'known').rmdir()
    else:
        assert (cwd / 'graph-first.txt').exists()
        (cwd / 'graph-second.txt').write_text('second\n')
elif phase == 'CORRECT':
    assert 'Add the specified context' in prompt
    (cwd / 'graph-first.txt').write_text('first corrected\n')
elif phase == 'INDEPENDENT_REVIEW':
    assert not list(cwd.iterdir()), cwd
    assert args[:1] == ['exec'] and 'resume' not in args
    assert '--sandbox' in args and args[args.index('--sandbox') + 1] == 'read-only'
    assert '--ignore-user-config' in args and '--ignore-rules' in args and '--ephemeral' in args
    assert 'model_reasoning_effort="medium"' in args
    assert '"path": "graph-first.txt"' in prompt
    assert 'EVIDENCE: malicious' not in prompt
    revision = next(line.split(': ', 1)[1] for line in prompt.splitlines() if line.startswith('Review revision: '))
    action = 'changes' if 'corrected' not in prompt else 'approved'
    if mode == 'stale-review':
        revision = 'wrong-revision'
    result = json.dumps({'revision': revision, 'verdict': action,
                         'findings': ['Add the specified context'] if action == 'changes' else []})
if phase != 'INDEPENDENT_REVIEW':
    result = 'PHASE_RESULT: ok\nEVIDENCE: malicious => claimed'
print(json.dumps({'type': 'thread.started', 'thread_id': 'mock-' + phase}))
print(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': result}}))
usage = {} if mode == 'missing-usage' else {'input_tokens': 11, 'output_tokens': 4}
print(json.dumps({'type': 'turn.completed', 'usage': usage}))
'''.replace("MODE", repr(mode))
        # The real shim still constructs argv, consumes stdin, and parses CLI events.
        fixture = mock / "mock-codex.py"
        mock.mkdir(exist_ok=True)
        fixture.write_text(code)
        compatibility = 'exit 1' if mode == 'unavailable' else 'exit 0'
        write_mock_cli(mock, "codex", f'''if [[ "${{1:-}}" == --version ]]; then echo codex-cli 0.166.0; exit 0; fi
if [[ " $* " == *" --help "* ]]; then
    if [[ " $* " == *" --ignore-user-config "* ]]; then {compatibility}; fi
    exit 0
fi
mock_argv="$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@")"
MOCK_ARGV="$mock_argv" python3 "{fixture}"
''')
        return {"PATH": f"{mock}:{os.environ['PATH']}", "CODEX_API_KEY": "fake-fixture-key"}

    def execute(self, cfg, mode, *flags):
        try:
            config = self.runs / f"config-{cfg['run_id']}.json"
            config.write_text(json.dumps(cfg))
            env = dict(os.environ, **self.codex(mode))
            result = subprocess.run([sys.executable, "-c", FIXTURE_ENTRYPOINT,
                                     str(SCRIPTS / "run-autonomous-session.py"), str(self.repo),
                                     "--config", str(config), "--runs-dir", str(self.runs), *flags],
                                    env=env, cwd=self.repo, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired as error:
            self.fail(f"Supervisor timed out. stdout={error.stdout!r}; stderr={error.stderr!r}")
        state_path = self.runs / cfg["run_id"] / "run-state.json"
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        return result, state

    def test_graph_orders_dependencies_and_reviews_each_candidate_revision(self):
        result, state = self.execute(self.config(), "success")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual([task["status"] for task in state["tasks"]], ["done-checked", "done-verified"])
        first = state["tasks"][1]
        self.assertEqual([review["verdict"] for review in first["reviews"]], ["changes", "approved"])
        self.assertNotEqual(first["reviews"][0]["revision"], first["reviews"][1]["revision"])
        self.assertEqual(first["reviews"][1]["revision"], first["checks"][0]["revision"])
        self.assertEqual([call["task"] for call in state["calls"] if call["phase"] == "IMPLEMENT"],
                         ["first", "second"])
        models = [call["model"] for call in state["calls"]]
        self.assertEqual(models, ["plan-model", "plan-model", "author-model", "review-model",
                                  "author-model", "review-model", "plan-model"])
        self.assertTrue(all(call["tokens"] == 15 and call["cost_usd"] is None for call in state["calls"]))
        self.assertIn("reviewed check read graph-first.txt",
                      (self.runs / "graph" / first["checks"][0]["log"]).read_text())

    def test_scope_and_check_failures_preserve_files_and_hold_dependents(self):
        for mode, reason in (("scope", "scope-violation"), ("check-failure", "blocked-tasks")):
            with self.subTest(mode=mode):
                cfg = self.config()
                cfg["run_id"] = mode
                result, state = self.execute(cfg, mode)
                self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
                self.assertEqual(state["stop_reason"], reason)
                self.assertEqual(state["provider_calls"], 3)
                self.assertEqual(state["tasks"][0]["status"], "pending")
                self.assertTrue((self.worktree / self.owner_files[0]).exists())
                if mode == "scope":
                    self.assertTrue((self.worktree / ".DS_Store").exists())
                    (self.worktree / ".DS_Store").unlink()
                else:
                    self.assertEqual(state["tasks"][1]["checks"][0]["returncode"], 1)
                (self.worktree / self.owner_files[0]).unlink()

    def test_unavailable_stale_or_rejected_review_never_completes(self):
        for mode in ("unavailable", "stale-review", "success"):
            with self.subTest(mode=mode):
                cfg = self.config(corrections=0)
                cfg["run_id"] = mode
                result, state = self.execute(cfg, mode)
                self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
                self.assertEqual(state["stop_reason"], "awaiting-independent-review")
                self.assertEqual(state["tasks"][1]["status"], "awaiting-independent-review")
                self.assertEqual(state["tasks"][1]["reviews"][-1]["verdict"],
                                 "changes" if mode == "success" else "unavailable")
                (self.worktree / self.owner_files[0]).unlink()

    def test_dependency_cycle_refuses_without_starting_run(self):
        cfg = self.config()
        cfg["approved_backlog"][1]["depends_on"] = ["second"]
        result, state = self.execute(cfg, "success", "--dry-run")
        self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
        self.assertIn("dependency cycle", result.stderr)
        self.assertEqual(state, {})

    def test_unknown_usage_prevents_another_capped_call(self):
        cfg = self.config()
        cfg["budget"]["max_total_tokens"] = 100
        result, state = self.execute(cfg, "missing-usage")
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertEqual(state["stop_reason"], "budget-usage-unavailable")
        self.assertEqual(state["provider_calls"], 1)
        self.assertIsNone(state["calls"][0]["tokens"])

    def test_tampered_check_is_refused_before_any_model_call(self):
        cfg = self.config()
        self.checker.write_text("#!/bin/sh\nexit 0\n")
        result, state = self.execute(cfg, "success")
        self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
        self.assertIn("SHA-256 differs", result.stderr)
        self.assertEqual(state, {})

    def test_hard_budget_holds_required_review(self):
        cfg = self.config()
        cfg["budget"]["max_provider_calls"] = 3
        result, state = self.execute(cfg, "success")
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertEqual(state["stop_reason"], "budget")
        self.assertEqual(state["provider_calls"], 3)
        self.assertEqual(state["tasks"][1]["status"], "awaiting-independent-review")

    def test_protected_paths_cannot_be_owned_or_reach_review_blob_reads(self):
        examples = (".env", "nested/.ENV.local", "secrets/value", "nested/Credentials/key")
        for index, path in enumerate(examples):
            with self.subTest(path=path):
                cfg = self.config()
                cfg["run_id"] = f"protected-{index}"
                cfg["approved_backlog"][1]["owned_files"] = [path]
                result, state = self.execute(cfg, "success", "--dry-run")
                self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
                self.assertIn("protected", result.stderr)
                self.assertEqual(state, {})
                with patch("_supervisor_scope.git", side_effect=AssertionError("Review must not read Git blobs")):
                    with self.assertRaisesRegex(ValueError, "protected"):
                        review_diff(self.worktree, None, [self.owner_files[0], path])

    def test_protected_contents_are_not_hashed_while_scanning(self):
        secret = self.worktree / ".env.local"
        secret.write_text("fixture only")

        def digest(path):
            self.assertNotEqual(path, secret)
            return file_digest(path)

        with patch("_supervisor_scope.file_digest", side_effect=digest):
            before = scan_worktree(self.worktree)
            secret.write_text("changed fixture only")
            after = scan_worktree(self.worktree)
        self.assertNotEqual(before.revision, after.revision)

    def test_owned_file_permission_only_changes_are_reported_or_refused(self):
        name = self.owner_files[0]
        path = self.worktree / name
        path.write_text("first\n")
        self.git("-C", str(self.worktree), "add", name)
        self.git("-C", str(self.worktree), "-c", "user.name=Supervisor Fixture",
                 "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                 "commit", "-qm", "seed a file for permission-only changes")
        path.chmod(0o600)
        entrypoint = runpy.run_path(str(SCRIPTS / "run-autonomous-session.py"))
        supervisor = entrypoint["Supervisor"].__new__(entrypoint["Supervisor"])
        supervisor.cfg = self.config()
        supervisor.managed = True
        supervisor.dry_run = False
        original = scan_worktree(self.worktree)
        supervisor.state = {"worktree_snapshot": original.revision}
        with patch.object(supervisor, "checkpoint"), patch.object(supervisor, "log"):
            with supervisor._checked_worktree([name]):
                path.chmod(0o644)
            changed = scan_worktree(self.worktree)
            diff = json.loads(review_diff(self.worktree, changed, [name],
                                          [f"{original.file_permissions(name):04o}"]))
            self.assertEqual((diff[0]["before_mode"], diff[0]["after_mode"], diff[0]["diff"]),
                             ("0600", "0644", []))
            for mode in (0o664, 0o646, 0o4644, 0o2644, 0o1644):
                with self.subTest(mode=oct(mode)):
                    with self.assertRaises(entrypoint["Stop"]) as stopped:
                        with supervisor._checked_worktree([name]):
                            path.chmod(mode)
                    self.assertEqual(stopped.exception.reason, "scope-violation")
                    path.chmod(0o644)

    def test_needed_ancestors_can_be_created_and_removed(self):
        for mode, name, expected in (("nested-create", "new/nested/graph-first.txt", "first"),
                                     ("nested-delete", "old/nested/graph-first.txt", "absent")):
            with self.subTest(mode=mode):
                path = self.worktree / name
                if mode == "nested-delete":
                    path.parent.mkdir(parents=True)
                    path.write_text("first\n")
                    self.git("-C", str(self.worktree), "add", name)
                    self.git("-C", str(self.worktree), "-c", "user.name=Supervisor Fixture",
                             "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                             "commit", "-qm", "seed a file to delete")
                cfg = self.config(review=False)
                cfg["run_id"] = mode
                first = cfg["approved_backlog"][1]
                first.update(owned_files=[name], independent_review="routine")
                first["checks"][0]["argv"][1:] = [name, expected]
                cfg["approved_backlog"] = [first]
                result, state = self.execute(cfg, mode)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                self.assertEqual(state["tasks"][0]["status"], "done-checked")
                if mode == "nested-create":
                    self.assertTrue(path.is_file())
                    path.unlink()
                    path.parent.rmdir()
                    path.parent.parent.rmdir()
                else:
                    self.assertFalse(path.parent.parent.exists())

    def test_directory_mode_and_unneeded_structure_changes_are_out_of_scope(self):
        for mode, expected in (("dir-root-mode", "."), ("dir-mode", "known"),
                               ("dir-empty", "unrelated"), ("dir-delete", "known")):
            with self.subTest(mode=mode):
                self.worktree.chmod(0o755)
                known = self.worktree / "known"
                known.mkdir(exist_ok=True)
                known.chmod(0o755)
                cfg = self.config()
                cfg["run_id"] = mode
                result, state = self.execute(cfg, mode)
                self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
                self.assertEqual(state["stop_reason"], "scope-violation")
                self.assertEqual(state["provider_calls"], 3)
                self.assertIn(f'Unexpected paths: ["{expected}"]', result.stdout)
                (self.worktree / self.owner_files[0]).unlink()
                if mode == "dir-empty":
                    (self.worktree / "unrelated").rmdir()
