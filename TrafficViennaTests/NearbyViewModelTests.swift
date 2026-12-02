import CoreLocation
import XCTest
@testable import TrafficVienna

@MainActor
final class NearbyViewModelTests: XCTestCase {
    func testLoadSortsNearbyStationsAndPublishesSnapshotFreshness() async {
        let location = CLLocation(latitude: 48.2082, longitude: 16.3738)
        let updatedAt = Date.now.addingTimeInterval(-30)
        let stations = [
            Station(id: 2, diva: 202, name: "Farther", lat: 48.2100, lon: 16.3738),
            Station(id: 1, diva: 101, name: "Closer", lat: 48.2083, lon: 16.3738),
        ]
        let monitor = NearbyMonitorProvider(updatedAt: updatedAt, isStale: true)
        let viewModel = NearbyViewModel(
            store: NearbyStationStore(stations: stations),
            location: NearbyLocationProvider(userLocation: location),
            service: monitor
        )

        await viewModel.load(force: true)
        let requestedDivas = await monitor.requestedDivas

        XCTAssertEqual(viewModel.items.map(\.id), [1, 2])
        for item in viewModel.items {
            guard case .loaded(let rows, let timestamp, let isStale) = item.departures else {
                return XCTFail("Expected a loaded station")
            }
            XCTAssertEqual(timestamp, updatedAt)
            XCTAssertTrue(isStale)
            XCTAssertEqual(rows.map(\.minutes), [[3]])
        }
        XCTAssertEqual(requestedDivas, [101, 202])
    }

    func testLoadWithoutLocationClearsItemsWithoutRequestingNetwork() async {
        let monitor = NearbyMonitorProvider()
        let viewModel = NearbyViewModel(
            store: NearbyStationStore(stations: [
                Station(id: 1, diva: 101, name: "Test", lat: 48.2083, lon: 16.3738),
            ]),
            location: NearbyLocationProvider(userLocation: nil),
            service: monitor
        )

        await viewModel.load()
        let requestedDivas = await monitor.requestedDivas

        XCTAssertTrue(viewModel.items.isEmpty)
        XCTAssertTrue(requestedDivas.isEmpty)
        XCTAssertFalse(viewModel.isLoading)
    }

    func testLoadWithNoNearbyStationsDoesNotRequestNetwork() async {
        let monitor = NearbyMonitorProvider()
        let viewModel = NearbyViewModel(
            store: NearbyStationStore(stations: []),
            location: NearbyLocationProvider(
                userLocation: CLLocation(latitude: 48.2082, longitude: 16.3738)
            ),
            service: monitor
        )

        await viewModel.load()
        let requestedDivas = await monitor.requestedDivas

        XCTAssertTrue(viewModel.items.isEmpty)
        XCTAssertTrue(requestedDivas.isEmpty)
        XCTAssertFalse(viewModel.isLoading)
    }

    func testSuccessfulEmptyResponseIsNotLoadingOrUnavailable() async {
        let center = CLLocation(latitude: 48.2082, longitude: 16.3738)
        let viewModel = NearbyViewModel(
            store: NearbyStationStore(stations: [
                Station(id: 1, diva: 101, name: "Test", lat: 48.2083, lon: 16.3738),
            ]),
            location: NearbyLocationProvider(userLocation: center),
            service: NearbyMonitorProvider(hasDepartures: false)
        )
        await viewModel.load()
        guard case .loaded(let rows, _, false) = viewModel.items.first?.departures else {
            return XCTFail("A successful empty feed must be a settled state")
        }
        XCTAssertTrue(rows.isEmpty)
        XCTAssertFalse(viewModel.isLoading)
    }

    func testMissingFeedCanRecoverWithManualRefresh() async {
        let center = CLLocation(latitude: 48.2082, longitude: 16.3738)
        let monitor = NearbyMonitorProvider(shouldFail: true)
        let viewModel = NearbyViewModel(
            store: NearbyStationStore(stations: [
                Station(id: 1, diva: 101, name: "Test", lat: 48.2083, lon: 16.3738),
            ]),
            location: NearbyLocationProvider(userLocation: center),
            service: monitor
        )
        await viewModel.load()
        guard case .unavailable = viewModel.items.first?.departures else {
            return XCTFail("A missing station response must offer recovery")
        }
        await monitor.recover()
        await viewModel.load(force: true)
        guard case .loaded(let rows, _, false) = viewModel.items.first?.departures else {
            return XCTFail("Manual refresh should recover the station")
        }
        XCTAssertEqual(rows.count, 1)
    }

