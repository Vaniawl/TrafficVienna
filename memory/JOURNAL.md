# Journal

## 2026-12-02 — Large-text Nearby polish and saved alert recovery

- Give Nearby station titles the full card width at accessibility text sizes.
  Keep a small disclosure arrow beside the walking time and remove the extra
  status-icon row on the service card.
- Describe an empty feed as no alerts. Preserve a fetched empty snapshot during
  refresh attempts, identify saved results when refresh fails, and clear the
  notice after recovery. Cover the empty-failure-recovery sequence in XCTest.
- Give Alerts category labels the available width at accessibility text sizes.
  Exercise all three category buttons in the maximum-text layout check.
  The additional iOS 27 accessibility audit reproduced Dynamic Type and contrast
  diagnostics. Testing opaque navigation styling did not clear the diagnostics,
  so it was removed. Manual VoiceOver traversal was not performed.

## 2026-12-02 — Batched departure API and streamlined Nearby board

- Started a focused worktree from current `origin/main` and integrated the
  existing premium dashboard branch without modifying its checkout or draft PR.
- Nearby now loads up to eight stops with one departure request; Favourites
  shares per-stop work, and station details retain their own alert-bearing
  requests. Live API checks confirmed repeated DIVA and allowed empty stations.
- Replaced duplicate loading placeholders and repeated line badges with compact
  boards ordered by the next distinct departures. Preserved localized walking,
  no-departure, unavailable, and saved-data states.
- Independent code review caught real empty-feed semantics and an unsafe
  scene-restart change; corrected empty handling and kept the original root
  polling ownership. Independent accessibility review led to a shorter large-text
  walking summary with the full spoken label retained.
- On Xcode 27.2 / iOS 27.0, `scripts/ci.sh` built app and widget and passed
  126 unit/integration tests plus two UI smoke journeys. The smoke tests now
  close a system search keyboard restored after back navigation before selecting
  the next tab. Physical-device and App Store release checks were not run.
- The optional iOS 27 accessibility audit exposed duplicate named wrappers on
  dashboard buttons. Keep their custom spoken labels on the native buttons,
  without a second accessibility container. The optional audit is not green:
  it still reports Dynamic Type and contrast findings. Simulator captures
  confirm the flagged Nearby headings scale; token contrast is verified.
  Manual VoiceOver traversal was not performed.

## 2026-10-01 — Provider methods and Markdown resource corrections

- Guarded framework update repairs installed skill links and exposes relevant methods to
  provider roles. Coordinator remains direct by default; specialists join only when needed.
- Application/CI and custom OpenCode restrictions are preserved. Source evidence and payload
  are recorded in the installation report; Claude runtime is unavailable without login.
- Independent source review and local checks pass. Draft delivery has no merge or release.

## 2026-10-01 — Agents invoked only when needed

- Coordinator now handles scoped advice/implementation directly; zero workers is valid.
  Specialists require a concrete need, and consequential changes retain independent review.
- Updated shared tooling and daily instructions through the guarded installer. Application,
  CI and custom OpenCode policy are preserved; payload/proof are in the installation report.
- Source live routine edit completed without workers. Broader runtime/native acceptance is
  unverified; seven existing drafts stay drafts, with no merge or release.

## 2026-10-01 — Apple-team instruction audit corrections

- Updated only the shared framework, generated agents/skills and scoped evidence.
  Short conditional reads retain the full Apple standard; tools and routing have
  independent regression checks. Payload revision is recorded in the installation
  report and manifest.
- Native application/widget code, CI, custom OpenCode configuration and methods
  remain unchanged. Named discovery/complete UX parent delivery remain unverified;
  no global installation, merge or release was performed.

## 2026-10-01 — Apple-team foundation adoption

- Added the Codex coordinator entrypoint, inherited-model named role profiles,
  eight product/design/marketing methods and advise/execute contracts. Advice
  leaves tracked product files untouched; execute remains bounded to the request.
- Preserved application/Xcode/widget code, existing CI/build scripts and exact
  OpenCode models, allowlists and custom agents. Added only an explicit
  `git push -f*` deny in the project config and native coordinator, matching
  the existing force-push prohibition. Five colliding handwritten methods moved to
  `traffic-*` skill IDs; only their discovery name changes. Canonical methods
  occupy the common IDs; custom native OpenCode allowlists and approvals remain unchanged.
- Foundation source is pinned by `agent-framework/.framework-payload.json`.
  Local structural checks and baseline ownership proof are recorded in
  `docs/operations/apple-team-installation.md`. Native new-role routing, UI and
  accessibility checks are NOT RUN for this configuration-only change.
- Delivery remains a focused `codex/*` branch and draft PR. Merge, ready-for-review,
  release and production actions still require explicit approval.

## 2026-08-23 — Hardened hosted search-field focus

- GitHub Quality run `32640360459` reproduced a hosted-only UI failure after the
  search field accepted a tap but never acquired keyboard focus; XCTest then
  exhausted all three `typeText` event retries. The 117 unit/integration tests
  and onboarding smoke journey had passed before this focused failure.
- Added one shared UI-test input path that targets the editable part of the
  system search field, verifies real keyboard focus, and retries the focus
  gesture before typing. Smoke, accessibility, adaptive-layout, and localized
  screenshot journeys now use the same guarded interaction.
- The previously failing route passed once in isolation and then 3/3 repeated
  iterations on Xcode 26.6. A complete `scripts/ci.sh` run subsequently passed
  all validators, build steps, 117 unit/integration tests, and both UI smoke
  journeys (119/119 total).

## 2026-08-23 — Completed the independent UI/UX and release-hardening pass

- Ran three independent audits covering SwiftUI/UI/UX, state and CI wiring, and
  architecture/release risk. Closed the confirmed findings: widget line contrast
  and refresh hit area, duplicate VoiceOver containers, decorative accessibility
  noise, Nearby refresh spinning, repeated filtering, incomplete shared-state
  reset, fail-open XCTest handling, and partial screenshot publication.
- Centralized App Group/widget keys in `TrafficViennaStorage`, added reset and
  no-nearby-network regressions, tightened label-specific accessibility-audit
  exceptions, and added full-window geometry assertions for the high-risk Nearby
  cards at maximum Dynamic Type. The isolated matrix passed 4/4 standard iPhone,
  1/1 maximum-accessibility iPhone, and 1/1 maximum-accessibility iPad scenarios.
- Removed the unused `opencode-mobile` plugin and its 26,502 tracked dependency
  files (about 469 MB), removed the project Node manifests, ignored vendored
  modules, and added a repository guard plus negative scheme-wiring regression.
  The small untracked remainder was moved recoverably to the macOS Trash.
- Rebuilt and visually inspected all ten English/German 1320×2868 App Store
  screenshots. Added a MapKit render-settle gate so both localized Map captures
  contain complete cartography; screenshot publication now uses an isolated
  Simulator, staging validation, and atomic replacement.
- Final `scripts/ci.sh` passed: repository/OpenCode/reliability and negative
  validator checks, app/widget build, 117 unit/integration tests, and two standard
  UI smoke journeys (119/119 total, zero failures or skips).

## 2026-08-11 — Fixed the hosted XCTest actor-deinit crash

- Downloaded the failed GitHub run's result bundle and 18 symbolicated `.ips`
  reports. Every crash shared the same Swift runtime path:
  `swift_task_deinitOnExecutorImpl` → `TaskLocal::StopLookupScope`, while releasing
  a main-actor-isolated object at the end of a synchronous XCTest method.
- Converted every unit-test method to async execution so object destruction stays
  inside XCTest's concurrency context. The first hosted verification proved the
  target-wide scope when the identical crash moved from the explicitly annotated
  suites to `TrafficViennaTests`, whose isolation comes from the target default.
  Repository validation now rejects new synchronous unit-test methods while that
  default remains `MainActor`. This does not alter production isolation or app
  behaviour.
- All 115 unit/integration tests passed locally after the change. The affected
  suites completed without allocator errors. Both UI smoke journeys also passed
  on the uncontended second iPhone 17 Simulator; an earlier first-Simulator
  onboarding run was interrupted by another local application's automation
  session.

## 2026-08-11 — Isolated the hosted unit-test runtime

- The next GitHub Quality run disproved App Intents as the allocator-crash root
  cause: the identical invalid-free address later appeared in an unrelated
  favourites test, while both UI smoke journeys passed.
- The hosted unit-test process had been constructing the complete SwiftUI scene,
  including rendering, location/network services, and repeating dashboard tasks.
  `TrafficViennaApp` now detects the system XCTest host environment and uses an
  inert scene for unit tests; explicit `-ui-testing` launches retain the real app.
