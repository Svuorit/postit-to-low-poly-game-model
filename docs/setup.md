# Setup

You need a Mac with:

- **Blender** 4.2 or newer (developed on 5.2). Scripts expect it at `/Applications/Blender.app`. Set `BLENDER` to
  the binary if yours is elsewhere.
- **Xcode** 16 or newer for the viewer (it uses folder-synchronised groups). An Apple ID is enough to run it on
  your own iPhone.
- **Claude Code** (CLI or desktop) to run the loop.
- The **Blender MCP server**, so Claude can build in the Blender you have open and you can watch the model appear.
  It isn't needed for the headless scripts (export, selftest), only for the live loop.

## 1. Check Blender and the exporter

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python blender/selftest.py
```

This builds a small test model, renders it to `build/selftest/` and exports
`viewer/Viewer/Models/SelftestModel.swift`. It takes about two seconds.

## 2. Check the viewer

Open `viewer/Viewer.xcodeproj` and run it on a simulator, or on your iPhone (pick your team under Signing &
Capabilities). You should see the turret rise out of its hatch. Drag to turn it, pinch to zoom, tap to stop the
turntable and double-tap to reset the camera. **Game size** shows the model at the size it would be in play.

## 3. Connect Blender to Claude (Blender MCP)

Use the official Blender Lab server ([blender.org/lab/mcp-server](https://www.blender.org/lab/mcp-server/); source at
projects.blender.org/lab/blender_mcp). One way to install it without extra tools is to use Blender's own Python:

```bash
PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13   # match your Blender version
$PY -m venv ~/.local/share/blender-mcp/venv
~/.local/share/blender-mcp/venv/bin/pip install "git+https://projects.blender.org/lab/blender_mcp.git@<release tag>"
claude mcp add --scope user blender -- ~/.local/share/blender-mcp/venv/bin/blender-mcp
```

Then install the server's Blender add-on (the `mcp-<version>.zip` from the same release) in Blender. Go to
Preferences → Add-ons → Install from Disk and turn on Auto Start. It listens on localhost:9876. Start a new
Claude Code session so the `blender` tools load. Check by asking Claude to list the objects in your open scene.

Notes:
- If you upgrade Blender, its bundled Python moves and the venv breaks. Make it again.
- The server's `*_for_cli` tools need `BLENDER_PATH` set in its MCP config. The headless scripts here call Blender
  directly and don't need it.

## 4. Give Claude the context

Open Claude Code in this folder (or copy `CLAUDE.md` and `blender/` into your project). Send a photo of a sketch
and say what it is and roughly how big it is in your game. `CLAUDE.md` tells Claude the rest.
