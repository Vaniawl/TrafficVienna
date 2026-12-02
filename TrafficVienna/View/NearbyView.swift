import SwiftUI
import CoreLocation
import MapKit

struct NearbyView: View {
    @State private var vm: NearbyViewModel
    @ObservedObject private var locationManager: LocationManager
    @Bindable private var favoritesViewModel: FavoritesListViewModel
    @Bindable private var disruptionsViewModel: DisruptionsViewModel
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.openURL) private var openURL
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let onShowFavourites: () -> Void
    private let onShowAlerts: () -> Void

    init(
        store: StationStore,
        locationManager: LocationManager,
        favoritesViewModel: FavoritesListViewModel,
        disruptionsViewModel: DisruptionsViewModel,
        onShowFavourites: @escaping () -> Void,
        onShowAlerts: @escaping () -> Void
    ) {
        _vm = State(initialValue: NearbyViewModel(store: store, location: locationManager))
        _locationManager = ObservedObject(wrappedValue: locationManager)
        _favoritesViewModel = Bindable(wrappedValue: favoritesViewModel)
        _disruptionsViewModel = Bindable(wrappedValue: disruptionsViewModel)
        self.onShowFavourites = onShowFavourites
        self.onShowAlerts = onShowAlerts
    }

    var body: some View {
        stationList
        .navigationTitle("Nearby")
        .toolbar {
            if vm.hasLocation && !vm.items.isEmpty {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { await vm.load(force: true) }
                    } label: {
                        if vm.isLoading {
                            ProgressView().controlSize(.small)
                                .accessibilityLabel("Refreshing departures")
                        } else {
                            Image(systemName: "arrow.clockwise")
                        }
                    }
                    .disabled(vm.isLoading)
                    .accessibilityLabel("Refresh departures")
                }
            }
        }
        .task(id: refreshContext) {
            guard scenePhase == .active else { return }
            await vm.load(force: false)
            guard vm.hasLocation, !vm.items.isEmpty else { return }

            while !Task.isCancelled {
                do {
                    try await Task.sleep(for: .seconds(60))
                } catch {
                    return
                }
                await vm.load(force: false)
                guard vm.hasLocation, !vm.items.isEmpty else { return }
            }
        }
        .background(DesignColor.background)
    }

    private var stationList: some View {
        ScrollView {
            LazyVStack(spacing: Spacing.md) {
                if let featuredDeparture = favoritesViewModel.featuredDeparture {
                    FavoriteNextDepartureCard(
                        item: featuredDeparture,
                        action: onShowFavourites
                    )
                    .transition(Motion.stateTransition(reduceMotion: reduceMotion))
                }

                ServiceStatusCard(
                    status: disruptionsViewModel.dashboardStatus,
                    action: onShowAlerts
                )
                .transition(Motion.stateTransition(reduceMotion: reduceMotion))
                .animation(
                    Motion.quick(reduceMotion: reduceMotion),
                    value: disruptionsViewModel.dashboardStatus
                )

                if !favoritesViewModel.stations.isEmpty {
                    FavoriteStationsQuickAccessView(stations: favoritesViewModel.stations)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }

                switch dashboardState {
                case .locationDenied:
                    NearbyStatusCard(
                        icon: "location.slash",
                        title: "Location is off",
                        message: "Allow location access in Settings to see stops near you.",
                        actionTitle: "Open Settings",
                        action: openSettings
                    )
                    .accessibilityIdentifier("nearby-status-card")
                case .permissionRequired:
                    NearbyStatusCard(
                        icon: "location",
                        title: "Find stops near you",
                        message: "Allow location access to see live departures around you.",
                        actionTitle: "Allow location",
                        action: locationManager.requestLocationIfNeeded
                    )
                    .accessibilityIdentifier("nearby-status-card")
                case .locating:
                    NearbyStatusCard(
                        icon: nil,
                        title: "Locating you…",
                        message: "Use your location to show the closest stops.",
                        actionTitle: nil,
                        action: nil
                    )
                    .accessibilityIdentifier("nearby-status-card")
                case .noStations:
                    NearbyStatusCard(
                        icon: "tram.fill",
                        title: "No stops nearby",
                        message: "There are no stations within 500 meters.",
                        actionTitle: "Refresh",
                        action: refresh
                    )
                    .accessibilityIdentifier("nearby-status-card")
                case .stations:
                    nearbyStationsHeader

                    ForEach(vm.items) { item in
                        NavigationLink {
                            StationDetailView(station: item.station)
                        } label: {
                            StationCardView(item: item)
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("nearby-station-\(item.id)")
                        .contextMenu {
                            let station = item.station
                            let isFav = favoritesViewModel.containsStation(id: station.id)

                            Button {
                                favoritesViewModel.toggleStation(FavoriteStation(station))
                            } label: {
                                Label(
                                    isFav ? "Remove station from favourites" : "Add station to favourites",
                                    systemImage: isFav ? "star.slash" : "star"
                                )
                            }

                            ShareLink(item: stationShareText(station))

                            Button {
                                openInMaps(station)
                            } label: {
                                Label("Open in Maps", systemImage: "map")
                            }
                        }
                    }
                }
            }
            .padding(.horizontal, horizontalSizeClass == .regular ? Spacing.xxxl : Spacing.md)
            .padding(.top, Spacing.sm)
            .padding(.bottom, Spacing.xxl)
        }
        .refreshable { await vm.load(force: true) }
        .animation(
            Motion.standard(reduceMotion: reduceMotion),
            value: favoritesViewModel.featuredDeparture?.id
        )
        .accessibilityIdentifier("nearby-screen")
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Nearby stations")
    }

    private var nearbyStationsHeader: some View {
        Text("Nearby stations")
            .font(.title3.bold())
            .frame(maxWidth: .infinity, alignment: .leading)
            .foregroundStyle(DesignColor.primaryText)
            .accessibilityIdentifier("nearby-stations-header")
            .accessibilityAddTraits(.isHeader)
    }

    private var dashboardState: NearbyDashboardState {
        NearbyDashboardState(
            authorizationStatus: locationManager.authorizationStatus,
            hasLocation: vm.hasLocation,
            hasStations: !vm.items.isEmpty
        )
    }

    private var refreshContext: NearbyRefreshContext {
        let coordinate = locationManager.userLocation?.coordinate
        return NearbyRefreshContext(
            isActive: scenePhase == .active,
            authorization: locationManager.authorizationStatus.rawValue,
            latitudeBucket: coordinate.map { Int(($0.latitude * 1_000).rounded()) },
            longitudeBucket: coordinate.map { Int(($0.longitude * 1_000).rounded()) }
        )
    }

    private func stationShareText(_ station: Station) -> String {
        "\(station.name) — live departures on Traffic Vienna"
    }

    private func openInMaps(_ station: Station) {
        let location = CLLocation(latitude: station.lat, longitude: station.lon)
        let mapItem = MKMapItem(location: location, address: nil)
        mapItem.name = station.name
        mapItem.openInMaps()
    }

    private func openSettings() {
        if let url = URL(string: UIApplication.openSettingsURLString) {
            openURL(url)
        }
    }

    private func refresh() {
        Task { await vm.load(force: true) }
    }

}

private struct NearbyRefreshContext: Equatable {
    let isActive: Bool
    let authorization: Int32
    let latitudeBucket: Int?
    let longitudeBucket: Int?
}

#Preview {
    let lm = LocationManager()
    lm.userLocation = CLLocation(latitude: 48.200832, longitude: 16.369505)
    return NavigationStack {
        NearbyView(
            store: StationStore(),
            locationManager: lm,
            favoritesViewModel: FavoritesListViewModel(),
            disruptionsViewModel: DisruptionsViewModel(),
            onShowFavourites: {},
            onShowAlerts: {}
        )
    }
}
