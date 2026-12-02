//
//  MonitorService.swift
//  TrafficVienna
//
//  Single point of access to live monitor data. Sits between the view models
//  and NetworkManager and keeps the app within the Wiener Linien request
//  limit through four mechanisms:
//
//   1. Caching      — responses are reused for `cacheTTL` seconds (the feed
//                     itself only updates every ~15-30s, so this is free).
//   2. Coalescing   — concurrent requests for the same DIVA share one network
//                     call instead of firing several.
//   3. Throttling   — actual network calls are spaced at least `minInterval`
//                     apart, so a burst of nearby cards can't flood the API.
//   4. Backoff      — a 316 (rate limited) response is retried with growing
//                     delays before giving up.
//

import Foundation

extension Error {
    // Do not surface internal provider responses as user-facing copy.
    var monitorDisplayMessage: String {
        if let apiError = self as? MonitorApiError {
            switch apiError {
            case .rateLimited:
                return String(localized: "Service is busy right now. Please try again in a moment.")
            case .rejected, .invalidResponse:
                return String(localized: "Couldn’t load current data. Try again.")
            }
        }
        let nsError = self as NSError
        if nsError.domain == NSURLErrorDomain {
            return String(localized: "No connection. Check your internet and try again.")
        }
        return nsError.localizedDescription
    }
}

