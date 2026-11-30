"""postit-to-model: helpers for Blender build scripts (Blender 4.2+ / 5.x, run inside Blender).

A build script turns one paper sketch into one low-poly model. It imports this module, builds the model in a scene
of its own (so the file the user has open is never replaced), renders it beside the sketch and saves a .blend that
`export.sh` turns into glb, usdz or Swift.

Conventions (the exporters rely on them):
- Blender Z is up, the model's front (the side the camera sees) faces -Y, and 1 Blender unit is 1 app unit.
- One object per piece that moves on its own. The object's origin is its pivot.
- A material is a colour role. The exporter takes the colour from the material's viewport colour
  (`diffuse_color`). A material whose name contains "Glow", or that has the custom property glow = 1, is drawn as
  light: filled with its colour, no shading, no ambient occlusion.
- Edges glow where faces bend more than 28 degrees, on open edges and on edges marked Sharp. Mark Seam turns an
  edge's glow off. See glow.py.

Typical use from a build script run through the Blender MCP server:

    import sys; sys.path.append("<skill dir>/scripts")
    import modelkit
    sc, coll = modelkit.scene("Lamp")
    body = modelkit.material("Body", (0.55, 0.08, 0.12))
    bm = modelkit.block(1.2, 0.8, 0.6, lean=20)
    modelkit.mesh_object("body", bm, coll, body)
    modelkit.view_cameras(coll, size=2.0)
    modelkit.setup_render(sc)
    modelkit.render(sc, "CamGame", "/tmp/lamp_game.png")
"""

import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

GAME_PITCH = 30.0      # degrees: how steeply the app's camera looks down at the model (the viewer uses the same)
BACKGROUND = (0.012, 0.014, 0.026)   # dark navy: the same as the viewer's floor and the gallery


# ---------------------------------------------------------------------------------------------------------------
# Scene, collections, materials
# ---------------------------------------------------------------------------------------------------------------

