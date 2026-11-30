# Lessons from making a game this way

This package was pulled out of a real project: an iOS arcade shooter designed by one visual designer (no 3D
modelling background) and built with Claude Code. In it, every enemy, boss and prop started as a post-it sketch.
These are the things that turned out to matter.

## Reading sketches

- **Grid first, then trace.** A model drawn from the impression of a sketch drifts. One drawn from coordinates
  read off a pixel grid stays faithful: proportions, the lean of a wall, where a panel starts.
- **One scale constant.** Tie the sketch to one known game size (a hitbox, a ring radius) and convert everything
  with that one number. Separate guesses per part don't add up.
- **Complete what the paper cut off.** Designers draw half a symmetric thing when the paper runs out. Mirror the
  half you can see, and say you did.
- **Keep the exaggeration.** In the first test with an outside sketch, a scorpion, the near pincer was read as
  "bigger only because it is nearer", and both were built small. The designer's first note was that the pincers
  were too small. Character parts are drawn big on purpose.
- **Say how you read it.** "The swooshes behind the pods are flames, not feathers" is a one-line correction for
  the designer. A wrong model is three rounds. (The flames really were read as feathers first.)

## Judging the model

- **Close-up approval isn't enough.** A drone that was approved in close-up renders turned out to be fussy noise
  at its real size, 40–60 pt on a phone. It was rebuilt chunkier: a stepped body, thick ducts, dark discs instead
  of rotor blades, glowing studs instead of thin emitters.
- **Few thick parts.** At game size, silhouette and two or three tones carry the read. Bevels, outlines and
  baked occlusion make simple blocks look designed. Detail only makes noise.
- **One shape vocabulary.** Every hull, cowl and logo in the game leans its walls 20°. A single shared angle
  made models designed months apart read as one family. `modelkit.block(..., lean=20)` builds that shape.
- **Colour means one thing.** Danger red is enemies, orange is armour, yellow is enemy shots, white is reserved
  for bonuses. Flames were kept crimson and white-hot, not orange, so they wouldn't read as armour.

## Working together

- **Short visual feedback, one change a round.** "Too fussy", "thicker claws", "less glow". Each round is a render.
- **Ask for a sketch early.** Three missed rounds of describing a shape in words cost more than the designer's
  30-second drawing.
- **Options as pictures.** Three colour variants side by side settle a choice in one message.

## Tooling

- **Scripts, not hand edits.** Each model is a build script plus a saved .blend. Re-running the script after a
  change reproduces the model exactly. The script's docstring records how the sketch was read.
- **Build in your own scene.** The designer may have a file open in Blender. Don't replace it.
- **Headless for anything animated or batch.** `Blender -b file.blend --python ...` renders and exports
  deterministically. The UI's timeline doesn't update scenes that aren't active in the window.
- **Effects belong to the game.** A laser modelled as a stretched box looks like cardboard and stays in the export.
  Model the muzzle, mark it with an empty, and keep the beam in a preview-only FX collection, rendered with glow.
- **Bake what can be baked.** Ambient occlusion in the corners, glow edges in a bit mask: the phone does no extra
  work for either.
- **Sounds from code.** Every effect in the game is synthesised: a sentence brief, a function, a render, a
  listen. Balancing them by "loudness as a phone speaker plays it" mattered more than any single sound (see
  `sound/`).
- **Fewer, bigger test builds.** Six TestFlight builds in two days meant no tester got to play any of them
  properly. One build with a clear "try this" works better (see `release/`).
