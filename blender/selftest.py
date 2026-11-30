"""Checks the setup end to end without a sketch: builds a small test model with modelkit, renders it, saves it and
exports it for the viewer.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python blender/selftest.py

Writes build/selftest/ (renders and selftest.blend) and viewer/Viewer/Models/SelftestModel.swift. If this runs and
the viewer shows the Selftest model, Blender, the exporter and Xcode are all set.
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import modelkit as mk  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "build", "selftest")


def build():
    sc, coll = mk.scene("Selftest")
    body = mk.material("Body", (0.62, 0.05, 0.16))
    dark = mk.material("Dark", (0.05, 0.06, 0.08))
    glow = mk.material("CoreGlow", (1.0, 0.55, 0.2), glow=True)

    # A leaning base, a darker collar, a glowing core and three fins that turn about the core.
    base = mk.mesh_object("base", mk.block(1.4, 1.4, 0.45, lean=20), coll, body)
    mk.bevel(base, 0.03)
    collar = mk.mesh_object("collar", mk.block(0.8, 0.8, 0.25, lean=20, z0=0.45), coll, dark)
    mk.bevel(collar, 0.02)
    mk.mesh_object("core", mk.cylinder(0.22, 0.5, seg=6, center=(0, 0, 0.95)), coll, glow)
    fins = [mk.rotate(mk.move(mk.block(0.18, 0.12, 0.14, z0=0.88), (0.55, 0, 0)), a) for a in (0, 120, 240)]
    ring = mk.mesh_object("ring", mk.merge(*fins), coll, body, origin=(0, 0, 0.95))
    mk.spin(ring, (0, 0, 1), 60)
    mk.view_cameras(coll, size=1.6, target=(0, 0, 0.55))
    mk.setup_render(sc)
    return sc


def main():
    os.makedirs(OUT, exist_ok=True)
    sc = build()
    shots = [mk.render(sc, cam, os.path.join(OUT, f"{cam}.png"), size=(800, 640))
             for cam in ("CamFront", "CamSide", "CamGame", "CamIso")]
    mk.stitch([[mk.load(p, height=400) for p in shots]], os.path.join(OUT, "views.png"))
    mk.game_size_strip(sc, "CamGame", os.path.join(OUT, "game_size.png"))
    blend = mk.save(sc, os.path.join(OUT, "selftest.blend"))

    import export_swift
    export_swift.export(sc, "Selftest", export_swift.DEFAULT_OUT, blend_path=blend)
    print("selftest ok:", OUT)


main()
