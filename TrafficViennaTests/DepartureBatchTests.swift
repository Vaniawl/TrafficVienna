import XCTest
@testable import TrafficVienna

@MainActor
final class DepartureBatchTests: XCTestCase {
    func testEightStationsUseOneRequestAndCacheOnlyMatchingPlatforms() async throws {
        let network = BatchNetwork()
        let service = MonitorService(network: network, minInterval: 0, minRefreshInterval: 0)
        let divas = Array(101...108)

        let first = await service.departureSnapshots(divas: divas.reversed() + [101], forceRefresh: false)
        let cached = await service.departureSnapshots(divas: [102, 101], forceRefresh: false)
        let batches = await network.batches
        XCTAssertEqual(batches, [divas])
        XCTAssertEqual(Set(first.keys), Set(divas))
        for diva in divas {
            let monitors = try XCTUnwrap(first[diva]).response.data.monitors
            XCTAssertEqual(monitors.map { $0.locationStop.properties.diva }, [diva, diva])
        }
        XCTAssertEqual(cached[101]?.updatedAt, first[101]?.updatedAt)
        XCTAssertFalse(try XCTUnwrap(cached[102]).isStale)

        // Departure-only results cannot masquerade as detailed station data.
        let detail = try await service.monitorSnapshot(diva: 101)
        let detailRequests = await network.detailRequests
        XCTAssertEqual(detailRequests, [101])
        XCTAssertNotNil(detail.response.data.trafficInfos)
    }

    func testSuccessfulOmissionIsEmptyButTransportFailureUsesStaleCache() async throws {
        let network = BatchNetwork()
        let service = MonitorService(network: network, minInterval: 0, minRefreshInterval: 0)
        _ = await service.departureSnapshots(divas: [1, 2], forceRefresh: false)
        await network.respondOnly(for: [2])

        let partial = await service.departureSnapshots(divas: [1, 2, 3], forceRefresh: true)
        XCTAssertEqual(Set(partial.keys), [1, 2, 3])
        XCTAssertTrue(try XCTUnwrap(partial[1]).response.data.monitors.isEmpty)
        XCTAssertTrue(try XCTUnwrap(partial[3]).response.data.monitors.isEmpty)
        XCTAssertFalse(try XCTUnwrap(partial[1]).isStale)
        XCTAssertFalse(try XCTUnwrap(partial[2]).response.data.monitors.isEmpty)

        await network.failTransport()
        let failed = await service.departureSnapshots(divas: [1, 2, 4], forceRefresh: true)
        XCTAssertEqual(Set(failed.keys), [1, 2])
        XCTAssertTrue(try XCTUnwrap(failed[2]).isStale)
        XCTAssertEqual(failed[2]?.updatedAt, partial[2]?.updatedAt)
        XCTAssertFalse(try XCTUnwrap(failed[2]).response.data.monitors.isEmpty)
    }

    func testOverlappingInFlightRefreshesOnlyRequestSharedStationOnce() async {
        let network = BatchNetwork(delay: .milliseconds(50))
        let service = MonitorService(network: network, minInterval: 0, minRefreshInterval: 0)
        async let nearby = service.departureSnapshots(divas: [1, 2], forceRefresh: true)
        async let favourites = service.departureSnapshots(divas: [2, 3], forceRefresh: true)
        let (nearbyData, favouriteData) = await (nearby, favourites)
        let requests = await network.batches

        XCTAssertEqual(Set(nearbyData.keys), [1, 2])
        XCTAssertEqual(Set(favouriteData.keys), [2, 3])
        XCTAssertEqual(requests.flatMap { $0 }.sorted(), [1, 2, 3])
        XCTAssertEqual(nearbyData[2]?.updatedAt, favouriteData[2]?.updatedAt)
    }

