import CoreLocation
import XCTest
@testable import TrafficVienna

final class TrafficViennaTests: XCTestCase {

    // MARK: - StationStore

    func testLoadStationsNotEmpty() async {
        let store = StationStore()

        XCTAssertEqual(store.loadState, .loaded)
        XCTAssertGreaterThan(store.stations.count, 0)
    }

    func testIndexedStationSearchMatchesCatalogOrder() async {
        let store = StationStore()
        let expected = store.stations.filter {
            $0.name.folding(options: .diacriticInsensitive, locale: .current)
                .replacing("ß", with: "ss")
                .lowercased()
                .trimmingCharacters(in: .whitespacesAndNewlines)
                .localizedStandardContains("schotten")
        }

        XCTAssertEqual(store.stationsSuggestion(matching: "Schotten"), expected)
    }

    func testIndexedStationSearchFoldsDiacritics() async {
        let store = StationStore()

        XCTAssertTrue(
            store.stationsSuggestion(matching: "hutteldorf")
                .contains { $0.name == "Hütteldorf" }
        )
        XCTAssertTrue(
            store.stationsSuggestion(matching: "schonbrunn")
                .contains { $0.name == "Schönbrunn" }
        )
    }

    func testIndexedNearbySearchMatchesFullDistanceScan() async {
        let store = StationStore()
        let center = CLLocation(latitude: 48.2082, longitude: 16.3738)
        let radius = 1_500.0
        let expected = store.stations.filter {
            CLLocation(latitude: $0.lat, longitude: $0.lon)
                .distance(from: center) <= radius
        }

        XCTAssertEqual(
            Set(store.stations(near: center, radiusInMeters: radius)),
            Set(expected)
        )
    }

    // MARK: - RouteMatching

    func testNormalizeTrimsWhitespace() async {
        XCTAssertEqual(RouteMatching.normalize("  Praterstern  "), "praterstern")
    }

    func testNormalizeLowercases() async {
        XCTAssertEqual(RouteMatching.normalize("Leopoldau"), "leopoldau")
    }

    func testNormalizeStripsTrailingU() async {
        XCTAssertEqual(RouteMatching.normalize("Kagran U"), "kagran")
    }

    func testNormalizeStripsTrailingS() async {
        XCTAssertEqual(RouteMatching.normalize("Meidling S"), "meidling")
    }

    func testNormalizeDoesNotStripMidStringU() async {
        XCTAssertEqual(RouteMatching.normalize("Wien Mitte"), "wien mitte")
    }

    func testNormalizeCollapsesInternalWhitespace() async {
        XCTAssertEqual(RouteMatching.normalize("Wien   Mitte"), "wien mitte")
    }

    func testNormalizeFoldsDiacritics() async {
        XCTAssertEqual(RouteMatching.normalize("Franz-Josefs-Bahnhof"), "franz-josefs-bahnhof")
    }

    func testMatchesExact() async {
        XCTAssertTrue(RouteMatching.matches(
            lineName: "U1", towards: "Leopoldau",
            favoriteLine: "U1", favoriteDestination: "Leopoldau"
        ))
    }

    func testMatchesWithTrailingMarker() async {
        XCTAssertTrue(RouteMatching.matches(
            lineName: "U1", towards: "Leopoldau U",
            favoriteLine: "U1", favoriteDestination: "Leopoldau"
        ))
    }

    func testMatchesDifferentLineFails() async {
        XCTAssertFalse(RouteMatching.matches(
            lineName: "U1", towards: "Leopoldau",
            favoriteLine: "U2", favoriteDestination: "Leopoldau"
        ))
    }

    func testMatchesDifferentDestinationFails() async {
        XCTAssertFalse(RouteMatching.matches(
            lineName: "U1", towards: "Leopoldau",
            favoriteLine: "U1", favoriteDestination: "Kagran"
        ))
    }

    // MARK: - DepartureClock

    func testLiveMinutesFallback() async {
        let result = DepartureClock.liveMinutes(realtime: nil, planned: nil, fallback: 42)
        XCTAssertEqual(result, 42)
    }

