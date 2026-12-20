import Foundation
import Testing
@testable import retroSCPCore

/// Explicit opt-in only: authenticate and read home metadata, never run a
/// remote command or write remote data. Supply a fingerprint independently
/// verified through an existing trusted SSH route, not an accept-anything rule.
@Suite("SSH TLS native read-only integration", .timeLimit(.minutes(1)),
       .enabled(if: ProcessInfo.processInfo.environment["RETROSCP_TLS_ITEST"] == "1"))
struct SSHTLSReadOnlyITests {
    @Test func nativeSFTPAuthenticatesAndReadsHomeThroughTLS() async throws {
        let env = ProcessInfo.processInfo.environment
        func required(_ key: String) throws -> String {
            let value = try #require(env[key], "Missing integration test input: \(key)")
            #expect(!value.isEmpty)
            return value
        }
        let host = try required("RETROSCP_TLS_TARGET")
        let gateway = try required("RETROSCP_TLS_GATEWAY")
        let username = try required("RETROSCP_TLS_USER")
        let keyPath = try required("RETROSCP_TLS_KEY")
        let expectedFingerprint = try required("RETROSCP_TLS_FINGERPRINT")
        let tunnel = try SSHTLSTunnelConfig(host: gateway,
            port: Int(env["RETROSCP_TLS_PORT"] ?? "443") ?? 443,
            serverName: env["RETROSCP_TLS_SNI"] ?? gateway,
            verifyCertificate: env["RETROSCP_TLS_VERIFY"] != "0")
        let config = try SSHConnectionConfig(host: host, username: username,
            auth: .privateKey(keyPath: keyPath, passphrase: nil), tlsTunnel: tunnel)
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("retroscp-tls-readonly-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: directory) }
        let fs = try await CitadelFileSystem.connect(config: config, connectTimeout: .seconds(10),
            knownHosts: KnownHostsStore(directory: directory),
            onUnknownHostKey: .asking { $0.fingerprintSHA256 == expectedFingerprint })
        do {
            let home = try await fs.homeDirectoryPath()
            #expect(home.hasPrefix("/"))
            let attributes = try await fs.stat(path: home)
            #expect(attributes.isDirectory)
            await fs.disconnect()
        } catch {
            await fs.disconnect()
            throw error
        }
    }
}