    func testWireRequestRepeatsDivaAndDistinguishesHTTPAndJSONRateLimits() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [BatchURLProtocol.self]
        let client = NetworkManager(session: URLSession(configuration: config))
        let response = try await client.fetchDepartureBatch(divas: [101, 202])
        XCTAssertEqual(response.data.monitors.map { $0.locationStop.properties.diva }, [202, 101])
        for diva in [429, 316] {
            do {
                _ = try await client.fetchDepartureBatch(divas: [diva, 202])
                XCTFail("Expected throttling")
            } catch MonitorApiError.rateLimited {}
        }
        do {
            _ = try await client.fetchDepartureBatch(divas: [500, 202])
            XCTFail("An error body must not be interpreted as a successful empty board")
        } catch MonitorApiError.rejected(500) {}
        let empty = try await client.fetchDepartureBatch(divas: [100, 202])
        XCTAssertTrue(empty.data.monitors.isEmpty)
        do {
            _ = try await client.fetchDepartureBatch(divas: [200, 202])
            XCTFail("Missing monitor list must not be interpreted as a successful empty board")
        } catch MonitorApiError.invalidResponse {}
    }
}

private actor BatchNetwork: NetworkManaging {
    private(set) var batches: [[Int]] = []
    private(set) var detailRequests: [Int] = []
    private var selected: Set<Int>?
    private var shouldFail = false
    private let delay: Duration

    init(delay: Duration = .zero) { self.delay = delay }
    func respondOnly(for divas: Set<Int>) { selected = divas }
    func failTransport() { shouldFail = true }

    func fetchMonitorData(diva: Int, includeArea: Bool) async throws -> MonitorResponse {
        detailRequests.append(diva)
        return MonitorResponse(data: DataBlock(monitors: [platform(diva: diva)], trafficInfos: []))
    }

    func fetchDepartureBatch(divas: [Int]) async throws -> MonitorResponse {
        batches.append(divas)
        if shouldFail { throw URLError(.notConnectedToInternet) }
        if delay != .zero { try await Task.sleep(for: delay) }
        let matching = divas.filter { selected?.contains($0) ?? true }
        let platforms = matching.reversed().map(platform) + matching.map(platform)
        return MonitorResponse(data: DataBlock(monitors: platforms + [platform(diva: 9_999)], trafficInfos: nil))
    }

    func fetchTrafficInfoList() async throws -> MonitorResponse {
        MonitorResponse(data: DataBlock(monitors: [], trafficInfos: []))
    }

    private func platform(diva: Int) -> Monitor {
        let properties = Properties(title: "Platform \(diva)", attributes: Attributes(rbl: nil), name: String(diva))
        return Monitor(locationStop: LocationStop(properties: properties, geometry: nil), lines: [])
    }
}

private nonisolated final class BatchURLProtocol: URLProtocol, @unchecked Sendable {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let url = request.url,
              url.host == "www.wienerlinien.at",
              url.path == "/ogd_realtime/monitor",
              let query = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems,
              query.map(\.name) == ["diva", "diva", "aArea"],
              query[1].value == "202",
              query[2].value == "1"
        else {
            client?.urlProtocol(self, didFailWithError: URLError(.badURL))
            return
        }
        let status = query[0].value == "429" ? 429 : 200
        let body: String
        switch query[0].value {
        case "429": body = "{}"
        case "316": body = #"{"message":{"messageCode":316}}"#
        case "500": body = #"{"message":{"messageCode":500},"data":{}}"#
        case "100": body = #"{"message":{"messageCode":1},"data":{"monitors":[]}}"#
        case "200": body = #"{"message":{"messageCode":1},"data":{}}"#
        case "101":
            body = """
            {"message":{"value":"OK","messageCode":1},"data":{"monitors":[
              {"locationStop":{"properties":{"name":"202","title":"B","attributes":{"rbl":2}}}},
              {"locationStop":{"properties":{"name":"101","title":"A","attributes":{"rbl":1}}}}
            ]}}
            """
        default: body = "{}"
        }
        guard let response = HTTPURLResponse(url: url, statusCode: status, httpVersion: nil, headerFields: nil) else {
            client?.urlProtocol(self, didFailWithError: URLError(.badServerResponse))
            return
        }
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}
