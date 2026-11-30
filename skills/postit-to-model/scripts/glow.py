"""Which edges of a mesh glow (run in Blender; used by export_swift.py).

The viewer draws a thin glowing line along chosen edges of every triangle. An edge glows if:
- it is open (only one face uses it),
- the two faces meeting there bend more than GLOW_ANGLE, or
- it is marked Sharp in Blender.
Mark Seam turns an edge's glow off. Edges made by triangulating a polygon never glow, so a flat n-gon keeps a
clean outline.

28 degrees is a good default for low-poly models: the silhouette and real creases light up, gently curved parts
(a cylinder of 8 or more segments) stay quiet. Lower it and every facet of a curve lights up; raise it and only
hard corners do.
"""

import math

GLOW_ANGLE = math.radians(28)


def _edge_flags(me):
    n = len(me.edges)
    sharp = [False] * n
    seam = [False] * n
    a = me.attributes.get("sharp_edge")
    if a is not None:
        sharp = [d.value for d in a.data]
    for name in ("uv_seam", ".uv_seam"):
        a = me.attributes.get(name)
        if a is not None:
            seam = [d.value for d in a.data]
            break
    else:
        try:
            seam = [e.use_seam for e in me.edges]
        except AttributeError:
            pass
    return sharp, seam


def glow_edges(me, angle=GLOW_ANGLE):
    """Set of edge keys (sorted vertex index pairs) that glow."""
    faces_of = {}
    for p in me.polygons:
        vs = list(p.vertices)
        for i in range(len(vs)):
            k = tuple(sorted((vs[i], vs[(i + 1) % len(vs)])))
            faces_of.setdefault(k, []).append(p.index)
    sharp, seam = _edge_flags(me)
    out = set()
    for e in me.edges:
        k = tuple(sorted(e.vertices))
        if seam[e.index]:
            continue
        fs = faces_of.get(k, [])
        if len(fs) != 2 or sharp[e.index]:
            out.add(k)
            continue
        n0 = me.polygons[fs[0]].normal
        n1 = me.polygons[fs[1]].normal
        if n0.length > 0 and n1.length > 0 and n0.angle(n1, 0) > angle:
            out.add(k)
    return out


def triangles(me, matrix, material_index=None):
    """10-float triangles (corner a, b, c moved by `matrix`, then the glow mask: 1 = edge b-c glows, 2 = c-a,
    4 = a-b) of the faces using `material_index` (all faces if None)."""
    me.calc_loop_triangles()
    glow = glow_edges(me)
    out = []
    for lt in me.loop_triangles:
        poly = me.polygons[lt.polygon_index]
        if material_index is not None and poly.material_index != material_index:
            continue
        pv = list(poly.vertices)
        outline = {tuple(sorted((pv[k], pv[(k + 1) % len(pv)]))) for k in range(len(pv))}

        def glows(u, w):
            key = tuple(sorted((u, w)))
            return key in outline and key in glow

        a, b, c = lt.vertices
        for v in (a, b, c):
            out.extend(matrix @ me.vertices[v].co)
        out.append(float((1 if glows(b, c) else 0) | (2 if glows(c, a) else 0) | (4 if glows(a, b) else 0)))
    return out
