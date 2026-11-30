# Example: the turret

A turret for an arcade shooter, drawn on a post-it (`sketch.jpg`): a side view and a front view (SIVU, ETU) and a
note, "rises from a hatch" (NOUSEE LUUKUSTA). The scribble in the corner is a crossed-out try. It was the first model
made this way, built live in Blender through the Blender MCP server.

![The post-it, then side, front and from above](../../docs/images/turret.jpg)

## How the sketch was read

- **Cowl.** All four walls lean 20°, the angle used everywhere in the game. The top edges are rounded.
- **Panels.** The inner line on each wall is an arch-shaped recessed panel, open at the bottom and framed by a rim.
- **Gun.** The front panel holds a pill-shaped mantlet plate that leans with the wall. One barrel leaves it
  through a round collar (the circle in the front view), and the dot is its bore.
- **Hatch.** "Rises from a hatch" became a lift. The turret waits below the deck, the hatch's two doors slide
  apart, and it rides up. The barrel slides out once it is up.

The reading is also in `build_turret.py`'s docstring. Keeping it there means the next change starts from what was
meant, not only what was built.

## Numbers

- 374 triangles for the turret itself, plus 82 for the hatch.
- It is modelled at game size. The cowl is 1.56 × 1.08 × 1.62 units and fits the game's 1.7 unit hitbox, with the
  barrel sticking out in front.
- The rise lasts about four seconds at 24 fps and goes into the export as one clip.

## Run it

```bash
# Build the model and save turret.blend plus renders (headless, a couple of seconds)
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python example/turret/build_turret.py

# Export it: glb next to the .blend, or Swift for the repo's viewer
skills/postit-to-model/scripts/export.sh example/turret/turret.blend --scene Turret
skills/postit-to-model/scripts/export.sh example/turret/turret.blend --scene Turret --format swift --out viewer/Viewer/Models
```

Or have Claude run it in your open Blender through MCP:
`ns = {}; exec(open("example/turret/build_turret.py").read(), ns); ns["build"]()`.

## Try the loop on it

Give Claude `sketch.jpg` without the script and see how its reading compares:

> Here's example/turret/sketch.jpg. It's a turret that stands on the floor and fits a 1.7 × 1.6 × 1.7 unit box.
> Don't look at build_turret.py. Read the sketch off a grid, tell me how you read it, then build it with modelkit
> as turret_mine/build_turret.py and show it beside the sketch.

This script predates the skill's `modelkit.py`. It builds everything with bmesh directly, as it was written in the
session. New build scripts can use modelkit for scenes, shapes, cameras and comparison sheets.
