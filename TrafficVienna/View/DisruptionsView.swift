import SwiftUI

struct DisruptionsView: View {
    @Bindable var viewModel: DisruptionsViewModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Group {
            switch viewModel.state {
            case .loading:
                ProgressView("Loading alerts…")
                    .controlSize(.large)

            case .failed(let message):
                ContentUnavailableView {
                    Label("Alerts unavailable", systemImage: "wifi.exclamationmark")
                } description: {
                    Text(message)
                } actions: {
                    Button("Try again", systemImage: "arrow.clockwise", action: retry)
                        .buttonStyle(PremiumPrimaryButtonStyle())
                }

            case .loaded where viewModel.infos.isEmpty:
                ContentUnavailableView {
                    Label(
                        "No alerts",
                        systemImage: viewModel.isShowingSavedData
                            ? "clock.badge.exclamationmark"
                            : "checkmark.circle.fill"
                    )
                } description: {
                    if viewModel.isShowingSavedData {
                        Text("Showing saved data from the last successful update.")
                    }
                }

            case .loaded:
                DisruptionsList(viewModel: viewModel)
            }
        }
        .id(viewModel.state)
        .accessibilityIdentifier("alerts-screen")
        .transition(Motion.stateTransition(reduceMotion: reduceMotion))
        .navigationTitle("Alerts")
        .navigationDestination(for: TrafficInfo.self, destination: DisruptionDetailView.init)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button("Refresh alerts", systemImage: "arrow.clockwise", action: refresh)
                    .labelStyle(.iconOnly)
                    .disabled(viewModel.isLoadingRequest)
            }
        }
        .searchable(
            text: $viewModel.lineFilter,
            placement: .navigationBarDrawer(displayMode: .always),
            prompt: "Search line or alert"
        )
        .refreshable {
            await viewModel.load(force: true)
        }
        .background(DesignColor.background)
        .tint(DesignColor.accentText)
        .animation(Motion.quick(reduceMotion: reduceMotion), value: viewModel.state)
    }

    private func refresh() {
        Task {
            await viewModel.load(force: true)
        }
    }

    private func retry() {
        Task {
            await viewModel.load(force: true)
        }
    }
}

#Preview {
    NavigationStack {
        DisruptionsView(viewModel: DisruptionsViewModel())
    }
}
