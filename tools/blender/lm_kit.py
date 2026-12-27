"""Landmark kit: a fast mesh collector, facades, planting, footprints, cameras and the finishing line.

Everything is in map metres (+X east, +Y north, Z up), the way the landmarks stand in the game. A Geo gathers thousands of
faces, each with its own colour and material, and becomes one Blender object at the end, which is far quicker than joining
thousands of small objects.
"""
import json
import math
import random
import sys
import time
from functools import lru_cache
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon

sys.path.insert(0, str(Path(__file__).parent))
import ll

HERE = Path(__file__).parent
OUTLINES = json.loads((HERE / "footprints.json").read_text(encoding="utf8"))
MORE = json.loads((HERE / "landmark_outlines.json").read_text(encoding="utf8"))
JSON = ll.ART / "landmarks" / "landmarks.json"
TAU = math.tau


# ---------------------------------------------------------------- footprints
def poly(landmark, oid):
    """An OpenStreetMap outline by id, counter-clockwise, in metres from the landmark's origin."""
    for f in OUTLINES.get(landmark, {}).get("features", []):
        if f["id"] == oid:
            return ccw(f["outline"])
    return ccw(MORE[landmark]["polys"][oid]["outline"])


def holes(landmark, oid):
    for f in OUTLINES.get(landmark, {}).get("features", []):
        if f["id"] == oid:
            return [ccw(h) for h in f["holes"]]
    return [ccw(h) for h in MORE[landmark]["polys"][oid]["holes"]]


def tag(landmark, oid, key, default=None):
    for f in OUTLINES.get(landmark, {}).get("features", []):
        if f["id"] == oid:
            return f["tags"].get(key, default)
    return MORE[landmark]["polys"][oid]["tags"].get(key, default)


# ---------------------------------------------------------------- flat geometry
def area(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2


def clean(p, eps=0.02):
    """Drop repeated points."""
    out = []
    for q in p:
        if not out or math.dist(q, out[-1]) > eps:
            out.append(tuple(q))
    while len(out) > 1 and math.dist(out[0], out[-1]) <= eps:
        out.pop()
    return out


def ccw(p):
    p = clean(p)
    return p if area(p) > 0 else p[::-1]


def centroid(p):
    a = area(p)
    x = sum((p[i - 1][0] + p[i][0]) * (p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1]) for i in range(len(p))) / (6 * a)
    y = sum((p[i - 1][1] + p[i][1]) * (p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1]) for i in range(len(p))) / (6 * a)
    return x, y


def offset(p, d, limit=2.5):
    """Move every edge of a counter-clockwise outline outwards by d (inwards if negative), with mitred corners."""
    out, n = [], len(p)
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = p[i - 1], p[i], p[(i + 1) % n]
        l1, l2 = math.hypot(bx - ax, by - ay) or 1, math.hypot(cx - bx, cy - by) or 1
        n1, n2 = ((by - ay) / l1, (ax - bx) / l1), ((cy - by) / l2, (bx - cx) / l2)
        k = max(1 + n1[0] * n2[0] + n1[1] * n2[1], 2 / limit ** 2)
        out.append((bx + (n1[0] + n2[0]) / k * d, by + (n1[1] + n2[1]) / k * d))
    return out


def inside(q, p):
    x, y, hit = q[0], q[1], False
    for i in range(len(p)):
        (ax, ay), (bx, by) = p[i - 1], p[i]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def cut(p, o, d):
    """Where the line o + t*d crosses an outline: the sorted t values."""
    ts = []
    for i in range(len(p)):
        (ax, ay), (bx, by) = p[i - 1], p[i]
        ex, ey = bx - ax, by - ay
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-9:
            continue
        t = ((ax - o[0]) * ey - (ay - o[1]) * ex) / den
        u = ((ax - o[0]) * d[1] - (ay - o[1]) * d[0]) / den
        if 0 <= u < 1:
            ts.append(t)
    return sorted(ts)


def spline(pts, n, closed=False):
    """A smooth (Catmull-Rom) curve through points of any dimension, n samples, evenly spaced along its length."""
    P = np.asarray(pts, float)
    m = len(P)
    segs = m if closed else m - 1
    dense = []
    for i in range(segs):
        p1, p2 = P[i], P[(i + 1) % m]
        p0 = P[(i - 1) % m] if closed or i else 2 * p1 - p2
        p3 = P[(i + 2) % m] if closed or i + 2 < m else 2 * p2 - p1
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        dense.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    dense = np.vstack(dense + [P[:1] if closed else P[-1:]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))])
    want = np.linspace(0, s[-1], n + 1)[:-1] if closed else np.linspace(0, s[-1], n)
    return np.stack([np.interp(want, s, dense[:, k]) for k in range(P.shape[1])], 1)


def resample(pts, step, closed=False):
    """Straight-line resampling at about `step` metres, keeping the corners."""
    out, n = [], len(pts)
    for i in range(n if closed else n - 1):
        a, b = pts[i], pts[(i + 1) % n]
        k = max(1, round(math.dist(a, b) / step))
        out += [tuple(a[c] + (b[c] - a[c]) * j / k for c in range(len(a))) for j in range(k)]
    return out if closed else out + [tuple(pts[-1])]


