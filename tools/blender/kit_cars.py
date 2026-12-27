"""Cars, taxi, van and lorry cab: one body engine that turns a side view into a rounded shell with doors that open.

A body is drawn from the side as a silhouette in (y, z). Two skins share that line: `Side` (each flank, whose edge
rolls over in a true quarter round) and `Over` (nose, bonnet, windscreen, roof and tail, one strip from bumper to bumper).
Panels, glass and lamps are flat outlines on those skins. Front is -Y; the driver sits on the right (-X).
"""
import math
import sys

import kit_skin as S
import kit_util as K
import ll
import numpy as np
from mathutils import Vector

FRIT, RUBBER = "25282E", ll.mix("charcoal", "asphalt", 0.25)
GLASS = ll.mix("glass", "sea", 0.12)
LAMP, LENS, RED = ll.mix("sun", "white", 0.75), ll.mix("sky", "white", 0.45), "8F1D1A"
DRAFT = "--draft" in sys.argv


def thin_out(path, eps=0.0018):
    """Drop points that a straight line would miss by less than eps."""
    if len(path) < 3:
        return path
    a, b = Vector(path[0]), Vector(path[-1])
    d = (b - a).normalized()
    far = [abs((Vector(p) - a).cross(d)) for p in path]
    k = max(range(len(path)), key=lambda i: far[i])
    return [path[0], path[-1]] if far[k] < eps else thin_out(path[:k + 1], eps)[:-1] + thin_out(path[k:], eps)


def soft(points, ys=(), zs=()):
    """An open path with rounded corners, plus a point wherever it crosses the given heights and lengths."""
    n = len(points)
    path = thin_out(K.round_poly([(*p[:2], (p[2] if len(p) > 2 else 0.06) if 0 < i < n - 1 else 0) for i, p in enumerate(points)], 0.06, 3))
    out = [path[0]]
    for a, b in zip(path, path[1:]):
        L = math.dist(a, b)
        ks = sorted((v - a[i]) / (b[i] - a[i]) for i, vs in ((0, ys), (1, zs)) for v in vs if abs(b[i] - a[i]) > 1e-6)
        last = 0.0
        for k in ks:
            if k * L > 0.004 and (1 - k) * L > 0.004 and (k - last) * L > 0.004:
                out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
                last = k
        out.append(b)
    return out