    func testLiveMinutesFromRealTime() async {
        let future = ISO8601DateFormatter().string(from: Date().addingTimeInterval(300))
        let result = DepartureClock.liveMinutes(realtime: future, planned: nil, fallback: 99)
        XCTAssertEqual(result, 5)
    }

    func testLiveMinutesFromPlanned() async {
        let future = ISO8601DateFormatter().string(from: Date().addingTimeInterval(120))
        let result = DepartureClock.liveMinutes(realtime: nil, planned: future, fallback: 99)
        XCTAssertEqual(result, 2)
    }

    func testLiveMinutesNeverNegative() async {
        let past = ISO8601DateFormatter().string(from: Date().addingTimeInterval(-60))
        let result = DepartureClock.liveMinutes(realtime: nil, planned: past, fallback: 0)
        XCTAssertEqual(result, 0)
    }

    // MARK: - DepartureTime liveMinutes

    func testDepartureTimeLiveMinutesFallback() async {
        let dt = DepartureTime(countdown: 7, timePlanned: nil, timeReal: nil)
        XCTAssertEqual(dt.liveMinutes, 7)
    }

    // MARK: - MonitorService (mock network)

    func testMonitorServiceReturnsCachedResponse() async throws {
        let mock = MockNetworkManager()
        let service = MonitorService(network: mock, cacheTTL: 30)

        let first = try await service.monitor(diva: 60201435)
        let cached = try await service.monitor(diva: 60201435)
        let callCount = await mock.callCount

        XCTAssertEqual(first.data.monitors.count, cached.data.monitors.count)
        XCTAssertEqual(callCount, 1, "Second call should hit cache, not network")
    }

    func testMonitorServiceForceRefreshUsesShorterFairUseWindow() async throws {
        let mock = MockNetworkManager()
        let clock = TestMonitorScheduler()
        let service = MonitorService(network: mock, cacheTTL: 30, scheduler: clock)

        _ = try await service.monitor(diva: 60201435)
        _ = try await service.monitor(diva: 60201435, forceRefresh: true)
        let callsBeforeCooldown = await mock.callCount
        XCTAssertEqual(callsBeforeCooldown, 1)
        await clock.advance(by: 15)

        _ = try await service.monitor(diva: 60201435, forceRefresh: true)
        let callsAfterCooldown = await mock.callCount
        XCTAssertEqual(callsAfterCooldown, 2)
    }

    func testMonitorServiceFallbackToStaleCacheOnNetworkError() async throws {
        let mock = MockNetworkManager()
        let service = MonitorService(network: mock, cacheTTL: 0)

        let current = try await service.monitorSnapshot(diva: 60201435)
        await mock.setShouldFail(true)

        let result = try await service.monitorSnapshot(diva: 60201435)
        XCTAssertFalse(result.response.data.monitors.isEmpty, "Should return stale cache on error")
        XCTAssertTrue(result.isStale)
        XCTAssertEqual(result.updatedAt, current.updatedAt)
    }

    func testTrafficInfoListUsesCache() async throws {
        let mock = MockNetworkManager()
        let service = MonitorService(network: mock, cacheTTL: 30)

        _ = try await service.trafficInfoList()
        _ = try await service.trafficInfoList()
        let callCount = await mock.callCount

        XCTAssertEqual(callCount, 1)
    }

    func testTrafficInfoListForceRefreshBypassesNormalCacheWindow() async throws {
        let mock = MockNetworkManager()
        let service = MonitorService(network: mock, cacheTTL: 30, minRefreshInterval: 0)

        _ = try await service.trafficInfoList()
        _ = try await service.trafficInfoList(forceRefresh: true)
        let callCount = await mock.callCount

        XCTAssertEqual(callCount, 2)
    }

    func testTrafficInfoListCoalescesConcurrentRequests() async throws {
        let mock = MockNetworkManager(delay: .milliseconds(50))
        let service = MonitorService(network: mock, cacheTTL: 0, minInterval: 0)

        async let first = service.trafficInfoList(forceRefresh: true)
        async let second = service.trafficInfoList(forceRefresh: true)
        _ = try await (first, second)

        let callCount = await mock.callCount
        XCTAssertEqual(callCount, 1)
    }

