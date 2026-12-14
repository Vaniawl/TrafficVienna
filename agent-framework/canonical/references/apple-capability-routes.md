# Apple capability routing

Use the row for the behavior requested or changed. Load its first matching method and
add a second only when it affects the outcome. The IDs match the iOS starter's recipe
catalog when present. Projects that adopted only the agent framework can use this map
without the starter, a recipe, or any additional installation.

Resolve the platform, target, deployment version and selected API availability from
the project's build settings and current SDK. Where a newer API is needed, check
whether an availability guard and a supported alternative meet the requirement.
Use the [primary-source registry](apple-source-registry.md) and the method's matching
reference for exact API, entitlement, account and device requirements.

The verification column names the evidence to obtain for the requested behavior.
Report what actually ran with the revision, destination and result. A build, simulator
fixture, physical hardware test and live service test answer different questions.
Mark unavailable checks NOT RUN with the prerequisite. The recipe catalog is authoritative
for installable recipes and their deployment floors when shipped with the source.

## Interface

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| swiftui-1 | SwiftUI state, navigation, lifecycle, layout or animation | `ios-development`, `ios-testing` | Run changed navigation and loading, empty, error and cancellation states in the app. |
| uikit-2 | UIKit, Objective-C interoperability or SwiftUI bridge | `ios-development`, `ios-testing` | Exercise controller lifecycle, coordinator updates and teardown in the host app. |
| iphone-ipad-3 | iPhone, iPad, adaptive layouts, rotation or multitasking | `apple-experience-design`, `ui-ux-review` | Inspect relevant compact and regular widths and preserve user state during resize. |
| localization | String Catalogs, plurals, regional formatting, text expansion or RTL | `app-localization`, `ios-testing` | Build catalogs and launch target languages, including plurals and right-to-left layout where supported. |
| planned-5 | VoiceOver, Dynamic Type, Reduce Motion, contrast, focus or accessible actions | `ios-quality`, `ui-ux-review` | Audit affected screens and complete the primary action with the relevant assistive technology or settings. |
| design-system | Semantic colors, dark appearance or design system | `apple-experience-design`, `ui-ux-review` | Inspect affected states in appearance variants and with the adopted tokens. |

## Data and networking

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| local-data | SwiftData, Core Data, SQLite, on-device data or migration | `apple-data-sync`, `ios-testing` | Open a previous-version store, preserve user records, reopen, and verify failure recovery. |
| keychain | Keychain, credential storage or secure token lifetime | `security-review`, `ios-testing` | Exercise read/write/logout with a signed target where required and the actual access-group/device-lock configuration. |
| networking | URLSession, HTTP, streaming, caching, timeouts or session refresh | `ios-development`, `ios-testing` | Use controlled responses for cancellation, timeout, invalid data and authentication recovery. Check cache policy under relaunch. |
| supabase | Supabase REST data, scoped client access or row-level security | `security-review`, `ios-testing` | Check allowed and denied reads with fixtures. Verify grants and row-level security before using a live backend. |
| planned-10 | Offline writes, retries, reconciliation or sync conflicts | `apple-data-sync`, `ios-testing` | Interrupt and resume work. Assert duplicate handling and resolution with persisted pending state. |
| cloudkit | iCloud, CloudKit, container schema or multiple-device sync | `apple-data-sync`, `apple-platform-capabilities` | Verify the selected container and environment with test accounts. Exercise account changes and offline recovery. Check conflicts if the product writes or syncs. |
| planned-12 | File importer/exporter, documents, file coordination or sandbox access | `ios-development`, `security-review` | Open and save through the system picker. Check cancellation, unavailable files and scoped access. |

## Authentication and payments

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| authentication | Sign in with Apple, account linking or revocation | `apple-platform-capabilities`, `security-review` | Exercise success, cancellation and revocation with the intended Apple configuration and test identity. |
| storekit | StoreKit, in-app purchases, restore, refunds or subscriptions | `storekit-monetization`, `ios-testing` | Prove buy, pending, restore and revocation with StoreKit Testing as applicable. Verify any live product or server path separately. |
| apple-pay-15 | Apple Pay, PassKit merchant checkout or payment handoff | `apple-platform-capabilities`, `security-review` | Verify merchant configuration, intended test transaction, cancellation and unavailable checkout. |
| passkeys-16 | Passkeys, AuthenticationServices or WebAuthn integration | `apple-platform-capabilities`, `security-review` | Use the configured domain and test account for registration, authentication and recovery. |

## System integration

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| widgetkit | Widget, timeline, placeholder or widget navigation | `apple-platform-capabilities`, `ios-testing` | Confirm the embedded target and inspect its relevant widget families, stale content and tap routing. |
| live-activities | Live Activity, ActivityKit, Dynamic Island or lock-screen surface | `apple-platform-capabilities`, `ios-testing` | Start, update and end an activity with the product's widget presentation. Verify actual push updates separately if requested. |
| app-intents | App Intents, Shortcuts or parameterized system actions | `apple-platform-capabilities`, `security-review` | Invoke the approved exposed action with valid, invalid and, where applicable, unauthorized input. Check cold execution. |
| push-notifications | APNs registration, remote notifications or notification actions | `apple-platform-capabilities`, `ios-testing` | Exercise allow/deny and cold/warm notification routing. Use the intended APNs environment for remote delivery claims. |
| planned-21 | BackgroundTasks, background transfer or lifecycle scheduling | `apple-platform-capabilities`, `ios-testing` | Check simulated handling and expiration, then observe applicable scheduling on the device. Preserve resumable state. |
| navigation | Universal links, custom schemes, associated domains or deep links | `apple-platform-capabilities`, `security-review` | Cover cold/warm delivery, invalid destinations and auth continuation. Verify the hosted association if claiming universal-link delivery. |
| share-extension-23 | Share Extension or other separate process target | `apple-platform-capabilities`, `ios-testing` | Invoke from a real host app with supported, unsupported and cancelled input. |
| app-groups-24 | App Groups, shared container or access group entitlements | `apple-platform-capabilities`, `apple-signing-distribution` | Check both targets' effective entitlements and read/write behavior across the process boundary. |
| carplay-25 | CarPlay app, scene, template or automotive integration | `apple-platform-capabilities`, `ios-testing` | Confirm allowed category and entitlement, exercise connection changes, and verify device/vehicle behavior as applicable. |
| watch-companion-26 | Watch companion, WatchConnectivity or shared state | `apple-platform-capabilities`, `ios-testing` | Exercise the paired targets, delivery after reconnect and mismatched app versions as applicable. |
| siri-27 | Siri, Spotlight, Core Spotlight or system search | `apple-platform-capabilities`, `security-review` | Invoke the signed-in system surface, check navigation and remove protected state on logout. |