def fill(loops, step):
    """Triangles over an outline with holes, with extra points inside so colour and shading vary smoothly: (points, faces)."""
    pts, edges = [], []
    for l in loops:
        r = resample([tuple(p) for p in l], step, True)
        edges += [(len(pts) + i, len(pts) + (i + 1) % len(r)) for i in range(len(r))]
        pts += r
    rim = np.asarray(pts)
    (x0, y0), (x1, y1) = rim.min(0), rim.max(0)
    row, y = 0, y0 + step * .5
    while y < y1:
        x = x0 + step * (.5 if row % 2 else 1.0)
        while x < x1:
            if np.hypot(rim[:, 0] - x, rim[:, 1] - y).min() > step * .5 and inside((x, y), loops[0]) and not any(inside((x, y), h) for h in loops[1:]):
                pts.append((x, y))
            x += step
        y += step * .866
        row += 1
    v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-4)
    keep = []
    for tri in f:
        c = sum((v[i] for i in tri), Vector((0, 0))) / 3
        if inside(c, loops[0]) and not any(inside(c, h) for h in loops[1:]):
            keep.append(tuple(tri))
    return [(p.x, p.y) for p in v], keep


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def place(o, x):
    """A matrix whose X axis points along `x` and whose origin is `o`, both in map metres: for building in a wall's own frame."""
    d = Vector((*x, 0)).normalized()
    return Matrix(((d.x, -d.y, 0, o[0]), (d.y, d.x, 0, o[1]), (0, 0, 1, 0), (0, 0, 0, 1)))


def fillet(p, r, steps=5):
    """Round the corners of an outline."""
    out, n = [], len(p)
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        d = min(r, math.dist(a, b) * .45, math.dist(b, c) * .45)
        s, e = lerp(b, a, d / max(math.dist(a, b), 1e-6)), lerp(b, c, d / max(math.dist(b, c), 1e-6))
        out += [tuple((1 - t) ** 2 * s[q] + 2 * t * (1 - t) * b[q] + t * t * e[q] for q in (0, 1)) for t in (j / steps for j in range(steps + 1))]
    return clean(out, .05)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b)) if hasattr(a, "__len__") else a + (b - a) * t


def table(z, rows):
    """Interpolate a table of (z, value, value, ...) rows smoothly."""
    rows = sorted(rows)
    zs = [r[0] for r in rows]
    return [float(np.interp(z, zs, [r[k] for r in rows])) for k in range(1, len(rows[0]))]


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- colour
@lru_cache(maxsize=None)
def _named(c):
    return ll.rgb(c)


def rgb(c):
    return _named(c) if isinstance(c, str) else tuple(c[:3])


