# Setup

You need:

- **Claude Code** (CLI or desktop).
- **Blender** 4.2 or newer (developed on 5.2). The scripts expect it at `/Applications/Blender.app`. Set `BLENDER`
  to the binary if yours is elsewhere.
- **Optional: the Blender MCP server.** With it, Claude builds in the Blender you have open, and you watch the model
  appear. Without it, Claude runs the same build scripts headless and shows you renders.
- **Optional: Xcode 16+** for the repo's Metal viewer (Swift export). glb and usdz don't need it.

## 1. Install the skill

As a plugin, in Claude Code:

```
/plugin marketplace add Svuorit/postit-to-low-poly-game-model
/plugin install postit-to-low-poly-game-model@svuorit
```

Or copy the skill folder by hand, for yourself or for one project:

```bash
git clone https://github.com/Svuorit/postit-to-low-poly-game-model
cp -R postit-to-low-poly-game-model/skills/postit-to-model ~/.claude/skills/          # every project
cp -R postit-to-low-poly-game-model/skills/postit-to-model <your project>/.claude/skills/   # one project
```

Start a new Claude Code session so the skill loads.

## 2. Check Blender and the exporters

Ask Claude: "Run the postit-to-model selftest." Or run it yourself, from the plugin or skill folder:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python skills/postit-to-model/scripts/selftest.py
```

It builds a small test model, renders it, and exports it as glb, usdz and Swift into `build/selftest/`. It takes a
few seconds and ends with "selftest ok".

## 3. Connect Blender to Claude (Blender MCP, optional)

Use the official Blender Lab server ([blender.org/lab/mcp-server](https://www.blender.org/lab/mcp-server/); source at
projects.blender.org/lab/blender_mcp). One way to install it without extra tools is to use Blender's own Python:

```bash
PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13   # match your Blender version
$PY -m venv ~/.local/share/blender-mcp/venv
~/.local/share/blender-mcp/venv/bin/pip install "git+https://projects.blender.org/lab/blender_mcp.git@<release tag>"
claude mcp add --scope user blender -- ~/.local/share/blender-mcp/venv/bin/blender-mcp
```

Then install the server's Blender add-on (the `mcp-<version>.zip` from the same release) in Blender. Go to
Preferences → Add-ons → Install from Disk and turn on Auto Start. It listens on localhost:9876. Start a new Claude
Code session so the `blender` tools load. Check by asking Claude to list the objects in your open scene.

Notes:
- If you upgrade Blender, its bundled Python moves and the venv breaks. Make it again.
- The server's `*_for_cli` tools need `BLENDER_PATH` set in its MCP config. The skill's scripts call Blender
  directly and don't need it.

## 4. The web viewer

[svuorit.github.io/postit-to-low-poly-game-model/viewer](https://svuorit.github.io/postit-to-low-poly-game-model/viewer/)
opens any .glb: drop it on the page or use Open .glb.
- It plays the animation and turns the model slowly. Drag to turn it, scroll to zoom, double-click to reset.
- **Game size** shows the model about 56 pt tall, as in play.
- **Glow** adds bloom to emissive parts.
- **Markers** shows the Muzzle and Socket empties as arrows.
- A model with several clips (timeline markers in the .blend) gets a clip menu next to its name.
- `?src=<url of a .glb>` opens a model straight from a link.

It is one HTML file (`docs/viewer/index.html`). To run it locally, serve the `docs` folder
(`python3 -m http.server -d docs`) and open `localhost:8000/viewer/`.

## 5. The Metal viewer (optional)

Export a model with `--format swift --out viewer/Viewer/Models`, open `viewer/Viewer.xcodeproj` and run it on a
simulator, or on your iPhone (pick your team under Signing & Capabilities).
- Drag to turn the model, pinch to zoom, tap to stop the turntable and double-tap to reset the camera.
- **Game size** shows the model at the size it would be in play.
- **Solid** is flat-shaded faces with baked occlusion. **Neon** adds glowing outlines.