    func testProjectionRanksDistinctRoutesAndDropsExpiredDepartures() async {
        let now = Date(timeIntervalSince1970: 1_700_000_000)
        func line(_ name: String, _ destination: String, _ countdown: Int, planned: Date? = nil) -> Lines {
            Lines(name: name, towards: destination, departures: Departures(departure: [
                Departure(departureTime: DepartureTime(
                    countdown: countdown,
                    timePlanned: planned?.ISO8601Format(),
                    timeReal: nil
                ))
            ]))
        }
        let stop = LocationStop(properties: Properties(title: "Test", attributes: Attributes(rbl: 101)), geometry: nil)
        let monitor = Monitor(locationStop: stop, lines: [
            line("D", "East", 9),
            line("U1", "North", 5),
            line("U1", "North", 3),
            line("U1", "South", 4),
            line("U3", "West", 0, planned: now.addingTimeInterval(-20)),
            line("U4", "West", 2),
        ])
        let snapshot = MonitorSnapshot(
            response: MonitorResponse(data: DataBlock(monitors: [monitor], trafficInfos: nil)),
            updatedAt: now.addingTimeInterval(-60),
            isStale: true
        )
        let rows = NearbyViewModel.departureRows(from: snapshot, at: now)
        XCTAssertEqual(rows.map(\.destination), ["West", "North", "South", "East"])
        XCTAssertEqual(rows.map(\.minutes), [[1], [2], [3], [8]])
        XCTAssertTrue(rows.allSatisfy { !$0.isLive })
    }

}

@MainActor
private final class NearbyLocationProvider: LocationProviding {
    let userLocation: CLLocation?

    init(userLocation: CLLocation?) {
        self.userLocation = userLocation
    }
}

@MainActor
private final class NearbyStationStore: StationStoring {
    let stations: [Station]
    let loadState: StationCatalogState = .loaded

    init(stations: [Station]) {
        self.stations = stations
    }

    func diva(forExact name: String) -> Int? {
        stations.first { $0.name == name }?.diva
    }

    func stationsSuggestion(matching query: String) -> [Station] {
        stations.filter { $0.name.localizedStandardContains(query) }
    }

    func reload() {}

    func stations(near location: CLLocation, radiusInMeters radius: Double) -> [Station] {
        stations.filter { station in
            CLLocation(latitude: station.lat, longitude: station.lon).distance(from: location) <= radius
        }
    }
}

private actor NearbyMonitorProvider: MonitorProviding {
    private(set) var requestedDivas: [Int] = []
    private let updatedAt: Date
    private let isStale: Bool

    private let hasDepartures: Bool
    private var shouldFail: Bool

    init(updatedAt: Date = .now, isStale: Bool = false, hasDepartures: Bool = true, shouldFail: Bool = false) {
        self.updatedAt = updatedAt
        self.isStale = isStale
        self.hasDepartures = hasDepartures
        self.shouldFail = shouldFail
    }

    func recover() { shouldFail = false }

    func monitor(diva: Int, forceRefresh: Bool) async throws -> MonitorResponse {
        try await monitorSnapshot(diva: diva, forceRefresh: forceRefresh).response
    }

    func monitorSnapshot(diva: Int, forceRefresh: Bool) async throws -> MonitorSnapshot {
        requestedDivas.append(diva)
        if shouldFail { throw URLError(.notConnectedToInternet) }
        let line = Lines(
            name: "U1",
            towards: "Leopoldau",
            departures: Departures(departure: [
                Departure(departureTime: DepartureTime(countdown: 3, timePlanned: nil, timeReal: nil)),
            ])
        )
        let stop = LocationStop(
            properties: Properties(title: "Test", attributes: Attributes(rbl: diva)),
            geometry: nil
        )
        return MonitorSnapshot(
            response: MonitorResponse(
                data: DataBlock(monitors: [Monitor(locationStop: stop, lines: hasDepartures ? [line] : [])], trafficInfos: nil)
            ),
            updatedAt: updatedAt,
            isStale: isStale
        )
    }
}