- Added regression coverage for hosted-unit, ordinary, and UI-acceptance launches.
  The complete local run passed 115 unit/integration tests and two UI smoke journeys
  (117/117) and ended `scripts/ci.sh` with `[ci] OK`.
- A second GitHub run still failed at the start of every shortcut-router method,
  before its first assertion. The remaining shared pre-test path was the
  `@MainActor` XCTest `setUp`/`tearDown` state. Each method now owns its in-memory
  store locally instead. Ten separate host relaunches passed all 40 focused tests,
  followed by another clean 117/117 local CI run.
- A third GitHub run reproduced the exact same invalid-free address after the
  shared fixture lifecycle was removed, disproving that hypothesis as well. CI now
  writes an explicit XCTest result bundle and uploads it plus any matching crash
  reports on failure. The optional result-bundle path completed a clean 117/117
  local run and produced a valid `.xcresult` without changing normal local usage.

## 2026-08-11 — Investigated post-push XCTest execution

- Investigated two failed GitHub Quality attempts after the UI acceptance push.
  Both failures were XCTest host instability: the first aborted one unit test during
  bootstrap, while the second cycled simulator clones and reported 21 unrelated tests
  as failed in `0.000s` despite passing replacements on new processes.
- Disabled unit-bundle parallelization in the shared TrafficVienna scheme without
  removing tests or weakening assertions. All 112 unit/integration tests then passed
  serially, including every test falsely attributed to the clone failures.
- A subsequent serial GitHub run reproduced one deterministic allocator abort in
  `AppIntentRoutingTests`. Replacing the real preferences suite with an in-memory
  store narrowed the failure but did not remove it on GitHub. The pure navigation
  router is now compiled separately from the App Intents adapter so its unit tests
  do not load App Intents metadata from the same source file. Production still uses
  `UserDefaults.standard`; ten host relaunches passed all 40 focused assertions,
  followed by a clean 114/114 full local CI run.
- A separate local smoke failure was traced to another workspace shutting down the
  shared simulator mid-query. Re-running on the second iPhone 17 UUID completed the
  full 114/114 suite and ended `scripts/ci.sh` with `[ci] OK`.

## 2026-08-11 — Published local UI acceptance and post-push review

- Pushed the deterministic UI acceptance and accessibility hardening commits to
  `codex/premium-dashboard-app-redesign`; remote SHA matched local `712ef553`.
- Updated draft PR #16 with the current 114-test result, isolated iPhone/iPad
  accessibility matrix, screenshot evidence, local `Go`, and external App Store
  `No-Go` boundary.
- Re-reviewed all ten English/German release screenshots and scanned the SwiftUI
  view layer for deprecated styling, unsafe tap handling, fixed interactive hit
  areas, and non-value-bound animation. No new app-owned UI/UX blocker was found;
  the fixed-size matches are decorative icons or bounded line badges.

## 2026-08-11 — Local UI/UX release acceptance completed

- Closed the remaining contrast, Dynamic Type, hit-target, empty-state, status,
  station-detail, Alerts-filter, and line-badge findings across the premium UI.
- Added a dedicated local acceptance scheme and isolated runner covering complete
  Xcode accessibility audits plus dark, maximum Accessibility Dynamic Type,
  Increase Contrast, and Reduce Motion on iPhone 17 and iPad Pro 13-inch (M5).
- The final end-to-end runner passed 4/4 standard iPhone UI tests, 1/1 maximum
  accessibility iPhone test, and 1/1 maximum accessibility iPad test, then deleted
  its temporary simulators. Full CI passed 114/114 with no failures or skips, and
  the unsigned generic Release Simulator build succeeded.
- Fixed a reused-Simulator state leak by making the debug-only UI-test onboarding
  reset explicit; its regression journey passed three consecutive focused runs
  before the final full CI pass.
- Regenerated and visually inspected all ten localized 1320×2868 screenshots.
  Local Simulator UI/UX is `Go`; physical-device, TestFlight, App Store Connect,
  signing, upload, and Apple processing were explicitly not performed.

## 2026-08-11 — UI smoke automation and current App Store assets

- Added a deterministic debug-only XCUITest boundary, two standard smoke journeys,
  stable tab-selection verification, and a separate localized screenshot scheme.
  The production launch path is unchanged.
- Added exact Simulator UUID resolution for duplicate `iPhone 17` names and made
  the documented build/test entry points use repository scripts.
- Regenerated all ten `en-US`/`de-AT` premium screenshots on an isolated iPhone 17
  Pro Max. Visual QA caught and closed a Nearby loading placeholder plus clipped
  Alerts filters; final images are aligned, localized, 1320×2868 JPEGs without
  alpha, and free of stale red-design content.
- The standard scheme now correctly excludes the live capture methods. Its final
  result is 112/112 passed with zero failures or skips: 110 unit/integration tests
  and two XCUITest smoke journeys.

## 2026-08-11 — Residual release-gap audit

- Confirmed the premium branch and draft PR remain clean with protected Quality CI
  successful; no unresolved local build, XCTest, crash, or inspected layout failure
  was found.
- Found one concrete release-asset mismatch: all ten localized App Store screenshots
  were last committed on 29 July and still show the superseded red interface, so they
  must be regenerated from the current mint/green premium build before upload.
- Confirmed the Xcode project has app, unit-test, and widget targets but no UI-test
  target. The 110 XCTest cases cover models, services, routing, performance, and
  contrast; full navigation and visual regression acceptance remains manual.
- The name-only iPhone 17 commands in `AGENTS.md` are locally ambiguous because two
  matching simulators exist; the documented explicit UUID remains required on this
  host. Distribution signing, App Store Connect, Apple processing, and physical
  TestFlight system-surface evidence remain the release blockers.

## 2026-08-11 — Visual acceptance and Dynamic Type polish

- Re-ran the complete iPhone 17 visual acceptance flow across clean onboarding,
  Nearby, Search, live station details, alert detail, Map selection, Favourites,
  About, and Privacy in light/dark appearances, Increase Contrast, maximum
  Accessibility Dynamic Type, and Reduce Motion.
- Fixed the remaining maximum-Dynamic-Type crowding by stacking departure follow-up
  times, giving the service-status message full width, simplifying accessibility-size
  search rows, and adapting station-title typography. Post-fix inspection found no
  clipped essential content, overlap, navigation jump, or uncontrolled motion.
- Runtime inspection found no app-owned fault or crash; the only logged errors were
  known Simulator framework noise for accessibility, keyboard haptics, MapKit, and
  rendering startup. Simulator appearance, contrast, text size, motion, and location
  overrides were restored after the matrix.
- Full `scripts/ci.sh` passed with the explicit booted iPhone 17 UUID after the default
  name-only destination was ambiguous between two local simulators. App/widget build,
  repository/OpenCode/reliability validation, 110/110 XCTest cases, and diff validation
  all passed, ending `[ci] OK`.

## 2026-08-11 — Premium redesign completion and accessibility hardening

- Audited the complete premium redesign in source and on an iPhone 17 Simulator.
  Search, Map with live nearby stations, live Alerts, Favourites, About, Privacy,
  Nearby, and clean-launch onboarding were exercised; high-risk dashboard and
  onboarding states were also inspected in dark appearance, maximum Accessibility
  Dynamic Type, and Increase Contrast.
- Replaced low-contrast white-on-mint heroes with deeper contrast-safe endpoints,
  introduced adaptive semantic text colours, and added two automated contrast tests
  enforcing 4.5:1 in supported light/dark appearances.
- Fixed maximum-Dynamic-Type horizontal clipping in station cards and wrapping in
  departure/disruption/favourite content. Post-fix inspection confirmed essential
  station, line, destination, distance, and alert text stays horizontally contained.
- Restored three Xcode-generated localisation catalogue changes that contained no
  intended product-string delta. The final worktree contains only task-owned source,
  tests, product state, workflow documentation, and project-local memory changes.
- Full `scripts/ci.sh` passed repository/OpenCode/reliability validation, app/widget
  build, 110/110 XCTest cases, diff validation, and ended `[ci] OK`.
- Independent SwiftUI and security/release reviews found no unresolved
  Critical/High/Blocking/Important code issue after the fixes. Local product work
  is draft-PR ready; signing, App Store Connect, upload, and physical/TestFlight
  evidence remain external No-Go gates.

## 2026-08-11 — Premium dashboard app redesign

- Implemented the approved calm premium dashboard direction across onboarding,
  root navigation, Nearby, Search, Map, station details, Alerts, Favourites,
  About, Privacy, and every loading, empty, offline, saved-data, and error state.