class Body:
    def __init__(self, sil, width, belt, r=0.10, front=(0.75, 0.15), back=(0.65, 0.10), barrel=0.035, tumble=0.36, bow=(0.13, 0.07), crown=0.030, mid=0.56, foot=0.20):
        self.sil, self.W, self.belt, self.r, self.front, self.back = [Vector(p[:2]) for p in sil], width, belt, r, front, back
        self.barrel, self.tumble, self.bow, self.crown, self.mid, self.foot = barrel, tumble, bow, crown, mid, foot
        self.y0, self.y1 = min(p.x for p in self.sil), max(p.x for p in self.sil)
        self.ts = [0.0]
        for a, b in zip(self.sil, self.sil[1:]):
            self.ts.append(self.ts[-1] + (b - a).length)
        self.ref = width / 2 - r
        d = [(b - a).normalized() for a, b in zip(self.sil, self.sil[1:])]
        t = [d[0]] + [(a + b).normalized() for a, b in zip(d, d[1:])] + [d[-1]]
        self.nrm = [Vector((-q.y, q.x)) for q in t]                      # outwards: forwards at the nose, up on the roof

    def half(self, y, z):
        """Half the width at a point of the side view, before the edge rolls over."""
        a, e = self.front
        x = self.W / 2 - e * max(0.0, 1 - (y - self.y0) / a) ** 2.2
        a, e = self.back
        x -= e * max(0.0, 1 - (self.y1 - y) / a) ** 2.2
        k = min(z, self.belt)
        x -= self.barrel * ((k - self.mid) / (self.belt - self.foot) * 1.6) ** 2
        up = z - self.belt
        return x - self.tumble * (math.sqrt(up * up + 0.0016) + up) / 2

    def near(self, y, z):
        """Closest point of the silhouette: (distance, t, outward direction in the side view)."""
        p, best = Vector((y, z)), None
        for i, (a, b) in enumerate(zip(self.sil, self.sil[1:])):
            ab = b - a
            k = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
            d = (p - (a + ab * k)).length
            if best is None or d < best[0]:
                best = (d, self.ts[i] + ab.length * k, i, k)
        d, t, i, k = best
        return d, t, self.nrm[i].lerp(self.nrm[i + 1], k).normalized()

    def t(self, y, z):
        return self.near(y, z)[1]

    def snap(self, t):
        return min(self.ts, key=lambda q: abs(q - t))

    def height_t(self, z, back=False):
        """Where the nose (or tail) reaches height z."""
        middle = (self.y0 + self.y1) / 2
        q = sorted((p.y, t) for p, t in zip(self.sil, self.ts) if (p.x > middle) == back and p.y < self.belt + 0.04)
        return float(np.interp(z, *zip(*q)))

    def on(self, t):
        """Point and outward normal of the silhouette at arc length t."""
        t = max(0.0, min(self.ts[-1], t))
        i = max(0, min(len(self.ts) - 2, int(np.searchsorted(self.ts, t, side="right")) - 1))
        k = (t - self.ts[i]) / (self.ts[i + 1] - self.ts[i])
        return self.sil[i].lerp(self.sil[i + 1], k), self.nrm[i].lerp(self.nrm[i + 1], k).normalized()

    def bulge(self, t):
        """How far the middle of the strip stands out from its edges: a lot at the nose, a little on the roof."""
        p, n = self.on(t)
        ahead, behind = max(0.0, -n.x) ** 1.5, max(0.0, n.x) ** 1.5
        low = max(0.0, 1 - max(0, p.y - self.belt) / 0.15) if p.y > self.belt else 1.0
        return self.crown + self.bow[0] * ahead * (0.35 + 0.65 * low) + self.bow[1] * behind * (0.35 + 0.65 * low)

    def edge_x(self, t):
        p, _ = self.on(t)
        return self.half(p.x, p.y) - self.r


class Side(S.Skin):
    """One flank, drawn as (sign * y, z)."""

    def __init__(self, body, sign):
        self.b, self.s = body, sign

    def point(self, s, v):
        y, b = self.s * s, self.b
        q = b.r - min(b.near(y, v)[0], b.r)
        return Vector((self.s * (b.half(y, v) - (b.r - math.sqrt(max(0.0, b.r * b.r - q * q)))), y, v))

    def frame(self, s, v, e=1e-3):
        y, b = self.s * s, self.b
        p = self.point(s, v)
        dy, dz = (b.half(y + e, v) - b.half(y - e, v)) / (2 * e), (b.half(y, v + e) - b.half(y, v - e)) / (2 * e)
        n = Vector((self.s, -dy, -dz)).normalized()
        d, t, out = b.near(y, v)
        if d < b.r:
            c = (b.r - d) / b.r
            lean = min(0.6, 2 * b.bulge(t) / b.ref)
            edge = (Vector((0, out.x, out.y)) + Vector((self.s, 0, 0)) * lean).normalized()
            n = (n * math.sqrt(max(0.0, 1 - c * c)) + edge * c).normalized()
        return p, n, Vector((0, self.s, 0)), Vector((0, 0, 1))

    def m(self, loop):
        """An outline given in (y, z), turned to this flank's own coordinates."""
        return K.ccw([(self.s * p[0], p[1]) for p in loop])