def scene(name, clear=True):
    """A scene of its own named `name` and its main collection, emptied if `clear`. Building in a separate scene
    leaves the user's open file alone (replacing it with read_homefile is refused in some permission modes)."""
    sc = bpy.data.scenes.get(name) or bpy.data.scenes.new(name)
    if clear:
        for ob in list(sc.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        for c in list(sc.collection.children_recursive):
            bpy.data.collections.remove(c)
    coll = bpy.data.collections.new(name + "Model")
    sc.collection.children.link(coll)
    sc.unit_settings.system = "METRIC"
    sc.render.fps = 60
    if bpy.context.window is not None:
        bpy.context.window.scene = sc
    return sc, coll


def collection(parent, name):
    """A child collection (cameras and helpers go in their own, so the exporter can leave them out)."""
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def material(name, rgb, glow=False):
    """A material used as a colour role. `rgb` is linear (0...1). Viewport and Workbench renders show
    `diffuse_color`, and so does the app. EEVEE gets a matching Principled or Emission node, so a render there looks
    much the same."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    m["glow"] = 1 if glow else 0
    try:
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if glow:
            sh = nt.nodes.new("ShaderNodeEmission")
            sh.inputs["Color"].default_value = (*rgb, 1.0)
            sh.inputs["Strength"].default_value = 3.0
        else:
            sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
            sh.inputs["Base Color"].default_value = (*rgb, 1.0)
            sh.inputs["Roughness"].default_value = 0.35
        nt.links.new(sh.outputs[0], out.inputs["Surface"])
    except (AttributeError, KeyError):
        pass   # node setup is a nicety for EEVEE; the app and Workbench only read diffuse_color
    return m


def is_glow(mat):
    return mat is not None and ("glow" in mat.name.lower() or bool(mat.get("glow", 0)))


# ---------------------------------------------------------------------------------------------------------------
# Low-poly shapes (bmesh). Every function returns a new BMesh; mesh_object() turns it into an object.
# ---------------------------------------------------------------------------------------------------------------

def world(ob):
    """An object's world matrix from its own and its parents' transforms, correct even before Blender has
    re-evaluated the scene (matrix_world lags behind freshly set locations until the next depsgraph update)."""
    m = ob.matrix_basis.copy()
    while ob.parent is not None:
        m = ob.parent.matrix_basis @ ob.matrix_parent_inverse @ m
        ob = ob.parent
    return m


def _bm():
    return bmesh.new()


def block(w, d, h, lean=0.0, z0=0.0, lean_y=None):
    """A box `w` wide (X), `d` deep (Y) and `h` tall (Z), standing on z0, whose walls lean inwards by `lean`
    degrees (0 = a plain box; the top shrinks by h * tan(lean) on each side). `lean_y` leans the front and back
    walls differently from the sides. A leaning block reads as one family of shapes when everything uses the same
    angle, which is the cheapest way to make a set of models look designed together."""
    bm = _bm()
    ix = h * math.tan(math.radians(lean))
    iy = h * math.tan(math.radians(lean if lean_y is None else lean_y))
    bx, by = w / 2, d / 2
    tx, ty = max(bx - ix, 0.001), max(by - iy, 0.001)
    bottom = [bm.verts.new((x, y, z0)) for x, y in ((-bx, -by), (bx, -by), (bx, by), (-bx, by))]
    top = [bm.verts.new((x, y, z0 + h)) for x, y in ((-tx, -ty), (tx, -ty), (tx, ty), (-tx, ty))]
    bm.faces.new(list(reversed(bottom)))
    bm.faces.new(top)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    bm.normal_update()
    return bm


def profile_prism(points, depth, plane="XZ", offset=0.0):
    """A flat outline extruded into a slab: the most direct way to turn a traced sketch view into a shape.
    `points` are (u, v) pairs of the outline in order. `plane` "XZ" is the front view (u = X, v = Z), extruded
    along Y from offset - depth/2 to offset + depth/2; "YZ" is the side view (u = Y, v = Z) extruded along X;
    "XY" is the top view (u = X, v = Y) extruded along Z."""
    bm = _bm()
    h = depth / 2

    def place(u, v, w):
        if plane == "XZ":
            return (u, w, v)
        if plane == "YZ":
            return (w, u, v)
        return (u, v, w)

    front = [bm.verts.new(place(u, v, offset - h)) for u, v in points]
    back = [bm.verts.new(place(u, v, offset + h)) for u, v in points]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(points)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[j], front[i], back[i], back[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def cylinder(r, length, axis="Z", seg=8, r2=None, center=(0, 0, 0)):
    """A low-poly cylinder (a cone or frustum with `r2`) along `axis`, centred on `center`. Few segments on
    purpose: 6 to 10 reads as round at app size and keeps the glowing outline clean."""
    bm = _bm()
    r2 = r if r2 is None else r2
    a, b = [], []
    for i in range(seg):
        t = 2 * math.pi * (i + 0.5) / seg
        c, s = math.cos(t), math.sin(t)
        a.append((c * r, s * r, -length / 2))
        b.append((c * r2, s * r2, length / 2))
    va = [bm.verts.new(p) for p in a]
    vb = [bm.verts.new(p) for p in b]
    bm.faces.new(list(reversed(va)))
    bm.faces.new(vb)
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((va[i], va[j], vb[j], vb[i]))
    turn = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"),
            "Y": Matrix.Rotation(-math.pi / 2, 4, "X")}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ turn, verts=bm.verts)
    bm.normal_update()
    return bm


def lathe(profile, seg=8, center=(0, 0, 0)):
    """A shape turned round the Z axis: domes, pods, stumps, vases, eyes in sockets. `profile` is a list of
    (radius, z) pairs from the bottom up; a radius of 0 closes that end to a point, otherwise the end is capped.
    Few segments on purpose: 6 to 10 reads as round at game size."""
    bm = _bm()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
            continue
        ring = []
        for i in range(seg):
            t = 2 * math.pi * (i + 0.5) / seg
            ring.append(bm.verts.new((math.cos(t) * r, math.sin(t) * r, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return bm


def _frames(points):
    """A tangent and a normal at each point of a polyline, carried along without twisting (parallel transport)."""
    pts = [Vector(p) for p in points]
    tangents = []
    for i in range(len(pts)):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tangents.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
    normal = tangents[0].cross(up).normalized()
    normals = [normal]
    for t0, t1 in zip(tangents, tangents[1:]):
        axis = t0.cross(t1)
        if axis.length > 1e-6:
            normal = Matrix.Rotation(t0.angle(t1), 3, axis.normalized()) @ normal
        normals.append(normal.normalized())
    return pts, tangents, normals


def tube(points, radii, seg=6, caps=True):
    """A low-poly tube along a polyline: tails, tentacles, cables, curved horns. `radii` is one radius or one per
    point (taper it to a point with 0 at the end). Its cross-sections don't twist along the path."""
    pts, tangents, normals = _frames(points)
    rs = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    bm = _bm()
    rings = []
    for p, t, n, r in zip(pts, tangents, normals, rs):
        b = t.cross(n)
        if r <= 1e-6:
            rings.append([bm.verts.new(p)])
            continue
        rings.append([bm.verts.new(p + (n * math.cos(2 * math.pi * (i + 0.5) / seg)
                                        + b * math.sin(2 * math.pi * (i + 0.5) / seg)) * r) for i in range(seg)])
    for a, c in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1 and len(c) > 1:
                bm.faces.new((a[0], c[i], c[j]))
            elif len(c) == 1 and len(a) > 1:
                bm.faces.new((a[i], c[0], a[j]))
            elif len(a) > 1:
                bm.faces.new((a[i], c[i], c[j], a[j]))
    if caps and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if caps and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def chain(name, points, radii, coll, mats, seg=6, parent=None, gap=0.02):
    """A jointed limb or tail as a chain of objects, one segment between each pair of points, each parented to
    the one before with its origin (pivot) at its first point. Turn any joint and everything after it follows:
    a scorpion's tail, a leg, a tentacle. `radii` is one radius or one per point. `gap` leaves a little space at
    each joint so the segments read as separate plates. Returns the objects, root first."""
    pts = [Vector(p) for p in points]
    rs = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    obs = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        d = (b - a)
        g = min(gap, d.length * 0.2)
        a2 = a + d.normalized() * (g / 2 if i > 0 else 0)
        b2 = b - d.normalized() * (g / 2 if i < len(pts) - 2 else 0)
        bm = tube([a2, b2], [rs[i], rs[i + 1]], seg=seg)
        ob = mesh_object(f"{name}{i}", bm, coll, mats, origin=tuple(a), parent=obs[-1] if obs else parent)
        obs.append(ob)
    return obs


def merge(*bms):
    """One BMesh holding all the given ones (they stay separate shells: fine for low poly, no booleans needed)."""
    out = _bm()
    for b in bms:
        me = bpy.data.meshes.new("_merge")
        b.to_mesh(me)
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
        b.free()
    return out


def move(bm, offset):
    bmesh.ops.translate(bm, vec=Vector(offset), verts=bm.verts)
    return bm


def rotate(bm, degrees, axis="Z", pivot=(0, 0, 0)):
    m = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-Vector(pivot))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def mesh_object(name, bm, coll, mats, parent=None, origin=(0, 0, 0)):
    """An object from a BMesh, linked to `coll`. `mats` is one material or a list (faces keep their material_index).
    `origin` is the piece's pivot in model space: the mesh is shifted so the object's origin sits there."""
    me = bpy.data.meshes.new(name)
    if origin != (0, 0, 0):
        bmesh.ops.translate(bm, vec=-Vector(origin), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    coll.objects.link(ob)
    ob.location = origin
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = world(parent).inverted()
    return ob


def bevel(ob, width=0.025, angle=30.0, segments=1):
    """A small bevel on edges sharper than `angle`: catches light on the corners and doubles the glowing outline
    into two thin lines on a hard corner. Kept as a modifier; the exporter applies it."""
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle)
    return mod


