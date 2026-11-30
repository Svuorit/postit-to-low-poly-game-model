---
name: postit-to-model
description: Turn a photo of a paper sketch (a post-it, squared paper, a napkin) into a low-poly 3D game model in Blender, built from a script, reviewed beside the sketch and at the size it is played at, then exported as glTF, USDZ or Swift arrays. Use when someone sends a drawing of a game asset (an enemy, a boss, a prop, a ship, a building) and wants it modelled, animated or changed, or asks how a sketched model reads in the game.
---

# Paper sketch → low-poly game model

You build the model, the designer looks and corrects. The loop below came out of making every enemy, boss and prop
of an iOS game this way. Its scripts are in `scripts/`, next to this file (Claude Code shows this skill's base
directory when it loads; call it SKILL_DIR below).

Needs: Blender 4.2+ (scripts default to `/Applications/Blender.app`; set `BLENDER` otherwise). For building live in
the designer's open Blender, the Blender MCP server (official Blender Lab server, tools `mcp__blender__*`). Without
MCP, run the same build scripts headless: `"$BLENDER" -b --factory-startup --python build_x.py`.

## The project's style

Before the first model in a project, look for `art/style.md`. It holds what keeps every model in one family: the
game camera's angle, how big things are in play, the unit scale, the shape language (a shared lean angle, a poly
budget), what each colour means, and the export format and folder.
- If there is none, ask the designer for these in one short round. Offer the defaults in
  `SKILL_DIR/style-template.md` for anything they don't care about yet. Write the answers to `art/style.md`.
- Read it before every model, and build to it: the colour roles, the lean angle, the `game_size_strip` heights,
  `view_cameras(pitch=...)`.
- When the designer sets a new rule in passing ("orange is armour from now on", "bosses can be twice that size"),
  add it to the file and say so in one line.

## Where things go in the user's project

