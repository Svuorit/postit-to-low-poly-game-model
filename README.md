# postit-to-low-poly-game-model

Turn a paper sketch into a low-poly 3D game model with Claude and Blender, and see it on an iPhone the same day.

This is a Claude context package: instructions (`CLAUDE.md`), Blender scripts, an exporter and a small Metal viewer.
It came out of building an iOS arcade shooter as a designer with Claude Code. Every enemy, boss and prop in that
game began as a quick drawing on a post-it or squared paper. Claude read the drawing and built the model as a
Blender script, then rendered it beside the drawing for review. The model went into the game as Swift arrays,
drawn with glowing outlines and baked shading.

![A sketch beside the model built from it](docs/images/spore-launcher.jpg)

## Start here

| If you want to… | Read |
|---|---|
| Check that Blender, the exporter and Xcode work | [docs/setup.md](docs/setup.md) |
| Know what to say to Claude at each step | [docs/prompts.md](docs/prompts.md) |
| See the loop as Claude follows it | [CLAUDE.md](CLAUDE.md) |
| See a real model, its script and how the sketch was read | [example/turret](example/turret) |
| Draw the exported models in your own renderer | [docs/export-format.md](docs/export-format.md) |
| Make sound effects from code | [sound/README.md](sound/README.md) |
| Ship test builds to TestFlight | [release/README.md](release/README.md) |
| Avoid the known traps | [docs/lessons.md](docs/lessons.md) |

## How the loop goes

1. **Draw and photograph.** A front and a side view, or one view seen a little from above. Add a word on what it
   is and how big it is in the game.
2. **Claude reads the sketch** off a pixel grid and says how it read each line: "the inner line is a recessed
   panel open at the bottom", "the paper ran out, so the right half is mirrored".
3. **Claude builds it as a script** in the Blender you have open, through the Blender MCP server, so you watch the
   model appear. The script is the model's source: change a number, run it again.
4. **You get the sketch and the model side by side**, from the same angles. Your feedback can be short:
   "thicker claws", "less fussy".
5. **The game-size check.** The model is rendered at the size it will be played at (40–60 pt on a phone). This is
   where good-looking close-ups fail.
6. **Export and run.** One command writes the model to Swift. The viewer app shows it on your phone, animation
   included.

| Sketch → model | |
|---|---|
| ![Tongue plant](docs/images/tongue-plant.jpg) | ![Stump](docs/images/stump.jpg) |

Bosses take more rounds, but start the same way. Each is shown as the sketch, the matching front view, and the
angle the game's camera sees it from. The siren Warden was drawn across post-its taped side by side:

![Siren Warden: sketch, front view, game camera](docs/images/siren-warden.jpg)

The eye Warden: the paper ran out at the bottom, so the lower pods were mirrored from the top. The H in circles was
a leftover from an earlier drawing and was left out. The swooshes behind the pods were first modelled as feathers,
but they were flames:

![Eye Warden: sketch, front view, game camera](docs/images/eye-warden.jpg)

Both in motion, rendered in Blender from the same files the game's models were exported from. The animation is
keyframed in Blender, and the exporter samples it the same way for the viewer:

| Siren Warden | Eye Warden |
|---|---|
| ![Siren Warden: lasers, flamethrowers and reaching claws](docs/images/siren-warden.gif) | ![Eye Warden: the wheel turns, the eye looks round, the flames flicker](docs/images/eye-warden.gif) |

The turret from [example/turret](example/turret): the post-it, then side, front and from above. The sketch is in the
example folder, so you can try the loop on it yourself:

![Turret: post-it, side, front, from above](docs/images/turret.jpg)

![The viewer on an iPhone: close-up and at game size](docs/images/viewer.jpg)

## What's inside

```
CLAUDE.md               the loop, step by step, for Claude: read this first
blender/
  modelkit.py           build helpers: scenes, leaning blocks, profiles from traced outlines, cylinders, bevels,
                        mirroring, cameras that match the sketch and the game, renders, comparison sheets,
                        sketch grids, the game-size strip
  export_swift.py       .blend -> Swift: pieces, colour roles, glowing edges, baked ambient occlusion, pivots,
  export.sh             sampled animation
  glow.py, aolib.py     which edges glow; occlusion baked into corners
  selftest.py           checks Blender, the exporter and the viewer in two seconds
example/turret/         a real one: the build script from the session and its .blend
viewer/                 iOS app (SwiftUI + Metal, ~500 lines): turn, zoom, Close-up / Game size, Solid / Neon
sound/                  sound effects synthesised in Swift, rendered to WAV, balanced by phone loudness
release/                one-command TestFlight upload and what went wrong on the way
docs/                   setup, the export format, lessons learned
```

## Quick start

You need a Mac with Blender 4.2+ (developed on 5.2), Xcode 16+ and Claude Code. See [docs/setup.md](docs/setup.md)
for connecting Blender to Claude.

```bash
# 1. Check the pipeline: builds, renders and exports a test model
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python blender/selftest.py

# 2. Export the example turret
blender/export.sh example/turret/turret.blend --scene Turret

# 3. Open the viewer and run it on a simulator or your phone
open viewer/Viewer.xcodeproj
```

Then open Claude Code in this folder and send it a photo of a sketch.

## Using it in your own game

- Copy `blender/` and `CLAUDE.md` into your project and point the exporter's `--out` at your sources.
- Draw the models with your own renderer: the format is plain arrays ([docs/export-format.md](docs/export-format.md)).
  `viewer/Viewer/Renderer.swift` and `Shaders.metal` show one way to draw them (flat faces, outlines from
  barycentrics, occlusion).
- Keep your house style in your build scripts. In the game this came from, every hull leans its walls 20° and
  colour means one thing (red enemies, orange armour, yellow enemy shots). See [docs/lessons.md](docs/lessons.md).

## Why scripts and not hand modelling

The designer behind this is a visual designer, not a 3D modeller. The scripts made it possible to stay a
designer: draw, look and say what's wrong. Each model is reproducible, its docstring records how the sketch was
read, and changes are diffs. Low-poly, flat-shaded models suit this well. They are mostly leaning blocks, extruded
outlines and a few cylinders, which a script describes in fewer lines than a sculpt would take.

## License

The code and scripts are MIT licensed: see [LICENSE](LICENSE). The sketches and renders in `docs/images/` and the
turret's renders show what the loop produced in a real game. They are © Sami Vuoritie, all rights reserved. Use
them to try the loop, not as assets in your own game.