class Over(S.Skin):
    """The strip over the car, drawn as (x, distance along the silhouette)."""

    def __init__(self, body):
        self.b = body

    def point(self, s, v):
        b = self.b
        p, n = b.on(v)
        q = s / b.ref
        k = b.bulge(v) * (1 - q * q)
        return Vector((q * b.edge_x(v), p.x + n.x * k, p.y + n.y * k))

    def frame(self, s, v, e=3e-3):
        p = self.point(s, v)
        lo, hi = max(0.0, v - e), min(self.b.ts[-1], v + e)
        ds = (self.point(s + e, v) - self.point(s - e, v)) / (2 * e)
        _, n2 = self.b.on(v)
        tan = Vector((0, n2.y, -n2.x))
        dv = tan if hi - lo < 1e-9 else tan * 0.75 + ((self.point(s, hi) - self.point(s, lo)) / (hi - lo)) * 0.25
        return p, ds.cross(dv).normalized(), ds, dv


# ---------------------------------------------------------------- outlines in the side view

def grow(loop, d):
    return K.offset_loop(K.ccw(loop), d)


def arch(y, r, zc, foot, n=10):
    """The top of a wheel arch, front to back."""
    a0 = math.asin(max(-1, min(1, (zc - foot) / r)))
    return [(y - r * math.cos(a), zc + r * math.sin(a)) for a in (-a0 + (math.pi + 2 * a0) * i / n for i in range(n + 1))]


def door(win, front, low, rear=None, wheel=None, nose=None, frame=0.045):
    """A door that carries its window: the frame follows the glass, the skirt drops to `low`.

    front, rear: y of the skirt's two bottom corners. wheel = (axle y, axle height, radius) curves the rear edge round the
    back arch; nose does the same for the front edge when the driver sits over the front wheel.
    """
    g = grow(win, frame)
    cut = min(p[1] for p in win) + 0.012
    n = len(g)
    k = next(i for i in range(n) if g[i - 1][1] <= cut < g[i][1])
    top = [g[(k + i) % n] for i in range(n)]
    top = top[:next(i for i, p in enumerate(top) if p[1] <= cut)]
    a, b = g[k - 1], top[0]
    r = (cut - a[1]) / (b[1] - a[1])
    back = (a[0] + (b[0] - a[0]) * r, cut)
    a, b = top[-1], g[(k + len(top)) % n]
    r = (cut - a[1]) / (b[1] - a[1])
    ahead = (a[0] + (b[0] - a[0]) * r, cut)
    lower = [(front, cut - 0.22, 0.15), (front, low, 0.06)] if abs(front - ahead[0]) > 0.02 else [(front, low, 0.06)]
    if nose:
        y, z, R = nose
        a0, a1 = math.asin((low - z) / R), math.acos(max(-0.95, min(1, (front - y) / R)))
        lower = [(y + R * math.cos(q), z + R * math.sin(q), 0.0) for q in (a1 + (a0 - a1) * i / 7 for i in range(8))]
        lower[0], lower[-1] = (*lower[0][:2], 0.05), (*lower[-1][:2], 0.03)
    if wheel:
        y, z, R = wheel
        a0, a1 = math.asin((low - z) / R), math.acos(max(0.05, min(1, (y - back[0] + 0.03) / R)))
        curve = [(y - R * math.cos(q), z + R * math.sin(q), 0.0) for q in (a0 + (a1 - a0) * i / 5 for i in range(6))]
        lower += [(*curve[0][:2], 0.04)] + curve[1:]
    else:
        lower += [(rear, low, 0.05)]
    return K.round_poly([(*p, 0) for p in top] + [(*ahead, 0.03)] + lower + [(*back, 0.03)], 0.05, 3)


# ---------------------------------------------------------------- wheels