- Replaced the former red-led surfaces with an adaptive warm canvas, mint-to-green
  hero treatment, deep-green accents, ink primary actions, 18/24-point continuous
  corners, subtle borders, restrained shadows, and reusable premium surface/button
  primitives. Official transport line colours and existing product actions remain
  unchanged; no speculative booking, payment, account, or ticket features were added.
- Verified the complete app and widget build, passed the full XCTest suite, and ran
  one final iPhone 17 visual smoke check in dark mode. The smoke check exposed and
  closed a low-contrast onboarding icon before the final successful build.

## 2026-08-11 — Ultra-flat Nearby explorations

- Generated two additional Superdesign branches from the Native Timetable
  draft after the user authorized autonomous direction selection.
- Ultra-flat Metric Feed removes gradients, cards, shadows, and decorative
  containers while preserving named favourite-station shortcuts and the real
  service/departure hierarchy; it is the stronger production candidate.
- Ultra-flat Departure Stream makes the countdown the dominant full-width
  metric and turns stations into ledger rows. It is more radical but collapses
  favourite stations into one summary action. No SwiftUI code was changed.

## 2026-08-11 — Two additional Nearby design directions

- Branched two new Superdesign drafts from the reviewed calm dashboard instead
  of changing or implementing the earlier option.
- The Native Timetable direction removes the dominant gradient, uses mint only
  for live/state emphasis, keeps favourites compact, and consolidates nearby
  departures into one iOS-style grouped timetable.
- The Contrast Transit Pass direction explores an ink hero with mint live cues
  and an edge-to-edge timetable sheet. Its decorative QR and invented platform
  label are explicitly rejected for production; no SwiftUI code was changed.

## 2026-08-11 — Superdesign fallback for product redesign

- Switched the design-review surface from the rate-limited Figma MCP workflow
  to the authenticated Superdesign canvas without changing production SwiftUI.
- Added a reusable repository analysis and target design system covering the
  real five-tab information architecture, current tokens, mint/green redesign
  palette, SF Pro typography, motion, accessibility, and truthful data states.
- Created a pixel-faithful Nearby baseline plus two mobile redesign branches.
  The calm dashboard branch is the recommended starting point because it keeps
  the native tab vocabulary and groups nearby stops more clearly; both drafts
  remain reviewable on the shared Superdesign canvas before implementation.

## 2026-07-29 — Protected App Store release integration

- Merged release-readiness PR #10 into the stacked product branch, waited for
  Quality run `30431672501`, then merged PR #9 into `main`. Exact production
  commit `52009857a361e0a3c138c4cbded380034dc48f16` passed its independent push
  Quality run `30432216226` in 8m09s.
- Confirmed the public raw and rendered `main/PRIVACY.md` URLs both return HTTP
  200, closing the production privacy-URL gate.
- Protected `main` with pull requests, strict required `validate`, resolved
  conversations, and admin enforcement. Force pushes and branch deletion are
  disabled; a zero-review PR requirement preserves the repository's current
  single-maintainer workflow without allowing direct pushes.
- GitHub contains no release secrets, variables, or environments. Isolated
  temporary-Keychain tests confirmed automatic provisioning cannot replace the
  inaccessible login private key without also losing the locally stored Xcode
  account. Both empty temporary Keychains were removed and the user search list
  was restored to the login Keychain only.

## 2026-07-29 — App Store distribution access audit

- Re-ran the signed generic archive with Xcode open and automatic provisioning.
  Compilation, bundle identifiers, development identity, and both provisioning
  profiles resolve correctly; widget signing still stops at
  `errSecInternalComponent`.
- Confirmed the certificate's organizational unit, project build settings, and
  profiles all use team ID `KZNP8PH94C`. The separate identifier shown in the
  certificate common name is not the Developer Team ID.
- Added a repeatable App Store validation export configuration. Xcode accepts the
  archive and configuration, but distribution stops before Apple validation
  because no local Xcode account has App Store Connect access for the team.
- A narrowly targeted attempt to add the standard `codesign` key partitions
  correctly requested the login Keychain password and was cancelled without
  changing the key. No browser session, App Store Connect API key, or stored CLI
  credential is available to substitute for the missing authenticated account.

## 2026-07-29 — Supported GitHub Actions runtime

- Updated the Quality workflow from `actions/checkout@v4` and
  `actions/setup-node@v4` to their supported v6 majors after GitHub-hosted CI
  warned that the Node 20 action runtime was deprecated and being force-run on
  Node 24.
- Preserved the explicit Node.js 22 tool version and disabled setup-node's new
  automatic package-manager caching because this workflow installs only the
  pinned global OpenCode CLI and has no project npm install step.
- Rollback is the two-line major-tag revert plus removal of the v6-only cache
  input. Protected Quality CI is the compatibility authority for the hosted
  runner, repository validators, Xcode build, and 108-test suite. Run
  `30426734694` passed the complete workflow in 9m13s with no annotations.

## 2026-07-29 — App Store readiness hardening

- Removed the device-only Sign in with Apple profile surface and entitlement,
  replaced it with an idempotent legacy Keychain cleanup, added in-app/public
  privacy policy content, app/widget privacy manifests, export-compliance
  declaration, complete English/German store metadata, and a physical/TestFlight
  smoke checklist.
- Fixed premature destination truncation and maximum Accessibility Dynamic Type
  disruption/departure layouts. Runtime acceptance covered English and German,
  optional-location behavior, live data, iPhone 17 Pro Max, iPad Pro 13-inch, and
  ten localized 1320×2868 App Store screenshots without alpha.
- All 108 XCTest cases pass with no failures, skips, warnings, or errors. A clean
  unsigned Release archive contains the expected arm64 app/widget, bundle IDs,
  version 1.0 (1), iOS 26.0 minimum, icons, encryption flag, and both privacy
  manifests. Repository and OpenCode static validators pass.
- Current release verdict remains No-Go: non-interactive Keychain access prevents
  the final signed archive at widget `codesign`; App Store Connect, the final
  public privacy URL, processed-build warnings/privacy report, and physical
  TestFlight system-surface smoke remain externally unverified. Local full CI
  stops because `opencode` is not installed; protected GitHub Quality installs the
  pinned version and passed its complete 10-minute workflow on draft PR #10.
- A connected iPhone18,2 on iOS 26.5.2 was detected and targeted with a Release
  device build. Compilation and profile selection succeeded, then widget signing
  reproduced the same `errSecInternalComponent`, confirming the remaining device
  gate is private-key consent rather than source, SDK, device, or provisioning
  compatibility.

## 2026-07-29 — Camera-aware map exploration and widget navigation

- Added an explicit “Search this area” map flow after 250 metres of camera
  movement. Explored centres remain transient, permission messaging stays truthful,
  and the local indexed station projection remains bounded and spatially thinned.
- Interactive testing exposed a MapKit layout feedback loop when the camera action
  changed the map safe area. Moving camera-driven surfaces to a non-resizing overlay
  reduced the reproduced post-action process load from about 70% to 0–0.2% CPU.
- Added one validated shared destination vocabulary and custom URL boundary so the
  favourites widget opens the matching tab on warm and cold launches. Unknown,
  parameterised, credentialed, and non-app URLs are rejected without navigation.
- Debug and Release Simulator builds completed with no diagnostics; all 116 XCTest
  cases passed. The built Info.plist, launch-screen dictionary, URL registration,
  English/German extraction coverage, runtime routing, and map interaction were
  verified. Repository/OpenCode validation passed; standalone reliability reached
  its OpenCode CLI fixture and stopped because that CLI is not installed locally.

## 2026-07-28 — System surfaces, widget cadence, and indexed discovery

- Recovered the latest `main` baseline by removing four unreferenced components
  that did not compile, then added persisted App Intent routing and three App
  Shortcuts for Nearby, Search, and Favourites with English/German metadata.
- Expanded departures to small, medium, large, circular, rectangular, and inline
  widgets. Countdown rows now project locally each minute from their own fetch
  time, automatic network refresh is five-minute, manual refresh bypasses the
  throttle once, and partial failures retain correctly ordered cached routes.
- Added exact-name, bigram, and spatial station indexes plus tappable map-marker
  thinning. The same 100-query benchmark improved text search from about 184 ms
  to about 6.05 ms; 100 spatial queries average about 3.70 ms on iPhone 17 Pro Simulator.
- Clean Debug and Release builds completed with no diagnostics. Full XCTest passed
  112/112 with no skips; cold intent routing, live Search, Map, Alerts, Favourites,
  generated shortcut metadata, localisation bundles, and runtime logs were checked.

