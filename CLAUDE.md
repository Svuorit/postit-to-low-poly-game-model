# Working with this package (instructions for Claude)

This package turns a designer's paper sketch into a low-poly 3D game model: Blender builds it from a script,
renders it beside the sketch for review, and exports it to a Swift file that a Metal renderer draws on an iPhone.
Follow this loop whenever the user sends a sketch and wants it as a model.

## The loop

1. **Read the sketch closely before building anything.**
   - Put a pixel grid over the photo with `modelkit.sketch_grid(photo, out, step=100)`. Zoom into details with
     `crop=(x0, y0, x1, y1), zoom=2`.
   - Trace outlines in sketch pixels relative to one key centre. Then convert them with one scale constant tied to
     something of known size: "the ring's radius is 3.1 units", or "the turret must fit a 1.7 unit box".
   - Name the views. A sketch is usually a front view, a side view, or a front view seen a little from above.
2. **State your reading in a few short lines before or with the first build.** Say what each line is (a panel,
   a recess, a hatch), what you inferred in 3D, and what you completed.
   - Where the paper ran out on a symmetric design, mirror the half you can see and say so.
   - Leave out what looks like leftovers of an earlier drawing, and say so.
   - The user corrects a wrong reading in one line. That is cheaper than a wrong model.
3. **Build it as a script.** Write `<name>/build_<name>.py` (see `example/turret/build_turret.py`) using
   `blender/modelkit.py` and run it in Blender through the Blender MCP server:
   `ns = {}; exec(open(PATH).read(), ns); ns["build"]()`. Edit the file and run it again; never edit the model
   by hand-waving in the live scene, so every step can be repeated.
   - Build in a scene of your own (`modelkit.scene(name)`). Never replace the user's open file: `read_homefile`
     is refused in some permission modes and would lose their work.
   - One object per piece that moves on its own. The object's origin is its pivot.
   - Materials are colour roles (Body, Dark, Armor…). A material named `…Glow`, or with `glow = 1`, is light.
   - Keep it low poly: a small enemy is 300–500 triangles, a boss a few thousand. Cylinders get 6–10 segments.
4. **Show it beside the sketch after every build step.** Use `modelkit.compare(sketch, [renders], out)` with
   CamFront / CamSide matching the sketch's views, plus CamGame (the app's camera angle) and CamIso. Keep images
   you read small (800–1100 px wide); big screenshots burn context.
5. **Judge it at the size it will be played at** before calling it done. Use
   `modelkit.game_size_strip(scene, "CamGame", out)` and the viewer's Game size mode.
   - A model that looks great in close-up can turn to noise at 50 pt. Thin blades, strips, posts and tip balls
     vanish.
   - Prefer few thick parts, a stepped body, dark discs instead of blades, and glowing studs.
6. **Save and export.** Save with `modelkit.save(scene, "<name>/<name>.blend")`, then run
   `blender/export.sh <name>/<name>.blend --scene <Scene>`. That writes `viewer/Viewer/Models/<Name>Model.swift` and
   updates the viewer's model list.
7. **See it on the device.** Build the viewer (`viewer/Viewer.xcodeproj`), check Close-up and Game size, and send
   the user a screenshot.

## Working with a designer

- Feedback comes short and visual ("too fussy", "the claws should be thicker"). Make one change per round and show
  it at once.
- Ask for a sketch early when a shape is unclear. A 30-second drawing beats three rounds of guessing. If three
  rounds have missed, stop and ask for a sketch or a reference image.
- Offer two or three options as renders side by side when a choice is visual (colours, proportions). Don't describe
  them in prose.
- Approval in close-up isn't approval at game size: show both.

## Commands

```bash
# Check the setup (builds a test model, renders it, exports it)
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python blender/selftest.py

# Export a model for the viewer (--no-ao for a quick look, --no-animation for the rest pose only)
blender/export.sh example/turret/turret.blend --scene Turret

# Build the viewer for the simulator
xcodebuild -project viewer/Viewer.xcodeproj -scheme Viewer -destination 'generic/platform=iOS Simulator' build

# Render the example sounds and print their loudness
sound/render.sh
```

## Things that bite

- **Animated poses render wrong from the open Blender UI** when the scene isn't the window's active scene: the
  timeline doesn't update it. Render animation frames headless from the saved file instead (`Blender -b file.blend
  --python-expr ...`).
- **The `*_for_cli` MCP tools** fail until `BLENDER_PATH` is set in the MCP server's config. Headless runs with
  the full path to the Blender binary always work.
- **Writing a scene to its own .blend from the UI** (`bpy.data.libraries.write`) leaves the user's open file with
  an extra scene in it. Tell them.
- **A Blender upgrade** that renames `Blender.app/Contents/Resources/<version>` breaks an MCP venv made from
  Blender's bundled Python. Recreate the venv.
- **Edges glow by angle (28°).** Mark an edge Sharp to force a glowing line, or Seam to hide one.

See `docs/export-format.md` for the Swift format, `docs/lessons.md` for what earlier rounds taught, and
`sound/README.md` and `release/README.md` for sounds and TestFlight builds.