def mirror_x(ob, bisect=True):
    """Mirror across X = 0. Use it to complete a symmetric design whose half ran off the paper: model the half you
    can see, then mirror."""
    mod = ob.modifiers.new("Mirror", "MIRROR")
    mod.use_axis = (True, False, False)
    mod.use_bisect_axis = (bisect, False, False)
    mod.use_clip = True
    return mod


def spin(ob, axis=(0, 0, 1), degrees_per_second=90.0):
    """Marks a piece to turn about its pivot in the viewer (exported as a hint; Blender axes)."""
    ob["spin"] = (*axis, degrees_per_second)
    return ob


def marker(coll, name, location, parent=None, direction=(0, -1, 0)):
    """An empty marking where something leaves the model: a shot, a beam, a flame (name it "Muzzle..."), or where
    something attaches ("Socket..."). Parent it to the piece it rides on, so it follows the animation. Its local
    +Y points along `direction`. The exporters keep it as a node (glb, usdz) or a marker (Swift); the game draws
    the effect there. Model the emitter, never the effect itself."""
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "SINGLE_ARROW"
    ob.empty_display_size = 0.3
    coll.objects.link(ob)
    ob.location = location
    ob.rotation_euler = Vector(direction).to_track_quat("Y", "Z").to_euler()
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = world(parent).inverted()
    return ob