def road_wheel(name, r, w, x, y, side, rim=None, spokes=5, dish=0.035, hub="steel"):
    """A light alloy wheel (260 triangles) with its origin on the axle."""
    rim = rim or ll.mix("steel", "white", 0.45)
    R, sides = r * 0.69, spokes * 4
    prof = [(r * 0.90, 0.0), (r, w * 0.12), (r, w * 0.84), (r * 0.955, w), (R * 1.02, w * 0.955), (R * 0.93, w * 0.91 - dish), (R * 0.30, w * 0.93 - dish * 0.4), (0, w * 0.96)]
    dark = ll.mix("charcoal", "steel", 0.20)
    o = K.lathe("wheel", prof, color=RUBBER, sides=sides, angle=40, colors=[RUBBER, K.dim(RUBBER, 0.86), RUBBER, RUBBER, rim, rim, hub])
    o.data.materials.append(ll.material("LL_Gloss"))
    at = o.data.color_attributes["Color"]
    for p in o.data.polygons:
        c = p.center
        q = math.hypot(c.x, c.y)
        if q < R * 0.99 and c.z > w * 0.4:
            p.material_index = 1
            if R * 0.32 < q < R * 0.86 and int((math.atan2(c.y, c.x) % math.tau) / (math.tau / sides)) % 4 in (1, 2):
                for li in p.loop_indices:
                    at.data[li].color = (*ll.rgb(dark), 1)
    o.name = o.data.name = name
    K.place(o, (-w / 2, 0, 0), (0, 90, 0))
    if side < 0:
        K.place(o, (0, 0, 0), (0, 0, 180))
    o.location = (x, y, r)
    return o


# ---------------------------------------------------------------- clean shading for painted panels

def shell(o, z0, z1):
    """Give outer panels their own smooth occlusion (darker near the road) instead of a baked, blotchy one."""
    c = K.rgba(o)
    c[:, 3] = 2 + 0.66 + 0.34 * K.smooth01((K.corner_points(o)[:, 2] - z0) / (z1 - z0))
    K.set_rgba(o, c)
    return o


def bake(o, distance=0.5, samples=36, floor=0.30):
    """Ambient occlusion for everything except the panels marked by shell()."""
    mine = K.rgba(o)[:, 3].copy()
    if not DRAFT:
        K.ao(o, distance=distance, samples=samples, floor=floor)
    c = K.rgba(o)
    c[mine > 1.5, 3] = mine[mine > 1.5] - 2
    K.set_rgba(o, c)
    return o


# ---------------------------------------------------------------- the car

