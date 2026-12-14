---
id: autonomous-session
title: Autonomous Long-Run Session
description: Supervisor-driven multi-hour agent run with checkpoints, restarts, budget and deadline enforcement, and a morning report of agent claims and review requirements.
roles: [orchestrator, implementation-engineer, qa-test-engineer, code-reviewer]
entry_criteria: Approved backlog exists; run config written and human-reviewed; isolated worktree available; budget and duration explicitly chosen by the user.
exit_criteria: Morning report written; run-state.json validates; worktree identified by its final revision and diff fingerprint; no unapproved scope implemented.
---

# Autonomous Long-Run Session

Long autonomy is NOT solved with a larger prompt. It is solved by an external
**supervisor process** (`scripts/agent-framework/run-autonomous-session.py`) that owns
time, budget, state, and restarts, and by small per-phase prompts to fresh provider
sessions that inherit context through compact handovers.

For independent tasks in isolated worktrees, see the [parallel workflow](parallel/README.md).
The serial runner remains the default. A dependency graph alone does not enable concurrency.
For approved architecture excerpts, observations, check digests and usage by task,
see [serial reviewer evidence](review-evidence.md).

## Configuration (all user-selected, schema-enforced)

`agent-framework/schemas/autonomous-run.schema.json` requires: objective, provider
(claude|codex|kimi|opencode), model, duration_hours (absolute start/deadline derived),
min_useful_work_minutes, scope_boundary, definition_of_done, approved_backlog,
budget, network_policy, command_policy, max_restarts, heartbeat_seconds,
checkpoint_interval_minutes, worktree (isolated Git worktree; created via
`scripts/create-worktree.sh`). Optional fields include kill_switch_file and dry_run.

Set `supervision` to opt in to managed execution. Each task declares exact
`owned_files`, a nonempty `checks` list, and optional `depends_on` task IDs.
The supervisor validates the dependency graph before launching providers and selects
the first eligible task in the approved list. IDs must be unique, dependencies must
exist, and ownership cannot overlap. Approval of a required-review dependency
unlocks its dependents. A failed dependency cannot unlock subsequent work.
The run's approved model is used for discovery and planning. A task may override
its implementation model. Codex tasks may also specify `reasoning_effort`.
The optional `supervision.review` sets the independent Codex model, reasoning effort
and maximum correction attempts. See [the working example](example/README.md).

Budget semantics (honest): `max_cost_usd`/`max_total_tokens` are SOFT thresholds —
they are checked before every provider call and can be exceeded by at most one
in-flight call. The HARD caps are `max_provider_calls` (persisted in run state) and
the per-call timeout, which is bounded by the remaining time to the deadline.
Managed runs require a call cap, including review and correction. A cost cap
requires Claude for every call, since the Codex reviewer reports tokens only.
When a managed run has a usage cap, a call with unknown usage for that cap prevents
another invocation. The ledger records a null for unavailable cost or tokens.

## State machine

```
INITIALIZE -> DISCOVER -> PLAN
   -> IMPLEMENT -> APPROVED_CHECKS -> INDEPENDENT_REVIEW -> UPDATE_STATE -> SELECT_NEXT_TASK
        -> CONTINUE_OR_HANDOVER  (loops back to IMPLEMENT while work + time remain)
-> FINAL_REPORT
```

An accepted review continues to the next task. A rejected review can loop through
CORRECT, APPROVED_CHECKS and a fresh review while the approved limits permit.

Persistent artifacts per run (in `agent-framework/runs/<run-id>/`, gitignored):
`run-state.json` (schema-validated, atomically rewritten at every transition),
`exec-plan.md`, `handover-<n>.md`, `morning-report.md`, `logs/` (every prompt and raw
provider output), heartbeat timestamps inside run-state.

## Session rotation and resume

- Each provider call goes through `scripts/agent-framework/provider-<p>.sh`, which
  normalizes output to `{session_ref, text, cost_usd, tokens, exit_kind}`.
