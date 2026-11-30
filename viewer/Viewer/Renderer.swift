import MetalKit
import QuartzCore
import simd

/// What the controls set and the renderer reads.
final class ViewerState: ObservableObject {
    @Published var modelIndex = 0
    @Published var gameSize = false
    @Published var solidLook = true
    @Published var turning = true

    /// The size a model is drawn at in "game size" mode, in points: roughly how big it will be in play.
    static let gameSizePoints: Float = 56
    /// How steeply the camera looks down by default (the build scripts' CamGame uses the same angle).
    static let gamePitch: Float = 30 * .pi / 180

    var yaw: Float = -0.45
    var pitch: Float = ViewerState.gamePitch
    var zoom: Float = 1

    /// Launch arguments, handy for screenshots: `-model Turret -gameSize 1 -solid 0 -turning 0`.
    init() {
        let d = UserDefaults.standard
        if let name = d.string(forKey: "model"), let i = AllModels.list.firstIndex(where: { $0.name == name }) {
            modelIndex = i
        }
        gameSize = d.bool(forKey: "gameSize")
        if d.object(forKey: "solid") != nil { solidLook = d.bool(forKey: "solid") }
        if d.object(forKey: "turning") != nil { turning = d.bool(forKey: "turning") }
    }

    var models: [ExportedModel] { AllModels.list }
    var model: ExportedModel? { models.isEmpty ? nil : models[min(modelIndex, models.count - 1)] }

    func resetView() {
        yaw = -0.45
        pitch = Self.gamePitch
        zoom = 1
    }
}

private struct Vertex {
    var position: SIMD4<Float>   // xyz, w = ambient occlusion
    var normal: SIMD4<Float>
    var bary: SIMD4<Float>
}

private struct FrameUniforms {
    var viewProj: simd_float4x4
    var viewDir: SIMD4<Float>
    var lightDir: SIMD4<Float>
    var params: SIMD4<Float>
    var floorInfo: SIMD4<Float>
    var background: SIMD4<Float>
}

private struct DrawUniforms {
    var model: simd_float4x4
    var color: SIMD4<Float>
}

private struct GPUPart {
    let buffer: MTLBuffer
    let count: Int
    let color: SIMD4<Float>
    let piece: Int
}

final class Renderer: NSObject, MTKViewDelegate {
    let device: MTLDevice
    private let queue: MTLCommandQueue
    private let solidPipeline: MTLRenderPipelineState
    private let floorPipeline: MTLRenderPipelineState
    private let depthWrite: MTLDepthStencilState
    private let state: ViewerState
    private var cache: [String: [GPUPart]] = [:]
    private let start = CACurrentMediaTime()
    private var last = CACurrentMediaTime()
    var touching = false

    /// A +HIDDEN barycentric component pushes that edge thousands of pixels away, so it never draws.
    private static let hidden: Float = 10
    /// The clear colour, linear; the deck is drawn in it too.
    private static let background = SIMD4<Float>(0.012, 0.014, 0.026, 1)

    init?(view: MTKView, state: ViewerState) {
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue(),
              let library = device.makeDefaultLibrary() else { return nil }
        self.device = device
        self.queue = queue
        self.state = state
        view.device = device
        view.colorPixelFormat = .bgra8Unorm_srgb
        view.depthStencilPixelFormat = .depth32Float
        view.sampleCount = 4
        view.clearColor = MTLClearColor(red: Double(Self.background.x), green: Double(Self.background.y),
                                        blue: Double(Self.background.z), alpha: 1)
        view.preferredFramesPerSecond = 60

        func pipeline(_ vertex: String, _ fragment: String, blended: Bool) throws -> MTLRenderPipelineState {
            let d = MTLRenderPipelineDescriptor()
            d.vertexFunction = library.makeFunction(name: vertex)
            d.fragmentFunction = library.makeFunction(name: fragment)
            d.colorAttachments[0].pixelFormat = view.colorPixelFormat
            d.depthAttachmentPixelFormat = view.depthStencilPixelFormat
            d.rasterSampleCount = view.sampleCount
            if blended {
                let c = d.colorAttachments[0]!
                c.isBlendingEnabled = true
                c.sourceRGBBlendFactor = .one              // premultiplied
                c.destinationRGBBlendFactor = .oneMinusSourceAlpha
                c.sourceAlphaBlendFactor = .one
                c.destinationAlphaBlendFactor = .oneMinusSourceAlpha
            }
            return try device.makeRenderPipelineState(descriptor: d)
        }
        do {
            solidPipeline = try pipeline("solid_vertex", "solid_fragment", blended: false)
            floorPipeline = try pipeline("floor_vertex", "floor_fragment", blended: false)
        } catch {
            print("Pipeline failed: \(error)")
            return nil
        }
        let dw = MTLDepthStencilDescriptor()
        dw.depthCompareFunction = .less
        dw.isDepthWriteEnabled = true
        depthWrite = device.makeDepthStencilState(descriptor: dw)!
        super.init()
    }

