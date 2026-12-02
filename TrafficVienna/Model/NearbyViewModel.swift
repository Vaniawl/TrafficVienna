import Foundation
import CoreLocation
import Observation

@MainActor
@Observable
final class NearbyViewModel {
    struct Item: Identifiable {
        enum Departures {
            case notSupported
            case loading
            case unavailable
            case loaded(rows: [StationDepartureGroup], updatedAt: Date, isStale: Bool)
        }

        let station: Station
        let distance: Double
        var departures: Departures = .loading

        var id: Int { station.id }
        var walkMinutes: Int { max(1, Int((distance / walkingSpeed).rounded())) }
    }

    private(set) var items: [Item] = []
    private(set) var isLoading = false
    @ObservationIgnored private var loadGeneration = 0

    private let store: StationStoring
    private let location: LocationProviding
    private let service: MonitorProviding
    private let radius: Double = 500
    private let maxStations = 8

    init(
        store: StationStoring,
        location: LocationProviding,
        service: MonitorProviding = MonitorService.shared
    ) {
        self.store = store
        self.location = location
        self.service = service
    }

    var hasLocation: Bool { location.userLocation != nil }

    private func rebuildList() {
        guard let location = location.userLocation else {
            items = []
            return
        }
        let previous = Dictionary(uniqueKeysWithValues: items.map { ($0.id, $0.departures) })
        items = store.stations(near: location, radiusInMeters: radius)
            .map { (station: $0, distance: CLLocation(latitude: $0.lat, longitude: $0.lon).distance(from: location)) }
            .sorted { ($0.distance, $0.station.id) < ($1.distance, $1.station.id) }
            .prefix(maxStations)
            .map { station, distance in
                Item(
                    station: station,
                    distance: distance,
                    departures: station.diva == nil ? .notSupported : previous[station.id] ?? .loading
                )
            }
    }

    func load(force: Bool = false) async {
        guard !Task.isCancelled, !force || !isLoading else { return }
        loadGeneration += 1
        let generation = loadGeneration
        rebuildList()
        let divas = items.compactMap(\.station.diva)
        isLoading = !divas.isEmpty
        guard isLoading else { return }
        defer {
            if generation == loadGeneration { isLoading = false }
        }

        let snapshots = await service.departureSnapshots(divas: divas, forceRefresh: force)
        guard generation == loadGeneration, !Task.isCancelled else { return }
        let now = Date.now
        items = items.map { item in
            var item = item
            guard let diva = item.station.diva else { return item }
            if let snapshot = snapshots[diva] {
                item.departures = .loaded(
                    rows: Self.departureRows(from: snapshot, at: now),
                    updatedAt: snapshot.updatedAt,
                    isStale: snapshot.isStale
                )
            } else {
                item.departures = .unavailable
            }
            return item
        }
    }

    static func departureRows(from snapshot: MonitorSnapshot, at now: Date) -> [StationDepartureGroup] {
        let elapsed = max(0, Int(now.timeIntervalSince(snapshot.updatedAt) / 60))
        var nextByRoute: [StationDepartureID: StationDepartureGroup] = [:]
        for monitor in snapshot.response.data.monitors {
            for line in monitor.lines {
                for departure in line.departures.departure {
                    let time = departure.departureTime
                    let minutes: Int
                    if let instant = DepartureClock.instant(realtime: time.timeReal, planned: time.timePlanned) {
                        let remaining = instant.timeIntervalSince(now)
                        guard remaining >= 0 else { continue }
                        minutes = Int(ceil(remaining / 60))
                    } else {
                        guard time.countdown >= elapsed else { continue }
                        minutes = time.countdown - elapsed
                    }
                    let row = StationDepartureGroup(
                        line: line.name,
                        destination: line.towards,
                        minutes: [minutes],
                        isLive: !snapshot.isStale && time.timeReal != nil
                    )
                    if let existing = nextByRoute[row.id],
                       let previousMinutes = existing.minutes.first,
                       previousMinutes < minutes || (previousMinutes == minutes && existing.isLive) { continue }
                    nextByRoute[row.id] = row
                }
            }
        }
        return Array(nextByRoute.values.sorted {
            ($0.minutes.first ?? .max, $0.line, $0.destination)
                < ($1.minutes.first ?? .max, $1.line, $1.destination)
        }.prefix(4))
    }
}