def tone(c, f):
    """Lighter (f > 1) or darker (f < 1), never quite black or white."""
    return tuple(min(0.93, max(0.004, x * f)) for x in rgb(c))


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ---------------------------------------------------------------- the collector
class Geo:
    def __init__(self, seed=7):
        self.v, self.f, self.c, self.m, self.s = [], [], [], [], []
        self.rng = random.Random(seed)
        self.R = self.T = None
        self.turned = False

    # frames: everything added inside `with g.frame(M):` is placed by the matrix M
    def frame(self, M):
        return _Frame(self, Matrix(M))

    def vary(self, c, amount=0.05):
        return tone(c, 1 + self.rng.uniform(-amount, amount))

    def add(self, verts, faces, color="white", mat="LL_Paint", smooth=False, alpha=1.0):
        """color: one colour, a list with one colour per face, or a function of the (local) vertex position."""
        verts = [tuple(map(float, p)) for p in verts]
        n = len(self.v)
        if callable(color):
            vc = [color(p) for p in verts]
            vc = [(*rgb(c), c[3] if not isinstance(c, str) and len(c) > 3 else alpha) for c in vc]
        elif isinstance(color, list):
            vc = None
        else:
            one = (*rgb(color), alpha)
        if self.R is not None:
            self.v += (np.asarray(verts) @ self.R.T + self.T).tolist()
        else:
            self.v += verts
        for i, f in enumerate(faces):
            f = tuple(f)
            if self.turned:
                f = f[::-1]
            self.f.append(tuple(n + k for k in f))
            if callable(color):
                self.c += [vc[k] for k in f]
            elif isinstance(color, list):
                self.c += [(*rgb(color[i]), alpha)] * len(f)
            else:
                self.c += [one] * len(f)
        self.m += [mat] * len(faces)
        self.s += [smooth] * len(faces)
        return self

    # ---- surfaces
    def quad(self, a, b, c, d, color="white", mat="LL_Paint"):
        return self.add([a, b, c, d], [(0, 1, 2, 3)], color, mat)

    def tri(self, a, b, c, color="white", mat="LL_Paint"):
        return self.add([a, b, c], [(0, 1, 2)], color, mat)

    def grid(self, P, color="white", mat="LL_Paint", smooth=True, wrap_i=False, wrap_j=False, flip=False, cell=None, alpha=1.0):
        """A surface through P[i][j]. It faces di x dj. cell(i, j) may give each face its own colour (None leaves a hole)."""
        m, n = len(P), len(P[0])
        faces, cols = [], []
        same = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]) < 1e-5
        for i in range(m if wrap_i else m - 1):
            for j in range(n if wrap_j else n - 1):
                c = cell(i, j) if cell else None
                if cell and c is None:
                    continue
                i2, j2 = (i + 1) % m, (j + 1) % n
                q = (i * n + j, i2 * n + j, i2 * n + j2, i * n + j2)
                if same(P[i][j], P[i][j2]) and same(P[i2][j], P[i2][j2]) or same(P[i][j], P[i2][j]) and same(P[i][j2], P[i2][j2]):
                    continue
                if same(P[i][j], P[i2][j]):
                    q = (q[0], q[2], q[3])
                elif same(P[i2][j2], P[i][j2]):
                    q = q[:3]
                elif same(P[i][j], P[i][j2]):
                    q = q[:3]
                elif same(P[i2][j], P[i2][j2]):
                    q = (q[0], q[1], q[3])
                faces.append(q[::-1] if flip else q)
                cols.append(c)
        return self.add([p for r in P for p in r], faces, cols if cell else color, mat, smooth, alpha)

    def loft(self, rings, color="white", mat="LL_Paint", smooth=True, cap0=None, cap1=None, cell=None, closed=True):
        """Skin over rings that run counter-clockwise and climb. cap0 / cap1: colour of the bottom / top lid."""
        self.grid([[r[j] for r in rings] for j in range(len(rings[0]))], color, mat, smooth, wrap_i=closed, cell=(lambda j, i: cell(i, j)) if cell else None)
        for ring, c, up in ((rings[0], cap0, False), (rings[-1], cap1, True)):
            if c is not None:
                self.lid(ring, c, mat, up)
        return self

    def lid(self, ring, color, mat="LL_Paint", up=True):
        """Close a ring of 3D points (counter-clockwise from above) with triangles."""
        tr = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in ring]])
        faces = []
        for t in tr:
            a, b, c = (ring[k] for k in t)
            s = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(s) > 1e-9:
                faces.append(t if (s > 0) == up else t[::-1])
        return self.add(ring, faces, color, mat)

    def cap(self, outline, z, color="white", mat="LL_Paint", up=True, holes=(), alpha=1.0, step=None):
        """A flat (or z(x, y) shaped) lid over an outline, with holes. Large lids get extra points every `step` metres."""
        loops = [ccw(outline)] + [ccw(h) for h in holes]
        size = area(loops[0])
        if step is None and size > 250:
            step = max(3.5, min(9.0, math.sqrt(size) / 15))
        flat, tris = fill(loops, step) if step else ([p for l in loops for p in l], tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops]))
        zf = z if callable(z) else (lambda x, y: z)
        faces = []
        for t in tris:
            a, b, c = (flat[k] for k in t)
            s = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(s) > 1e-9:
                faces.append(t if (s > 0) == up else t[::-1])
        return self.add([(x, y, zf(x, y)) for x, y in flat], faces, color, mat, alpha=alpha)

    def walls(self, outline, z0, z1, color="white", mat="LL_Paint", steps=1, inward=False, smooth=False, cell=None):
        """Vertical walls around a counter-clockwise outline (or z0/z1 as functions of x, y)."""
        a = z0 if callable(z0) else (lambda x, y: z0)
        b = z1 if callable(z1) else (lambda x, y: z1)
        P = [[(x, y, a(x, y) + (b(x, y) - a(x, y)) * k / steps) for k in range(steps + 1)] for x, y in outline]
        return self.grid(P, color, mat, smooth, wrap_i=True, flip=inward, cell=cell)

    def prism(self, outline, z0, z1, color="white", top=None, mat="LL_Paint", top_mat=None, holes=(), steps=1, bottom=False, smooth=False):
        outline = ccw(outline)
        holes = [ccw(h) for h in holes]
        self.walls(outline, z0, z1, color, mat, steps, smooth=smooth)
        for h in holes:
            self.walls(h, z0, z1, color, mat, steps, inward=True)
        self.cap(outline, z1, color if top is None else top, top_mat or mat, True, holes)
        if bottom:
            self.cap(outline, z0, color, mat, False, holes)
        return self

    def band(self, outline, d0, d1, z0, z1, color="white", mat="LL_Paint", top=None, bottom=True, inner=False, top_mat=None):
        """A ledge that runs round an outline, from d0 to d1 metres outside it."""
        a, b, n = offset(outline, d0), offset(outline, d1), len(outline)
        v = [(x, y, z0) for x, y in b] + [(x, y, z1) for x, y in b] + [(x, y, z1) for x, y in a] + [(x, y, z0) for x, y in a]
        ring = lambda p, q: [(p * n + i, p * n + (i + 1) % n, q * n + (i + 1) % n, q * n + i) for i in range(n)]
        self.add(v, ring(0, 1) + (ring(3, 0) if bottom else []) + (ring(2, 3) if inner else []), color, mat)
        return self.add(v, ring(1, 2), color if top is None else top, top_mat or mat)

    # ---- solids
    def box(self, at, size, color="white", mat="LL_Paint", rot=0.0, top=None, bottom=False):
        """A box standing on `at` (centre of its base)."""
        x, y, z = size[0] / 2, size[1] / 2, size[2]
        c, s = math.cos(rot), math.sin(rot)
        v = [(at[0] + px * c - py * s, at[1] + px * s + py * c, at[2] + pz) for pz in (0, z) for px, py in ((-x, -y), (x, -y), (x, y), (-x, y))]
        self.add(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)] + ([(3, 2, 1, 0)] if bottom else []), color, mat)
        return self.add(v, [(4, 5, 6, 7)], color if top is None else top, mat)

    def beam(self, a, b, w, h, color="white", mat="LL_Paint", up=(0, 0, 1), caps=True, w2=None, h2=None):
        """A straight rectangular bar from a to b: w wide, h deep (along `up`)."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        if abs(d.dot(up)) > 0.999:
            up = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
        s = d.cross(up).normalized()
        u = s.cross(d)
        w2, h2 = w if w2 is None else w2, h if h2 is None else h2
        v = [p + s * sx * ww / 2 + u * su * hh / 2 for p, ww, hh in ((a, w, h), (b, w2, h2)) for sx, su in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return self.add(v, [q[::-1] for q in f] + ([(0, 1, 2, 3), (7, 6, 5, 4)] if caps else []), color, mat)

    def tube(self, points, r, color="white", mat="LL_Paint", sides=6, closed=False, caps=True, smooth=True, flat=1.0, up=None):
        """A pipe along points; r is one radius or one per point; flat squashes it along its up direction."""
        P = np.asarray(points, float)
        n = len(P)
        r = np.full(n, float(r)) if np.isscalar(r) else np.asarray(r, float)
        if closed:
            d = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        else:
            d = np.gradient(P, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        u = np.array(up, float) if up is not None else np.array((0, 0, 1.0))
        if abs(u @ d[0]) > 0.97:
            u = np.array((1.0, 0, 0)) if abs(d[0][0]) < 0.9 else np.array((0, 1.0, 0))
        ang = [k * TAU / sides + TAU / sides / 2 for k in range(sides)]
        rings = []
        for i in range(n):
            u = u - d[i] * (u @ d[i])
            u /= max(np.linalg.norm(u), 1e-9)
            s = np.cross(d[i], u)
            rings.append([tuple(P[i] + r[i] * (s * math.cos(t) + u * math.sin(t) * flat)) for t in ang])
        self.grid(rings, color, mat, smooth, wrap_i=closed, wrap_j=True)
        if caps and not closed:
            self.add(rings[0], [tuple(range(sides))], color, mat)
            self.add(rings[-1], [tuple(range(sides))[::-1]], color, mat)
        return self

    def cyl(self, at, r, h, color="white", mat="LL_Paint", sides=16, r2=None, top=None, bottom=False, smooth=True, cap=True):
        r2 = r if r2 is None else r2
        ring = lambda rr, z: [(at[0] + rr * math.cos(t), at[1] + rr * math.sin(t), at[2] + z) for t in (k * TAU / sides for k in range(sides))]
        a, b = ring(r, 0), ring(r2, h)
        self.loft([a, b], color, mat, smooth)
        if cap and r2 > 1e-6:
            self.add(b, [tuple(range(sides))], color if top is None else top, mat)
        if bottom:
            self.add(a, [tuple(range(sides))[::-1]], color, mat)
        return self

    def revolve(self, profile, at=(0, 0, 0), color="white", mat="LL_Paint", sides=24, smooth=True, colors=None, a0=0.0, a1=TAU, squash=1.0, rot=0.0):
        """Spin a profile of (radius, height) points, bottom to top. colors: one per profile segment (keeps hard edges)."""
        full = abs(a1 - a0 - TAU) < 1e-6
        ts = [a0 + (a1 - a0) * k / sides for k in range(sides if full else sides + 1)]
        c, s = math.cos(rot), math.sin(rot)

        def ring(r, z):
            pts = ((r * math.cos(t), r * math.sin(t) * squash) for t in ts)
            return [(at[0] + x * c - y * s, at[1] + x * s + y * c, at[2] + z) for x, y in pts]
        rings = [ring(r, z) for r, z in profile]
        if colors:
            for i, col in enumerate(colors):
                self.loft(rings[i:i + 2], col, mat, smooth, closed=full)
        else:
            self.loft(rings, color, mat, smooth, closed=full)
        return self

    def ball(self, at, r, color="white", mat="LL_Paint", scale=(1, 1, 1), nu=12, nv=8, half=False):
        prof = [(r * math.sin(t), -r * math.cos(t)) for t in (math.pi * k / nv for k in range(nv // 2 if half else 0, nv + 1))]
        rings = [[(at[0] + q * math.cos(a) * scale[0], at[1] + q * math.sin(a) * scale[1], at[2] + z * scale[2]) for a in (k * TAU / nu for k in range(nu))] for q, z in prof]
        n = len(rings)
        verts = [p for rr in rings for p in rr]
        faces = []
        for i in range(n - 1):
            for j in range(nu):
                j2 = (j + 1) % nu
                q = (i * nu + j, i * nu + j2, (i + 1) * nu + j2, (i + 1) * nu + j)
                if i == n - 2:
                    q = q[:3]
                elif i == 0 and not half:
                    q = (q[0], q[2], q[3])
                faces.append(q)
        return self.add(verts, faces, color, mat, True)

    def ribbon(self, pts, w, color="white", mat="LL_Paint", z=None):
        """A thin flat strip along a path (used for outlines and paving lines)."""
        for a, b in zip(pts, pts[1:]):
            a, b = Vector((*a[:2], z if z is not None else a[2])), Vector((*b[:2], z if z is not None else b[2]))
            d = b - a
            s = Vector((-d.y, d.x, 0)).normalized() * w / 2
            self.quad(a - s, b - s, b + s, a + s, color, mat)
        return self

    # ---- planting (LL_Leaf: alpha is wind weight)
    def blob(self, at, r, color="leaf", squash=0.8, detail=1, jitter=0.16, wind=0.6, sink=0.0):
        """A soft clump of leaves."""
        V, F = _ico(detail)
        top, low = tone(color, 1.22), tone(color, 0.72)
        rng, base, verts, cols = self.rng, Vector(at), [], []
        for x, y, z in V:
            k = r * (1 + rng.uniform(-jitter, jitter))
            verts.append((base.x + x * k, base.y + y * k, base.z + z * k * squash))
            cols.append((*mix(low, top, (z + 1) / 2 * 0.85 + rng.uniform(0, 0.15)), max(0.0, min(1.0, wind * (0.55 + 0.45 * z)))))
        look = dict(zip(verts, cols))
        return self.add(verts, F, lambda p: look[p], "LL_Leaf", True)

    def tuft(self, at, nrm, r, color="leaf", leaves=6, droop=0.35, wind=0.5):
        """A spray of pointed leaves growing out of a wall or a bed."""
        rng, at, nrm = self.rng, Vector(at), Vector(nrm).normalized()
        s = nrm.orthogonal().normalized()
        u = nrm.cross(s)
        a0, V, F, C = rng.uniform(0, TAU), [], [], {}
        low, high = tone(color, .55), tone(color, 1.35)
        for k in range(leaves):
            a = a0 + k * TAU / leaves + rng.uniform(-.3, .3)
            side = s * math.cos(a) + u * math.sin(a)
            d = nrm * rng.uniform(.45, .9) + side
            tip = at + d.normalized() * r * rng.uniform(.8, 1.2) - Vector((0, 0, droop * r))
            w = side.cross(nrm).normalized() * r * .2
            V += [tuple(at + side * r * .08 - w), tuple(at + side * r * .08 + w), tuple(tip)]
            F.append((3 * k, 3 * k + 1, 3 * k + 2))
        cols = [(*low, 0.0), (*low, 0.0), (*high, wind)]
        look = {tuple(map(float, v)): cols[i % 3] for i, v in enumerate(V)}
        return self.add(V, F, lambda p: look[p], "LL_Leaf", False)

    def tree(self, at, h=8.0, r=None, color=None, trunk="bark", detail=1, blobs=4):
        """A round-headed tropical tree."""
        rng = self.rng
        r = r or h * 0.42
        color = color or rng.choice(("leaf_dark", "leaf", "leaf", "leaf_light"))
        x, y, z = at
        self.tube([(x, y, z - 0.1), (x + rng.uniform(-.03, .03) * h, y + rng.uniform(-.03, .03) * h, z + h * 0.62)], [h * 0.03, h * 0.018], trunk, sides=5, caps=False)
        a0 = rng.uniform(0, TAU)
        for k in range(blobs):
            a, d = a0 + k * TAU / max(1, blobs - 1), (0 if k == 0 else r * 0.45)
            self.blob((x + d * math.cos(a), y + d * math.sin(a), z + h * (0.8 if k == 0 else rng.uniform(0.6, 0.72))), r * (0.68 if k == 0 else rng.uniform(0.5, 0.62)),
                      self.vary(color, 0.14), 0.72, detail, wind=0.7)
        return self

    def palm(self, at, h=8.0, color="leaf", trunk="warm_grey", fronds=9, r=None):
        rng = self.rng
        x, y, z = at
        r = r or h * 0.34
        lx, ly = rng.uniform(-.04, .04) * h, rng.uniform(-.04, .04) * h
        self.tube([(x, y, z - 0.1), (x + lx * .4, y + ly * .4, z + h * .5), (x + lx, y + ly, z + h * .86)], [h * .022, h * .017, h * .013], trunk, sides=5, caps=False)
        cx, cy, cz, a0 = x + lx, y + ly, z + h * .86, rng.uniform(0, TAU)
        for k in range(fronds):
            a, lift = a0 + k * TAU / fronds + rng.uniform(-.12, .12), rng.uniform(.25, .75)
            ca, sa, w = math.cos(a), math.sin(a), r * .17
            col = self.vary(color, 0.18)
            spine = [(0, 0), (.38 * r, lift * r * .42), (.74 * r, lift * r * .34), (r, lift * r * -.12)]
            V, F = [], []
            for i, (d, u) in enumerate(spine):
                ww = w * (.5, 1, .8, .05)[i]
                V += [(cx + ca * d - sa * ww, cy + sa * d + ca * ww, cz + u - ww * .45), (cx + ca * d, cy + sa * d, cz + u), (cx + ca * d + sa * ww, cy + sa * d - ca * ww, cz + u - ww * .45)]
            for i in range(3):
                b = i * 3
                F += [(b, b + 3, b + 4, b + 1)[::-1], (b + 1, b + 4, b + 5, b + 2)[::-1]]
            R = {p: math.hypot(p[0] - cx, p[1] - cy) / r for p in V}
            self.add(V, F, lambda p: (*mix(tone(col, .75), tone(col, 1.25), R[p]), min(1.0, R[p])), "LL_Leaf", True)
        return self

    def lawn(self, outline, z, color="leaf", amount=0.1, holes=()):
        """A patch of grass: LL_Leaf that doesn't move."""
        rng = self.rng
        return self.cap(outline, z, lambda p: (*tone(color, 1 + rng.uniform(-amount, amount)), 0.0), "LL_Leaf", True, holes, alpha=0.0)

    def hedge(self, pts, w=1.0, h=0.8, color="leaf_dark", step=1.6, wind=0.25):
        """A low, leafy planted strip along a 3D path."""
        P = [Vector(p) for p in resample(pts, min(step, max(.8, w * .9)))]
        rng, rows = self.rng, []
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
            s = Vector((-d.y, d.x, 0)).normalized() * w / 2
            up = Vector((0, 0, h))
            j = lambda k: 1 + rng.uniform(-k, k)
            rows.append([p - s, p - s * 1.15 * j(.2) + up * .5 * j(.3), p - s * .55 * j(.3) + up * .95 * j(.22), p + s * .5 * j(.3) + up * j(.22), p + s * 1.15 * j(.2) + up * .5 * j(.3), p + s])
        level = (0.0, .45, 1.0, 1.0, .45, 0.0)
        zb = {tuple(map(float, q)): level[j] for r in rows for j, q in enumerate(r)}
        col = lambda q: (*tone(color, .62 + .62 * zb.get(q, .5) + rng.uniform(-.14, .14)), wind * zb.get(q, .5))
        self.grid(rows, col, "LL_Leaf", False, flip=True)
        for r, back in ((rows[0], True), (rows[-1], False)):
            self.add(r, [(5, 4, 3, 2, 1, 0) if back else (0, 1, 2, 3, 4, 5)], col, "LL_Leaf", False)
        return self

    # ---- facades
    def facade(self, outline, z0, floors, fh, glass=("glass",), bay=3.0, band=0.35, depth=0.25, band_color="white", fin=0.0, fin_w=0.15, fin_color=None, fin_every=1,
               roof="concrete", parapet=1.0, vary=0.16, glass_mat="LL_Glass", skip=None, mat="LL_Paint", fin_mat=None, top_band=True, roof_mat="LL_Paint"):
        """A curtain-walled block: tinted panes, a ledge at every floor and (optionally) upright fins."""
        o, z1 = ccw(outline), z0 + floors * fh
        n = len(o)
        for i in range(n):
            a, b = o[i], o[(i + 1) % n]
            L = math.dist(a, b)
            if L < 0.05:
                continue
            k = max(1, round(L / bay))
            P = [[(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k, z0 + fh * f) for f in range(floors + 1)] for j in range(k + 1)]
            if skip and skip(i, a, b):
                continue
            self.grid(P, None, glass_mat, False, cell=lambda j, f: self.vary(glass[self.rng.randrange(len(glass))], vary))
            if fin:
                nx, ny = (b[1] - a[1]) / L, (a[0] - b[0]) / L
                for j in range(0, k + 1, fin_every):
                    x, y = P[j][0][:2]
                    self.beam((x + nx * fin / 2, y + ny * fin / 2, z0), (x + nx * fin / 2, y + ny * fin / 2, z1), fin_w, fin, fin_color or band_color, fin_mat or mat, up=(nx, ny, 0), caps=False)
        if band:
            for f in range(0 if z0 > 0.5 else 1, floors + (0 if top_band else 1)):
                self.band(o, 0, depth, z0 + f * fh - band / 2, z0 + f * fh + band / 2, self.vary(band_color, 0.02), mat)
        if top_band:
            self.band(o, 0, depth + 0.1, z1 - 0.3, z1 + parapet, band_color, mat, bottom=True)
            self.band(o, -0.4, 0, z1, z1 + parapet, band_color, mat, bottom=False, inner=True)
        if roof:
            self.cap(o, z1 + 0.02, roof, roof_mat)
        return self

    def pierced(self, outline, z0, floors, fh, bay=3.2, wall="cream", glass=("456069", "3B535C"), sill=.95, head=.45, gap=.35, sun=.0, vary=.1, skip=None, every=1, mat="LL_Paint"):
        """A solid wall with a window punched into every bay, set back a little; `sun` adds a shading ledge over each window."""
        o = ccw(outline)
        for i in range(len(o)):
            a, b = o[i], o[(i + 1) % len(o)]
            L = math.dist(a, b)
            if L < .05 or (skip and skip(i, a, b)):
                continue
            nx, ny = (b[1] - a[1]) / L, (a[0] - b[0]) / L
            n = max(1, round(L / bay))
            pt = lambda s, z, d=0: (a[0] + (b[0] - a[0]) * s / L + nx * d, a[1] + (b[1] - a[1]) * s / L + ny * d, z)
            w = L / n
            if w < 1.4:
                self.quad(pt(0, z0), pt(L, z0), pt(L, z0 + floors * fh), pt(0, z0 + floors * fh), wall, mat)
                continue
            g0, g1 = w * gap / 2, w * (1 - gap / 2)
            for f in range(floors):
                z, tone_ = z0 + f * fh, self.vary(wall, .015)
                zs, zh = z + sill, z + fh - head
                self.quad(pt(0, z), pt(L, z), pt(L, zs), pt(0, zs), tone_, mat)
                self.quad(pt(0, zh), pt(L, zh), pt(L, z + fh), pt(0, z + fh), tone_, mat)
                for j in range(n):
                    s = j * w
                    if j % every:
                        self.quad(pt(s, zs), pt(s + w, zs), pt(s + w, zh), pt(s, zh), tone_, mat)
                        continue
                    self.quad(pt(s, zs), pt(s + g0, zs), pt(s + g0, zh), pt(s, zh), tone_, mat)
                    self.quad(pt(s + g1, zs), pt(s + w, zs), pt(s + w, zh), pt(s + g1, zh), tone_, mat)
                    self.quad(pt(s + g0, zs, -.12), pt(s + g1, zs, -.12), pt(s + g1, zh, -.12), pt(s + g0, zh, -.12), self.vary(glass[self.rng.randrange(len(glass))], vary), "LL_Glass")
                    if sun:
                        self.add([pt(s + g0 - .1, zh + .08), pt(s + g1 + .1, zh + .08), pt(s + g1 + .1, zh, sun), pt(s + g0 - .1, zh, sun), pt(s + g0 - .1, zh - .08), pt(s + g1 + .1, zh - .08)], [(0, 3, 2, 1), (3, 4, 5, 2)], tone(wall, 1.06), mat)
        return self

    # ---- to Blender
    def footing(self, depth):
        """Walls that carry whatever stands on the ground down below it, so nothing hangs in the air where the real ground dips."""
        out, V, rims, at = Geo(), self.v, {}, 0
        stone = "B3AC9F"

        def skirt(a, b, color, mat):
            c = tone(color[:3], .85) if mat in ("LL_Paint", "LL_Gloss", "LL_Metal") else stone
            out.add([(a[0], a[1], -depth), (b[0], b[1], -depth), b, a], [(0, 1, 2, 3)], c, alpha=.8)
        for f, mat in zip(self.f, self.m):
            p, color = [Vector(V[i]) for i in f], self.c[at]
            at += len(f)
            if min(q.z for q in p) > .6 or mat in ("LL_Water", "LL_GlassClear", "LL_Emit"):
                continue
            n = sum((p[i - 1].cross(p[i]) for i in range(1, len(p))), p[-1].cross(p[0]))   # twice the area, along the normal
            size = n.length / 2
            if size < 1e-6 or (size < .8 and mat == "LL_Leaf"):
                continue
            up, edges = n.z / n.length, [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
            if max(q.z for q in p) <= .6 and abs(up) > .7:         # paving and lawns: only round their outer edge
                if up > 0 and size > .8:
                    for a, b in edges:
                        rims.setdefault(frozenset((tuple(round(q * 50) for q in a), tuple(round(q * 50) for q in b))), []).append((a, b, color, mat))
                continue
            for a, b in edges:
                if abs(a.z) < .12 and abs(b.z) < .12 and (a - b).length > 1e-3:
                    skirt(a, b, color, mat)
        for (a, b, color, mat), *more in rims.values():
            d = b - a
            if not more and d.length > 1e-3:
                s = Vector((-d.y, d.x, 0)).normalized() * .03      # just inside, clear of any wall that is already there
                skirt(a + s, b + s, color, mat)
        return out

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def obj(self, name, origin=(0, 0, 0)):
        me = bpy.data.meshes.new(name)
        v = np.asarray(self.v, float) - np.asarray(origin, float)
        me.from_pydata(v.tolist(), [], self.f)
        mats = sorted(set(self.m))
        for m in mats:
            me.materials.append(ll.material(m))
        at = {m: i for i, m in enumerate(mats)}
        me.polygons.foreach_set("material_index", [at[m] for m in self.m])
        me.polygons.foreach_set("use_smooth", self.s)
        col = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        col.data.foreach_set("color", np.asarray(self.c, dtype=np.float32).ravel())
        me.color_attributes.active_color = col
        me.color_attributes.render_color_index = 0
        me.validate()
        me.update()
        o = bpy.data.objects.new(name, me)
        o.location = origin
        bpy.context.collection.objects.link(o)
        bpy.context.view_layer.update()
        return o


class _Frame:
    def __init__(self, g, M):
        self.g, self.M = g, M

    def __enter__(self):
        g = self.g
        self.old = g.R, g.T, g.turned
        R, T = np.array(self.M.to_3x3()), np.array(self.M.translation)
        if g.R is not None:
            R, T = g.R @ R, g.R @ T + g.T
        g.R, g.T, g.turned = R, T, np.linalg.det(R) < 0
        return g

    def __exit__(self, *_):
        self.g.R, self.g.T, self.g.turned = self.old


@lru_cache(maxsize=None)
def _ico(detail):
    p = (1 + 5 ** .5) / 2
    V = [Vector(v).normalized() for v in ((-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p), (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1))]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(detail):
        mid, out = {}, []

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                mid[k] = len(V)
                V.append(((V[a] + V[b]) / 2).normalized())
            return mid[k]
        for a, b, c in F:
            x, y, z = m(a, b), m(b, c), m(c, a)
            out += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        F = out
    return [tuple(v) for v in V], F


def fuse(shapes, voxel, soften=3, keep=1.0):
    """Melt overlapping solids into one smooth skin, for sculpture. Returns (points, faces)."""
    o = shapes.obj("_fuse")
    m = o.modifiers.new("remesh", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", voxel, True
    s = o.modifiers.new("soften", "SMOOTH")
    s.iterations, s.factor = soften, .5
    if keep < 1:
        o.modifiers.new("keep", "DECIMATE").ratio = keep
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o, do_unlink=True)
    return V, F


# ---------------------------------------------------------------- finishing
def bake(o, distance=12.0, samples=24, hide=()):
    """Ambient occlusion for one object, with `hide` objects taken out of the way."""
    was = [(h, h.hide_render) for h in hide]
    for h in hide:
        h.hide_render = True
    t = time.time()
    ll.bake_ao(o, distance, samples)
    for h, r in was:
        h.hide_render = r
    # points that share a place and a direction share their shading, which takes the grain out of the bake
    me = o.data
    n = len(me.loops)
    col, vi, co, nrm = np.empty(n * 4, np.float32), np.empty(n, np.int32), np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.polygons) * 3, np.float32)
    at = me.color_attributes["Color"].data
    at.foreach_get("color", col)
    me.loops.foreach_get("vertex_index", vi)
    me.vertices.foreach_get("co", co)
    me.polygons.foreach_get("normal", nrm)
    total, mi = np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", total)
    me.polygons.foreach_get("material_index", mi)
    leaf = [i for i, m in enumerate(me.materials) if m.name == "LL_Leaf"]
    solid = ~np.isin(np.repeat(mi, total), leaf)
    key = np.concatenate([np.round(co.reshape(-1, 3)[vi] * 25), np.round(np.repeat(nrm.reshape(-1, 3), total, axis=0) * 2)], 1).astype(np.int64)
    _, inv = np.unique(key[solid], axis=0, return_inverse=True)
    inv = inv.ravel()
    col = col.reshape(-1, 4)
    a = col[solid, 3]
    mean = np.bincount(inv, a) / np.bincount(inv)
    col[solid, 3] = np.clip(mean[inv], 0.18, 1)
    at.foreach_set("color", col.ravel())
    print(f"AO {o.name}: {time.time() - t:.0f}s", flush=True)