def clip(sc, name, frame):
    """Starts a named animation clip at `frame` (a timeline marker). Each clip runs to the next marker, the last to
    the scene's end frame, and is exported as its own animation: "walk" and "attack", or "open" (play once) and
    "twinkle" (loop). Without markers the whole timeline is one clip."""
    m = sc.timeline_markers.get(name) or sc.timeline_markers.new(name, frame=frame)
    m.frame = frame
    return m


def fx_collection(parent_coll):
    """A collection named "FX" for preview-only effects: a laser beam, a muzzle flash, flames. Renders show them so
    the designer sees the attack; the exporters leave them out, because the game draws effects itself."""
    c = bpy.data.collections.get("FX")
    if c is None:
        c = bpy.data.collections.new("FX")
        parent_coll.children.link(c)
    return c


# ---------------------------------------------------------------------------------------------------------------
# Cameras and renders
# ---------------------------------------------------------------------------------------------------------------

def ortho_camera(coll, name, direction, target=(0, 0, 0), scale=3.0, dist=40.0):
    """An orthographic camera looking at `target` from `direction` (it needn't be normalised)."""
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.ortho_scale = scale
    cam.clip_end = dist * 4
    ob = bpy.data.objects.new(name, cam)
    coll.objects.link(ob)
    loc = Vector(target) + Vector(direction).normalized() * dist
    ob.location = loc
    ob.rotation_euler = (Vector(target) - loc).to_track_quat("-Z", "Y").to_euler()
    return ob


def view_cameras(parent_coll, size, target=(0, 0, 0), pitch=GAME_PITCH, yaw=-25.0):
    """Cameras in a collection of their own: CamFront, CamSide and CamTop match the sketch's views (orthographic,
    so outlines can be laid over the sketch), CamGame sees the model as the app's camera does (`pitch` down) and
    CamIso from a turned three-quarter angle. `size` is the model's largest dimension."""
    coll = collection(parent_coll, "Cameras")
    s = size * 1.35
    ortho_camera(coll, "CamFront", (0, -1, 0), target, s)
    ortho_camera(coll, "CamSide", (1, 0, 0), target, s)
    ortho_camera(coll, "CamTop", (0, 0, 1), target, s)
    p = math.radians(pitch)
    ortho_camera(coll, "CamGame", (0, -math.cos(p), math.sin(p)), target, s)
    y = math.radians(yaw)
    ortho_camera(coll, "CamIso", (math.sin(-y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p) + 0.25),
                 target, s)
    return coll


def setup_render(sc, background=BACKGROUND, look="solid"):
    """look "solid": Workbench with material colours, cavity and an outline. Fast (well under a second a frame) and
    close to how the model reads in a game. Use it for shape reviews.
    look "glow": EEVEE with a key and a rim light and bloom, so glowing materials, lasers and flames read as light
    rather than as cardboard. Use it whenever the model has lights or an FX collection."""
    if look == "glow":
        return _setup_glow(sc, background)
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = True
    sh.object_outline_color = (0, 0, 0)
    sh.show_shadows = False
    sh.background_type = "VIEWPORT"
    sh.background_color = background
    world = bpy.data.worlds.get("MK_World") or bpy.data.worlds.new("MK_World")
    world.color = background
    sc.world = world
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"


def _setup_glow(sc, background):
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"     # AgX washes saturated reds and fire out to pink
    sc.eevee.taa_render_samples = 32
    world = bpy.data.worlds.get("MK_WorldGlow") or bpy.data.worlds.new("MK_WorldGlow")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*background, 1)
    bg.inputs[1].default_value = 1.0
    sc.world = world
    if not any(o.type == "LIGHT" for o in sc.objects):
        for name, energy, colour, direction in (("MK_Key", 2.2, (1.0, 0.95, 0.9), (-0.6, -1.0, 1.2)),
                                                ("MK_Rim", 1.4, (0.55, 0.65, 1.0), (0.8, 1.0, 0.9))):
            lt = bpy.data.lights.new(name, "SUN")
            lt.energy = energy
            lt.color = colour
            ob = bpy.data.objects.new(name, lt)
            sc.collection.objects.link(ob)
            ob.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    try:   # bloom through the compositor (Blender 5 node groups); skipped quietly where the API differs
        ng = bpy.data.node_groups.get("MK_Bloom")
        if ng is None:
            ng = bpy.data.node_groups.new("MK_Bloom", "CompositorNodeTree")
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            rl = ng.nodes.new("CompositorNodeRLayers")
            gl = ng.nodes.new("CompositorNodeGlare")
            out = ng.nodes.new("NodeGroupOutput")
            ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
            ng.links.new(gl.outputs["Image"], out.inputs["Image"])
        for n in ng.nodes:
            if n.bl_idname == "CompositorNodeRLayers":
                n.scene = sc
            if n.bl_idname == "CompositorNodeGlare":
                for key, value in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 1.0), ("Strength", 0.6),
                                   ("Size", 0.65)):
                    try:
                        n.inputs[key].default_value = value
                    except (TypeError, KeyError):
                        pass
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
    except (AttributeError, KeyError, TypeError):
        pass
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"


