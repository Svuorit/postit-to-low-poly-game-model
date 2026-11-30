import Foundation

// Procedural sound effects: a few building blocks, pure Swift (no AVFoundation), so the same code renders WAV files
// on the Mac (render.swift) and plays in an app. Each sound is a function that returns mono samples at `sampleRate`.
// See sound/README.md for the working loop: describe the sound in words, write it, render, listen, adjust.

let sampleRate: Float = 48000   // matches iPhone hardware, so nothing is resampled
let twoPi = 2 * Float.pi

/// Deterministic random numbers: a sound renders the same every time, and variants differ only by seed.
struct SplitMix64: RandomNumberGenerator {
    var state: UInt64
    init(seed: UInt64) { state = seed }
    mutating func next() -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
        z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
        return z ^ (z >> 31)
    }
}

/// White noise in -1...1.
func noise(_ rng: inout SplitMix64) -> Float { Float(rng.next() >> 40) / 8_388_608 - 1 }

/// Samples for `seconds`.
func samples(_ seconds: Float) -> [Float] { [Float](repeating: 0, count: Int(seconds * sampleRate)) }

/// Time of sample `i` in seconds.
@inline(__always) func time(_ i: Int) -> Float { Float(i) / sampleRate }

/// One-pole low-pass filter (6 dB/octave). Run two in series for a steeper slope. High-pass = x - lowpass(x).
struct OnePole {
    var y: Float = 0
    mutating func lowpass(_ x: Float, _ cutoff: Float) -> Float {
        y += (1 - expf(-twoPi * cutoff / sampleRate)) * (x - y)
        return y
    }
}

/// Phase accumulator: returns the phase 0..<1, so a frequency can change smoothly while it runs (sweeps, FM).
struct Osc {
    var phase: Float = 0
    mutating func step(_ freq: Float) -> Float {
        phase += freq / sampleRate
        phase -= floorf(phase)
        return phase
    }
    mutating func sine(_ freq: Float) -> Float { sinf(twoPi * step(freq)) }
    mutating func saw(_ freq: Float) -> Float { 2 * step(freq) - 1 }
    mutating func square(_ freq: Float) -> Float { step(freq) < 0.5 ? 1 : -1 }
}

/// A fast attack then an exponential decay: the shape of almost every one-shot effect.
@inline(__always) func pluck(_ t: Float, attack: Float = 0.002, decay: Float) -> Float {
    min(1, t / attack) * expf(-t * decay)
}

/// Scales so the loudest sample is `peak`.
func normalised(_ s: [Float], peak: Float = 0.9) -> [Float] {
    let m = s.reduce(0) { max($0, abs($1)) }
    return m > 0 ? s.map { $0 * peak / m } : s
}

/// A short fade at the end, so no sound stops with a click.
func faded(_ s: [Float], seconds: Float = 0.01) -> [Float] {
    var out = s
    let n = min(out.count, Int(seconds * sampleRate))
    for k in 0..<n { out[out.count - 1 - k] *= Float(k) / Float(n) }
    return out
}
