# Delegation Policy

Canonical source: `agent-framework/canonical/policies/delegation-policy.md`.

## When to delegate

The coordinator handles advice and routine low-risk edits directly, including code fixes.
Invoke a specialist for a concrete expertise gap, useful independent parallel work, required
independent review or an explicit delegation request. Pass only the context needed for that
responsibility.

### Required implementation and review split

In interactive execute mode with `agent_framework.team` configured in `project.yaml`, the
coordinator must delegate approved new features and implementation that requires independent
review below. Judge the change by its consequences, including changes to framework routing.

1. Define the outcome, acceptance criteria and owned files. Assign implementation and focused
   checks to an appropriate writer using the task contract.
2. After the writer returns, give a separate reviewer the actual diff, revision, criteria
   and test evidence. Choose the reviewer using the matrix below.
3. Send findings to the writer and have the reviewer check the corrected revision. Verify the
   evidence and resolve the required gates before closing the task.

If a required writer or reviewer is unavailable, continue independent preparation and
checks, keep the gate open and report the precise blocker. This split applies to the interactive
coordinator in team-configured projects. The supervisor and projects without team settings
retain their existing execution routes and independent-review obligations. A self-check by
the author never satisfies independent review.

For projects with team configuration use the smaller of three workers, max_parallel_workers,
and host capacity, plus the coordinator. This is a ceiling, never a target. Missing settings
preserve legacy provider concurrency behavior. Do not delegate materially ambiguous scope or
work that merely repeats the main agent's investigation.

## Applicable independent review

Significant changes, including complex or risky changes, require independent review in every
execution route. Complex changes include substantial cross-module changes and fixes with
significant unresolved technical questions. The matrix identifies the reviewer for common
consequences. Use `code-reviewer` when required review has no more specific responsibility.

| Changed consequence | Required independent responsibility | Evidence |
| --- | --- | --- |
| Authorization, sensitive data, permissions, secrets or external trust | security-privacy-reviewer | Changed flows and abuse/failure cases |
| Persistence/migration, commerce entitlement, concurrency or public contract | code-reviewer; domain expertise when needed | Compatibility, recovery, cancellation or transaction evidence |
| New/complex interaction, custom controls, focus/semantics or assistive-technology behavior | accessibility-reviewer; design critique when needed | Affected common tasks, runtime/settings evidence |
| Framework routing, authority, provider permissions or installer behavior | code-reviewer | Actual framework diff, generated artifacts and regression checks |
| Routine low-risk code, copy, style or mechanical edit | No automatic specialist | Focused behavior, layout/localization/accessibility checks as applicable |

This matrix routes responsibility, not automatic fan-out. One independent reviewer may cover
multiple consequences only with the relevant methods and concrete evidence. Determine risk
from actual changed behavior: a tiny authorization edit remains risky; source inspection is
not runtime accessibility proof. Release approval remains human regardless of review outcome.

## Task definition

Every delegated task MUST be expressed using the agent task contract (`agent-framework/canonical/contracts/agent-task-contract.md`): objective, context, owned files/component, prohibited files, expected output, acceptance criteria, validation commands, stopping condition. A delegation without owned files and a stopping condition is invalid.

## Ownership and isolation

- Parallel writers must own non-overlapping file sets, or work in separate Git worktrees (`scripts/create-worktree.sh`).
- Read-only roles (reviewers, researchers, personas, rubber-duck) never edit files. If a read-only role concludes an edit is needed, it reports the finding; the coordinator handles an authorized fix directly or assigns it to a needed writer; the read-only reviewer never edits.
- `write_ownership: reports-only` permits only the report/coordination artifact named in `expected_output`, when execute mode authorizes saving and the role explicitly permits writing. `read_only: true` forbids all repository writes; return the report in conversation; authorized saving may be handled directly by the coordinator or a needed technical-writer. Role prohibitions take precedence over this ownership label.
- No unbounded recursive delegation: a subagent may delegate only when its task contract explicitly permits it.
- Avoid duplicate whole-repository investigations; scope each investigator to a distinct area or question.

