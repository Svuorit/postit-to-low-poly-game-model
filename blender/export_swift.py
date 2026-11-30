"""Exports a model from a .blend to a Swift file the Metal viewer (or your own app) draws.

    blender/export.sh example/lamp/lamp.blend                    # -> viewer/Viewer/Models/LampModel.swift
    blender/export.sh example/lamp/lamp.blend --scene Lamp --name Lamp --out some/dir

Run headless through export.sh (Blender without its UI). It reads the scene as it is, so edit the model in Blender or
re-run its build script, save, then export again.

What it writes (see docs/export-format.md):
- Every visible mesh object is a piece. Pieces are exported in model space at rest, so they sit together as built;
  each keeps its object's origin as its pivot, so the app can turn or move it on its own.
- Each piece is split by material into parts. A part carries the material's viewport colour and whether it is light
  (name contains "Glow", or custom property glow = 1).
- Each triangle is 13 floats: corners a, b, c (x, y, z each), a glow mask (1 = edge b-c glows, 2 = c-a, 4 = a-b),
  then ambient occlusion baked at a, b and c (1 = open, 0 = fully hidden).
- Animation: if anything in the scene is animated, each moving piece gets a track, sampled over the scene's frame
  range: per frame, the 3 x 4 matrix from its rest pose (the frame the file was saved at) to that frame. The viewer
  plays it in a loop. Keyframe objects, parents or empties the usual way; drivers and constraints work too.
- Axes turn from Blender (Z up, front at -Y) to the app's (y up, front at -z): app (x, y, z) = Blender (-X, Z, Y).
  That is a proper rotation, so faces keep their winding.
- Objects whose name starts with "_" and objects in a collection named "Cameras" or "Helpers" are left out.
- A helper named "_Ground", "_Deck" or "_Floor" sets the ground: its top becomes `groundY`, where the viewer lays
  its deck, hiding whatever the model has below (a hatch's shaft). Without one the deck goes under the model.

It also rewrites AllModels.swift in the output folder, listing every exported model there, so the viewer's picker
shows a new model without any hand editing.
"""

import argparse
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aolib  # noqa: E402
from glow import triangles  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DEFAULT_OUT = os.path.join(ROOT, "viewer", "Viewer", "Models")
TO_APP = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # Blender (X, Y, Z) -> app (-X, Z, Y)
SKIP_COLLECTIONS = {"cameras", "helpers"}


def camel(name, upper=False):
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name) if w]
    if not words:
        return "Model" if upper else "piece"
    s = "".join(w[0].upper() + w[1:] for w in words)
    if s[0].isdigit():
        s = "M" + s
    return s if upper else s[0].lower() + s[1:]


def fmt_floats(values, stride=13, indent="        "):
    def f(v):
        v = round(v, 4)
        return str(int(v)) if v == int(v) else f"{v:.4f}".rstrip("0").rstrip(".")
    return [indent + ", ".join(f(v) for v in values[i:i + stride]) + "," for i in range(0, len(values), stride)]


def v3(p):
    return "SIMD3<Float>({:.4f}, {:.4f}, {:.4f})".format(*p)


def skipped(ob):
    if ob.type != "MESH" or ob.hide_render or ob.name.startswith("_"):
        return True
    return any(c.name.lower() in SKIP_COLLECTIONS for c in ob.users_collection)


def pick_scene(name):
    if name:
        sc = bpy.data.scenes.get(name)
        if sc is None:
            sys.exit(f"No scene named {name!r}. Scenes: {[s.name for s in bpy.data.scenes]}")
        return sc
    with_meshes = [s for s in bpy.data.scenes if any(not skipped(o) for o in s.collection.all_objects)]
    if bpy.context.scene in with_meshes:
        return bpy.context.scene
    if not with_meshes:
        sys.exit("No scene in this file has mesh objects to export.")
    return with_meshes[0]


