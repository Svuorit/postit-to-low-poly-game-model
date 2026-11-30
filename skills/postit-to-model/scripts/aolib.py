"""Ambient occlusion baked into triangle corners (run in Blender; used by export_swift.py).

Each corner casts AO_RAYS cosine-weighted rays over the hemisphere above its face against a BVH of the whole model;
occluders closer than AO_DISTANCE darken it, nearer ones more. 10-float triangles (a, b, c, edge mask) come back as
13-float ones with the occlusion at a, b and c appended (1 = open).

Baking it into the corners costs nothing at run time and is what makes a low-poly model read as solid: creases,
wing roots and the foot of a part darken, so the shape holds together even with flat, dark faces.
AO_DISTANCE is in model units; scale it with your models (0.55 suits models about 1-3 units across).
"""

import math

from mathutils import Vector
from mathutils.bvhtree import BVHTree

AO_RAYS = 160        # rays per corner
AO_DISTANCE = 0.55   # game units: occluders further away than this don't darken
AO_STRENGTH = 1.25   # stretches the result a little, so the creases read at play size


def hemisphere(n):
    """`AO_RAYS` cosine-weighted directions around normal `n` (a fixed Fibonacci spiral: deterministic)."""
    t = n.orthogonal().normalized()
    b = n.cross(t)
    out = []
    for i in range(AO_RAYS):
        u = (i + 0.5) / AO_RAYS
        r = math.sqrt(u)
        a = i * 2.399963
        out.append((t * (r * math.cos(a)) + b * (r * math.sin(a)) + n * math.sqrt(1 - u)).normalized())
    return out


def bvh_of(tris):
    """BVH over flat triangle lists in game space (13 or 10 floats each, only the corners are used)."""
    verts, polys = [], []
    for data, stride, offset in tris:
        for i in range(0, len(data) - stride + 1, stride):
            k = len(verts)
            for c in range(3):
                verts.append(Vector(data[i + 3 * c:i + 3 * c + 3]) + offset)
            polys.append((k, k + 1, k + 2))
    return BVHTree.FromPolygons(verts, polys, epsilon=0.0)


def bake_ao(data, bvh, offset=Vector((0, 0, 0))):
    """Appends the occlusion at each corner to 10-float triangles (in place of a new list of 13-float ones)."""
    out = []
    for i in range(0, len(data) - 9, 10):
        a, b, c = (Vector(data[i + 3 * k:i + 3 * k + 3]) for k in range(3))
        n = (b - a).cross(c - a)
        if n.length < 1e-9:
            out.extend(data[i:i + 10] + [1.0, 1.0, 1.0])
            continue
        n.normalize()
        aos = []
        for p in (a, b, c):
            # Start a hair above the face and a little in from the corner, so the face itself isn't hit.
            centre = (a + b + c) / 3
            o = p + (centre - p) * 0.04 + n * 0.004 + offset
            hits = 0.0
            for d in hemisphere(n):
                loc, _, _, dist = bvh.ray_cast(o, d, AO_DISTANCE)
                if loc is not None:
                    hits += 1 - dist / AO_DISTANCE
            occl = min(1.0, hits / AO_RAYS * AO_STRENGTH)
            aos.append(round(1 - occl, 3))
        out.extend(data[i:i + 10] + aos)
    return out
