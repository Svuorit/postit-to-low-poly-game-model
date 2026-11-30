"""Checks the setup end to end without a sketch: builds a small test model with modelkit, renders it, saves it and
exports it in every format.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python <skill>/scripts/selftest.py [-- OUT]

Writes into OUT (default ./build/selftest): the renders, views.png, game_size.png, glow.png, selftest.blend, Selftest.glb,
Selftest.usdz and SelftestModel.swift. If it ends with "selftest ok", Blender and the exporters work.
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import modelkit as mk  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(ARGS[0] if ARGS else os.path.join("build", "selftest"))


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
    # Two clips: "idle" (the collar bobs) and "spin" (the ring turns once).
    sc.frame_start, sc.frame_end = 0, 80
    for f, z in ((0, 0.45), (20, 0.5), (40, 0.45)):
        collar.location.z = z - 0.45
        collar.keyframe_insert("location", index=2, frame=f)
    for f, a in ((40, 0.0), (80, 6.2832)):
        ring.rotation_euler.z = a
        ring.keyframe_insert("rotation_euler", index=2, frame=f)
    ring.rotation_euler.z = 0
    collar.location.z = 0
    mk.clip(sc, "idle", 0)
    mk.clip(sc, "spin", 40)
    # Where the beacon shoots from, and a preview-only beam: the marker is exported, the beam is not.
    mk.marker(coll, "MuzzleTop", (0, 0, 1.2), direction=(0, 0, 1))
    fx = mk.fx_collection(coll)
    beam = mk.mesh_object("Beam", mk.cylinder(0.06, 1.6, seg=6, center=(0, 0, 2.0)), fx,
                          mk.material("BeamGlow", (1.0, 0.25, 0.35), glow=True))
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
    mk.setup_render(sc, look="glow")
    mk.render(sc, "CamIso", os.path.join(OUT, "glow.png"), size=(800, 640))
    mk.setup_render(sc)
    blend = mk.save(sc, os.path.join(OUT, "selftest.blend"))

    import export_model
    import export_swift
    export_model.export_standard(sc, "glb", os.path.join(OUT, "Selftest.glb"))
    export_model.export_standard(sc, "usdz", os.path.join(OUT, "Selftest.usdz"))
    export_swift.export(sc, "Selftest", OUT, blend_path=blend)
    print("selftest ok:", OUT)


main()