    func testTrafficInfoListFallsBackToStaleCache() async throws {
        let mock = MockNetworkManager()
        let service = MonitorService(network: mock, cacheTTL: 0, minInterval: 0, minRefreshInterval: 0)

        let current = try await service.trafficInfoSnapshot()
        await mock.setShouldFail(true)

        let stale = try await service.trafficInfoSnapshot(forceRefresh: true)
        XCTAssertTrue(stale.infos.isEmpty)
        XCTAssertTrue(stale.isStale)
        XCTAssertEqual(stale.updatedAt, current.updatedAt)
        let callCount = await mock.callCount
        XCTAssertEqual(callCount, 2)
    }

    func testMonitorServiceSpacesNetworkCallsWithInjectedScheduler() async throws {
        let scheduler = TestMonitorScheduler()
        let service = MonitorService(
            network: MockNetworkManager(),
            cacheTTL: 0,
            minInterval: 0.5,
            scheduler: scheduler
        )

        _ = try await service.monitor(diva: 1, forceRefresh: true)
        _ = try await service.monitor(diva: 2, forceRefresh: true)

        let sleeps = await scheduler.sleeps
        XCTAssertEqual(sleeps.count, 1)
        XCTAssertEqual(sleeps.first ?? .nan, 0.5, accuracy: 0.000_001)
    }

    func testMonitorServiceUsesBoundedExponentialRateLimitBackoff() async throws {
        let scheduler = TestMonitorScheduler()
        let network = RateLimitedNetworkManager(failuresBeforeSuccess: 2)
        let service = MonitorService(
            network: network,
            cacheTTL: 0,
            minInterval: 0,
            maxRetries: 2,
            scheduler: scheduler,
            rateLimitDelay: 0.8
        )

        _ = try await service.monitor(diva: 1, forceRefresh: true)

        let sleeps = await scheduler.sleeps
        let callCount = await network.callCount
        XCTAssertEqual(sleeps.count, 2)
        XCTAssertEqual(sleeps.first ?? .nan, 0.8, accuracy: 0.000_001)
        XCTAssertEqual(sleeps.last ?? .nan, 1.6, accuracy: 0.000_001)
        XCTAssertEqual(callCount, 3)
    }

    func testExhaustedRateLimitDelaysTheNextEndpoint() async throws {
        let clock = TestMonitorScheduler()
        let network = RateLimitedNetworkManager(failuresBeforeSuccess: 1)
        let service = MonitorService(network: network, minInterval: 0, maxRetries: 0, scheduler: clock)

        do {
            _ = try await service.monitorSnapshot(diva: 1)
            XCTFail("The first request should exhaust its rate-limit budget")
        } catch MonitorApiError.rateLimited {}

        _ = try await service.trafficInfoSnapshot()
        let waits = await clock.sleeps
        let requestCount = await network.callCount
        XCTAssertEqual(waits, [15])
        XCTAssertEqual(requestCount, 2)
    }

    func testTrafficInfoDecodesFeedCategory() async throws {
        let json = """
        {
          "data": {
            "monitors": [],
            "trafficInfos": [{
              "refTrafficInfoCategoryId": 3,
              "name": "stop-change",
              "title": "Betrieb ab Hirschengasse",
              "description": "Haltestelle verlegt",
              "priority": "1",
              "relatedLines": ["57A"]
            }]
          }
        }
        """

        let response = try JSONDecoder().decode(MonitorResponse.self, from: Data(json.utf8))

        XCTAssertEqual(response.data.trafficInfos?.first?.categoryID, 3)
    }

    // MARK: - LineColors

    func testLineColorsU1() async {
        let color = LineColors.color(for: "U1")
        XCTAssertNotNil(color)
    }

    func testLineCategoryOfU1() async {
        XCTAssertEqual(LineCategory.of("U1"), .metro)
    }

    func testLineCategoryOfS1() async {
        XCTAssertEqual(LineCategory.of("S1"), .sbahn)
    }

    func testLineCategoryOf13A() async {
        XCTAssertEqual(LineCategory.of("13A"), .bus)
    }

    func testLineCategoryOfN25() async {
        XCTAssertEqual(LineCategory.of("N25"), .night)
    }

