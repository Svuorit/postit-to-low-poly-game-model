"""Exports the model in a .blend for a game: glTF (.glb, the default), USDZ, or Swift arrays.

    scripts/export.sh FILE.blend                            # -> <Scene>.glb next to FILE.blend
    scripts/export.sh FILE.blend --format usdz              # -> <Scene>.usdz (iOS Quick Look, RealityKit, SceneKit)
    scripts/export.sh FILE.blend --format swift --out DIR   # -> DIR/<Name>Model.swift for a Metal renderer
    options: --scene NAME  --name NAME  --out DIR
    swift only: --no-ao  --no-glow  --no-animation  --rays N  --ao-distance D

- glb works in Unity, Godot, Unreal, three.js, Blender and most engines. USDZ is Apple's format.
- Every visible mesh object of the scene goes in, with its modifiers applied (bevels, mirrors), and so do empties
  named "Muzzle..." or "Socket..." (where the game draws a shot or beam, or attaches something). Objects named
  "_..." and objects in a collection named "Cameras", "Helpers" or "FX" stay out: use them for floors, guides,
  reference images and preview-only effects.
- Animation goes in for every format: keyframes, parents and drivers, over the scene's frame range.
- Ambient occlusion is baked into the vertex colours (COLOR_0), so the model reads as solid in any engine that
  multiplies vertex colours in (--no-ao leaves it out). The ground height of a _Ground/_Deck helper goes into the
  scene's extras as groundY.
- Materials go in with their colours. A material whose name contains "Glow" (or custom property glow = 1) is
  emissive.

Run it headless through export.sh. It reads the saved file, so save after building or editing.
"""

import argparse
import os
import sys

import bpy
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import aolib  # noqa: E402
import export_swift  # noqa: E402


def exportable(sc):
    """The scene's model objects and markers (Muzzle... / Socket... empties), plus the parents they hang from (an
    animated empty moves its children)."""
    obs = {o for o in sc.collection.all_objects if not export_swift.skipped(o) or export_swift.is_marker(o)}
    for o in list(obs):
        p = o.parent
        while p is not None:
            obs.add(p)
            p = p.parent
    return obs


def postprocess_gltf(path, name, ground_y=None):
    """Two fixes to the .glb Blender writes.
    - Blender writes one glTF animation per animated object, and engines play one animation at a time, so a turret
      whose doors, lift and barrel each have an action would play them one by one. They are folded into a single
      animation called `name` (the channels keep their own times, so nothing else changes).
    - The ground height (from a _Ground / _Deck / _Floor helper) goes into the scene's extras as groundY, where a
      viewer can lay its floor (three.js puts it in scene.userData)."""
    import json
    import struct
    data = open(path, "rb").read()
    json_len = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + json_len])
    anims = doc.get("animations", [])
    if len(anims) > 1:
        merged = {"name": name, "channels": [], "samplers": []}
        for a in anims:
            base = len(merged["samplers"])
            merged["samplers"] += a["samplers"]
            for ch in a["channels"]:
                merged["channels"].append(dict(ch, sampler=ch["sampler"] + base))
        doc["animations"] = [merged]
    elif len(anims) == 1:
        anims[0]["name"] = name
    if ground_y is not None:
        for scene in doc.get("scenes", []):
            scene.setdefault("extras", {})["groundY"] = round(ground_y, 4)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    rest = data[20 + json_len:]                       # the binary chunk, unchanged
    out = struct.pack("<I", len(body)) + b"JSON" + body + rest
    open(path, "wb").write(data[:8] + struct.pack("<I", 12 + len(out)) + out)


