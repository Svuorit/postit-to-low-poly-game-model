# Sound effects from code

Every sound effect in the game this came from is synthesised in Swift, with no audio files or AudioKit. Each
sound is a function that returns samples. The same code renders WAV files on the Mac for listening and plays in
the app.

```bash
sound/render.sh                  # builds the renderer, writes build/sounds/*.wav, prints a loudness table
afplay build/sounds/explosion.wav
```

## The loop

1. **Write the brief as one sentence.** Example: "the ship hitting a wall: a heavy, dull body blow, no metal, no
   ring." Keep it in the code (`Sound.brief`). It is what the next change is measured against.
2. **Claude writes the function.** It uses the building blocks in `Synth.swift`: oscillators that can sweep,
   one-pole filters, noise, envelopes, soft clipping. `Sounds.swift` has six worked examples: laser, hit,
   explosion, pickup, warning, thud.
3. **Render and listen.** Then answer in the brief's words: "more weight", "less ring", "shorter tail".
4. **Balance by the loudness column, not the peak.** Every file is normalised to the same peak, yet a 70 ms click
   and a one-second rumble sound nothing alike. The renderer measures what a phone's speaker plays: a high-pass
   at 250 Hz (phones play little below that), then the loudest 100 ms. Set each sound's playback volume from that
   number, so the important ones come out loudest. Sounds were balanced against each other this way in the game.

## Tips that came out of it

- **Phone speakers have no bass.** For a deep boom, drive the low sine hard enough that its harmonics carry the
  weight. Add low-passed noise for body too.
- **Use variants for repeats.** Render 3–4 variants of a frequent sound, a few percent apart in pitch with
  different noise seeds. Then repeats don't sound mechanical (`render(variant:)`).
- **Use a deterministic RNG.** `SplitMix64` with a fixed seed renders the same file every time, so a change shows
  up as a change.
- **Fade the tail.** `faded()` adds a 10 ms fade at the end, so nothing stops with a click.
- **Use 48 kHz.** That's the iPhone's hardware rate, so nothing is resampled.

To play the sounds in an app, render them at launch into `AVAudioPCMBuffer`s and play them through an
`AVAudioEngine` with a few `AVAudioPlayerNode`s.
