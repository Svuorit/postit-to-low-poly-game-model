# postit-to-low-poly-game-model

Turn a paper sketch into a low-poly 3D game model with Claude and Blender, and play it the same day.

A Claude Code skill, installable as a plugin. It came out of building an iOS arcade shooter as a designer with
Claude Code. Every enemy, boss and prop in that game began as a quick drawing on a post-it or squared paper. Claude
read the drawing and built the model as a Blender script, then rendered it beside the drawing for review. The
skill exports the result as glTF for any engine, USDZ for Apple's frameworks, or Swift arrays for a Metal renderer.

```
/plugin marketplace add Svuorit/postit-to-low-poly-game-model
/plugin install postit-to-low-poly-game-model@svuorit
```

Look at a model in your browser, animation and all: **[the web viewer](https://svuorit.github.io/postit-to-low-poly-game-model/viewer/)**.
Drop your own .glb on it.

![A sketch beside the model built from it](docs/images/spore-launcher.jpg)

## Start here

| If you want to… | Read |
|---|---|
| Install the skill and check that Blender works | [docs/setup.md](docs/setup.md) |
| Know what to say to Claude at each step | [docs/prompts.md](docs/prompts.md) |
| See the loop as Claude follows it | [SKILL.md](skills/postit-to-model/SKILL.md) |
| See a real model, its script and how the sketch was read | [example/turret](example/turret) |
| Keep every model in a project in one style | [style-template.md](skills/postit-to-model/style-template.md) |
| Look at a .glb in the browser: Close-up, Game size, glow, markers | [the web viewer](https://svuorit.github.io/postit-to-low-poly-game-model/viewer/) |
| Draw the Swift export in your own Metal renderer | [swift-format.md](skills/postit-to-model/swift-format.md) |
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
6. **Export and play.** One command writes it as glb (Unity, Godot, Unreal, three.js), usdz (Quick Look, RealityKit,
   SceneKit) or Swift arrays (the repo's Metal viewer), animation included.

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
keyframed in Blender, and the export carries it into the game:

| Siren Warden | Eye Warden |
|---|---|
| ![Siren Warden: lasers, flamethrowers and reaching claws](docs/images/siren-warden.gif) | ![Eye Warden: the wheel turns, the eye looks round, the flames flicker](docs/images/eye-warden.gif) |

The turret from [example/turret](example/turret): the post-it, then side, front and from above. The sketch is in the
example folder, so you can try the loop on it yourself:

![Turret: post-it, side, front, from above](docs/images/turret.jpg)

![The viewer on an iPhone: close-up and at game size](docs/images/viewer.jpg)

## What's inside

```
skills/postit-to-model/       the skill: what the plugin installs
  SKILL.md                    the loop, step by step, for Claude
  style-template.md           the project style file Claude writes on first use: camera, size, colours
  scripts/modelkit.py         build helpers: sketch grids and straightening angled photos, scenes, leaning
                              blocks, profiles from traced outlines, cylinders, lathe, tubes and jointed chains,
                              bevels, mirroring, muzzle markers and preview-only effects, cameras that match the
                              sketch and the game, solid and glowing renders, comparison sheets, the game-size
                              strip, motion strips
  scripts/export.sh           .blend -> glb (default), usdz or Swift, animation as one clip, ambient occlusion
                              baked into vertex colours
  scripts/export_swift.py     the Swift route: pieces, colour roles, baked ambient occlusion, pivots, tracks,
  scripts/glow.py, aolib.py   optional outline edges
  scripts/selftest.py         checks Blender and every export in a few seconds
  swift-format.md             the Swift format and how to draw it
example/turret/               a real one: the post-it, the build script from the session and its .blend
docs/viewer/                  web viewer for .glb (three.js, one HTML file), published with GitHub Pages
viewer/                       iOS app (SwiftUI + Metal) for the Swift export: Close-up / Game size, Solid / Neon
sound/                        sound effects synthesised in Swift, rendered to WAV, balanced by phone loudness
release/                      one-command TestFlight upload and what went wrong on the way
docs/                         setup, prompts for each step, lessons learned
```

## Quick start

You need Blender 4.2+ (developed on 5.2) and Claude Code. For building live in your open Blender, connect the
Blender MCP server ([docs/setup.md](docs/setup.md)). The viewer needs a Mac with Xcode 16+.

1. Install the plugin (the two commands at the top), or copy `skills/postit-to-model` into `~/.claude/skills/`.
2. Ask Claude to check the setup:

   > Run the postit-to-model selftest.

3. Send a photo of a sketch with a line on what it is and how big it is in your game. Or try the turret's post-it
   in [example/turret](example/turret).

To run the repo's own example and viewer:

```bash
S=skills/postit-to-model/scripts
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python $S/selftest.py
$S/export.sh example/turret/turret.blend --scene Turret                       # -> example/turret/Turret.glb
$S/export.sh example/turret/turret.blend --scene Turret --format swift --out viewer/Viewer/Models
open viewer/Viewer.xcodeproj
```

## House style

Keep your style in your build scripts. In the game this came from, every hull leans its walls 20°, and each colour
means one thing (red enemies, orange armour, yellow enemy shots). The Metal viewer adds glowing outlines for a neon
look, but the default look is flat-shaded faces with baked occlusion. See [docs/lessons.md](docs/lessons.md).

## Why scripts and not hand modelling

The designer behind this isn't a 3D modeller. The scripts made it possible to stay a designer: draw, look and say what's wrong. Each model is reproducible, its docstring records how the sketch was
read, and changes are diffs. Low-poly, flat-shaded models suit this well. They are mostly leaning blocks, extruded
outlines and a few cylinders, which a script describes in fewer lines than a sculpt would take.

## License

The code and scripts are MIT licensed: see [LICENSE](LICENSE). The sketches and renders in `docs/images/` and the
turret's renders show what the loop produced in a real game. They are © Sami Vuoritie, all rights reserved. Use
them to try the loop, not as assets in your own game.