## Device frameworks

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| planned-28 | Camera, photo capture, PhotosPicker or media library | `apple-platform-capabilities`, `ios-quality` | Verify capture on suitable hardware and denied or limited library access where applicable. |
| planned-29 | Document scanning, barcode, QR, Vision or VisionKit | `apple-platform-capabilities`, `ios-testing` | Use known fixtures for recognition and a supported device for camera capture, cancel and unavailable states. |
| planned-30 | Audio, AVFoundation, media playback, recording or AirPlay | `apple-platform-capabilities`, `ios-observability` | Check the supported device routes, interruptions, background transition and resource usage. |
| planned-31 | Core Location, MapKit, maps, geofencing or accuracy | `apple-platform-capabilities`, `ios-quality` | Validate mock routes separately from actual consent, reduced accuracy and background delivery. |
| bluetooth-32 | Core Bluetooth, BLE, accessory pairing or disconnect | `apple-platform-capabilities`, `ios-testing` | Use the target accessory for allow/deny, disconnect and reconnect with an interrupted operation. |
| nfc-33 | Core NFC or tag reading | `apple-platform-capabilities`, `ios-testing` | Use a supported device and tag to verify cancellation, unsupported input and the selected entitlement. |
| planned-34 | Face ID, Touch ID or LocalAuthentication | `security-review`, `ios-testing` | Exercise failure and fallback with simulated states, then verify the intended device behavior when needed. |
| healthkit-35 | HealthKit, health permissions or sample handling | `apple-platform-capabilities`, `security-review` | Verify the signed target with test data, partial or unavailable access, and data handling. |
| homekit-36 | HomeKit, Matter through Apple Home or accessory control | `apple-platform-capabilities`, `ios-testing` | Use a configured test home/accessory for consent, offline and unavailable behavior. |
| arkit-37 | ARKit, RealityKit or camera tracking | `apple-platform-capabilities`, `ios-quality` | Test supported hardware, permission and tracking loss or an unsupported device. |
| core-ml-foundation-models-38 | Core ML, Foundation Models or on-device model availability | `apple-platform-capabilities`, `ios-observability` | Test the chosen model on supported hardware. Measure task latency and inspect unavailable-model recovery. |

## Quality, delivery and operations

| Catalog ID | Request or changed surface | Methods | Representative verification |
| --- | --- | --- | --- |
| unit-ui-39 | Swift Testing, XCTest, UI tests, flaky tests or test plans | `ios-testing`, `debug-systematically` | Run the affected test, include a failure path and inspect the test-result artifact when applicable. |
| logging | OSLog, Instruments, memory, battery or hangs | `ios-observability`, `ios-quality` | Inspect event privacy. Measure equivalent input before and after with the instrument named. |
| analytics | Consent, event selection or local aggregate counts | `product-measurement`, `security-review` | Verify initial gate, explicit consent, minimal event shape and revocation with data removal. Check any storage or transfer added by the product. |
| crash-reporting | MetricKit crash diagnostics, handling or triage | `ios-observability`, `ios-quality` | Check start and stop behavior and retained data. Verify actual device delivery separately and use matching symbols if the product retains call stacks. |
| privacy-manifest-41 | Privacy Manifest, SDK disclosures, privacy labels or usage strings | `security-review`, `ios-quality` | Inspect the built product, actual data flow, affected SDKs and permission-denied behavior. |
| ci-42 | CI, build schemes, release versions, SwiftPM or runner setup | `apple-signing-distribution`, `ios-testing` | Run actual affected targets. Report local and hosted checks separately and inspect hosted steps before calling them green. |
| planned-43 | Certificates, provisioning, `.xcarchive`, entitlements or dSYMs | `apple-signing-distribution`, `release-readiness` | Verify the actual signed archive's identity, effective entitlements and symbols. Report missing signing setup as NOT RUN. |
| testflight-44 | TestFlight, App Store Connect, App Review or phased delivery | `apple-signing-distribution`, `release-readiness` | Verify the exact candidate and release metadata. Treat processing, external distribution and publication as separately authorized actions. |

## Other Apple SDKs and tasks

Route frameworks outside the recipe catalog by their actual effect. For new frameworks
or extensions, start with `apple-platform-capabilities` and its specialized-frameworks
reference, then verify the current primary documentation for the framework, products and OS.
For changes limited to architecture or concurrency use `ios-development` and its Swift
concurrency guidance. Apply `architecture-review` for changed ownership or public contracts.
For native macOS or Catalyst use `macos-development` and confirm which platform the target runs.
For accessibility, profiling, localization, data or release concerns in any of those tasks,
add only the corresponding method above. Carry unknown support and unavailable runtime
verification explicitly until the project has the requisite source, service or device.