def render(sc, cam, path, size=(1000, 800), frame=None):
    """Renders `sc` through camera object `cam` (a name) to `path` (PNG). Returns the path."""
    if frame is not None:
        sc.frame_set(frame)
    sc.camera = bpy.data.objects[cam]
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return path


def show_in_viewport(cam="CamIso"):
    """Points the open 3D views through `cam` with material colours, so the user sees what was built."""
    if bpy.context.window is None:
        return False
    for area in bpy.context.window.screen.areas:
        if area.type != "VIEW_3D":
            continue
        space = area.spaces.active
        space.shading.type = "SOLID"
        space.shading.color_type = "MATERIAL"
        space.shading.show_cavity = True
        space.camera = bpy.data.objects[cam]
        space.region_3d.view_perspective = "CAMERA"
    return True


def save(sc, path):
    """Writes the scene (and what it uses) to its own .blend. In the UI it writes a library copy and leaves the
    open file as it was (it now holds an extra scene: tell the user). Headless, it saves the whole file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if bpy.app.background:
        bpy.context.window_manager  # noqa: B018 (keeps linters quiet; nothing to do)
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    else:
        bpy.data.libraries.write(path, {sc}, fake_user=True)
    return path


# ---------------------------------------------------------------------------------------------------------------
# Images: reading the sketch closely and laying renders beside it (numpy inside Blender; no PIL needed)
# ---------------------------------------------------------------------------------------------------------------

def load(path, crop=None, height=None):
    """An image as a top-down float array (h, w, 4). `crop` is (x0, y0, x1, y1) in pixels from the top left;
    `height` scales it (nearest neighbour) to that many pixels tall."""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1].copy()
    bpy.data.images.remove(im)
    if crop:
        x0, y0, x1, y1 = crop
        a = a[y0:y1, x0:x1]
    if height and a.shape[0] != height:
        ys = (np.arange(height) * a.shape[0] / height).astype(int)
        nw = max(1, int(round(a.shape[1] * height / a.shape[0])))
        xs = (np.arange(nw) * a.shape[1] / nw).astype(int)
        a = a[ys][:, xs]
    return a


def write_png(a, path):
    """Writes a top-down float array (h, w, 4) as a PNG."""
    h, w = a.shape[:2]
    img = bpy.data.images.new("_mk_out", w, h, alpha=False)
    img.pixels.foreach_set(a[::-1].ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def stitch(rows, out, gap=12, bg=0.07):
    """Rows of images (arrays from load()) into one PNG sheet."""
    import numpy as np
    W = max(sum(a.shape[1] for a in row) + gap * (len(row) + 1) for row in rows)
    H = sum(max(a.shape[0] for a in row) for row in rows) + gap * (len(rows) + 1)
    canvas = np.full((H, W, 4), bg, np.float32)
    canvas[..., 3] = 1
    y = gap
    for row in rows:
        x = gap
        for a in row:
            canvas[y:y + a.shape[0], x:x + a.shape[1]] = a
            x += a.shape[1] + gap
        y += max(a.shape[0] for a in row) + gap
    return write_png(canvas, out)


def rectify(path, corners, out, aspect=None, width=1600):
    """Straightens a photo taken at an angle. `corners` are the paper's four corners in the photo's pixels,
    top-left, top-right, bottom-right, bottom-left (read them off `sketch_grid`). The paper comes out as a flat
    rectangle `width` pixels wide. `aspect` is its height / width (1.0 for a square post-it, 1.414 for A4 upright);
    left out, it is guessed from the corners, which a steep angle skews. Measure the sketch on the rectified image:
    a photo at an angle makes the near end of the drawing look bigger than it is."""
    import numpy as np
    a = load(path)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = corners
    if aspect is None:
        w_est = (math.hypot(x1 - x0, y1 - y0) + math.hypot(x2 - x3, y2 - y3)) / 2
        h_est = (math.hypot(x3 - x0, y3 - y0) + math.hypot(x2 - x1, y2 - y1)) / 2
        aspect = h_est / max(w_est, 1)
    W, H = int(width), int(round(width * aspect))
    rows, rhs = [], []
    for (u, v), (x, y) in zip(((0, 0), (W - 1, 0), (W - 1, H - 1), (0, H - 1)), corners):
        rows.append([u, v, 1, 0, 0, 0, -u * x, -v * x])
        rhs.append(x)
        rows.append([0, 0, 0, u, v, 1, -u * y, -v * y])
        rhs.append(y)
    h = np.append(np.linalg.solve(np.array(rows, float), np.array(rhs, float)), 1.0).reshape(3, 3)
    us, vs = np.meshgrid(np.arange(W), np.arange(H))
    src = h @ np.stack([us.ravel(), vs.ravel(), np.ones(W * H)])
    sx = np.clip(np.round(src[0] / src[2]).astype(int), 0, a.shape[1] - 1)
    sy = np.clip(np.round(src[1] / src[2]).astype(int), 0, a.shape[0] - 1)
    return write_png(a[sy, sx].reshape(H, W, 4), out)


def sketch_grid(path, out, step=100, crop=None, zoom=1):
    """The sketch with a pixel grid over it: a thin line every `step` px and a strong one every 5 steps, counted
    from the top left of the whole image (also inside a `crop`). Read shapes off it in sketch pixels, then convert
    with one scale constant. Zoom into details with `crop` and `zoom` (2 or 3) before tracing them."""
    import numpy as np
    a = load(path)
    x0, y0 = 0, 0
    if crop:
        x0, y0, x1, y1 = crop
        a = a[y0:y1, x0:x1]
    if zoom > 1:
        a = np.repeat(np.repeat(a, zoom, axis=0), zoom, axis=1)
    h, w = a.shape[:2]
    for k in range((x0 // step) * step, x0 + w // zoom + 1, step):
        x = (k - x0) * zoom
        if 0 <= x < w:
            strong = (k // step) % 5 == 0
            a[:, x:x + (2 if strong else 1), :3] = (0.9, 0.1, 0.5) if strong else (0.2, 0.6, 1.0)
    for k in range((y0 // step) * step, y0 + h // zoom + 1, step):
        y = (k - y0) * zoom
        if 0 <= y < h:
            strong = (k // step) % 5 == 0
            a[y:y + (2 if strong else 1), :, :3] = (0.9, 0.1, 0.5) if strong else (0.2, 0.6, 1.0)
    return write_png(a, out)


def compare(sketch, renders, out, height=700, sketch_crop=None):
    """The sketch beside one or more renders, all scaled to the same height: the main check after every build
    step. Show it to the user and say how each part of the sketch was read."""
    row = [load(sketch, crop=sketch_crop, height=height)] + [load(p, height=height) for p in renders]
    return stitch([row], out)


def game_size_strip(sc, cam, out, sizes=(48, 64, 96), big=600):
    """How the model reads at the size it will really be seen. Renders it small (`sizes` = pixels tall, roughly
    points on a phone), blows each up with hard pixels so detail that will vanish shows as noise, and puts a large
    render beside them. Thin parts that turn to mush here should get thicker or go."""
    import numpy as np
    tmp = os.path.join(os.path.dirname(os.path.abspath(out)), "_mk_small.png")
    row = []
    for s in sizes:
        render(sc, cam, tmp, size=(int(s * 1.25), s))
        a = load(tmp)
        k = max(1, big // s)
        row.append(np.repeat(np.repeat(a, k, axis=0), k, axis=1))
    render(sc, cam, tmp, size=(int(big * 1.25), big))
    row.append(load(tmp))
    os.remove(tmp)
    return stitch([row], out)


def motion_strip(sc, cam, frames, out, size=(600, 480), rows=1):
    """Key frames of the animation side by side: how the designer reviews motion without a video player. Pick
    frames at the poses that matter (rest, wind-up, strike, recovery), not evenly spaced ones."""
    tmp = os.path.join(os.path.dirname(os.path.abspath(out)), "_mk_frame.png")
    imgs = []
    for f in frames:
        render(sc, cam, tmp, size=size, frame=f)
        imgs.append(load(tmp))
    os.remove(tmp)
    per = -(-len(imgs) // rows)
    return stitch([imgs[i:i + per] for i in range(0, len(imgs), per)], out)

