"""Places of worship and memory: Sultan Mosque, the Buddha Tooth Relic Temple and the National Gallery.

Each is built in its own frame (X and Y along its walls) and turned to its true compass direction by one matrix.
"""
import math

import numpy as np
from mathutils import Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, place, rect, tone
from lm_model import Model

def _sides(o):
    """Each wall of a counter-clockwise outline: start, direction, outward normal, length."""
    for i in range(len(o)):
        a, b = Vector(o[i]), Vector(o[(i + 1) % len(o)])
        ln = (b - a).length
        if ln > .05:
            d = (b - a) / ln
            yield a, d, Vector((d.y, -d.x)), ln


def _opening(w, h, spring, pointed, n=5):
    """The outline of an arched window, from its bottom left corner, counter-clockwise."""
    side = []
    for q in range(1, n + 1):
        t = q / n
        x = w / 2 * (1 - t ** 1.8) if pointed else w / 2 * math.cos(t * math.pi / 2)
        z = spring + (h - spring) * (t if pointed else math.sin(t * math.pi / 2))
        side.append((x, z))
    return [(0, 0), (w, 0), (w, spring)] + [(w / 2 + x, z) for x, z in side] + [(w / 2 - x, z) for x, z in side[-2::-1]] + [(0, spring)]


def _window(g, a, d, nr, s, z, w, h, frame, pane, pointed=True, trim=.16, spring=.58, mullion=True, mat="LL_Glass"):
    """An arched window whose centre is s metres along a wall."""
    P = lambda x, y, out: (*(a + d * (s - w / 2 + x) + nr * out), z + y)
    inner = _opening(w, h, h * spring, pointed)
    outer = [(w / 2 + (x - w / 2) * (1 + 2 * trim / w), y * (1 + trim / h) if y else 0) for x, y in inner]
    m = len(inner)
    g.add([P(x, y, .1) for x, y in outer] + [P(x, y, .1) for x, y in inner], [(q, (q + 1) % m, m + (q + 1) % m, m + q) for q in range(1, m)], frame)
    g.add([P(x, y, .1) for x, y in outer] + [P(x, y, 0) for x, y in outer], [(m + q, m + (q + 1) % m, (q + 1) % m, q) for q in range(1, m)], tone(frame, .85))
    g.add([P(x, y, .035) for x, y in inner], [tuple(range(m))], pane, mat)
    if mullion:
        g.beam(P(w / 2, 0, .06), P(w / 2, h * .97, .06), .09, .06, frame, up=(nr.x, nr.y, 0), caps=False)
        g.beam(P(0, h * spring, .06), P(w, h * spring, .06), .09, .06, frame, up=(nr.x, nr.y, 0), caps=False)


# ================================================================ 18. Sultan Mosque
def _star_and_crescent(g, at, r, face):
    """The emblem that crowns a dome, standing upright and seen from the direction `face`."""
    f = Vector((*face, 0)).normalized()
    s = Vector((-f.y, f.x, 0))
    at = Vector(at)
    P = lambda x, z, o: at + s * x + Vector((0, 0, z)) + f * o
    outer = [(r * math.cos(t), r * math.sin(t)) for t in np.linspace(math.radians(125), math.radians(415), 15)]
    inner = [(.82 * r * math.cos(t), .24 * r + .82 * r * math.sin(t)) for t in np.linspace(math.radians(400), math.radians(140), 13)]
    loop = outer + inner
    m, no, ni = len(loop), len(outer), len(inner)
    front = [(q, q + 1, no + ni - 1 - round((q + 1) * (ni - 1) / (no - 1)), no + ni - 1 - round(q * (ni - 1) / (no - 1))) for q in range(no - 1)]
    for o, flip in ((.09, False), (-.09, True)):
        g.add([P(x, z, o) for x, z in loop], [tuple(dict.fromkeys(t[::-1] if flip else t)) for t in front], "E3B64A", "LL_Metal")
    g.add([P(x, z, .09) for x, z in loop] + [P(x, z, -.09) for x, z in loop], [(q, m + q, m + (q + 1) % m, (q + 1) % m) for q in range(m)], "D2A23C", "LL_Metal")
    star = [((.42 if q % 2 == 0 else .17) * r * math.cos(math.pi / 2 + q * math.pi / 5), .34 * r + (.42 if q % 2 == 0 else .17) * r * math.sin(math.pi / 2 + q * math.pi / 5)) for q in range(10)]
    for o, flip in ((.08, False), (-.08, True)):
        v = [P(0, .34 * r, o * 1.6)] + [P(x, z, o * .4) for x, z in star]
        g.add(v, [(0, 1 + q, 1 + (q + 1) % 10)[::-1] if flip else (0, 1 + q, 1 + (q + 1) % 10) for q in range(10)], "E8C05C", "LL_Metal")


def _onion(g, at, r, h, face, sides=40, crown=True, belt=True):
    """A gilded onion dome on a drum with its dark belt of glass bottle ends."""
    x, y, z = at
    gold = "DDAE45"
    if belt:
        g.revolve([(r * .98, 0), (r * .98, r * .1), (r * .9, r * .12)], at, "EFEADD", sides=sides, smooth=False)
        g.revolve([(r * .9, r * .12), (r * .9, r * .34)], at, "2E3034", "LL_Gloss", sides=sides)
        for q in range(sides):                                     # the round ends of the bottles
            a = TAU * q / sides
            g.ball((x + r * .9 * math.cos(a), y + r * .9 * math.sin(a), z + r * .23), r * .055, "4A4238", "LL_Gloss", nu=6, nv=4)
        z += r * .34
    prof = k.spline([(.86, 0), (1.0, .12), (1.07, .27), (1.02, .43), (.84, .6), (.55, .76), (.27, .885), (.09, .97), (.045, 1.0)], 22)
    g.revolve([(p * r, q * h) for p, q in prof], (x, y, z), gold, "LL_Metal", sides=sides)
    z += h
    s = r / 5.2
    g.revolve([(.1 * r, -.05 * h), (.12 * r, 0), (.07 * r, .4 * s), (.05 * r, .7 * s), (.11 * r, 1.0 * s), (.05 * r, 1.35 * s), (.035 * r, 1.7 * s), (.07 * r, 1.95 * s), (.025 * r, 2.25 * s), (.02 * r, 2.7 * s)], (x, y, z), gold, "LL_Metal", sides=12)
    if crown:
        _star_and_crescent(g, (x, y, z + 3.35 * s), .72 * s, face)


