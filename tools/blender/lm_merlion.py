"""The Merlion: a sculpture, so it is made of solids melted together instead of walls and windows."""
import math

import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import lm_kit as k
from lm_kit import Geo, TAU, mix, tone
from lm_model import Model

STONE, SHADE, DEEP = "F3EEE3", "D9D2C4", "ADA595"
# the fish body: height, centre, half-length and half-width of each slice
BODY = [(0.0, -.12, 1.78, 1.34), (.5, -.2, 1.64, 1.28), (1.2, -.4, 1.36, 1.17), (2.0, -.52, 1.2, 1.08), (2.9, -.56, 1.14, 1.03), (3.8, -.5, 1.13, 1.02), (4.7, -.38, 1.16, 1.03), (5.6, -.22, 1.14, 1.0), (6.5, -.05, .95, .92)]


def _slice(z):
    return [float(np.interp(z, [b[0] for b in BODY], [b[q] for b in BODY])) for q in (1, 2, 3)]


def _egg(f, c, r, tilt=0.0):
    with f.frame(Matrix.Translation(c) @ Matrix.Rotation(math.radians(-tilt), 4, "Y")):
        f.ball((0, 0, 0), 1.0, "white", scale=r, nu=18, nv=12)


def _drop(w, c, r):
    x, y, z = c
    w.add([(x + r, y, z), (x, y + r, z), (x - r, y, z), (x, y - r, z), (x, y, z + r), (x, y, z - r)],
          [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)], "F6FBFC", "LL_Water", True)