Ask once, then keep to it (and note it in the project's CLAUDE.md):
- `art/<name>/sketch.jpg`: the photo.
- `art/<name>/build_<name>.py`: the build script. It is the model's source.
- `art/<name>/<name>.blend`: the saved model.
- The export goes wherever the game reads models from: glb for most engines, usdz for RealityKit/SceneKit, or
  Swift arrays for a hand-written Metal renderer.
- In the project's notes, refer to the scripts as "the postit-to-model skill's scripts/export.sh". Don't write
  out the install path: a plugin's path holds its version and changes with every update.
- If the notes already hold such a path (`…/plugins/cache/…/<version>/…`), replace it with that reference when you
  next touch them, and say so in one line.

## The loop

1. **Read the sketch closely before building.**
   - Put a pixel grid over it: `modelkit.sketch_grid(photo, out, step=100)`. Zoom into details with
     `crop=(x0, y0, x1, y1), zoom=2`.
   - If the photo was taken at an angle (the paper's edges aren't square to the frame), straighten it first.
     Read the paper's four corners off the grid, then run `modelkit.rectify(photo, corners, out, aspect=...)` and
     measure on that. A photo at an angle makes the near end of the drawing look bigger than it is. If a corner is
     out of the frame, extend the paper's visible edges to where they would meet.
   - Trace outlines in sketch pixels around one key centre.
   - Convert everything with one scale constant tied to a known game size ("fits a 1.7 unit hitbox", "the ring's
     radius is 3.1").
   - Name the views. A sketch is usually a front view, a side view, or a front view seen a little from above.
   - A three-quarter or perspective sketch works too. Say that it is one, allow for the foreshortening, and build a
     first pass. Ask for a quick top or side view only if exact proportions matter.
   - Keep the sketch's proportions, above all for the parts that carry the character: claws, eyes, weapons, horns.
     Designers exaggerate them on purpose. Don't tone them down towards real anatomy. When a size could be either
     perspective or exaggeration, take the bigger reading. (A scorpion's near pincer was read as "bigger only
     because it is nearer", both were built small, and that was the designer's first correction.)
2. **Say how you read it in a few short lines**, before or with the first build: what each line is (a panel, a
   recess, a hatch) and what you inferred in 3D.
   - Where the paper ran out on a symmetric design, mirror the half you can see (`modelkit.mirror_x`) and say so.
   - Leave out leftovers of an earlier drawing, and say so.
   - Ask when a mark is ambiguous: the "swooshes" behind a boss's pods were flames, not feathers.
3. **Build it as a script** that imports `modelkit`
   (`sys.path.append(SKILL_DIR + "/scripts"); import modelkit as mk`) and has a `build()` function. Through MCP, run
   it in the open Blender: `ns = {}; exec(open(PATH).read(), ns); ns["build"]()`. Edit the file and run it again;
   don't hand-edit the live scene, so every step can be repeated.
   - Build in a scene of its own: `sc, coll = mk.scene(name)`. Never replace the user's open file. `read_homefile`
     is refused in some permission modes and would lose their work.
   - Use one object per piece that moves on its own. Its origin is its pivot (`mesh_object(..., origin=pivot)`).
   - Materials are colour roles (`mk.material("Body", rgb)`). A name containing "Glow" makes a light.
   - Shapes:
     - `mk.block` makes boxes whose walls lean. One shared lean angle makes a set of models read as one family.
     - `mk.profile_prism` extrudes an outline traced from the sketch.
     - `mk.cylinder` makes 6–10 segments.
     - `mk.lathe` turns a profile into domes, pods, stumps and eyes in sockets.
     - `mk.tube` follows a path for tails, horns, tentacles and cables, tapering if you like.
     - `mk.chain` builds a jointed limb or tail as parented segments, so bending one joint carries the rest.
     - `mk.bevel` and `mk.mirror_x` add modifiers.
     - `mk.merge` and `mk.move`/`mk.rotate` combine and place pieces.
   - Keep it low poly: a small enemy is 300–500 triangles, a boss a few thousand.
   - Animate with ordinary keyframes on objects or parent empties, over the scene's frame range. Build every motion
     the user asked for into the first version.
   - Give each action its own clip with a timeline marker at its start: `mk.clip(sc, "walk", 0)`,
     `mk.clip(sc, "attack", 120)`. Examples: walk and attack; open (played once) and twinkle (looped). Each
     becomes its own named animation in the export. A game plays one clip at a time, so an animation without
     markers is a single clip.
   - Model the emitter, not the effect. Lasers, muzzle flashes, flames and sparks are drawn by the game.
     - Mark where each leaves the model with `mk.marker(coll, "MuzzleTail", location, parent=piece,
       direction=...)`. The marker is exported, so the game knows where to draw the effect.
     - To show the attack in previews, put the beam or flash in `mk.fx_collection(coll)` with a "Glow" material.
       The collection is rendered but never exported.
4. **Show it beside the sketch after every build step.**
   - Use `mk.view_cameras(coll, size)`: CamFront and CamSide match the sketch's views orthographically, CamGame is
     the game's camera angle (30° down by default), and CamIso is three-quarter.
   - Then run `mk.setup_render(sc)`, `mk.render(sc, "CamFront", path)` and `mk.compare(sketch, [renders], out)`.
   - Show front, side and the game angle. A straight front view matches the sketch but reads flat.
   - When the model has lights or FX, render with `mk.setup_render(sc, look="glow")` (EEVEE with bloom).
     Workbench draws a laser or a muzzle flash as flat cardboard.
   - Show motion as a strip of key poses: `mk.motion_strip(sc, "CamGame", [rest, wind-up, strike, ...], out)`.
   - Keep images you read small (800–1100 px wide).
5. **Judge it at the size it will be played at** before calling it done: `mk.game_size_strip(sc, "CamGame", out)`.
   - Close-up approval isn't approval at 50 pt. Thin blades, strips, posts and tip balls turn to noise there.
   - Prefer few thick parts, a stepped body, dark discs instead of blades, and glowing studs.
6. **Save and export.**
   - Save with `mk.save(sc, "art/<name>/<name>.blend")`.
   - Export with `SKILL_DIR/scripts/export.sh art/<name>/<name>.blend --scene <Scene> [--format glb|usdz|swift]
     --out <dir>`.
   - Objects named `_…` or in a collection named Cameras, Helpers or FX stay out of the export: use them for
     floors, guides and preview effects. Markers (`Muzzle…`, `Socket…` empties) go in.
   - Animation goes in as one clip.
7. **Check it where it will be used.**
   - Open the glb in the engine.
   - Open the usdz in Quick Look. It opens on an iPhone from Files or Messages.
   - Or use the web viewer of this skill's repository
     (https://svuorit.github.io/postit-to-low-poly-game-model/viewer/). Drop the glb on it to see the animation,
     Close-up and Game size, glow, and markers.
   - The glb carries baked ambient occlusion in its vertex colours, so creases read in any engine that multiplies
     them in.

## Working with a designer

- Feedback comes short and visual ("too fussy", "thicker claws"). Make one change per round and show it at once.
- Ask for a sketch early when a shape is unclear: a 30-second drawing beats three rounds of guessing. After three
  missed rounds, stop and ask for a sketch or a reference image.
- Show choices (colours, proportions) as renders side by side, not in prose.
- Approval in close-up isn't approval at game size: show both.

## Swift arrays for a Metal renderer (optional)

`--format swift --out DIR` writes `<Name>Model.swift`, `ExportedModel.swift` (the types) and `AllModels.swift`.
Each triangle is 13 floats: three corners, an edge mask for outline lines, and ambient occlusion baked into the
corners. Pieces keep their pivots and get sampled animation tracks. The outline is optional: `--no-glow` writes no
edges. The occlusion is what makes flat low-poly faces read as solid. See `swift-format.md` for the format and how to
draw it.

## Things that bite

- **Animated poses render wrong from the open Blender UI** when the scene isn't the window's active scene. Render
  animation frames headless from the saved file instead.
- **The MCP `*_for_cli` tools** fail until `BLENDER_PATH` is set in the server's config. Headless runs with the
  full path to Blender always work.
- **`mk.save` from the UI** writes a library copy, which leaves the user's open file with an extra scene. Tell them.
- **A Blender upgrade** that renames `Blender.app/Contents/Resources/<version>` breaks an MCP venv made from
  Blender's bundled Python. Recreate it.
- **Renders in one gallery need one background**: `mk.setup_render` uses one dark navy for all of them.