    // MARK: Meshes

    private func parts(for model: ExportedModel) -> [GPUPart] {
        if let p = cache[model.name] { return p }
        var out: [GPUPart] = []
        for (pi, piece) in model.pieces.enumerated() {
            for part in piece.parts {
                let verts = Self.vertices(part.triangles)
                guard !verts.isEmpty,
                      let buf = device.makeBuffer(bytes: verts, length: verts.count * MemoryLayout<Vertex>.stride) else { continue }
                out.append(GPUPart(buffer: buf, count: verts.count,
                                   color: SIMD4<Float>(part.color, part.glow ? 1 : 0), piece: pi))
            }
        }
        cache[model.name] = out
        return out
    }

    private static func vertices(_ t: [Float]) -> [Vertex] {
        var out: [Vertex] = []
        out.reserveCapacity(t.count / 13 * 3)
        var i = 0
        while i + 12 < t.count {
            let a = SIMD3<Float>(t[i], t[i + 1], t[i + 2])
            let b = SIMD3<Float>(t[i + 3], t[i + 4], t[i + 5])
            let c = SIMD3<Float>(t[i + 6], t[i + 7], t[i + 8])
            let mask = Int(t[i + 9])
            var n = simd_cross(b - a, c - a)
            let len = simd_length(n)
            n = len > 1e-9 ? n / len : SIMD3<Float>(0, 1, 0)
            let h = hidden
            let off = SIMD3<Float>(mask & 1 != 0 ? 0 : h, mask & 2 != 0 ? 0 : h, mask & 4 != 0 ? 0 : h)
            let corners: [(SIMD3<Float>, SIMD3<Float>, Float)] = [
                (a, SIMD3<Float>(1, 0, 0), t[i + 10]),
                (b, SIMD3<Float>(0, 1, 0), t[i + 11]),
                (c, SIMD3<Float>(0, 0, 1), t[i + 12]),
            ]
            for (p, bary, ao) in corners {
                out.append(Vertex(position: SIMD4<Float>(p, ao), normal: SIMD4<Float>(n, 0), bary: SIMD4<Float>(bary + off, 0)))
            }
            i += 13
        }
        return out
    }

    // MARK: Drawing

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        let now = CACurrentMediaTime()
        let dt = Float(min(now - last, 0.1))
        last = now
        if state.turning && !touching { state.yaw += dt * 0.35 }

        guard let model = state.model,
              let pass = view.currentRenderPassDescriptor, let drawable = view.currentDrawable,
              let cmd = queue.makeCommandBuffer(), let enc = cmd.makeRenderCommandEncoder(descriptor: pass) else { return }

        let size = view.drawableSize
        let aspect = Float(size.width / max(size.height, 1))
        let scale = Float(view.contentScaleFactor)
        let heightPoints = Float(size.height) / scale
        // The deck: where the .blend marks the ground, else just under the model. Only what is above it counts
        // for framing.
        let lo = model.boundsMin, hi = model.boundsMax
        // A little under the ground, so parts lying flush with it (a hatch's doors) stay in sight: the viewer's
        // deck has no holes, unlike a game's.
        let ground = model.groundY.map { $0 - 0.05 * model.radius } ?? lo.y
        let floorY = min(max(ground, lo.y), hi.y)
        let shownMin = SIMD3<Float>(lo.x, max(lo.y, floorY), lo.z)
        let r = max(simd_length(hi - shownMin) / 2, 0.01)
        let center = (shownMin + hi) / 2

        // Orthographic camera: no perspective, like the game's long lens. Close-up fits the model and zooms;
        // game size draws the model about gameSizePoints tall whatever the screen.
        let fit = 2.4 * r / min(aspect, 1)   // the model fits the narrower side, portrait or landscape
        let viewHeight = state.gameSize ? 2 * r * heightPoints / ViewerState.gameSizePoints : fit / state.zoom
        let toEye = SIMD3<Float>(sin(state.yaw) * cos(state.pitch), sin(state.pitch), -cos(state.yaw) * cos(state.pitch))
        let eye = center + toEye * (r * 20)
        let view4 = Self.lookAt(eye: eye, target: center, up: SIMD3<Float>(0, 1, 0))
        let proj = Self.ortho(height: viewHeight, aspect: aspect, near: r * 5, far: r * 40)
        let t = Float(now - start)
        let light = simd_normalize(SIMD3<Float>(-0.45, 0.85, -0.35))
        var frame = FrameUniforms(
            viewProj: proj * view4,
            viewDir: SIMD4<Float>(-toEye, 0),
            lightDir: SIMD4<Float>(light, 0),
            params: SIMD4<Float>(0.6 * scale, state.solidLook ? 1 : 0, floorY - 0.002, r * 6),
            floorInfo: SIMD4<Float>(center.x, center.z, Self.gridStep(r), 0),
            background: Self.background)