- Within one session, consecutive phase calls continue the provider conversation via
  the provider's native session-resume (`claude --resume`, `codex exec resume` with a
  `-c sandbox_mode=...` override, `kimi --session`, `opencode --session`).
- On `context-exhausted`, `crashed`, or `timeout`: the supervisor writes a compact
  handover (handover contract format), increments `restarts_used`, and opens a FRESH
  provider session whose first prompt embeds the handover content verbatim
  (recovery model `handover-injection`, recorded per session in run-state). Restarted
  sessions treat handover claims as `REPORTED, NOT INDEPENDENTLY VERIFIED`.
- The supervisor re-invokes a provider whenever a session ends before the deadline
  and meaningful approved work remains (`min_useful_work_minutes` guard).
- Restarts stop at `max_restarts` → stop_reason `max-restarts`.

## Stopping rules

Kill-switch file, deadline, and SIGTERM/SIGINT are enforced IN-FLIGHT: provider calls
run in their own process group, the supervisor polls the guards while the call runs,
and on trigger the whole group receives SIGTERM then SIGKILL after a grace period.
Budget (cost/tokens/calls) is checked before every provider call. A phase whose
output carries no `PHASE_RESULT` marker fails closed (one retry, then blocked /
`provider-output-invalid`). Stop reasons recorded in run-state: `deadline | budget |
backlog-exhausted | kill-switch | max-restarts | blocked-all-tasks | blocked-tasks |
awaiting-independent-review | scope-violation | budget-usage-unavailable | signal |
min-work-window | provider-output-invalid | crashed`.

Recovery uses the original configuration, execution mode and worktree. `--resume <run-id>`
checks the configuration digest, commit, staged changes and changed working files.
Matching uncommitted work from a completed phase can continue. If a crash interrupted edits,
stop any surviving provider process, then inspect the commit, staged changes and unignored
untracked and modified files. Supply the displayed
`--accept-worktree-snapshot HEAD:DIGEST` only after reviewing that exact snapshot.
Older checkpoints without these bindings remain available as handovers for a new run.
After a kill-switch stop, remove the switch before explicitly resuming the run.
An interrupted task starts again with its previous evidence cleared. The run lock
serializes checkpoint recovery. A pending independent review ends the run.

## Approved work and review

Managed author discovery and planning run read-only. The supervisor compares the
branch, HEAD, index contents, working files including ignored files, and directory
permissions and identity including the worktree root before and after each managed
operation. Writing phases may alter their exact owned files and create or remove
directories needed by those file additions or deletions. Unapproved edits stop the
run and stay in the worktree for inspection.
Changed files cannot be group-writable or world-writable or carry special mode
bits. The independent review records actual permissions before and after the task.
Keep this worktree dedicated to the run. The ownership scan is a persistent-change
check at phase boundaries. It relies on provider isolation and cannot detect
transient changes, escaped processes, or activity outside the worktree. Managed
runs use Claude or Codex. Ordinary branch history, staging, symbolic-link creation
and cross-task file ownership are outside the managed execution contract.

Credential paths covered by the [security policy](../../policies/security-policy.md)
cannot be owned by a managed task. The supervisor tracks their filesystem metadata
for scope enforcement and rejects them before loading any working or Git blob
content for a review.

Every managed task runs its configured checks with direct argv and an absolute,
SHA-256-pinned executable outside the candidate worktree. The checker runs with
private scratch space, a minimal environment, no shell interpolation by the
supervisor, no provider credentials, and the candidate root in `AF_CHECK_WORKTREE`.
Keep the checker self-contained so the runner can execute a private copy of its
verified bytes. Approve the executable, arguments, interpreter, and transitive dependencies.
The checker runs with the operator's privileges. It must treat candidate files as
untrusted input. Use a separately isolated runner for any check that executes
candidate code. Approve raw outputs with care because they are logged. A check
that fails or cannot be executed blocks the task. Unchecked work cannot satisfy
its dependencies. If that task already changed the candidate, the supervisor ends
the run to keep those changes from affecting later tasks.