def save(name, objs, title, height, replaces, about, source, pivots=None, extra=None):
    """Export the GLB and record the landmark in Art/landmarks/landmarks.json."""
    ll.export(objs, "landmarks", f"SM_LM_{name}")
    if len(about) > 160:
        raise ValueError(f"{name}: the sentence is {len(about)} characters long")
    data = json.loads(JSON.read_text(encoding="utf8")) if JSON.exists() else {}
    origin = OUTLINES[name]["origin"] if name in OUTLINES else MORE[name]["origin"]
    data[name] = {"file": f"SM_LM_{name}.glb", "name": title, "origin": origin, "height": round(height, 1), "triangles": sum(ll.tris(o) for o in objs),
                  "replaces": list(replaces), "parts": [o.name for o in objs[1:]], "about": about, "source": source}
    if pivots:  # where a moving part turns, and round which direction
        data[name]["pivots"] = {o.name: {"at": [round(x, 3) for x in o.location], "axis": [round(x, 4) for x in pivots[o.name]]} for o in objs[1:] if o.name in pivots}
    data[name].update(extra or {})
    JSON.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf8")
    return data[name]


# ---------------------------------------------------------------- cameras
def shot(name, cam, look, lens=50, size=(960, 640), sun=(230, 40), objs=None, floor="C4BCAA", ortho=None, samples=32, strength=3.6, level=-.05):
    """Render from a camera position to _ll-cache/previews/<name>.png. sun = (compass bearing it shines from, height in degrees); level = height of the ground."""
    sc, made = bpy.context.scene, []
    hidden = []
    if objs is not None:
        for o in sc.objects:
            if o.type == "MESH" and o not in objs and not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    if floor:
        s = 6000
        made.append(ll.mesh("_floor", [(-s, -s, level), (s, -s, level), (s, s, level), (-s, s, level)], [(0, 1, 2, 3)], floor))
    c = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    c.data.lens, c.data.clip_start, c.data.clip_end = lens, 0.5, 20000
    if ortho:
        c.data.type, c.data.ortho_scale = "ORTHO", ortho
    c.location = cam
    d = Vector(look) - Vector(cam)
    c.rotation_euler = (0, 0, 0) if ortho and abs(d.x) + abs(d.y) < 1e-6 else d.to_track_quat("-Z", "Y").to_euler()
    lamp = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    lamp.data.energy, lamp.data.angle, lamp.data.color = strength, math.radians(1.5), (1.0, 0.92, 0.80)
    az, el = math.radians(sun[0]), math.radians(sun[1])
    lamp.rotation_euler = (-Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))).to_track_quat("-Z", "Y").to_euler()
    for o in (c, lamp):
        bpy.context.collection.objects.link(o)
        made.append(o)
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.50, 0.70, 0.96, 1), 0.55
    sc.camera, sc.render.engine = c, "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = samples
    sc.eevee.shadow_pool_size = "1024"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Medium High Contrast", 0.35
    ll.PREVIEWS.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(ll.PREVIEWS / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    for o in made:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in hidden:
        o.hide_render = False
    print("SHOT", sc.render.filepath, flush=True)


def around(centre, bearing, dist, height):
    """A camera position `dist` metres from a point, on a compass bearing."""
    a = math.radians(bearing)
    return centre[0] + math.sin(a) * dist, centre[1] + math.cos(a) * dist, height


def plan(name, R, z, outlines, centre=(0, 0), size=(1200, 1200)):
    """A view from straight above with the OpenStreetMap outlines drawn on top as red lines."""
    g = Geo()
    for o in outlines:
        g.ribbon([*o, o[0]], R / 260, "red", "LL_Emit", z=z)
    o = g.obj("_outlines")
    shot(name, (*centre, z + 400), (*centre, 0), size=size, ortho=R * 2, sun=(200, 60))
    bpy.data.objects.remove(o, do_unlink=True)
