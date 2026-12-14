#!/usr/bin/env python3
"""Run approved managed tasks in isolated waves and stage a checked integration candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

from _lib import FRAMEWORK_DIR, REPO_ROOT, SchemaError, load_json, validate_schema
from _parallel_git import (
    PATCH_LIMIT, SESSION_CONTENT_LIMIT, add_worktree, capture_changes, checkpoint_commit, git,
    require_external_roots, stage_changes,
)
from _project import team_options
from _supervisor_scope import approved_executable, config_problem, pin_executable, scan_worktree

SERIAL = Path(__file__).with_name("run-autonomous-session.py")
BUDGET_KEYS = ("max_task_seconds", "max_provider_calls", "max_total_tokens")
GENERATED_SERIAL_KEYS = {"run_id", "worktree", "duration_hours", "budget", "kill_switch_file", "dry_run"}
TASK_ALLOCATION_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": list(BUDGET_KEYS),
    "properties": {key: {"type": "integer", "minimum": 1} for key in BUDGET_KEYS},
}
LOG_LIMIT = 16 * 1024 * 1024
CHILD_LOG_TOTAL_LIMIT = 64 * 1024 * 1024
CHILD_SHUTDOWN_GRACE_SECONDS = 15


class RunStopped(Exception):
    pass


def json_bytes(data, *, compact: bool = False) -> bytes:
    if compact:
        return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def atomic_write(path: Path, contents: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def validate(cfg: dict, runs: Path, worktrees: Path) -> list[dict]:
    validate_schema(cfg, load_json(FRAMEWORK_DIR / "schemas" / "parallel-session.schema.json"))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", cfg["run_id"]):
        raise ValueError("Invalid run ID")
    require_external_roots(REPO_ROOT, runs, worktrees)
    team = team_options(REPO_ROOT)
    if team is None or cfg["max_parallel_workers"] > team["max_parallel_workers"]:
        raise ValueError("Parallel execution requires team configuration and must respect its worker limit")
    base = git(REPO_ROOT, "rev-parse", "--verify", cfg["base_commit"] + "^{commit}").decode().strip()
    if base != cfg["base_commit"]:
        raise ValueError("base_commit must identify an exact commit")

    run = cfg["managed_run"]
    if GENERATED_SERIAL_KEYS.intersection(run) or "supervision" not in run:
        raise ValueError("managed_run requires supervision and must omit coordinator-generated keys")
    schema = load_json(FRAMEWORK_DIR / "schemas" / "autonomous-run.schema.json")
    full = {**run, "duration_hours": 1, "worktree": {"branch": "preflight"},
            "budget": {"max_provider_calls": 1}}
    validate_schema(full, schema)
    json_bytes(cfg, compact=True)  # Reject non-finite numbers accepted by Python's JSON parser.
    problem = config_problem(full)
    if problem:
        raise ValueError(problem)
    if run["command_policy"]["mode"] != "workspace-write":
        raise ValueError("Parallel writers require managed workspace-write mode")
    network = run["network_policy"]["mode"]
    if network in {"allowlist", "offline"} and run.get("provider_risk_acknowledged") is not True:
        raise ValueError("The selected network policy requires the managed supervisor's risk acknowledgment")

    tasks = run["approved_backlog"]
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9-]*", task["id"]) for task in tasks):
        raise ValueError("Invalid managed task ID")
    if any(t.get("independent_review", "required") == "required" for t in tasks) and not run["supervision"].get("review"):
        raise ValueError("A task requires independent review but no reviewer is configured")
    allocations = cfg["task_budgets"]
    if set(allocations) != {task["id"] for task in tasks}:
        raise ValueError("task_budgets must allocate every approved task exactly once")
    for task_id, allocation in allocations.items():
        validate_schema(allocation, TASK_ALLOCATION_SCHEMA, path=f"task_budgets.{task_id}")
        if (allocation["max_task_seconds"] > cfg["budget"]["max_wall_seconds"]
                or allocation["max_task_seconds"] < math.ceil(run["min_useful_work_minutes"] * 60)):
            raise ValueError(f"{task_id} time reservation is outside the wall limit or below the minimum useful work window")
    for key in BUDGET_KEYS:
        if sum(allocation[key] for allocation in allocations.values()) > cfg["budget"][key]:
            raise ValueError(f"Task reservations exceed aggregate {key}")

    checks = cfg["integration_checks"]
    check_schema = schema["properties"]["approved_backlog"]["items"]["properties"]["checks"]
    validate_schema(checks, check_schema)
    if len({check["id"] for check in checks}) != len(checks):
        raise ValueError("Integration check IDs must be unique")
    for check in [*checks, *(check for task in tasks for check in task["checks"])]:
        executable = check["argv"][0]
        if not Path(executable).is_absolute() or any("\0" in arg for arg in check["argv"]):
            raise ValueError("Checks require absolute executables and literal arguments")
        # No approved executable may be materialized within any session checkout.
        approved_executable(check, worktrees)
    return tasks


class ParallelRun:
    def __init__(self, cfg: dict, tasks: list[dict], runs: Path, worktrees: Path):
        self.cfg = cfg
        self.tasks = tasks
        self.root = runs / cfg["run_id"]
        self.checkout_root = worktrees / cfg["run_id"]
        self.integration = self.checkout_root / "integration"
        self.deadline = time.monotonic() + cfg["budget"]["max_wall_seconds"]
        self.stopping = False
        self.children = {}
        self.accepted_files = {}
        self.state = {
            "run_id": cfg["run_id"], "base_commit": cfg["base_commit"], "status": "running",
            "reason": None, "elapsed_seconds": 0.0, "max_parallel_workers": cfg["max_parallel_workers"],
            "budget": cfg["budget"], "task_budgets": cfg["task_budgets"],
            "config_digest": hashlib.sha256(json_bytes(cfg, compact=True)).hexdigest(),
            "integration": str(self.integration), "accepted_commit": cfg["base_commit"],
            "accepted_tree": None, "accepted_snapshot": None, "accepted_content_bytes": 0, "waves": [],
            "tasks": {task["id"]: {"status": "pending", "worktree": str(self.worktree(task["id"])),
                                  "state_file": f"children/{task['id']}/run-state.json",
                                  "log": f"child-logs/{task['id']}.log"} for task in tasks},
        }
        runs.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root.mkdir(mode=0o700)
        for directory in ("child-configs", "child-logs", "children", "integration-logs"):
            (self.root / directory).mkdir(mode=0o700)
        atomic_write(self.root / "approved-config.json", json_bytes(cfg))
        self.started = time.monotonic()
        self.checkpoint()

    def worktree(self, task_id: str) -> Path:
        return self.checkout_root / "tasks" / task_id

    def branch(self, name: str) -> str:
        # Keep distinct names even when task IDs include the integration name.
        return f"af-parallel/{self.cfg['run_id']}/{name}"

    def checkpoint(self) -> None:
        self.state["elapsed_seconds"] = round(time.monotonic() - self.started, 3)
        atomic_write(self.root / "parallel-state.json", json_bytes(self.state))
        lines = [
            f"# Parallel session {self.cfg['run_id']}", "",
            f"- Status: {self.state['status']}", f"- Reason: {self.state['reason'] or '—'}",
            f"- Base: {self.state['base_commit']}", f"- Integration checkout: {self.integration}",
            f"- Last accepted integration tree: {self.state['accepted_tree'] or '—'}",
            f"- Last accepted integration checkpoint: {self.state['accepted_commit']}", "",
            "Task evidence and wave checks are recorded in `parallel-state.json`.", "",
        ]
        for task_id, task in self.state["tasks"].items():
            lines.append(f"- {task_id}: {task['status']} ({task['state_file']})")
            if task.get("attention"):
                lines.append(f"  {task['attention']}")
        lines.extend(["", "Review the recorded tree and `accepted.patch` before applying any changes.",
                      "A failed wave may leave unaccepted changes in the integration checkout."])
        atomic_write(self.root / "parallel-report.md", ("\n".join(lines) + "\n").encode())

    def on_signal(self, *_):
        self.stopping = True

    def guard(self):
        if self.stopping:
            raise RunStopped("signal")
        if os.path.lexists(self.root / "STOP"):
            raise RunStopped("kill-switch")
        if time.monotonic() >= self.deadline:
            raise RunStopped("deadline")

    def initialize(self) -> None:
        self.checkout_root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.checkout_root.mkdir(mode=0o700)
        (self.checkout_root / "tasks").mkdir(mode=0o700)
        add_worktree(REPO_ROOT, self.integration, self.branch("integration"), self.cfg["base_commit"])
        self.integration_snapshot = scan_worktree(self.integration)
        self.state["accepted_snapshot"] = self.integration_snapshot.revision
        self.checkpoint()

    def child_config(self, task: dict) -> dict:
        task_id = task["id"]
        allocation = self.cfg["task_budgets"][task_id]
        checked_task = {key: value for key, value in task.items() if key != "depends_on"}
        return {
            **self.cfg["managed_run"], "run_id": task_id, "approved_backlog": [checked_task],
            "duration_hours": allocation["max_task_seconds"] / 3600,
            "worktree": {"branch": self.branch(f"task-{task_id}"), "path": str(self.worktree(task_id))},
            "budget": {key: allocation[key] for key in BUDGET_KEYS if key != "max_task_seconds"},
        }

    def start_child(self, cfg: dict, baseline) -> None:
        self.guard()
        task_id = cfg["run_id"]
        record = self.state["tasks"][task_id]
        config_path = self.root / "child-configs" / f"{task_id}.json"
        atomic_write(config_path, json_bytes(cfg))
        record.update(status="launch-reserved", base_revision=baseline.revision)
        self.checkpoint()
        env = {key: value for key, value in os.environ.items() if not key.startswith(("GIT_", "PYTHON"))}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        with (self.root / record["log"]).open("xb") as log:
            proc = subprocess.Popen(
                [sys.executable, "-B", str(SERIAL), "--config", str(config_path),
                 "--runs-dir", str(self.root / "children")], env=env, cwd=self.root, stdin=subprocess.DEVNULL,
                stdout=log, stderr=log, start_new_session=True,
            )
        self.children[task_id] = (proc, time.monotonic() + self.cfg["task_budgets"][task_id]["max_task_seconds"])
        record.update(status="running", pid=proc.pid)
        self.checkpoint()

    def stop_children(self) -> None:
        for proc, _ in self.children.values():
            if proc.poll() is None:
                try:
                    # The serial supervisor owns cancellation of the separate active provider group.
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        until = time.monotonic() + CHILD_SHUTDOWN_GRACE_SECONDS
        while any(proc.poll() is None for proc, _ in self.children.values()) and time.monotonic() < until:
            time.sleep(0.1)
        for task_id, (proc, _) in self.children.items():
            record = self.state["tasks"][task_id]
            exit_code = proc.poll()
            record["exit_code"] = exit_code
            if record["status"] == "running":
                record["status"] = "interrupted"
            self.record_shutdown_attention(record, proc.pid, exit_code)
        self.children.clear()

    def record_shutdown_attention(self, record: dict, pid: int, exit_code: int | None) -> None:
        try:
            checkpoint = load_json(self.root / record["state_file"])
        except (OSError, ValueError):
            checkpoint = None
        checkpoint = checkpoint if isinstance(checkpoint, dict) else {}
        group = checkpoint.get("active_group")
        if type(group) is int and group > 1:
            # A checkpoint can outlive a process. A recorded ID cannot establish
            # current ownership of a different process group or authorize a signal.
            record["recorded_process_group"] = group
            recorded_group = f" The last checkpoint recorded provider group {group}."
        else:
            recorded_group = ""
        calls = checkpoint.get("calls")
        incomplete_call = isinstance(calls, list) and any(
            isinstance(call, dict) and call.get("exit_kind") == "reserved" for call in calls
        )
        if exit_code is None:
            problem = f"Supervisor PID {pid} did not confirm exit."
        elif recorded_group or incomplete_call or (checkpoint.get("state") != "STOPPED" and exit_code != 2):
            problem = f"Supervisor PID {pid} exited without confirmed provider cleanup."
        else:
            return
        record["attention"] = (
            f"{problem}{recorded_group} Inspect the child state and log, then verify live PID, command, "
            "start time and group membership before signaling any process or reusing its worktree."
        )

    def check_child_logs(self, task_id: str) -> None:
        log = self.root / "child-logs" / f"{task_id}.log"
        size = log.stat().st_size
        if size > LOG_LIMIT:
            raise RunStopped(f"Child {task_id} exceeded the {LOG_LIMIT}-byte supervisor output limit")
        managed_logs = self.root / "children" / task_id / "logs"
        for path in managed_logs.glob("*"):
            try:
                size += path.stat(follow_symlinks=False).st_size
            except FileNotFoundError:
                continue  # The serial supervisor may rotate a transient artifact.
            if size > CHILD_LOG_TOTAL_LIMIT:
                raise RunStopped(f"Child {task_id} exceeded the {CHILD_LOG_TOTAL_LIMIT}-byte log limit")

    def verify_child(self, task: dict, child: dict, baseline, returncode: int, remaining_bytes: int):
        task_id = task["id"]
        record = self.state["tasks"][task_id]
        record.update(status="failed", exit_code=returncode)
        try:
            state = load_json(self.root / record["state_file"])
            validate_schema(state, load_json(FRAMEWORK_DIR / "schemas" / "run-state.schema.json"))
        except (OSError, SchemaError, ValueError) as error:
            raise ValueError(f"Child {task_id} has no valid managed run-state evidence") from error
        record.update(child_stop=state["stop_reason"], calls=state["provider_calls"],
                      reported_tokens=state["budget_spent"]["total_tokens"])
        expected_digest = hashlib.sha256(json_bytes([False, child], compact=True)).hexdigest()
        if (returncode or state["state"] != "STOPPED" or state["stop_reason"] != "backlog-exhausted"
                or state.get("simulated") is not False or state.get("config_digest") != expected_digest
                or not state.get("calls") or state.get("active_group")
                or [item["id"] for item in state["tasks"]] != [task_id]):
            raise ValueError(f"Child {task_id} did not complete managed execution against the approved configuration")
        serial = runpy.run_path(str(SERIAL))["Supervisor"]
        if serial.semantic_state_problems(state, task_id):
            raise ValueError(f"Child {task_id} failed managed state invariants")
        calls = state["calls"]
        budget = child["budget"]
        if (not calls or len(calls) > budget["max_provider_calls"]
                or any(call["tokens"] is None or call["exit_kind"] == "reserved" for call in calls)
                or sum(call["tokens"] for call in calls) != state["budget_spent"]["total_tokens"]
                or state["budget_spent"]["total_tokens"] > budget["max_total_tokens"]):
            raise ValueError(f"Child {task_id} has incomplete usage evidence or exceeded its allocation")

        result = state["tasks"][0]
        review_required = task.get("independent_review") != "routine" or result.get("needs_review")
        status = "done-verified" if review_required else "done-checked"
        result_checks = [(item["id"], item["argv"], item["sha256"], item["returncode"])
                         for item in result.get("checks", [])]
        expected_checks = [(item["id"], item["argv"], item["sha256"], 0) for item in task["checks"]]
        after = scan_worktree(self.worktree(task_id))
        if (result["status"] != status or result_checks != expected_checks
                or after.revision != state["worktree_snapshot"] or after.revision != result["review_revision"]):
            raise ValueError(f"Child {task_id} has missing or stale revision-specific check or review evidence")
        owned = set(task["owned_files"])
        changes, content_bytes = capture_changes(self.worktree(task_id), baseline, after, owned, remaining_bytes)
        record.update(status="candidate-verified", revision=after.revision, changed_paths=[c.name for c in changes])
        return changes, content_bytes

    def run_wave(self, tasks: list[dict], wave: dict) -> None:
        self.guard()
        if scan_worktree(self.integration).revision != self.integration_snapshot.revision:
            raise ValueError("Integration checkout has changed since its last checkpoint")
        baselines = {}
        configs = {}
        for task in tasks:
            self.guard()
            task_id = task["id"]
            config = self.child_config(task)
            worktree = self.worktree(task_id)
            add_worktree(REPO_ROOT, worktree, config["worktree"]["branch"], self.state["accepted_commit"])
            baseline = scan_worktree(worktree)
            if any(baseline.files.get(name) != expected for name, expected in self.accepted_files.items()):
                raise ValueError(f"Child {task_id} did not materialize the exact accepted dependency files")
            for name in task["owned_files"]:
                path = worktree / name
                if path.parent.resolve() != path.parent or path.is_symlink() or path.is_dir():
                    raise ValueError(f"Child {task_id} has a directory or link in an owned file path")
            baselines[task_id] = baseline
            configs[task_id] = config
        for task in tasks:
            task_id = task["id"]
            self.start_child(configs[task_id], baselines[task_id])
        changes = []
        candidate_bases = {}
        total_bytes = self.state["accepted_content_bytes"]
        by_id = {task["id"]: task for task in tasks}
        while self.children:
            self.guard()
            for task_id, (proc, deadline) in list(self.children.items()):
                self.check_child_logs(task_id)
                if proc.poll() is None:
                    if time.monotonic() >= deadline:
                        raise RunStopped(f"task-deadline: {task_id}")
                    continue
                baseline = baselines[task_id]
                captured, content_bytes = self.verify_child(
                    by_id[task_id], configs[task_id], baseline, proc.returncode, SESSION_CONTENT_LIMIT - total_bytes,
                )
                del self.children[task_id]
                total_bytes += content_bytes
                changes.extend(captured)
                candidate_bases.update({change.name: baseline.files.get(change.name) for change in captured})
                self.checkpoint()
            if self.children:
                time.sleep(0.1)
        for task_id in by_id:
            self.guard()
            record = self.state["tasks"][task_id]
            if scan_worktree(self.worktree(task_id)).revision != record["revision"]:
                record["status"] = "stale"
                raise ValueError(f"Child {task_id} changed after its verified result was captured")
        self.integrate(changes, candidate_bases, wave, total_bytes)
        for task in tasks:
            self.state["tasks"][task["id"]]["status"] = "integrated"
        self.checkpoint()

    def run_check(self, check: dict, output: Path, snapshot) -> int:
        with tempfile.TemporaryDirectory(prefix="integration-check-", dir=self.root) as sandbox:
            executable = pin_executable(check, self.integration, Path(sandbox))
            args = [str(executable), *check["argv"][1:]]
            env = {"PATH": os.defpath, "HOME": sandbox, "TMPDIR": sandbox, "LANG": "C",
                   "AF_CHECK_WORKTREE": str(self.integration), "AF_CHECK_REVISION": snapshot.revision}
            end = time.monotonic() + check.get("timeout_seconds", 300)
            with output.open("xb") as log:
                proc = subprocess.Popen(args, cwd=sandbox, env=env, stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=log, start_new_session=True)
                try:
                    while proc.poll() is None:
                        self.guard()
                        if log.tell() > LOG_LIMIT:
                            raise RunStopped(f"integration-check-output-limit: {check['id']}")
                        if time.monotonic() >= end:
                            raise RunStopped(f"integration-check-timeout: {check['id']}")
                        time.sleep(0.1)
                    if log.tell() > LOG_LIMIT:
                        raise RunStopped(f"integration-check-output-limit: {check['id']}")
                finally:
                    # Approved checks may start subprocesses. End the whole group even on normal exit.
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait(timeout=5)
        return proc.returncode

    def integrate(self, changes: list, bases: dict, wave: dict, total_bytes: int) -> None:
        self.guard()
        before = scan_worktree(self.integration)
        if before.revision != self.integration_snapshot.revision:
            raise ValueError("Integration checkout changed while child tasks ran")
        if len(changes) != len(bases):
            raise ValueError("Wave changes overlap")
        wave["status"] = "staging"
        self.checkpoint()
        stage_changes(self.integration, before, changes, bases)
        staged = scan_worktree(self.integration)
        expected = {change.name: change.snapshot_entry for change in changes}
        if (before.head != staged.head or before.changed_paths(staged) != set(expected)
                or before.unexpected_directories(staged, set(expected))
                or any(staged.files.get(name) != value for name, value in expected.items())):
            raise ValueError("Integration files do not match the verified child bytes")
        tree = git(self.integration, "write-tree").decode().strip()
        wave.update(status="checking", snapshot=staged.revision, tree=tree, checks=[])
        self.checkpoint()
        for check in self.cfg["integration_checks"]:
            self.guard()
            output = self.root / "integration-logs" / f"{wave['number']}-{check['id']}.log"
            record = {"id": check["id"], "argv": check["argv"], "sha256": check["sha256"], "tree": tree,
                      "revision": staged.revision, "log": str(output.relative_to(self.root)), "status": "running"}
            wave["checks"].append(record)
            self.checkpoint()
            try:
                code = self.run_check(check, output, staged)
                record["returncode"] = code
                if scan_worktree(self.integration).revision != staged.revision:
                    raise ValueError(f"Integration check {check['id']} modified its checked tree or index")
                if code:
                    raise ValueError(f"Integration check {check['id']} failed with exit {code}")
            except (ValueError, RunStopped, OSError, subprocess.SubprocessError):
                record["status"] = "failed"
                raise
            record.update(status="passed", returncode=code)
            self.checkpoint()

        self.guard()
        if scan_worktree(self.integration).revision != staged.revision:
            raise ValueError("Integration checkout changed after its gate checks")
        commit = checkpoint_commit(self.integration, tree, self.cfg["base_commit"], self.cfg["run_id"])
        patch = git(self.integration, "diff", "--cached", "--binary", "--no-ext-diff",
                    "--no-textconv", "--no-renames", limit=PATCH_LIMIT)
        if scan_worktree(self.integration).revision != staged.revision:
            raise ValueError("Integration checkout changed while producing the accepted patch")
        self.guard()
        patch_name = f"accepted-wave-{wave['number']}.patch"
        atomic_write(self.root / patch_name, patch)
        self.state.update(accepted_tree=tree, accepted_commit=commit, accepted_snapshot=staged.revision,
                          accepted_patch=patch_name, accepted_patch_sha256=hashlib.sha256(patch).hexdigest(),
                          accepted_content_bytes=total_bytes)
        wave.update(status="passed", commit=commit)
        self.integration_snapshot = staged
        self.accepted_files.update(expected)
        self.checkpoint()
        atomic_write(self.root / "accepted.patch", patch)

    def run(self) -> int:
        signal.signal(signal.SIGTERM, self.on_signal)
        signal.signal(signal.SIGINT, self.on_signal)
        try:
            self.guard()
            self.initialize()
            completed = set()
            pending = self.tasks.copy()
            while pending:
                self.guard()
                ready = [task for task in pending if set(task.get("depends_on", [])) <= completed]
                batch = ready[:self.cfg["max_parallel_workers"]]
                if not batch:
                    raise ValueError("No eligible tasks remain")
                ids = [task["id"] for task in batch]
                wave = {"number": len(self.state["waves"]) + 1, "tasks": ids,
                        "base_commit": self.state["accepted_commit"], "status": "running"}
                self.state["waves"].append(wave)
                self.checkpoint()
                self.run_wave(batch, wave)
                completed.update(ids)
                pending = [task for task in pending if task["id"] not in completed]
            self.guard()
            self.state["status"] = "ready-for-human-review"
        except (RunStopped, ValueError, OSError, subprocess.SubprocessError, SchemaError) as error:
            self.state.update(status="stopped" if isinstance(error, RunStopped) else "failed", reason=str(error))
        finally:
            self.stop_children()
            if self.state["status"] == "running":
                self.state.update(status="failed", reason="Unexpected coordinator failure")
            if self.state["waves"] and self.state["waves"][-1]["status"] != "passed":
                self.state["waves"][-1]["status"] = self.state["status"]
            self.checkpoint()
        print(f"{self.state['status']}: {self.root / 'parallel-report.md'}")
        return 0 if self.state["status"] == "ready-for-human-review" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="Human-reviewed parallel configuration JSON")
    parser.add_argument("--runs-dir", type=Path, default=Path.home() / ".agent-framework" / "parallel-runs")
    parser.add_argument("--worktrees-dir", type=Path, default=Path.home() / ".agent-framework" / "parallel-worktrees")
    parser.add_argument("--validate-only", action="store_true", help="Validate the trusted configuration and exit")
    args = parser.parse_args()
    runs, worktrees = args.runs_dir.resolve(), args.worktrees_dir.resolve()
    try:
        cfg = load_json(args.config)
        tasks = validate(cfg, runs, worktrees)
        if args.validate_only:
            print(f"Validated {len(tasks)} tasks with {cfg['max_parallel_workers']} worker slots")
            return 0
        if os.path.lexists(worktrees / cfg["run_id"]):
            raise ValueError("Session worktree directory already exists. Use a new run ID or inspect the existing run.")
        runner = ParallelRun(cfg, tasks, runs, worktrees)
    except (OSError, ValueError, SchemaError, subprocess.SubprocessError, SystemExit) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return runner.run()


if __name__ == "__main__":
    sys.exit(main())
