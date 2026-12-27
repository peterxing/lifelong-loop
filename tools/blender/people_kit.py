"""Sculpting tools for the people of Lifelong Loop (used by people.py).

The idea: every form is a smooth distance field (negative inside), written with numpy. A field is turned
into triangles, thinned out, then cut along exact lines, so hems, collars and colour edges stay crisp.
Shading normals come from the field itself, which is why a 10,000 triangle person looks finely modelled.

    f = lambda P: smin(ellipsoid(P, ...), capsule(P, ...), 0.03)     # P is (n, 3) in metres
    p = sculpt(f, lo, hi, cell=0.005, tris=1500)                     # -> Part
    p.cut(line); p.keep(...); p.hem(...); p.paint(...)
"""
import math
import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import ll

MATS = ["LL_Skin", "LL_Cloth", "LL_Hair", "LL_Eye", "LL_Gloss", "LL_Metal", "LL_Emit", "LL_Paint"]
UP = np.array((0.0, 0.0, 1.0))


# ---------------------------------------------------------------- numbers

def V3(*v):
    return np.array(v, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def mag(v):
    return np.sqrt(np.einsum("...i,...i->...", v, v))


def step(a, b, x):
    """Smooth 0 to 1 as x goes from a to b (a may be larger than b)."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, centre, width):
    return np.exp(-(((x - centre) / width) ** 2))


def table(x, xs, ys):
    """Smooth curve through (xs, ys): Catmull-Rom with limited slopes, flat outside."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    x = np.clip(np.asarray(x, float), xs[0], xs[-1])
    d = np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    if len(xs) > 2:
        w0, w1 = np.diff(xs)[:-1], np.diff(xs)[1:]
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, (d[:-1] * w1 + d[1:] * w0) / (w0 + w1), 0)
        m[1:-1] = np.sign(m[1:-1]) * np.minimum(np.abs(m[1:-1]), 3 * np.minimum(np.abs(d[:-1]), np.abs(d[1:])))
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
    h = xs[i + 1] - xs[i]
    t = (x - xs[i]) / h
    return ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h * m[i + 1])


def curve(pts, n):
    """n points along a smooth curve through pts (any number of columns), evenly spaced in xyz."""
    p = np.asarray(pts, float)
    if len(p) == 2:
        return p[0] + np.linspace(0, 1, n)[:, None] * (p[1] - p[0])
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, 16, endpoint=i == len(q) - 3)[:, None]
        a, b, c, d = q[i - 1:i + 3]
        out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    fine = np.vstack(out)
    s = np.concatenate([[0], np.cumsum(mag(np.diff(fine[:, :3], axis=0)))])
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, fine[:, k]) for k in range(fine.shape[1])], 1)


def rot(axis, degrees):
    """Rotation matrix (columns are the turned axes)."""
    a = unit(np.asarray({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axis, axis) if isinstance(axis, str) else axis, float))
    t = math.radians(degrees)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def noise(P, scale, seed=0):
    """Cheap smooth noise, about -1 to 1."""
    r = np.random.default_rng(seed)
    out = np.zeros(len(P))
    for _ in range(5):
        k = r.normal(size=3)
        out += np.sin(P @ (k / np.linalg.norm(k)) * math.tau / scale * r.uniform(0.7, 1.4) + r.uniform(0, math.tau))
    return out / 3.2


# ---------------------------------------------------------------- distance fields