def export(sc, name, out_dir, ao=True, blend_path="", animation=True):
    if bpy.context.window is not None:
        bpy.context.window.scene = sc
    dg = sc.view_layers[0].depsgraph
    dg.update()

    pieces = []
    for ob in sorted(sc.collection.all_objects, key=lambda o: o.name):
        if skipped(ob):
            continue
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        m = TO_APP @ ev.matrix_world
        pivot = TO_APP @ ev.matrix_world.translation
        mats = list(me.materials) or [None]
        used = sorted({p.material_index for p in me.polygons})
        parts = []
        for index in used:
            mat = mats[index] if index < len(mats) else None
            tris = triangles(me, m, index)
            if not tris:
                continue
            colour = tuple(mat.diffuse_color[:3]) if mat else (0.6, 0.6, 0.65)
            glow = bool(mat) and ("glow" in mat.name.lower() or bool(mat.get("glow", 0)))
            parts.append({"material": mat.name if mat else "Default", "colour": colour, "glow": glow, "tris": tris})
        bpy.data.meshes.remove(me)
        spin = ob.get("spin")
        if spin is not None:
            axis = TO_APP.to_3x3() @ Vector(spin[:3])
            spin = (*axis.normalized(), float(spin[3]))
        if parts:
            pieces.append({"name": ob.name, "pivot": tuple(pivot), "spin": spin, "parts": parts, "ob": ob,
                           "track": None})

    if not pieces:
        sys.exit(f"Scene {sc.name!r} has no visible mesh objects.")

    ground = None
    for ob in sc.collection.all_objects:
        if ob.name.lower().startswith(("_ground", "_deck", "_floor")):
            top = max((ob.matrix_world @ Vector(c)).z for c in ob.bound_box)
            ground = top if ground is None else max(ground, top)

    fps = sample_animation(sc, pieces) if animation else None

    # Ambient occlusion: every solid part against the whole model at rest (light parts neither cast nor receive).
    solid = [(p["tris"], 10, Vector()) for pc in pieces for p in pc["parts"] if not p["glow"]]
    bvh = aolib.bvh_of(solid) if (ao and solid) else None
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for pc in pieces:
        for p in pc["parts"]:
            t = p["tris"]
            if bvh is not None and not p["glow"]:
                t = aolib.bake_ao(t, bvh)
            else:
                t = [x for i in range(0, len(t), 10) for x in t[i:i + 10] + [1.0, 1.0, 1.0]]
            p["tris"] = t
            for i in range(0, len(t), 13):
                for c in range(3):
                    q = Vector(t[i + 3 * c:i + 3 * c + 3])
                    lo = Vector(map(min, lo, q))
                    hi = Vector(map(max, hi, q))

    enum = camel(name, upper=True) + "Model"
    src = os.path.relpath(blend_path, ROOT) if blend_path else "a .blend"
    lines = [
        f"// Generated by blender/export_swift.py from {src} (scene \"{sc.name}\"). Do not edit by hand: change the",
        "// model in Blender (or its build script), save, then run blender/export.sh again.",
        "",
        f"/// {name}: {len(pieces)} piece(s), {sum(len(p['tris']) // 13 for pc in pieces for p in pc['parts'])} "
        f"triangles. Size {hi.x - lo.x:.2f} x {hi.y - lo.y:.2f} x {hi.z - lo.z:.2f} (x, y, z; y up, front at -z).",
        f"enum {enum} {{",
        "    static let model = ExportedModel(",
        f"        name: \"{name}\",",
        f"        boundsMin: {v3(lo)}, boundsMax: {v3(hi)},",
        f"        groundY: {'nil' if ground is None else f'{ground:.4f}'},",
        f"        animationFPS: {'nil' if fps is None else f'{fps:g}'},",
        "        pieces: [",
    ]
    arrays, tracks = [], []
    for pc in pieces:
        spin = "nil" if pc["spin"] is None else "SIMD4<Float>({:.4f}, {:.4f}, {:.4f}, {:.2f})".format(*pc["spin"])
        track = "nil"
        if pc["track"] is not None:
            track = camel(pc["name"]) + "Track"
            tracks.append((track, pc["name"], pc["track"]))
        lines.append(f"            ExportedPiece(name: \"{pc['name']}\", pivot: {v3(pc['pivot'])}, spin: {spin}, "
                     f"track: {track}, parts: [")
        for p in pc["parts"]:
            ident = camel(pc["name"]) + camel(p["material"], upper=True)
            while ident in (a[0] for a in arrays):
                ident += "X"
            arrays.append((ident, pc["name"], p))
            lines.append(f"                ExportedPart(material: \"{p['material']}\", color: {v3(p['colour'])}, "
                         f"glow: {'true' if p['glow'] else 'false'}, triangles: {ident}),")
        lines.append("            ]),")
    lines += ["        ])", ""]
    for ident, piece, p in arrays:
        lines.append(f"    /// {piece} / {p['material']}: {len(p['tris']) // 13} triangles.")
        lines.append(f"    static let {ident}: [Float] = [")
        lines += fmt_floats(p["tris"])
        lines.append("    ]")
        lines.append("")
    for ident, piece, t in tracks:
        lines.append(f"    /// {piece}: {len(t) // 12} frames, each a 3 x 4 matrix (columns) from rest to that frame.")
        lines.append(f"    static let {ident}: [Float] = [")
        lines += fmt_floats(t, stride=12)
        lines.append("    ]")
        lines.append("")
    lines[-1] = "}"

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, enum + ".swift")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    write_index(out_dir)
    report = [f"  {pc['name']}: " + ", ".join(f"{p['material']} {len(p['tris']) // 13}" for p in pc["parts"])
              for pc in pieces]
    print(f"Wrote {path}\n" + "\n".join(report))
    return path


