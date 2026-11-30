# This repository

A Claude Code plugin with one skill, `postit-to-model`: a paper sketch becomes a low-poly 3D game model in Blender.
The loop, the rules and the commands are in `skills/postit-to-model/SKILL.md`. Follow it when the user sends a sketch.
The skill's scripts are in `skills/postit-to-model/scripts/`.

Also in the repo:
- `example/turret/`: a real model with its sketch, build script and .blend.
- `viewer/`: an iOS Metal viewer for models exported with `--format swift`. Export into `viewer/Viewer/Models`, then
  build `viewer/Viewer.xcodeproj`.
- `sound/`: sound effects synthesised in Swift (`sound/render.sh`).
- `release/`: a TestFlight upload script.
- `docs/`: setup, prompts and lessons.

```bash
# Check the setup: builds, renders and exports a test model into build/selftest
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python skills/postit-to-model/scripts/selftest.py

# The example turret for the viewer
skills/postit-to-model/scripts/export.sh example/turret/turret.blend --scene Turret --format swift --out viewer/Viewer/Models

# Build the viewer for the simulator
xcodebuild -project viewer/Viewer.xcodeproj -scheme Viewer -destination 'generic/platform=iOS Simulator' build
```
