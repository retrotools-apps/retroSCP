import Foundation
@testable import retroSCPCore

/// Test-only adapter for connection-payload tests. Production exposes only
/// `RetroSCPArchiveCodec`.
enum ConnectionSectionTestCodec {
    static func encode(_ payload: SessionExportPayload, password: String?) throws -> Data {
        try RetroSCPArchiveCodec.encode(
            RetroSCPArchiveBuilder.build(
                scope: .all, connections: payload, includeIdentities: true,
                tunnels: [], tunnelGroups: []),
            password: password)
    }

    static func probe(_ data: Data) throws -> Bool { try RetroSCPArchiveCodec.probe(data) }

    static func decode(
        _ data: Data, password: String? = nil
    ) throws -> SessionExportPayload {
        guard let payload = try RetroSCPArchiveCodec.decode(data, password: password).connections else {
            throw SessionExportError.notAnExportFile
        }
        return payload
    }
}