    func testLineCategoryOfTram() async {
        XCTAssertEqual(LineCategory.of("O"), .tram)
        XCTAssertEqual(LineCategory.of("D"), .tram)
    }

    // MARK: - WidgetDepartureData

    func testWidgetDepartureDataCodable() async {
        let fetchedAt = Date(timeIntervalSince1970: 1_000)
        let data = WidgetDepartureData(
            diva: "60200195",
            lineName: "U1",
            stopName: "Stephansplatz",
            destination: "Leopoldau",
            departures: [2, 5, 12],
            fetchedAt: fetchedAt
        )
        let encoded = try! JSONEncoder().encode(data)
        let decoded = try! JSONDecoder().decode(WidgetDepartureData.self, from: encoded)
        XCTAssertEqual(decoded.lineName, "U1")
        XCTAssertEqual(decoded.diva, "60200195")
        XCTAssertEqual(decoded.departures, [2, 5, 12])
        XCTAssertEqual(decoded.fetchedAt, fetchedAt)
    }

    func testWidgetDepartureDataDecodesLegacyPayload() async throws {
        let legacy = """
        {
          "lineName": "U1",
          "stopName": "Stephansplatz",
          "destination": "Leopoldau",
          "departures": [2, 5, 12]
        }
        """

        let decoded = try JSONDecoder().decode(
            WidgetDepartureData.self,
            from: Data(legacy.utf8)
        )

        XCTAssertNil(decoded.diva)
        XCTAssertNil(decoded.fetchedAt)
        XCTAssertEqual(decoded.departures, [2, 5, 12])
    }

    func testWidgetCountdownProjectionUsesEachRowsFetchTime() async {
        let now = Date(timeIntervalSince1970: 10_000)
        let items = [
            WidgetDepartureData(
                lineName: "U1",
                stopName: "Stephansplatz",
                destination: "Leopoldau",
                departures: [1, 4, 8],
                fetchedAt: now.addingTimeInterval(-120)
            ),
            WidgetDepartureData(
                lineName: "U4",
                stopName: "Schwedenplatz",
                destination: "Heiligenstadt",
                departures: [2, 7],
                fetchedAt: now.addingTimeInterval(-60)
            ),
        ]

        let projected = WidgetCountdownProjection.items(
            items,
            fallbackUpdatedAt: nil,
            at: now
        )

        XCTAssertEqual(projected[0].departures, [2, 6])
        XCTAssertEqual(projected[1].departures, [1, 6])
    }

    func testWidgetDataMergePreservesSelectedOrderAndCachedFailures() async {
        let selected = [
            WidgetRouteKey(lineName: "U4", destination: "Heiligenstadt"),
            WidgetRouteKey(lineName: "U1", destination: "Leopoldau"),
        ]
        let cached = [
            WidgetDepartureData(
                lineName: "U4",
                stopName: "Karlsplatz",
                destination: "Heiligenstadt",
                departures: [5]
            ),
        ]
        let fresh = [
            WidgetDepartureData(
                lineName: "U1",
                stopName: "Stephansplatz",
                destination: "Leopoldau",
                departures: [2]
            ),
        ]

        let merged = WidgetDataMerge.ordered(
            selected: selected,
            fresh: fresh,
            cached: cached
        )

        XCTAssertEqual(merged.map(\.lineName), ["U4", "U1"])
        XCTAssertEqual(merged.map(\.departures), [[5], [2]])
    }

    func testWidgetDataMergeKeepsSameRouteAtDifferentStopsDistinct() async {
        let selected = [
            WidgetRouteKey(diva: "1", lineName: "U1", destination: "Leopoldau"),
            WidgetRouteKey(diva: "2", lineName: "U1", destination: "Leopoldau"),
        ]
        let fresh = [
            WidgetDepartureData(
                diva: "1",
                lineName: "U1",
                stopName: "Karlsplatz",
                destination: "Leopoldau",
                departures: [2]
            ),
            WidgetDepartureData(
                diva: "2",
                lineName: "U1",
                stopName: "Stephansplatz",
                destination: "Leopoldau",
                departures: [4]
            ),
        ]

        let merged = WidgetDataMerge.ordered(
            selected: selected,
            fresh: fresh,
            cached: []
        )

        XCTAssertEqual(merged.map(\.stopName), ["Karlsplatz", "Stephansplatz"])
        XCTAssertEqual(merged.map(\.departures), [[2], [4]])
    }

