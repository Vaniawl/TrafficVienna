import Foundation

nonisolated protocol MonitorProviding: Sendable {
    func monitor(diva: Int, forceRefresh: Bool) async throws -> MonitorResponse
    func monitorSnapshot(diva: Int, forceRefresh: Bool) async throws -> MonitorSnapshot
    func departureSnapshots(divas: [Int], forceRefresh: Bool) async -> [Int: MonitorSnapshot]
}

extension MonitorProviding {
    func monitorSnapshot(diva: Int, forceRefresh: Bool) async throws -> MonitorSnapshot {
        MonitorSnapshot(
            response: try await monitor(diva: diva, forceRefresh: forceRefresh),
            updatedAt: .now,
            isStale: false
        )
    }

    func departureSnapshots(divas: [Int], forceRefresh: Bool) async -> [Int: MonitorSnapshot] {
        var snapshots: [Int: MonitorSnapshot] = [:]
        var seen = Set<Int>()
        for diva in divas where seen.insert(diva).inserted {
            guard !Task.isCancelled else { break }
            snapshots[diva] = try? await monitorSnapshot(diva: diva, forceRefresh: forceRefresh)
        }
        return snapshots
    }
}

extension MonitorService: MonitorProviding {}