actor MonitorService {
    static let shared = MonitorService()

    private let network: NetworkManaging
    private let cacheTTL: TimeInterval
    private let minInterval: TimeInterval
    private let maxRetries: Int
    private let scheduler: MonitorScheduling
    private let minRefreshInterval: TimeInterval
    private let rateLimitDelay: TimeInterval

    private struct CacheEntry {
        let response: MonitorResponse
        let timestamp: Date
    }

    private var cache: [Int: CacheEntry] = [:]
    private var inFlight: [Int: Task<MonitorResponse, Error>] = [:]
    private var departureCache: [Int: CacheEntry] = [:]
    private var departureInFlight: [Int: Task<[Int: CacheEntry], Never>] = [:]
    private let departureCacheLimit = 64
    private var trafficInfoCache: (infos: [TrafficInfo], timestamp: Date)?
    private var trafficInfoInFlight: Task<[TrafficInfo], Error>?
    // Next moment a network call is allowed to start (for spacing).
    private var nextSlot = Date.distantPast

    init(
        network: NetworkManaging = NetworkManager(),
        cacheTTL: TimeInterval = 30,
        minInterval: TimeInterval = 0.5,
        maxRetries: Int = 2,
        scheduler: MonitorScheduling = SystemMonitorScheduler(),
        minRefreshInterval: TimeInterval = 15,
        rateLimitDelay: TimeInterval = 15
    ) {
        self.network = network
        self.cacheTTL = cacheTTL
        self.minInterval = minInterval
        self.maxRetries = maxRetries
        self.scheduler = scheduler
        self.minRefreshInterval = minRefreshInterval
        self.rateLimitDelay = rateLimitDelay
    }

    /// Returns monitor data for a station DIVA, served from cache when fresh.
    /// On a network/rate-limit failure, falls back to the last known data
    /// (even if stale) so the UI keeps showing departures instead of an error.
    /// - Parameter forceRefresh: use the shorter manual-refresh freshness window.
    func monitor(diva: Int, forceRefresh: Bool = false) async throws -> MonitorResponse {
        try await monitorSnapshot(diva: diva, forceRefresh: forceRefresh).response
    }

    func monitorSnapshot(diva: Int, forceRefresh: Bool = false) async throws -> MonitorSnapshot {
        let now = await scheduler.now()
        if let entry = cache[diva], isFresh(entry, now: now, forceRefresh: forceRefresh) {
            return MonitorSnapshot(response: entry.response, updatedAt: entry.timestamp, isStale: false)
        }

        do {
            let response = try await fetchCoalesced(diva: diva)
            let updatedAt = await scheduler.now()
            cache[diva] = CacheEntry(response: response, timestamp: updatedAt)
            return MonitorSnapshot(response: response, updatedAt: updatedAt, isStale: false)
        } catch {
            if let stale = cache[diva] {
                return MonitorSnapshot(response: stale.response, updatedAt: stale.timestamp, isStale: true)
            }
            throw error
        }
    }

    /// Departure-only batches share per-station work, including overlapping calls from
    /// Nearby and Favourites. They never populate the detail cache, which owns alerts.
    func departureSnapshots(divas: [Int], forceRefresh: Bool) async -> [Int: MonitorSnapshot] {
        let requested = Set(divas)
        guard !requested.isEmpty, !Task.isCancelled else { return [:] }
        let now = await scheduler.now()
        var snapshots: [Int: MonitorSnapshot] = [:]
        var waiting: [Int: Task<[Int: CacheEntry], Never>] = [:]
        var missing: [Int] = []

        for diva in requested.sorted() {
            if let entry = latestDepartures(for: diva), isFresh(entry, now: now, forceRefresh: forceRefresh) {
                snapshots[diva] = snapshot(entry, isStale: false)
            } else if let task = departureInFlight[diva] {
                waiting[diva] = task
            } else {
                missing.append(diva)
            }
        }

        // Limit query length when the user has many saved stations.
        for start in stride(from: 0, to: missing.count, by: 8) {
            let group = Array(missing[start..<min(start + 8, missing.count)])
            let task = Task { await fetchDepartureEntries(for: group) }
            for diva in group {
                departureInFlight[diva] = task
                waiting[diva] = task
            }
        }

        for (diva, task) in waiting {
            let fresh = await task.value
            guard !Task.isCancelled else { return [:] }
            if let entry = fresh[diva] {
                snapshots[diva] = snapshot(entry, isStale: false)
            } else if let saved = latestDepartures(for: diva) {
                snapshots[diva] = snapshot(saved, isStale: true)
            }
        }
        return snapshots
    }

    private func latestDepartures(for diva: Int) -> CacheEntry? {
        guard let departure = departureCache[diva] else { return cache[diva] }
        guard let detail = cache[diva], detail.timestamp > departure.timestamp else { return departure }
        return detail
    }

    private func snapshot(_ entry: CacheEntry, isStale: Bool) -> MonitorSnapshot {
        MonitorSnapshot(response: entry.response, updatedAt: entry.timestamp, isStale: isStale)
    }

    private func fetchDepartureEntries(for divas: [Int]) async -> [Int: CacheEntry] {
        defer { for diva in divas { departureInFlight[diva] = nil } }
        guard let response = try? await fetchWithRetry({ [network] in
            try await network.fetchDepartureBatch(divas: divas)
        }) else { return [:] }

        let requested = Set(divas)
        var monitorsByDiva: [Int: [Monitor]] = [:]
        for monitor in response.data.monitors {
            guard let diva = monitor.locationStop.properties.diva, requested.contains(diva) else { continue }
            monitorsByDiva[diva, default: []].append(monitor)
        }

        let updatedAt = await scheduler.now()
        // The provider omits stations with no departures, even in a successful
        // single-DIVA response. Empty monitors are therefore a successful result.
        let entries = Dictionary(uniqueKeysWithValues: divas.map { diva in
            (diva, CacheEntry(
                response: MonitorResponse(data: DataBlock(monitors: monitorsByDiva[diva] ?? [], trafficInfos: nil)),
                timestamp: updatedAt
            ))
        })
        departureCache.merge(entries) { _, fresh in fresh }
        if departureCache.count > departureCacheLimit {
            let oldest = departureCache.sorted { $0.value.timestamp < $1.value.timestamp }
            for entry in oldest.prefix(departureCache.count - departureCacheLimit) {
                departureCache[entry.key] = nil
            }
        }
        return entries
    }

    func trafficInfoList(forceRefresh: Bool = false) async throws -> [TrafficInfo] {
        try await trafficInfoSnapshot(forceRefresh: forceRefresh).infos
    }

    func trafficInfoSnapshot(forceRefresh: Bool = false) async throws -> TrafficInfoSnapshot {
        let now = await scheduler.now()
        if let trafficInfoCache,
           now.timeIntervalSince(trafficInfoCache.timestamp) < freshnessWindow(forceRefresh) {
            return TrafficInfoSnapshot(
                infos: trafficInfoCache.infos,
                updatedAt: trafficInfoCache.timestamp,
                isStale: false
            )
        }

        do {
            let infos = try await fetchTrafficInfoCoalesced()
            let updatedAt = await scheduler.now()
            trafficInfoCache = (infos, updatedAt)
            return TrafficInfoSnapshot(infos: infos, updatedAt: updatedAt, isStale: false)
        } catch {
            if let trafficInfoCache {
                return TrafficInfoSnapshot(
                    infos: trafficInfoCache.infos,
                    updatedAt: trafficInfoCache.timestamp,
                    isStale: true
                )
            }
            throw error
        }
    }

    // Shares one in-flight request per DIVA across concurrent callers.
    private func fetchCoalesced(diva: Int) async throws -> MonitorResponse {
        if let existing = inFlight[diva] {
            return try await existing.value
        }
        let task = Task<MonitorResponse, Error> { [self] in
            try await fetchWithRetry { [network] in
                try await network.fetchMonitorData(diva: diva, includeArea: true)
            }
        }
        inFlight[diva] = task
        defer { inFlight[diva] = nil }
        return try await task.value
    }

    // Traffic alerts use the same request budget and stale-data policy as station
    // monitors. Concurrent tab/badge refreshes therefore share one network call.
    private func fetchTrafficInfoCoalesced() async throws -> [TrafficInfo] {
        if let trafficInfoInFlight {
            return try await trafficInfoInFlight.value
        }
        let task = Task<[TrafficInfo], Error> { [self] in
            try await fetchWithRetry { [network] in
                try await network.fetchTrafficInfoList().data.trafficInfos ?? []
            }
        }
        trafficInfoInFlight = task
        defer { trafficInfoInFlight = nil }
        return try await task.value
    }

    // MARK: - Internals

    private func freshnessWindow(_ forceRefresh: Bool) -> TimeInterval {
        forceRefresh ? minRefreshInterval : cacheTTL
    }

    private func isFresh(_ entry: CacheEntry, now: Date, forceRefresh: Bool) -> Bool {
        now.timeIntervalSince(entry.timestamp) < freshnessWindow(forceRefresh)
    }

    // Re-check the shared gate after every sleep. A queued request must respect
    // cooldowns announced while it was waiting, including those from retries.
    private func throttle() async throws {
        while true {
            try Task.checkCancellation()
            let now = await scheduler.now()
            let wait = nextSlot.timeIntervalSince(now)
            if wait <= 0 {
                nextSlot = now.addingTimeInterval(minInterval)
                return
            }
            try await scheduler.sleep(for: .seconds(wait))
        }
    }

    private func fetchWithRetry<Value: Sendable>(
        _ request: @Sendable () async throws -> Value
    ) async throws -> Value {
        var attempt = 0
        while true {
            try await throttle()
            do {
                return try await request()
            } catch MonitorApiError.rateLimited {
                let cooldown = pow(2.0, Double(attempt)) * rateLimitDelay
                let now = await scheduler.now()
                nextSlot = max(nextSlot, now.addingTimeInterval(cooldown))
                guard attempt < maxRetries else { throw MonitorApiError.rateLimited }
                attempt += 1
            }
        }
    }
}