    func testFavoriteRouteOrderIsSharedAndDeterministic() async {
        let routes = [
            FavoriteRoute(diva: "2", lineName: "U4", destination: "Heiligenstadt"),
            FavoriteRoute(diva: "1", lineName: "U1", destination: "Leopoldau"),
        ]

        XCTAssertEqual(routes.sorted().map(\.lineName), ["U1", "U4"])
    }
}

// MARK: - Mock Network Manager

private actor MockNetworkManager: NetworkManaging {
    private(set) var callCount = 0
    private var shouldFail = false
    private let delay: Duration

    init(shouldFail: Bool = false, delay: Duration = .zero) {
        self.shouldFail = shouldFail
        self.delay = delay
    }

    func setShouldFail(_ shouldFail: Bool) {
        self.shouldFail = shouldFail
    }

    func fetchMonitorData(diva: Int, includeArea: Bool) async throws -> MonitorResponse {
        callCount += 1
        try await waitIfNeeded()
        if shouldFail { throw URLError(.notConnectedToInternet) }
        return mockResponse()
    }

    func fetchTrafficInfoList() async throws -> MonitorResponse {
        callCount += 1
        try await waitIfNeeded()
        if shouldFail { throw URLError(.notConnectedToInternet) }
        return mockResponse()
    }

    func fetchDepartureBatch(divas: [Int]) async throws -> MonitorResponse {
        callCount += 1
        try await waitIfNeeded()
        if shouldFail { throw URLError(.notConnectedToInternet) }
        return mockResponse()
    }

    private func waitIfNeeded() async throws {
        guard delay != .zero else { return }
        try await Task.sleep(for: delay)
    }

    private func mockResponse() -> MonitorResponse {
        let departure = Departure(departureTime: DepartureTime(countdown: 5, timePlanned: nil, timeReal: nil))
        let departures = Departures(departure: [departure])
        let line = Lines(name: "U1", towards: "Leopoldau", departures: departures)
        let attr = Attributes(rbl: 1234)
        let props = Properties(title: "Test Stop", attributes: attr)
        let stop = LocationStop(properties: props, geometry: nil)
        let monitor = Monitor(locationStop: stop, lines: [line])
        let data = DataBlock(monitors: [monitor], trafficInfos: nil)
        return MonitorResponse(data: data)
    }
}

private actor TestMonitorScheduler: MonitorScheduling {
    private var current = Date(timeIntervalSince1970: 1_700_000_000)
    private(set) var sleeps: [TimeInterval] = []

    func now() async -> Date {
        current
    }

    func advance(by seconds: TimeInterval) {
        current = current.addingTimeInterval(seconds)
    }

    func sleep(for duration: Duration) async throws {
        try Task.checkCancellation()
        let components = duration.components
        let interval = Double(components.seconds)
            + Double(components.attoseconds) / 1_000_000_000_000_000_000
        sleeps.append(interval)
        current = current.addingTimeInterval(interval)
    }
}

private actor RateLimitedNetworkManager: NetworkManaging {
    private var failuresRemaining: Int
    private(set) var callCount = 0

    init(failuresBeforeSuccess: Int) {
        failuresRemaining = failuresBeforeSuccess
    }

    func fetchMonitorData(diva: Int, includeArea: Bool) async throws -> MonitorResponse {
        try response()
    }

    func fetchTrafficInfoList() async throws -> MonitorResponse {
        try response()
    }

    func fetchDepartureBatch(divas: [Int]) async throws -> MonitorResponse {
        try response()
    }

    private func response() throws -> MonitorResponse {
        callCount += 1
        if failuresRemaining > 0 {
            failuresRemaining -= 1
            throw MonitorApiError.rateLimited
        }
        return MonitorResponse(data: DataBlock(monitors: [], trafficInfos: []))
    }
}
