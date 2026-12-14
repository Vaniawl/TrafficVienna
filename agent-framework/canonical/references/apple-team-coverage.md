# Apple team coverage and ownership

The starter supplies 28 role contracts and 41 skill definitions. All roles are discoverable.
The [delegation policy](../policies/delegation-policy.md#required-implementation-and-review-split)
determines when the coordinator assigns a separate writer and reviewer.
Fifteen shared methods plus the project-selected native methods form the installed base.
The eight new domain skills remain optional; availability does not add an app capability.

| Responsibility | Role contract | Relevant methods | Evidence/result |
| --- | --- | --- | --- |
| Coordination | orchestrator | apple-team | Bounded outcome, applicable gates, integrated evidence |
| Product priorities | product-manager | product-discovery | User value, acceptance criteria, owner decisions |
| Cross-project priorities | portfolio-manager | Local portfolio inventory | Revision-specific status, evidence gaps and read-only recommendations |
| Architecture | software-architect | architecture-review, ios-development | Approved structure/compatibility and ADR |
| Native implementation | implementation-engineer | ios-development, feature-slice; applicable domain method | Owned feature and failure-path checks |
| Independent correctness | code-reviewer | ios-development; changed domain method | Revision-specific prioritized findings |
| Test engineering and Visual QA | qa-test-engineer | ios-testing | Unit/UI/performance/failure evidence and comparison against a human-approved visual reference |
| Security/privacy | security-privacy-reviewer | security-review, ios-quality | Actual flows, controls and declaration impact |
| Build/signing/CI | devops-release-engineer | apple-signing-distribution, release-readiness | Reproducible archive/export/symbol evidence |
| Persistence/sync | data-database-engineer | apple-data-sync | Supported migration, compatibility and recovery |
| External boundaries | integration-architect | architecture-review, apple-platform-capabilities, storekit-monetization | Current sourced API/Apple-service contract |
| Integration staging | integration-engineer | [Parallel managed sessions](../workflows/autonomous-session/parallel/README.md) when applicable | Isolated reviewed candidate, combined checks or conflict evidence |
| Product UX | ui-ux-designer | apple-experience-design, product-copy | Native flow, states, prototype/handoff |
| Accessibility | accessibility-reviewer | ui-ux-review, ios-quality | Tested common tasks/assistive technology |
| Performance/reliability | performance-reliability-engineer | ios-observability, resource-safety | Equivalent before/after and field-data limits |
| Developer/operating docs | technical-writer | Relevant source/domain method | DocC, onboarding and usable runbooks |
| Technical research | deep-researcher | Primary-source registry | Dated, version-applicable findings |
| Market opportunity | market-opportunity-researcher | market-validation | Segment/geography evidence and limitations |
| Simulated journeys | end-user-simulator | Relevant persona | Explicit hypotheses, never empirical users |
| Claim falsification | skeptical-reviewer | Evidence policy | CONFIRMED/REFUTED/UNVERIFIABLE with severity |
| Stuck-task diagnosis | rubber-duck | debug-systematically when useful | Diagnostic questions and next discriminating check |
| Positioning/ASO/launch | product-marketing-strategist | product-positioning, app-store-marketing | Truthful local brief and experiment proposal |
| Growth/revenue analysis | growth-analyst | product-measurement | Reproducible real-data analysis; read-only |
| Real user evidence | user-researcher | user-research | Sanitized observation-linked synthesis; read-only |
| Languages/regions | localization-specialist | app-localization, product-copy | Owned catalogs/assets, plurals/RTL evidence |
| Store release coordination | app-store-release-manager | release-readiness, app-store-marketing | Candidate dossier, review/rollout gates |
| Customer support | customer-support-specialist | product-copy, ios-observability | Assigned docs/drafts, repro and escalation |
| Brand/marketing creative | brand-creative-designer | marketing-creative-production | Assigned source assets and truthful exports |

## Select optional methods

The coordinator uses [Apple capability routes](apple-capability-routes.md) to select and read
methods on demand. Use the canonical entrypoint when a method is distributed with the
framework but absent from provider discovery. For persistent provider discovery of a
particular method, add only the needed IDs to `project.yaml` → `agent_framework.skills` and
render. A route alone guarantees neither a ready-to-install recipe nor external tools.
Preserve existing selections and local provider/model overrides.

Native macOS remains conditional on project platforms and its existing methods. Use framework
capability references to route media/location/Bluetooth/HealthKit/HomeKit/CarPlay/AR/ML needs;
verify actual hardware/OS/entitlements. Server or specialist compliance work needs separately
scoped expertise and is not represented as automatically verified by an iOS agent.

Framework maintenance belongs to the template maintainer/coordinator: canonical contracts,
renderer/adapters, source registry, evals and migration fixtures. No sixth product role is
installed merely for maintaining the starter.

## Complete outcomes

Five focused workflows cover feature delivery, App Store delivery, data/commerce changes,
incidents and growth experiments. Use the existing broader lifecycle only when appropriate.
Role lists are responsibility maps. QA does not repeat deterministic checks just to fill a
stage; reviewers do not write fixes; DevOps does not own marketing strategy; store release
coordination does not grant permission to publish. Independent review covers new features
under the required split and changes that meet a mandatory review condition.

Portfolio reports inform owner decisions across projects. Isolated integration uses the approved,
reviewed changes and returns any conflicts to the coordinator. Visual QA collects comparable
captures and reports differences against a reference a human explicitly approved.

Initialize a fresh checklist from `agent-framework/templates/release-checklist.md`. Keep
historical evidence labelled with its version. Production CloudKit schema and installed App
Store binaries need supported forward recovery, not a claimed universal reverse migration.

Sources: [primary-source registry](apple-source-registry.md).
Behavioral scenarios and their execution status live under `agent-framework/evals/`;
structural generation is distinct from actual model/runtime evidence.