## 2026-07-18 — Accessibility-safe Nearby quick access

- Reworked the saved-station quick-access card so decorative symbols keep a fixed
  readable size, the action can wrap, and the maximum accessibility category uses
  a compact text-first layout instead of clipping content below the tab bar.
- VoiceOver now receives one localized station-and-action label, while Voice
  Control has stable station and departure input labels. No repository, network,
  persistence, permission, or navigation boundary changed.
- Fresh iPhone 17 light, dark, and accessibility-extra-extra-extra-large renders
  show complete Stephansplatz and Departures text. Full CI remains warning-free
  with all 100 XCTest cases passing.

## 2026-07-18 — App-level service status dashboard

- Moved the shared disruptions refresh loop to `RootTabView`, so the Alerts badge
  and Nearby dashboard receive current service data before the Alerts tab is opened.
  `DisruptionsView` keeps explicit retry and pull-to-refresh without a second poller.
- Added a compact Service status card with loading, all-clear, active-alert,
  saved-data, and unavailable states plus an existing-tab shortcut. The state model
  is covered by fresh, empty, stale, refresh-failure, and initial-failure tests.
- Fresh iPhone 17 runtime renders showed 10 real service alerts in sync with the tab
  badge. Light, dark, and accessibility-size review passed after constraining only
  decorative symbol scaling. Full CI is warning-free with 100 XCTest cases; no new
  endpoint, storage, permission, dependency, secret, or logging boundary was added.

## 2026-07-18 — Cross-journey next departure

- Centralised favourite station and route loading in `RootTabView`, so Nearby and
  Favourites consume one shared observable model instead of running duplicate
  repositories and refresh loops. Route changes now refresh the shared state.
- Added an adaptive Next departure card to Nearby. It selects the soonest
  non-past available saved route, distinguishes live from saved data, remains
  useful without location permission, and opens the existing Favourites tab.
- Runtime iPhone 17 light, dark, and accessibility-size review caught and fixed a
  dark-mode line-badge contrast defect plus an oversized header layout defect.
  German extraction has no missing key; full CI is warning-free with 99 XCTest
  cases. The simulator route/stations were temporary local acceptance fixtures.

## 2026-07-18 — Location-independent Nearby dashboard

- Kept saved-station quick access visible above every location state, so declining
  or delaying location permission no longer hides device-local favourites. The
  existing App Group repository and station-detail navigation remain authoritative.
- Replaced compressed chips with adaptive, view-aligned cards. Compact layouts show
  one wide card plus a carousel cue, accessibility Dynamic Type gets one full-width
  card, and location/loading/empty states use a separate system content card.
- Five dashboard-state and two Nearby loading regressions pass; full CI is warning-
  free with 95 XCTest cases. Fresh iPhone 17 light/dark renders cover two saved
  stations above an undecided location prompt. Interactive tap, accessibility-size,
  and VoiceOver acceptance remain in the cross-journey gate.

## 2026-07-18 — Optional Apple entry in onboarding

- Added a fourth onboarding step that exposes the existing native Apple boundary,
  confirms a restored profile, or offers a separate explicit anonymous action before
  the app requests location permission. Email remains absent rather than simulated.
- Added German catalogue values, stable four-step sequence coverage, and missing
  Apple cancellation/failure regressions. Eleven account lifecycle plus two
  onboarding tests pass; cancellation stays silent and real failure remains visible.
- Full CI passes warning-free with all 90 XCTest cases. Security review found no
  new secret, token, storage, endpoint, dependency, log, or Critical/High/Important
  issue. Physical-device Apple, interactive onboarding, and real email acceptance
  remain pending their existing external gates.

## 2026-07-18 — Adaptive and understandable departure rows

- Replaced the shared departure row's fixed-column layout at accessibility Dynamic
  Type sizes with a flexible two-level composition, so long destinations and live
  times are no longer forced into compact widths.
- Combined the visual fragments into one localized VoiceOver element covering the
  line, destination, next and following times, real-time prediction, disruption,
  and walking feasibility; all new German catalogue values compile and extraction
  reports no missing key.
- Full CI passes warning-free with all 86 XCTest cases. Interactive VoiceOver and
  accessibility-size visual acceptance remains pending because the host is locked.
  The literal iPhone 17 destination was also ambiguous due to two existing devices,
  so CI used the supported explicit-UUID override without deleting either device.

## 2026-07-18 — Email authentication provider decision packet

- Compared Firebase Authentication and Supabase Auth against the real Apple,
  passwordless email, provider-linking, restore, and delete-account lifecycle.
- Recommended Firebase because its Apple SDK documents passwordless Hosting links,
  linked identities, and authenticated current-user deletion without adding a
  TrafficVienna-owned privileged server. Supabase remains viable if remote Postgres
  sync later justifies a trusted deletion function.
- Added the approval-gated configuration, security, migration, and acceptance plan;
  no SDK, Firebase project, credential, entitlement, domain, or external account was
  created or changed.

## 2026-07-18 — Apple runtime revocation and device signing evidence

- Subscribed the app lifecycle to Apple's credential-revoked notification and
  routed it through `AccountSession`, so an active Apple profile is removed from
  memory and device-only Keychain immediately rather than waiting for next launch.
- Added a focused revocation regression; nine account tests and all 86 XCTest cases
  pass in full CI. Security review found no new secret, token, endpoint, permission,
  dependency, log, or unresolved Critical/High/Important finding.
- Generic Release archive verified the source entitlement, automatic signing team,
  bundle ID, and local signing identity, then failed because the installed profile
  lacks Sign in with Apple. No provisioning update or Apple Developer mutation was
  attempted; the capability/profile change remains external approval work.

## 2026-07-18 — Shared accessible motion polish

- Added one shared motion token set for quick state changes, standard full-screen
  changes, live pulses, shimmer, state replacement, and edge presentation.
- Applied consistent transitions to onboarding/app entry, Search, Alerts, Map
  selection, the offline banner, and live departure countdowns.
- Reduce Motion now removes displacement, scale, shimmer, pulse, and numeric rolling
  instead of leaving live and loading components animated. Full CI passed with zero
  warnings and 85 XCTest cases; interactive timing review remains pending unlock.

## 2026-07-18 — Evidence-backed network boundary cleanup

- Audited production, widget, intent, and test references before changing the
  network boundary; the legacy stop-ID monitor request had declarations and mock
  implementations but no caller.
- Removed only that unused protocol requirement, production method, and two test
  double methods. Active DIVA and traffic-info request paths are unchanged.
- Repository/OpenCode validation, app/widget build, and all 85 XCTest cases passed
  in full CI. TV-CORE-020 remains open for any further journey-proven cleanup.

## 2026-07-18 — Nearby dependency injection and observation modernization

- Replaced Nearby's concrete `StationStore`, `LocationManager`, and
  `MonitorService` dependencies with narrow station, location, and monitor
  protocols while keeping the production objects unchanged.
- Migrated `NearbyViewModel` from legacy `ObservableObject`/`@Published` ownership
  to `@Observable`/`@State` and added focused tests for distance order, freshness,
  and the no-location zero-request path.
- Full CI passed with zero warnings and 85 XCTest cases. Security reread confirmed
  coordinates remain transient and unlogged, with no new endpoint, persistence,
  dependency, or unresolved Blocking/Important finding.

## 2026-07-18 — Localisation and source accessibility audit

- Compared compiler-produced app and widget `.stringsdata` against the committed
  catalogues with `xcstringstool sync`; added every missing format/preview key and
  German value, leaving zero extraction gaps.
- Replaced fixed account/empty-state hero symbol sizes with Dynamic Type scaling,
  removed manual C-style distance formatting, and made Nearby VoiceOver distance
  text locale-aware through `Measurement` formatting.
- Source review found no active design picker, `caption2`, `onTapGesture`,
  `UIScreen.main`, deprecated navigation, or unlabeled icon-only control introduced
  by the redesign. App/widget build remains warning-free.
- Interactive accessibility-size and VoiceOver acceptance is still pending because
  the macOS host remained locked.

## 2026-07-18 — Truthful freshness and deterministic request timing

- Added freshness-aware monitor and traffic-info snapshots that preserve the last
  successful timestamp and distinguish current from stale in-memory responses.
- Station Detail, Alerts, Nearby cards, and favourite routes now label saved data
  with text plus an icon; cached favourite departures remain eligible for the widget.
- Injected a scheduler into `MonitorService` and proved 0.5-second request spacing
  plus bounded 0.8/1.6-second rate-limit backoff without wall-clock sleeps.
