# Parallel managed sessions

Use the parallel runner for an owner-approved group of tasks with disjoint exact
owned paths. It starts one existing managed supervisor per eligible task, with one
isolated linked worktree per child. A wave contains up to three tasks, subject to
the lower limit in `project.yaml` and the run configuration. A dependent task becomes
eligible after its prerequisite wave passes the individual gates and the combined
integration checks. Its checkout starts from the most recent accepted integration
tree, which includes all earlier accepted waves.

## Prepare and launch

Use Python 3.11 or later with the framework's pinned PyYAML dependency and Git.
Start with [the example configuration](run.json). Supply an exact reviewed
`base_commit` and a new `run_id`. In `managed_run`, use the serial
[managed task contracts](../WORKFLOW.md), including exact owned files, dependencies,
checks, and the independent review configuration where required. The coordinator
sets the child worktree, time and budget. A task may own a path already tracked at
the base or create an exact new path. Git represents checked changes with regular
file modes `0644` and `0755`. Ownership overlap, directory/file overlap, case-folded
aliases, unknown prerequisites and cycles are refused before provider launch.
The coordinator evaluates Git attributes before checkout and after staging.
It refuses tracked files that activate a configured Git clean, smudge, or
process filter. An unused Git LFS configuration is compatible.

Set `budget.max_wall_seconds` for the whole run and allocate
`max_task_seconds`, `max_provider_calls` and `max_total_tokens` to each task.
The sum of each allocation must fit the corresponding aggregate budget. Allocate
provider calls for planning, authoring, review and any corrections. Tokens are
a between-call threshold in the child supervisor. An in-flight call can exceed
its remaining allocation. The coordinator rejects candidates with incomplete
usage evidence or overspent tokens. The wall deadline stops new work and requests
cancellation of running children. Git operations, snapshot reads and process
shutdown can take additional time.

A changed source or candidate file may contain up to 1 MiB. The sum of both
versions of changed files is limited to 8 MiB across the session. Accepted patch
output is limited to 32 MiB. Higher-volume changes can use a separate reviewed
workflow. The coordinator polls log sizes and stops on a 16 MiB supervisor or
integration check log, or 64 MiB combined managed logs per child. A burst can
exceed those thresholds before the next poll.

Copy the approved check programs to a trusted path outside the session checkout
root. Set the exact executable paths, SHA-256 digests and literal arguments in
the task and integration checks. The integration checks run after each wave, so
choose checks appropriate for intermediate combined trees as well as the final
tree. Checks run with `AF_CHECK_WORKTREE` pointing at the checkout and with a
curated environment. Integration checks also receive `AF_CHECK_REVISION`.
A check must leave the checked files and Git index intact. Approve only programs
that can safely check candidate data. The serial supervisor's provider
compatibility, permission, and network-policy rules remain in force.

From the trusted checkout, validate the configuration before authorizing a real
run. The two roots below are examples. They must be distinct, non-nested, and
outside existing checkouts and provider-writable temporary directories.

```sh
python3 scripts/agent-framework/run-parallel-session.py \
  --config /absolute/path/to/approved-parallel-run.json \
  --runs-dir ~/.agent-framework/parallel-runs \
  --worktrees-dir ~/.agent-framework/parallel-worktrees \
  --validate-only
```

Remove `--validate-only` to start the approved real managed run. The defaults
for both roots are shown above. To choose another checkout location, pass
`--worktrees-dir` explicitly. Managed provider invocations can use account quota.

## Stop, inspect, and recover

Create `<runs-dir>/<run_id>/STOP` or send SIGINT/SIGTERM to the coordinator to
request a stop. The coordinator signals active managed supervisors and records
whether they confirmed exit. Inspect any child marked as needing attention
before acting on its worktree. A crash or unconfirmed shutdown can leave a
provider process running. The report includes the last recorded group ID when
available. Verify the live PID, command, start time and group membership before
signaling a process. A stopped or interrupted run keeps its worktrees and evidence.
A new approved session needs a new run ID.

Open `<runs-dir>/<run_id>/parallel-report.md` and `parallel-state.json` for the
outcome, input allocation, status, checked revisions and paths to raw evidence.
The trusted inputs are saved in `approved-config.json` and
`child-configs/<task-id>.json`. A child's managed run state, handover, morning
report and check logs are under `children/<task-id>/`. The process output is in
`child-logs/<task-id>.log`, and combined check logs are in `integration-logs/`.

The isolated integration checkout is at
`<worktrees-dir>/<run_id>/integration/`. Successful child changes are staged
there, and each accepted wave records the Git tree, its snapshot and a
digest-bound `accepted-wave-N.patch` file. `accepted.patch` is a convenience copy
of the most recently accepted patch. If a later wave fails after staging, use
the patch recorded in `parallel-state.json` to inspect the last accepted wave.
Each child's worktree remains at `<worktrees-dir>/<run_id>/tasks/<task-id>/`.

A successful run ends in `ready-for-human-review`. Inspect the patch, accepted
tree and gate logs before applying any changes through the project's normal
review process. The primary checkout and branch are left intact.