## Role selection

- Use the role catalog (`agent-framework/catalogs/role-catalog.yaml`). Select only roles the current task needs; most tasks need one or two.
- A persistent role is justified only by: different tool permissions, different decision role, isolated context, different output contract, or different review responsibility. Technology expertise is a skill, not a role.
- Load only domain skills relevant to the task's technology. Do not preload the whole domain catalogue.

## Model selection

Inherit the user's model and reasoning settings by default. Preserve their session selection
and explicit overrides. `model_class` and `fallback_model_class` are descriptive legacy metadata.

### Codex model routing

Apply this route in interactive Codex execute mode when `agent_framework.team.codex_model_routing`
is `true` in the current checkout's `project.yaml`. The coordinator keeps its session model.
GPT-6.2 Sol at `high` is the recommended coordinator, with `xhigh` for complex diagnosis.
An absent or false option keeps the standard delegation route. Other providers and supervised
autonomous sessions follow their existing model settings and delegation rules.

Apply the implementation and review split above before selecting a worker model. The
coordinator handles advice and routine low-risk edits directly, including code fixes, with
this option enabled. Delegate approved new features and implementation that requires independent
review, including complex or risky changes, to a writer and then a separate reviewer. Resolve
material scope ambiguity before assigning work.

| Assignment | Explicit spawn model | Reasoning effort |
| --- | --- | --- |
| Bounded delegated implementation with clear ownership and focused checks | `gpt-6.1-terra` | `high` |
| Complex implementation or a change covered by the independent-review risk matrix | `gpt-6.2-sol` | `high` |
| Separate reviewer when the existing gates require one | `gpt-6.2-sol` | `medium`, or `high` for risky changes |

Select model and effort at spawn using the host's supported controls. Keep project role
profiles unpinned. If explicit model settings require a fresh child without inherited context,
include the full scoped task contract and relevant evidence in the handoff. Report limitations
when the host cannot set or verify the requested worker model. Work can continue using the
configured model. Report an open gate if a required writer or reviewer is unavailable.

Give Terra the scoped files, acceptance criteria and validation commands. Wait for its result
and check the actual diff and validation evidence. Give it one scoped correction when the
result fails a check. If it still fails, makes no progress or exceeds its ownership, stop the
attempt and hand off the original scope, attempted diff and failing evidence to a fresh Sol
writer. Keep unverified or unauthorized changes out of the integrated result. Apply the usual
independent review to the final tested revision. Distinguish requested and observed model and
effort when reporting runtime evidence.

## Severity ladder

Every reviewer role's findings are rated on one canonical severity ladder: **Blocking** (must be fixed before the change proceeds) / **Important** (should be fixed; does not by itself block) / **Optional** (worth doing, no urgency). Reviewer role outputs reference these three terms verbatim. This ladder rates severity only; skeptical-reviewer additionally uses CONFIRMED / REFUTED / UNVERIFIABLE as claim verdicts, which are orthogonal to severity.

## Integration

- Integrate frequently; no long-lived divergent agent branches.
- The orchestrator reviews every subagent result against the task's acceptance criteria before integrating. A subagent's own claim of success is not sufficient (see evidence policy).

## Revision and evidence

Ownership is a task contract plus inspection of the actual diff; it is not a filesystem sandbox
unless the provider enforces one. Serialize builds/native tests in a checkout or use distinct
scratch directories. Review tasks receive requirements, acceptance criteria, diff, tested revision
and raw evidence; implementer conclusions are hypotheses. Findings return to the assigned writer.
Review again at the corrected revision. Resolve Blocking findings; fix Important findings or record
an explicit rationale and residual-risk decision. Architect resolves structural conflicts; PM
routes changes to approved product outcomes to the owner. Do not repeat entire repository audits
when scoped context is sufficient.