        enc.setCullMode(.none)
        enc.setVertexBytes(&frame, length: MemoryLayout<FrameUniforms>.stride, index: 1)
        enc.setFragmentBytes(&frame, length: MemoryLayout<FrameUniforms>.stride, index: 1)
        enc.setDepthStencilState(depthWrite)
        enc.setRenderPipelineState(floorPipeline)
        enc.drawPrimitives(type: .triangleStrip, vertexStart: 0, vertexCount: 4)

        enc.setRenderPipelineState(solidPipeline)
        for part in parts(for: model) {
            let piece = model.pieces[part.piece]
            var draw = DrawUniforms(model: Self.pieceMatrix(piece, time: t, fps: model.animationFPS), color: part.color)
            enc.setVertexBuffer(part.buffer, offset: 0, index: 0)
            enc.setVertexBytes(&draw, length: MemoryLayout<DrawUniforms>.stride, index: 2)
            enc.setFragmentBytes(&draw, length: MemoryLayout<DrawUniforms>.stride, index: 2)
            enc.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: part.count)
        }

        enc.endEncoding()
        cmd.present(drawable)
        cmd.commit()
    }

    /// Where a piece is at `time`: its track (Blender's animation, looped with a pause at each end), then its spin.
    private static func pieceMatrix(_ piece: ExportedPiece, time: Float, fps: Float?) -> simd_float4x4 {
        var m = matrix_identity_float4x4
        if let track = piece.track, let fps, track.count >= 12 {
            m = trackMatrix(track, time: time, fps: fps)
        }
        if let spin = piece.spin {
            let axis = simd_normalize(SIMD3<Float>(spin.x, spin.y, spin.z))
            let rot = simd_float4x4(simd_quatf(angle: time * spin.w * .pi / 180, axis: axis))
            m = translation(piece.pivot) * rot * translation(-piece.pivot) * m
        }
        return m
    }

    static let holdStart: Float = 0.6
    static let holdEnd: Float = 1.4

    private static func trackMatrix(_ t: [Float], time: Float, fps: Float) -> simd_float4x4 {
        let n = t.count / 12
        let length = Float(n - 1) / fps
        let local = fmodf(time, holdStart + length + holdEnd) - holdStart
        let f = min(max(local * fps, 0), Float(n - 1))
        let i0 = Int(f), i1 = min(i0 + 1, n - 1)
        let k = f - Float(i0)
        func frame(_ i: Int) -> simd_float4x4 {
            let b = i * 12
            return simd_float4x4(columns: (
                SIMD4<Float>(t[b], t[b + 1], t[b + 2], 0),
                SIMD4<Float>(t[b + 3], t[b + 4], t[b + 5], 0),
                SIMD4<Float>(t[b + 6], t[b + 7], t[b + 8], 0),
                SIMD4<Float>(t[b + 9], t[b + 10], t[b + 11], 1)))
        }
        let a = frame(i0), c = frame(i1)
        return simd_float4x4(columns: (
            simd_mix(a.columns.0, c.columns.0, SIMD4<Float>(repeating: k)),
            simd_mix(a.columns.1, c.columns.1, SIMD4<Float>(repeating: k)),
            simd_mix(a.columns.2, c.columns.2, SIMD4<Float>(repeating: k)),
            simd_mix(a.columns.3, c.columns.3, SIMD4<Float>(repeating: k))))
    }

    /// A grid step of 1, 2 or 5 times a power of ten, about a fifth of the model across.
    private static func gridStep(_ r: Float) -> Float {
        let raw = r * 0.4
        let p = powf(10, floorf(log10f(raw)))
        let m = raw / p
        return p * (m < 2 ? 1 : m < 5 ? 2 : 5)
    }

    // MARK: Matrices

    static func translation(_ t: SIMD3<Float>) -> simd_float4x4 {
        var m = matrix_identity_float4x4
        m.columns.3 = SIMD4<Float>(t, 1)
        return m
    }

    static func lookAt(eye: SIMD3<Float>, target: SIMD3<Float>, up: SIMD3<Float>) -> simd_float4x4 {
        let f = simd_normalize(target - eye)
        let s = simd_normalize(simd_cross(f, up))
        let u = simd_cross(s, f)
        return simd_float4x4(columns: (
            SIMD4<Float>(s.x, u.x, -f.x, 0),
            SIMD4<Float>(s.y, u.y, -f.y, 0),
            SIMD4<Float>(s.z, u.z, -f.z, 0),
            SIMD4<Float>(-simd_dot(s, eye), -simd_dot(u, eye), simd_dot(f, eye), 1)))
    }

    /// Orthographic projection to Metal's clip space (z 0...1), `height` world units tall.
    static func ortho(height: Float, aspect: Float, near: Float, far: Float) -> simd_float4x4 {
        let h = height / 2, w = h * aspect
        return simd_float4x4(columns: (
            SIMD4<Float>(1 / w, 0, 0, 0),
            SIMD4<Float>(0, 1 / h, 0, 0),
            SIMD4<Float>(0, 0, -1 / (far - near), 0),
            SIMD4<Float>(0, 0, -near / (far - near), 1)))
    }
}
