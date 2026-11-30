import MetalKit
import SwiftUI

/// The Metal view with its gestures: drag turns the model (sideways) and tilts the camera (up and down), pinch
/// zooms the close-up, a tap stops or starts the slow turn, a double tap goes back to the game's camera angle.
struct MetalView: UIViewRepresentable {
    @ObservedObject var state: ViewerState

    func makeCoordinator() -> Coordinator { Coordinator(state: state) }

    func makeUIView(context: Context) -> MTKView {
        let view = MTKView()
        if let renderer = Renderer(view: view, state: state) {
            context.coordinator.renderer = renderer
            view.delegate = renderer
        }
        let c = context.coordinator
        view.addGestureRecognizer(UIPanGestureRecognizer(target: c, action: #selector(Coordinator.pan(_:))))
        view.addGestureRecognizer(UIPinchGestureRecognizer(target: c, action: #selector(Coordinator.pinch(_:))))
        let double = UITapGestureRecognizer(target: c, action: #selector(Coordinator.doubleTap(_:)))
        double.numberOfTapsRequired = 2
        view.addGestureRecognizer(double)
        let single = UITapGestureRecognizer(target: c, action: #selector(Coordinator.singleTap(_:)))
        single.require(toFail: double)
        view.addGestureRecognizer(single)
        return view
    }

    func updateUIView(_ view: MTKView, context: Context) {}

    final class Coordinator: NSObject {
        let state: ViewerState
        var renderer: Renderer?
        private var startYaw: Float = 0
        private var startPitch: Float = 0
        private var startZoom: Float = 1

        init(state: ViewerState) { self.state = state }

        @objc func pan(_ g: UIPanGestureRecognizer) {
            switch g.state {
            case .began:
                startYaw = state.yaw
                startPitch = state.pitch
                renderer?.touching = true
            case .changed:
                let t = g.translation(in: g.view)
                state.yaw = startYaw - Float(t.x) * 0.008
                state.pitch = min(max(startPitch + Float(t.y) * 0.006, 0.05), 1.5)
            default:
                renderer?.touching = false
            }
        }

        @objc func pinch(_ g: UIPinchGestureRecognizer) {
            switch g.state {
            case .began: startZoom = state.zoom
            case .changed: state.zoom = min(max(startZoom * Float(g.scale), 0.4), 8)
            default: break
            }
        }

        @objc func doubleTap(_ g: UITapGestureRecognizer) {
            state.resetView()
        }

        @objc func singleTap(_ g: UITapGestureRecognizer) {
            state.turning.toggle()
        }
    }
}