def ground_height(sc):
    """The top of a _Ground / _Deck / _Floor helper (Blender Z, which is glTF's y), or None."""
    tops = [max((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in sc.collection.all_objects
            if o.name.lower().startswith(("_ground", "_deck", "_floor"))]
    return max(tops) if tops else None


def bake_ao_colors(sc, obs, floor=0.3):
    """Ambient occlusion into a corner colour attribute "AO" on every exported mesh, which the glTF exporter writes
    as COLOR_0. Engines multiply it into the base colour (three.js, Godot and most glTF importers do), so creases,
    wing roots and the foot of a part darken and flat low-poly faces read as solid. Modifiers are applied first,
    in memory only (the file is never saved). Light materials stay at 1. `floor` keeps even a deep crease at 30 %
    of its light."""
    from mathutils.bvhtree import BVHTree
    dg = sc.view_layers[0].depsgraph
    dg.update()
    meshes = [o for o in obs if o.type == "MESH"]
    if meshes and all(o.data.color_attributes.get("AO") for o in meshes):
        return      # already baked (a second export in the same run)
    for o in meshes:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear()
        o.data = me
    dg.update()
    verts, polys = [], []
    for o in meshes:
        mw = o.matrix_world
        k = len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            mat = o.data.materials[p.material_index] if p.material_index < len(o.data.materials) else None
            if not (mat and ("glow" in mat.name.lower() or mat.get("glow", 0))):
                polys.append([k + i for i in p.vertices])
    if not polys:
        return
    bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
    for o in meshes:
        me, mw = o.data, o.matrix_world
        nm = mw.to_3x3().inverted().transposed()
        attr = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        values = [1.0] * (len(me.loops) * 4)
        for p in me.polygons:
            mat = me.materials[p.material_index] if p.material_index < len(me.materials) else None
            if mat and ("glow" in mat.name.lower() or mat.get("glow", 0)):
                continue
            n = (nm @ p.normal).normalized()
            centre = mw @ p.center
            dirs = aolib.hemisphere(n)
            for li in p.loop_indices:
                corner = mw @ me.vertices[me.loops[li].vertex_index].co
                origin = corner + (centre - corner) * 0.04 + n * 0.004
                hits = 0.0
                for d in dirs:
                    loc, _, _, dist = bvh.ray_cast(origin, d, aolib.AO_DISTANCE)
                    if loc is not None:
                        hits += 1 - dist / aolib.AO_DISTANCE
                ao = 1 - min(1.0, hits / aolib.AO_RAYS * aolib.AO_STRENGTH)
                v = floor + (1 - floor) * ao
                values[li * 4:li * 4 + 3] = (v, v, v)
        attr.data.foreach_set("color", values)
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = me.color_attributes.find("AO")


def export_standard(sc, fmt, path, ao=True):
    """glb or usdz through Blender's own exporters. They work on the window's scene, so `sc` is made that scene
    first (headless Blender keeps one window in its window manager; overriding only the context's scene crashed
    Blender 5.2 in a depsgraph update)."""
    obs = exportable(sc)
    ground = ground_height(sc)
    if ao:
        bake_ao_colors(sc, obs)
    win = bpy.context.window or bpy.data.window_managers[0].windows[0]
    win.scene = sc
    vl = sc.view_layers[0]
    with bpy.context.temp_override(window=win):
        for o in sc.objects:
            o.select_set(o in obs, view_layer=vl)
        if fmt == "glb":
            # use_active_scene: without it the exporter walks every scene in the file, and a factory-startup
            # file still holds the default scene with its (selected) cube.
            opts = dict(filepath=path, export_format="GLB", use_selection=True, use_active_scene=True,
                        export_apply=True, export_animations=True, export_yup=True)
            try:    # Blender 4.2+: write the active colour attribute (the AO) as COLOR_0
                bpy.ops.export_scene.gltf(**opts, export_vertex_color="ACTIVE")
            except TypeError:
                bpy.ops.export_scene.gltf(**opts, export_colors=True)
            postprocess_gltf(path, sc.name, ground)
        else:
            bpy.ops.wm.usd_export(filepath=path, selected_objects_only=True, export_animation=True,
                                  export_materials=True)
    print(f"Wrote {path} ({len([o for o in obs if o.type == 'MESH'])} meshes)")
    return path


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="export.sh FILE.blend")
    ap.add_argument("--format", choices=("glb", "usdz", "swift"), default="glb")
    ap.add_argument("--scene", help="scene to export (default: the active one, or the first with meshes)")
    ap.add_argument("--name", help="model name (default: the scene's name)")
    ap.add_argument("--out", help="output folder (default: next to the .blend)")
    ap.add_argument("--no-ao", action="store_true", help="skip baked ambient occlusion (fast, flat)")
    ap.add_argument("--no-glow", action="store_true", help="swift: no outline edges (all edge masks 0)")
    ap.add_argument("--no-animation", action="store_true", help="swift: the rest pose only")
    ap.add_argument("--rays", type=int, default=aolib.AO_RAYS, help="AO rays per corner")
    ap.add_argument("--ao-distance", type=float, default=aolib.AO_DISTANCE, help="AO reach in model units")
    args = ap.parse_args(argv)

    sc = export_swift.pick_scene(args.scene)
    name = args.name or sc.name
    out = os.path.abspath(args.out or os.path.dirname(bpy.data.filepath) or ".")
    os.makedirs(out, exist_ok=True)
    if args.format == "swift":
        aolib.AO_RAYS = args.rays
        aolib.AO_DISTANCE = args.ao_distance
        export_swift.export(sc, name, out, ao=not args.no_ao, blend_path=bpy.data.filepath,
                            animation=not args.no_animation, glow=not args.no_glow)
    else:
        aolib.AO_RAYS = args.rays
        aolib.AO_DISTANCE = args.ao_distance
        export_standard(sc, args.format, os.path.join(out, f"{name}.{args.format}"), ao=not args.no_ao)


if __name__ == "__main__":
    main()