Required review is the default. Classify a task as `independent_review: routine`
only when the owner checks it against the delegation risk matrix. The author can
escalate review with a separate `REVIEW_REQUIRED` marker. In a managed run the
routine completion status is `done-checked`.

With approved `supervision.review`, required review starts a fresh, ephemeral,
read-only Codex session in a private non-repository working directory. The reviewer
starts without user config or exec rules. Shell, web search, apps, plugins and
configured MCP tools are disabled for review. The reviewer gets
the approved task, check outcomes and a supervisor-produced diff with context for
the owned text files. Provider candidate instructions and author claims are not
loaded as reviewer context. Candidate diff content is untrusted data. Review is
model judgment and remains subject to the installed CLI's sandbox and host policy.
Large, binary and non-UTF-8 diffs require human review. Review validates the exact
reported snapshot before and after the call. A positive verdict is recorded as
`done-verified` only when the same snapshot passed the approved checks. A usable
rejection is sent to a fresh scoped author session with its findings. A correction
must change the revision, pass the approved checks, and receive a separate review.
Any unavailable, malformed, or exhausted review stays `awaiting-independent-review`
and stops progress. A managed run exits successfully only when all tasks complete.

Without `supervision`, the legacy sequence retains IMPLEMENT, VERIFY, and author
self-review in order, followed by external independent review when required.
Legacy routines with reported command and result lines are marked `done-reported`.
Legacy routines missing that evidence are blocked. A required-review legacy run
ends with exit code 1 and status `awaiting-independent-review`. Use
`--config RUN.json --print-worktree-snapshot` before and after an external review
to match the recorded revision. After review, remaining approved work can proceed
in a new approved run.

## Blockers and recovery

Sessions signal `BLOCKER: needs-decision|needs-access|needs-approval|budget-exhausted: <why>`.
A blocked task records its blocker and skips dependents when task selection resumes.
If all tasks are blocked or skipped the stop reason is `blocked-all-tasks`. A mix
with completed tasks ends with `blocked-tasks`. Both exit with code 1.
Managed recovery requires the exact recorded worktree and a closed process ledger.
A scope violation or an uncertain launch/exit is a handover for human inspection
and a new approved run. Legacy checkpoints retain the documented inspected-snapshot
acknowledgment behavior. A pending review ends the run even on resume.

## Evidence

The supervisor persists provider evidence lines as claims. Its approved check records
include literal argv, result, execution log and candidate revision. Independent review
records identify the candidate revision and provider call. The run-state invocation
ledger carries the configured model and effort, provider, task, session, exit and usage
for each call. Checkpoint handovers carry progress and the decisions needed to continue;
run state and logs are the authoritative record. A dry run simulates provider outputs
and records approved checks as simulated without executing them.

## Morning report

`morning-report.md`: objective, window, stop reason, sessions/restarts, budget spent,
per-task status with evidence lines, and the human follow-up list.

## Safety

- Isolated worktree only; never the user's primary checkout. The supervisor VERIFIES
  this for real runs: `worktree.path` is required, must be a linked worktree listed by
  `git worktree list`, on the declared branch, and clean for a new run — otherwise the run is
  REFUSED. An attended pilot run is required before the first unattended run of any
  provider (see the capability matrix unknowns).
- Network and command policy are declared in config and passed to shims; enforcement
  uses provider-native sandboxes/permissions (capability matrix documents gaps).
- Keep the run directory outside the provider worktree. New and resumed real runs resolve
  symlinked parents and reject overlap before accessing checkpoints or invoking the CLI.
  Managed control directories must also stay outside provider-writable temporary paths.
- Before a real Codex run, the shim checks the installed version and parses both initial
  and resumed command arguments using local CLI help. Team preflight exposes the same check.
- A nonempty `command_policy.denied_patterns` is rejected because the shims cannot enforce it.
- No force-push, no merges, no releases, no provider login from inside a run.
- Dry-run mode (`--dry-run`) exercises the entire loop with canned shim responses —
  required before the first real run of any new configuration. Do not start
  multi-hour real runs without explicit human approval of the run config.
