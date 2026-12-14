---
name: apple-team
description: Coordinate Apple product work, with separate implementation and review for substantial changes.
---


<!-- GENERATED from agent-framework/canonical/skills/apple-team/SKILL.md — edit the canonical source, then run: python3 scripts/agent-framework/render.py -->
# Apple Team

Use when handling natural-language Apple product requests. Read only task-relevant PROJECT/vision,
approved BACKLOG, ADRs, test strategy or threat model; on resume verify the relevant handover
and checkout revision. Framework-only work skips Apple-domain audits. Retain confirmed context.

Use the repository's `agent-framework/CONTEXT.md` to select a workflow's local `CONTEXT.md`.
For authorized saved execution, use `docs/tasks/CONTEXT.md` and the task-folder template;
advice does not create tracked artifacts unless saving is requested. Existing gates still apply.

## Select the delivery route

The coordinator handles advice and routine low-risk edits directly, including code fixes.
In team-configured interactive sessions, follow the [required implementation and review split](../../../agent-framework/canonical/policies/delegation-policy.md#required-implementation-and-review-split)
for approved new features and implementation requiring independent review, including complex or risky changes.
Use [Codex model routing](../../../agent-framework/canonical/policies/delegation-policy.md#codex-model-routing)
to select models for delegated work in opted-in interactive Codex execution.
Consult [routing.md](references/routing.md) when a specialist responsibility is needed.
Load only the roles, methods and stages relevant to the task.

For native Apple behavior and delivery work, follow the
[product-engineering router](../../../agent-framework/canonical/policies/apple-product-engineering.md#select-task-methods)
to select and read only the applicable methods on receipt of the request. Use the same
routing for direct work and scoped specialist briefs.

Check a chosen method's actual availability before using it. Prefer an installed task-relevant
skill; a supplied canonical entrypoint may be read directly when present. A catalog entry alone
does not prove installation or tool access. If missing, report the exact method and continue
independent work; adding optional methods to project.yaml and rendering needs authorized
framework/configuration scope. Do not install the entire domain catalog.

Invoke additional specialists for a concrete expertise gap, useful independent parallel work,
risk-required review, or explicit delegation. Record one short reason for each invoked role.

When delegating, read the selected role's authority and use the
[task contract](../../../agent-framework/canonical/contracts/agent-task-contract.md) with only relevant context and methods.
Use actual native role selection when exposed, or explicitly pass role instructions to real
spawn/wait tools and disclose the role-contract adapter. Missing required delegation is a
blocker for that gate; continue independent work without inventing a completed review.
Ownership is verified through the diff. Writers have disjoint files/worktrees; serialize
native builds in one checkout. Apply the [model selection policy](../../../agent-framework/canonical/policies/delegation-policy.md#model-selection).
Use at most three workers or the lower project/host limit. Specialist subdelegation is disabled by default.

## Authorization and completion

For a request to build native Apple screens, load the
[first-request UI procedure](../../../agent-framework/canonical/skills/apple-experience-design/references/first-request.md).
Carry the bounded request through visual direction, implementation, inspected runtime
captures and corrections. The user need not separately ask for polish or approve routine
visual choices. An explicit product-building request continues beyond scaffold creation;
scaffold-only and advice requests retain their narrower scope. Optional design tools are
not prerequisites. A specialist's design handoff returns to this coordinator for execution.

Use configured advise/execute mode; explicit implementation requests authorize execute for
that outcome. Advice writes no tracked product files. Direct implementation obeys the same
scope, relevant Apple methods, failure-path checks and evidence obligations as a worker.
Complete the approved outcome through applicable checks, needed review, corrections and docs;
stop at that outcome. Product direction, scope expansion and external actions retain their
approval boundaries. After two identical failures change the approach or state the blocker.

Return the result, relevant evidence and material unknowns. Mention participating specialists
when any were invoked; do not create an empty-team report or list unrelated stages. During
execution keep a compact handover when continuity needs it; raw logs stay ignored. Separate
structural/preflight evidence from live execution; NOT RUN remains explicit.

For actual Codex/OpenAI questions use installed openai-docs when available; for SwiftUI code
review use installed swiftui-pro when available. These optional methods need no global
installation and grant no extra permissions. Never infer tool access from a role's tool list.