def build_car(name, sil, width, belt, axles, wheel, paint, windows, doors, screens, faces, roof=None, arch_r=None, trim_low=0.33, body=None, extras=None, wheel_w=0.20, rim=None, seats=(-0.10, 0.80), handle_z=None, spokes=5, lower=None, slide=(), flank=(), roof_line=None, bulb=0.36):
    """Build one car. windows, doors: outlines in the side view. screens: (front, rear) as (y0, z0, y1, z1) on the silhouette.

    roof: a second colour from the waist up, or inside roof_line, an outline in the side view. bulb: how much of each
    headlamp glows; the rest is lens.
    """
    y_lo, y_hi = min(p[0] for p in sil), max(p[0] for p in sil)
    grid_y = [float(y) for y in np.linspace(y_lo + 0.40, y_hi - 0.40, 5)]
    grid_z = [0.56, belt - 0.14, belt + 0.01]
    b = Body(soft(sil, grid_y, grid_z + [trim_low, belt + 0.015]), width, belt, **(body or {}))
    foot, ar = b.sil[0].y, arch_r or wheel + 0.055
    solid, moving = [], []
    lower = lower or ll.mix("charcoal", "asphalt", 0.3)
    low_line = [(b.y0 - 0.2, 0.0), (b.y1 + 0.2, 0.0), (b.y1 + 0.2, trim_low), (b.y0 - 0.2, trim_low)]
    arches = [arch(y, ar, wheel, foot) for y in axles if b.y0 < y < b.y1]      # a lorry's rear axle is behind the cab
    outline = [tuple(p) for p in b.sil] + [q for a in arches[::-1] for q in a[::-1]]
    rolls = [K.offset_loop([tuple(p) for p in b.sil][::-1], -d, False)[::-1] for d in [b.r * (1 - math.cos(math.radians(k))) for k in (28, 58)] + [b.r]]
    two = [(roof_line or [(b.y0 - 1, belt + 0.015), (b.y1 + 1, belt + 0.015), (b.y1 + 1, 9), (b.y0 - 1, 9)], roof)] if roof else []
    z_shell = (foot, foot + 0.38)

    for sgn in (1, -1):
        sk = Side(b, sgn)
        m = sk.m
        dress = [(m(low_line), lower, "LL_Paint")] + [(m(q), c, "LL_Gloss") for q, c in list(two) + list(flank)]
        dress += [q for w in windows for q in ((m(grow(w, 0.026)), FRIT, "LL_Gloss"), (m(w), GLASS, "LL_Glass"))]
        ds = [m(d) for d in doors]
        cut = [[(sgn * p[0], p[1]) for p in ln] for ln in rolls]
        us = [sgn * y for y in grid_y]
        solid.append(shell(sk.sheet("flank", m(outline), ds, dress, us, grid_z, lines=cut, color=paint, mat="LL_Gloss"), *z_shell))
        for a in arches:
            q = [(sgn * p[0], p[1]) for p in (a if sgn > 0 else a[::-1])]
            solid.append(shell(sk.edge("lip", q[::-1], [(0.030, -0.001, 0), (0.008, -0.012, 40), (0.0, 0.05, 90)], lower, "LL_Paint", closed=False), *z_shell))
        for i, d in enumerate(ds):
            solid.append(sk.edge("jamb", d, [(0.0, 0.0, 60), (0.0, 0.075, 90)], K.dim(paint, 0.35), "LL_Gloss"))
            leaf = K.offset_loop(d, -0.006)
            mine = [w for w in windows if K.inside(tuple(np.mean([p[:2] for p in w], axis=0)), doors[i])]
            wear = [q for q in dress[:1 + len(two)]] + [q for w in mine for q in ((m(grow(w, 0.026)), FRIT, "LL_Gloss"), (m(w), GLASS, "LL_Glass"))] + [(m(q), c, "LL_Gloss") for q, c in flank]
            parts = [shell(sk.sheet("door", leaf, (), wear, us, grid_z, lines=cut, color=paint, mat="LL_Gloss"), *z_shell), sk.edge("door_rim", leaf, [(0.0, 0.0, 60), (0.0, 0.065, 90)], K.dim(paint, 0.6), "LL_Gloss", hole=False),
                     sk.sheet("door_in", leaf, (), [(m(w), GLASS, "LL_Glass") for w in mine], (), [belt - 0.03], depth=0.065, color=ll.mix("charcoal", "warm_grey", 0.35), flip=True)]
            ys = [p[0] for p in doors[i]]
            at_belt = [p[0] for p in doors[i] if belt - 0.25 < p[1] < belt + 0.12] or ys
            hz, hy = handle_z or belt - 0.105, max(at_belt) - 0.15
            if i in slide:
                hy = min(ys) + 0.13
            c, n, _, _ = sk.frame(sgn * hy, hz)
            parts.append(shell(K.place(K.slab("handle", (0.026, 0.150, 0.026), (0, 0, -0.013), ll.mix(paint, "white", 0.15), "LL_Gloss", r=0.009), c + n * 0.014), *z_shell))
            o = ll.join("door", parts)
            tag = f"door_{'fr'[i]}{'l' if sgn > 0 else 'r'}" if i not in slide else f"door_side_{'l' if sgn > 0 else 'r'}"
            hinge_y = min(ys) if i not in slide else (min(ys) + max(ys)) / 2
            hinge = sk.point(sgn * hinge_y, 0.62)
            moving.append((o, (hinge.x - sgn * 0.03, hinge_y, 0.62), tag))
        for a, y in zip(arches, axles):                         # dark wells behind the wheels
            x0, x1 = sgn * (width / 2 - 0.035), sgn * (width / 2 - 0.40)
            q = arch(y, ar + 0.02, wheel, foot, 8)
            vs = [(x0, *p) for p in q] + [(x1, *p) for p in q]
            n = len(q)
            fs = [(k, k + 1, n + k + 1, n + k) for k in range(n - 1)] + [tuple(range(n, 2 * n))]
            solid.append(ll.mesh("well", vs, fs if sgn < 0 else [f[::-1] for f in fs], K.dim(RUBBER, 0.6)))

    ov, T, R = Over(b), b.ts[-1], b.ref
    dress = []
    if roof:
        q0, q1 = b.snap(b.height_t(belt + 0.015)), b.snap(b.height_t(belt + 0.015, True)) if not roof_line else b.snap(b.t(*screens[1][2:]) + 0.05)
        dress.append(([(-R, q0), (R, q0), (R, q1), (-R, q1)], roof, "LL_Gloss"))
    f0, f1 = b.snap(b.height_t(trim_low)), b.snap(b.height_t(trim_low, True))
    dress += [([(-R, 0), (R, 0), (R, f0), (-R, f0)], lower, "LL_Paint"), ([(-R, f1), (R, f1), (R, T), (-R, T)], lower, "LL_Paint")]
    for y0, z0, y1, z1 in screens:
        q = K.rrect(-R * 0.93, b.t(y0, z0), R * 0.93, b.t(y1, z1), 0.10, 3)
        dress += [(grow(q, 0.030), FRIT, "LL_Gloss"), (q, GLASS, "LL_Glass")]
    dress += [(f(b, R), c, t) for f, c, t in faces.get("paint", ())]
    solid.append(shell(ov.sheet("over", [(-R, 0), (R, 0), (R, T), (-R, T)], (), dress, [-R * 0.84, -R * 0.45, 0, R * 0.45, R * 0.84], b.ts[1:-1], color=paint, mat="LL_Gloss"), *z_shell))
    lamps = {}
    for key, f, c in faces.get("lamps", ()):
        for sgn in (1, -1):
            q = K.ccw([(sgn * x, t) for x, t in f(b, R)])
            if key == "lamp_head":                             # a pale lens with the bulb inside it
                x0, x1, t0, t1 = min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q)
                solid.append(shell(ov.sheet("lens", q, (), (), [sgn * R * 0.6, sgn * R * 0.8], depth=-0.005, color=LENS, mat="LL_Gloss"), *z_shell))
                rr = min(x1 - x0, t1 - t0) * bulb
                q2 = K.circle(rr, 14, ((x0 + x1) / 2 - sgn * (x1 - x0 - t1 + t0) * 0.22, (t0 + t1) / 2))
                lamps.setdefault(key, []).append(ov.sheet(key, q2, (), (), depth=-0.0085, color=c, mat="LL_Emit"))
            else:
                lamps.setdefault(key, []).append(ov.sheet(key, q, (), (), [sgn * R * 0.6, sgn * R * 0.8], depth=-0.006, color=c, mat="LL_Emit"))
            solid.append(shell(ov.edge("lamp_ring", q, [(0.016, -0.001, 0), (-0.003, -0.009, 30)], FRIT, "LL_Gloss"), *z_shell))
    # underneath, and a simple cabin behind the doors
    dark = K.dim(RUBBER, 0.6)
    solid.append(ll.mesh("pan", [(-width / 2 + 0.10, b.y0 + 0.12, foot + 0.01), (width / 2 - 0.10, b.y0 + 0.12, foot + 0.01), (width / 2 - 0.10, b.y1 - 0.12, foot + 0.01), (-width / 2 + 0.10, b.y1 - 0.12, foot + 0.01)], [(3, 2, 1, 0)], dark))
    ys = [p[0] for d in doors for p in d]
    c0, c1, hx, fl, tp = min(ys) - 0.12, max(ys) + 0.10, width / 2 - 0.13, foot + 0.10, belt + 0.02
    tub, cloth = ll.mix("charcoal", "warm_grey", 0.25), ll.mix("warm_grey", "charcoal", 0.45)
    solid.append(ll.mesh("tub", [(-hx, c0, fl), (hx, c0, fl), (hx, c1, fl), (-hx, c1, fl), (-hx, c0, tp), (hx, c0, tp), (hx, c1, tp), (-hx, c1, tp)], [(0, 1, 2, 3), (1, 0, 4, 5), (3, 2, 6, 7)], tub))
    for k, y in enumerate(seats):
        for x, w in ((-0.37, 0.48), (0.37, 0.48)) if k == 0 else ((0.0, 1.26),):
            solid += [K.slab("seat", (w, 0.50, 0.20), (x, y, fl), cloth, "LL_Cloth", r=0.04), K.slab("seat_back", (w - 0.02, 0.13, 0.62), (x, y + 0.29, fl + 0.14), cloth, "LL_Cloth", r=0.04, rot=(-12, 0, 0), taper=(0.90, 0.8))]
    y = seats[0]
    solid += [K.slab("dash", (2 * hx - 0.02, 0.26, 0.30), (0, c0 + 0.14, belt - 0.30), tub, r=0), ll.tube("steer", [(-0.37 + 0.17 * math.cos(a), y - 0.44 + 0.05 * math.sin(a), belt - 0.04 + 0.165 * math.sin(a)) for a in (k * math.tau / 10 for k in range(10))], 0.014, "charcoal", "LL_Gloss", sides=4, closed=True), ll.tube("column", [(-0.37, y - 0.44, belt - 0.04), (-0.37, c0 + 0.2, belt - 0.16)], 0.025, "charcoal", sides=4, caps=False)]
    # mirrors
    my, mz = min(p[0] for p in windows[0]) + 0.16, belt + 0.075
    for sgn in (1, -1):
        c = Side(b, sgn).point(sgn * my, belt + 0.01)
        solid += [ll.tube("mirror_arm", [c, (c.x + sgn * 0.09, my - 0.03, mz)], 0.018, FRIT, "LL_Gloss", sides=5, caps=False), shell(K.slab("mirror", (0.17, 0.085, 0.115), (c.x + sgn * 0.155, my - 0.045, mz - 0.04), roof or paint, "LL_Gloss", r=0.030), *z_shell), K.decal("mirror_glass", K.rrect(-0.062, -0.038, 0.062, 0.038, 0.02, 2), (c.x + sgn * 0.155, my + 0.0, mz + 0.0175), ll.mix("sky", "white", 0.3), (90, 0, 180), "LL_Metal")]
    if extras:
        solid += extras(b, ov, {s: Side(b, s) for s in (1, -1)})
    out = [bake(K.grade(ll.join(name, solid), 0.93, 1.02, foot, belt))]
    out += [K.pivot(bake(o), p, tag) for o, p, tag in moving]
    out += [ll.join(k, v) for k, v in lamps.items()]
    x = width / 2 - wheel_w / 2 - 0.012
    for tag, sx, y in (("wheel_fl", 1, axles[0]), ("wheel_fr", -1, axles[0]), ("wheel_rl", 1, axles[1]), ("wheel_rr", -1, axles[1])):
        out.append(road_wheel(tag, wheel, wheel_w, sx * x, y, sx, rim, spokes))
    return out


# ---------------------------------------------------------------- faces shared by most cars

def band(z0, z1, x, r=0.03, back=False, smile=0.0):
    """A panel across the nose (or tail) between two heights."""
    def f(b, R):
        a, c = sorted((b.height_t(z0, back), b.height_t(z1, back)))
        return [(u, v + smile * (u / x) ** 2 * (-1 if back else 1)) for u, v in K.rrect(-x, a, x, c, min(r, (c - a) * 0.45), 3)]
    return f


def lamp(z0, z1, x0, x1, r=0.05, back=False, tilt=0.0):
    def f(b, R):
        a, c = sorted((b.height_t(z0, back), b.height_t(z1, back)))
        return [(u, v + tilt * (u - x0) / (x1 - x0)) for u, v in K.rrect(x0, a, x1, c, r, 3)]
    return f


def plates(front_z=0.42, back_z=0.62):
    """Blank number plates, white in front and yellow behind like the Loop bus. Black plates are the commoner style in
    Singapore, but a blank black plate disappears against the grille."""
    return [(band(front_z, front_z + 0.095, 0.235, 0.012), "white", "LL_Gloss"), (band(back_z, back_z + 0.095, 0.235, 0.012, True), "sun", "LL_Gloss")]
