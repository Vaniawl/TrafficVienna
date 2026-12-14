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
