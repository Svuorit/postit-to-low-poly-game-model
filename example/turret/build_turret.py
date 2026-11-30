"""Turret from a post-it sketch, built live in Blender through the Blender MCP server (the real example this
package grew out of; see example/turret/README.md for the sketch, the renders and the conversation round it).

Reading of the sketch:
  SIVU / ETU  - (side / front) a cowl whose four walls lean 20 degrees (the game's lean), top edges rounded. Every
                wall carries an arch-shaped recessed panel open at the bottom (the inner line of the drawing),
                framed by a rim.
              - the front panel holds a pill-shaped mantlet plate that leans with the wall; one barrel leaves it
                through a round collar (the circle in ETU), with a bore (the dot).
  NOUSEE LUUKUSTA - (rises from a hatch) the turret rides a lift up out of a floor hatch whose two doors slide apart.

Blender axes: Z up, the front (towards the player) is -Y, one Blender unit is one game unit.
Run inside Blender (MCP):  ns = {}; exec(open(PATH).read(), ns); ns["build"]()
Headless, it builds and saves example/turret/turret.blend:
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python example/turret/build_turret.py
Then export it:  skills/postit-to-model/scripts/export.sh example/turret/turret.blend --scene Turret [--format swift]
Everything goes into the scene "Turret", collections "TurretSketch" and "TurretHatch", which a rebuild clears first.
The deck round the hatch is named "_Deck": renders show it, the exporter leaves it out (an app has its own floor).

This script predates the skill's modelkit.py and is kept as it was written in the session, so it builds everything
with bmesh directly. New build scripts can lean on modelkit for scenes, shapes, cameras and comparison sheets.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

S20, C20, T20 = math.sin(math.radians(20)), math.cos(math.radians(20)), math.tan(math.radians(20))

# Cowl (from the sketch's proportions: base ~1:1, height ~0.65 of the base, walls at 20 degrees)
W0, D0, H = 1.56, 1.62, 1.05    # base width (x), base depth (y), height
BEV = 0.15                      # rounding of the top and corner edges
RIM = 0.07                      # flat rim around each arch panel
REC = 0.05                      # depth of the arch panels
ARCH_R = 0.13                   # arch panel corner radius
DOME = 0.03                     # the top bulges a little (the sketch's top line is curved): a raised plateau
DOME_IN = 0.12                  # how far in from the top's edge the plateau starts

# Gun
GUN_Z = 0.46                    # barrel axis height
PLATE_HW = 0.25                 # mantlet half-width (its top is a half circle around the barrel axis)
PLATE_OUT = 0.035               # how far the mantlet stands proud of the wall
COLLAR_R, COLLAR_L = 0.19, 0.10
BARREL_R, BARREL_L = 0.115, 0.46
BORE_R, BORE_D = 0.07, 0.08

# Hatch
HOLE = 1.90                     # square opening
FRAME_W, FRAME_H = 0.12, 0.04
SHAFT = 1.55                    # shaft depth
DOOR_T = 0.05
LIFT_DROP = 1.30                # how far down the turret waits

COLOURS = {                     # viewport / workbench colours (linear), and a rough look for EEVEE
    "Body": (0.50, 0.03, 0.06, 1),
    "Core": (1.00, 0.30, 0.38, 1),
    "Weapon": (0.06, 0.07, 0.11, 1),
    "Armor": (0.95, 0.38, 0.05, 1),
    "Deck": (0.025, 0.03, 0.05, 1),
    "Hatch": (0.12, 0.14, 0.20, 1),
    "Door": (0.08, 0.09, 0.14, 1),
    "Shaft": (0.01, 0.01, 0.015, 1),
}


# ------------------------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------------------------

def material(name):
    m = bpy.data.materials.get("TS_" + name) or bpy.data.materials.new("TS_" + name)
    m.diffuse_color = COLOURS[name]
    m.roughness = 0.35
    m["glow"] = 1 if name == "Core" else 0      # the exporter draws Core as light (the bore's glow)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = COLOURS[name]
        bsdf.inputs["Roughness"].default_value = 0.35
        if name == "Core":
            bsdf.inputs["Emission Color"].default_value = COLOURS[name]
            bsdf.inputs["Emission Strength"].default_value = 6.0
    return m


def mesh_object(name, bm, coll, mats, parent=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(material(m))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def fillet(poly, corners, r, seg):
    """Rounds the given corners of a 2D polygon with arcs of radius r."""
    out = []
    n = len(poly)
    for i, p in enumerate(poly):
        if i not in corners:
            out.append(p)
            continue
        P = Vector(p)
        u1 = (Vector(poly[i - 1]) - P).normalized()
        u2 = (Vector(poly[(i + 1) % n]) - P).normalized()
        ang = u1.angle(u2)
        t1 = P + u1 * (r / math.tan(ang / 2))
        t2 = P + u2 * (r / math.tan(ang / 2))
        c = P + (u1 + u2).normalized() * (r / math.sin(ang / 2))
        a1 = math.atan2((t1 - c).y, (t1 - c).x)
        a2 = math.atan2((t2 - c).y, (t2 - c).x)
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        out += [(c.x + r * math.cos(a1 + da * k / seg), c.y + r * math.sin(a1 + da * k / seg)) for k in range(seg + 1)]
    return out


def prism(bm, poly, frame, t0, t1):
    """A 2D polygon (a, s) in a wall frame (origin, lateral, up, normal), extruded from t0 to t1 along the normal."""
    O, L, U, N = frame
    lo = [bm.verts.new(O + a * L + s * U + t0 * N) for a, s in poly]
    hi = [bm.verts.new(O + a * L + s * U + t1 * N) for a, s in poly]
    faces = [bm.faces.new(lo), bm.faces.new(hi[::-1])]
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        faces.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def walls():
    """The cowl's four wall frames: (origin on the base edge, lateral, up the wall, outward normal), half length."""
    return {
        "front": ((Vector((0, -D0 / 2, 0)), Vector((1, 0, 0)), Vector((0, S20, C20)), Vector((0, -C20, S20))), W0 / 2),
        "back": ((Vector((0, D0 / 2, 0)), Vector((-1, 0, 0)), Vector((0, -S20, C20)), Vector((0, C20, S20))), W0 / 2),
        "right": ((Vector((W0 / 2, 0, 0)), Vector((0, 1, 0)), Vector((-S20, 0, C20)), Vector((C20, 0, S20))), D0 / 2),
        "left": ((Vector((-W0 / 2, 0, 0)), Vector((0, -1, 0)), Vector((S20, 0, C20)), Vector((-C20, 0, S20))), D0 / 2),
    }