def _statue(g):
    """In its own frame: it looks along +X and stands on z = 0, 8.6 m tall."""
    f = Geo(62)
    f.loft([[(cx + rx * math.cos(t), ry * math.sin(t), z) for t in (TAU * q / 30 for q in range(30))] for z, cx, rx, ry in BODY], "white", cap0="white", cap1="white")
    tail = k.spline([(0, 0, .75), (.95, 0, .55), (1.6, 0, .9), (1.88, 0, 1.6), (1.84, 0, 2.4), (1.66, 0, 3.2), (1.6, 0, 3.85), (1.74, 0, 4.4)], 28)
    girth = [float(np.interp(i, (0, 7, 12, 18, 23, 27), (.98, .9, .78, .6, .46, .36))) for i in range(28)]
    f.tube(tail, girth, "white", sides=16)
    for y in (-1, 1):                                              # the tail opens into two lobes under the chin
        f.tube([(1.68, .1 * y, 4.1), (1.84, .42 * y, 4.62), (2.1, .74 * y, 5.02), (2.42, .92 * y, 5.28)], [.34, .42, .3, .06], "white", sides=10, flat=.55)
        f.tube([(1.66, .06 * y, 4.1), (1.62, .28 * y, 4.75), (1.74, .44 * y, 5.3)], [.28, .3, .06], "white", sides=8, flat=.6)
    _egg(f, (0, 0, 7.58), (1.22, 1.12, 1.02))                      # skull
    _egg(f, (.72, 0, 7.98), (.72, .7, .42), -22)                   # forehead
    _egg(f, (1.3, 0, 7.74), (.76, .43, .3), -13)                   # bridge of the nose
    _egg(f, (1.42, 0, 7.32), (.76, .7, .42), -2)                   # muzzle
    _egg(f, (2.0, 0, 7.5), (.23, .47, .25))                        # nose
    _egg(f, (1.12, 0, 6.14), (.7, .5, .2), 4)                      # lower jaw
    _egg(f, (1.68, 0, 6.12), (.25, .35, .27))
    _egg(f, (.35, 0, 5.9), (.85, .86, .9))                         # throat
    for y in (-1, 1):
        _egg(f, (1.68, .29 * y, 7.08), (.42, .35, .27))            # upper lip
        _egg(f, (.82, .7 * y, 7.1), (.56, .42, .58))               # cheek
        _egg(f, (.86, .56 * y, 8.0), (.5, .42, .15), -16)          # brow
        _egg(f, (.6, .56 * y, 6.45), (.5, .25, .48))               # corner of the jaw
        _egg(f, (.3, .98 * y, 8.2), (.19, .13, .33), -8)           # ear
    V, F = k.fuse(f, .058, 3, .5)
    def gape(p):                                                   # how far inside the open mouth a point is, 0 to 1
        return k.smoothstep(6.3, 6.4, p[2]) * k.smoothstep(6.94, 6.84, p[2]) * k.smoothstep(.25, .7, p[0]) * k.smoothstep(1.62, 1.45, p[0]) * k.smoothstep(.56, .44, abs(p[1]))
    g.add(V, F, lambda p: mix(mix(SHADE, STONE, .35 + .65 * k.smoothstep(-.5, 5, p[2])), "5C3E3A", gape(p)), "LL_Paint", True)
    skin = BVHTree.FromPolygons(V, F)

    def on(y, z, turn=0.0, x=.5):
        """Where a line through (x, y, z), seen from `turn` degrees to the side, meets the face; and the way it looks."""
        d = Vector((math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0))
        hit = skin.ray_cast(Vector((x, y, z)) + d * 4, -d)
        return (hit[0] or Vector((1.2, y, z))), d
    for y in (-1, 1):
        h, d = on(.53 * y, 7.72, 30 * y, 1.0)                      # deep-set eyes under heavy lids
        side = Vector((-d.y, d.x, 0))
        c = h - d * .06
        g.ball(tuple(c), .175, "F6F2E9", "LL_Gloss", nu=14, nv=9)
        g.ball(tuple(c + d * .105), .092, "3B4046", "LL_Gloss", nu=12, nv=8)
        for lid, lift in (((25, 155), .035), ((205, 335), -.02)):
            g.tube([c + d * (.1 if q in (0, 8) else .14) + (side * math.cos(a) + Vector((0, 0, 1)) * math.sin(a)) * .195 + Vector((0, 0, lift)) for q, a in ((q, math.radians(lid[0] + (lid[1] - lid[0]) * q / 8)) for q in range(9))],
                   [.02, .045, .06, .068, .07, .068, .06, .045, .02], STONE, sides=7)
        h, d = on(.2 * y, 7.4, 22 * y, 2.0)                        # nostrils
        g.ball(tuple(h - d * .03), .085, "57483F", scale=(.7, 1, .8), nu=10, nv=6)
        for q in range(4):                                         # whisker lines
            a, da = on((.52 + .02 * q) * y, 7.3 - .085 * q, 38 * y)
            b, db = on((.66 + .03 * q) * y, 7.35 - .12 * q, 62 * y)
            g.tube([a + da * .005, (a + b) / 2 + (da + db) * .03, b + db * .005], [.012, .026, .01], STONE, sides=5)
        g.tube([(1.7, .33 * y, 6.98), (1.72, .32 * y, 6.8), (1.69, .31 * y, 6.52)], [.085, .07, .012], "F8F4EA", sides=7)     # fangs
        g.tube([(1.62, .27 * y, 6.3), (1.64, .27 * y, 6.44), (1.63, .26 * y, 6.62)], [.075, .06, .012], "F8F4EA", sides=7)
    for q in range(5):                                             # and the small front teeth
        y = (q - 2) * .105
        g.box((1.88 - abs(y) * .35, y, 6.76), (.09, .095, .14), "F8F4EA", bottom=True)
        g.box((1.76 - abs(y) * .3, y, 6.32), (.09, .095, .11), "F8F4EA")
    g.tube([(.7, 0, 6.62), (1.5, 0, 6.68)], .11, "C9C0AF", sides=10)                                                          # the fountain's pipe

    # the mane: two tiers of long, deep-grooved locks that sweep back from the brow and kick out at their points
    def tier(prof, front, locks, shift, dip, inner):
        S, T, rows = locks * 8, 24, []
        lane = []
        for i in range(S + 1):
            a = -1 + 2 * i / S
            u = ((i / 8 + shift) % 1) * 2 - 1
            lane.append(abs(u))
            ridge, line = 1 - abs(u) ** 2.4, []
            for j in range(T + 1):
                t = j / T
                r, z = (float(np.interp(t, [p[0] for p in prof], [p[q] for p in prof])) for q in (1, 2))
                F0 = float(np.interp(t, [p[0] for p in front], [p[1] for p in front]))
                A = math.radians(180 + a * (180 - F0))
                r += .13 * ridge * k.smoothstep(.04, .35, t) + .05 * ridge * t
                z += dip * abs(u) ** 1.4 * k.smoothstep(.55, 1, t)
                line.append((-.06 + r * 1.05 * math.cos(A), r * .98 * math.sin(A), z))
            tip = Vector(line[-1])
            axis = Vector((-.06, 0, 0))
            for back, up in ((.1, .02), (.24, .2), (.34, .7)):       # turn under at the ends, so the locks have a thickness
                o = Vector((tip.x, tip.y, 0)) - axis
                line.append(tuple(axis + o * (1 - back / o.length) + Vector((0, 0, tip.z + up))))
            rows.append(line)
        g.grid(rows, None, "LL_Paint", True, flip=True, cell=lambda i, j: mix(DEEP, STONE, 1 - .85 * max(lane[i], lane[i + 1]) ** 7) if j < T else (SHADE if j < T + 1 else DEEP))
    tier([(0, .9, 7.2), (.25, 1.3, 6.7), (.55, 1.32, 5.9), (.8, 1.34, 5.2), (.93, 1.42, 4.8), (1, 1.6, 4.5)], [(0, 74), (.4, 60), (1, 38)], 9, .5, .5, True)
    tier([(0, .12, 8.66), (.1, .62, 8.6), (.22, 1.02, 8.32), (.36, 1.27, 7.82), (.55, 1.36, 7.1), (.75, 1.4, 6.45), (.9, 1.5, 6.02), (1, 1.72, 5.72)], [(0, 104), (.22, 96), (.4, 84), (.7, 66), (1, 56)], 9, 0, .48, False)

    # porcelain scales, row over row
    row, z = 0, 4.95
    while z > .25:
        cx, rx, ry = _slice(z)
        for j in range(18):
            a = TAU * (j + .5 * (row % 2)) / 18
            if math.cos(a) > .42 and z < 4.4:                      # the tail and its fins cover the front
                continue
            n = Vector((math.cos(a) / rx, math.sin(a) / ry, 0)).normalized()
            t = Vector((-n.y, n.x, 0))
            o = Vector((cx + rx * math.cos(a), ry * math.sin(a), z))
            w, h = .175 * (rx + ry), .54
            rim = [o + n * (.03 + .11 * -v) + t * (u * w * .72) + Vector((0, 0, v * h)) for u, v in ((-1, 0), (-.98, -.45), (-.62, -.85), (0, -1), (.62, -.85), (.98, -.45), (1, 0))]
            ribs = [o + n * .15 + t * (u * w * .4) + Vector((0, 0, -.42 * h)) for u in (0,)]
            g.add([o - n * .05 + Vector((0, 0, .12)), *rim, ribs[0]], [(8, q, q + 1) for q in range(1, 7)] + [(8, 7, 0), (8, 0, 1)],
                  lambda p, zz=z, hh=h: mix("CBC4B4", "F8F5EC", k.smoothstep(zz + .1, zz - hh, p[2])), "LL_Gloss", True)
        z -= .38
        row += 1
    for i in range(7, 24, 2):                                      # smaller ones down the outside of the tail
        c, d, r = Vector(tail[i]), (Vector(tail[i + 1]) - Vector(tail[i - 1])).normalized(), girth[i]
        s = Vector((0, 1, 0))
        u = d.cross(s)
        for j in range(9):
            a = TAU * (j + .5 * (i // 2 % 2)) / 9
            n = s * math.cos(a) + u * math.sin(a)
            if n.x < -.35:
                continue
            tt, o = d.cross(n), c + n * r
            rim = [o + n * (.02 + .07 * -v) + tt * (q * r * .36) - d * (-v * .36) for q, v in ((-1, 0), (-.7, -.75), (0, -1), (.7, -.75), (1, 0))]
            g.add([o - n * .04 + d * .05, *rim, o + n * .09 - d * .14], [(6, q, q + 1) for q in range(1, 5)] + [(6, 5, 0), (6, 0, 1)], "F3EFE5", "LL_Gloss", True)
    for y in (-1, 1):                                              # the fan of ridges that spreads from the hollow behind the tail
        for q in range(5):
            R, pts = .42 + .25 * q, []
            for b in range(15):
                a = math.radians(84 + 166 * b / 14)
                x, zz = .92 + R * math.cos(a), 1.95 + R * 1.12 * math.sin(a)
                cx, rx, ry = _slice(max(0, zz))
                e = (x - cx) / rx
                if abs(e) < .985 and zz > .15:
                    pts.append((x, y * (ry * math.sqrt(1 - e * e) + .05 + .035 * (4 - q)), zz))
            if len(pts) > 3:
                m = len(pts)
                g.tube(pts, [.04 + .085 * math.sin(math.pi * (.08 + .84 * b / (m - 1))) for b in range(m)], mix(SHADE, STONE, .4 + .12 * q), sides=7)


def merlion():
    L = "merlion"
    g, w = Geo(61), Geo(63)
    rng = g.rng
    # The origin given for the park lies beside One Fullerton. The statue stands at the water's edge, 62 m to the north-north-east
    # (Wikipedia's position for Merlion Park is (24.8, 57.4) from the origin, and the mapped quay runs past x = 26 there).
    at, face, top, rise = Vector((27.6, 55.4, 0)), math.radians(-4), .45, 1.12
    M = Matrix.Translation(at) @ Matrix.Rotation(face, 4, "Z")
    with g.frame(M):
        with g.frame(Matrix.Translation((0, 0, top + rise))):
            _statue(g)
        # it rides on swells of blue mosaic whose stripes run with the water
        stripe = ("1F3E7A", "2F5FA8", "74A9DB", "E6EEF3", "2F5FA8", "1F3E7A", "3E77BE", "C7DBEA")
        n = 72
        for q in range(5):
            size = 1 - .17 * q
            loop = [(-.1 + 3.55 * size * math.cos(a) * (1 + .05 * math.sin(4 * a + q)), 2.75 * size * math.sin(a) * (1 + .06 * math.sin(3 * a + 2 * q)), top + .16 + .2 * q + .17 * math.sin(5 * a + 1.7 * q)) for a in (TAU * i / n for i in range(n))]
            rings = []
            for i, p in enumerate(loop):
                d = (Vector(loop[(i + 1) % n]) - Vector(loop[i - 1])).normalized()
                s = Vector((d.y, -d.x, 0)).normalized()
                r = .42 + .07 * math.sin(6 * TAU * i / n + q)
                rings.append([tuple(Vector(p) + s * r * math.cos(b) + Vector((0, 0, 1)) * r * .82 * math.sin(b)) for b in (TAU * j / 12 for j in range(12))])
            g.grid(rings, None, "LL_Gloss", True, wrap_i=True, wrap_j=True, cell=lambda i, j, q=q: g.vary(stripe[(j + q) % 8], .07))
        g.cap([(-.1 + 1.6 * math.cos(TAU * j / 24), 1.25 * math.sin(TAU * j / 24)) for j in range(24)], top + rise + .02, "2F5FA8", "LL_Gloss")
        # the round granite pontoon, and the apron that ties it to the promenade
        course = [(5.35, -4.2 + .6 * q) for q in range(7)] + [(5.35, .0)]
        shades = {}
        g.loft([[(r * math.cos(a), r * math.sin(a), z) for a in (TAU * j / 48 for j in range(48))] for r, z in course], None, "LL_Paint", False, cell=lambda i, j: shades.setdefault((i, (j + i % 2) // 2), g.vary("8E897F", .13)))
        g.revolve([(5.55, .0), (5.55, .32), (5.4, top), (5.0, top)], (0, 0, 0), "BDB7AB", sides=48, smooth=False)
        g.cap([(5.05 * math.cos(TAU * j / 48), 5.05 * math.sin(TAU * j / 48)) for j in range(48)], top - .01, "A8A296", step=1.6)
        g.box((-6.6, 0, -.4), (4.6, 8.4, .4 + top - .08), "B5AFA3")
        for i in range(34):
            a = math.radians(62 + 236 * i / 33)
            g.tuft((4.5 * math.cos(a), 4.5 * math.sin(a), top), (0, 0, 1), rng.uniform(.45, .7), rng.choice(("leaf", "leaf_dark", "leaf_light")), 9, droop=.12)
    # the jet: ropes of water that leave the mouth together, fray, and fall into the bay
    with w.frame(M):
        wr, z0, v = w.rng, top + rise + 6.68, 7.4
        path = [Vector((1.5 + v * t, 0, z0 + .9 * t - 4.9 * t * t)) for t in (1.44 * i / 26 for i in range(27))]
        for rope in range(7):
            a, b, pts, rad = TAU * rope / 7, wr.uniform(0, TAU), [], []
            for i, p in enumerate(path):
                q = i / 26
                spread = (.035 + .27 * q ** 1.6) if rope else 0
                pts.append(p + Vector((0, math.cos(a + 1.4 * q) * spread + .05 * q * math.sin(9 * q + b), math.sin(a + 1.4 * q) * spread + .05 * q * math.cos(11 * q + b))))
                rad.append((.055 + .075 * q) * (1 + .22 * math.sin(i * 1.7 + b)))
            w.tube(pts, rad, "F2FAFB", "LL_Water", sides=6)
        for _ in range(330):                                       # spray that peels away
            q = wr.uniform(.12, 1) ** .8
            p = path[min(26, int(q * 26))]
            _drop(w, p + Vector((wr.gauss(0, .16), wr.gauss(0, .1 + .28 * q), wr.gauss(-.04, .08 + .2 * q))), wr.uniform(.018, .06))
        ex, ey, ez = path[-1]
        for _ in range(110):                                       # and the splash
            a, r = wr.uniform(0, TAU), wr.uniform(.05, 1.7)
            _drop(w, (ex + r * math.cos(a), ey + r * math.sin(a), ez + wr.uniform(0, 1.0) * (1 - r / 2)), wr.uniform(.03, .11))
        w.revolve([(2.4, -.02), (1.9, .07), (1.2, .03), (.6, .14), (0, .2)], (ex, ey, ez), "EEF8FA", "LL_Water", sides=26)
    return Model(L, "The Merlion", g, height=10.3, replaces=[], parts={"water": (w, (0, 0, 0))}, ao=3.0, ao_samples=48, extra={"stands_at": [round(at.x, 1), round(at.y, 1)]},
                 about="Half lion, half fish, this 8.6 m statue was made by Lim Nang Seng and has sprayed water into the bay since 1972.",
                 source="https://en.wikipedia.org/wiki/Merlion", outlines=[k.ccw(k.MORE[L]["polys"]["w687917300"]["outline"])], plan=(60, 14, (15, 35)),
                 shots=[("side", (36, 39, 5.4), (30.4, 55.2, 4.9), 38, (160, 45)), ("front", (47, 62, 5), (28.5, 55.2, 5.4), 42, (110, 45)), ("back", (13, 66, 7), (28.2, 55.2, 4.9), 42, (300, 40)), ("face", (36, 48.6, 8.6), (28.9, 55.2, 8.5), 52, (140, 45))])