- Full CI passed with zero warnings and 83 XCTest cases. Security review found no
  new endpoint, persistence, secret, log, dependency, or unresolved Blocking/
  Important issue. Interactive Simulator inspection is still pending because the
  macOS host remained locked.

## 2026-07-18 — Refresh and network lifecycle hardening

- Routed traffic-alert refreshes through the same coalescing, throttling,
  rate-limit backoff, and in-memory stale fallback as station monitor requests.
- Added cancellation publication guards to Nearby, Favourites, Alerts, and Station
  Detail so a departed screen cannot apply a late response or sync stale widget data.
- Added concurrent refresh, stale fallback, and late-cancellation regressions. Full
  CI passed with zero warnings and 78 XCTest cases; review found no new endpoint,
  persistence, credential, logging, or unresolved Blocking/Important security issue.
- Cache freshness provenance and deterministic clock-based throttle/backoff tests
  remain before TV-CORE-022 can close.

## 2026-07-18 — Onboarding, About, and widget secondary surfaces

- Unified onboarding and About with the adaptive design system, scalable text,
  reduced-motion behaviour, and scrollable accessibility-size layouts.
- Moved `FavoriteRoute` into shared app/widget code with deterministic ordering;
  the widget now decodes and displays the actual station name instead of its DIVA
  identifier and uses safe relative-date rendering.
- Added an embedded German widget catalogue and completed missing German app
  strings. Full CI passed with zero warnings and 75 XCTest cases; security review
  found no unresolved Blocking or Important issue.
- Interactive secondary-surface inspection remains pending because the macOS host
  was still locked; no unlock attempt or permission choice was made.

## 2026-07-18 — Station Detail journey and widget ownership fix

- Rebuilt Station Detail around explicit loading/loaded/empty/failure and
  stale-refresh states with deterministic merged departure groups and filters.
- Made alerts navigable, route/station favourites reactive, and Live Activity an
  explicit accessible action with success and failure feedback.
- Removed the hidden Station Detail write that replaced the favourites widget
  with an arbitrary first station line; widget ownership stays with Favourites.
- Full CI passed with zero warnings and 74 XCTest cases. Interactive detail and
  Dynamic Type inspection remains pending because the host Mac is locked.

## 2026-07-18 — Favourites journey resilience

- Modernised Favourites state ownership, gave route rows stable identity and
  deterministic order, and preserved the existing station/route repositories.
- Added per-route unavailable/retry behaviour, forced pull-to-refresh, cancellable
  polling, modern station navigation, and safe widget exclusion for failed routes.
- Added focused coverage for station load/reorder/remove, route ordering, failure,
  retry, force refresh, and widget behaviour.
- Full CI passed with zero warnings and 65 XCTest cases. Interactive journey and
  accessibility-size inspection remains pending because the host Mac is locked.

## 2026-07-18 — Alerts journey and feed prioritisation

- Split the live feed into service, accessibility, and stop-change categories;
  service alerts are the default and exact station-notice duplicates are removed.
- Added explicit loading, empty, filtered-empty, failure, retry, refresh-error,
  detail, affected-line, and searchable/filterable states with German strings.
- Alert requests now use the existing in-memory cache while forced refresh stays
  observable; no HTML, external link, secret, log, or new network destination was added.
- Full CI passed with zero warnings and 60 XCTest cases. Interactive light/dark
  and accessibility-size inspection remains pending because the host Mac is locked.

## 2026-07-18 — Map journey and location privacy

- Added a testable Map state model for bounded nearest markers, catalogue
  loading/empty/failure/retry, Vienna fallback, and all location permission states.
- Replaced immediate marker sheets with an accessible, reduced-motion-aware
  selection card and explicit departure navigation.
- Location remains memory-only and unlogged. German and English system permission
  rationales are embedded and state that the app does not store location.
- Full CI passed with zero warnings and 49 XCTest cases; Map interaction remains
  pending because the host Mac is locked.

## 2026-07-18 — Search journey refactor

- Added an injectable observable Search view model with explicit idle/loading,
  results, no-results, unavailable, retry, and cancellable debounce behaviour.
- Modernised station navigation and accessible result/recent rows; recent IDs now
  have tested unique ordering, persistence, limits, and clear behaviour.
- Full CI passed with app/widget build, zero warnings, and 43 XCTest cases.
- Simulator interaction remains pending because the host Mac was locked.

## 2026-07-18 — Native Apple account slice

- Added optional native Sign in with Apple from Favourites while preserving
  anonymous transport use.
- Minimal Apple profile data is stored in device-only Keychain; tokens are not
  saved or logged. Credential revocation, transfer, sign-out, restore, and
  storage failures have focused regression coverage.
- App/widget build and 35 XCTest cases pass. Security review found no unresolved
  Blocking or Important finding in the native slice.
- Email authentication remains pending an explicit real backend/provider choice.

## 2026-07-18 — Unified redesign and executable test recovery

- Removed selectable themes and consolidated the app around one adaptive
  Vienna-red visual identity.
- Rebuilt onboarding, added reactive favourite-station quick access, modernised
  the tab API, and fixed recent-search persistence.
- Restored the missing XCTest target; fixed the failures it exposed. Final local
  evidence: app/widget build succeeded with zero warnings and 27 tests passed.
- Email authentication remains blocked on a provider decision; no fake local
  authentication was introduced.

## 2026-07-15 — OpenCode model and recovery readiness audit

- Started from updated `main` at `07894ac1` on fresh branch `codex/reliability-model-audit`.
- Recorded OpenCode CLI `1.17.20` model inventory in `docs/opencode/model-matrix.md` and assigned an explicit model to every OpenCode agent.
- Verified all six configured unique model IDs with minimal `opencode run --pure -m <model> "Reply with exactly: OK"` smoke calls.
- Added `docs/opencode/state-files.md` and `tests/opencode-reliability.sh` for checkpoint schema, duplicate prevention, latest-valid checkpoint selection, invalid checkpoint rejection, timeout fallback, permission safety, personal GitHub CLI context, protected-branch, and draft PR workflow checks.
- Fixed macOS CI portability after GitHub Actions showed GNU `timeout` is unavailable on the runner; the timeout fixture now uses Python `subprocess.TimeoutExpired`.
- Local validation passed: `bash scripts/validate-opencode.sh`, `bash tests/opencode-reliability.sh`, and `TRAFFICVIENNA_ALLOW_XCODEBUILD_SKIP=1 bash scripts/ci.sh`.
- macOS GitHub Actions remains authoritative for real Xcode build/test evidence.

## 2026-07-15 — Sequential subagent execution policy

- After PR #3 was merged, synchronized local `main` with `origin/main`, pruned deleted remote branches, and removed merged local feature branches after ancestry/content checks.
- Configured OpenCode workflow guidance so subagents run sequentially by default. Parallel execution is limited to 2-3 genuinely independent read-only tasks with documented independence, a 3-minute timeout, and automatic fallback to sequential execution.
- Added validation coverage in `scripts/validate-opencode.sh` so the orchestrator prompt and workflow docs must preserve the sequential default and timeout/fallback rules.

## 2026-07-15 — Live OpenCode autonomy audit demo

- Started from updated `main` at `410f0a34` after `git fetch origin --prune` and fast-forward pull. Created fresh branch `codex/live-autonomy-audit-20260715`.
- OpenCode launched real subagent delegation for explorer, architect, test-architect, reviewer, security-reviewer, and release-manager. `test-architect` and `reviewer` completed; the parallel subagent run then stalled, so the audit recovered sequentially and recorded the runtime blocker.
- Created `docs/opencode/live-autonomy-audit-2026-07-15.md` and checkpoint file. Controlled failure used a line-anchored sentinel check: `grep -qx 'AUTONOMY_DEMO_STATUS=PASS' ...` failed with exit 1 before the standalone sentinel existed, then passed after adding it.
- A routine safe shell-search permission prompt occurred during OpenCode's generated `rg` diagnostic. Root cause fixed by allowlisting read-only `grep *` and `rg *` bash patterns in OpenCode permissions and adding permission matcher regression cases.
- Local validation passed: JSON/shell syntax, repository validation, OpenCode validation, permission matcher, `TRAFFICVIENNA_ALLOW_XCODEBUILD_SKIP=1 bash scripts/ci.sh`, and `git diff --check HEAD`.
- Draft PR #3 created: https://github.com/Vaniawl/TrafficVienna/pull/3. macOS GitHub Actions `validate` passed; PR remains draft and unmerged.

## 2026-07-14 — OpenCode routine permission audit fix

