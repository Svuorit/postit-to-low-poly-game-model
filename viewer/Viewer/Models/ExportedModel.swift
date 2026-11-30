// Types for models exported with postit-to-model (export.sh --format swift copies this file next to them).
// See ../swift-format.md. Do not edit the copy next to your models: export again to refresh it.

import simd

/// A model written by the postit-to-model exporter (export.sh --format swift; see swift-format.md).
///
/// Pieces sit together in model space at rest. A piece turns or moves about its `pivot`; `spin` (axis xyz, degrees
/// per second in w) is an optional hint from Blender that the viewer plays, and `track` is the piece's sampled
/// Blender animation. Each part is one material of one piece.
/// Triangles are 13 floats: corners a, b, c, a glow mask (1 = edge b-c glows, 2 = c-a, 4 = a-b) and the ambient
/// occlusion baked at a, b and c. Axes: y up, the front at -z.
struct ExportedModel: Identifiable {
    let name: String
    let boundsMin: SIMD3<Float>
    let boundsMax: SIMD3<Float>
    /// Where the ground is (y), if the .blend marks it with a _Ground / _Deck helper; the viewer lays its deck there.
    let groundY: Float?
    /// Frames a second of the pieces' tracks, if the model is animated.
    let animationFPS: Float?
    let pieces: [ExportedPiece]
    /// Where shots, beams or flames leave the model, or where things attach (empties named Muzzle... or Socket...).
    let markers: [ExportedMarker]
    /// Named stretches of the tracks, from the .blend's timeline markers ("open" once, then loop "twinkle"). Empty
    /// when the scene has no markers: then the whole track is one animation.
    let clips: [ExportedClip]

    var id: String { name }
    var center: SIMD3<Float> { (boundsMin + boundsMax) / 2 }
    var radius: Float { simd_length(boundsMax - boundsMin) / 2 }
    var triangleCount: Int { pieces.reduce(0) { $0 + $1.parts.reduce(0) { $0 + $1.triangles.count / 13 } } }
}

struct ExportedPiece {
    let name: String
    let pivot: SIMD3<Float>
    let spin: SIMD4<Float>?
    /// How the piece moves: per frame a 3 x 4 matrix (12 floats, column by column) from its rest pose to that frame.
    let track: [Float]?
    let parts: [ExportedPart]
}

struct ExportedPart {
    let material: String
    let color: SIMD3<Float>
    let glow: Bool
    let triangles: [Float]
}

/// An empty named Muzzle... or Socket... in Blender, at rest. Draw effects from `position` along `direction`; if
/// `piece` is set, apply that piece's matrix first, so the marker follows its animation.
struct ExportedMarker {
    let name: String
    let piece: Int?
    let position: SIMD3<Float>
    let direction: SIMD3<Float>
}

/// A clip: play the tracks from `start` to `end` seconds.
struct ExportedClip {
    let name: String
    let start: Float
    let end: Float
}
