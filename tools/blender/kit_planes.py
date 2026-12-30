"""The planes: a single-aisle jet, a long-haul jet and our own double-decker, each in three levels of detail, and the cabin and cockpit of our own.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_planes.py -- [names] [--look] [--draft]

With no names it builds everything: SM_PlaneTwin, SM_PlaneWide, SM_PlaneDeck, the simpler ones for further away (_1 and _2),
SM_PlaneCabin and SM_PlaneCockpit. They go to Art/planes. The numbers the game needs (where the wheels touch, how each part
turns, where people sit) go to web/src/planes.json, worked out from the same shapes, so the two always agree. Build SM_PlaneDeck
before the cabin and cockpit if you want to see it from their windows.

Metres, Z up, nose towards -Y, the plane's left is +X. The origin is on the ground, midway between the main wheels.
"""
import json
import math
import random
import sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
import bpy
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from mathutils import Matrix, Vector

DRAFT, LOOK = "--draft" in sys.argv, "--look" in sys.argv
NUMBERS = ll.ROOT / "web" / "src" / "planes.json"
LIVERY = "F4F1EA"                                  # near white: the game paints over it
WHITE, CREAM = "white", "loop_cream"
WING = ll.mix("white", "steel", 0.13)
METAL = ll.mix("steel", "white", 0.45)
STRUT = ll.mix("white", "warm_grey", 0.18)
RUBBER = ll.mix("charcoal", "asphalt", 0.25)
FRAME, PIT = "25282E", "1C1F24"
A, B = "LL_LiveryA", "LL_LiveryB"


# ---------------------------------------------------------------- smooth lines and the shapes made from them

class Curve:
    """A smooth line through (x, value) keys, flat beyond both ends. start and end fix its slope there; root spaces it for a round tip at x = 0."""

    def __init__(self, keys, start=None, end=None, root=False):
        self.root = root
        x = np.array([math.sqrt(k[0]) if root else k[0] for k in keys], float)
        y = np.array([k[1] for k in keys], float)
        n, h = len(x), np.diff(x)
        a, b = np.zeros((n, n)), np.zeros(n)
        for i in range(1, n - 1):
            a[i, i - 1], a[i, i], a[i, i + 1] = 1 / h[i - 1], 2 / h[i - 1] + 2 / h[i], 1 / h[i]
            b[i] = 3 * ((y[i] - y[i - 1]) / h[i - 1] ** 2 + (y[i + 1] - y[i]) / h[i] ** 2)
        for i, j, k, m in ((0, 1, 0, start), (n - 1, n - 2, n - 2, end)):
            if m is None:
                a[i, i], a[i, j], b[i] = 2, 1, 3 * (y[k + 1] - y[k]) / h[k]
            else:
                a[i, i], b[i] = 1, m
        self.x, self.y, self.m, self.last = x.tolist(), y.tolist(), np.linalg.solve(a, b).tolist(), keys[-1][0]

    def __call__(self, q):
        x, y, m = self.x, self.y, self.m
        if self.root:
            q = math.sqrt(max(q, 0.0))
        if q <= x[0]:
            return y[0]
        if q >= x[-1]:
            return y[-1]
        i = 0
        while x[i + 1] < q:
            i += 1
        h = x[i + 1] - x[i]
        t = (q - x[i]) / h
        return y[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h * t * t * (t - 1)


def ease(x, a=0.0, b=1.0):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def towards(turn, rise):
    """The direction turn degrees left of straight ahead and rise degrees up."""
    a, b = math.radians(turn), math.radians(rise)
    return Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))


class Hull(S.Skin):
    """The left half of a fuselage. s runs from the tip of the nose to the tail in metres (closer together at the tip); v runs up the side from the middle of the belly to the middle of the roof."""

    def __init__(self, nose, tail, wide, n=(2.0, 2.0), fair=None, tip=1.2):
        """nose and tail give top, low and half (the half-width): from the tip backwards, then along y. wide: how far up the widest place is.
        n: how square it is above and below. fair: the belly fairing (from, to, how long it takes to grow and to fade, how deep, how far out, how square)."""
        self.y0, self.y1 = nose["at"], tail["at"]
        self.nose = {k: Curve(nose[k], end=0.0, root=True) for k in ("top", "low", "half")}
        self.tail = {k: Curve(tail[k], start=0.0) for k in ("top", "low", "half")}
        self.wide, self.n, self.fair, self.tip = wide, n, fair, tip
        self.r = (self.nose["half"].y[-1] * 2 + self.nose["top"].y[-1] - self.nose["low"].y[-1]) / 4      # v is measured on a circle of this size
        self.end, self.up = self.s(self.y1), math.pi * self.r
        self.shape = lru_cache(100000)(self._shape)

    def s(self, y):
        d, a = max(y - self.y0, 0.0), self.tip
        return 2 * math.sqrt(a * d) if d < a else d + a

    def y(self, s):
        a = self.tip
        return self.y0 + (max(s, 0.0) ** 2 / (4 * a) if s < 2 * a else s - a)

    def _shape(self, y):
        """Top, bottom, half-width, height of the widest place, squareness above and below, and the fairing's bulge."""
        d = y - self.y0
        top, low, half = (self.nose[k](d) if d < self.nose[k].last else self.tail[k](y) for k in ("top", "low", "half"))
        zw, lower, bulge = low + (top - low) * self.wide, self.n[1], 0.0
        if self.fair:
            a, b, up, down, deep, out, square = self.fair
            k = ease(y, a, a + up) * (1 - ease(y, b - down, b))
            low, lower, bulge = low - deep * k, lower + square * k, out * k
        return top, low, max(half, 1e-4), zw, self.n[0], lower, bulge

    def polar(self, y, f):
        """How far the skin is from the middle, f radians up from straight down, and how high the middle is."""
        top, low, w, zw, nu, nl, bulge = self.shape(y)
        s, c = math.sin(f), math.cos(f)
        h, n = (zw - low, nl) if c > 0 else (top - zw, nu)
        r = ((abs(s) / w) ** n + (abs(c) / max(h, 1e-4)) ** n) ** (-1 / n)
        if bulge and c > 0:
            r += bulge * math.sin(2 * f) ** 2
        return r, zw

    def point(self, s, v):
        y, f = self.y(s), v / self.r
        r, zw = self.polar(y, f)
        return Vector((r * math.sin(f), y, zw - r * math.cos(f)))

    def frame(self, s, v, e=1e-3):
        q = min(max(s, 0.04), self.end - e)
        ds, dv = self.point(q + e, v) - self.point(q - e, v), self.point(q, v + e) - self.point(q, v - e)
        return self.point(s, v), ds.cross(dv).normalized(), ds / (2 * e), dv / (2 * e)

    def v_at(self, y, z):
        """The v of a height on the side."""
        lo, hi = 0.0, math.pi
        for _ in range(34):
            f = (lo + hi) / 2
            r, zw = self.polar(y, f)
            lo, hi = (f, hi) if zw - r * math.cos(f) < z else (lo, f)
        return lo * self.r

    def side(self, y, z):
        return self.s(y), self.v_at(y, z)

    def out(self, p):
        """How far a point is outside the skin, across the body (less than 0 is inside)."""
        if not self.y0 < p[1] < self.y1:
            return 9.0
        r, zw = self.polar(p[1], math.atan2(abs(p[0]), self.shape(p[1])[3] - p[2]))
        return math.hypot(p[0], p[2] - zw) - r

    def seen(self, eye, turn, rise):
        """Where someone inside at eye, looking turn degrees left of straight ahead and rise degrees up, sees the skin."""
        return self.leaves(eye, towards(turn, rise))

    def leaves(self, eye, d):
        """Where a line of sight from inside goes out through the skin."""
        lo, hi = 0.0, 14.0
        for _ in range(44):
            k = (lo + hi) / 2
            lo, hi = (k, hi) if self.out(Vector(eye) + d * k) < 0 else (lo, k)
        p = Vector(eye) + d * lo
        return self.s(p.y), math.atan2(abs(p.x), self.shape(p.y)[3] - p.z) * self.r


class Wing(S.Skin):
    """Aerofoils strung along a line: half a wing, half a tailplane, or a fin (which leans 90 degrees). s: metres along the line from its root. v: from -1, the trailing edge underneath, through 0, the leading edge, to 1, the trailing edge on top."""

    def __init__(self, root, long, lean, sweep, back, thick, twist=((0, 0),), camber=0.016, tip=0.5, steps=1200):
        """root: where the leading edge starts. Then (s, value) keys: lean and sweep in degrees, back = the y of the trailing edge, thick as a share of the chord. tip: how much of the end is rounded off."""
        self.long, self.camber, self.tip = long, camber, tip
        at = np.linspace(0, long, steps + 1)
        line = lambda keys: np.interp(at, [k[0] for k in keys], [k[1] for k in keys])
        soft = lambda keys: [self.soft(keys, s) for s in at]
        lean, sweep, back, thick, twist = soft(lean), soft(sweep), line(back), line(thick), line(twist)
        (x, y, z), h, self.rows = root, long / steps, []
        for i in range(steps + 1):
            a, chord = math.radians(lean[i]), max(back[i] - y, 0.05)
            k = math.sqrt(1 - (0.985 * max(0.0, (at[i] - long + tip) / tip)) ** 2) if tip else 1.0
            self.rows.append((x, y + chord * (1 - k) * 0.58, z, chord * k, thick[i], math.radians(twist[i]), a))
            x, y, z = x + math.cos(a) * h, y + math.tan(math.radians(sweep[i])) * h, z + math.sin(a) * h
        self.step = h

    @staticmethod
    def soft(keys, s):
        for (a, p), (b, q) in zip(keys, keys[1:]):
            if s <= b:
                return p + (q - p) * ease(s, a, b)
        return keys[-1][1]

    def ends(self, shares=(1.0, 0.62, 0.34, 0.15, 0.04)):
        """Places to cut the rounded tip."""
        return [self.long - self.tip * k for k in shares]

    def row(self, s):
        """The leading edge (x, y, z), chord, thickness, twist and lean at s."""
        k = min(max(s / self.step, 0.0), len(self.rows) - 1.001)
        i = int(k)
        return [a + (b - a) * (k - i) for a, b in zip(self.rows[i], self.rows[i + 1])]

    def point(self, s, v):
        x, y, z, c, t, twist, lean = self.row(s)
        u, a = v * v, abs(v)
        half = 5 * t * (0.2969 * a - 0.1260 * u - 0.3516 * u ** 2 + 0.2843 * u ** 3 - 0.1036 * u ** 4)
        up = c * (self.camber * (4 * u * (1 - u) + 1.4 * u ** 3 * (1 - u)) + math.copysign(half, v))
        back = c * (u - 0.25)
        up, back = up * math.cos(twist) - back * math.sin(twist), back * math.cos(twist) + up * math.sin(twist)
        return Vector((x - math.sin(lean) * up, y + 0.25 * c + back, z + math.cos(lean) * up))

    def frame(self, s, v, e=1e-3):
        q, w = min(max(s, 0.02), self.long - 0.02), min(max(v, e - 1), 1 - e)
        ds, dv = self.point(q + 0.02, v) - self.point(q - 0.02, v), self.point(q, w + e) - self.point(q, w - e)
        return self.point(s, v), ds.cross(dv).normalized(), ds / 0.04, dv / (2 * e)

    def where(self, x, k=0):
        """The s where the leading edge is this far out (or, with k = 2, this high)."""
        return float(np.interp(x, [r[k] for r in self.rows], [i * self.step for i in range(len(self.rows))]))

    def back(self, s, y):
        """The v, on top, of a place y along the plane."""
        r = self.row(s)
        return math.sqrt(max(0.0, min(1.0, (y - r[1]) / r[3])))


# ---------------------------------------------------------------- making meshes

def mirror(o, name=None):
    """The same thing on the other side, shading and all."""
    me = o.data
    nrm = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", nrm)
    nrm, col = nrm.reshape(-1, 3) * (-1, 1, 1), K.rgba(o)
    faces, order = [], []
    for p in me.polygons:
        ids = list(p.loop_indices)[::-1]
        order += ids
        faces.append(tuple(me.loops[i].vertex_index for i in ids))
    m = bpy.data.meshes.new(name or o.name)
    m.from_pydata([(-v.co.x, v.co.y, v.co.z) for v in me.vertices], [], faces)
    for q in me.materials:
        m.materials.append(q)
    m.polygons.foreach_set("material_index", [p.material_index for p in me.polygons])
    m.polygons.foreach_set("use_smooth", [True] * len(faces))
    at = m.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    m.color_attributes.active_color = at
    at.data.foreach_set("color", col[order].ravel())
    m.update()
    m.normals_split_custom_set([tuple(v) for v in nrm[order]])
    c = bpy.data.objects.new(name or o.name, m)
    c.location = (-o.location.x, o.location.y, o.location.z)
    bpy.context.collection.objects.link(c)
    return c


def both(parts):
    """Join the left half of something and add the right half."""
    if "--parts" in sys.argv:
        K.report(parts, "left half", 24)
    a = ll.join("left", parts)
    return [a, mirror(a, "right")]


def grid(name, skin, ss, vs, paint, swell=1.0, flat=False):
    """A surface in rows and columns. paint(s, v) gives (colour, material) for the middle of each piece. vs may be a function of s, and then paint gets the number of the row instead of v. swell: how much bigger to make a body with few sides, so that it looks as wide as the round one. flat: shade each piece as the flat thing it is."""
    rows = vs if callable(vs) else lambda s: vs
    n, made = len(rows(ss[0])), [skin.frame(s, v) for s in ss for v in rows(s)]
    pts = [m[0] if swell == 1.0 else Vector((m[0].x * swell, m[0].y, skin.shape(m[0].y)[3] + (m[0].z - skin.shape(m[0].y)[3]) * swell)) for m in made]
    faces, look = [], []
    for i in range(len(ss) - 1):
        for k in range(n - 1):
            f = (i * n + k, (i + 1) * n + k, (i + 1) * n + k + 1, i * n + k + 1)
            faces.append(tuple(q for j, q in enumerate(f) if (pts[q] - pts[f[j - 1]]).length > 1e-4))      # at a tip two corners are the same place
            look.append(paint((ss[i] + ss[i + 1]) / 2, k if callable(vs) else (vs[k] + vs[k + 1]) / 2))
    keep = [i for i, f in enumerate(faces) if len(f) > 2]
    o = S.finish(name, pts, [faces[i] for i in keep], [m[1] for m in made], [look[i] for i in keep])
    if flat:
        o.data.normals_split_custom_set([(0, 0, 0)] * len(o.data.loops))
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
    return o


def lid(name, pts, color, mat="LL_Gloss", towards=None):
    """A flat piece that closes an end."""
    pts = [Vector(p) for p in pts]
    n = sum(((pts[i] - pts[0]).cross(pts[i + 1] - pts[0]) for i in range(1, len(pts) - 1)), Vector()).normalized()
    if towards is not None and n.dot(Vector(towards)) < 0:
        pts, n = pts[::-1], -n
    return S.finish(name, pts, [tuple(range(len(pts)))], [n] * len(pts), [(color, mat)])


def spin(name, line, at=(0, 0, 0), axis="y", sides=24, crease=42):
    """Turn a line of (along, radius, colour, material) about an axle through at. along runs forwards, or to the left for axis x, and each point's paint covers the band after it. On the outside the line runs the same way as along."""
    seg = []
    for (f0, r0, *_), (f1, r1, *_) in zip(line, line[1:]):
        d = math.hypot(f1 - f0, r1 - r0)
        seg.append((-(r1 - r0) / d, (f1 - f0) / d))
    turn = [(math.cos(k * math.tau / sides), math.sin(k * math.tau / sides)) for k in range(sides)]
    put = (lambda f, c, s: Vector((c, -f, s))) if axis == "y" else (lambda f, c, s: Vector((f, c, s)))
    verts, nrm, faces, paint, at = [], [], [], [], Vector(at)

    def ring(i, n):
        f, r = line[i][:2]
        k = len(verts)
        if r < 1e-6:
            verts.append(at + put(f, 0, 0))
            nrm.append(put(math.copysign(1, n[0]), 0, 0))
            return [k] * sides
        verts.extend(at + put(f, r * c, r * s) for c, s in turn)
        nrm.extend(put(n[0], n[1] * c, n[1] * s).normalized() for c, s in turn)
        return list(range(k, k + sides))
    before = None
    for i in range(len(line)):
        a, b = seg[i - 1] if i else None, seg[i] if i < len(seg) else None
        same = a and b and a[0] * b[0] + a[1] * b[1] > math.cos(math.radians(crease))
        first = ring(i, (a[0] + b[0], a[1] + b[1]) if same else a) if a else None
        if a:
            for k in range(sides):
                j = (k + 1) % sides
                faces.append(tuple(dict.fromkeys((before[k], before[j], first[j], first[k]))))
                paint.append(line[i - 1][2:4])
        before = first if same else ring(i, b) if b else None
    return S.finish(name, verts, faces, nrm, paint)