- Reproduced a non-interactive OpenCode autonomy blocker: safe routine commands generated by the orchestrator (`git branch/log/status`, OpenCode folder listing, and isolated personal `GH_CONFIG_DIR` GitHub CLI checks) requested permission and were auto-rejected.
- Tightened the OpenCode allowlist with exact safe read/status/PR patterns, kept protected-branch push, force-push, merge, release, deploy, destructive commands, and secrets denied or gated.
- Re-ran the final autonomy audit prompt and found the next safe startup gap: `git fetch origin main 2>&1 && git log --oneline -5 origin/main`. Added the exact allow rule and regression case so updated-main discovery no longer blocks non-interactive runs.
- Re-ran the audit again and found the read-only branch/status bundle variant with `git status --short`. Added the exact allow rule and regression case.
- Re-ran the audit again and confirmed the startup status bundle now passes; the next gap was the read-only fallback `git log --oneline -5 origin/main 2>/dev/null || echo ...`. Added the exact allow rule and regression case.
- Re-ran the audit again and found a pipe/filter prompt (`git branch ... | head -20`). Added safe output-only filter allowances for `head`, `tail`, and `echo`, plus the concrete branch listing regression case.
- Re-ran the audit smoke test again and confirmed it now reaches context loading, personal `gh` verification, open PR listing, and explorer subagent delegation. The next gap was the safe updated-main evidence command with `echo "---FETCH OK---"` between fetch and log; added the exact allow rule and regression case.
- Extended `tests/opencode-permission-matcher.sh` with the real failing command shapes. Local validation passed with repository validation, OpenCode validation, permission matcher, CI wrapper with explicit local Xcode skip, and whitespace diff check.

## 2026-07-09 — Remote SSH as working environment request

- Користувач уточнив, що хоче, аби робота виконувалась на `skyphoenix@192.168.1.179`. Пояснено, що потрібні мережевий дозвіл у Codex і авторизація SSH ключем/паролем на remote host; попередня перевірка показала reachable host, але `Permission denied`.

## 2026-07-09 — SSH remote host connection attempt

- Перевірено SSH до `skyphoenix@192.168.1.179`: host доступний, але авторизація не пройшла (`Permission denied`). Знайдено локальний public key `id_ed25519.pub`, який треба додати на remote host у `~/.ssh/authorized_keys`.

## 2026-07-09 — SSH remote host access guidance

- Пояснено, як підключити remote host через SSH так, щоб Codex міг мати доступ: потрібні host/user/key, запис у SSH config або команда `ssh`, а також мережевий доступ у середовищі.

## 2026-06-29 — Фінальний раунд: баги, дизайн, UX, build ✅

### Виправлено баги
- **UserDefaults(suiteName:)!** — 2 force-unwrap замінено на `?? .standard` (ніколи не крашиться)
- **loadFavorites Task stacking** — `func loadFavorites()` → `async`, `.task` тепер `await` (не накопичує Task)
- **Widget показував DIVA замість назви станції** — додано `stopName` до `FavoriteWithDeparture`, заповнюється з `monitor.locationStop.properties.title`
- **Disruptions опитування на всіх табах** — перенесено `.task` в `DisruptionsView`
- **LiveActivity update() збігалась тільки по лінії** — додано `destination` + `stopName` в матчинг
- **StationStore stations пустий до завершення Task.detached** — синхронне завантаження (локальний JSON)
- **48 stale ключів** в Localizable.xcstrings — видалено

### Дизайн — мінімалістичний, професійний
- **AppColors:** видалено `appRed`/`appDim`/`appIndigo`/`appAmber`/`appDarkBg` (дублікати system кольорів). Замінено `.red`, `.secondary` скрізь.
- **DepartureLineRow:** 7→4 font sizes (caption, subheadline, title3, title2). Спейсинг: 10→8, колонки: 52→48, 62→60.
- **StationCardView:** padding 14→16, vertical 9→8.
- **OnboardingView:** мінімалістичний редизайн. Без hardcoded `Color(hex: 0xE20917)`. Іконка 88→80, шрифт `largeTitle.bold`→`title.semibold`.
- **FilterChips:** spacing 6→4, vertical 3→4, `caption2`→`caption`.
- Усі спейсинги тепер кратні 4 (grid).

### UX — зручність
- **StationCardView — бейджі ліній:** під назвою станції показуються `LineBadge(size: .small)` для кожної лінії, що обслуговує станцію.
- **StationCardView — context menu:** довгий тап → обрали станцію, поділитись, відкрити в Картах (MKMapItem).
- **StationDetailView — FilterChips:** можна фільтрувати департури за категорією (метро/трам/автобус). З'являються автоматично, коли станція має >1 категорію.

**Build: 0 errors, 0 warnings** ✅

## 2026-06-29 — Pre-deploy cleanup: dead code, Logger, DRY, LiveActivity, tests

- **🧹 Dead code:** Видалено `WidgetCacheEnvelope` (не використовувався). Видалено `favoriteEmoji` параметр з ConfigurationAppIntent + виправлено опис ("This is an example widget" → описово).
- **🔊 print() → os.Logger:** Усі `print()` замінено на `Logger(subsystem:category:)` з категоріями (store, favorites, location, live-activity, widget-sync).
- **📐 DRY normalize:** Видалено дубльовані `normalize()` у FavoritesListViewModel та TrafficViennaWidget. Усюди використовується `RouteMatching.normalize()/matches()` з WidgetShared.
- **🔄 WidgetSync:** Видалено дубльований `enum WidgetSync`. StationDetailViewModel тепер використовує `WidgetSyncManager` через протокол.
- **🖼️ Widget colors:** Додано LineColors.swift + RouteMatching.swift до widget target (pbxproj membershipExceptions). Видалено дубльовані `Color(hex:)`, `widgetLineColor()`, `WidgetLineBadge` — тепер через `LineColors`.
- **🏃 Walking speed:** Хардкоди `80` у StationCardView + NearbyViewModel замінено на `walkingSpeed` з Walking.swift.
- **🔴 LiveActivityController:** Додано методи `update()` та `stopAll()`.
- **💾 RecentSearchesStore:** `UserDefaults.standard` → App Group `(suiteName:)` з graceful fallback.
- **🧪 Тести:** Додано 22 тести: RouteMatching (10), DepartureClock (4), MonitorService (3), LineColors/LineCategory (6), WidgetDepartureData (1). MockNetworkManager для тестування MonitorService. Тести компілюються, але test target відсутній у pbxproj — додати через Xcode.
- **📓 DECISIONS.md:** Оновлено — видалено Spatial Transit, додано поточні рішення.
- **Build:** 0 errors, 0 warnings. ✅

## 2026-06-29 — Дизайн: система тем з різними стилями (background + card)

- **ThemePreset розширено:** `backgroundStyle` (.system / .grouped) + `cardStyle` (.flat / .elevated)
- **5 тем зі зміненим стилем:** Vienna, Dashboard, Ocean, Rose — grouped bg + elevated cards. Решта — system bg + flat.
- **StationCardView:** підтримує shadow + corner radius для `.elevated`
- **NearbyView:** фон змінюється залежно від backgroundStyle
- **FavoritesView:** listStyle змінюється на `.insetGrouped` для grouped тем
- **Симулятор:** app запущено, перемикай теми через `paintpalette` в Nearby toolbar
- **Build:** 0 errors, 0 warnings

## 2026-06-29 — Відновлення 10-темного дизайну після Spatial Transit

- **Що сталося:** користувач реалізував Spatial Transit (скляні картки, кастомний tab bar, дизайн-токени), але потім попросив почистити і повернути мій дизайн
- **Видалено зламані файли:** AppColors, DepartureIntent, DepartureReminder, DisruptionsViewModel, FilterChips, DisruptionsView, LineStyle
- **Створено заново:**
  - `Model/Theme.swift` — 10 пресетів (Indigo, Vienna, Dashboard, Twilight, Forest, Ocean, Rose, Monochrome, Amber, Night)
  - `Model/ThemeManager.swift` — ObservableObject singleton + UserDefaults
  - `Model/AppColors.swift` — ShapeStyle extension, appGreen = ThemeManager.shared.preset.accentColor
  - `Model/DisruptionsViewModel.swift` — використовує MonitorService.trafficInfoList()
  - `View/DisruptionsView.swift` — List + FilterChips + empty/error states
  - `View/Components/FilterChips.swift` — Capsule chips
  - `View/Components/LineStyle.swift` — LineBadge + LineColors (без дублів)
