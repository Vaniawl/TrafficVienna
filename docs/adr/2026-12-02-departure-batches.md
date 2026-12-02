# Use departure-only batches for Nearby and Favourites

**Decision.** Keep networking inside the existing `MonitorService` actor.
Nearby and Favourites use one monitor request for up to eight distinct stop
DIVAs, using repeated `diva` parameters and `aArea=1`. Larger sets are chunked.
Group returned platforms by `locationStop.properties.name` (DIVA), not the
localized title, platform RBL, or response order. Identical and overlapping
loads reuse per-stop in-flight work. Retain at most 64 departure snapshots.

**Why.** Sequential per-stop calls repeated transport overhead and split one
screen's data into several refreshes. An independent request per card is worse:
it increases pressure on the public API without improving attribution.
Replacing the DIVA catalogue with a new RBL mapping would add a data ingestion
and maintenance dependency without a proven need.

The [operator documentation](https://data.wien.gv.at/pdf/wienerlinien-echtzeitdaten-dokumentation.pdf)
describes repeated platform IDs and the returned DIVA field; repeated DIVA with
`aArea=1` was verified against the live API on 2 December 2026. A request
covering eight stops around Stephansplatz returned HTTP 200, message code 1,
and 20 platforms for seven of the stops. The omitted stop, Plankengasse
(60201022), returned HTTP 200, code 1, and an empty monitor array when queried
individually. An explicitly empty array is valid; a missing array, provider
error, or failed HTTP request is not. Failures keep available cache entries
marked as saved data and do not trigger a retry for each stop separately.

**Compatibility.** Single-station detail requests still fetch their own alerts.
A detail cache entry may supply departure rows, but a departure-only response
cannot populate the detail cache. The existing widget refresh process, public
endpoints, on-device storage, and permissions are unchanged.

**Request timing.** Normal reads reuse a 30-second app cache; manual reads reuse
successful results younger than 15 seconds. HTTP 429 and Wiener Linien code 316
share one bounded exponential cooldown across app endpoints. This reduces
reload bursts and reflects the same-stop polling guidance in the [city dataset
notice](https://www.data.gv.at/datasets/cfba4373-a654-3e0b-80f8-348738169f95?locale=de).
It does not enforce a global 15-second interval across unrelated endpoints,
the extension process, or devices sharing an IP address.

**Rollback.** Revert the feature commit(s); there is no persisted cache or
schema migration to reverse.
