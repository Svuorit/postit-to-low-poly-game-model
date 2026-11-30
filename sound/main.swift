// sound/main.swift (the renderer's entry point; Swift wants top-level code in main.swift). Renders every sound in Sounds.swift to WAV files and prints how loud each is as a phone's speaker plays it.
//
//   sound/render.sh                 # -> build/sounds/*.wav and a loudness table
//   afplay build/sounds/laser.wav   # listen
//
// The loudness column is what to balance by, not the peak: every file is normalised to the same peak, yet a short
// click and a long rumble sound very different. A phone speaker plays little under ~250 Hz, so the measure
// high-passes at 250 Hz and takes the loudest 100 ms (in dB below full scale). Set each sound's playback volume so
// the important ones come out loudest.

import Foundation

let outDir = URL(fileURLWithPath: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "build/sounds")
try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

func writeWAV(_ s: [Float], to url: URL) throws {
    var data = Data()
    func u32(_ v: UInt32) { withUnsafeBytes(of: v.littleEndian) { data.append(contentsOf: $0) } }
    func u16(_ v: UInt16) { withUnsafeBytes(of: v.littleEndian) { data.append(contentsOf: $0) } }
    let rate = UInt32(sampleRate)
    let bytes = UInt32(s.count * 2)
    data.append(contentsOf: Array("RIFF".utf8)); u32(36 + bytes); data.append(contentsOf: Array("WAVE".utf8))
    data.append(contentsOf: Array("fmt ".utf8)); u32(16); u16(1); u16(1); u32(rate); u32(rate * 2); u16(2); u16(16)
    data.append(contentsOf: Array("data".utf8)); u32(bytes)
    for x in s { u16(UInt16(bitPattern: Int16(max(-1, min(1, x)) * 32767))) }
    try data.write(to: url)
}

/// Loudest 100 ms after a 250 Hz high-pass, in dBFS: roughly how loud it is from a phone's speaker.
func phoneLoudness(_ s: [Float]) -> Float {
    var lp = OnePole()
    let hp = s.map { $0 - lp.lowpass($0, 250) }
    let window = Int(0.1 * sampleRate)
    var sum: Float = 0, best: Float = 0
    for i in hp.indices {
        sum += hp[i] * hp[i]
        if i >= window { sum -= hp[i - window] * hp[i - window] }
        best = max(best, sum)
    }
    let rms = sqrtf(best / Float(min(window, max(hp.count, 1))))
    return 20 * log10f(max(rms, 1e-6))
}

print("sound        length   phone loudness   brief")
for sound in Sound.allCases {
    let s = sound.render()
    try writeWAV(s, to: outDir.appendingPathComponent("\(sound.rawValue).wav"))
    let name = sound.rawValue.padding(toLength: 12, withPad: " ", startingAt: 0)
    let length = String(format: "%5.2f s", Float(s.count) / sampleRate)
    let loud = String(format: "%7.1f dB", phoneLoudness(s))
    print("\(name) \(length)   \(loud)       \(sound.brief)")
}
print("\nWrote \(outDir.path)")
