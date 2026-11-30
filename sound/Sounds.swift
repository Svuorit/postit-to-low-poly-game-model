import Foundation

// Example effects for a small arcade game. Each one starts from a sentence describing it, which is how they were
// asked for; the code is one way to get there. Copy one that is close to what you need and change it.

enum Sound: String, CaseIterable {
    case laser, hit, explosion, pickup, warning, thud

    /// What the sound should be, in words. Keep this sentence when you change a sound: it is the brief.
    var brief: String {
        switch self {
        case .laser: return "Player's shot: a short bright zap that falls in pitch, fine to hear many times a second."
        case .hit: return "A shot striking an enemy: a small metallic ping with a tick of noise on top."
        case .explosion: return "An enemy blown apart: a deep boom, a rumble and a crunchy tail, about a second."
        case .pickup: return "Picking up energy: three rising notes and a sparkle, clearly good news."
        case .warning: return "Something is about to attack: two urgent beeps, not alarming enough to annoy."
        case .thud: return "The ship hitting a wall: a heavy, dull body blow, no metal, no ring."
        }
    }

    func render(variant: Int = 0) -> [Float] {
        var rng = SplitMix64(seed: UInt64(1000 + variant))
        let pitch = 1 + 0.04 * Float(variant)   // variants a little apart, so repeats don't sound mechanical
        let s: [Float]
        switch self {
        case .laser: s = makeLaser(pitch)
        case .hit: s = makeHit(pitch, &rng)
        case .explosion: s = makeExplosion(pitch, &rng)
        case .pickup: s = makePickup()
        case .warning: s = makeWarning()
        case .thud: s = makeThud(pitch, &rng)
        }
        return faded(normalised(s))
    }
}

/// A frequency-modulated sine whose pitch drops fast: bright at first, then out of the way.
private func makeLaser(_ p: Float) -> [Float] {
    var out = samples(0.07)
    var osc = Osc()
    for i in out.indices {
        let t = time(i)
        let ph = osc.step((2600 * expf(-t * 40) + 900) * p)
        out[i] = sinf(twoPi * ph + 1.5 * sinf(twoPi * ph * 2.01)) * pluck(t, decay: 55)
    }
    return out
}

/// An inharmonic FM ping (metal) plus a burst of high-passed noise (the tick).
private func makeHit(_ p: Float, _ rng: inout SplitMix64) -> [Float] {
    var out = samples(0.11)
    var lp = OnePole()
    let f = 2600 * p
    for i in out.indices {
        let t = time(i)
        let mod = sinf(twoPi * f * 1.41 * t) * 2.2 * expf(-t * 40)
        let ping = sinf(twoPi * f * t + mod) * expf(-t * 50)
        let n = noise(&rng)
        out[i] = ping + (n - lp.lowpass(n, 4000)) * expf(-t * 500) * 0.5
    }
    return out
}

/// A falling sine (the boom), low-passed noise closing down (the rumble) and sample-and-held noise (the crunch),
/// soft-clipped together so they glue.
private func makeExplosion(_ p: Float, _ rng: inout SplitMix64) -> [Float] {
    var out = samples(1.1)
    var boom = Osc(), lp1 = OnePole(), lp2 = OnePole(), crush = OnePole()
    var held: Float = 0
    for i in out.indices {
        let t = time(i)
        let b = boom.sine((35 + 75 * expf(-t * 9)) * p) * expf(-t * 4)
        let n = noise(&rng)
        let cutoff = 150 + 3000 * expf(-t * 5)
        let rumble = lp2.lowpass(lp1.lowpass(n, cutoff), cutoff) * expf(-t * 3.2)
        if i % 12 == 0 { held = crush.lowpass(n, 2500) }
        out[i] = tanhf((b * 0.9 + rumble * 3.0 + held * expf(-t * 12)) * 1.6)
    }
    return out
}

/// Three notes of a major triad, each a sine with its octave, and a rising sweep under them.
private func makePickup() -> [Float] {
    var out = samples(0.5)
    let notes: [Float] = [784, 1046.5, 1568]
    var sweep = Osc()
    for i in out.indices {
        let t = time(i)
        var x: Float = 0
        for (k, f) in notes.enumerated() {
            let dt = t - Float(k) * 0.05
            guard dt >= 0 else { continue }
            x += (sinf(twoPi * f * dt) + 0.3 * sinf(twoPi * 2 * f * dt)) * pluck(dt, decay: 10) * 0.4
        }
        out[i] = x + sweep.sine(900 + 5000 * t) * 0.2 * expf(-t * 6)
    }
    return out
}

/// Two square-wave beeps, softened by a low-pass so they cut through without hurting.
private func makeWarning() -> [Float] {
    var out = samples(0.36)
    var osc = Osc(), lp = OnePole()
    for i in out.indices {
        let t = time(i)
        let on: Float = (t < 0.12 || (t > 0.2 && t < 0.32)) ? 1 : 0
        let local = t < 0.16 ? t : t - 0.2
        out[i] = lp.lowpass(osc.square(880), 3000) * on * min(1, local / 0.004) * expf(-local * 6)
    }
    return out
}

/// A low sine knocked down in pitch, with low-passed noise for the body. Nothing above ~800 Hz, so it reads as
/// soft and heavy. Phone speakers play little under 100 Hz, so the noise carries the weight there.
private func makeThud(_ p: Float, _ rng: inout SplitMix64) -> [Float] {
    var out = samples(0.35)
    var body = Osc(), lp1 = OnePole(), lp2 = OnePole()
    for i in out.indices {
        let t = time(i)
        let s = body.sine((70 + 90 * expf(-t * 30)) * p) * pluck(t, attack: 0.003, decay: 14)
        let n = lp2.lowpass(lp1.lowpass(noise(&rng), 800), 800) * pluck(t, attack: 0.001, decay: 30) * 4
        out[i] = tanhf((s + n) * 1.4)
    }
    return out
}