def rod(a, b, r, color=METAL, mat="LL_Metal", sides=8, r2=None, caps=True):
    return ll.tube("rod", [a, b], [r, r2 or r], color, mat, sides=sides, caps=caps)


def patches(o, cell, amount=0.02, seed=1, under=0.06):
    """Panels in slightly different whites, a touch darker underneath. cell(centre) names the panel a face belongs to."""
    rng, tones, me = random.Random(seed), {}, o.data
    at = me.color_attributes["Color"]
    for p in me.polygons:
        if me.materials[p.material_index].name != "LL_Gloss":
            continue
        k = tones.setdefault(cell(p.center), 1 + rng.uniform(-amount, amount * 0.6)) * (1 - under * max(0.0, min(1.0, 0.5 - p.normal.z)))
        for li in p.loop_indices:
            r, g, b, a = at.data[li].color
            at.data[li].color = (r * k, g * k, b * k, a)
    return o


def shaded(objs, distance=2.6, floor=0.34, hide=()):
    """Soft shade where things meet. hide: thin things that lie on others and would leave a dark patch under themselves."""
    if not DRAFT:
        for o in objs:
            for q in hide:
                q.hide_render = q is not o
            K.ao(o, distance=distance, samples=40, ground=False, floor=floor)
        for q in hide:
            q.hide_render = False
    return objs


# ---------------------------------------------------------------- the fuselage

def window(hull, y, z, w, h, r, seg=1):
    """A rounded window at height z, not stretched where the wall leans."""
    s, v = hull.side(y, z)
    k = 1 / hull.frame(s, v)[3].length
    return [(s + a, v + b * k) for a, b in K.rrect(-w / 2, -h / 2, w / 2, h / 2, r, seg)]


def door(hull, y, z, w, h, r=0.16, line=0.045, seg=2):
    """The fine outline of a door whose foot is at height z, as one loop that goes round the outside and back round the inside."""
    a, b = ([hull.side(*p) for p in K.rrect(y - w / 2 + g, z + g, y + w / 2 - g, z + h - g, r - g, seg)] for g in (0, line))
    return a + a[:1] + b[:1] + b[:0:-1] + b[:1]


def stripe(hull, path, near=0.012):
    """The outline of a band along a path of (s, v, half its width in metres) places, without the points that a straight line would pass through anyway."""
    a, b = [], []
    for i, (s, v, half) in enumerate(path):
        p, q = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        _, n, ds, dv = hull.frame(s, v)
        t = (ds * (q[0] - p[0]) + dv * (q[1] - p[1])).normalized()
        c = n.cross(t) * max(half, 0.004)
        g = Matrix(((ds.dot(ds), ds.dot(dv)), (ds.dot(dv), dv.dot(dv)))).inverted() @ Vector((c.dot(ds), c.dot(dv)))
        a.append((s + g[0], v + g[1]))
        b.append((s - g[0], v - g[1]))
    return thinned(a, near) + thinned(b, near)[::-1]


def thinned(line, near=0.012):
    """Leave out points that lie within near of the line between the ones that are kept."""
    keep, i = [line[0]], 0
    while i < len(line) - 1:
        j = i + 1
        while j + 1 < len(line):
            (x0, y0), (x1, y1) = line[i], line[j + 1]
            d = math.hypot(x1 - x0, y1 - y0) or 1e-9
            if max(abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / d for x, y in line[i + 1:j + 1]) > near:
                break
            j += 1
        keep.append(line[j])
        i = j
    return keep


def along(hull, keys, step=5, start=()):
    """The path of a stripe, as (s, v, half its width) places, through (y, z, half its width) keys. A z of 2 or less is a share of the way from the belly to the roof instead, so 1 is the middle of the roof. start: places before the first key."""
    return K.spline([*start, *((hull.s(y), hull.v_at(y, z) if z > 2 else z * hull.up, w) for y, z, w in keys)], step)


