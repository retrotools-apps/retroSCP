import SwiftUI
import retroSCPCore

/// One format selector for menu and context-menu exports. Native retroSCP
/// remains the default; each exporter retains its own validation policy.
struct SessionTransferExportSheet: View {
    let viewModel: SessionListViewModel
    let scope: SessionListViewModel.ExportScope
    let hasTunnelConfiguration: Bool
    let onExport: (SessionExportOptions) -> String?
    @State private var format: Format = .retroscp

    private enum Format: Hashable { case retroscp, winscp }

    private var scopedIDs: Set<UUID> {
        switch scope {
        case .all: Set(viewModel.sessions.map(\.id))
        case .single(let session): [session.id]
        case .group(let group): Set(viewModel.sessions(inSubtreeOf: group.id).map(\.id))
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            Picker(L10n.string("transfer.format", "Format"), selection: $format) {
                Text(L10n.string("transfer.retroscp", "retroSCP (default)")).tag(Format.retroscp)
                Text(L10n.string("transfer.winscp", "WinSCP")).tag(Format.winscp)
            }
            .pickerStyle(.menu)
            .padding(.horizontal, 24)
            .padding(.top, 20)
            switch format {
            case .retroscp:
                SessionExportSheet(
                    viewModel: viewModel, scope: scope,
                    hasTunnelConfiguration: hasTunnelConfiguration, onExport: onExport)
            case .winscp:
                WinSCPTransferSheet(action: .exportFile, sessions: viewModel, exportSessionIDs: scopedIDs) { _ in }
            }
        }
    }
}
