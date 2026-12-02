import Foundation
import Observation
import SwiftUI

@MainActor
@Observable
final class FavoritesListViewModel {
    private(set) var items: [FavoriteWithDeparture] = []
    private(set) var stations: [FavoriteStation] = []
    private(set) var isLoading = false
    private(set) var featuredDeparture: FeaturedDeparture?

    private let service: MonitorProviding
    private let favoritesRepo: FavoritesRepository
    private let stationsRepo: FavoriteStationsStoring
    private let widgetSync: WidgetSyncing

    init(
        service: MonitorProviding = MonitorService.shared,
        favoritesRepo: FavoritesRepository = UserDefaultsFavoritesRepository(),
        stationsRepo: FavoriteStationsStoring = UserDefaultsFavoriteStationsRepository(),
        widgetSync: WidgetSyncing = WidgetSyncManager()
    ) {
        self.service = service
        self.favoritesRepo = favoritesRepo
        self.stationsRepo = stationsRepo
        self.widgetSync = widgetSync
    }

    var isEmpty: Bool {
        items.isEmpty && stations.isEmpty
    }

    func loadStations() {
        stations = stationsRepo.all()
    }

    func containsStation(id: Int) -> Bool {
        stations.contains { $0.id == id }
    }

    func toggleStation(_ station: FavoriteStation) {
        stationsRepo.toggle(station)
        loadStations()
    }

    func removeStation(id: Int) {
        stationsRepo.remove(id: id)
        loadStations()
    }

    func moveStations(fromOffsets: IndexSet, toOffset: Int) {
        stations.move(fromOffsets: fromOffsets, toOffset: toOffset)
        stationsRepo.setOrder(stations)
    }

    func loadFavorites(forceRefresh: Bool = false) async {
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }

        // If a favourite changes during a fetch, re-read before publishing so the
        // old result cannot resurrect a removed route (including in the widget).
        var shouldForce = forceRefresh
        while !Task.isCancelled {
            let routes = favoritesRepo.getAll().sorted()
            let divas = routes.compactMap { Int($0.diva) }
            let snapshots = await service.departureSnapshots(divas: divas, forceRefresh: shouldForce)
            shouldForce = false
            guard !Task.isCancelled else { return }
            guard Set(routes) == Set(favoritesRepo.getAll()) else { continue }

            items = routes.map { route in
                makeItem(for: route, snapshot: Int(route.diva).flatMap { snapshots[$0] })
            }
            updateFeaturedDeparture()
            syncWidget()
            return
        }
    }

    func refresh(_ route: FavoriteRoute) async {
        guard !isLoading, let diva = Int(route.diva) else { return }
        let snapshots = await service.departureSnapshots(divas: [diva], forceRefresh: true)
        guard !Task.isCancelled, !isLoading else { return }
        guard let index = items.firstIndex(where: { $0.route == route }) else { return }
        items[index] = makeItem(for: route, snapshot: snapshots[diva])
        updateFeaturedDeparture()
        syncWidget()
    }

    func remove(_ route: FavoriteRoute) {
        favoritesRepo.toggle(diva: route.diva, lineName: route.lineName, destination: route.destination)
        items.removeAll { $0.route == route }
        updateFeaturedDeparture()
        syncWidget()
    }

    private func makeItem(for favorite: FavoriteRoute, snapshot: MonitorSnapshot?) -> FavoriteWithDeparture {
        guard let snapshot,
              let platform = snapshot.response.data.monitors.first(where: { monitor in
                  monitor.lines.contains { matches($0, favorite: favorite) }
              }),
              let line = platform.lines.first(where: { matches($0, favorite: favorite) })
        else {
            return unavailableItem(for: favorite)
        }

        let departures = line.departures.departure.prefix(7).map { departure in
            let time = departure.departureTime
            return DepartureInfo(
                countdown: time.countdown,
                planned: time.timePlanned ?? "",
                real: time.timeReal,
                isRealtime: time.timeReal != nil
            )
        }
        return FavoriteWithDeparture(
            route: favorite,
            stopName: platform.locationStop.properties.title,
            departures: departures,
            state: snapshot.isStale ? .cached : .available
        )
    }

    private func matches(_ line: Lines, favorite: FavoriteRoute) -> Bool {
        RouteMatching.matches(
            lineName: line.name,
            towards: line.towards,
            favoriteLine: favorite.lineName,
            favoriteDestination: favorite.destination
        )
    }

    private func unavailableItem(for route: FavoriteRoute) -> FavoriteWithDeparture {
        FavoriteWithDeparture(route: route, stopName: "", departures: [], state: .unavailable)
    }

    private func updateFeaturedDeparture() {
        featuredDeparture = items
            .filter { $0.state != .unavailable }
            .compactMap { item -> FeaturedDeparture? in
                guard let departure = item.departures
                    .filter({ $0.liveMinutes >= 0 })
                    .min(by: { $0.liveMinutes < $1.liveMinutes })
                else { return nil }

                return FeaturedDeparture(
                    route: item.route,
                    stopName: item.stopName,
                    departure: departure,
                    state: item.state
                )
            }
            .min { lhs, rhs in
                if lhs.departure.liveMinutes == rhs.departure.liveMinutes {
                    lhs.route < rhs.route
                } else {
                    lhs.departure.liveMinutes < rhs.departure.liveMinutes
                }
            }
    }

    private func syncWidget() {
        let fetchedAt = Date.now
        let widgetItems = items
            .filter { $0.state != .unavailable }
            .prefix(3)
            .map { favorite in
                WidgetDepartureData(
                    diva: favorite.route.diva,
                    lineName: favorite.route.lineName,
                    stopName: favorite.stopName,
                    destination: favorite.route.destination,
                    departures: favorite.departures.prefix(3).map(\.liveMinutes),
                    fetchedAt: fetchedAt
                )
            }
        widgetSync.save(Array(widgetItems))
    }
}