def sultan_mosque():
    L = "sultan_mosque"
    g = Geo(241)
    rng = g.rng
    ivory, gold, slate, wood, dark = "F3EEE1", "C99F56", "55585C", "B58B5C", "3F4A4C"
    east = Vector((.9174, -.3978))
    M = place((-1.7, 1.1), east)
    with g.frame(M):
        hall = k.ccw([(-24.8, -16.4), (-2.8, -16.4), (-2.8, -21.4), (10.8, -21.4), (10.8, -16.4), (24.8, -16.4), (24.8, 16.4), (10.4, 16.4), (10.4, 21.3), (-3, 21.3), (-3, 16.4), (-24.8, 16.4)])
        ends = [rect(18.9, 30, -5.4, 5.4), rect(-30, -18.9, -5.4, 5.4)]
        wings = [rect(24.8, 30, 5.4, 10.8), rect(24.8, 30, -10.8, -5.4), rect(-30, -24.8, 5.4, 10.8), rect(-30, -24.8, -10.8, -5.4)]
        porches = [rect(-3, 10.4, 21.3, 27.3), rect(-2.8, 10.8, -27.2, -21.4)]

        def trims(o, levels):
            for z, d, h, c in levels:
                g.band(o, 0, d, z, z + h, c)

        def battlements(o, z, step=1.15):
            """A pierced parapet with little pointed merlons, as on the real roofline."""
            g.band(o, -.35, .12, z, z + .55, ivory, inner=True)
            for a, d, nr, ln in _sides(o):
                m = max(1, round(ln / step))
                for q in range(m):
                    c = a + d * (ln * (q + .5) / m) - nr * .12
                    v = [(*(c + d * x + nr * y), zz) for x, y, zz in ((-.3, -.12, z + .55), (.3, -.12, z + .55), (.3, .12, z + .55), (-.3, .12, z + .55), (-.26, 0, z + .95), (.26, 0, z + .95), (0, 0, z + 1.35))]
                    g.add(v, [(0, 4, 6, 5, 1), (2, 5, 6, 4, 3), (1, 5, 2), (3, 4, 0)], slate)

        # the prayer hall: two storeys of pointed windows between slim buttresses
        g.prism(hall, 0, 12, ivory, top="A9ADA6", steps=2)
        trims(hall, ((0, .3, 1.1, "D9D2C3"), (5.6, .22, .28, gold), (5.95, .3, .3, ivory), (10.7, .2, .22, gold), (11.4, .4, .5, ivory)))
        battlements(hall, 11.9)
        for a, d, nr, ln in _sides(hall):
            if ln < 6 or abs(nr.x) > .9:
                m = max(1, round(ln / 4.2))
            else:
                m = max(1, round(ln / 3.7))
            for q in range(m):
                s = ln * (q + .5) / m
                _window(g, a, d, nr, s, 1.5, min(1.9, ln / m - .9), 3.6, "E6DBC2", wood if q % 2 else dark, trim=.2, mat="LL_Paint" if q % 2 else "LL_Glass")
                for e in (-.62, .62):
                    _window(g, a, d, nr, s + e, 6.9, .95, 3.2, "E6DBC2", dark, trim=.14)
            for q in range(m + 1):
                c = a + d * (ln * q / m)
                g.box((*(c + nr * .12), 0), (.55, .55, 12.4), ivory, rot=math.atan2(d.y, d.x))
        # the clerestory roof along the middle
        for s in (-1, 1):
            g.add([(-18.9, s * 7.9, 12.1), (18.9, s * 7.9, 12.1), (18.9, 0, 16), (-18.9, 0, 16)], [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], "94A08C")
            for x in np.arange(-18.4, 18.9, 1.3):
                g.beam((x, s * 7.9, 12.2), (x, 0, 16.08), .14, .14, "828E7B", caps=False)
        g.beam((-18.9, 0, 16.1), (18.9, 0, 16.1), .5, .35, "828E7B")

        for o, s in zip(ends, (1, -1)):                            # the two great portals that carry the domes
            g.prism(o, 0, 17, ivory, top="C9C4B8", steps=3)
            trims(o, ((0, .35, 1.2, "D9D2C3"), (5.6, .25, .3, gold), (6.0, .32, .35, ivory), (12.1, .25, .3, gold), (14.6, .25, .3, "8E7B62"), (15.9, .45, .6, ivory)))
            battlements(o, 16.5, 1.05)
            x = s * 30
            a, d, nr = Vector((x, -5.4 * s)), Vector((0, s)), Vector((s, 0))
            for y, w in ((2.4, 1.5), (5.4, 1.9), (8.4, 1.5)):      # three arches over a balcony
                _window(g, a, d, nr, y, 7.0, w, 4.3, "EADFC6", dark if y == 5.4 else wood, trim=.24, mat="LL_Glass" if y == 5.4 else "LL_Paint")
            for e in (.45, 10.35):                                 # an ornamented border up each side and across the top
                for q in range(13):
                    c = a + d * e + nr * .1
                    g.box((*c, 6.6 + q * .6), (.34, .14, .42), gold if q % 2 else "8E7B62", rot=math.pi / 2)
            for q in range(16):
                c = a + d * (.45 + 9.9 * q / 15) + nr * .1
                g.box((*c, 13.1), (.42, .14, .34), gold if q % 2 else "8E7B62", rot=math.pi / 2)
            g.box((x + s * .7, 0, 6.35), (1.4, 5.4, .3), "E6E0D2", bottom=True)
            for y in np.linspace(-2.6, 2.6, 14):
                g.beam((x + s * 1.32, y, 6.65), (x + s * 1.32, y, 7.55), .07, .07, "3A3D40", caps=False)
            g.beam((x + s * 1.32, -2.65, 7.55), (x + s * 1.32, 2.65, 7.55), .12, .1, "3A3D40")
            _window(g, a, d, nr, 5.4, .3, 2.6, 4.6, "EADFC6", "5A4030", trim=.3, mat="LL_Paint")
            for y in (1.9, 8.9):
                _window(g, a, d, nr, y, 1.4, 1.3, 3.3, "EADFC6", wood, trim=.2, mat="LL_Paint")
            # the porch with its sweeping metal roof
            prof = [(4.6, 0), (4.3, .5), (3.4, 1.0), (2.2, 1.5), (1.0, 2.1), (.25, 2.7)]
            g.loft([[(x + s * 2.7 + r * .62 * sx, r * sy, 5.0 + z) for sx, sy in ((-1, -1), (0, -1.06), (1, -1), (1.05, 0), (1, 1), (0, 1.06), (-1, 1), (-1.05, 0))] for r, z in prof], "9A8A80", "LL_Metal", True, cap1="9A8A80")
            g.cap([(x + s * 2.7 + 4.6 * .62 * sx, 4.6 * sy) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 4.98, "D9D2C3", up=False)
            for px in (.4, 5.0):
                for py in (-3.9, 3.9) if px < 1 else (-3.9, -1.5, 1.5, 3.9):
                    g.cyl((x + s * px, py, 0), .24, 5.0, ivory, sides=10, cap=False)
            for y in (-5.4, 5.4):                                  # corner spires
                g.cyl((x, y, 0), .75, 18.2, ivory, sides=8)
                g.revolve([(.95, 0), (.95, .3), (.7, .5)], (x, y, 18.2), gold, sides=8, smooth=False)
                g.revolve([(.7, 0), (.62, .7), (.12, 2.9), (0, 3.1)], (x, y, 18.7), slate, sides=8)
                g.cyl((s * 18.9, y, 12), .6, 5.6, ivory, sides=8)
                g.revolve([(.6, 0), (.5, .5), (0, 2.4)], (s * 18.9, y, 17.6), slate, sides=8)
            g.revolve([(5.35, 0), (5.35, .9), (5.1, 1.1)], (s * 24.6, 0, 17), ivory, sides=40, smooth=False)
            _onion(g, (s * 24.6, 0, 18.0), 5.35, 9.3, (s, 0))
        for o in wings:                                            # lower towers with small golden domes
            g.prism(o, 0, 14.2, ivory, top="C9C4B8", steps=2)
            trims(o, ((0, .3, 1.1, "D9D2C3"), (5.6, .22, .28, gold), (5.95, .3, .3, ivory), (12.0, .22, .26, gold), (13.4, .35, .45, ivory)))
            battlements(o, 13.8, 1.05)
            for a, d, nr, ln in _sides(o):
                if nr.x * o[0][0] > 0 or abs(nr.y) > .9 and nr.y * o[0][1] > 0:
                    _window(g, a, d, nr, ln / 2, 1.5, 1.9, 3.5, "EADFC6", wood, trim=.2, mat="LL_Paint")
                    for e in (-.9, .9):
                        _window(g, a, d, nr, ln / 2 + e, 7.1, 1.25, 3.9, "EADFC6", wood, trim=.18, mat="LL_Paint")
            cx, cy = k.centroid(o)
            g.cyl((cx, cy, 14.2), 1.9, 1.1, ivory, sides=16)
            _onion(g, (cx, cy, 15.2), 1.75, 3.0, (math.copysign(1, cx), 0), sides=20, crown=False, belt=False)
        for o in porches:
            g.prism(o, 0, 5, ivory, top="94A08C")
            trims(o, ((0, .2, .8, "D9D2C3"), (4.4, .3, .5, gold)))
            for a, d, nr, ln in _sides(o):
                m = max(1, round(ln / 3))
                for q in range(m):
                    _window(g, a, d, nr, ln * (q + .5) / m, .9, 1.5, 3.1, "EADFC6", dark, trim=.18)
        # low railing round the forecourt on the Bussorah Street side
        for y in np.arange(-14, 14.1, 1.4):
            if abs(y) > 3:
                g.beam((38, y, 0), (38, y, 1.5), .14, .14, gold, caps=False)
        for a, b in ((-14, -3), (3, 14)):
            for z in (.35, 1.2):
                g.beam((38, a, z), (38, b, z), .08, .08, "3A3D40")
    # four minarets, each where the map has it
    for oid in ("w685610171", "w1165450372", "w1165450373", "w1165450374"):
        x, y = k.centroid(k.poly(L, oid))
        g.cyl((x, y, 0), 2.0, 1.4, "D9D2C3", sides=8)
        for q in range(5):
            g.cyl((x, y, 1.4 + q * 3.7), 1.62 - .06 * q, 3.5, ivory, sides=8, smooth=False)
            g.cyl((x, y, 4.9 + q * 3.7), 1.75 - .06 * q, .2, gold, sides=8)
        z = 19.9
        g.revolve([(1.4, 0), (1.7, .5), (2.35, 1.1), (2.45, 1.3)], (x, y, z), ivory, sides=16)
        g.cyl((x, y, z + 1.3), 2.45, .15, "E6E0D2", sides=16)
        g.tube([(x + 2.35 * math.cos(TAU * q / 16), y + 2.35 * math.sin(TAU * q / 16), z + 2.3) for q in range(16)], .07, slate, sides=5, closed=True)
        for q in range(16):
            a = TAU * q / 16
            g.beam((x + 2.35 * math.cos(a), y + 2.35 * math.sin(a), z + 1.4), (x + 2.35 * math.cos(a), y + 2.35 * math.sin(a), z + 2.3), .09, .09, slate, caps=False)
        g.cyl((x, y, z + 1.4), .75, 3.6, "D9D2C3", sides=8)
        for q in range(8):
            a = TAU * (q + .5) / 8
            g.cyl((x + 1.45 * math.cos(a), y + 1.45 * math.sin(a), z + 1.4), .16, 3.3, ivory, sides=6, cap=False)
        g.revolve([(1.5, 0), (2.1, .2), (2.15, .45), (1.5, .6), (1.45, .9)], (x, y, z + 4.6), ivory, sides=16)
        _onion(g, (x, y, z + 5.4), 1.4, 2.5, tuple(Vector((x, y)).normalized()), sides=18, crown=True, belt=False)
    ids = [i for i, p in k.MORE[L]["polys"].items() if i == "w155990076" or p["kind"] == "part" and i.startswith("w11654") or i in ("w685610171", "w1165450372", "w1165450373", "w1165450374", "w694102548", "w694102549")]
    return Model(L, "Sultan Mosque", g, height=33.5, replaces=sorted({i.split("#")[0] for i in ids}), outlines=[k.poly(L, "w155990076"), k.poly(L, "w1165450369")], plan=(42, 50, (0, 0)), ao=7,
                 about="Look for the dark band under each golden dome: it is made of glass bottle ends, given by poorer people who wanted to help.",
                 source="https://www.roots.gov.sg/en/places/places-landing/Places/national-monuments/sultan-mosque",
                 shots=[("bussorah", (76, -36, 5), (14, -5, 16), 38, (150, 42)), ("air", (58, -72, 48), (0, 0, 9), 40, (150, 48)), ("side", (8, 88, 14), (0, 0, 13), 36, (30, 40)), ("dome", (52, -34, 24), (22, -8, 23), 50, (140, 42))])


# ================================================================ 19. Buddha Tooth Relic Temple
TILE, LACQUER, PLASTER, LATTICE, GILT = "4C4F50", "A3332A", "F2EADB", "3E6655", "D9A93F"


def _eave(g, o, z, out, rise, inset, lift=.9, K=5, brackets=True):
    """A Tang roof skirt round an outline: tiles that sweep down to deep eaves and lift at the corners.

    It hangs `out` metres beyond the outline at height z and climbs `rise` metres to `inset` metres inside it."""
    o = k.ccw(o)
    n = len(o)
    turn = [(o[i][0] - o[i - 1][0]) * (o[(i + 1) % n][1] - o[i][1]) - (o[i][1] - o[i - 1][1]) * (o[(i + 1) % n][0] - o[i][0]) > 0 for i in range(n)]
    levels = [j / (K - 1) for j in range(K)]
    rings = [k.offset(o, out - (out + inset) * t, 4) for t in levels]

    def at(i, s, j, dz=0.0):
        a, b, t = rings[j][i], rings[j][(i + 1) % n], levels[j]
        ln = max(math.dist(a, b), 1e-6)
        e0, e1 = max(0, 1 - s * ln / 3.2) if turn[i] else 0, max(0, 1 - (1 - s) * ln / 3.2) if turn[(i + 1) % n] else 0
        x, y = lerp(a, b, s)
        return x, y, z + rise * t ** 1.45 + lift * (1 - t) ** 2 * (e0 ** 2.2 + e1 ** 2.2) + dz
    for i in range(n):
        ln = math.dist(rings[0][i], rings[0][(i + 1) % n])
        m = max(2, round(ln / 1.0))
        S = [q / m for q in range(m + 1)]
        g.grid([[at(i, s, j) for j in range(K)] for s in S], None, "LL_Paint", True, cell=lambda a, b: g.vary(TILE, .06))
        g.grid([[at(i, s, 0, -.34), at(i, s, 0)] for s in S], "8E2B24", "LL_Paint", False)
        g.grid([[(*lerp(o[i], o[(i + 1) % n], s), z - .1), at(i, s, 0, -.34)] for s in S], "7B261F", "LL_Paint", False)
        rolls = max(2, round(ln / .95))
        for q in range(rolls + 1):                                 # round tiles, each ending in a small gilt disc
            s = q / rolls
            g.tube([at(i, s, j, .07) for j in range(K)], .12, tone(TILE, 1.2), sides=3, caps=False)
            x, y, zz = at(i, s, 0, -.02)
            d = Vector(rings[0][(i + 1) % n]) - Vector(rings[0][i])
            nr = Vector((d.y, -d.x)).normalized()
            g.box((x + nr.x * .03, y + nr.y * .03, zz - .12), (.2, .08, .22), GILT, rot=math.atan2(d.y, d.x))
        if turn[i]:                                                # the hip ridge and its upturned end
            hip = [at(i, 0, j, .16) for j in range(K)]
            tip = Vector(hip[0]) + (Vector(hip[0]) - Vector(hip[1])).normalized() * .5 + Vector((0, 0, .45))
            g.tube([tuple(tip), *hip], [.07] + [.17] * K, tone(TILE, .85), sides=6)
    if brackets:                                                   # stepped timber brackets under the eaves
        for a, d, nr, ln in _sides(o):
            m = max(1, round(ln / 2.2))
            for q in range(m + 1):
                c = a + d * (ln * q / m)
                for w, reach, h0 in ((.5, .55, -1.15), (.95, 1.05, -.8), (1.35, 1.55, -.45)):
                    if reach < out:
                        g.box((*(c + nr * reach / 2), z + h0), (w, reach, .3), LACQUER if h0 < -.5 else "B8473A", rot=math.atan2(d.y, d.x), bottom=True)
    return z + rise, rings[-1]


def _storey(g, o, z, h, bay=3.0, rail=True, band=True):
    """One floor: white plaster, red posts and beams, green lattice windows, and a red balcony rail on a white ledge."""
    o = k.ccw(o)
    g.walls(o, z, z + h, PLASTER)
    for a, d, nr, ln in _sides(o):
        m = max(1, round(ln / bay))
        rot, w = math.atan2(d.y, d.x), ln / m
        for zz, hh, dd in ((z, .3, .16), (z + h * .3, .2, .1), (z + h * .78, .22, .1), (z + h - .35, .35, .2)):
            c = a + d * ln / 2 + nr * dd / 2
            g.box((*c, zz), (ln, dd, hh), LACQUER, rot=rot, bottom=True)
        for q in range(m + 1):
            g.box((*(a + d * w * q + nr * .08), z), (.36, .36, h), LACQUER, rot=rot)
        for q in range(m):
            if w < 1.6:
                continue
            ww, z0, z1 = w - 1.0, z + h * .3 + .2, z + h * .78
            c = a + d * w * (q + .5) + nr * .05
            g.box((*c, z0), (ww, .1, z1 - z0), LATTICE, rot=rot)
            for e in np.linspace(-ww / 2, ww / 2, 5):
                p = c + d * e + nr * .07
                g.beam((*p, z0), (*p, z1), .07, .06, "6F9482", up=(nr.x, nr.y, 0), caps=False)
    if band:
        g.band(o, 0, 1.15, z - .75, z - .02, "F5EFE3")
    if rail:
        line = k.offset(o, 1.0)
        for zz, t in ((z + .95, .12), (z + .55, .08), (z + .12, .1)):
            g.band(line, -.05, .05, zz, zz + t, LACQUER, inner=True)
        for x, y in k.resample(line, 1.5, True):
            g.box((x, y, z), (.12, .12, 1.12), LACQUER)


def _hall_roof(g, o, z, out=2.2, rise=2.6, lift=1.0, finial=False, along=None):
    """A hip-and-gable roof over a rectangle, with a gilded ridge."""
    xs, ys = [p[0] for p in o], [p[1] for p in o]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    along = along or ("x" if x1 - x0 >= y1 - y0 else "y")
    wide = min(x1 - x0, y1 - y0)
    inset = wide * .2
    zt, _ = _eave(g, rect(x0, x1, y0, y1), z, out, rise * .5, inset, lift)
    X = (x0 + inset, x1 - inset, (y0 + y1) / 2, (y1 - y0) / 2 - inset) if along == "x" else (y0 + inset, y1 - inset, (x0 + x1) / 2, (x1 - x0) / 2 - inset)
    P = (lambda a, b, zz: (a, b, zz)) if along == "x" else (lambda a, b, zz: (b, a, zz))
    a0, a1, c, h = X
    top = zt + rise
    for s in (-1, 1):
        rows = [[P(a, c + s * h * (1 - t), zt + rise * t ** 1.35) for t in (0, .33, .66, 1)] for a in np.linspace(a0 - .5, a1 + .5, max(2, round((a1 - a0) / 1.0)) + 1)]
        g.grid(rows, None, "LL_Paint", True, flip=(s > 0) == (along == "x"), cell=lambda i, j: g.vary(TILE, .06))
        for a in np.linspace(a0 - .5, a1 + .5, max(2, round((a1 - a0 + 1) / .95)) + 1):
            g.tube([P(a, c + s * h * (1 - t), zt + rise * t ** 1.35 + .07) for t in (0, .33, .66, 1)], .1, tone(TILE, 1.2), sides=4, caps=False)
    for a, s in ((a0 - .3, -1), (a1 + .3, 1)):                     # red gable ends
        tri = [P(a, c - h, zt), P(a, c + h, zt), P(a, c, top)]
        g.add(tri, [(0, 1, 2) if (s > 0) == (along == "x") else (2, 1, 0)], "8E2B24")
        g.beam(P(a + s * .1, c, top - rise * .45), P(a + s * .1, c, top - .1), .3, .12, GILT, "LL_Metal", up=P(1, 0, 0))
    g.beam(P(a0 - .5, c, top + .15), P(a1 + .5, c, top + .15), .42, .5, tone(TILE, .8))
    for a, s in ((a0 - .4, 1), (a1 + .4, -1)):                     # curled gilt ends to the ridge
        g.tube([P(a, c, top + .1), P(a - s * .15, c, top + .8), P(a + s * .2, c, top + 1.25), P(a + s * .6, c, top + 1.2)], [.26, .24, .16, .05], GILT, "LL_Metal", sides=7)
    if finial:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        g.revolve([(.5, 0), (.55, .22), (.28, .42), (.38, .66), (.18, .9), (.25, 1.12), (.1, 1.4), (.05, 2.1), (0, 2.3)], (cx, cy, top + .35), GILT, "LL_Metal", sides=12)
    return top


def buddha_tooth():
    L = "buddha_tooth"
    g = Geo(251)
    rng = g.rng
    M = place((-1.0, 0.0), (.875, -.484))                         # X runs from the west end to South Bridge Road
    with g.frame(M):
        ground = rect(-37.6, 28.4, -14.6, 15.6)
        g.band(ground, -.2, 1.6, 0, .55, "B9B1A2")
        _storey(g, k.offset(ground, -.9), .5, 4.3, 3.3, rail=False, band=False)
        z1, ring = _eave(g, k.offset(ground, -.9), 4.8, 2.3, 1.9, 3.2, .8)
        g.cap(ring, z1 - .05, "8A8377", step=5)
        # the main body steps in, with taller pavilions at its corners
        body = k.ccw([(-26, -12.4), (-14.4, -12.4), (-14.4, -10.4), (15.2, -10.4), (15.2, -13.2), (26.4, -13.2), (26.4, -3.4), (22.6, -3.4), (22.6, 4.4), (26.4, 4.4), (26.4, 14.4), (15.2, 14.4), (15.2, 11.6), (-14.4, 11.6), (-14.4, 13.6), (-26, 13.6)])
        z = 6.1
        for f, (shrink, h, out, rise) in enumerate(((0, 3.8, 2.5, 1.35), (-.7, 3.7, 2.6, 1.35), (-1.4, 3.6, 3.0, 1.9))):
            o = k.offset(body, shrink)
            _storey(g, o, z, h, 3.0)
            zt, ring = _eave(g, o, z + h, out, rise, .9 if f < 2 else 3.0, 1.0)
            z = zt - .1
        g.cap(ring, z, "9C9486", step=4)
        # roof garden, corner pavilions and the lantern hall over the relic chamber
        for x0, x1, y0, y1 in ((16.6, 24.8, -11.6, -4.6), (16.6, 24.8, 5.6, 12.6), (-24.4, -16.4, -10.6, -3.8), (-24.4, -16.4, 5.0, 11.8)):
            _storey(g, rect(x0, x1, y0, y1), z - .3, 2.6, 2.6, rail=False, band=False)
            _hall_roof(g, rect(x0, x1, y0, y1), z + 2.3, 2.1, 1.9, .95, finial=False)
        _storey(g, rect(-6, 6, -5.2, 6.4), z - .3, 2.9, 3.0, rail=False, band=False)
        _hall_roof(g, rect(-6, 6, -5.2, 6.4), z + 2.6, 2.5, 2.3, 1.1, finial=True)
        for _ in range(46):
            x, y = rng.uniform(-14.5, 15), rng.uniform(-7.6, 8.8)
            if abs(x) > 8.6 or abs(y - .6) > 8:
                if rng.random() < .4:
                    g.tree((x, y, z), rng.uniform(2.6, 4), blobs=3)
                else:
                    g.tuft((x, y, z), (0, 0, 1), rng.uniform(.8, 1.5), rng.choice(("leaf", "leaf_dark", "leaf_light", "pink")), 8, droop=.1)
        # the front on South Bridge Road: a great gate between two side pavilions
        for y in (-7.6, 9.9):
            _storey(g, rect(30.0, 37.4, y - 3.7, y + 3.7), .5, 4.3, 3.2, rail=False, band=False)
            zt, _ = _eave(g, rect(30.0, 37.4, y - 3.7, y + 3.7), 4.8, 1.8, 1.2, .5, .7)
            _storey(g, rect(30.5, 36.9, y - 3.2, y + 3.2), zt + .5, 3.6, 3.0)
            _hall_roof(g, rect(30.5, 36.9, y - 3.2, y + 3.2), zt + 4.1, 2.1, 1.9, .95)
        gate = rect(29.5, 39.4, -5.2, 7.4)
        for x in (31, 35.2, 39.0):
            for y in (-4.8, -1.4, 3.6, 7.0):
                g.cyl((x, y, .4), .36, 6.0, LACQUER, sides=12, cap=False)
                g.cyl((x, y, .4), .52, .35, "C9C1B2", sides=12)
        g.box((34.5, 1.1, 5.7), (9.8, 12.8, .7), "B8473A", bottom=True)
        for y in (-3.1, 1.1, 5.3):                                 # three pairs of studded doors
            g.box((29.6, y, .5), (.2, 3.2, 4.4), "7F241D")
            for q in range(4):
                for e in (-1.1, -.45, .45, 1.1):
                    g.ball((29.75, y + e, 1.3 + q * .95), .09, GILT, "LL_Metal", nu=6, nv=4)
        _hall_roof(g, gate, 6.9, 2.5, 2.7, 1.2, along="y")
        g.prism(rect(38.5, 41.4, -8, 10.2), 0, .5, "C4BCAD")
        g.prism(rect(41.4, 42.2, -8, 10.2), 0, .25, "CFC7B8")
        for y in np.arange(-10.4, 12.8, 1.1):                      # a line of lanterns under the front eaves
            if abs(y - 1.1) > 6.8:
                g.ball((39.2, y, 4.2), .3, "D9483A", "LL_Gloss", scale=(1, 1, .85), nu=10, nv=7)
    ids = ["w47298635"] + sorted(i for i, p in k.MORE[L]["polys"].items() if p["kind"] == "part" and i.startswith(("w42967489", "w42967490")))
    top = max(p[2] for p in g.v)
    return Model(L, "Buddha Tooth Relic Temple", g, height=top, replaces=ids, outlines=[k.poly(L, "w47298635"), k.poly(L, "w429674890")], plan=(55, 45, (0, 0)), ao=6,
                 about="Built in the style of China's Tang dynasty and opened in 2007, this temple has a museum inside and a pagoda on its roof.",
                 source="https://en.wikipedia.org/wiki/Buddha_Tooth_Relic_Temple_and_Museum",
                 shots=[("front", (86, -52, 7), (18, -10, 13), 40, (120, 40)), ("air", (66, -92, 52), (0, 0, 9), 42, (150, 48)), ("side", (-62, -78, 12), (-2, -2, 13), 38, (220, 42)), ("gate", (54, -30, 5), (30, -15, 9), 34, (120, 45))])


# ================================================================ 20. National Gallery Singapore
STONE = "D6CFBE"


def _column(g, x, y, z, h, r, fluted=True):
    """A classical column: moulded base, tapering shaft and a leafy capital."""
    g.box((x, y, z), (r * 2.9, r * 2.9, r * .5), STONE)
    g.revolve([(r * 1.3, r * .5), (r * 1.35, r * .75), (r * 1.08, r * .95)], (x, y, z), STONE, sides=16)
    prof = [(r, r * .95), (r * 1.0, h * .35), (r * .92, h * .7), (r * .84, h - r * 2.6)]
    if fluted:
        n, rings = 20, []
        for rr, zz in prof:
            rings.append([(x + rr * (1 if q % 2 else .9) * math.cos(TAU * q / n), y + rr * (1 if q % 2 else .9) * math.sin(TAU * q / n), z + zz) for q in range(n)])
        g.loft(rings, STONE, "LL_Paint", False)
    else:
        g.revolve(prof, (x, y, z), STONE, sides=14)
    top = z + h - r * 2.6
    g.revolve([(r * .84, 0), (r * 1.0, r * .12), (r * .86, r * .25), (r * .95, r * 1.0), (r * 1.3, r * 2.05)], (x, y, top), "DCD6C6", sides=12)
    for row, (rr, zz) in enumerate(((.98, .3), (1.12, 1.05))):     # two rows of acanthus leaves
        for q in range(8):
            a = TAU * (q + .5 * row) / 8
            o, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            p = Vector((x, y, top + zz * r)) + o * rr * r
            g.add([p - s * r * .28, p + s * r * .28, p + s * r * .2 + o * r * .22 + Vector((0, 0, r * .6)), p - s * r * .2 + o * r * .22 + Vector((0, 0, r * .6)), p + o * r * .5 + Vector((0, 0, r * .55))], [(0, 1, 2, 3), (3, 2, 4)], "E2DCCD")
    g.box((x, y, z + h - r * .55), (r * 2.8, r * 2.8, r * .55), STONE, bottom=True)


def _entablature(g, o, z, h=2.6, out=1.0, teeth=True, spacing=1.1):
    """Architrave, frieze and a cornice with small blocks under it."""
    g.band(o, 0, .18, z, z + h * .3, STONE)
    g.band(o, 0, .1, z + h * .3, z + h * .66, "CFC7B5")
    g.band(o, 0, out, z + h * .74, z + h, "DDD7C8")
    g.band(o, 0, out * .5, z + h * .66, z + h * .74, STONE)
    if teeth:
        for a, d, nr, ln in _sides(o):
            m = max(1, round(ln / spacing))
            for q in range(m):
                c = a + d * (ln * (q + .5) / m) + nr * out * .42
                g.box((*c, z + h * .62), (.42, out * .7, h * .13), "DDD7C8", rot=math.atan2(d.y, d.x), bottom=True)
    return z + h


def _balusters(g, o, z, h=1.1, step=.7):
    line = k.offset(o, -.35)
    g.band(line, -.18, .18, z, z + .2, STONE, inner=True)
    g.band(line, -.18, .18, z + h - .2, z + h, STONE, inner=True)
    for a, d, nr, ln in _sides(line):
        m = max(1, round(ln / step))
        for q in range(m):
            c = a + d * (ln * (q + .5) / m)
            g.box((*c, z + .2), (.2, .2, h - .4), STONE)


def _classical(g, o, z0, base, upper, bay=4.4, skip=None):
    """A rusticated ground floor, then two storeys of tall windows between flat pilasters."""
    o = k.ccw(o)
    for a, d, nr, ln in _sides(o):
        if skip and skip(a, d, nr, ln):
            continue
        rot, m = math.atan2(d.y, d.x), max(1, round(ln / bay))
        w = ln / m
        P = lambda s, z, out=0.0: (*(a + d * s + nr * out), z)
        courses = 5
        for q in range(courses):
            za, zb = z0 + (base - z0) * q / courses, z0 + (base - z0) * (q + 1) / courses
            g.grid([[P(0, za), P(0, za, .2), P(0, zb - .1, .2), P(0, zb - .05), P(0, zb)], [P(ln, za), P(ln, za, .2), P(ln, zb - .1, .2), P(ln, zb - .05), P(ln, zb)]], g.vary("C6BEAC", .03), "LL_Paint", False)
        g.quad(P(0, base), P(ln, base), P(ln, upper), P(0, upper), STONE)
        for q in range(m):
            s = w * (q + .5)
            _window(g, a + nr * .2, d, nr, s, z0 + 1.0, min(1.9, w * .42), base - z0 - 1.8, "CFC7B5", "3E4D52", pointed=False, trim=.24)
            h = upper - base
            for zz, hh, crown in ((base + .9, h * .43, True), (base + h * .6, h * .3, False)):
                ww = min(1.8, w * .4)
                g.box((*(a + d * s + nr * .05), zz), (ww + .5, .12, hh + .35), "DDD7C8", rot=rot, bottom=True)
                g.box((*(a + d * s + nr * .1), zz + .15), (ww, .1, hh), g.vary("40525A", .1), "LL_Glass", rot=rot)
                for e in (.33, .66):
                    g.beam(P(s - ww / 2, zz + .15 + hh * e, .17), P(s + ww / 2, zz + .15 + hh * e, .17), .06, .05, "DDD7C8", caps=False)
                g.beam(P(s, zz + .15, .17), P(s, zz + .15 + hh, .17), .05, .06, "DDD7C8", up=(nr.x, nr.y, 0), caps=False)
                if crown:
                    g.box((*(a + d * s + nr * .22), zz + hh + .35), (ww + 1.0, .45, .28), "DDD7C8", rot=rot, bottom=True)
        for q in range(m + 1):
            c = a + d * min(max(w * q, .6), ln - .6) + nr * .14
            g.box((*c, base), (.95, .3, upper - base - .9), "DAD3C3", rot=rot)
            g.box((*c, upper - .9), (1.25, .5, .9), "DDD7C8", rot=rot, bottom=True)


def _tiled(g, x0, x1, y0, y1, z, rise=3.4):
    """A hipped roof of orange-red tiles."""
    run = min(x1 - x0, y1 - y0) / 2
    if x1 - x0 >= y1 - y0:
        a, b = (x0 + run, (y0 + y1) / 2), (x1 - run, (y0 + y1) / 2)
        faces = [((x0, y0), (x1, y0), b, a), ((x1, y1), (x0, y1), a, b), ((x1, y0), (x1, y1), b, b), ((x0, y1), (x0, y0), a, a)]
    else:
        a, b = ((x0 + x1) / 2, y0 + run), ((x0 + x1) / 2, y1 - run)
        faces = [((x1, y0), (x1, y1), b, a), ((x0, y1), (x0, y0), a, b), ((x0, y0), (x1, y0), a, a), ((x1, y1), (x0, y1), b, b)]
    for p, q, u, v in faces:
        m = max(2, round(math.dist(p, q) / 1.3))
        g.grid([[(*lerp(p, q, s / m), z), (*lerp(lerp(p, q, s / m), lerp(v, u, s / m), .5), z + rise * .5), (*lerp(v, u, s / m), z + rise)] for s in range(m + 1)], None, "LL_Paint", False, cell=lambda i, j: g.vary("C26A45" if i % 2 else "B55D3A", .06))
    for p, q in ((faces[0][0], faces[0][3]), (faces[0][1], faces[0][2]), (faces[1][0], faces[1][3]), (faces[1][1], faces[1][2])):
        g.beam((*p, z + .1), (*q, z + rise + .1), .35, .3, "A5502F", caps=False)
    g.beam((*a, z + rise + .12), (*b, z + rise + .12), .4, .35, "A5502F")


def national_gallery():
    L = "national_gallery"
    g = Geo(261)
    rng = g.rng
    M = place((0, 0), (.870, -.492))                              # X points at the Padang, Y runs along the two fronts
    with g.frame(M):
        # ---- the old Supreme Court, wrapped round a court
        outer, court = rect(5.8, 68.8, -43.8, 37.6), rect(18.2, 46.8, -36, 24.2)
        base, upper, roof = 6.4, 18.6, 21.4
        front = lambda a, d, nr, ln: nr.x > .9 and a.x > 60
        _classical(g, outer, 0, base, upper, skip=front)
        for y0, y1 in ((-43.8, -15.2), (11.3, 37.6)):
            _classical(g, rect(60, 68.8, y0, y1), 0, base, upper, 4.6, skip=lambda a, d, nr, ln: nr.x < .9)
        g.walls(court, 0, roof, "CBC3B2", inward=True, steps=3)
        g.band(outer, 0, .35, base - .35, base + .25, "DDD7C8")
        _entablature(g, outer, upper, roof - upper, 1.1)
        _balusters(g, outer, roof)
        g.cap(outer, roof - .1, "BDB5A5", holes=[court], step=7)
        for r in ((48.5, 66.8, -41.8, -14), (48.5, 66.8, 9, 35.6), (7.6, 16.6, -41.8, 35.6), (18.5, 46.5, 25.8, 35.8), (18.5, 46.5, -42, -37.4)):
            _tiled(g, *r, roof + .1, min(3.4, (min(r[1] - r[0], r[3] - r[2])) * .24))
        # the portico: rusticated arches, six giant columns, a carved pediment
        y0, y1, xf = -15.2, 11.3, 73.4
        ym = (y0 + y1) / 2
        g.prism(rect(66, xf, y0, y1), 0, base, "C6BEAC", top="CFC8BA")
        for q in range(5):
            g.band(rect(66, xf, y0, y1), 0, .16, base * q / 5 + .06, base * (q + 1) / 5 - .06, g.vary("CDC5B4", .03))
        a, d, nr = Vector((xf, y0)), Vector((0, 1)), Vector((1, 0))
        for q in range(5):
            _window(g, a + nr * .2, d, nr, (y1 - y0) * (q + .5) / 5, .1, 3.1, 5.2, "DDD7C8", "3A3F40", pointed=False, trim=.34)
        g.walls(rect(68, 68.4, y0, y1), base, upper, "CBC3B2")
        for q in range(5):
            _window(g, Vector((68.4, y0)), d, nr, (y1 - y0) * (q + .5) / 5, base + .6, 1.9, 7.2, "DDD7C8", "40525A", pointed=False, trim=.3)
        for y in np.linspace(y0 + 1.4, y1 - 1.4, 8):
            _column(g, xf - 1.5, float(y), base, upper - base, .82)
        block = rect(66, xf - .3, y0 + .2, y1 - .2)
        zt = _entablature(g, block, upper, 2.6, 1.1)
        apex = zt + 4.9
        g.add([(xf - .3, y0, zt), (xf - .3, y1, zt), (xf - .3, ym, apex)], [(0, 1, 2)], "CFC7B5")
        for s, y in ((-1, y0 - .9), (1, y1 + .9)):
            g.beam((xf + .1, y, zt + .15), (xf + .1, ym, apex + .35), 1.4, .55, "DDD7C8")
            rows = [[(x, y, zt + .4), (x, ym, apex + .6)] for x in (60, xf + .5)]
            g.grid(rows, "BDB5A5", "LL_Paint", False, flip=s > 0)
        for q in range(-5, 6):                                     # figures carved in the pediment, simply suggested
            h = 3.4 * (1 - abs(q) / 6.4)
            y = ym + q * 1.95
            g.ball((xf - .1, y, zt + .3 + h * .4), 1, "DDD7C8", scale=(.32, .5, h * .42), nu=8, nv=6)
            g.ball((xf + .02, y, zt + .3 + h * .9), .3, "DDD7C8", nu=8, nv=6)
        # the green dome on its colonnaded drum
        c = (58.1, -2.7, 0)
        g.prism([(c[0] + 13.4 * sx, c[1] + 13.4 * sy) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], roof - 1, 24.6, STONE, top="CFC8BA")
        g.revolve([(12.4, 24.6), (12.4, 26.4), (11.2, 26.4), (11.2, 27.2), (8.2, 27.2)], c, STONE, sides=48, smooth=False)
        g.revolve([(8.2, 27.2), (8.2, 34.6)], c, "CFC7B5", sides=48)
        for q in range(24):
            t = TAU * (q + .5) / 24
            o, s = Vector((math.cos(t), math.sin(t))), Vector((-math.sin(t), math.cos(t)))
            if q % 2 == 0:
                _window(g, Vector(c[:2]) + o * 8.2, s, o, 0, 28.6, 1.25, 4.4, "DDD7C8", "40525A", pointed=False, trim=.2)
            _column(g, c[0] + 9.9 * math.cos(t), c[1] + 9.9 * math.sin(t), 27.2, 7.0, .42, fluted=False)
        g.revolve([(8.2, 34.2), (10.6, 34.2), (10.7, 34.8), (11.3, 35.2), (11.3, 35.6), (9.9, 35.7), (9.9, 37.3), (9.5, 37.3)], c, "DDD7C8", sides=48, smooth=False)
        dome = [(9.5 * math.cos(t), 37.3 + 9.0 * math.sin(t)) for t in np.linspace(0, math.radians(80), 14)]
        g.loft([[(c[0] + r * math.cos(TAU * i / 64), c[1] + r * math.sin(TAU * i / 64), z) for i in range(64)] for r, z in dome], None, "LL_Paint", True, cell=lambda i, j: g.vary("86B5A0" if j % 4 else "9CC5B2", .04))
        for q in range(16):
            t = TAU * q / 16
            g.tube([(c[0] + (r + .06) * math.cos(t), c[1] + (r + .06) * math.sin(t), z) for r, z in dome], .13, "A3CBB8", sides=5, caps=False)
        g.revolve([(2.1, 46.0), (2.1, 46.6), (1.6, 46.6), (1.6, 49.4), (2.1, 49.6), (2.1, 50.0), (1.5, 50.4), (.9, 51.4), (.25, 52.2), (.12, 53.4), (0, 53.6)], c, "DDD7C8", sides=20)
        for q in range(8):
            t = TAU * q / 8
            g.cyl((c[0] + 1.85 * math.cos(t), c[1] + 1.85 * math.sin(t), 46.6), .16, 2.9, "E2DCCD", sides=6, cap=False)

        # ---- City Hall: a long flight of columns between two end pavilions
        X0, X1, Xr, Y0, Y1, Ya, Yb = 6.2, 69.0, 66.0, 51.2, 167.3, 68.3, 150.2
        podium, cap_, top = 5.2, 19.0, 25.0
        o = k.ccw([(X0, Y0), (X1, Y0), (X1, Ya), (Xr - 4.2, Ya), (Xr - 4.2, Yb), (X1, Yb), (X1, Y1), (X0, Y1)])
        _classical(g, o, 0, podium, cap_, 4.7)
        g.prism(rect(Xr - 4.2, Xr + 1, Ya, Yb), 0, podium, "C6BEAC", top="CFC8BA")
        for q in range(4):
            g.band(rect(Xr - 4.2, Xr + 1, Ya, Yb), 0, .14, podium * q / 4 + .06, podium * (q + 1) / 4 - .06, g.vary("CDC5B4", .03))
        for q in range(18):
            _column(g, Xr - .5, Ya + (Yb - Ya) * (q + .5) / 18, podium, cap_ - podium, .8)
        ym = (Ya + Yb) / 2
        steps = 22                                                 # the great staircase where history was read aloud
        for q in range(steps):
            g.box((Xr + 1 + 9.2 * (q + .5) / steps, ym, 0), (9.2 / steps + .02, 27, podium * (1 - (q + .3) / steps)), g.vary("CFC8BA", .02))
        for s in (-1, 1):
            g.prism(k.ccw([(Xr + 1, ym + s * 13.5), (Xr + 10.6, ym + s * 13.5), (Xr + 10.6, ym + s * 15.3), (Xr + 1, ym + s * 15.3)]), 0, podium + .3, "C6BEAC", top="DDD7C8")
        full = k.ccw([(X0, Y0), (X1, Y0), (X1, Ya), (Xr + .6, Ya), (Xr + .6, Yb), (X1, Yb), (X1, Y1), (X0, Y1)])
        zt = _entablature(g, full, cap_, 2.9, 1.2)
        attic = k.offset(full, -.7)
        g.walls(attic, zt, top - .6, "D3CBBA")
        for a, d, nr, ln in _sides(attic):                         # attic medallions
            m = max(1, round(ln / 4.55))
            for q in range(m):
                c2 = a + d * (ln * (q + .5) / m) + nr * .1
                g.box((*c2, zt + .9), (2.2, .2, 1.3), "C6BEAC", rot=math.atan2(d.y, d.x))
        g.band(attic, 0, .6, top - .6, top, "DDD7C8", inner=False)
        wells = [rect(20, 48, 72, 98), rect(20, 48, 118, 146)]
        g.cap(attic, top - .05, "BDB5A5", holes=wells, step=8)
        for w in wells:
            g.walls(w, 0, top, "CBC3B2", inward=True, steps=3)
        # ---- the new roof: gold filigree over glass, draped down between the two old buildings to make the entrance
        gold, N = "C8B27C", 26
        z_at = lambda x: 24.6 - 1.6 * math.sin(math.pi * (x - 8) / 52) if x < 60 else 24.6 * max(0, 1 - ((x - 60) / 13.5) ** 2) ** .5 * .97 + .3
        xs = np.linspace(8, 73.2, N)
        yy = lambda v, x: 37.8 + (51 - 37.8) * v
        sag = lambda v: -1.7 * math.sin(math.pi * v)
        rows = [[(float(x), yy(v, x), max(.3, z_at(float(x)) + sag(v))) for v in np.linspace(0, 1, 9)] for x in xs]
        g.grid(rows, None, "LL_Glass", True, cell=lambda i, j: g.vary("A9AF9E", .06))
        g.grid(rows, "8F9488", "LL_Glass", True, flip=True)
        fine = [[(float(x), yy(v, x), max(.3, z_at(float(x)) + sag(v)) + .12) for v in np.linspace(0, 1, 13)] for x in np.linspace(8, 73.2, 58)]
        for i in range(57):
            for j in range(12):
                p, q = (fine[i][j], fine[i + 1][j + 1]) if (i + j) % 2 else (fine[i][j + 1], fine[i + 1][j])
                g.beam(p, q, .16, .1, gold, "LL_Metal", caps=False)
        for r in fine[::6]:
            g.tube(r, .16, gold, "LL_Metal", sides=5)
        for x in np.arange(14, 58, 11):                            # tree-like columns hold it up
            for y in (44.4,):
                g.tube([(x, y, 0), (x, y, 14)], .42, "D9CFB4", sides=8)
                for sx, sy in ((-3.4, -3.4), (3.4, -3.4), (3.4, 3.4), (-3.4, 3.4)):
                    g.tube([(x, y, 14), (x + sx * .5, y + sy * .5, 18.5), (x + sx, y + sy, 22.4)], [.3, .22, .14], "D9CFB4", sides=6)
        # palms along the Padang
        for y in [*np.arange(-40, -18, 7.2), *np.arange(16, 36, 7.2), *np.arange(56, 90, 7.4), *np.arange(130, 166, 7.4)]:
            g.palm((76.5, float(y), 0), rng.uniform(9.5, 12), rng.choice(("leaf", "leaf_dark")), fronds=11, r=3.4)
    ids = ["w170960936", "w46595597"] + sorted(i for i, p in k.MORE[L]["polys"].items() if p["kind"] == "part" and i.startswith("w33412703") or i in ("w334127039", "w334127038", "w334127040", "w334127041", "w334127042", "w334127044", "w334127045", "w334127046", "w334127047", "w334127048", "w699182605"))
    ids = [i for i in dict.fromkeys(ids) if i not in ("w334127043", "w334127050")]
    return Model(L, "National Gallery Singapore", g, height=53.6, replaces=ids, outlines=[k.poly(L, "w170960936"), k.poly(L, "w46595597")], plan=(125, 80, (62, 36)), ao=9,
                 about="Two old buildings, the Supreme Court and City Hall, now form one gallery, the largest museum in Singapore.",
                 source="https://en.wikipedia.org/wiki/National_Gallery_Singapore",
                 shots=[("padang", (232, -52, 12), (80, 30, 20), 40, (110, 40)), ("air", (205, -118, 98), (62, 32, 10), 42, (140, 48)), ("court", (128, -72, 6), (58, -26, 22), 34, (120, 42)), ("hall", (168, 34, 7), (108, 72, 14), 30, (110, 42))])