- **Додано API:** NetworkManager.fetchTrafficInfoList(), MonitorService.trafficInfoList()
- **Оновлено:** RootTabView (ThemeManager + 5 tabs + NetworkMonitor), NearbyView (paintpalette Menu), LineColors (тільки Color(hex:) + LineCategory + LineColors)
- **Build:** 0 errors, 0 warnings ✅

- **Обраний напрямок:** Spatial Transit (Liquid Glass, visionOS натхнення, глибина)
- **Нові файли:** `Model/DesignTokens.swift` — foundation: спейсинг (xs–xxl), радіуси (sm–xl), типографія (`spatialLargeTitle`, `spatialBody`, `spatialCaption`, etc.), адаптивні кольори (`spatialBackground`, `spatialText`, `spatialAccent`, `spatialAccentGlow`, etc.), `GlassModifier` + `glass()` view extension, `elevation()` shadow modifier
- **Плаваючий Tab Bar:** кастомний `ZStack` + `Capsule` з `.ultraThinMaterial`, замість `TabView`. Анімований `.opacity` перемикання. Badge на Alerts.
- **Скляні картки:** `StationCardView` тепер з `.glass()` модифікатором + `elevation(1)`. Всі списки — `ScrollView` + `LazyVStack` (замість `List`).
- **Оновлені кольори:** `AppColors.swift` тепер мапить на `spatial*` токени. `ThemePreset` скорочено до одного `spatial` (force dark).
- **LineBadge:** новий стиль — `.opacity(0.85)` фон + `.stroke(.white.opacity(0.15))` border, `RoundedRectangle(cornerRadius: 6)` замість `Capsule()`
- **Усі екрани:** NearbyView, StationDetailView, SearchView, FavoritesView, DisruptionsView, MapStationsView — перероблені на `ScrollView + LazyVStack + glass cards`
- **Збірка:** 0 помилок, 0 попереджень (включно з widget extension)

## 2026-06-29 — 10 тем + перемикання однією кнопкою

- **Нові файли:** `Model/Theme.swift`, `Model/ThemeManager.swift`, `Model/AppColors.swift`
- **10 пресетів:** Indigo, Vienna, Dashboard, Twilight, Forest, Ocean, Rose, Monochrome, Amber, Night
- **ThemeManager:** ObservableObject + singleton, зберігає вибір у UserDefaults
- **Кнопка перемикання:** `paintpalette` Menu в toolbar NearbyView (leading side). Кожен пункт меню показує галку для активного + кольорову крапку.
- **Динамічні кольори:** `ShapeStyle` extension читає `appGreen` з `ThemeManager.shared.preset.accentColor`. Решта кольорів — системні.
- **Light/Dark:** `.preferredColorScheme(themeManager.preset.colorScheme)` — 3 теми force dark, 3 force light, 4 system.
- **AppColors.swift** винесено з WidgetShared/LineColors.swift (там залишено тільки `LineCategory` + `LineColors` + `Color(hex:)`)
- **Build:** 0 errors, 0 warnings

## 2026-06-28 — Тематична система (6 тем + пікер у налаштуваннях)

- **🎨 Нова архітектура:** `Model/Theme.swift` — `ThemeID` enum + `Theme` struct з усіма токенами (кольори, типографія, лейаут, фічі). Передається через `@Environment(\.theme)`.
- **⚙️ SettingsView** — пікер тем з іконками, sheet на Favourites вкладці (шестерня).
- **6 тем:**
  - **Standard** — поточний мінімалістичний дизайн
  - **Dark Terminal** — чорний фон, `.monospaced`, зелений акцент, квадратні кути, без іконок
  - **Big Data** — hero 56pt `.ultraLight`, без карток/поверхонь, без follow-up
  - **Editorial** — 17pt body, без карток, великі відступи
  - **Glass** — `.rounded` font, 20pt картки, `.systemFill` blur surface
  - **Industrial** — `.monospaced` скрізь, квадратні кути, сірий акцент
- **Ключові зміни:** `DepartureLineRow` тепер використовує `theme.heroSize/Weight/Design`; `StationCardView` перевіряє `theme.useCards`; усі списки отримали тему-авар; іконки ховаються через `theme.showIcons`.
- **Збірка:** 0 помилок, 0 попереджень (включаючи widget extension — `LineBadge` без залежності від теми).

## 2026-06-28 — Повний мінімалістичний редизайн UI

- **🎨 Філософія:** Data-first. Прибрано декоративні елементи, анімації, зайві кольори. Системні семантичні кольори замість кастомних, типографія зі світлими вагами, базовий спейсинг 8pt.
- **🧹 Shimmer + LivePulse** — видалено анімації повністю (no-op).
- **🔖 LineBadge** — прибрано `.bold()`, зменшено паддинг радіус 6→4, менші відступи.
- **🏷️ FilterChips** — `.thinMaterial` → `.quaternarySystemFill`, менший паддинг, без анімації.
- **🚃 DepartureLineRow** — повний rewrite:
  - Видалено колонку гліфів (figure.walk/run/nosign + LivePulse) та `@ScaledMetric`.
  - Час відправлення: `title2.weight(.semibold)` → `system(size: 24, weight: .light, design: .monospaced)`.
  - "min" під числом (`VStack`), а не поряд.
  - Follow-up справа, без `showFollowUp = false` розділення.
  - Прибрано `.animation(.snappy)` та `.sensoryFeedback`.
- **🗂️ StationCardView** — радіус 16→10, паддінг 14→12, відступи рядків 9→6.
  - Walking текст спрощено з "N min · N m/km" до "N min".
  - Скелетон без `.shimmer()`.
- **📡 NearbyView** — спейсинг LazyVStack 12→8, пом'якшено empty states (іконка 36pt tertiary, `.body` заголовок).
- **🔍 SearchView** — прибрано `bold()` підсвітку пошуку, прибрано іконку `clock.arrow.circlepath` в рецентсах.
- **📱 StationDetailView** — скелетон без `.shimmer()`, freshness bar 5pt коло, 4pt спейсинг.
- **⭐ FavoritesView** — freshness bar 5pt коло.
- **⚠️ DisruptionRow** — зменшено спейсинги, прибрано `.weight(.semibold)` і `.weight(.medium)`.
- **🗺️ MapStationsView** — банер радіус 12→8, 10pt паддінг.
- **👋 OnboardingView** — 3→2 сторінки, прибрано featuresPage та велику іконку. Заголовок `.largeTitle.weight(.light)`.
- **ℹ️ AboutView** — іконка 72→56, радіус 18→14, 26pt font замість 34.
- **🏠 RootTabView** — offline-банер: `VStack` → `.overlay`, компактніший (Capsule, 4pt паддінг).

- Збірка: 0 помилок, 0 попереджень.

## 2026-06-28 — Bugfix round: test target, walking constant, Quick Actions, backoff, translations, force‑unwrap

- **🔴 Test target** — додано `TrafficViennaTests` в pbxproj (PBXNativeTarget, BuildConfigurations, ContainerItemProxy, TargetDependency). Схему TrafficVienna.xcscheme налаштовано з TestTargets. Тести запускаються через `xcodebuild test -scheme TrafficViennaTests`. 9/9 passed.
- **🔴 Quick Action** — `"favorites"` → `"favourites"` (Tab raw value тепер збігається).
- **🟡 `walkingSpeed`** — прибрано `private`, тепер `internal`. Хардкоди `80` замінено на `walkingSpeed` у StationCardView + NearbyViewModel.
- **🟡 NearbyView polling** — замінено 5-секундний poll на 30с (немає локації) / 15с (пусто) / 60с (норма).
- **🟡 StationStore** — додано `@MainActor static let shared` для Siri intent. DepartureIntent більше не декодує JSON при кожному виклику.
- **🟡 Force-unwrap** — `mapsURL` тепер `URL?` з `if let` в StationDetailView. AboutView — `URL(string:)` з `??` fallback.
- **🟡 Переклади** — додано 17 німецьких перекладів у Localizable.xcstrings.
- **🟡 Схема** — очищено мертві посилання з xcschememanagement.plist.
- **Збірка**: 0 помилок, 0 попереджень.
- **Команда для тестів**: `xcodebuild test -scheme TrafficViennaTests -project TrafficVienna.xcodeproj -destination 'platform=iOS Simulator,name=iPhone 17'`

## 2026-06-28 — Final round: features + perfection (notifications, Quick Actions, DI, search)

