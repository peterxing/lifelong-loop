"""Vehicle bodies drawn flat and wrapped round: the shared engine behind the buses, trains, cars and vans.

A body is a smooth surface point(s, v). For a bus, s runs once round the outside as seen from above (starting at the
middle of the back, along the right side, across the front, back along the left side) and v runs up the wall and over
the edge of the roof. Panels, windows and stripes are ordinary flat outlines in (s, v), triangulated together so
colours meet exactly at their borders, then lifted onto the surface with its true normals.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ll
import kit_util as K
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


class Skin:
    """Anything with point(s, v) -> Vector can carry panels."""

    def point(self, s, v):
        raise NotImplementedError

    def frame(self, s, v, e=2e-4):
        """Point, outward normal and the two surface directions at (s, v)."""
        p = self.point(s, v)
        ds = (self.point(s + e, v) - self.point(s - e, v)) / (2 * e)
        dv = (self.point(s, v + e) - self.point(s, v - e)) / (2 * e)
        n = ds.cross(dv)
        return p, (n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))), ds, dv

    def at(self, s, v, depth=0.0):
        p, n, _, _ = self.frame(s, v)
        return p - n * depth

    def sheet(self, name, outline, holes=(), regions=(), us=(), vs=(), lines=(), depth=0.0, color="white", mat="LL_Paint", flip=False, uv=False):
        """Fill an outline (minus holes) on the surface.

        regions: [(loop, colour, material or None), ...], later ones win. us / vs: extra cut lines, so curves stay curved.
        """
        pts, edges = [], []

        def add(loop, closed=True):
            k = len(pts)
            pts.extend(Vector((p[0], p[1])) for p in loop)
            n = len(loop)
            edges.extend((k + i, k + (i + 1) % n) for i in range(n if closed else n - 1))

        add(outline)
        for h in holes:
            add(h)
        for r in regions:
            add(r[0])
        for l in lines:
            add(l, False)
        x0, x1 = min(p[0] for p in outline), max(p[0] for p in outline)
        y0, y1 = min(p[1] for p in outline), max(p[1] for p in outline)
        for u in us:
            if x0 + 1e-4 < u < x1 - 1e-4:
                add([(u, y0), (u, y1)], False)
        for v in vs:
            if y0 + 1e-4 < v < y1 - 1e-4:
                add([(x0, v), (x1, v)], False)
        co, _, fs, _, _, _ = delaunay_2d_cdt(pts, edges, [], 0, 1e-5)
        holes, regions = [bounds(h) for h in holes], [(*bounds(r[0]), r[1], r[2] if len(r) > 2 else None) for r in regions]
        keep, paint = [], []
        for f in fs:
            c = (co[f[0]] + co[f[1]] + co[f[2]]) / 3
            if not K.inside(c, outline) or any(within(c, h) for h in holes):
                continue
            a, b, d = (co[i] for i in f)
            area = (b - a).cross(d - a)
            if abs(area) < 1e-9:
                continue
            f = tuple(f) if area > 0 else tuple(f[::-1])
            keep.append(f[::-1] if flip else f)
            tone, stuff = color, mat
            for loop, box, rc, rm in regions:
                if within(c, (loop, box)):
                    tone, stuff = rc if rc is not None else tone, rm or stuff
            paint.append((tone, stuff))
        used = sorted({i for f in keep for i in f})
        new = {i: k for k, i in enumerate(used)}
        vsd, nrm = [], []
        for i in used:
            p, n, _, _ = self.frame(co[i].x, co[i].y)
            vsd.append(p - n * depth)
            nrm.append(-n if flip else n)
        return finish(name, vsd, [tuple(new[i] for i in f) for f in keep], nrm, paint, [((co[i].x - x0) / (x1 - x0), (co[i].y - y0) / (y1 - y0)) for i in used] if uv else None)

    def edge(self, name, loop, rings, color="white", mat="LL_Paint", hole=True, closed=True):
        """The rim of an opening (hole=True) or of a panel: rings = [(grow, depth, turn), ...].

        grow moves the loop outwards within the surface, depth sinks it, turn (degrees) tips the shading from the
        surface (0) towards the opening or the outside (90).
        """
        n = len(loop)
        vs, nrm, fs = [], [], []
        for grow, depth, turn in rings:
            ring = K.offset_loop(loop, grow, closed) if grow else loop
            step = K.offset_loop(loop, grow + (-0.002 if hole else 0.002), closed)
            t = math.radians(turn)
            for (u, v), (u2, v2) in zip(ring, step):
                p, nn, _, _ = self.frame(u, v)
                side = (self.point(u2, v2) - p)
                side = (side - nn * side.dot(nn)).normalized()
                vs.append(p - nn * depth)
                nrm.append((nn * math.cos(t) + side * math.sin(t)).normalized())
        for k in range(len(rings) - 1):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                q = (k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i)
                fs.append(q if hole else q[::-1])
        return finish(name, vs, fs, nrm, [(color, mat)] * len(fs))

    def lip(self, name, loop, color, mat="LL_Gloss", b=0.012, deep=0.05, hole=True, closed=True):
        """A softly rounded edge going from the surface down into its thickness."""
        s = 1 if hole else -1
        return self.edge(name, loop, [(s * b, 0, 0), (s * b * 0.3, b * 0.3, 45), (0, b, 90), (0, deep, 90)], color, mat, hole, closed)

    def pad(self, name, outline, height=0.012, color="white", mat="LL_Paint", b=0.006, us=(), vs=(), regions=()):
        """A panel standing slightly proud of the surface, or sunk into it if height is negative."""
        o = self.sheet(name, K.offset_loop(outline, -b), depth=-height, color=color, mat=mat, us=us, vs=vs, regions=regions)
        e = self.edge(name, outline, [(-b, -height, 0), (-b * 0.3, -height + b * 0.4, 45), (0, 0.004, 80)], color, mat, hole=False)
        return ll.join(name, [o, e])

    def trail(self, points, depth=0.0):
        """Lift a flat path onto the surface, for pipes and trims that follow the body."""
        return [self.at(u, v, depth) for u, v in points]


def bounds(loop):
    return loop, (min(p[0] for p in loop), min(p[1] for p in loop), max(p[0] for p in loop), max(p[1] for p in loop))


def within(c, h):
    loop, (x0, y0, x1, y1) = h
    return x0 <= c[0] <= x1 and y0 <= c[1] <= y1 and K.inside(c, loop)


def finish(name, verts, faces, normals, paint, uv=None):
    """Make the object, one material slot per material used, with exact normals."""
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    mats = list(dict.fromkeys(m for _, m in paint))
    for m in mats:
        me.materials.append(ll.material(m))
    me.polygons.foreach_set("material_index", [mats.index(m) for _, m in paint])
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    at = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = at
    cache = {}
    for p, (c, _) in zip(me.polygons, paint):
        key = c if isinstance(c, str) else tuple(c)
        rgba = cache.setdefault(key, (*ll.rgb(c), 1.0))
        for li in p.loop_indices:
            at.data[li].color = rgba
    if uv:
        layer = me.uv_layers.new(name="UVMap")
        for l in me.loops:
            layer.data[l.index].uv = uv[l.vertex_index]
    me.update()
    me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


class Flat(Skin):
    """A flat wall facing -Y, drawn as (x, z): the same panel tools, without the curve."""

    def point(self, s, v):
        return Vector((s, 0.0, v))

    def frame(self, s, v, e=0):
        return Vector((s, 0.0, v)), Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))


FLAT = Flat()


def trim(loop, outer, inner, front, back, color, mat="LL_Gloss", both=True, soft=0.004):
    """A frame round an opening in a flat panel: front and back are depths (y), inner faces run between them."""
    loop = K.ccw(loop)
    out = [FLAT.edge("trim", loop, [(outer, front + soft, 0), (outer - soft, front, 0), (inner + soft, front, 0), (inner, front + soft, 60), (inner, back, 90)], color, mat)]
    if both:
        out.append(FLAT.edge("trim", loop, [(outer, back, 180), (inner, back, 180)], color, mat, hole=False))
    return ll.join("trim", out)


class Coach(Skin):
    """A bus or train body: a rounded plan pulled up into walls, with a rounded roof edge.

    front / back: y of the two ends on the centre line. rf, rr: corner radii. bf, bb: radius of the gentle bow across
    each end. wall: height where the roof edge starts to curve in, with radius rt.
    """

    def __init__(self, front, back, width, foot, wall, rt, rf=0.5, rr=0.42, bf=3.0, bb=6.0, tumble=(1.4, 0.0075), lean=(1.0, 0.42, 1.7, 3.3), lean_from=1.6, tuck=0.035, back_lean=0.09, barrel=0.0, brow=0.0):
        self.brow = brow
        self.hw, self.foot, self.wall, self.rt = width / 2, foot, wall, rt
        self.front, self.back = front, back
        self.tumble, self.lean, self.lean_from, self.tuck, self.back_lean, self.barrel = tumble, lean, lean_from, tuck, back_lean, barrel
        cx = self.hw - rf
        a1 = math.asin(cx / (bf - rf))
        self.cyf = front + bf - (bf - rf) * math.cos(a1)
        cx2 = self.hw - rr
        a2 = math.asin(cx2 / (bb - rr))
        self.cyb = back - bb + (bb - rr) * math.cos(a2)
        q = math.pi / 2
        segs = [("arc", (0, back - bb), bb, q, q + a2), ("arc", (-cx2, self.cyb), rr, q + a2, 2 * q), ("line", (-self.hw, self.cyb), (-self.hw, self.cyf)),
                ("arc", (-cx, self.cyf), rf, 2 * q, 3 * q - a1), ("arc", (0, front + bf), bf, 3 * q - a1, 3 * q + a1), ("arc", (cx, self.cyf), rf, 3 * q + a1, 4 * q),
                ("line", (self.hw, self.cyf), (self.hw, self.cyb)), ("arc", (cx2, self.cyb), rr, 0, q - a2), ("arc", (0, back - bb), bb, q - a2, q)]
        self.segs, s = [], 0.0
        for g in segs:
            L = math.dist(g[1], g[2]) if g[0] == "line" else g[2] * (g[4] - g[3])
            self.segs.append((s, L, g))
            s += L
        self.round = s                                        # once round the bus
        self.s_right, self.s_left = self.segs[2][0], self.segs[6][0]
        self.sf = self.segs[4][0] + self.segs[4][1] / 2       # middle of the front
        self.front_half = self.segs[4][1] / 2                 # from the middle to where the corner starts
        self.corner = self.segs[5][1]
        self.top = wall + rt * math.pi / 2                    # v where the roof edge becomes the roof

    def right(self, y):
        return self.s_right + (self.cyb - y)

    def left(self, y):
        return self.s_left + (y - self.cyf)

    def plan(self, s):
        s %= self.round
        for s0, L, g in self.segs:
            if s <= s0 + L + 1e-9:
                break
        t = s - s0
        if g[0] == "line":
            k = t / L
            x, y = g[1][0] + (g[2][0] - g[1][0]) * k, g[1][1] + (g[2][1] - g[1][1]) * k
            return x, y, math.copysign(1, x), 0.0
        a = g[3] + t / g[2]
        return g[1][0] + g[2] * math.cos(a), g[1][1] + g[2] * math.sin(a), math.cos(a), math.sin(a)

    def profile(self, v):
        """Height and inset at v."""
        z0, k = self.tumble
        t = max(0.0, min(v, self.wall) - z0)
        d = k * t * t
        slope = 2 * k * t
        if self.barrel:
            m = (min(v, self.wall) - (self.foot + self.wall) / 2) / ((self.wall - self.foot) / 2)
            d += self.barrel * m * m
            slope += 2 * self.barrel * m / ((self.wall - self.foot) / 2)
        low = self.foot + 0.16
        if v < low:
            d += self.tuck * ((low - v) / 0.16) ** 2
        if v <= self.wall:
            return v, d
        a0 = math.atan(slope)
        a = a0 + (v - self.wall) / self.rt * (1 - a0 / (math.pi / 2))
        return self.wall + self.rt * (math.sin(a) - math.sin(a0)), d + self.rt * (math.cos(a0) - math.cos(a))

    def shift(self, y, z):
        """How far the raked front and back move a point along the bus."""
        z0, amount, power, span = self.lean
        w = max(0.0, min(1.0, (self.front + self.lean_from - y) / self.lean_from)) ** 2
        t = max(0.0, min(1.3, (z - z0) / span))
        out = amount * t ** power * w
        w2 = max(0.0, min(1.0, (y - self.back + 0.9) / 0.9)) ** 2
        return out - self.back_lean * t ** 2 * w2

    def point(self, s, v):
        x, y, nx, ny = self.plan(s)
        z, d = self.profile(v)
        x, y = x - nx * d, y - ny * d
        return Vector((x, y + self.shift(y, z), z - self.dip(y, z)))

    def dip(self, y, z):
        """A rounded brow: the top of the front curves down a little."""
        if not self.brow:
            return 0.0
        w = max(0.0, min(1.0, (self.front + 2.2 - y) / 2.2)) ** 2
        t = max(0.0, min(1.0, (z - self.wall + 0.9) / 1.2)) ** 2
        return self.brow * w * t

    def ring(self, z, inset, corner=4, extra=()):
        """The plan outline (x, y) at height z, moved inwards: for floors, ceilings and the roof."""
        out = []
        for s in self.stations(corner) + list(extra):
            x, y, nx, ny = self.plan(s)
            x, y = x - nx * inset, y - ny * inset
            out.append((s % self.round, (x, y + self.shift(y, z))))
        return [p for _, p in sorted(out)]

    def stations(self, corner=6, bow=4):
        """Values of s to cut at so the rounded parts stay round."""
        out = []
        for i, (s0, L, g) in enumerate(self.segs):
            n = 1 if g[0] == "line" else corner if i in (1, 3, 5, 7) else bow if i == 4 else max(1, bow // 2 - (1 if i in (0, 8) else 0))
            out += [s0 + L * k / n for k in range(n)]
        return out


def round_x(o):
    """Turn a lathe built around Z so its axis lies along X (wheels)."""
    return K.place(o, (0, 0, 0), (0, 90, 0))


def drop(o, test):
    """Delete the faces for which test(centre, normal) is true: the hidden or open sides of a box."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if test(f.calc_center_median(), f.normal)], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return o