def sample_animation(sc, pieces, max_frames=240, max_scan=3000):
    """Samples how each piece moves over the scene's frame range, as matrices from its rest pose (the frame the file
    was saved at) to each frame, in app space. Pieces that never move get no track; frames at the start and end
    where nothing moves are dropped, and a long motion is thinned to `max_frames`. Returns the sampling rate (frames
    a second), or None if nothing moves."""
    if not any(o.animation_data for o in sc.collection.all_objects):
        return None
    rest = sc.frame_current
    frames = list(range(sc.frame_start, min(sc.frame_end, sc.frame_start + max_scan) + 1))
    dg = sc.view_layers[0].depsgraph
    inverse = {id(pc): (TO_APP @ pc["ob"].evaluated_get(dg).matrix_world).inverted() for pc in pieces}
    raw = {id(pc): [] for pc in pieces}
    for f in frames:
        sc.frame_set(f)
        dg.update()
        for pc in pieces:
            d = (TO_APP @ pc["ob"].evaluated_get(dg).matrix_world) @ inverse[id(pc)]
            raw[id(pc)].append([d[r][c] for c in range(4) for r in range(3)])   # 3 x 4, column by column
    sc.frame_set(rest)
    dg.update()

    def same(a, b):
        return all(abs(x - y) < 1e-5 for x, y in zip(a, b))

    moving = [pc for pc in pieces if any(not same(m, raw[id(pc)][0]) for m in raw[id(pc)])]
    if not moving:
        return None
    n = len(frames)
    changes = [k for k in range(1, n) if any(not same(raw[id(pc)][k], raw[id(pc)][k - 1]) for pc in moving)]
    first, last = changes[0] - 1, changes[-1]
    step = max(1, -(-(last - first + 1) // max_frames))
    keep = list(range(first, last + 1, step))
    if keep[-1] != last:
        keep.append(last)
    for pc in moving:
        pc["track"] = [x for k in keep for x in raw[id(pc)][k]]
    return sc.render.fps / sc.render.fps_base / step


def write_index(out_dir):
    """AllModels.swift: every generated model in the folder, for the viewer's picker."""
    names = []
    for fn in sorted(os.listdir(out_dir)):
        if not fn.endswith("Model.swift"):
            continue
        with open(os.path.join(out_dir, fn)) as f:
            head = f.read(600)
        m = re.search(r"^enum (\w+Model) \{", head, re.M)
        if m and "Generated by blender/export_swift.py" in head:
            names.append(m.group(1))
    names.sort(key=lambda n: (n == "SelftestModel", n))   # real models first, the setup check last
    body = ",\n".join(f"        {n}.model" for n in names)
    with open(os.path.join(out_dir, "AllModels.swift"), "w") as f:
        f.write("// Generated by blender/export_swift.py: every exported model in this folder. Do not edit by hand.\n\n"
                "enum AllModels {\n    static let list: [ExportedModel] = [\n" + body + (",\n" if names else "")
                + "    ]\n}\n")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="export.sh FILE.blend")
    ap.add_argument("--scene", help="scene to export (default: the active one, or the first with meshes)")
    ap.add_argument("--name", help="model name (default: the scene's name)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="output folder (default: the viewer's Models folder)")
    ap.add_argument("--no-ao", action="store_true", help="skip ambient occlusion (fast, flat)")
    ap.add_argument("--no-animation", action="store_true", help="export the rest pose only")
    ap.add_argument("--rays", type=int, default=aolib.AO_RAYS, help="AO rays per corner")
    ap.add_argument("--ao-distance", type=float, default=aolib.AO_DISTANCE, help="AO reach in model units")
    args = ap.parse_args(argv)
    aolib.AO_RAYS = args.rays
    aolib.AO_DISTANCE = args.ao_distance
    sc = pick_scene(args.scene)
    export(sc, args.name or sc.name, os.path.abspath(args.out), ao=not args.no_ao, blend_path=bpy.data.filepath,
           animation=not args.no_animation)


if __name__ == "__main__":
    main()