def cylinder_y(bm, r, y0, y1, z, seg=8):
    """An octagonal (flat on top) cylinder along the y axis from y0 to y1, axis at height z."""
    m = Matrix.Translation((0, (y0 + y1) / 2, z)) @ Matrix.Rotation(math.radians(90), 4, "X") \
        @ Matrix.Rotation(math.pi / seg, 4, "Z")
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r,
                                depth=abs(y1 - y0), matrix=m)
    return res["verts"]


def wall_y(z):
    """The front wall's y at height z."""
    return -D0 / 2 + z * T20


# ------------------------------------------------------------------------------------------------------------------
# parts
# ------------------------------------------------------------------------------------------------------------------

def build_cowl(coll, parent):
    bm = bmesh.new()
    w1, d1 = W0 - 2 * H * T20, D0 - 2 * H * T20
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    b = [bm.verts.new((sx * W0 / 2, sy * D0 / 2, 0)) for sx, sy in corners]
    t = [bm.verts.new((sx * w1 / 2, sy * d1 / 2, H)) for sx, sy in corners]
    bm.faces.new(b[::-1])
    top = bm.faces.new(t)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((b[i], b[j], t[j], t[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    edges = list(top.edges) + [e for e in bm.edges if (e.verts[0].co.z < 0.5) != (e.verts[1].co.z < 0.5)]
    bmesh.ops.bevel(bm, geom=edges, offset=BEV, offset_type="OFFSET", segments=2, profile=0.5,
                    affect="EDGES", clamp_overlap=True)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    bmesh.ops.inset_individual(bm, faces=[top], thickness=DOME_IN, depth=DOME)
    cowl = mesh_object("Cowl", bm, coll, ["Body"], parent)

    # Arch panels: one cutter per wall, open at the bottom.
    for name, (frame, half) in walls().items():
        s_top = H / C20 - BEV - RIM
        sb = -0.3

        def hw(s):
            return half - s * S20 - BEV * 1.06 - RIM
        poly = fillet([(-hw(sb), sb), (hw(sb), sb), (hw(s_top), s_top), (-hw(s_top), s_top)], {2, 3}, ARCH_R, 3)
        cb = bmesh.new()
        prism(cb, poly, frame, -REC, 0.4)
        cutter = mesh_object("cut_" + name, cb, coll, ["Body"])
        cutter.display_type = "WIRE"
        mod = cowl.modifiers.new("arch_" + name, "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(cowl.evaluated_get(dg))
    old = cowl.data
    cowl.modifiers.clear()
    cowl.data = me
    me.name = "Cowl"
    bpy.data.meshes.remove(old)
    for ob in [o for o in coll.objects if o.name.startswith("cut_")]:
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(data)
    # The base is never seen.
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.99 and f.calc_center_median().z < 0.001],
                     context="FACES")
    bm.to_mesh(me)
    bm.free()
    return cowl


def build_gun(coll, parent):
    frame, _ = walls()["front"]
    # Mantlet: a pill standing on the ground, leaning with the wall, sunk into the arch panel.
    s_c = GUN_Z / C20
    arc = [(PLATE_HW * math.cos(math.pi * k / 8), s_c + PLATE_HW * math.sin(math.pi * k / 8)) for k in range(9)]
    poly = [(PLATE_HW, 0.0)] + arc + [(-PLATE_HW, 0.0)]
    bm = bmesh.new()
    prism(bm, poly, frame, -REC - 0.01, PLATE_OUT)
    for v in bm.verts:            # the wall frame tilts the plate's foot; stand it flat on the ground
        if v.co.z < 0.05:
            v.co.z = 0.0
    plate = mesh_object("Mantlet", bm, coll, ["Weapon"], parent)

    # The gun pivots at the collar (pitch, recoil): an empty on the barrel axis at the wall.
    yw = wall_y(GUN_Z) - PLATE_OUT / C20
    pivot = bpy.data.objects.new("GunPivot", None)
    pivot.empty_display_size = 0.25
    coll.objects.link(pivot)
    pivot.parent = parent
    pivot.location = (0, yw, GUN_Z)

    # The collar stays on the mantlet; the barrel (on the pivot) can slide back into it.
    bm = bmesh.new()
    cylinder_y(bm, COLLAR_R, 0.08, -COLLAR_L, 0)
    collar = mesh_object("Collar", bm, coll, ["Weapon"], parent)
    collar.location = pivot.location

    bm = bmesh.new()
    cylinder_y(bm, BARREL_R, 0.0, -BARREL_L, 0)
    band = BARREL_L * 0.55
    cylinder_y(bm, BARREL_R + 0.022, -band + 0.035, -band - 0.035, 0)
    # Bore: the barrel's front cap, inset and pushed in; it glows (Core).
    cap = min((f for f in bm.faces if f.normal.y < -0.999), key=lambda f: f.calc_center_median().y)
    bmesh.ops.inset_individual(bm, faces=[cap], thickness=BARREL_R - BORE_R, depth=0)
    bore = bmesh.ops.inset_individual(bm, faces=[cap], thickness=0.0, depth=-BORE_D)
    for f in bore["faces"] + [cap]:
        f.material_index = 1
    barrel = mesh_object("Barrel", bm, coll, ["Weapon", "Core"], pivot)
    return plate, pivot, collar, barrel


def ring(bm, hx, hy, profile):
    """Square rings around (0, 0): profile is [(offset outward from the hole edge, z)], joined into quads."""
    loops = []
    for off, z in profile:
        loops.append([bm.verts.new((sx * (hx + off), sy * (hy + off), z))
                      for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    faces = []
    for a, b in zip(loops, loops[1:]):
        for i in range(4):
            j = (i + 1) % 4
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    return loops, faces


def build_hatch(coll):
    h = HOLE / 2
    # Deck around the hole.
    bm = bmesh.new()
    ring(bm, h + FRAME_W, h + FRAME_W, [(0, 0), (5.0, 0)])
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    deck = mesh_object("_Deck", bm, coll, ["Deck"])

    # Frame and shaft as one piece: shaft floor, walls up to the lip, a raised frame with a 20 degree outer chamfer.
    bm = bmesh.new()
    loops, faces = ring(bm, h, h, [(0, -SHAFT), (0, FRAME_H), (FRAME_W - FRAME_H * T20 * 2, FRAME_H), (FRAME_W, 0)])
    floor = bm.faces.new(loops[0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if floor.normal.z < 0:        # the shaft is seen from inside: its floor faces up, its walls the hole's centre
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 1 if f.calc_center_median().z < -0.001 else 0
    frame = mesh_object("HatchFrame", bm, coll, ["Hatch", "Shaft"])

    doors = []
    for side in (-1, 1):
        bm = bmesh.new()
        w, d = h + 0.04, HOLE + 0.08
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((w, d, DOOR_T, 1)))
        # The meeting edge gets a 20 degree chamfer, so the closed doors show a V seam.
        inner_top = [e for e in bm.edges if all(abs(v.co.x + side * w / 2) < 1e-4 and v.co.z > 0 for v in e.verts)]
        bmesh.ops.bevel(bm, geom=inner_top, offset=0.03, offset_type="OFFSET", segments=1, affect="EDGES")
        bmesh.ops.translate(bm, verts=bm.verts, vec=(side * w / 2, 0, -DOOR_T / 2 - 0.004))
        door = mesh_object("Door" + ("R" if side > 0 else "L"), bm, coll, ["Door"])
        doors.append(door)
    return deck, frame, doors


def build_lift(coll, parent):
    bm = bmesh.new()
    s = HOLE - 0.06
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, -0.06)) @ Matrix.Diagonal((s, s, 0.12, 1)))
    bmesh.ops.create_cube(bm, size=1.0,
                          matrix=Matrix.Translation((0, 0, -0.12 - SHAFT / 2)) @ Matrix.Diagonal((0.7, 0.7, SHAFT, 1)))
    return mesh_object("LiftPlatform", bm, coll, ["Hatch"], parent)


# ------------------------------------------------------------------------------------------------------------------
# animation, cameras, render
# ------------------------------------------------------------------------------------------------------------------

def key(ob, path, index, frames):
    for f, v in frames:
        getattr(ob, path)[index] = v
        ob.keyframe_insert(path, index=index, frame=f)


def animate(root, pivot, doors):
    h = HOLE / 2 + 0.04
    for d in doors:
        side = 1 if d.name.endswith("R") else -1
        key(d, "location", 0, [(15, 0.0), (40, side * h)])
    key(root, "location", 2, [(1, -LIFT_DROP), (32, -LIFT_DROP), (80, 0.035), (92, 0.0)])
    y0 = pivot.location.y
    key(pivot, "location", 1, [(1, y0 + 0.30), (88, y0 + 0.30), (104, y0 - 0.03), (112, y0)])


def camera(coll, name, loc, target, ortho_scale):
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.ortho_scale = ortho_scale
    ob = bpy.data.objects.new(name, cam)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def setup_render(sc):
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = True
    sh.object_outline_color = (0, 0, 0)
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.012, 0.014, 0.026)
    world = bpy.data.worlds.get("TS_World") or bpy.data.worlds.new("TS_World")
    world.color = (0.012, 0.014, 0.026)
    sc.world = world
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"


def build():
    sc = bpy.data.scenes.get("Turret") or bpy.data.scenes.new("Turret")
    if bpy.context.window is not None:
        bpy.context.window.scene = sc
    coll = bpy.data.collections.get("TurretSketch")
    if coll:
        for ob in list(coll.objects):
            data = ob.data
            bpy.data.objects.remove(ob)
            if data is not None and data.users == 0:
                (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.cameras).remove(data)
    else:
        coll = bpy.data.collections.new("TurretSketch")
        sc.collection.children.link(coll)
    hatch = bpy.data.collections.get("TurretHatch")
    if hatch:
        for ob in list(hatch.objects):
            data = ob.data
            bpy.data.objects.remove(ob)
            if data is not None and data.users == 0:
                bpy.data.meshes.remove(data)
    else:
        hatch = bpy.data.collections.new("TurretHatch")
        sc.collection.children.link(hatch)

    root = bpy.data.objects.new("TurretLift", None)
    root.empty_display_size = 0.4
    coll.objects.link(root)
    cowl = build_cowl(coll, root)
    plate, pivot, collar, barrel = build_gun(coll, root)
    lift = build_lift(hatch, root)
    deck, frame, doors = build_hatch(hatch)
    animate(root, pivot, doors)

    cams = {
        "CamSide": camera(coll, "CamSide", (8, -0.15, 0.5), (0, -0.15, 0.5), 2.7),
        "CamFront": camera(coll, "CamFront", (0, -8, 0.5), (0, 0, 0.5), 2.7),
        "CamIso": camera(coll, "CamIso", (-5.2, -6.4, 5.6), (0, -0.1, 0.25), 4.2),
    }
    sc.camera = cams["CamIso"]
    setup_render(sc)
    sc.frame_set(130)
    tris = 0
    for o in (cowl, plate, collar, barrel):
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
    return {"objects": [o.name for o in coll.objects] + [o.name for o in hatch.objects], "turret_tris": tris}


def render(outdir, frame=130, views=("CamSide", "CamFront", "CamIso"), size_iso=(1200, 1000)):
    """Orthographic side and front (hatch hidden, like the sketch) and an iso view with the hatch, at one frame."""
    import os
    sc = bpy.data.scenes["Turret"]
    sc.frame_set(frame)
    hatch_layer = sc.view_layers[0].layer_collection.children["TurretHatch"]
    out = {}
    for name in views:
        with_hatch = name == "CamIso"
        hatch_layer.exclude = not with_hatch
        sc.display.shading.show_shadows = with_hatch     # flat views read like the sketch without cast shadows
        sc.camera = bpy.data.objects[name]
        sc.render.resolution_x, sc.render.resolution_y = size_iso if with_hatch else (1000, 700)
        path = os.path.join(outdir, f"turret_{name[3:].lower()}_{frame}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        out[name] = path
    hatch_layer.exclude = False
    sc.display.shading.show_shadows = True
    sc.camera = bpy.data.objects["CamIso"]
    sc.frame_set(130)
    return out


def show_in_viewport():
    """Points the open 3D views at the iso camera with material colours, so the user sees the turret."""
    for area in bpy.context.window.screen.areas:
        if area.type != "VIEW_3D":
            continue
        space = area.spaces.active
        space.shading.type = "SOLID"
        space.shading.color_type = "MATERIAL"
        space.shading.show_cavity = True
        space.region_3d.view_perspective = "CAMERA"
        space.camera = bpy.data.objects["CamIso"]
        space.use_local_camera = False
    return True


if __name__ == "__main__" and bpy.app.background:
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    print(build())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, "turret.blend"))
    os.makedirs(os.path.join(here, "renders"), exist_ok=True)
    print(render(os.path.join(here, "renders")))
