import Foundation
import retroSCPTestSupport
import Testing
@testable import retroSCPAppKit

@Suite("Unified session transfer menu")
struct SessionTransferMenuTests {
    private func code(_ file: String) throws -> String {
        try SourceCorpus.code(of: SourceCorpus.url(of: .sources).appendingPathComponent("retroSCPAppKit/" + file))
    }

    @Test func menuOffersOnlyTheTwoUnifiedTransferCommands() throws {
        let menu = try code("RetroSCPCommands.swift")
        #expect(menu.contains("tabCommands?.exportAllSessions?()"))
        #expect(menu.contains("tabCommands?.importSessions?()"))
        for old in ["importWinSCP", "exportWinSCP", "importFromCyberduck", "importLogins"] {
            #expect(!menu.contains("tabCommands?.\(old)?()"))
        }
        let export = try code("SessionTransferExportSheet.swift")
        #expect(export.contains("@State private var format: Format = .retroscp"))
        #expect(export.contains("SessionExportSheet("))
        #expect(export.contains("hasTunnelConfiguration: hasTunnelConfiguration"))
        #expect(export.contains("WinSCPTransferSheet(action: .exportFile"))
        #expect(export.contains(".tag(Format.retroscp)"))
        #expect(export.contains(".tag(Format.winscp)"))
        #expect(!export.lowercased().contains("cyberduck"))
    }

    @Test @MainActor func transferLabelsAreTranslatedInEveryCatalog() throws {
        for locale in ["en", "fr", "de", "pl"] {
            let path = try #require(L10n.bundle.path(forResource: locale, ofType: "lproj"))
            let bundle = try #require(Bundle(path: path))
            for suffix in ["export", "import", "import.prompt", "import.invalid", "format", "retroscp", "winscp", "import.supported"] {
                let key = "transfer." + suffix
                #expect(bundle.localizedString(forKey: key, value: "MISSING", table: nil) != "MISSING")
            }
        }
    }
}