def visor(hull, eye, corners, r=3, seg=2, step=9):
    """A cockpit window whose corners are given as seen from eye: (turn, rise) in degrees."""
    pts = K.round_poly(corners, r, seg)
    out = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        n = max(1, int(math.dist(a, b) / step + 0.5))
        out += [hull.seen(eye, a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return K.ccw(out)


def panes(hull, loops, grow=0.035, deep=0.03, tone="warm_grey", blinds=0.0, seed=1):
    """Cabin windows: a soft sloping edge and dark glass a little way in, all in one go. A few have their blinds part of the way down."""
    rng = random.Random(seed)
    rim_v, rim_n, rim_f, pane_v, pane_n, pane_f, paint = [], [], [], [], [], [], []
    for loop in loops:
        n, k, q = len(loop), len(rim_v), len(pane_v)
        inner = K.offset_loop(loop, -grow)
        c = hull.at(sum(p[0] for p in loop) / n, sum(p[1] for p in loop) / n)
        for ring, d, tip in ((loop, 0.0, 0.25), (inner, deep, 0.75)):
            for p in ring:
                at, nn, _, _ = hull.frame(*p)
                rim_v.append(at - nn * d)
                rim_n.append((nn + (c - at).normalized() * tip).normalized())
        rim_f += [(k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i) for i in range(n)]
        for p in inner:
            at, nn, _, _ = hull.frame(*p)
            pane_v.append(at - nn * deep)
            pane_n.append(nn)
        cut = ((0, 1, 2, 3), (0, 3, 4, 5, 6, 7)) if rng.random() < 0.5 else ((0, 1, 2, 3, 4, 7), (4, 5, 6, 7))
        cut = cut if n == 8 and rng.random() < blinds else (range(n),)
        for i, f in enumerate(cut):
            pane_f.append(tuple(q + j for j in f))
            paint.append((ll.mix("cream", "warm_grey", 0.30) if i else K.vary("glass", 0.10, rng), "LL_Glass"))
    return [S.finish("rims", rim_v, rim_f, rim_n, [(tone, "LL_Gloss")] * len(rim_f)), S.finish("panes", pane_v, pane_f, pane_n, paint)]


def shell(hull, rings, angles, windows=(), doors=(), visors=(), stripes=(), tone=WHITE, belly=0.90, seed=1, blinds=0.12, regions=(), flat=False):
    """The left half of the fuselage with everything drawn on it. rings: places along it (y) where it is cut across; angles: cuts along it, in degrees up from the belly. flat: windows and visors are only painted on."""
    us = [hull.s(y) for y in rings]
    boxes = [S.bounds(w)[1] for w in windows]
    clear = lambda a, b, v: not any(x0 - 0.05 < b and x1 + 0.05 > a and y0 - 0.03 < v < y1 + 0.03 for x0, y0, x1, y1 in boxes)
    lines, ends = [], [0.0] + us + [hull.end]
    for deg in angles:
        v = math.radians(deg) * hull.r
        lines += [[(a, v), (b, v)] for a, b in zip(ends, ends[1:]) if clear(a, b, v)]
    drawn = [(q, LIVERY, B) for q in stripes] + list(regions) + [(q, K.dim(tone, 0.50), None) for q in doors]
    if flat:
        drawn += [(q, "glass", "LL_Glass") for q in visors]
    whole = [(0, 0), (hull.end, 0), (hull.end, hull.up), (0, hull.up)]
    skin = hull.sheet("shell", whole, () if flat else list(windows) + list(visors), drawn, us, (), lines, color=tone, mat="LL_Gloss")
    # every panel is a slightly different white, and the belly is a little darker
    rng, cuts, tones, zs = random.Random(seed), [math.radians(a) * hull.r for a in angles], {}, hull.shape(0.0)
    me, at = skin.data, skin.data.color_attributes["Color"]
    for p in me.polygons:
        if me.materials[p.material_index].name != "LL_Gloss":
            continue
        c = p.center
        v = math.atan2(abs(c.x), hull.shape(c.y)[3] - c.z) * hull.r
        k = 1.0 if flat else tones.setdefault((sum(u < hull.s(c.y) for u in us) // 2, sum(q < v for q in cuts) // 3), 1 + rng.uniform(-0.022, 0.012))
        for li in p.loop_indices:
            q = k * (belly + (1 - belly) * ease(me.vertices[me.loops[li].vertex_index].co.z, zs[1] + 0.1, zs[3] + 0.4))
            r, g, b, a = at.data[li].color
            at.data[li].color = (r * q, g * q, b * q, a)
    parts = [skin]
    if not flat:
        if windows:
            parts += panes(hull, windows, seed=seed, blinds=blinds, tone=ll.mix(tone, "warm_grey", 0.55))
        for loop in visors:
            parts.append(hull.edge("post", loop, [(0, 0, 15), (-0.035, 0.035, 65)], FRAME, "LL_Gloss"))
            parts.append(hull.sheet("pane", K.offset_loop(loop, -0.035), us=us, depth=0.035, color=ll.mix("glass", "charcoal", 0.25), mat="LL_Glass"))
    return parts


def tail_pipe(hull, n=5, deep=0.3):
    """The small exhaust in the tip of the tail: a metal ring and a dark pipe."""
    half = [hull.point(hull.end, hull.up * k / n) for k in range(n + 1)]
    rim = half + [Vector((-p.x, p.y, p.z)) for p in half[-2:0:-1]]
    c, m = sum(rim, Vector()) / len(rim), len(rim)
    lip, back, away = [c + (p - c) * 0.74 + Vector((0, 0.03, 0)) for p in rim], [c + (p - c) * 0.70 - Vector((0, deep, 0)) for p in rim], [(p - c).normalized() for p in rim]
    band = [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)]
    ring = S.finish("pipe", rim + lip, band, [(q * 0.5 + Vector((0, 1, 0))).normalized() for q in away] + [Vector((0, 1, 0))] * m, [(METAL, "LL_Metal")] * m)
    hole = S.finish("pipe", lip + back, band, [-q for q in away] * 2, [("2A2C31", "LL_Paint")] * m)
    for o, wrong in ((ring, ring.data.polygons[0].normal.y < 0), (hole, hole.data.polygons[0].normal.dot(away[0]) > 0)):
        if wrong:
            o.data.flip_normals()
    return [ring, hole, lid("pipe", back, PIT, "LL_Paint", (0, 1, 0))]


def bulb(at, color, r=0.09, towards=(0, 0, 1), sides=7):
    """A small lamp standing on the skin."""
    o = K.lathe("bulb", [(r, 0), (r * 0.78, r * 0.68), (0, r)], color=color, mat="LL_Emit", sides=sides, angle=70)
    o.data.transform(Matrix.Translation(at) @ Vector(towards).to_track_quat("Z", "Y").to_matrix().to_4x4())
    return o


def blade(at, high, long, tone=WHITE):
    """A little aerial on the roof or belly (high less than 0)."""
    w = Wing((at[0], at[1], at[2] - math.copysign(0.05, high)), abs(high), ((0, math.copysign(90, high)),), ((0, 32),), ((0, at[1] + long), (abs(high), at[1] + long * 1.05)), ((0, 0.12),), camber=0, tip=0.12, steps=40)
    return grid("aerial", w, [0, abs(high) * 0.6, abs(high)], [-1, -0.5, 0, 0.5, 1], lambda s, v: (K.dim(tone, 0.9), "LL_Gloss"))


# ---------------------------------------------------------------- wings, tails and what moves on them

def line_on(w, s0, u0, s1, u1, wide=0.05, top=True):
    """A thin line on a wing between two places given as (metres along it, share of the chord), as a loop."""
    m = 1 if top else -1
    if abs(s1 - s0) < 1e-6:
        q = [(s0 - wide / 2, u0), (s0 + wide / 2, u0), (s0 + wide / 2, u1), (s0 - wide / 2, u1)]
    else:
        da, db = wide / 2 / w.row(s0)[3], wide / 2 / w.row(s1)[3]
        q = [(s0, u0 - da), (s1, u1 - db), (s1, u1 + db), (s0, u0 + da)]
    return [(s, m * math.sqrt(u)) for s, u in q]


def wing_skin(w, stations, vs=(-0.88, -0.60, -0.36, -0.155, 0.0, 0.145, 0.36, 0.62, 0.86), lead=(0.6, 1e9), trim=None, tone=WING, lines=(), regions=(), cuts=(), mat="LL_Gloss", seed=1):
    """A whole wing in one piece. lead: where the bare metal leading edge starts and stops; trim: (where the tip's paint starts, which paint); cuts: [(s0, s1, v at s)] for the hollows that hinged parts sit in."""
    L = w.long
    low, high = [(0, -1)], [(0, 1)]
    for s0, s1, cut in cuts:
        inner = [s0] + [s for s in stations if s0 < s < s1] + [s1]
        low += [(s0, -1)] + [(s, -cut(s)) for s in inner] + [(s1, -1)]
        high += [(s0, 1)] + [(s, cut(s)) for s in inner] + [(s1, 1)]
    outline = low + [(L, -1), (L, 1)] + high[::-1]
    s0, s1 = lead[0], min(lead[1], L)
    drawn = [(q, K.dim(tone, 0.55), None) for q in lines] + list(regions)
    if trim:
        drawn.append(([(trim[0], -1.1), (L + 1, -1.1), (L + 1, 1.1), (trim[0], 1.1)], LIVERY, trim[1]))
        s1 = min(s1, trim[0])
    drawn.append(([(s0, -0.155), (s1, -0.155), (s1, 0.145), (s0, 0.145)], METAL, "LL_Metal"))
    o = w.sheet("wing", outline, (), drawn, stations, vs, color=tone, mat=mat)
    end = lid("tip", [w.point(L, v) for v in (-1, -0.5, 0, 0.5)], LIVERY if trim else tone, trim[1] if trim else mat, w.point(L, 0) - w.point(L - 0.1, 0))
    return [patches(o, lambda c: (sum(q < w.where(c.x) for q in stations) // 2, c.z > 0), seed=seed), end]


def hinge_line(w, s0, u0, s1, u1):
    """A straight hinge between two places on a wing: returns v as a function of s."""
    a, b = w.row(s0), w.row(s1)
    y0, y1 = a[1] + a[3] * u0, b[1] + b[3] * u1
    return lambda s: w.back(s, y0 + (y1 - y0) * (s - s0) / (s1 - s0))


def hinged(w, name, s0, s1, cut, rows, tone=WING, mat="LL_Gloss", gap=0.03, arc=4, walls=(True, True)):
    """A flap, aileron, elevator or rudder: the back of a wing behind a hinge, with a round nose that turns inside a hollow. Returns (its pieces, the hollow, a point on the hinge, the hinge's direction)."""
    dark = K.dim(tone, 0.42)

    def ring(s, grow=1.0):
        v = cut(s)
        a, b = w.frame(s, -v), w.frame(s, v)
        c, half = (a[0] + b[0]) / 2, (b[0] - a[0]) / 2
        fore = w.point(s, 0) - c
        fore = (fore - half * fore.dot(half) / half.length_squared).normalized() * half.length
        turn = [math.pi * k / arc for k in range(arc + 1)]
        return c, [(c - half * math.cos(t) * grow + fore * math.sin(t) * grow, (fore * math.sin(t) - half * math.cos(t)).normalized()) for t in turn], a, b
    verts, nrm, faces, look = [], [], [], []
    ss = [s0 + gap + (s1 - s0 - 2 * gap) * k / rows for k in range(rows + 1)]
    for s in ss:
        v, (c, nose, a, b) = cut(s), ring(s)
        back = [1, (1 + v) / 2]
        row = [w.frame(s, -q)[:2] for q in back] + [a[:2]] + nose[1:-1] + [b[:2]] + [w.frame(s, q)[:2] for q in back[::-1]]
        verts += [p for p, _ in row]
        nrm += [q for _, q in row]
    n = len(row)
    for i in range(rows):
        for k in range(n - 1):
            faces.append((i * n + k, (i + 1) * n + k, (i + 1) * n + k + 1, i * n + k + 1))
            look.append((dark if 2 <= k < n - 3 else tone, mat))
    o = S.finish(name, verts, faces, nrm, look)
    way = w.point(ss[-1], 0) - w.point(ss[0], 0)
    pieces = [o, lid("end", verts[:n], K.dim(tone, 0.8), mat, -way), lid("end", verts[-n:], K.dim(tone, 0.8), mat, way)]
    # the hollow in the wing, and the walls at its ends
    hv, hn, hf, m = [], [], [], arc + 1
    for s in [s0] + ss[1:-1] + [s1]:
        c, nose, a, b = ring(s, 1.05)
        nose[0], nose[-1] = (a[0], nose[0][1]), (b[0], nose[-1][1])
        hv += [p for p, _ in nose]
        hn += [-q for _, q in nose]
    for i in range(rows):
        hf += [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k) for k in range(arc)]
    hollow = [S.finish("hollow", hv, hf, hn, [(dark, "LL_Paint")] * len(hf))]
    for s, m, wanted in ((s0, 1, walls[0]), (s1, -1, walls[1])):
        if wanted:
            v = cut(s)
            hollow.append(lid("wall", [w.point(s, q) for q in (-1, -(1 + v) / 2, -v, v, (1 + v) / 2)], dark, "LL_Paint", way * m))
    a, b = ring(s0)[0], ring(s1)[0]
    return pieces, hollow, a, (b - a).normalized()


def pod(w, s, u0, u1, wide, deep, tone=WING, rows=(0.0, 0.10, 0.30, 0.58, 0.84, 1.0), part=(0.0, 1.0)):
    """The fairing over a flap track: a smooth half-canoe hung under the wing at s, from u0 to u1 of the chord (it may run past the trailing edge). part keeps only a piece of it."""
    r = w.row(s)
    y0, y1 = r[1] + r[3] * u0, r[1] + r[3] * u1
    keep = [part[0]] + [q for q in rows if part[0] < q < part[1]] + [part[1]]
    size = lambda q: max(0.02, (1 - (1 - q / 0.42) ** 2) ** 0.6 if q < 0.42 else max(0.0, 1 - ((q - 0.42) / 0.58) ** 2.2) ** 0.75)
    verts, nrm, faces = [], [], []
    for q in keep:
        y, k = y0 + (y1 - y0) * q, size(q)
        z = w.point(s, -math.sqrt(max(0.0, min(0.995, (y - r[1]) / r[3])))).z + 0.06
        for t in (-90, -48, 0, 48, 90):
            f = math.radians(t)
            drop = (deep * k + 0.06) * math.cos(f) ** 0.8 if abs(t) < 90 else 0.0
            verts.append(Vector((r[0] + wide / 2 * k * math.sin(f), y, z - drop)))
            nrm.append(Vector((math.sin(f) / wide * 2, (q - 0.42) * 0.25, -math.cos(f) / deep * 0.6 - 0.05)).normalized())
    for i in range(len(keep) - 1):
        faces += [(i * 5 + k, i * 5 + k + 1, i * 5 + 6 + k, i * 5 + 5 + k) for k in range(4)]
    out = [S.finish("pod", verts, faces, nrm, [(tone, "LL_Gloss")] * len(faces))]
    if out[0].data.polygons[1].normal.z > 0:
        out[0].data.flip_normals()
    if part[0] > 0:
        out.append(lid("end", verts[:5], K.dim(tone, 0.5), "LL_Gloss", (0, -1, 0)))
    if part[1] < 1:
        out.append(lid("end", verts[-5:], K.dim(tone, 0.5), "LL_Gloss", (0, 1, 0)))
    return out


def panel(w, s0, s1, front, rear, up=0.035, bevel=0.03, tone=WING, gap=0.04):
    """A spoiler lying on the wing between s0 and s1; front and rear give y at s. Its underside is coral, so you notice when it stands up."""
    top, base, low = [], [], []
    a, b = s0 + gap, s1 - gap
    for s, y, i, j in ((a, front(a), 1, 1), (b, front(b), -1, 1), (b, rear(b), -1, -1), (a, rear(a), 1, -1)):
        p, n, _, _ = w.frame(s, w.back(s, y))
        top.append(w.point(s + i * bevel, w.back(s + i * bevel, y + j * bevel)) + n * up)
        base.append(p + n * up * 0.45)
        low.append(p + n * 0.006)
    n = (top[1] - top[0]).cross(top[2] - top[0]).normalized()
    n = n if n.z > 0 else -n
    c, v = sum(top, Vector()) / 4, top + base + low
    away = [((p - c) - n * (p - c).dot(n)).normalized() for p in top]
    turned = lambda q, d: q if (v[q[1]] - v[q[0]]).cross(v[q[2]] - v[q[0]]).dot(d) > 0 else q[::-1]
    faces = [turned((0, 1, 2, 3), n), turned((8, 9, 10, 11), -n)]
    for k in range(4):
        j = (k + 1) % 4
        d = away[k] + away[j]
        faces += [turned((k, j, 4 + j, 4 + k), d), turned((4 + k, 4 + j, 8 + j, 8 + k), d)]
    return S.finish("panel", v, faces, [n] * 4 + [(n + q).normalized() for q in away] + [-n] * 4, [(tone, "LL_Gloss"), (ll.mix("coral", "white", 0.25), "LL_Gloss")] + [(tone, "LL_Gloss")] * 8)


# ---------------------------------------------------------------- engines

def engine(at, R, L, wing, name, sides=26, tone=LIVERY, blades=18):
    """A nacelle whose intake is centred on at, hung from a wing by a pylon. Returns (what stays still, the fan)."""
    duct, warm, hot, steel, paint = "3A3D42", ll.mix("steel", "timber", 0.35), ll.mix("steel", "bark_dark", 0.55), "LL_Metal", "LL_Paint"
    parts = [spin("cowl", [(-0.90 * L, 0.74 * R, duct, paint), (-L, 0.775 * R, METAL, steel), (-L, 0.80 * R, tone, A), (-0.70 * L, 0.935 * R, tone, A), (-0.36 * L, R, tone, A),
                           (-0.105 * L, 0.965 * R, METAL, steel), (-0.03 * L, 0.915 * R, METAL, steel), (0, 0.865 * R, METAL, steel), (-0.025 * L, 0.815 * R, METAL, steel), (-0.085 * L, 0.785 * R, K.dim("steel", 0.55), paint), (-0.32 * L, 0.80 * R)], at, sides=sides),
             spin("core", [(-1.17 * L, 0.32 * R, duct, paint), (-1.25 * L, 0.375 * R, warm, steel), (-1.24 * L, 0.40 * R, warm, steel), (-1.06 * L, 0.52 * R, warm, steel), (-0.90 * L, 0.60 * R, duct, paint), (-0.90 * L, 0.75 * R)], at, sides=max(14, sides * 2 // 3)),
             spin("plug", [(-1.52 * L, 0, hot, steel), (-1.47 * L, 0.06 * R, hot, steel), (-1.16 * L, 0.27 * R, hot, steel), (-1.10 * L, 0.33 * R)], at, sides=max(12, sides // 2))]
    x, y, z = at
    s = wing.where(x)
    r = wing.row(s)
    up = wing.point(s, -0.45).z - (z + 0.80 * R) + 0.12
    front, lead, end = y + 0.33 * L, r[1] - 0.02 * r[3], r[1] + 0.52 * r[3]
    fin = Wing((x, front, z + 0.80 * R), up, ((0, 90),), ((0, math.degrees(math.atan2(lead - front, up))),), ((0, y + 1.10 * L), (up, end)), ((0, 0.40 * R / (y + 1.10 * L - front)), (up, 0.34 * R / (end - lead))), camber=0, tip=0, steps=60)
    parts.append(grid("pylon", fin, [0, up * 0.5, up], [-1, -0.75, -0.45, -0.2, 0, 0.2, 0.45, 0.75, 1], lambda s, v: (WING, "LL_Gloss")))
    # a little fin that tidies the air, on the side nearest the cabin
    f = math.radians(38)
    out = Vector((-math.sin(f), 0, math.cos(f)))
    a, b = (Vector((x, y + q * L, z)) + out * 0.985 * R for q in (0.16, 0.46))
    c, d, n = b + out * R * 0.24, a.lerp(b, 0.62) + out * R * 0.24, out.cross(b - a).normalized()
    parts += [lid("strake", (a, b, c, d), tone, A, n * m) for m in (1, -1)]
    return parts, fan(name, (x, y + 0.27 * L, z), 0.795 * R, blades)


def fan(name, at, R, blades):
    """Blades, the disc behind them and a spinner with a swirl on it, so you can see it turn."""
    body, edge, hub = "505A64", ll.mix("steel", "white", 0.30), "3B424B"
    parts = [spin("disc", [(-0.16 * R, R, PIT, "LL_Paint"), (-0.16 * R, 0)], sides=20)]
    verts, faces, look = [], [], []
    for k in range(blades):
        n, a0 = len(verts), math.tau * k / blades
        for r, lead, wide in ((0.24, 0.0, 1.10), (0.62, 0.11, 1.18), (0.99, 0.0, 1.22)):      # how far ahead of its root it leans, and how much of the ring it covers
            for q, f in ((0, 0.11), (0.45, 0.03), (1, -0.13)):
                a = a0 + lead + math.tau / blades * wide * (q - 0.5)
                verts.append(Vector((r * R * math.cos(a), -f * R * (1.25 - 0.55 * r), r * R * math.sin(a))))
        for i in (0, 3):
            for j in (0, 1):
                faces.append((n + i + j, n + i + j + 1, n + i + j + 4, n + i + j + 3))
                look.append((body if j else edge, "LL_Gloss"))
    me = bpy.data.meshes.new("blades")
    me.from_pydata(verts, [], faces)
    me.update()
    m = -1 if sum(p.normal.y for p in me.polygons) > 0 else 1
    parts.append(S.finish("blades", verts, [f[::m] for f in faces], [v.normal * m for v in me.vertices], look))
    nose = spin("spinner", [(-0.10 * R, 0.265 * R, hub, "LL_Gloss"), (0.06 * R, 0.235 * R, hub, "LL_Gloss"), (0.22 * R, 0.145 * R, hub, "LL_Gloss"), (0.32 * R, 0.0)], sides=13)
    white, col = (*ll.rgb("white"), 1), nose.data.color_attributes["Color"]
    for p in nose.data.polygons:                   # the swirl
        a, r = math.atan2(p.center.z, p.center.x), math.hypot(p.center.x, p.center.z) / (0.265 * R)
        if 0.18 < r and abs((a - 2.6 * r + math.pi) % math.tau - math.pi) < 0.42:
            for li in p.loop_indices:
                col.data[li].color = white
    return K.pivot(K.place(ll.join(name, parts + [nose]), at), at, name)


# ---------------------------------------------------------------- wheels

def wheel(at, r, w, side=1, sides=12):
    """A tyre and its hub, with its face to the left (side = 1) or right."""
    rim, hub, paint = CREAM, ll.mix("steel", "white", 0.2), "LL_Paint"
    line = [(-0.44 * w, 0, K.dim(rim, 0.6), paint), (-0.44 * w, 0.62 * r, RUBBER, paint), (-0.34 * w, r, RUBBER, paint), (0.34 * w, r, RUBBER, paint),
            (0.46 * w, 0.62 * r, rim, "LL_Gloss"), (0.24 * w, 0.36 * r, hub, "LL_Metal"), (0.42 * w, 0)]
    return K.place(spin("wheel", line, axis="x", sides=sides, crease=64), at, (0, 0, 0 if side > 0 else 180))


def leg(hinge, foot, r, w, across, axle=0.0, thick=0.13, brace=None, sides=12, link=1, lamps=False):
    """A leg from its hinge down to its wheels. across: how far each wheel is from the leg; axle: half the distance between the two axles of a bogie (0 for a single axle). Returns its pieces."""
    h, f = Vector(hinge), Vector(foot)
    mid = h.lerp(f, 0.55)
    parts = [rod(h, mid, thick, STRUT, "LL_Gloss", 9), rod(mid, f, thick * 0.62, METAL, "LL_Metal", 7, caps=False)]
    axles = [f + Vector((0, d, 0)) for d in ((-axle, axle) if axle else (0,))]
    if axle:
        parts.append(rod(*axles, thick * 0.80, STRUT, "LL_Gloss", 6))
    for a in axles:
        x = Vector((across, 0, 0))
        parts += [rod(a - x, a + x, thick * 0.45, METAL, "LL_Metal", 5, caps=False)] + [wheel(a + x * m, r, w, m, sides) for m in (1, -1)]
    knee = mid.lerp(f, 0.45) + Vector((0, link * thick * 2.6, 0))      # the scissor link that stops the wheels from turning on the leg
    parts += [rod(p, q, thick * 0.26, STRUT, "LL_Gloss", 4, caps=False) for p, q in ((mid + Vector((0, link * thick * 0.8, 0)), knee), (knee, f + Vector((0, link * thick * 0.6, thick * 0.6))))]
    for q in brace or ():
        parts.append(rod(h.lerp(f, 0.42), q, thick * 0.42, STRUT, "LL_Gloss", 5, caps=False))
    for m in (1, -1) if lamps else ():
        parts.append(spin("lamp", [(-0.10, thick * 0.4, "charcoal", "LL_Gloss"), (0.0, thick * 0.75, "charcoal", "LL_Gloss"), (0.02, thick * 0.66, ll.mix("sun", "white", 0.75), "LL_Emit"), (0.045, 0)], h.lerp(f, 0.42) + Vector((m * thick * 1.5, -thick * 0.9, 0)), sides=8))
    return parts


def gear_door(at, long, high, turn=0, tone=WHITE, tilt=0.0):
    """A thin door with round lower corners. It lies along the plane, or across it when turn is 90. at is the middle of its top edge."""
    o = K.plate("door", K.rrect(-long / 2, -high, long / 2, 0, (min(0.3 * high, 0.3), min(0.3 * high, 0.3), 0, 0), 2), -0.02, 0.02, tone, "LL_Gloss", r=0, rot=(90, 0, 90))
    return K.place(o, at, (0, tilt, turn))


def swung(p, hinge, axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 3, Vector(axis)) @ (Vector(p) - Vector(hinge)) + Vector(hinge)


def outside(p, hull, wing):
    """How far a point is outside the plane's skin."""
    far = hull.out(p)
    if far > 0 and abs(p[0]) > wing.rows[0][0]:
        s = wing.where(abs(p[0]))
        row = wing.row(s)
        u = (p[1] - row[1]) / row[3]
        if 0.01 < u < 0.99:
            far = min(far, max(wing.point(s, -math.sqrt(u)).z - p[2], p[2] - wing.point(s, math.sqrt(u)).z))
    return far


def fold(name, pieces, hinge, axis, P, most=118, spare=0.07):
    """Join a leg, put its origin on its hinge, and find how far it must turn to tuck itself away with a little room to spare. Says so if some of it would still show."""
    o = K.pivot(ll.join(name, pieces), hinge, name)
    pts = {tuple(round(q, 3) for q in v.co + o.location) for v in o.data.vertices}
    worst = lambda d: max((outside(swung(p, hinge, axis, d), P.hull, P.wing), p) for p in pts)
    best = min((max(worst(d)[0], -spare), abs(d - 95), d) for d in range(80, most + 1, 2))
    if best[0] > -0.02:
        far, p = worst(best[2])
        print(f"NOTE {P.name} {name} turned {best[2]} degrees: {tuple(round(q, 2) for q in p)} goes to {tuple(round(q, 2) for q in swung(p, hinge, axis, best[2]))}, {far:.2f} m outside")
    P.fold[name] = (axis, best[2])
    return o


# ---------------------------------------------------------------- the shapes of the three planes

class Plane:
    """The shapes and numbers that every version of a plane shares."""

    def __init__(self, **k):
        self.__dict__.update(k, fold={}, hinge={})


def leg_of(hinge, foot, r, w, across, axis, axle=0.0, thick=0.13, brace=(), doors=(), link=1):
    """What one leg is like: see leg() for most of it. axis: what it turns about to tuck itself away. doors: [(middle of the top edge, (long, high), tilt)]."""
    return SimpleNamespace(hinge=hinge, foot=foot, r=r, w=w, across=across, axis=axis, axle=axle, thick=thick, brace=brace, doors=doors, link=link)


FORWARD, INWARD = (-1, 0, 0), (0, 1, 0)

TWIN = Plane(
    name="Twin", tone=WHITE,
    hull=Hull(dict(at=-17.55, top=[(0, 3.30), (0.25, 3.78), (0.9, 4.30), (1.9, 4.90), (3.0, 5.42), (4.5, 5.82), (6.8, 5.95)], low=[(0, 3.30), (0.25, 2.80), (0.9, 2.38), (2.1, 2.04), (3.8, 1.85), (6.0, 1.80)],
                   half=[(0, 0.0), (0.25, 0.56), (0.9, 1.05), (2.1, 1.55), (3.9, 1.91), (6.2, 2.0)]),
              dict(at=20.05, top=[(9, 5.95), (15, 5.88), (20.05, 5.58)], low=[(6.0, 1.80), (9.5, 2.12), (13, 3.00), (16.5, 4.08), (20.05, 5.05)], half=[(6.5, 2.0), (10.5, 1.83), (14, 1.40), (17.5, 0.80), (20.05, 0.26)]),
              0.482, fair=(-7.0, 5.0, 3.0, 4.0, 0.24, 0.16, 0.9)),
    wing=Wing((1.2, -6.35, 2.35), 18.35, ((0, 5.4), (14.9, 5.6), (17.1, 74), (18.35, 76)), ((0, 56), (0.7, 56), (2.0, 27.5), (15, 27.5), (16.6, 42), (18.35, 46)), ((0, 2.05), (0.9, 2.0), (5.2, 1.62), (14.9, 4.32), (16.2, 4.85), (17.3, 5.6), (18.35, 6.5)),
              ((0, 0.165), (0.9, 0.15), (2, 0.135), (5.2, 0.118), (15, 0.105), (18.35, 0.09)), ((0, 2.5), (5.2, 1.0), (15, -1.5)), tip=0.7),
    tail=Wing((0.5, 14.4, 4.92), 5.75, ((0, 6),), ((0, 32),), ((0, 18.65), (5.75, 19.55)), ((0, 0.11), (5.75, 0.09)), camber=-0.006, tip=0.6),
    fin=Wing((0, 11.3, 5.70), 6.1, ((0, 90),), ((0, 66), (0.9, 66), (2.0, 40)), ((0, 19.15), (6.1, 20.35)), ((0, 0.10), (6.1, 0.09)), camber=0, tip=0.8),
    engines=[(5.75, -6.3, 1.85)], R=1.28, L=3.6, sides=22, blades=18,
    floor=3.45, door=(-12.35, 0.86, 1.86), doors=(-12.35, 12.75), windows=[(4.50, [-10.9 + 0.74 * k for k in range(31)])], pane=(0.32, 0.46, 0.095),
    eye=(0, -14.4, 4.55), visors=([(3, -12), (38, -11), (36, 12), (3, 13)], [(42, -11), (74, -8), (70, 11.5), (40, 12)], [(78, -7.5), (104, -2), (97, 9), (74, 11.3)]),
    bands=[[(-15.6, 3.30, 0.01), (-12, 3.24, 0.09), (-6, 3.24, 0.13), (0, 3.28, 0.17), (5.5, 3.50, 0.24), (9.5, 0.52, 0.33), (12.8, 0.66, 0.42), (15.4, 0.84, 0.48), (17.4, 1.05, 0.46)]],
    rings=[-17.52, -17.43, -17.25, -16.95, -16.45, -15.7, -14.85, -13.75, -12.55, -11.27, -6.83, -2.39, 2.05, 6.49, 11.67, 14.6, 16.4, 18.2],
    tip_paint=15.0, tail_paint=3.9, lead=1.7, ribs=[0.45, 0.9, 1.5, 2.2, 3.6, 5.2, 7.4, 11.5, 14.6, 15.2, 15.7, 16.2, 16.7, 17.2], tail_ribs=[1.2, 2.8], fin_ribs=[0.5, 0.9, 1.4, 2.0, 3.6],
    flaps=(1.6, 11.5, 0.77, (5.2,)), ailerons=(11.7, 14.6, 0.76), spoilers=(0.60, (5.6, 7.4, 9.2, 11.0)), pods=((4.2, 0.30), (7.6, 0.27), (10.9, 0.24)), pod=0.26, tail_line=(1.0, 5.0, 0.70), fin_line=(1.9, 5.4, 0.68, 0.66),
    legs=dict(gear_n=leg_of((0, -12.45, 2.32), (0, -12.45, 0.38), 0.38, 0.24, 0.25, FORWARD, thick=0.085, brace=[(0, -13.3, 2.30)], doors=[((m * 0.30, -12.55, 1.84), (1.0, 0.42), m * -8) for m in (1, -1)]),
              gear_l=leg_of((3.0, 0, 2.5), (3.75, 0, 0.585), 0.585, 0.42, 0.42, INWARD, thick=0.12, link=-1, brace=[(3.0, -0.95, 2.5)], doors=[((3.32, 0, 2.2), (0.85, 0.9), -17)])),
    lamp=0.09, landing=1.55, beacons=(-1.6, -8.6), aerials=((-8.0, 0.32, 0.45), (4.0, 0.28, 0.4), (-9.5, -0.26, 0.4)))

WIDE = Plane(
    name="Wide", tone=WHITE,
    hull=Hull(dict(at=-33.2, top=[(0, 4.35), (0.3, 5.02), (1.0, 5.72), (2.2, 6.60), (3.6, 7.42), (5.4, 8.00), (8.5, 8.25)], low=[(0, 4.35), (0.3, 3.70), (1.0, 3.16), (2.4, 2.67), (4.6, 2.32), (7.5, 2.15)],
                   half=[(0, 0.0), (0.3, 0.80), (1.0, 1.46), (2.4, 2.18), (4.6, 2.76), (7.6, 3.0)]),
              dict(at=33.6, top=[(17, 8.25), (25, 8.12), (33.6, 7.62)], low=[(12, 2.15), (17, 2.62), (22.5, 4.0), (28, 5.7), (33.6, 6.95)], half=[(12.5, 3.0), (18.5, 2.72), (24, 1.98), (29.5, 1.02), (33.6, 0.34)]),
              0.49, fair=(-13.5, 9.0, 4.5, 6.0, 0.28, 0.24, 0.9), tip=1.6),
    wing=Wing((1.8, -11.9, 3.15), 32.1, ((0, 6.2), (17, 6.2), (25, 11), (32.1, 54)), ((0, 56), (1.2, 56), (3.0, 33.5), (25.5, 33.5), (32.1, 56)), ((0, 2.9), (1.2, 2.85), (9.3, 3.5), (27.0, 10.6), (30, 12.4), (32.1, 14.3)),
              ((0, 0.155), (1.2, 0.142), (3, 0.128), (9.3, 0.112), (27, 0.095), (32.1, 0.085)), ((0, 2.5), (9.3, 1.0), (27, -1.5)), tip=1.3),
    tail=Wing((0.8, 24.6, 6.35), 9.0, ((0, 7),), ((0, 36),), ((0, 31.0), (9.0, 33.3)), ((0, 0.11), (9.0, 0.09)), camber=-0.006, tip=0.9),
    fin=Wing((0, 19.5, 7.9), 9.1, ((0, 90),), ((0, 66), (1.3, 66), (2.8, 42)), ((0, 31.6), (9.1, 33.9)), ((0, 0.10), (9.1, 0.09)), camber=0, tip=1.3),
    engines=[(10.6, -9.57, 2.9)], R=2.05, L=5.6, sides=26, blades=20,
    floor=5.05, door=(-26.6, 1.07, 1.93), doors=(-26.6, -13.4, 5.8, 22.0), windows=[(6.15, [-25.0 + 0.8 * k for k in range(58) if k not in (14, 15, 38, 39)])], pane=(0.36, 0.52, 0.105),
    eye=(0, -29.6, 5.95), visors=([(2.5, -12.5), (45, -11.5), (42, 11), (2.5, 12.5)], [(49.5, -11), (99, -3.5), (91, 9), (46.5, 11)]),
    bands=[[(-31.4, 4.3, 0.02), (-27, 4.02, 0.12), (-18, 3.98, 0.19), (-6, 4.15, 0.26), (5, 4.65, 0.35), (13, 0.52, 0.47), (19.5, 0.66, 0.60), (24.5, 0.83, 0.70), (28.2, 1.03, 0.66)],
           [(-29.5, 4.66, 0.01), (-26, 4.53, 0.045), (-18, 4.52, 0.06), (-6, 4.78, 0.075), (5, 5.42, 0.09), (12, 0.62, 0.11), (17.5, 0.78, 0.13), (22.5, 1.02, 0.13)]],
    rings=[-33.16, -33.02, -32.7, -32.15, -31.4, -30.4, -29.1, -27.4, -25.4, -19.0, -12.6, -6.2, 0.2, 6.6, 13.0, 18.6, 23.2, 26.0, 28.6, 31.2],
    tip_paint=26.6, tail_paint=6.6, lead=2.8, ribs=[0.7, 1.2, 2.0, 3.0, 5.6, 9.3, 14.5, 20.5, 26.0, 27.4, 28.6, 29.6], tail_ribs=[1.6, 4.0], fin_ribs=[0.7, 1.3, 2.0, 2.9, 5.2],
    flaps=(2.6, 18.6, 0.775, (9.3,)), ailerons=(18.8, 25.0, 0.76), spoilers=(0.61, (9.8, 12.0, 14.2, 16.4, 18.6)), pods=((5.4, 0.46), (13.0, 0.42), (18.4, 0.36)), pod=0.42, tail_line=(1.6, 8.0, 0.70), fin_line=(2.8, 8.0, 0.68, 0.66),
    legs=dict(gear_n=leg_of((0, -28.3, 2.95), (0, -28.3, 0.53), 0.53, 0.35, 0.36, FORWARD, thick=0.12, brace=[(0, -29.6, 2.9)], doors=[((m * 0.44, -28.4, 2.32), (1.5, 0.62), m * -8) for m in (1, -1)]),
              gear_l=leg_of((4.5, 0, 3.5), (5.2, 0, 0.69), 0.69, 0.50, 0.70, INWARD, axle=0.98, thick=0.22, link=-1, brace=[(4.5, -1.6, 3.5)], doors=[((4.88, 0, 3.05), (1.4, 1.35), -12)])),
    lamp=0.12, landing=2.4, beacons=(-2.0, -14.6), aerials=((-16.0, 0.42, 0.6), (8.0, 0.36, 0.5), (-17.0, -0.34, 0.5)))

DECK = Plane(
    name="Deck", tone=CREAM,
    hull=Hull(dict(at=-36.4, top=[(0, 4.60), (0.3, 5.42), (1.0, 6.18), (2.0, 7.12), (3.3, 8.28), (4.8, 9.30), (6.6, 10.05), (9.0, 10.46), (12.0, 10.55)], low=[(0, 4.60), (0.3, 3.92), (1.0, 3.36), (2.4, 2.78), (4.6, 2.36), (7.5, 2.18), (10.0, 2.15)],
                   half=[(0, 0.0), (0.3, 1.02), (1.0, 1.86), (2.4, 2.70), (4.6, 3.30), (7.4, 3.52), (10.0, 3.55)]),
              dict(at=36.3, top=[(14, 10.55), (24, 10.42), (31, 9.95), (36.3, 9.25)], low=[(9.0, 2.15), (14.5, 2.62), (20.5, 4.05), (27, 5.95), (32.5, 7.55), (36.3, 8.45)], half=[(10.5, 3.55), (17, 3.32), (23.5, 2.62), (29.5, 1.62), (34, 0.75), (36.3, 0.40)]),
              0.42, n=(2.35, 2.35), fair=(-18.0, 10.0, 5.0, 7.0, 0.25, 0.30, 1.1), tip=2.0),
    wing=Wing((2.2, -16.0, 3.5), 39.9, ((0, 6.3), (33.8, 6.3), (38.2, 64), (39.9, 68)), ((0, 56), (1.4, 56), (3.4, 35.5), (33.5, 35.5), (37.5, 48), (39.9, 54)), ((0, 3.0), (1.5, 3.1), (12.1, 6.0), (34.0, 15.2), (37.0, 16.8), (39.9, 19.2)),
              ((0, 0.155), (1.4, 0.142), (3.4, 0.125), (12.1, 0.108), (34, 0.095), (39.9, 0.085)), ((0, 2.5), (12, 1.0), (34, -1.5)), tip=1.5),
    tail=Wing((1.0, 22.0, 7.55), 14.6, ((0, 6.5),), ((0, 37),), ((0, 33.6), (14.6, 36.4)), ((0, 0.11), (14.6, 0.09)), camber=-0.006, tip=1.3),
    fin=Wing((0, 15.4, 10.05), 13.95, ((0, 90),), ((0, 66), (1.8, 66), (4.0, 41)), ((0, 33.4), (13.95, 36.6)), ((0, 0.10), (13.95, 0.09)), camber=0, tip=2.0),
    engines=[(14.9, -9.75, 3.15), (25.7, -1.98, 4.35)], R=1.85, L=5.0, sides=22, blades=16,
    floor=5.2, upper=7.75, door=(-28.7, 1.07, 1.93), pane=(0.40, 0.56, 0.12),
    row=lambda k: -27.2 + 0.84 * k,                # the middle of each cabin window, on both decks
    gaps=((12, 13, 34, 35, 44, 45, 55, 56), (4, 5, 36, 37, 52, 53)),      # where a door takes the place of two windows: main deck, upper deck
    eye=(0, -33.4, 6.5), visors=([(3, -15), (38, -14), (36, 14), (3, 15)], [(42, -14), (74, -10), (70, 13.5), (40, 14)], [(78, -9.5), (104, -3), (97, 10), (74, 13)]),
    lounge=(0, -30.5, 8.8), lounge_panes=([(2, -10), (28, -10), (28, 6), (2, 6.5)], [(31, -10), (58, -9), (58, 5.5), (31, 6)], [(61, -9), (84, -7.5), (84, 5), (61, 5.5)]),
    tip_paint=34.2, tail_paint=12.9, lead=3.2, ribs=[0.7, 1.4, 2.2, 3.4, 6.4, 10.1, 13.9, 17.7, 21.4, 25.2, 29.6, 33.0, 34.2, 35.0, 35.8, 36.6, 37.5], tail_ribs=[2.5, 6.5, 10.0], fin_ribs=[0.9, 1.8, 2.8, 4.0, 7.2, 10.0],
    flap=(2.6, 25.2, 0.816, 0.728), aileron=(26.2, 33.0, 0.74, 0.74), elevator=(1.3, 12.7, 0.71, 0.68), rudder=(1.7, 12.0, 0.70, 0.66), spoiler=(5.4, 24.4, 1.55), pod=0.46,
    legs=dict(gear_n=leg_of((0, -30.8, 2.95), (0, -30.8, 0.63), 0.63, 0.40, 0.42, FORWARD, thick=0.14, brace=[(0, -32.2, 2.9)], doors=[((m * 0.52, -30.9, 2.30), (1.7, 0.72), m * -8) for m in (1, -1)]),
              gear_l=leg_of((5.7, 0, 3.85), (6.25, 0, 0.70), 0.70, 0.50, 0.66, INWARD, axle=0.86, thick=0.23, link=-1, brace=[(5.7, -1.9, 3.85)], doors=[((6.18, 0, 3.35), (1.5, 1.35), -9)]),
              gear_c=leg_of((2.0, -2.0, 3.3), (2.0, -2.0, 0.70), 0.70, 0.50, 0.62, FORWARD, axle=0.86, thick=0.21, brace=[(2.0, -0.6, 3.1)], doors=[((2.65, -2.0, 2.2), (1.6, 0.7), -6)])),
    lamp=0.14, landing=2.6, beacons=(-3.0, -19.5), aerials=((-20.0, 0.50, 0.7), (6.0, 0.42, 0.6), (-21.5, -0.40, 0.6)))


# ---------------------------------------------------------------- parts that all three share

def undercarriage(P):
    """The legs: nose, left, right and, if there is one, the pair under the belly. Each is one part that turns about its hinge."""
    out = []
    for name, q in P.legs.items():
        pieces = []
        for m in (1, -1) if name == "gear_c" else (1,):
            flip = lambda v: (v[0] * m, *v[1:])
            pieces += leg(flip(q.hinge), flip(q.foot), q.r, q.w, q.across, q.axle, q.thick, [flip(b) for b in q.brace], link=q.link, lamps=name == "gear_n")
            pieces += [gear_door(flip(at), *size, tilt=m * tilt) for at, size, tilt in q.doors]
        out.append(fold(name, pieces, (0, *q.hinge[1:]) if name == "gear_c" else q.hinge, q.axis, P))
        if name == "gear_l":
            out.append(mirror(out[-1], "gear_r"))
    return out


def lamps(P):
    """Red on the left wingtip, green on the right, white on the tail, two red beacons and two landing lamps; and the little aerials."""
    h, w, r, out = P.hull, P.wing, P.lamp, []
    glow = ll.mix("sun", "white", 0.75)
    tip = w.point(w.long - w.tip * 0.35, 0)
    y0, y1 = P.beacons
    top, low, end = h.point(h.s(y0), h.up), h.point(h.s(y1), 0), h.point(h.end, h.up)
    out += [bulb(tip, "red", r, (0.2, -1, 0.3)), bulb((-tip.x, tip.y, tip.z), "3FBF6A", r, (-0.2, -1, 0.3)), bulb(end - Vector((0, 0.1, 0.02)), glow, r * 0.8, (0, 0.6, 1))]
    out += [bulb(top - Vector((0, 0, 0.02)), "red", r * 1.2), bulb(low + Vector((0, 0, 0.02)), "red", r * 1.2, (0, 0, -1))]
    land = w.point(P.landing, 0)
    out += [bulb((m * land.x, land.y + r * 0.3, land.z), glow, r * 1.5, (0, -1, 0), 10) for m in (1, -1)]
    P.lights = dict(left=tip, right=Vector((-tip.x, tip.y, tip.z)), tail=Vector((0, h.y1, end.z)), beacon=[top + Vector((0, 0, 0.1)), low - Vector((0, 0, 0.1))], landing=[Vector((m * land.x, land.y - 0.15, land.z)) for m in (1, -1)])
    for y, high, long in P.aerials:
        out.append(blade(h.point(h.s(y), h.up if high > 0 else 0), high, long, P.tone))
    return out


# ---------------------------------------------------------------- the numbers

def game(v, digits=3):
    """A place or direction as the game has it: to the left, up, forwards."""
    return [round(q, digits) + 0.0 for q in (v[0], v[2], -v[1])]


def note(**sections):
    """Write or replace sections of web/src/planes.json."""
    book = json.loads(NUMBERS.read_text(encoding="utf-8")) if NUMBERS.exists() else {}
    book.update(sections)
    book = {k: book[k] for k in ("Twin", "Wide", "Deck", "cabin", "cockpit") if k in book}
    lines = []
    for k, part in book.items():
        lines.append(f' "{k}": {{\n' + ",\n".join(f'  "{q}": ' + (json.dumps(v) if q != "seats" else "[\n" + ",\n".join("   " + json.dumps(s) for s in v) + "\n  ]") for q, v in part.items()) + "\n }")
    NUMBERS.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def numbers(P, objs):
    """What the game needs to know about a plane, from the shapes themselves."""
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    h, flip = P.hull, lambda v: Vector((-v[0], v[1], v[2]))
    out = dict(length=round(hi.y - lo.y, 2), span=round(hi.x - lo.x, 2), height=round(hi.z, 2), tris=sum(ll.tris(o) for o in objs), nose=game((0, h.y0, h.shape(h.y0)[3])), tail=game((0, h.y1, h.shape(h.y1)[3])))
    n, l = P.legs["gear_n"], P.legs["gear_l"]
    out.update(wheel_n=game((0, n.foot[1], 0)), wheel_l=game((l.foot[0], l.foot[1], 0)), wheel_r=game((-l.foot[0], l.foot[1], 0)))
    if "gear_c" in P.legs:
        out["wheel_c"] = game((0, P.legs["gear_c"].foot[1], 0))
    turns = {k: {"axis": game(a), "up": d} for k, (a, d) in P.fold.items()}
    a, d = P.fold["gear_l"]
    turns["gear_r"] = {"axis": game(-flip(a)), "up": d}
    out["gear"] = dict(sorted(turns.items()))
    if P.hinge:
        # a turn about the line from the left tip to the root lifts the front of a flap and drops its back; the right wing mirrors it
        pair = lambda n, way, **k: {f"{n}_l": {"axis": game(P.hinge[n][1] * way, 4), **k}, f"{n}_r": {"axis": game(-flip(P.hinge[n][1] * way), 4), **k}}
        out.update(flaps=pair("flap", -1, down=32), spoilers=pair("spoiler", 1, up=52), ailerons=pair("aileron", -1, most=20), elevators=pair("elevator", -1, most=20), rudder={"axis": game(P.hinge["rudder"][1], 4), "most": 24})
        out["note"] = "A positive turn (right-hand rule) drops the back edge of flaps, ailerons and elevators, lifts the back edge of spoilers, and swings the back edge of the rudder to the right, which turns the nose right."
    out["fans"] = [game(o.location) + [round(0.795 * P.R, 3)] for o in sorted((o for o in objs if o.name.startswith("fan_")), key=lambda o: o.name)]
    side = [(m * x, y + 1.27 * P.L, z) for m in (1, -1) for x, y, z in (P.engines if m > 0 else P.engines[::-1])]
    out["exhausts"] = [game(p) for p in side]
    out["lights"] = {k: [game(q) for q in v] if isinstance(v, list) else game(v) for k, v in P.lights.items()}
    y, wide, tall = P.door
    out["door"] = {"at": game(h.point(*h.side(y, P.floor))), "wide": wide, "tall": tall}
    note(**{P.name: out})


# ---------------------------------------------------------------- seeing them

PAINT = {"Twin": ("coral", "sea"), "Wide": ("navy", "loop_yellow"), "Deck": ("loop_green", "loop_yellow")}


def painted(draw):
    """Previews show the planes in the kind of paint that the game puts on them."""
    def f(name, *a, **k):
        tail, trim = next((c for n, c in PAINT.items() if n in name), PAINT["Deck"])
        for m in bpy.data.materials:
            c = {A: tail, B: trim}.get(m.name)
            if c and "paint" not in m.node_tree.nodes:
                nt = m.node_tree
                b, mix = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeMix")
                mix.name, mix.data_type, mix.blend_type = "paint", "RGBA", "MULTIPLY"
                mix.inputs["Factor"].default_value = 1.0
                nt.links.new(b.inputs["Base Color"].links[0].from_socket, mix.inputs["A"])
                mix.inputs["B"].default_value = (*ll.rgb(c), 1)
                nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        return draw(name, *a, **k)
    return f


ll.preview = painted(ll.preview)


# ---------------------------------------------------------------- the planes

def smile(P, step=8, fine=4):
    """Our own stripe: under the windscreen like the smile on the bus, level between the decks, then up to the fin."""
    h = P.hull
    front = [(*h.seen((0, -33.0, 5.3), q, -31 + 35 * (1 - math.cos(math.radians(q))) ** 1.15), 0.17 + 0.0012 * q) for q in range(0, 81, step)]
    keys = [(-31.0, 6.85, 0.275), (-29.9, 7.35, 0.28), (-28.2, 7.55, 0.28), (-20, 7.55, 0.28), (0, 7.55, 0.28), (13, 7.55, 0.29), (18, 7.68, 0.33), (22, 8.15, 0.41), (25.5, 0.70, 0.52), (28.5, 0.84, 0.62), (30.8, 1.03, 0.66)]
    return along(h, keys, fine, front)


def badge(f, n=22):
    """The loop on our own fin: a ring, as (outline, colour, material) for both sides."""
    ring = [[(7.2 + r * math.sin(k * math.tau / n), 29.0 + r * math.cos(k * math.tau / n)) for k in range(n)] for r in (2.35, 1.72)]
    return [([(s, m * f.back(s, y)) for s, y in q], LIVERY, mat) for q, mat in zip(ring, (B, A)) for m in (1, -1)]


def see(*views):
    """The preview views to draw: all of them, or only those named by --see=ac."""
    want = next((a[6:] for a in sys.argv if a.startswith("--see=")), "abcdefghijkl")
    return [v for q, v in zip("abcdefghijkl", views) if q in want]


def jet(P):
    """A jet with an engine under each wing and one row of windows a side."""
    h, w, t, f = P.hull, P.wing, P.tail, P.fin
    windows = [window(h, y, z, *P.pane) for z, ys in P.windows for y in ys]
    doors = [door(h, y, P.floor, *P.door[1:]) for y in P.doors]
    left = shell(h, P.rings, [18 * k for k in range(1, 10)], windows, doors, [visor(h, P.eye, c) for c in P.visors], [stripe(h, along(h, b)) for b in P.bands], tone=P.tone)
    (a, b, u, joints), (c, d, v), (n, cuts) = P.flaps, P.ailerons, P.spoilers
    lines = [line_on(w, a, u, b, u), line_on(w, c, v, d, v), line_on(w, cuts[0], n, cuts[-1], n)] + [line_on(w, q, u, q, 0.985) for q in (*joints, (b + c) / 2, d)] + [line_on(w, q, n, q, u) for q in cuts]
    left += wing_skin(w, P.ribs + w.ends(), lead=(P.lead, 1e9), trim=(P.tip_paint, B), lines=lines)
    left += [q for s, deep in P.pods for q in pod(w, s, 0.45, 1.14, P.pod, deep)]
    a, b, u = P.tail_line
    left += wing_skin(t, P.tail_ribs + [P.tail_paint] + t.ends(), trim=(P.tail_paint, A), lines=[line_on(t, a, u, b, u)], seed=3)
    parts, fan1 = engine(P.engines[0], P.R, P.L, w, "fan_1", P.sides, blades=P.blades)
    a, b, u, v = P.fin_line
    middle = wing_skin(f, P.fin_ribs + f.ends(), tone=LIVERY, mat=A, lead=(P.fin_ribs[-2] * 0.8, 1e9), lines=[line_on(f, a, u, b, v, top=m) for m in (True, False)], seed=4) + tail_pipe(h) + lamps(P)
    body = ll.join(f"SM_Plane{P.name}", both(left + parts) + middle)
    objs = [body, *undercarriage(P), fan1, mirror(fan1, "fan_2")]
    numbers(P, objs)
    return shaded(objs)


@K.asset("planes", "SM_PlaneTwin", views=see((38, 0.16, 1.75), (90, 0.04, 1.65), (150, 0.35, 1.75), (14, 0.10, 6.0, (0, -16, 3.6)), (62, 0.10, 4.0, (3, -8, 3.0)), (130, 0.12, 4.0, (0, 14, 6.0))), size=(1300, 700), ao=False)
def twin():
    return jet(TWIN)


@K.asset("planes", "SM_PlaneWide", views=see((38, 0.16, 1.75), (90, 0.04, 1.65), (150, 0.35, 1.75), (14, 0.10, 6.0, (0, -30, 5.2)), (62, 0.10, 4.0, (3, -15, 5.0)), (130, 0.12, 4.0, (0, 24, 8.0))), size=(1300, 700), ao=False)
def wide():
    return jet(WIDE)


@K.asset("planes", "SM_PlaneDeck", views=see((38, 0.14, 1.85), (90, 0.04, 1.7), (152, 0.32, 1.8), (10, 0.10, 6.0, (0, -34, 6.2)), (60, 0.12, 4.0, (4, -26, 6.0)), (166, 0.14, 2.6, (0, 20, 6.0))), size=(1300, 700), ao=False)
def deck():
    P = DECK
    h, w, t, f = P.hull, P.wing, P.tail, P.fin
    # ---- the body: two decks of windows, doors, and two rows of front windows like the bus
    rows = [(P.floor + 1.08, 57), (P.upper + 1.08, 59)]
    windows = [window(h, P.row(k), z, *P.pane) for i, (z, n) in enumerate(rows) for k in range(n) if k not in P.gaps[i]]
    doors = [door(h, y, P.floor, *P.door[1:], r=0.2, seg=1) for y in [P.door[0]] + [P.row(k + 0.5) for k in P.gaps[0][::2]]] + [door(h, P.row(k + 0.5), P.upper, 1.07, 1.85, r=0.2, seg=1) for k in P.gaps[1][::2]]
    visors = [visor(h, P.eye, c) for c in P.visors] + [visor(h, P.lounge, c) for c in P.lounge_panes]
    rings = [h.y(q) for q in (0.5, 1.0, 1.6, 2.3, 3.1, 4.0, 5.0, 6.2, 7.6)] + [P.row(k - 0.5) for k in (0, 6, 14, 22, 30, 38, 46, 53, 59)] + [24.4, 27, 30, 33]
    left = shell(h, rings, [18 * k for k in range(1, 10)], windows, doors, visors, [stripe(h, smile(P))], tone=CREAM)
    # ---- the wing, and what moves on it
    line = lambda w, a: (hinge_line(w, a[0], a[2], a[1], a[3]), lambda s, r0=w.row(a[0]), r1=w.row(a[1]): r0[1] + r0[3] * a[2] + (r1[1] + r1[3] * a[3] - r0[1] - r0[3] * a[2]) * (s - a[0]) / (a[1] - a[0]))
    cut, y_flap = line(w, P.flap)
    s0, s1 = P.flap[:2]
    flap, hinges = [], {}
    for k in range(3):
        a, b = s0 + (s1 - s0) * k / 3, s0 + (s1 - s0) * (k + 1) / 3
        pieces, hollow, p, d = hinged(w, "flap", a, b, cut, 2, walls=(k == 0, k == 2))
        flap += pieces
        left += hollow
        hinges.setdefault("flap", (p, d))
    for s in (4.4, s0 + (s1 - s0) / 3, s0 + (s1 - s0) * 2 / 3, 24.0):
        q = (cut(s) ** 2 - 0.40) / (1.10 - 0.40)
        left += pod(w, s, 0.40, 1.10, 0.46, 0.52, part=(0.0, q))
        flap += pod(w, s, 0.40, 1.10, 0.46, 0.52, part=(q, 1.0))
    acut, _ = line(w, P.aileron)
    aileron, hollow, *hinges["aileron"] = hinged(w, "aileron", *P.aileron[:2], acut, 3)
    left += hollow
    a, b, c = P.spoiler
    spots = [(a + (b - a) * k / 5, a + (b - a) * (k + 1) / 5) for k in range(5)]
    front, rear = lambda s: y_flap(s) - c, lambda s: y_flap(s) - 0.13
    spoiler = [panel(w, p, q, front, rear) for p, q in spots]
    e = [w.frame(s, w.back(s, front(s)))[0] for s in (a, b)]
    hinges["spoiler"] = (e[0], (e[1] - e[0]).normalized())
    wells = [([(s, w.back(s, y(s) + m)) for s, y, m in ((p + 0.12, front, 0.1), (q - 0.12, front, 0.1), (q - 0.12, rear, -0.1), (p + 0.12, rear, -0.1))], K.dim(WING, 0.45), None) for p, q in spots]
    left += wing_skin(w, P.ribs + w.ends(), lead=(P.lead, 1e9), trim=(P.tip_paint, B), regions=wells, cuts=[(s0, s1, cut), (*P.aileron[:2], acut)])
    # ---- the tail
    ecut, _ = line(t, P.elevator)
    elevator, hollow, *hinges["elevator"] = hinged(t, "elevator", *P.elevator[:2], ecut, 3)
    left += hollow + wing_skin(t, P.tail_ribs + [P.tail_paint] + t.ends(), trim=(P.tail_paint, A), cuts=[(*P.elevator[:2], ecut)], seed=3)
    rcut, _ = line(f, P.rudder)
    rudder, hollow, *hinges["rudder"] = hinged(f, "rudder", *P.rudder[:2], rcut, 3, tone=LIVERY, mat=A)
    middle = hollow + wing_skin(f, P.fin_ribs + f.ends(), tone=LIVERY, mat=A, lead=(3.4, 1e9), regions=badge(f), cuts=[(*P.rudder[:2], rcut)], seed=4) + tail_pipe(h) + lamps(P)
    # ---- engines
    fans = []
    for k, at in enumerate(P.engines):
        parts, q = engine(at, P.R, P.L, w, f"fan_{k + 1}", P.sides, blades=P.blades)
        left += parts
        fans.append(q)
    body = ll.join("SM_PlaneDeck", both(left) + middle)
    # ---- the parts that move
    P.hinge.update(hinges)
    parts = {n: K.pivot(ll.join(n + "_l", pieces), hinges[n][0], n + "_l") for n, pieces in (("flap", flap), ("spoiler", spoiler), ("aileron", aileron), ("elevator", elevator))}
    pairs = [q for n, o in parts.items() for q in (o, mirror(o, n + "_r"))]
    objs = [body, *undercarriage(P), *fans, mirror(fans[1], "fan_3"), mirror(fans[0], "fan_4"), *pairs, K.pivot(ll.join("rudder", rudder), hinges["rudder"][0], "rudder")]
    numbers(P, objs)
    return shaded(objs, hide=[q for q in pairs if q.name.startswith("spoiler")])


# ---------------------------------------------------------------- the same planes from further away

def rows_of(P):
    """The rows of cabin windows as (height, from y, to y), one for each deck, and how much of a row is glass."""
    if P.name == "Deck":
        return [(P.floor + 1.08, P.row(-0.5), P.row(56.5)), (P.upper + 1.08, P.row(-0.5), P.row(58.5))], P.pane[0] / 0.84 * 0.85
    z, ys = P.windows[0]
    return [(z, ys[0] - 0.4, ys[-1] + 0.4)], P.pane[0] / (ys[1] - ys[0]) * 0.85


def simple(P):
    """For the middle distance: the same outline and paint with a tenth of the triangles. Windows are strips, and all the wheels are one part."""
    h, w, t, f, deck = P.hull, P.wing, P.tail, P.fin, P.name == "Deck"
    runs, glass = rows_of(P)
    strips = [([h.side(a, z - P.pane[1] / 2), h.side(b, z - P.pane[1] / 2), h.side(b, z + P.pane[1] / 2), h.side(a, z + P.pane[1] / 2)], ll.mix(P.tone, "glass", glass), None) for z, a, b in runs]
    plain = lambda eye, panes: [visor(h, eye, c, r=0, step=60) for c in panes]
    visors = plain(P.eye, P.visors) + (plain(P.lounge, P.lounge_panes) if deck else [])
    bands = [stripe(h, smile(P, 20, 1) if deck else along(h, P.bands[0], 1), 0.08)]
    L = h.y1 - h.y0
    rings = [h.y0 + L * q for q in (0.0016, 0.010, 0.030, 0.062, 0.115, 0.30, 0.62, 0.74, 0.84, 0.92)]
    left = shell(h, rings, [36, 72, 108, 144] if deck else [30, 60, 90, 120, 150], visors=visors, stripes=bands, regions=strips, tone=P.tone, flat=True)
    left += wing_skin(w, [P.lead, P.ribs[5], P.tip_paint, (P.tip_paint + w.long) / 2] + w.ends((0.5, 0.12)), vs=(-0.5, -0.155, 0.0, 0.145, 0.5), lead=(P.lead, 1e9), trim=(P.tip_paint, B))
    left += wing_skin(t, [P.tail_paint] + t.ends((0.4, 0.1)), vs=(-0.5, 0.0, 0.5), lead=(1e9, 1e9), trim=(P.tail_paint, A))
    warm = ll.mix("steel", "timber", 0.35)
    for x, y, z in P.engines:
        R, l = P.R, P.L
        left.append(spin("cowl", [(-1.40 * l, 0, warm, "LL_Metal"), (-l, 0.52 * R, "3A3D42", "LL_Paint"), (-l, 0.80 * R, LIVERY, A), (-0.42 * l, R, LIVERY, A), (-0.10 * l, 0.965 * R, METAL, "LL_Metal"), (0, 0.86 * R, "6A747D", "LL_Gloss"), (-0.12 * l, 0.12 * R, "3B424B", "LL_Gloss"), (0, 0)], (x, y, z), sides=8 if deck else 9, crease=50))
        s = w.where(x)
        r = w.row(s)
        foot, up = z + 0.80 * R, w.point(s, -0.45).z - (z + 0.80 * R) + 0.1
        fin = Wing((x, y + 0.33 * l, foot), up, ((0, 90),), ((0, math.degrees(math.atan2(r[1] - y - 0.33 * l, up))),), ((0, y + 1.1 * l), (up, r[1] + 0.52 * r[3])), ((0, 0.10),), camber=0, tip=0, steps=20)
        left.append(grid("pylon", fin, [0, up], [-1, -0.4, 0, 0.4, 1], lambda s, v: (WING, "LL_Gloss")))
    middle = wing_skin(f, [P.fin_ribs[2], P.fin_ribs[4]] + f.ends((1.0, 0.4, 0.1)), vs=(-0.5, 0.0, 0.5), tone=LIVERY, mat=A, lead=(1e9, 1e9), regions=badge(f, 8) if deck else ())
    end = [h.point(h.end, h.up * k / 3) for k in range(4)]
    middle.append(lid("pipe", end + [Vector((-p.x, p.y, p.z)) for p in end[2:0:-1]], PIT, "LL_Paint", (0, 1, 0)))
    body = ll.join(f"SM_Plane{P.name}_1", both(left) + middle)
    wheels = []
    for name, q in P.legs.items():
        for m in (1,) if name == "gear_n" else (1, -1):
            x, y, z = q.foot
            wheels.append(rod((m * q.hinge[0], q.hinge[1], q.hinge[2]), (m * x, y, z), q.thick, STRUT, "LL_Gloss", 4, caps=False))
            for d in (-q.axle, q.axle) if q.axle else (0,):
                pair = [(m * x, 2 * q.across + q.w)] if deck and name != "gear_n" else [(m * x + k * q.across, q.w) for k in (1, -1)]
                for c, wide in pair:
                    wheels.append(spin("wheel", [(-0.5 * wide, 0, ll.mix(CREAM, RUBBER, 0.45), "LL_Paint"), (-0.5 * wide, q.r, RUBBER, "LL_Paint"), (0.5 * wide, q.r, ll.mix(CREAM, RUBBER, 0.45), "LL_Paint"), (0.5 * wide, 0)], (c, y + d, z), "x", 7 if deck else 8))
    gear = ll.join("gear", wheels)
    return shaded([body, gear], floor=0.55)


def far(P):
    """For the far distance: a few flat pieces that still read as the same plane from 2 km away."""
    h, w, t, f, deck = P.hull, P.wing, P.tail, P.fin, P.name == "Deck"
    L, path, grow = h.y1 - h.y0, smile(P, 20, 2) if deck else along(h, P.bands[0], 2), 1.06

    def rows(s):                                   # the stripe is a row of its own, and follows its real line
        v, half = (float(np.interp(s, [q[0] for q in path], [q[k] for q in path])) for k in (1, 2))
        half = half * 1.25 if path[0][0] < s < path[-1][0] else 0.0
        a, b = min(max(v - half, 0.12 * h.up), h.up), min(v + half, h.up)
        return [0, min(0.33 * h.up, a * 0.6), a, b, h.up] if b > 0.3 * h.up else [0, a, b, 0.6 * h.up, h.up]
    paint = lambda s, k: (LIVERY, B) if k == (2 if rows(s)[3] < 0.59 * h.up or rows(s)[3] > 0.61 * h.up else 1) else ((P.tone if k > 1 else K.dim(P.tone, 0.92)), "LL_Gloss")
    left = [grid("body", h, [0.0] + [h.s(h.y0 + L * q) for q in (0.014, 0.055, 0.125, 0.60, 0.80, 0.915)] + [h.end], rows, paint, grow)]
    for eye, low, high in ((P.eye, -11, 12), (P.lounge, -9, 5)) if deck else ((P.eye, -9, 11),):      # the front windows
        at = [h.at(*h.seen(eye, turn, rise), -0.075 * h.r) for turn in (0, 44, 92) for rise in (low, high)]
        left.append(ll.mesh("visor", at, [(0, 2, 3, 1), (2, 4, 5, 3)], K.dim("glass", 0.8), "LL_Glass", smooth=True))
    trim = lambda s, v: (LIVERY, B) if s > P.tip_paint else (WING if v > 0 else K.dim(WING, 0.92), "LL_Gloss")
    left.append(grid("wing", w, [P.lead, P.ribs[5], P.tip_paint, w.long - w.tip * 0.3], [-1, 0, 0.45, 1], trim, flat=True))
    left.append(grid("tail", t, [0.5, P.tail_paint, t.long - t.tip * 0.3], [-1, 0, 1], lambda s, v: (LIVERY, A) if s > P.tail_paint else (WING, "LL_Gloss"), flat=True))
    for x, y, z in P.engines:
        left.append(spin("cowl", [(-1.25 * P.L, 0, "4A4D52", "LL_Paint"), (-P.L, 0.82 * P.R, LIVERY, A), (-0.12 * P.L, 1.03 * P.R, "565F68", "LL_Gloss"), (-0.12 * P.L, 0)], (x, y, z), sides=5 if deck else 7, crease=30))
    fin = grid("fin", f, [0, P.fin_ribs[3], f.long - f.tip * 0.45, f.long], [-1, 0, 1], lambda s, v: (LIVERY, A), flat=True)
    return shaded([ll.join(f"SM_Plane{P.name}_2", both(left) + [fin])], floor=0.8)


for _P in (TWIN, WIDE, DECK):
    K.asset("planes", f"SM_Plane{_P.name}_1", views=see((38, 0.16, 1.75), (150, 0.35, 1.75)), size=(1300, 700), ao=False)(lambda P=_P: simple(P))
    K.asset("planes", f"SM_Plane{_P.name}_2", views=see((38, 0.16, 1.75), (150, 0.35, 1.75)), size=(1300, 700), ao=False)(lambda P=_P: far(P))


# ---------------------------------------------------------------- inside our own plane

SEAT_GREEN, SHELL, LINING = ll.mix("loop_green", "teal", 0.22), ll.mix(CREAM, "sun", 0.06), ll.mix(CREAM, "white", 0.25)
GLOW = ll.mix("sun", "white", 0.70)


def rail(name, line, ys, crease=40, seams=()):
    """An open outline of (x, z, colour, material) points pushed along the plane through the places ys. Going up the left wall it faces the cabin. seams: places where a thin dark line crosses the pieces that have a fifth value."""
    ys = sorted([*ys, *(y + d for y in seams for d in (-0.009, 0.009))])
    seg = []
    for (x0, z0, *_), (x1, z1, *_) in zip(line, line[1:]):
        d = math.hypot(x1 - x0, z1 - z0)
        seg.append((-(z1 - z0) / d, (x1 - x0) / d))
    verts, nrm, faces, paint, n = [], [], [], [], len(ys)

    def row(i, q):
        verts.extend(Vector((line[i][0], y, line[i][1])) for y in ys)
        nrm.extend([Vector((q[0], 0, q[1])).normalized()] * n)
        return len(verts) - n
    before = row(0, seg[0])
    for i in range(1, len(line)):
        a, b = seg[i - 1], seg[i] if i < len(seg) else None
        same = b and a[0] * b[0] + a[1] * b[1] > math.cos(math.radians(crease))
        k = row(i, (a[0] + b[0], a[1] + b[1]) if same else a)
        color, mat, *cut = line[i - 1][2:]
        for j in range(n - 1):
            faces.append((before + j, k + j, k + j + 1, before + j + 1))
            paint.append((K.dim(color, 0.55) if cut and ys[j + 1] - ys[j] < 0.02 else color, mat))
        before = k if same or not b else row(i, b)
    return S.finish(name, verts, faces, nrm, paint)


def board(at, right, up):
    """A drawing board at a place: x runs to the right and y up, as seen by whoever it faces."""
    r, u = Vector(right).normalized(), Vector(up).normalized()
    return Matrix.Translation(at) @ Matrix((r, u, r.cross(u))).transposed().to_4x4()


def boxes(name, items, m=Matrix()):
    """Many small blocks on a board in one go: [(middle of the foot, (wide, long, high), colour, material)]. They have no underside."""
    verts, nrm, faces, look, turn = [], [], [], [], m.to_3x3()
    for (x, y, z), (w, l, h), color, mat in items:
        a, b = w / 2, l / 2
        for n, quad in (((0, 0, 1), ((-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h))), ((0, -1, 0), ((-a, -b, 0), (a, -b, 0), (a, -b, h), (-a, -b, h))), ((0, 1, 0), ((a, b, 0), (-a, b, 0), (-a, b, h), (a, b, h))),
                        ((1, 0, 0), ((a, -b, 0), (a, b, 0), (a, b, h), (a, -b, h))), ((-1, 0, 0), ((-a, b, 0), (-a, -b, 0), (-a, -b, h), (-a, b, h)))):
            k = len(verts)
            verts += [m @ Vector((x + p, y + q, z + r)) for p, q, r in quad]
            nrm += [turn @ Vector(n)] * 4
            faces.append((k, k + 1, k + 2, k + 3))
            look.append((color, mat))
    return S.finish(name, verts, faces, nrm, look)


def sticker(name, outline, m, color, mat="LL_Gloss", high=0.002):
    """A flat shape on a board."""
    return lid(name, [m @ Vector((x, y, high)) for x, y in outline], color, mat, m.to_3x3() @ Vector((0, 0, 1)))


def knob(m, x, y, r, h, color, mat="LL_Gloss", sides=9):
    o = K.lathe("knob", [(r, 0), (r * 0.90, h), (0, h)], (x, y, 0), color, mat, sides=sides)
    o.data.transform(m)
    return o


def opening(hull, loop, deep, rings, color, wall):
    """The rounded surround of a window in a lining that is deep inside the skin, seen from inside. Returns it and the hole to leave in the lining."""
    return hull.edge("surround", loop, rings, color, "LL_Gloss"), K.offset_loop(loop, wall)


def leaks(name, objs, eyes, hull, openings, n=5000, slack=0.005):
    """Looks in n directions from each eye, seeing only the fronts of things as the game does, and says so if there is a way out other than a window. slack: how far past a window's edge a low line of sight may come out."""
    tree, bad, out = K.tree_of(objs), [], 0
    for eye in eyes:
        for d in K.sky_dirs(n):
            p, hit = Vector(eye), None
            for _ in range(60):
                hit, facing, _, _ = tree.ray_cast(p, d)
                if hit is None or facing.dot(d) < 0:
                    break
                p = hit + d * 1e-4
            if hit is None:
                out += 1
                if not any(K.inside(hull.leaves(eye, d), K.offset_loop(q, slack)) for q in openings):
                    bad.append((tuple(round(q, 2) for q in eye), round(math.degrees(math.atan2(d.x, -d.y))), round(math.degrees(math.asin(d.z)))))
    print(f"NOTE {name}: {out} of {n * len(eyes)} lines of sight go out, {len(bad)} of them not through a window {bad[:6]}")


def sheer(m, wide, tall, color, folds=8, deep=0.028):
    """A pleated curtain hanging on a board, from its foot up."""
    n = folds * 2 + 1
    xs, zs = [wide * (i / (n - 1) - 0.5) for i in range(n)], [0.05 + deep * (1 if i % 2 else -1) for i in range(n)]
    slope = [(zs[min(i + 1, n - 1)] - zs[max(i - 1, 0)]) / (xs[min(i + 1, n - 1)] - xs[max(i - 1, 0)]) + (0.55 if i % 4 < 2 else -0.55) for i in range(n)]
    turn = m.to_3x3()
    verts = [m @ Vector((x, y, z)) for y in (0.02, tall) for x, z in zip(xs, zs)]
    nrm = [(turn @ Vector((-q, 0, 1))).normalized() for q in slope] * 2
    return S.finish("curtain", verts, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], nrm, [(color if i % 2 else K.dim(color, 0.86), "LL_Cloth") for i in range(n - 1)])


# ---------------------------------------------------------------- the cabin

ROWS, ACROSS, BACK = range(10, 16), dict(window=2.50, middle=1.97, aisle=1.44), 0.40      # the window beside each row (see DECK.row), where the seats are, and how far behind the window your hips are
SIT = 0.45                                         # the top of a cushion, above the floor


def chair(cloth, kind, tone="24555A"):
    """A seat facing -Y, with the hips of whoever sits in it at (0, 0). kind: near has its tray, pocket and screen in full, mid is simpler, far is for the other side of the cabin."""
    q = [K.slab("cushion", (0.48, 0.51, 0.16), (0, -0.10, SIT - 0.16), SEAT_GREEN, "LL_Cloth", r=0.055)]
    if kind == "near":
        pad = [(0.125, 0.40), (0.118, 0.52), (0.112, 0.66), (0.128, 0.82), (0.150, 0.98), (0.172, 1.09), (0.212, 1.11), (0.222, 1.04), (0.200, 0.80), (0.185, 0.60), (0.180, 0.40)]
        back = [(0.183, 0.33), (0.190, 0.60), (0.205, 0.80), (0.226, 1.03), (0.236, 1.12), (0.262, 1.125), (0.278, 1.08), (0.262, 0.86), (0.245, 0.62), (0.235, 0.33)]
        q += [K.profile_x("pad", pad, -0.225, 0.225, SEAT_GREEN, "LL_Cloth", r=0.035, angle=50), K.profile_x("back", back, -0.245, 0.245, SHELL, "LL_Gloss", r=0.022, angle=50),
              K.slab("head", (0.36, 0.085, 0.22), (0, 0.150, 0.985), SEAT_GREEN, "LL_Cloth", r=0.042, rot=(-7, 0, 0), seg=2), K.slab("cover", (0.29, 0.034, 0.19), (0, 0.098, 1.005), cloth, "LL_Cloth", r=0.016, rot=(-7, 0, 0), seg=2),
              K.slab("bezel", (0.30, 0.018, 0.205), (0, 0.268, 0.855), FRAME, "LL_Gloss", r=0.006, rot=(-4, 0, 0)), K.slab("tray", (0.42, 0.024, 0.225), (0, 0.262, 0.605), ll.mix(CREAM, "white", 0.4), "LL_Gloss", r=0.010, rot=(-4, 0, 0)),
              K.slab("pocket", (0.41, 0.034, 0.24), (0, 0.247, 0.345), K.dim(SEAT_GREEN, 0.72), "LL_Cloth", r=0.014), K.slab("card", (0.16, 0.006, 0.25), (-0.08, 0.250, 0.405), "loop_yellow", r=0), K.slab("card", (0.14, 0.006, 0.22), (0.09, 0.252, 0.405), "coral", r=0)]
        latch = board((0, 0.2865, 0.812), (-1, 0, 0), (0, 0.07, 1))
        q.append(boxes("latch", [((0, 0, 0), (0.055, 0.020, 0.008), "coral", "LL_Gloss")], latch))
    else:
        q.append(K.slab("pad", (0.46, 0.10, 0.74), (0, 0.175, 0.37), SEAT_GREEN, "LL_Cloth", r=0.040, rot=(-5, 0, 0), taper=(0.95, 0.9)))
        q.append(K.slab("cover", (0.29, 0.10, 0.20), (0, 0.170, 0.985), cloth, "LL_Cloth", r=0.032 if kind == "mid" else 0, rot=(-6, 0, 0)))
        if kind == "mid":
            q.append(K.slab("back", (0.48, 0.032, 0.72), (0, 0.232, 0.36), SHELL, "LL_Gloss", r=0, rot=(-5, 0, 0)))
            m = board((0, 0.250, 0.36), (-1, 0, 0), (0, 0.0875, 1))
            q.append(boxes("rear", [((0, 0.585, 0), (0.30, 0.20, 0.012), FRAME, "LL_Gloss"), ((0, 0.585, 0.0121), (0.25, 0.155, 0.001), tone, "LL_Emit"), ((0, 0.335, 0), (0.42, 0.22, 0.016), ll.mix(CREAM, "white", 0.4), "LL_Gloss"), ((0, 0.11, 0), (0.40, 0.20, 0.022), K.dim(SEAT_GREEN, 0.72), "LL_Cloth")], m))
    if kind != "far":
        q += [arm(-0.265, kind == "near")]
    return ll.join("chair", q)


def arm(x, soft=True):
    return ll.join("arm", [K.slab("arm", (0.056, 0.42, 0.046), (x, -0.05, 0.622), SHELL, "LL_Gloss", r=0.018 if soft else 0), K.slab("post", (0.030, 0.07, 0.33), (x, 0.10, 0.30), K.dim(SHELL, 0.8), "LL_Gloss", r=0)])


def above(loop, v):
    """The part of an outline that is higher than v."""
    out = []
    for (a, b), (c, d) in zip(loop, loop[1:] + loop[:1]):
        out += [(a, b)] if b >= v else []
        out += [(a + (c - a) * (v - b) / (d - b), v)] if (b >= v) != (d >= v) else []
    return out


@K.asset("planes", "SM_PlaneCabin", views=[], ao=False)
def cabin():
    """Six rows of our own plane's upper deck, just ahead of the wing: where Linh and Bima sit. The windows are real holes, in the same places as the ones outside."""
    P, h, z, D = DECK, DECK.hull, DECK.upper, 0.11
    y0, y1 = P.row(ROWS[0]) - 0.82, P.row(ROWS[-1]) + 1.20
    hips = {k: P.row(k) + BACK for k in ROWS}
    seams = [P.row(k) + 0.42 for k in ROWS] + [P.row(ROWS[0]) - 0.42]
    # ---- walls with deep round windows, and blinds
    loops = [window(h, P.row(k), z + 1.08, *P.pane, seg=3) for k in ROWS]
    low, high = h.v_at(0, z + 0.48), h.v_at(0, z + 1.74)
    outline = [(h.s(y0), low), (h.s(y1), low), (h.s(y1), high), (h.s(y0), high)]
    lines = [([(h.s(y) - 0.006, low), (h.s(y) + 0.006, low), (h.s(y) + 0.006, high), (h.s(y) - 0.006, high)], K.dim(LINING, 0.72)) for y in seams]
    rings = [(0.0, 0.0, 92), (0.012, 0.045, 112), (0.042, D - 0.014, 140), (0.072, D + 0.012, 165), (0.104, D + 0.005, 180)]

    def wall(shut, loops, rings):
        parts, holes = [], []
        for loop, share in zip(loops, shut):
            o, hole = opening(h, loop, D, rings, ll.mix("cream", "timber", 0.16), 0.078)
            parts.append(o)
            holes.append(hole)
            if share:
                v0, v1 = min(q[1] for q in loop), max(q[1] for q in loop)
                v, s = v1 - (v1 - v0) * share, sum(q[0] for q in loop) / len(loop)
                parts += [h.sheet("blind", above(K.offset_loop(loop, 0.036), v), depth=0.072, color=ll.mix(CREAM, "white", 0.2), mat="LL_Gloss", flip=True), h.sheet("lip", [(s - 0.205, v - 0.012), (s + 0.205, v - 0.012), (s + 0.205, v + 0.024), (s - 0.205, v + 0.024)], depth=0.086, color=K.dim(CREAM, 0.80), mat="LL_Gloss", flip=True)]
        return parts + [h.sheet("lining", outline, holes, lines, [h.s(y) for y in seams], [(low * 2 + high) / 3], depth=D, color=LINING, mat="LL_Gloss", flip=True)]
    # ---- the ledge under the windows, the lockers, the light behind them and the ceiling
    gloss, sage = "LL_Gloss", ll.mix("sage", "white", 0.35)
    ledge = [(2.82, z - 0.02, sage, gloss, 1), (2.82, z + 0.47, sage, gloss, 1), (2.85, z + 0.53, sage, gloss, 1), (2.92, z + 0.555, ll.mix(sage, "white", 0.25), gloss, 1), (3.12, z + 0.56)]
    top = [(2.56, z + 1.62, LINING, gloss), (1.66, z + 1.62, CREAM, gloss, 1), (1.55, z + 1.66, CREAM, gloss, 1), (1.495, z + 1.75, CREAM, gloss, 1), (1.49, z + 1.90, CREAM, gloss, 1), (1.53, z + 2.03, CREAM, gloss, 1), (1.60, z + 2.13, K.dim(LINING, 0.8), gloss),
           (1.585, z + 2.155, GLOW, "LL_Emit"), (1.44, z + 2.225, LINING, gloss), (1.30, z + 2.255, "white", gloss), (0.90, z + 2.31, "white", gloss), (0.45, z + 2.34, "white", gloss), (0.0, z + 2.35)]
    run = [y0 - 0.03, *[P.row(k) for k in ROWS], y1 + 0.03]

    def shell_(shut, loops, rings):
        latches = board((1.4905, 0, z + 1.80), (0, -1, 0), (0, 0, 1))
        return wall(shut, loops, rings) + [rail("ledge", ledge, run, seams=seams), rail("top", top, run, seams=seams), boxes("latch", [((-y, 0, 0), (0.15, 0.030, 0.012), K.dim(CREAM, 0.62), gloss) for y in run[1:-1]], latches)]
    left, right = shell_((0.52, 0.14, 0.0, 0.30, 0.0, 0.60), loops, rings), [mirror(o) for o in shell_((0.0, 0.55, 0.0, 0.34, 0.0, 0.5), [window(h, P.row(k), z + 1.08, *P.pane, seg=2) for k in ROWS], rings[::2])]
    # ---- reading lights and call buttons over each row
    for k in ROWS:
        for side in (1, -1):
            m = board((side * 1.97, hips[k] - 0.16, z + 1.619), (-1, 0, 0), (0, 1, 0))
            row = [((x, 0.03, 0.006), (0.055, 0.055, 0.012), GLOW, "LL_Emit") for x in (-0.53, 0, 0.53)]
            if side > 0:
                row += [((0, 0, 0), (1.32, 0.24, 0.006), "white", gloss), *[((x + 0.10, 0.03, 0.006), (0.030, 0.030, 0.008), "teal", "LL_Emit") for x in (-0.53, 0, 0.53)], ((-0.26, 0.03, 0.006), (0.15, 0.045, 0.006), "orange", "LL_Emit")]
            left.append(boxes("lights", row, m))
    # ---- the floor, with little diamonds down the aisles
    xs, carpet = [-3.35, -1.17, -0.58, 0.58, 1.17, 3.35], ll.mix("loop_green", "navy", 0.45)
    verts = [Vector((x, y, z)) for y in run for x in xs]
    left.append(S.finish("floor", verts, [(j * 6 + i, j * 6 + i + 1, j * 6 + i + 7, j * 6 + i + 6) for j in range(len(run) - 1) for i in range(5)], [Vector((0, 0, 1))] * len(verts), [(ll.mix(carpet, "teal", 0.30) if i in (1, 3) else carpet, "LL_Cloth") for _ in range(len(run) - 1) for i in range(5)]))
    dots = [(side * 0.875 + (0.13 if (j + i) % 2 else -0.13), y0 + 0.16 + 0.19 * j) for side in (1, -1) for i in (0,) for j in range(int((y1 - y0) / 0.19))]
    left.append(ll.mesh("diamonds", [(x + a, y + b, z + 0.003) for x, y in dots for a, b in ((-0.035, 0), (0, -0.055), (0.035, 0), (0, 0.055))], [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(len(dots))], ll.mix("loop_yellow", carpet, 0.35), "LL_Cloth"))
    # ---- the two ends: a wall, a curtain in each aisle, and a picture of our loop at the front
    side = [h.at(h.s(0), h.v_at(0, z - 0.05) + (h.up - h.v_at(0, z - 0.05)) * k / 9, 0.03) for k in range(10)]
    for y, way in ((y0, 1), (y1, -1)):
        m = board((0, y, z), (-way, 0, 0), (0, 0, 1))
        left.append(lid("end", [(p.x, y, p.z) for p in side] + [(-p.x, y, p.z) for p in side[::-1]], LINING, gloss, (0, way, 0)))
        left.append(sticker("dado", [(-3.15, 0), (3.15, 0), (2.9, 0.92), (-2.9, 0.92)], m, sage, high=0.006))
        left.append(sticker("trim", [(-2.9, 0.92), (2.9, 0.92), (2.88, 0.955), (-2.88, 0.955)], m, "loop_yellow", high=0.008))
        for x in (-0.875, 0.875):
            q = m @ Matrix.Translation((x, 0, 0))
            left += [sheer(q, 0.66, 2.02, "loop_green"), boxes("pole", [((0, 2.05, 0), (0.74, 0.07, 0.11), K.dim(CREAM, 0.9), gloss)], q)]
    left.append(K.ribbon("loop", K.circle(0.27, 26), 0.085, (0, y0 + 0.010, z + 1.52), "loop_yellow", (90, 0, 180), closed=True, mat=gloss))
    # ---- the seats
    cloths, tones = ("coral", "loop_yellow"), ("24555A", "28486B", "3A5A4A")
    kinds = {(c, kind): chair(c, kind, tones[i]) for c in cloths for i, kind in enumerate(("near", "mid", "far"))}
    for i, k in enumerate(ROWS):
        c, kind = cloths[(i + 1) % 2], "near" if i in (1, 2) else "mid"
        for x in ACROSS.values():
            left += [ll.copy(kinds[c, kind], (x, hips[k], z)), ll.copy(kinds[c, "far"], (-x, hips[k], z))]
        left += [ll.copy(kinds[c, "mid"], (x, hips[k], z)) for x in (0.27, -0.27)]
        left += [K.place(arm(x, kind == "near" and x > 2), (0, hips[k], z)) for x in (2.765, 0.535)]
        left += [K.slab("leg", (0.05, 0.40, 0.29), (x, hips[k] - 0.02, z), "steel", gloss, r=0) for x in (2.235, 1.705, 0.0, -1.705, -2.235)]
    for o in kinds.values():
        bpy.data.objects.remove(o, do_unlink=True)
    hero = ROWS[2]
    left += [K.slab("bag", (0.31, 0.25, 0.25), (2.48, hips[hero - 1] + 0.05, z), "coral", "LL_Cloth", r=0.07), K.slab("book", (0.13, 0.19, 0.016), (2.97, hips[hero] - 0.42, z + 0.558), "loop_yellow", "LL_Paint", r=0, rot=(0, 0, 12)), K.lathe("cup", [(0.026, 0), (0.034, 0.085), (0.030, 0.085), (0.029, 0.070), (0, 0.070)], (2.96, hips[hero] - 0.14, z + 0.558), "white", "LL_Paint", sides=10, colors=["white", "white", "white", "5A3522"])]
    # ---- the screen that you can draw on: on the back of the seat in front of Bima
    front = Vector((ACROSS["middle"], hips[hero - 1] + 0.2862, z + 0.9566))
    screen = K.screen("screen_1", 0.25, 0.156, front, (-4, 0, 180))
    body = ll.join("SM_PlaneCabin", left + right)
    eye = Vector((1.35, hips[hero] - 0.36, z + 1.20))
    sill = Vector((ACROSS["window"] + 0.04, hips[hero] - 0.07, z + SIT + 0.70))
    lean = Vector((ACROSS["window"] + 0.13, hips[hero] - 0.43, z + SIT + 0.70))      # leaning towards the window to look back
    seat = lambda k, x, **more: dict(row=k - ROWS[0] + 1, seat=x, at=game((ACROSS[x], hips[k], z + SIT)), turn=0, **more)
    note(cabin=dict(floor=z, seats=[seat(hero, "window", who="linh"), seat(hero, "middle", who="bima"), seat(hero, "aisle")] + [seat(k, x) for k in (hero - 1, hero + 1) for x in ACROSS],
                    eye=game(eye), look=[96, -3], direction=game(towards(96, -3)), window_eye=game(sill), wing_look=[133, -13], lean_eye=game(lean), lean_look=[121, -13], screens=dict(screen_1=dict(at=game(front), wide=0.25, tall=0.156)),
                    lamps=[[*game((x, y, z + 1.95)), 4.0, 0.7] for x, y in ((0.9, hips[hero] - 0.9), (0.9, hips[hero] + 1.5), (-0.9, hips[hero]))], tris=ll.tris(body) + 2,
                    note="look, wing_look (from window_eye) and lean_look (from lean_eye, the best view of the wing) are [turn to the left of straight ahead, up], in degrees; direction is the same as look, as a line. The first two seats are Linh's and Bima's. at is the top of the cushion under their hips; turn 0 faces the nose."))
    leaks("cabin", [body], [eye, sill, lean, Vector((0.875, hips[hero] + 1.0, z + 1.6)), Vector((-0.875, hips[hero] - 1.0, z + 1.2))], h, loops)
    return shaded([body, screen], distance=0.42, floor=0.40)


# ---------------------------------------------------------------- the cockpit

def pilot_seat():
    """A cockpit chair with a fleece cover, facing -Y, hips at (0, 0) and its cushion 0.47 m up."""
    fleece, dark = ll.mix(CREAM, "white", 0.3), "2F3B3A"
    pad = [(0.130, 0.42), (0.120, 0.56), (0.116, 0.72), (0.134, 0.90), (0.160, 1.04), (0.205, 1.07), (0.215, 0.96), (0.190, 0.70), (0.185, 0.42)]
    q = [K.slab("cushion", (0.50, 0.52, 0.15), (0, -0.10, 0.32), fleece, "LL_Cloth", r=0.060, seg=3), K.profile_x("pad", pad, -0.235, 0.235, fleece, "LL_Cloth", r=0.035, angle=50), K.slab("back", (0.52, 0.07, 0.72), (0, 0.225, 0.36), SEAT_GREEN, "LL_Gloss", r=0.03, rot=(-5, 0, 0)),
         K.slab("head", (0.29, 0.085, 0.19), (0, 0.185, 1.10), "coral", "LL_Cloth", r=0.040, rot=(-6, 0, 0), seg=3), K.slab("neck", (0.10, 0.03, 0.12), (0, 0.232, 1.02), "steel", "LL_Metal", r=0), K.slab("pan", (0.52, 0.54, 0.06), (0, -0.08, 0.27), SEAT_GREEN, "LL_Gloss", r=0.02),
         K.lathe("base", [(0.21, 0), (0.19, 0.03), (0.09, 0.06), (0.09, 0.28)], color=dark, mat="LL_Gloss", sides=12)]
    return ll.join("seat", q + [K.slab("arm", (0.06, 0.34, 0.05), (m * 0.30, -0.02, 0.64), dark, "LL_Cloth", r=0.02) for m in (1, -1)])


def side_stick(at):
    x, y, z = at
    return [K.lathe("boot", [(0.062, 0), (0.058, 0.014), (0.030, 0.042), (0.017, 0.050)], at, "2F3B3A", "LL_Cloth", sides=12), ll.tube("stick", [(x, y, z + 0.04), (x, y - 0.006, z + 0.09)], 0.013, "charcoal", "LL_Gloss", sides=7, caps=False),
            K.slab("grip", (0.040, 0.050, 0.115), (x, y - 0.010, z + 0.085), "charcoal", "LL_Gloss", r=0.017, rot=(8, 0, 0), seg=2), K.slab("button", (0.016, 0.016, 0.012), (x, y - 0.024, z + 0.194), "coral", "LL_Emit", r=0.004)]


def spider_plant(at, r=0.050, seed=4):
    """A coral pot with a clip, and long arching leaves with a pale stripe."""
    rng, x, y, z = random.Random(seed), *at
    vs, fs, cols, sway = [], [], [], []
    for k in range(15):
        a = k * 2.399 + rng.uniform(-0.2, 0.2)
        K.blade(vs, fs, cols, sway, (x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), z + 0.078), a, rng.uniform(0.13, 0.21), 0.017, math.radians(rng.uniform(58, 84)), math.radians(rng.uniform(105, 160)), ("leaf", ll.mix("leaf_light", CREAM, 0.45)), segs=4, fold=0.25)
    pot = K.lathe("pot", [(r * 0.68, 0), (r * 0.94, 0.066), (r * 1.06, 0.068), (r * 1.06, 0.086), (r * 0.90, 0.086), (r * 0.88, 0.074), (0, 0.074)], at, "coral", "LL_Gloss", sides=14, colors=["coral", "coral", "coral", "coral", "coral", "bark_dark"])
    return [pot, K.leaf_object("leaves", vs, fs, cols, [0.0] * len(vs), soften=0.35), K.slab("clip", (0.034, 0.075, 0.020), (x, y + r + 0.010, z + 0.004), "charcoal", "LL_Gloss", r=0.006)]


def kopi(at):
    """A kopi cup, half full, in a ring on an arm."""
    x, y, z = at
    cup = K.lathe("cup", [(0.024, 0), (0.030, 0.006), (0.0375, 0.030), (0.0400, 0.050), (0.0415, 0.072), (0.0375, 0.072), (0.0350, 0.054), (0, 0.054)], at, "white", "LL_Gloss", sides=14, colors=["white", "white", "loop_green", "white", "white", "white", "6B4428"])
    return [cup, ll.tube("handle", [(x - 0.036, y, z + 0.058), (x - 0.060, y, z + 0.054), (x - 0.060, y, z + 0.026), (x - 0.034, y, z + 0.018)], 0.0050, "white", "LL_Gloss", sides=5, caps=False),
            K.lathe("ring", [(0.0415, 0.020), (0.047, 0.020), (0.047, 0.036), (0.0415, 0.036)], at, "charcoal", "LL_Gloss", sides=14), K.slab("holder", (0.026, 0.085, 0.014), (x, y - 0.082, z + 0.021), "charcoal", "LL_Gloss", r=0)]


@K.asset("planes", "SM_PlaneCockpit", views=[], ao=False)
def cockpit():
    """The view from the captain's seat of our own plane: a wide windscreen, three screens, levers that move, a kopi and a spider plant."""
    P, h, D = DECK, DECK.hull, 0.07
    floor, eye = 5.25, Vector((0.62, -33.4, 6.48))
    gloss, panel_, dark, soft, frame = "LL_Gloss", "7F958C", "2F3B3A", "36433F", "55655F"
    slant, up = math.radians(19.4), Vector((0, -0.3322, 0.9432))         # how far the panel leans back
    # ---- the shell: the nose from inside. Its openings are the panes of the windows outside, so the frames in here cover the ones out there
    loops = [visor(h, P.eye, c) for c in P.visors]
    ys = [-36.2 + 4.15 * k / 11 for k in range(12)]
    low = [(h.s(y), h.v_at(y, floor - 0.1)) for y in ys]
    sill = [(h.s(y), max(h.v_at(y, 5.98), h.v_at(y, floor - 0.1))) for y in ys]
    parts, holes = [], []
    for loop in loops:
        o, hole = opening(h, loop, D, [(-0.036, 0.034, 95), (-0.028, 0.052, 125), (-0.010, D + 0.014, 155), (0.016, D + 0.005, 180)], frame, -0.004)
        parts.append(o)
        holes.append(hole)
    parts.append(h.sheet("lining", low + [(low[-1][0], h.up), (low[0][0], h.up)], holes, [(low + sill[::-1], panel_)], [h.s(y) for y in (-36.0, -35.7, -35.3, -34.9, -34.4, -33.8, -33.1, -32.6)], [math.radians(a) * h.r for a in range(54, 170, 18)], depth=D, color=LINING, mat=gloss, flip=True))
    parts += [rail("console", [(1.13, floor, panel_, gloss), (1.13, floor + 0.46, panel_, gloss), (1.18, floor + 0.52, ll.mix(panel_, "white", 0.15), gloss), (3.0, floor + 0.55)], [-34.45, -33.9, -33.3, -32.7, -32.05]), *side_stick((1.27, -33.74, floor + 0.523))]
    left = ll.join("left", parts)
    out = [left, mirror(left, "right"), lid("floor", [(-3.4, -36, floor), (3.4, -36, floor), (3.4, -32, floor), (-3.4, -32, floor)], "loop_green", "LL_Cloth", (0, 0, 1)), lid("ceiling", [(-3.3, -34.7, 7.42), (3.3, -34.7, 7.42), (3.3, -32, 7.42), (-3.3, -32, 7.42)], LINING, gloss, (0, 0, -1)), lid("back", [(-3.4, -32.1, 5.1), (3.4, -32.1, 5.1), (3.4, -32.1, 7.6), (-3.4, -32.1, 7.6)], LINING, gloss, (0, -1, 0))]
    # ---- the glareshield: a padded lip, and a dark shelf that follows the nose to the foot of the windscreen
    lip = h.at(*h.side(-34.30, 6.10), 0.05).x
    out.append(K.profile_x("lip", [(-34.42, 6.03), (-34.30, 6.03), (-34.272, 6.050), (-34.262, 6.095), (-34.285, 6.132), (-34.33, 6.142), (-34.42, 6.142)], -lip, lip, dark, "LL_Cloth", r=0.01, angle=60))
    shelf, n = [(-34.34, 6.138), (-34.62, 6.09), (-35.0, 5.99), (-35.38, 5.87), (-35.74, 5.75)], 9
    verts = [Vector((h.at(*h.side(y, z), 0.05).x * (2 * i / (n - 1) - 1), y, z)) for y, z in shelf for i in range(n)]
    out.append(S.finish("shelf", verts, [(j * n + i + n, j * n + i + n + 1, j * n + i + 1, j * n + i) for j in range(len(shelf) - 1) for i in range(n - 1)], [Vector((0, -0.25, 1)).normalized()] * len(verts), [(soft, "LL_Cloth")] * ((len(shelf) - 1) * (n - 1))))
    # ---- the panel. On its board, x runs to the pilots' right and y up from its top edge
    out.append(K.profile_x("panel", [(-34.42, 6.05), (-34.24, 5.54), (-34.28, 5.48), (-34.62, 5.44), (-34.62, 6.05)], -1.42, 1.42, panel_, gloss, r=0.012, angle=30))
    m = board((0, -34.42, 6.05), (-1, 0, 0), up)
    spots, w, t = dict(pfd=-0.74, nav=-0.38, mid=0.0), 0.31, 0.235
    bezel = [((x, -0.150, 0), (w + 0.030, t + 0.030, 0.012), FRAME, gloss) for x in (*spots.values(), 0.52, 0.88)]
    # the co-pilot's two screens are only pictures: sky over land, and a green way over dark
    pictures = [((0.52, -0.150 + 0.045, 0.0121), (w, t - 0.09, 0.001), "2F6E9E", "LL_Emit"), ((0.52, -0.150 - 0.0725, 0.0121), (w, 0.09, 0.001), "7A5231", "LL_Emit"), ((0.52, -0.150, 0.0131), (0.10, 0.008, 0.001), "loop_yellow", "LL_Emit"),
                ((0.88, -0.150, 0.0121), (w, t, 0.001), "10262C", "LL_Emit"), ((0.88, -0.135, 0.0131), (0.006, 0.17, 0.001), "4FD6A8", "LL_Emit"), ((0.88, -0.225, 0.0131), (0.05, 0.008, 0.001), "coral", "LL_Emit")]
    lit = [((x + 0.036 * (i - 2), -0.335, 0), (0.026, 0.020, 0.008), c, "LL_Emit" if c != CREAM else gloss) for x in (-0.74, -0.38, 0.0, 0.52, 0.88) for i, c in enumerate((CREAM, "loop_yellow" if x < 0 else "teal", CREAM, CREAM, "coral" if x == 0 else CREAM))]
    slot = [((0.255, -0.150, 0), (0.060, 0.215, 0.006), FRAME, gloss), ((0.255, -0.030, 0), (0.050, 0.012, 0.007), "4FD6A8", "LL_Emit")]
    out.append(boxes("panel_bits", bezel + pictures + lit + slot, m))
    out += [knob(m, x, -0.405, 0.017, 0.020, CREAM) for x in (-0.80, -0.68, -0.44, -0.32, 0.46, 0.58, 0.82, 0.94)]
    face = board((0, -34.2645, 6.085), (-1, 0, 0), (0, 0.12, 1))                     # small dials along the lip
    out.append(boxes("dials", [((x, 0, 0), (0.075, 0.020, 0.003), c, "LL_Emit") for x, c in ((-0.33, "loop_yellow"), (-0.11, "teal"), (0.11, "teal"), (0.33, "loop_yellow"))], face))
    out += [knob(face, x, 0, 0.011, 0.016, CREAM, sides=8) for x in (-0.22, 0.0, 0.22)]
    screens = {}
    for name, x in spots.items():
        screens[name] = K.screen(name, w, t, m @ Vector((x, -0.150, 0.0135)), (-math.degrees(slant), 0, 180))
    # ---- between the seats
    out.append(K.profile_x("pedestal", [(-34.30, 5.58), (-34.06, 5.80), (-33.36, 5.72), (-33.10, 5.63), (-33.06, 5.25), (-34.30, 5.25)], -0.25, 0.25, panel_, gloss, r=0.025, angle=30))
    q = board((0, -33.71, 5.7602), (-1, 0, 0), (0, -0.70, 0.08))
    out.append(boxes("pedestal_bits", [((0, 0.13, 0), (0.36, 0.30, 0.004), FRAME, gloss), *[((x, -0.13, 0), (0.13, 0.07, 0.006), c, "LL_Emit") for x, c in ((-0.14, "1E5A52"), (0.14, "1E5A52"))], *[((x, y, 0), (0.030, 0.022, 0.010), CREAM if (i + j) % 3 else "loop_yellow", gloss if (i + j) % 3 else "LL_Emit") for i, x in enumerate((-0.18, -0.13, -0.08, 0.08, 0.13, 0.18)) for j, y in enumerate((-0.21, -0.26, -0.31))]], q))
    pivot, grips = Vector((0, -33.84, 5.70)), []
    for i in range(4):
        x = (i - 1.5) * 0.072
        grips += [K.slab("arm", (0.016, 0.040, 0.215), (x, pivot.y, pivot.z), "steel", "LL_Metal", r=0), K.slab("grip", (0.060, 0.046, 0.050), (x, pivot.y, pivot.z + 0.195), CREAM, gloss, r=0.016)]
    levers = K.pivot(ll.join("levers", grips), pivot, "levers")
    root = m @ Vector((0.255, -0.150, 0.008))
    wheel_ = spin("tyre", [(-0.011, 0, CREAM, gloss), (-0.011, 0.013, RUBBER, "LL_Paint"), (-0.008, 0.029, RUBBER, "LL_Paint"), (0.008, 0.029, RUBBER, "LL_Paint"), (0.011, 0.013, CREAM, gloss), (0.011, 0)], root + Vector((0, 0.120, 0)), "x", 14, 50)
    gear = K.pivot(ll.join("gearlever", [rod(root, root + Vector((0, 0.108, 0)), 0.0075, METAL, "LL_Metal", 8), wheel_]), root, "gearlever")
    # ---- overhead: rows of small buttons, some of them lit
    rng, r = random.Random(12), board((0, -33.62, 7.33), (-1, 0, 0), (0, 1, 0.12))
    out.append(K.slab("overhead", (1.12, 0.92, 0.10), (0, -33.62, 7.33), panel_, gloss, r=0.03, rot=(6.8, 0, 0)))
    out.append(boxes("switches", [((-0.45 + 0.10 * i, -0.36 + 0.09 * j, 0), (0.052, 0.034, 0.012), *(rng.choice((("loop_yellow", "LL_Emit"), ("4FD6A8", "LL_Emit"), ("orange", "LL_Emit"))) if rng.random() < 0.34 else (CREAM, gloss))) for i in range(10) for j in range(9) if j != 4], r))
    out.append(boxes("glow", [((x, 0, 0), (0.12, 1.1, 0.02), GLOW, "LL_Emit") for x in (-1.05, 1.05)], board((0, -33.0, 7.42), (-1, 0, 0), (0, 1, 0))))
    # ---- seats, and what makes it theirs
    chair_ = pilot_seat()
    out += [ll.copy(chair_, (x, -33.28, floor)) for x in (eye.x, -eye.x)]
    bpy.data.objects.remove(chair_, do_unlink=True)
    out += spider_plant((1.30, -34.36, 6.139)) + kopi((1.14, -34.155, 5.955))
    pad = board((1.62, -33.98, floor + 0.527), (-0.82, 0.57, 0), (-0.57, -0.82, 0))                    # a tablet with the way there, and a pencil
    out += [boxes("tablet", [((0, 0, 0), (0.27, 0.20, 0.010), FRAME, gloss), ((0, 0, 0.010), (0.24, 0.17, 0.001), "1E5A6A", "LL_Emit"), ((-0.02, 0.01, 0.011), (0.13, 0.007, 0.001), "loop_yellow", "LL_Emit"), ((0.045, 0.035, 0.011), (0.007, 0.055, 0.001), "loop_yellow", "LL_Emit"), ((0.045, 0.066, 0.011), (0.018, 0.018, 0.001), "coral", "LL_Emit"), ((0.19, 0.0, 0), (0.009, 0.15, 0.009), "loop_yellow", "LL_Paint")], pad)]
    wall = board((0, -32.1, floor), (1, 0, 0), (0, 0, 1))
    for g, c in ((0, K.dim(LINING, 0.55)), (0.018, ll.mix(panel_, "white", 0.35))):
        out.append(sticker("door", K.rrect(-0.42 + g, 0.02 + g, 0.42 - g, 1.96 - g, 0.12, 3), wall, c, high=0.004 + g * 0.1))
    out += [boxes("handle", [((0.30, 1.0, 0.006), (0.09, 0.03, 0.03), "steel", "LL_Metal")], wall), K.slab("extinguisher", (0.15, 0.15, 0.42), (-1.05, -32.19, floor + 0.65), "red", gloss, r=0.055), K.slab("nozzle", (0.07, 0.07, 0.07), (-1.05, -32.19, floor + 1.07), "charcoal", gloss, r=0.015)]
    hat = [K.lathe("hat", [(0.095, 0), (0.105, 0.035), (0.135, 0.075), (0.120, 0.100), (0, 0.112)], (1.0, -32.21, floor + 1.55), "navy", "LL_Cloth", sides=14, colors=["charcoal", "navy", "navy", "navy"]), K.slab("peak", (0.16, 0.075, 0.012), (1.0, -32.335, floor + 1.545), "charcoal", gloss, r=0.005, rot=(12, 0, 0)), K.slab("pin", (0.035, 0.012, 0.030), (1.0, -32.322, floor + 1.565), "loop_yellow", gloss, r=0.004)]
    art = [([(-0.17, -0.13), (0.17, -0.13), (0.17, 0.13), (-0.17, 0.13)], "white", 0.004), ([(-0.15, -0.11), (0.15, -0.11), (0.15, 0.11), (-0.15, 0.11)], "sky", 0.006), ([(-0.15, -0.11), (0.15, -0.11), (0.15, -0.055), (0.05, -0.03), (-0.15, -0.06)], "leaf_light", 0.008), (K.circle(0.030, 12, (0.10, 0.06)), "loop_yellow", 0.008), ([(-0.10, 0.0), (0.02, -0.005), (0.06, 0.02), (0.02, 0.035), (-0.08, 0.035), (-0.12, 0.07)], "coral", 0.009)]
    out += hat + [sticker("drawing", K.ccw(o), wall @ Matrix.Translation((0.62, 1.42, 0)), c, "LL_Paint", z) for o, c, z in art]          # a child's picture of a plane
    body = ll.join("SM_PlaneCockpit", out)
    note(cockpit=dict(floor=floor, eye=game(eye), look=[-1, -10], direction=game(towards(-1, -10)), levers=dict(levers={"axis": "x", "from": -30, "to": 28}, gearlever={"axis": "x", "from": 27, "to": -27}),
                      screens={k: dict(at=game(o.location), wide=w, tall=t) for k, o in screens.items()}, kaki=[-0.10, 6.10, 34.78], lamps=[[0.0, 7.2, 33.3, 3.2, 0.5], [0.9, 6.9, 32.7, 2.6, 0.35]], tris=sum(ll.tris(o) for o in (body, levers, gear, *screens.values())),
                      note="look is [turn to the left of straight ahead, up], in degrees; direction is the same, as a line. levers: a positive turn about x (right-hand rule) pushes the thrust levers forwards and lifts the gear lever; from is idle, or wheels up, and to is full power, or wheels down."))
    leaks("cockpit", [body], [eye, Vector((-eye.x, eye.y, eye.z)), Vector((0, -32.9, 6.75))], h, loops, slack=0.06)
    print(f"NOTE cockpit: the glareshield is {eye.z - 6.142:.3f} m below the captain's eye")
    return shaded([body, levers, gear, *screens.values()], distance=0.38, floor=0.40)


if __name__ == "__main__":
    K.run("planes")
