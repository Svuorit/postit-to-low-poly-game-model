import SwiftUI

/// One model at a time on a dark floor. The two questions the viewer answers: does it look like the sketch
/// (close-up, turn it round), and does it still read at the size it will be played at (game size).
struct ContentView: View {
    @StateObject private var state = ViewerState()

    var body: some View {
        ZStack {
            MetalView(state: state)
                .ignoresSafeArea()
            if let model = state.model {
                VStack(spacing: 0) {
                    header(model)
                    Spacer()
                    if state.gameSize {
                        Text("about \(Int(ViewerState.gameSizePoints)) pt, as in play")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .padding(.bottom, 8)
                    }
                    controls
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
            } else {
                Text("No models yet.\nExport one with export.sh --format swift.")
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.secondary)
            }
        }
        .background(Color.black)
    }

    private func header(_ model: ExportedModel) -> some View {
        HStack(alignment: .firstTextBaseline) {
            if state.models.count > 1 {
                Menu {
                    ForEach(Array(state.models.enumerated()), id: \.offset) { i, m in
                        Button(m.name) { state.modelIndex = i }
                    }
                } label: {
                    HStack(spacing: 6) {
                        Text(model.name).font(.title2.weight(.semibold))
                        Image(systemName: "chevron.down").font(.footnote.weight(.semibold))
                    }
                    .foregroundStyle(.primary)
                }
                .tint(.primary)
            } else {
                Text(model.name).font(.title2.weight(.semibold))
            }
            Spacer()
            Text("\(model.triangleCount) tris")
                .font(.footnote.monospacedDigit())
                .foregroundStyle(.secondary)
        }
    }

    /// Side by side where there is room (landscape, iPad), stacked on a phone held upright.
    private var controls: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) { sizePicker; lookPicker }
                .frame(minWidth: 520, maxWidth: 560)
            VStack(spacing: 10) { sizePicker; lookPicker }
        }
    }

    private var sizePicker: some View {
        Picker("Size", selection: $state.gameSize) {
            Text("Close-up").tag(false)
            Text("Game size").tag(true)
        }
        .pickerStyle(.segmented)
    }

    private var lookPicker: some View {
        Picker("Look", selection: $state.solidLook) {
            Text("Solid").tag(true)
            Text("Neon").tag(false)
        }
        .pickerStyle(.segmented)
    }
}
