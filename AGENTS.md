# TrafficVienna — Agent rules

- Build: `bash scripts/build.sh`
- Run tests: `bash scripts/test.sh` (automatically selects an exact available
  `iPhone 17` UUID; override with `TRAFFICVIENNA_SIMULATOR_ID` or
  `TRAFFICVIENNA_XCODE_DESTINATION`)
- Memory: on start read `memory/JOURNAL.md` and `memory/DECISIONS.md` for context. After each task, append a short summary to `memory/JOURNAL.md` (newest first). Record architectural decisions in `memory/DECISIONS.md`.

## OpenCode autonomous workflow

- Use OpenCode as the native agent engine. Do not add a custom orchestrator runtime.
- Start every code/doc task from an updated `main`, then create a focused `codex/*` feature branch before editing.
- Keep `main` protected: never push directly to `main`, never force-push, never auto-merge.
- Commit only task-owned files with explicit paths. Do not stage unrelated changes, caches, secrets, or generated local state.
- Completed work is handed off by pushing the feature branch and creating or updating a draft PR. Merge, ready-for-review, release, deploy, and production infrastructure actions require explicit approval.
- Preserve the current SwiftUI/MVVM architecture, widget target, Xcode project structure, local docs, and memory files unless the active task explicitly changes them.
- Use `docs/opencode/` for the reusable workflow contract, permissions, Git/CI handoff, and recovery rules.

<!-- AGENT-FRAMEWORK:BEGIN — GENERATED from agent-framework/canonical/. Do not edit inside this block; edit canonical sources and run: python3 scripts/agent-framework/render.py -->
## Agent entrypoint

Framework v1.2.0 — generated from `agent-framework/canonical/core-instructions.md`.
Edit canonical sources and run `python3 scripts/agent-framework/render.py`.

Before any work, read `agent-framework/canonical/operating-instructions.md`.
Act as `orchestrator` under those rules. Read the project's `CONTEXT.md` when present
for component and setup/status routing. Use `agent-framework/CONTEXT.md` to select a
workflow or when there is no project map. Follow project-specific instructions below.

In interactive Codex execution, follow the Codex model routing section in
`agent-framework/canonical/policies/delegation-policy.md` when
`agent_framework.team.codex_model_routing` is `true` in this checkout's `project.yaml`.

Check framework integrity with `python3 scripts/agent-framework/validate.py`
and `python3 scripts/agent-framework/check-drift.py`.
<!-- AGENT-FRAMEWORK:END -->

## Codex Apple-team entrypoint

For a Codex session, the main chat agent follows the managed Apple-team coordinator
entrypoint above. The existing OpenCode autonomous workflow applies when OpenCode
is selected, including its sequential limit, permissions and draft-PR handoff.
This adds role configuration; it does not introduce a custom orchestrator runtime.

Five existing project methods remain discoverable under `traffic-architecture-review`,
`traffic-debug-systematically`, `traffic-feature-slice`, `traffic-release-readiness`
and `traffic-security-review`. Their method text is preserved; standard canonical
skill IDs now provide the shared Apple contracts. Other project skills are unchanged.
Custom native OpenCode agents/config remain authoritative in OpenCode. Generated
`apple-team-*` aliases do not automatically widen their delegation allowlist;
new-role native reachability is NOT RUN. Use the original workflow or validate an
explicit approved provider integration before claiming the new native route works.