def smin(a, b, k):
    """Union with a soft join k metres wide (k may vary from point to point)."""
    if np.ndim(k) == 0 and k <= 0:
        return np.minimum(a, b)
    h = np.maximum(1 - np.abs(a - b) / k, 0)
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def ellipsoid(P, c, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ R
    r = np.asarray(r, float)
    k0, k1 = mag(q / r) + 1e-9, mag(q / (r * r)) + 1e-9
    return k0 * (k0 - 1) / k1


def capsule(P, a, b, ra, rb=None):
    """Round-ended limb from a to b, radius ra to rb."""
    rb = ra if rb is None else rb
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
    return mag(P - a - t[:, None] * ab) - (ra + (rb - ra) * t)


def block(P, c, half, r, R=None):
    """Rounded box."""
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ R
    q = np.abs(q) - (np.asarray(half, float) - r)
    return mag(np.maximum(q, 0)) + np.minimum(q.max(1), 0) - r


def sweep(P, path, k=0.0):
    """Limb along a path of rows (x, y, z, radius)."""
    d = None
    for a, b in zip(path[:-1], path[1:]):
        s = capsule(P, a[:3], b[:3], a[3], b[3])
        d = s if d is None else smin(d, s, k)
    return d


class Strands:
    """Many flattened locks (hair, cloth folds): each is rows of (x, y, z, half width, half thickness)."""

    def __init__(self, locks, centre, k=0.006, n=30):
        self.k, self.items = k, []
        for row in locks:
            c = curve(row, n)
            t = unit(np.gradient(c[:, :3], axis=0))
            out = unit(c[:, :3] - centre)
            out = unit(out - t * np.einsum("ij,ij->i", out, t)[:, None])
            r, gap = c[:, 3:5].max(), mag(np.diff(c[:, :3], axis=0)).mean() / 2
            f = np.float32
            self.items.append((c[:, :3].astype(f), t.astype(f), out.astype(f), np.cross(t, out).astype(f), c[:, 3].astype(f), c[:, 4].astype(f), f(gap), (c[:, :3].min(0) - r).astype(f), (c[:, :3].max(0) + r).astype(f)))

    def __call__(self, P):
        P = np.asarray(P, np.float32)
        d = np.full(len(P), 1.0, np.float32)
        pad = max(self.k, 0.004) + 0.012
        for c, t, out, side, w, h, half, lo, hi in self.items:
            gap = np.maximum(np.maximum(lo - P, P - hi), 0)
            gap = np.sqrt((gap * gap).sum(1))
            m = np.nonzero(gap < pad)[0]
            np.minimum(d, np.maximum(gap, pad * .8), out=d, where=gap >= pad)
            if not len(m):
                continue
            p = P[m]
            i = ((c * c).sum(1) - 2 * (p @ c.T)).argmin(1)
            q = p - c[i]
            z = (q * t[i]).sum(1)
            z -= np.clip(z, -half, half)
            x, y, w1, h1 = (q * side[i]).sum(1), (q * out[i]).sum(1), w[i], h[i]
            e = np.minimum(w1, h1)
            a, b, z = x / w1, y / h1, z / e
            k0 = np.sqrt(a * a + b * b + z * z) + 1e-6
            k1 = np.sqrt((a / w1) ** 2 + (b / h1) ** 2 + (z / e) ** 2) + 1e-6
            d[m] = smin(d[m], k0 * (k0 - 1) / k1, self.k)
        return d.astype(float)


class Loft:
    """A trunk built from horizontal cross-sections. rows: z, half width, front depth, back depth, centre y, squareness."""

    def __init__(self, rows, n=160):
        r = np.array(sorted(rows), float)
        self.z = np.linspace(r[0, 0], r[-1, 0], n)
        self.c = np.stack([table(self.z, r[:, 0], r[:, i]) for i in range(1, r.shape[1])], 1)

    def at(self, z):
        return [np.interp(z, self.z, self.c[:, i]) for i in range(self.c.shape[1])]

    def __call__(self, P, caps=0.02):
        w, f, b, cy, n = self.at(P[:, 2])
        x, y = np.abs(P[:, 0]), P[:, 1] - cy
        depth = np.where(y < 0, f, b)
        k = ((x / w) ** n + (np.abs(y) / depth) ** n) ** (1 / n) + 1e-9
        d = np.hypot(x, y) * (1 - 1 / k)
        d = np.where(k < 0.2, np.maximum(d, -np.minimum(w, depth)), d)
        if caps:
            d = smax(d, np.maximum(P[:, 2] - self.z[-1], self.z[0] - P[:, 2]), caps)
        return d


def gradient(f, P, e=0.0006):
    k = np.array(((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)), float)
    return sum(d * f(P + d * e)[:, None] for d in k) / (4 * e)


def settle(f, P, times=4, limit=0.01):
    """Move points onto the surface of f."""
    P = np.array(P, float)
    if P.ndim == 1:
        return settle(f, P[None], times, limit)[0]
    for _ in range(times):
        g = gradient(f, P)
        s = f(P)[:, None] * g / np.maximum((g * g).sum(1, keepdims=True), 0.05)
        l = mag(s)[:, None]
        P -= s * np.minimum(1, limit / np.maximum(l, 1e-9))
    return P


def hit(f, origin, direction, far=0.6, n=90):
    """Where rays from outside first meet the surface. origin, direction: (n, 3)."""
    o, d = np.atleast_2d(np.asarray(origin, float)), unit(np.atleast_2d(np.asarray(direction, float)))
    o, d = np.broadcast_arrays(o, d)
    t = np.zeros(len(o))
    for _ in range(n):
        t = np.minimum(t + np.maximum(f(o + d * t[:, None]), 0) * 0.7, far)
    return settle(f, o + d * t[:, None], 2, 0.004)


# ---------------------------------------------------------------- field -> triangles

def field(f, lo, hi, cell, slack=1.5):
    """Sample f on a grid, skipping blocks that are clearly far from the surface."""
    lo, hi, B = np.asarray(lo, float), np.asarray(hi, float), 6
    nb = np.maximum(np.ceil((hi - lo) / cell / B).astype(int), 1)
    n = nb * B + 1
    bi = np.stack(np.meshgrid(*[np.arange(k) for k in nb], indexing="ij"), -1).reshape(-1, 3)
    d = f(lo + (bi + 0.5) * B * cell)
    live = (np.abs(d) < B * cell * 0.5 * math.sqrt(3) * slack + cell).reshape(nb)
    G = np.empty(n, np.float32)
    sign = np.where(d < 0, -1.0, 1.0).reshape(nb).astype(np.float32)
    ix = [np.minimum(np.arange(k) // B, m - 1) for k, m in zip(n, nb)]
    G[:] = sign[np.ix_(*ix)]
    M = np.zeros(n, bool)
    for s in np.ndindex(2, 2, 2):
        a = [np.clip((np.arange(k) - o) // B, 0, m - 1) for k, m, o in zip(n, nb, s)]
        M |= live[np.ix_(*a)]
    ids = np.argwhere(M)
    vals = np.empty(len(ids), np.float32)
    for i in range(0, len(ids), 150000):
        vals[i:i + 150000] = f(lo + ids[i:i + 150000] * cell)
    G[M] = vals
    return G


def nets(G, lo, cell):
    """Surface nets: one vertex per cell that the surface crosses, joined into quads."""
    S = G < 0
    n = np.zeros([k - 1 for k in G.shape], np.uint8)
    corners = [c for c in np.ndindex(2, 2, 2)]
    for a, b, c in corners:
        n += S[a:a + n.shape[0], b:b + n.shape[1], c:c + n.shape[2]]
    ids = np.argwhere((n > 0) & (n < 8))
    index = np.full(n.shape, -1, np.int32)
    index[tuple(ids.T)] = np.arange(len(ids))
    acc, cnt = np.zeros((len(ids), 3)), np.zeros(len(ids))
    for a in corners:
        for ax in range(3):
            if a[ax]:
                continue
            b = list(a)
            b[ax] = 1
            ga, gb = G[tuple((ids + a).T)], G[tuple((ids + b).T)]
            m = (ga < 0) != (gb < 0)
            p = np.tile(np.array(a, float), (m.sum(), 1))
            p[:, ax] = ga[m] / (ga[m] - gb[m])
            acc[m] += p
            cnt[m] += 1
    V = np.asarray(lo) + cell * (ids + acc / cnt[:, None])
    quads = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        a = [slice(None)] * 3
        b = [slice(None)] * 3
        a[ax], b[ax] = slice(None, -1), slice(1, None)
        s0, s1 = S[tuple(a)], S[tuple(b)]
        e = np.argwhere(s0 != s1)
        e = e[(e[:, u] > 0) & (e[:, v] > 0) & (e[:, u] < G.shape[u] - 1) & (e[:, v] < G.shape[v] - 1)]
        inside = s0[tuple(e.T)]
        q = []
        for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
            c = e.copy()
            c[:, u] -= du
            c[:, v] -= dv
            q.append(index[tuple(c.T)])
        q = np.stack(q, 1)
        q[~inside] = q[~inside][:, ::-1]
        quads.append(q)
    return V, np.vstack(quads)


def to_mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    F = np.asarray(F)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    k = F.shape[1]
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    return me


def from_mesh(me):
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    return V.reshape(-1, 3).astype(float), T.reshape(-1, 3)


def thin(V, F, tris, detail=None, even=0.0006):
    """Reduce to about `tris` triangles. detail(P) in 0..1 keeps more triangles where it is high."""
    me = to_mesh("_thin", V, F)
    o = bpy.data.objects.new("_thin", me)
    bpy.context.collection.objects.link(o)
    n = len(F) * (F.shape[1] - 2)
    if tris < n:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = tris / n
        m.use_collapse_triangulate = True
        w = np.clip(detail(V), 0.02, 0.96) if detail else np.full(len(V), 0.6)     # Blender never thins weight 0
        g = o.vertex_groups.new(name="w")
        q = np.round(1 - w, 2)
        for val in np.unique(q):
            g.add(np.nonzero(q == val)[0].tolist(), float(val), "REPLACE")
        m.vertex_group, m.vertex_group_factor = "w", even
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = from_mesh(e.to_mesh())
    e.to_mesh_clear()
    bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.meshes.remove(me)
    return out


def relax(f, V, T, times=3, amount=0.5):
    """Even out the triangles without leaving the surface. Open edges stay where they are."""
    e, n = np.unique(np.sort(T[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0, return_counts=True)
    free = np.ones(len(V))
    free[e[n == 1].ravel()] = 0
    for _ in range(times):
        acc, cnt = np.zeros_like(V), np.zeros(len(V))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(acc, e[:, a], V[e[:, b]])
            np.add.at(cnt, e[:, a], 1)
        d = (acc / np.maximum(cnt, 1)[:, None] - V) * free[:, None]
        n = unit(gradient(f, V))
        V = settle(f, V + amount * (d - n * np.einsum("ij,ij->i", d, n)[:, None]), 1)
    return V


THRIFT = 1.0        # below 1 every sculpted piece gets that share of its triangles (used to stay inside a budget)


def sculpt(f, lo, hi, cell=0.005, tris=1000, detail=None, even=0.0006, mat="LL_Cloth", smooth=2):
    """Turn a field into a Part. Where the box cuts through the form it is left open; leave 3 cells round a closed form."""
    tris = int(tris * THRIFT)
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    a, z = lo + 1.6 * cell, hi - 1.6 * cell
    edge = lambda P: np.maximum(a - P, P - z).max(1)
    V, F = nets(field(lambda P: np.maximum(f(P), edge(P)), lo, hi, cell), lo, cell)
    lid = edge(V) > -0.45 * cell           # caps that close the open ends, so that the ends thin out like the rest
    V[~lid] = settle(f, V[~lid], 2, cell)
    V, T = thin(V, F, tris, lambda P: np.where(edge(P) > -0.45 * cell, 0.02, detail(P) if detail else 0.6), even)
    p = Part(V, T, None, mat)
    p.keep(p.cut(lambda P: edge(P) + 0.9 * cell, snap=0.1))      # a clean edge where the caps were
    p.f = f
    if smooth:
        p.V = relax(f, p.V, p.T, smooth)
    p.V = settle(f, p.V, 3)
    p.lock[:] = False
    return p.shade()


# ---------------------------------------------------------------- parts

class Part:
    """Triangles plus everything the game needs: corner normals and colours, materials, bone weights, shape keys."""

    def __init__(self, V, T, f=None, mat="LL_Cloth"):
        self.V, self.T, self.f = np.asarray(V, float), np.asarray(T, np.int64).reshape(-1, 3), f
        m = len(self.T)
        self.tag, self.mat = np.zeros(m, int), np.full(m, MATS.index(mat))
        self.C = np.ones((m, 3, 3))
        self.lock = np.zeros(len(self.V), bool)
        self.W, self.K = None, {}
        self.N = np.zeros((m, 3, 3))
        self.shade()

    # -- looks

    def shade(self, faces=None):
        """Normals from the field, or from the triangles when there is no field."""
        m = slice(None) if faces is None else faces
        if self.f is not None:
            n = unit(gradient(self.f, self.V))
            p = self.V[self.T]
            g = unit(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]))[:, None]
            N = n[self.T]                  # where a crease turns the normal away from the face, lean back towards the face
            w = np.clip((0.6 - np.einsum("mij,mij->mi", N, np.broadcast_to(g, N.shape))) / 0.6, 0, 1.5)[..., None]
            self.N[m] = unit(N + g * w * 1.6)[m]
            return self
        n = np.zeros_like(self.V)
        p = self.V[self.T]
        a = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        for i in range(3):
            np.add.at(n, self.T[:, i], a)
        n = unit(n)
        self.N[m] = n[self.T][m]
        return self

    def crease(self, degrees=40):
        """Normals from the triangles, kept sharp across edges steeper than `degrees`."""
        p = self.V[self.T]
        a = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        n = unit(a)
        key = np.unique(np.round(self.V, 6), axis=0, return_inverse=True)[1].reshape(-1)[self.T]
        order = np.argsort(key.ravel(), kind="stable")
        k = key.ravel()[order]
        starts = np.concatenate([[0], np.nonzero(np.diff(k))[0] + 1, [len(k)]])
        c = math.cos(math.radians(degrees))
        for s, e in zip(starts[:-1], starts[1:]):
            idx = order[s:e]
            fi = idx // 3
            near = (n[fi] @ n[fi].T) > c
            self.N[fi, idx % 3] = unit(near @ a[fi])
        return self

    def outward(self, direction, sign=1):
        """Turn the faces so that, on average, they look along `direction` (or away from it when sign is -1)."""
        if (np.einsum("mij,j->", self.N, np.asarray(direction, float))) * sign < 0:
            self.T, self.C, self.N = self.T[:, ::-1].copy(), self.C[:, ::-1].copy(), -self.N[:, ::-1]
        return self

    def corners(self):
        return self.V[self.T]

    def middle(self):
        return self.V[self.T].mean(1)

    def paint(self, color, where=None):
        """color: a colour, or a function (points, normals) -> (n, 3) linear colours. where: face mask."""
        m = np.ones(len(self.T), bool) if where is None else where
        if not m.any():
            return self
        if callable(color):
            P, N = self.corners()[m].reshape(-1, 3), self.N[m].reshape(-1, 3)
            self.C[m] = np.asarray(color(P, N)).reshape(-1, 3, 3)
        else:
            self.C[m] = ll.rgb(color)
        return self

    def material(self, name, where=None):
        self.mat[slice(None) if where is None else where] = MATS.index(name)
        return self

    # -- cutting

    def cut(self, g, snap=0.16, move=True):
        """Split triangles along g = 0. Returns the mask of faces where g < 0."""
        d = np.asarray(g(self.V), float).copy()
        e = np.sort(self.T[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
        E, inv = np.unique(e, axis=0, return_inverse=True)
        inv = inv.reshape(-1, 3)
        if move:
            for _ in range(2):
                a, b = d[E[:, 0]], d[E[:, 1]]
                x = a * b < 0
                t = np.where(x, a / np.where(x, a - b, 1), 0.5)
                v = np.unique(np.concatenate([E[x & (t < snap), 0], E[x & (t > 1 - snap), 1]]))
                v = v[~self.lock[v]]
                if not len(v):
                    break
                self.V[v] = self._slide(self.V[v], g)
                d[v] = 0
        s = np.sign(d)
        S = s[self.T]
        x = s[E[:, 0]] * s[E[:, 1]] < 0
        new = np.full(len(E), -1)
        new[x] = len(self.V) + np.arange(x.sum())
        A, B = self.V[E[x, 0]], self.V[E[x, 1]]
        da, db = d[E[x, 0]], d[E[x, 1]]
        ta, tb = np.zeros(len(A)), np.ones(len(A))
        t = da / np.where(da == db, 1, da - db) if len(A) else ta
        for _ in range(5):
            if not len(A):
                break
            dm = g(A + (B - A) * t[:, None])
            left = dm * da > 0
            ta, da2 = np.where(left, t, ta), np.where(left, dm, da)
            tb, db2 = np.where(left, tb, t), np.where(left, db, dm)
            da, db = da2, db2
            t = np.clip(ta + (tb - ta) * da / np.where(np.abs(da - db) < 1e-12, 1, da - db), ta, tb)
        t = np.clip(t, 0.02, 0.98)
        P = A + (B - A) * t[:, None]
        tt = np.zeros(len(E))
        tt[x] = t
        mixed = (S.min(1) < 0) & (S.max(1) > 0)
        tris, parent, bary = [self.T[~mixed]], [np.nonzero(~mixed)[0]], [np.tile(np.eye(3), ((~mixed).sum(), 1, 1))]
        M = np.nonzero(mixed)[0]

        def on(fi, i, j):
            """New vertex on the edge between corners i and j of faces fi, with its barycentric weights."""
            k = {(0, 1): 0, (1, 2): 1, (2, 0): 2}
            ed = np.where((i + 1) % 3 == j, i, j)
            eid = inv[fi, ed]
            w = np.zeros((len(fi), 3))
            first = self.T[fi, i] == E[eid, 0]
            r = np.where(first, tt[eid], 1 - tt[eid])
            rows = np.arange(len(fi))
            w[rows, i], w[rows, j] = 1 - r, r
            return new[eid], w

        def corner(fi, i):
            w = np.zeros((len(fi), 3))
            w[np.arange(len(fi)), i] = 1
            return self.T[fi, i], w

        def add(fi, *vs):
            tris.append(np.stack([v[0] for v in vs], 1))
            bary.append(np.stack([v[1] for v in vs], 1))
            parent.append(fi)

        if len(M):
            zero = S[M] == 0
            one = zero.any(1)
            fi = M[one]
            if len(fi):
                i = np.argmax(S[fi] == 0, 1)
                b, c = (i + 1) % 3, (i + 2) % 3
                p = on(fi, b, c)
                add(fi, corner(fi, i), corner(fi, b), p)
                add(fi, corner(fi, i), p, corner(fi, c))
            fi = M[~one]
            if len(fi):
                tot = S[fi].sum(1)
                i = np.argmax(S[fi] == -np.sign(tot)[:, None], 1)
                b, c = (i + 1) % 3, (i + 2) % 3
                p, q = on(fi, i, b), on(fi, i, c)
                add(fi, corner(fi, i), p, q)
                allv = np.vstack([self.V, P])
                d1 = mag(allv[p[0]] - allv[self.T[fi, c]])
                d2 = mag(allv[q[0]] - allv[self.T[fi, b]])
                m = d1 <= d2
                for mask, first in ((m, True), (~m, False)):
                    f2 = fi[mask]
                    if not len(f2):
                        continue
                    pp, qq = (p[0][mask], p[1][mask]), (q[0][mask], q[1][mask])
                    bb, cc = corner(f2, b[mask]), corner(f2, c[mask])
                    if first:
                        add(f2, pp, bb, cc)
                        add(f2, pp, cc, qq)
                    else:
                        add(f2, pp, bb, qq)
                        add(f2, bb, cc, qq)
        parent, bary = np.concatenate(parent), np.concatenate(bary)
        self.N = unit(np.einsum("mij,mjk->mik", bary, self.N[parent]))
        self.C = np.einsum("mij,mjk->mik", bary, self.C[parent])
        self.tag, self.mat, self.T = self.tag[parent], self.mat[parent], np.vstack(tris)
        self.V = np.vstack([self.V, P])
        d = np.concatenate([d, np.zeros(len(P))])
        self.lock = np.concatenate([self.lock | (d[:len(self.lock)] == 0), np.ones(len(P), bool)])
        if self.f is not None and len(P):
            n = len(self.V) - len(P)
            self.V[n:] = settle(self.f, self.V[n:], 2, 0.003)
        return d[self.T].sum(1) < 0

    def side(self, g):
        """Mask of faces whose middle has g < 0 (use after every cut is done)."""
        return np.asarray(g(self.middle())) < 0

    def stripe(self, g, w):
        """Cut both edges of the band |g| < w and return its mask."""
        self.cut(lambda P: g(P) - w)
        self.cut(lambda P: g(P) + w)
        return self.side(lambda P: np.abs(g(P)) - w)

    def _slide(self, P, g):
        for _ in range(3):
            q = gradient(g, P)
            if self.f is not None:
                n = unit(gradient(self.f, P))
                q = q - n * np.einsum("ij,ij->i", q, n)[:, None]
            s = np.asarray(g(P))[:, None] * q / np.maximum((q * q).sum(1, keepdims=True), 0.02)
            P = P - s * np.minimum(1, 0.012 / np.maximum(mag(s)[:, None], 1e-9))
        return settle(self.f, P, 1, 0.003) if self.f is not None else P

    def keep(self, mask):
        """Drop the other faces."""
        self.T, self.tag, self.mat, self.C, self.N = self.T[mask], self.tag[mask], self.mat[mask], self.C[mask], self.N[mask]
        used = np.unique(self.T)
        to = np.full(len(self.V), -1)
        to[used] = np.arange(len(used))
        self.V, self.lock, self.T = self.V[used], self.lock[used], to[self.T]
        if self.W is not None:
            self.W = self.W[used]
        self.K = {k: v[used] for k, v in self.K.items()}
        return self

    def pieces(self):
        """A number for each face saying which connected piece it belongs to, and the size of every piece."""
        lab = np.arange(len(self.V))
        while True:
            m = lab[self.T].min(1)
            old = lab.copy()
            for i in range(3):
                np.minimum.at(lab, self.T[:, i], m)
            lab = lab[lab]
            if (lab == old).all():
                break
        return lab[self.T[:, 0]], *np.unique(lab[self.T[:, 0]], return_counts=True)

    def largest(self, count=1):
        """Keep only the biggest connected pieces."""
        face, ids, n = self.pieces()
        return self.keep(np.isin(face, ids[np.argsort(-n)[:count]]))

    def crumbs(self, least=40):
        """Drop the scraps a cut leaves behind, but never the main pieces."""
        if len(self.T):
            face, ids, n = self.pieces()
            self.keep(np.isin(face, ids[n >= min(least, n.max())]))
        return self

    # -- adding thickness

    def loops(self):
        """Open edges as ordered vertex loops."""
        e = self.T[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        k = np.sort(e, 1)
        _, inv, n = np.unique(k, axis=0, return_inverse=True, return_counts=True)
        nxt = {int(a): int(b) for a, b in e[n[inv.reshape(-1)] == 1]}
        out = []
        while nxt:
            a, b = next(iter(nxt.items()))
            loop = [a]
            del nxt[a]
            while b != loop[0] and b in nxt:
                loop.append(b)
                b = nxt.pop(b)
            out.append(np.array(loop))
        return out

    def tidy(self, gap, where=None):
        """Merge neighbours closer than `gap` along the open edges."""
        to = np.arange(len(self.V))
        for loop in self.loops():
            if len(loop) < 8 or (where is not None and not where(self.V[loop]).mean() > 0.5):
                continue
            last = loop[0]
            for v in loop[1:]:
                if mag(self.V[v] - self.V[last]) < gap or (v == loop[-1] and mag(self.V[v] - self.V[loop[0]]) < gap * .6):
                    to[v] = last
                else:
                    last = v
        self.T = to[self.T]
        ok = (self.T[:, 0] != self.T[:, 1]) & (self.T[:, 1] != self.T[:, 2]) & (self.T[:, 2] != self.T[:, 0])
        _, inv, n = np.unique(np.sort(self.T, 1), axis=0, return_inverse=True, return_counts=True)
        return self.keep(ok & (n[inv.reshape(-1)] == 1))         # two faces on the same three points cancel out

    def hem(self, thick=0.006, deep=0.02, where=None, roll=0.6, tag=None, rings=2, gap=0.012):
        """Give the open edges a rounded, folded-in rim. where(points) picks the loops."""
        self.tidy(gap, where)
        first = len(self.T)
        for loop in self.loops():
            if len(loop) < 4 or (where is not None and not where(self.V[loop]).mean() > 0.5):
                continue
            P = self.V[loop]
            n = np.zeros((len(self.V), 3))
            for i in range(3):
                np.add.at(n, self.T[:first, i], self.N[:first, i])
            n = unit(n[loop])
            t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
            out = unit(np.cross(t, n))
            out = unit(out + np.roll(out, 1, 0) + np.roll(out, -1, 0))
            r = thick * roll
            prof = [(-0.3 * thick, r * 0.85, 0.55), (-0.75 * thick, r * 0.8, -0.35), (-thick, 0.0, -1.0), (-thick * 1.1, -deep, -1.0)]
            if rings == 2:
                prof = [(-0.45 * thick, r * 0.8, 0.3), (-thick, -0.1 * thick, -1.0), (-thick * 1.1, -deep, -1.0)]
            prev, pn = loop, n
            for a, b, c in prof:
                Q = P + n * a + out * b
                qn = unit(n * c + out * math.sqrt(max(0, 1 - c * c)))
                idx = len(self.V) + np.arange(len(loop))
                self.V = np.vstack([self.V, Q])
                self.lock = np.concatenate([self.lock, np.ones(len(Q), bool)])
                j = (np.arange(len(loop)) + 1) % len(loop)
                T = np.vstack([np.stack([prev[j], prev, idx], 1), np.stack([prev[j], idx, idx[j]], 1)])
                N = np.concatenate([np.stack([pn[j], pn, qn], 1), np.stack([pn[j], qn, qn[j]], 1)])
                self._append(T, N, tag)
                prev, pn = idx, qn
        return self

    def _append(self, T, N, tag=None):
        m = len(T)
        src = self.T
        near = np.full(len(self.V), -1)
        near[src.ravel()] = np.repeat(np.arange(len(src)), 3)
        p = near[T].max(1)
        self.T = np.vstack([self.T, T])
        self.N = np.concatenate([self.N, N])
        self.C = np.concatenate([self.C, np.repeat(self.C[p].mean(1, keepdims=True), 3, 1)])
        self.tag = np.concatenate([self.tag, self.tag[p] if tag is None else np.full(m, tag)])
        self.mat = np.concatenate([self.mat, self.mat[p]])

    def emboss(self, g, height, bevel=0.003, tag=None, under=None):
        """Raise (or press in, if height < 0) the region g < 0, with a soft edge. Returns its face mask."""
        self.cut(g)
        inner = self.cut(lambda P: g(P) + bevel)
        d = g(self.V)
        n = np.zeros((len(self.V), 3))
        for i in range(3):
            np.add.at(n, self.T[:, i], self.N[:, i])
        n = unit(n)
        q = gradient(g, self.V)
        q = unit(q - n * np.einsum("ij,ij->i", q, n)[:, None])
        md = d[self.T].mean(1)
        inside = md < 0
        wall = inside & ~inner
        lift = np.clip(-d / bevel, 0, 1)
        lift[lift > 0.9] = 1
        lift[lift < 0.1] = 0
        self.V = self.V + n * (height * lift)[:, None]
        s = 1 if height > 0 else -1
        w = lift[self.T[wall]][..., None]
        nn, qq = n[self.T[wall]], q[self.T[wall]] * s
        self.N[wall] = unit(nn * (0.35 + 0.65 * w) + qq * (0.95 - 0.35 * w))
        if tag is not None:
            self.tag[inside] = tag
        return inside

    # -- placing

    def mirror(self):
        p = Part.__new__(Part)
        s = np.array((-1.0, 1, 1))
        p.V, p.T, p.f = self.V * s, self.T[:, ::-1].copy(), None
        p.tag, p.mat, p.lock = self.tag.copy(), self.mat.copy(), self.lock.copy()
        p.N, p.C = self.N[:, ::-1] * s, self.C[:, ::-1].copy()
        p.W = None if self.W is None else self.W[:, swap_sides()]
        p.K = {k: v * s for k, v in self.K.items()}
        return p

    def move(self, R=None, t=(0, 0, 0), scale=1.0):
        R = np.eye(3) if R is None else R
        self.V = self.V * scale @ R.T + np.asarray(t, float)
        self.N = self.N @ R.T
        self.f = None
        return self

    def tris(self):
        return len(self.T)


def merge(parts):
    parts = [p for p in parts if p is not None and len(p.T)]
    out, n = Part.__new__(Part), 0
    T = []
    for p in parts:
        T.append(p.T + n)
        n += len(p.V)
    out.T, out.f = np.vstack(T), None
    for k in ("V", "N", "C", "tag", "mat", "lock"):
        setattr(out, k, np.concatenate([getattr(p, k) for p in parts]))
    out.W = np.concatenate([p.W for p in parts]) if all(p.W is not None for p in parts) else None
    keys = sorted({k for p in parts for k in p.K})
    out.K = {k: np.concatenate([p.K.get(k, np.zeros_like(p.V)) for p in parts]) for k in keys}
    # drop faces that repeat a point or another face
    s = np.sort(out.T, 1)
    ok = (s[:, 0] != s[:, 1]) & (s[:, 1] != s[:, 2])
    first = np.zeros(len(s), bool)
    first[np.unique(s, axis=0, return_index=True)[1]] = True
    ok &= first
    out.T, out.N, out.C, out.tag, out.mat = out.T[ok], out.N[ok], out.C[ok], out.tag[ok], out.mat[ok]
    return out


BONES = ["root", "pelvis", "spine_01", "spine_02", "neck", "head", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
         "thigh_l", "calf_l", "foot_l", "thigh_r", "calf_r", "foot_r"]
BI = {b: i for i, b in enumerate(BONES)}


def swap_sides():
    return [BI[b[:-1] + {"l": "r", "r": "l"}[b[-1]]] if b[-2:] in ("_l", "_r") else BI[b] for b in BONES]


# ---------------------------------------------------------------- shapes made directly from points

def grid(P, wrap=False, mat="LL_Cloth", ends=False, C=None, drop=True):
    """Skin a table of points P[row][column]. wrap joins the last column to the first; ends closes the first and
    last rows; C is a colour for every point. Faces point away from the shape's middle when it is closed."""
    P = np.asarray(P, float)
    r, c = P.shape[:2]
    V = P.reshape(-1, 3)
    i = np.arange(r * c).reshape(r, c)
    j = np.roll(i, -1, 1) if wrap else i[:, 1:]
    k = i if wrap else i[:, :-1]
    a, b, d, e = k[:-1], j[:-1], j[1:], k[1:]
    T = np.vstack([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, e], -1).reshape(-1, 3)])
    if wrap:
        V = np.vstack([V, P[0].mean(0), P[-1].mean(0)])
        n = r * c
        caps = np.vstack([np.stack([j[0], k[0], np.full(c, n)], 1), np.stack([k[-1], j[-1], np.full(c, n + 1)], 1)])
        p = V[np.vstack([T, caps])]
        inward = np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() < 0
        T = np.vstack([T, caps]) if ends else T
        T = T[:, ::-1] if inward else T
        V = V if ends else V[:n]
    if drop:
        T = T[area(V, T) > 1e-13]
    part = Part(V, T, None, mat)
    if C is not None:
        C = np.asarray(C, float).reshape(-1, 3)
        part.C = (C if len(C) == len(V) else np.vstack([C, C[:c].mean(0), C[-c:].mean(0)]))[T]
    return part


def area(V, T):
    p = V[T]
    return mag(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]))


def ring(n, a=1.0, b=1.0, square=2.0):
    """n points round an ellipse (or a rounded rectangle when square > 2)."""
    t = np.arange(n) * math.tau / n
    c, s = np.cos(t), np.sin(t)
    return np.stack([a * np.sign(c) * np.abs(c) ** (2 / square), b * np.sign(s) * np.abs(s) ** (2 / square)], 1)


def frames(P, up):
    """Tangent, side and up along a path. up: one direction, or one per point."""
    t = unit(np.gradient(P, axis=0))
    u = np.broadcast_to(np.asarray(up, float), P.shape)
    u = unit(u - t * np.einsum("ij,ij->i", u, t)[:, None])
    return t, np.cross(t, u), u


def strap(path, up, width, thick, sides=8, square=3.0, mat="LL_Cloth", ends=True):
    """A flat band along a path. width and thick may vary along it."""
    P = np.asarray(path, float)
    t, s, u = frames(P, up)
    w, h = np.broadcast_to(width, len(P)), np.broadcast_to(thick, len(P))
    r = ring(sides, 0.5, 0.5, square)
    return grid(P[:, None] + s[:, None] * (r[None, :, :1] * w[:, None, None]) + u[:, None] * (r[None, :, 1:] * h[:, None, None]),     wrap=True, mat=mat, ends=ends)


def tube(path, radius, sides=8, mat="LL_Cloth", ends=True, up=None):
    P = np.asarray(path, float)
    up = up if up is not None else (UP if abs(unit(P[-1] - P[0])[2]) < 0.9 else V3(0, -1, 0))
    return strap(P, up, 2 * np.asarray(radius), 2 * np.asarray(radius), sides, 2.0, mat, ends)


def disc(c, normal, r, thick, sides=10, mat="LL_Gloss", dome=0.35):
    """A small button or badge facing `normal`."""
    n = unit(normal)
    a = unit(np.cross(n, UP if abs(n[2]) < 0.9 else V3(1, 0, 0)))
    b = np.cross(n, a)
    e = ring(sides)
    rows = []
    for k, h in ((1.0, -0.5), (1.0, 1 - dome), (0.82, 1.0)):
        rows.append(np.asarray(c) + (e[:, :1] * a + e[:, 1:] * b) * r * k + n * thick * h)
    return grid(rows, wrap=True, mat=mat, ends=True).crease(50)


# ---------------------------------------------------------------- into Blender

def to_object(part, name):
    """Build the Blender mesh: colours, normals, materials (weights and shape keys are added by the rig)."""
    used = np.unique(part.mat)
    me = to_mesh(name, part.V, part.T)
    for i in used:
        me.materials.append(ll.material(MATS[i]))
    me.polygons.foreach_set("material_index", np.searchsorted(used, part.mat).astype(np.int32))
    at = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
    c = np.ones((len(part.T) * 3, 4), np.float32)
    c[:, :3] = np.clip(part.C.reshape(-1, 3), 0, 1)
    at.data.foreach_set("color", c.ravel())
    me.color_attributes.active_color = at
    me.polygons.foreach_set("use_smooth", np.ones(len(part.T), bool))
    me.normals_split_custom_set(unit(part.N.reshape(-1, 3)).astype(np.float32))
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- looking at the work

def view(name, objs, size=(1500, 900), at=None, span=None, angle=0.0, height=0.08, lens=70, floor=True, bg="D9D3C4"):
    """Render objects as they stand. at: what to look at; span: how many metres tall the picture is there."""
    from mathutils import Vector
    sc = bpy.context.scene
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in objs:
        c = np.array([o.matrix_world @ Vector(v) for v in o.bound_box])
        lo, hi = np.minimum(lo, c.min(0)), np.maximum(hi, c.max(0))
    at = (lo + hi) / 2 if at is None else np.asarray(at, float)
    if span is None:
        span = max((hi - lo)[2] * 1.08, (hi - lo)[0] * 1.05 * size[1] / size[0])
    made = []
    if floor:
        s = 30
        made.append(ll.mesh("_floor", [(-s, -s, lo[2] - 0.001), (s, -s, lo[2] - 0.001), (s, s, lo[2] - 0.001), (-s, s, lo[2] - 0.001)], [(0, 1, 2, 3)], bg))
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height, cam.data.clip_end = lens, "VERTICAL", 24, 200
    a = math.radians(angle)
    d = unit((math.sin(a), -math.cos(a), height))
    cam.location = at + d * (span / 2 / (12 / lens))
    cam.rotation_euler = (Vector(at) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 3.6, math.radians(6), (1.0, 0.94, 0.85)
    sun.rotation_euler = (math.radians(46), math.radians(6), math.radians(34))
    for o in (cam, sun):
        bpy.context.collection.objects.link(o)
        made.append(o)
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    b = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
    b.inputs["Color"].default_value, b.inputs["Strength"].default_value = (0.72, 0.82, 0.95, 1), 0.85
    sc.camera, sc.render.engine = cam, "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    ll.PREVIEWS.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(ll.PREVIEWS / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    for o in made:
        bpy.data.objects.remove(o, do_unlink=True)
    print("PREVIEW", sc.render.filepath, flush=True)
