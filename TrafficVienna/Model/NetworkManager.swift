//
//  NetworkManager.swift
//  TrafficVienna
//
//  Created by Ivan Dovhosheia on 07.11.25.
//

import Foundation

// Error body returned by the API (e.g. when the request limit is reached).
nonisolated struct MonitorErrorEnvelope: Decodable {
    nonisolated struct Message: Decodable {
        let messageCode: Int
    }

    let message: Message
}

enum MonitorApiError: Error {
    // too many requests. request limit reached (code 316)
    case rateLimited
    case rejected(Int)
    case invalidResponse
}

// Wiener Linien rate-limit message code (returned with an HTTP 200 body).
private nonisolated let rateLimitMessageCode = 316


nonisolated protocol NetworkManaging: Sendable {
    func fetchMonitorData(diva: Int, includeArea: Bool) async throws -> MonitorResponse
    func fetchDepartureBatch(divas: [Int]) async throws -> MonitorResponse
    func fetchTrafficInfoList() async throws -> MonitorResponse
}

nonisolated final class NetworkManager: NetworkManaging {
    private let session: URLSession

    init(session: URLSession = .shared) {
        self.session = session
    }

    /// The detail screen also needs station-specific disruption notices.
    func fetchMonitorData(diva: Int, includeArea: Bool) async throws -> MonitorResponse {
        var query = [URLQueryItem(name: "diva", value: String(diva))]
        if includeArea { query.append(URLQueryItem(name: "aArea", value: "1")) }
        query.append(URLQueryItem(name: "activateTrafficInfo", value: "stoerunglang"))
        query.append(URLQueryItem(name: "activateTrafficInfo", value: "stoerungkurz"))
        return try await perform(path: "monitor", query: query)
    }

    func fetchDepartureBatch(divas: [Int]) async throws -> MonitorResponse {
        let query = divas.map { URLQueryItem(name: "diva", value: String($0)) }
            + [URLQueryItem(name: "aArea", value: "1")]
        let response = try await perform(path: "monitor", query: query)
        guard response.data.containsMonitorList else { throw MonitorApiError.invalidResponse }
        return response
    }

    func fetchTrafficInfoList() async throws -> MonitorResponse {
        try await perform(path: "trafficInfoList")
    }

    private func perform(path: String, query: [URLQueryItem] = []) async throws -> MonitorResponse {
        var components = URLComponents()
        components.scheme = "https"
        components.host = "www.wienerlinien.at"
        components.path = "/ogd_realtime/" + path
        components.queryItems = query.isEmpty ? nil : query
        guard let url = components.url else { throw URLError(.badURL) }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }

        let decoder = JSONDecoder()
        let code = (try? decoder.decode(MonitorErrorEnvelope.self, from: data))?.message.messageCode
        if http.statusCode == 429 || code == rateLimitMessageCode {
            throw MonitorApiError.rateLimited
        }
        guard http.statusCode == 200 else { throw URLError(.badServerResponse) }
        if let code, code != 1 { throw MonitorApiError.rejected(code) }
        return try decoder.decode(MonitorResponse.self, from: data)
    }
}