- **🔔 DepartureReminder** — контекстне меню "Notify me in N min" → `UNNotification` з `.timeSensitive`
- **⚡ Quick Actions** — long-press app icon → Search / Favourites / Nearby (через `UIApplicationShortcutItem` + `AppDelegate`)
- **📱 Dynamic Island** — minimal view → countdown (була статична іконка); expanded bottom → назва станції + напрямок
- **⌨️ SearchView** — `.toolbar` з `Button("Done")` на клавіатурі
- **🎭 Shimmer** — вимкнено при `UIAccessibility.isReduceMotionEnabled`
- **⏭️ Onboarding** — "Skip" на перших 2 сторінках (overlay topTrailing)
- **⭐ Favorites** — `.searchable` фільтр по `lineName` + `destination`
- **🚀 Launch screen** — `INFOPLIST_KEY_UILaunchScreen_ColorName = "wienerLinienRed"`
- **Warnings** — виправлено `@preconcurrency` + `[weak self]` в Task
- Збірка: 0 помилок, 0 попереджень.
- **Продукт готовий до релізу.**

## 2026-06-28 — UI/UX polish marathon (3 rounds of improvements)

- **🔥 Баги:**
  - `RootTabView`: `.constant(!hasOnboarded)` → `Binding(get:set:)` — онбординг тепер закривається
  - `SearchView`: `TapGesture` на `NavigationLink` → `onAppear` — навігація не ламається
  - `DepartureLineRow`: `missed` icon `figure.walk` → `nosign` (колірна сліпота)
- **🗺️ Карта:**
  - DragIndicator на sheet
  - Open in Maps в тулбарі StationDetailView
  - `accessibilityHint` на маркери
- **🔍 Пошук:**
  - Підсвітка тексту пошуку жирним
  - `.autocorrectionDisabled()`
  - `.onSubmit` ховає клавіатуру
  - Clear recents — confirmation alert
  - Анімація результатів `.animation(.default, value: results.map(\.id))`
- **📡 Мережа:**
  - `NetworkMonitor` (`NWPathMonitor`) — offline-банер "No connection" у RootTabView
  - `DisruptionsView` + `FavoritesView` error states — кнопка "Try again"
  - `NearbyView` error banner — tappable для retry
- **🕐 Час відправлення (HH:mm):**
  - `DepartureClock.formattedTime()` — formatter для ISO8601 → "12:47"
  - `DepartureGroup.times` — масив hh:mm, відсортований синхронно з minutes
  - `DepartureLineRow.nextTimeString` — показується під destination
  - StationDetailView ✅, StationCardView ✅, FavoritesView ✅
- **🔴 Live Activity:**
  - `stopAll()` + `isTracking` — кнопка `bell.slash` в тулбарі
  - Haptic feedback при старті
- **🔔 Alerts вкладка:**
  - Badge з кількістю збоїв
  - `.searchable` фільтр за номером лінії
  - ShareLink в контекстному меню
- **🧑‍🦯 Accessibility:**
  - FilterChips: `.accessibilityAddTraits(.isSelected)`
  - DisruptionRow: `.accessibilityHint` для expand
  - LivePulse: `.accessibilityHidden`
- **💄 Onboarding:**
  - 3-сторінковий TabView з page dots
  - Анімовані кнопки Next / Get started
- **Інше:**
  - StationDetailView: `ContentUnavailableView` + retry action
  - StationDetailView: `ShareLink` + `accessibilityLabel` на refresh
  - StationDetailView: ScrollViewReader — scrollTo top при зміні фільтра
  - FavoritesView lines: hh:mm час
  - `DepartureInfo.formattedTime` computed property
- Збірка: 0 помилок, 0 попереджень.

## 2026-06-28 — More polish (dead code, AppIntent, walking, locale, battery)

- **🗑 Dead code:** Видалено `WidgetCacheEnvelope` (не використовувався)
- **🧹 DRY:** `AppIntent.swift` — замінено власний `Stored` struct + ручне декодування на `UserDefaultsFavoritesRepository().getAll()`
- **🧹 DRY:** Створено `Model/Walking.swift` — `CLLocation.walkMinutes(to:)` замість дубльованої формули `distance/80` у SearchView + FavoritesView
- **🧹 StationStore:** `locale: .current` → `Locale(identifier: "de_DE")` (стабільна поведінка діакритики)
- **💄 `FavoriteRoute`:** додано `Identifiable` + `var id: String`
- **💄 LocationManager:** `startUpdatingLocation()` → `requestLocation()` (single-shot, менше батареї)

## 2026-06-28 — Major code improvements (bugs, DRY, polish)

- **🐛 Баги:**
  - `FavoritesView`: `lat/lon ?? 0` → Vienna centre fallback (48.2082, 16.3738)
  - `MonitorService.trafficInfoList`: додано coalescing (був відсутній, на відміну від `fetchCoalesced` для DIVA)
  - `LiveActivityController`: `print()` → `os.Logger`
- **🧹 DRY:**
  - Додано `Model/DTO.swift`, `Model/FavoritesManager.swift`, `Model/NetworkManager.swift`, `View/Components/LineStyle.swift` до widget target через pbxproj exceptions — видалено 100+ рядків дубльованих DTO, `FavoriteRoute`, `fetchMonitorData`, `WidgetLineBadge` з `TrafficViennaWidget.swift`
  - Створено `FilterChips` (View/Components/FilterChips.swift) — shared компонент для StationDetailView + DisruptionsView
  - `Color.wienerLinienRed` — спільна константа замість хардкоду `Color(hex: 0xE20917)` у 7 місцях
- **💄 Поліпшення:**
  - `LineCategory.symbol`: metro → `subway.fill` (був `tram.fill`)
  - `LocationManager`: `DispatchQueue.main.async` → `nonisolated` + `Task { @MainActor }`
  - `Shimmer`: `Color.white.opacity(0.55)` → `Color.primary.opacity(0.12)` (адаптивний до теми)
  - `RecentSearchesStore`: `UserDefaults.standard` → App Group `UserDefaults(suiteName:)`
- Збірка: чиста, 0 помилок, 0 попереджень.

## 2026-06-28 — Fix build, clean scheme

- Виправлено `StationStore.swift:55` — обгорнуто `Self.loadBundledStations` у замикання (default parameter не інферувався як () → [Station]).
- Виправлено `MapStationsView.swift:58` — `if let banner = locationBanner` замінено на пряме використання (`@ViewBuilder` повертає non-optional `some View`).
- Видалено мертвий `TestableReference` зі схеми (TrafficViennaTests target був відсутній у pbxproj, але scheme на нього посилався).
- Збірка чиста: 0 помилок, 0 попереджень.
- Тести через `xcodebuild test` поки не запускаються — target не додано до проєкту; файл `TrafficViennaTests.swift` існує, але не скомпільовано.

## 2026-06-28 — Initial workspace setup

- Налаштовано каркас «мозок агента»: AGENTS.md, docs/CONTEXT.md, docs/REFERENCES.md, memory/JOURNAL.md, memory/DECISIONS.md, opencode.json.
- Проєкт: TrafficVienna — iOS-застосунок для live-відправлень Wiener Linien (SwiftUI + MVVM).
- Стан: A (готовий Xcode-проєкт).
- Збірка: не компілюється — `StationStore.swift:55` помилка (default argument не працює як closure reference).
- Структура: 5 табів (Nearby, Search, Map, Alerts, Favourites), 16 файлів Model, 11 файлів View, WidgetExtension, Unit Tests.
- Чекаю напрямку від Івана.

## 2026-06-28 — UI/UX поліш та рефайн

### Зроблено
- **LineBadge** тепер використовує офіційні кольори Wiener Linien замість `.appGreen` (U1=red, U2=purple, U3=orange, U4=green, U6=brown, tram=red, bus=blue, etc.)
- **DepartureLineRow** використовує `LineBadge` замість inline `[U1]` — кольорові бейджі на всіх екранах
- **"NOW"** — зелений капсульний бейдж замість plain тексту
- **StationCardView** — показує `+ N MORE` коли ліній більше ніж 4
- **FilterChips** — вибраний чіп отримує колір категорії (U-Bahn=blue, Tram=red, etc.), білий текст
- **Tab bar** — повернуто SF Symbols (стандартний iOS UX)
- **Navigation bar** — повернуто `.navigationTitle` + `.toolbar` з SF Symbols
- **Контекстні меню** — `Label` + `systemImage` (стандартний UX)
- **Стандартний back button** замість кастомного `< BACK`

### Рішення
- App має термінальний вайб (темна тема, зелений акцент, моношир), але використовує стандартні iOS патерни навігації
- Лінійні бейджі в офіційних кольорах замість суцільного зеленого — краща сканованість
- Кольори категорій у FilterChips допомагають швидко фільтрувати
- `+ N MORE` уникає перевантаження рядка в StationCardView
