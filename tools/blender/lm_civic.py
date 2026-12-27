"""Civic places: Fusionopolis, the National Library, the Ministry of Education and the Lifelong Learning Institute."""
import math

import numpy as np
from mathutils import Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, mix
from lm_model import Model

WHITE = "EFEEE9"


def _curtain(g, o, z0, floors, fh, bay=3.0, window=("557784", "4C6E7C", "5F828D"), panel=("9DB8B6", "A8C1BD", "93B0AF"), share=.42, sill=.14):
    """A flat glass wall: on every floor a pale strip below and a darker window strip above."""
    pts = k.resample(k.ccw(o), bay, True)
    zs = [z0 + fh * f + d for f in range(floors) for d in (0, fh * (1 - share))] + [z0 + fh * floors]
    g.grid([[(x, y, z) for z in zs] for x, y in pts], None, "LL_Glass", False, wrap_i=True, cell=lambda i, j: g.vary((window if j % 2 else panel)[(i * 7 + j) % 3], .05))
    if sill:
        for f in range(1, floors):
            g.band(k.ccw(o), 0, sill, z0 + f * fh - .07, z0 + f * fh + .07, "C9D3D2")


def _truss(g, o, z, h, step=5.2):
    """A storey-high white truss that runs right round a tower."""
    o = k.ccw(o)
    g.walls(k.offset(o, -1.6), z, z + h, "59636A")
    for a, b in ((z - .1, z + .75), (z + h - .75, z + h + .1)):
        g.band(o, -1.8, .35, a, b, WHITE)
    pts = k.resample(o, step, True)
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        lo, hi = z + .7, z + h - .7
        g.beam((*a, lo), (*a, hi), .5, .5, WHITE, caps=False)
        g.beam((*a, lo if i % 2 else hi), (*b, hi if i % 2 else lo), .6, .5, WHITE, caps=False)


def _garden_floor(g, o, z, h, trees=True):
    """An open floor: white columns, a glass wall set well back, and planting along the edge."""
    o, rng = k.ccw(o), g.rng
    g.walls(k.offset(o, -3.0), z, z + h, None, "LL_Glass", cell=lambda i, j: g.vary("4C666C", .1))
    g.cap(o, z + .03, "BDB6A8")
    g.cap(o, z + h - .03, "DAD8D0", up=False)
    for x, y in k.resample(k.offset(o, -.6), 7.5, True):
        g.cyl((x, y, z), .38, h, WHITE, sides=8, cap=False)
    g.band(o, -.1, .12, z, z + 1.0, "C9D3D2")
    if trees:
        for x, y in k.resample(k.offset(o, -1.3), 2.6, True):
            g.tuft((x, y, z + .3), (0, 0, 1), rng.uniform(1.0, 1.7), rng.choice(("leaf", "leaf_dark", "leaf_light")), 8, droop=.2)


# ================================================================ 12. Fusionopolis
def fusionopolis():
    L = "fusionopolis"
    g = Geo(121)
    rng = g.rng
    heart, fh, z0 = Vector((-51.2, -25.6)), 4.3, 16.0

    def tower(o, storeys, trusses, gardens):
        o = k.ccw(o)
        c = Vector(k.centroid(o))
        out = (c - heart).normalized()
        reach = [(Vector(p) - c).dot(out) for p in o]
        H = z0 + (storeys - 4) * fh
        far, drop = max(reach), 10.0

        def crown(x, y):                                           # the roof rolls over towards the street
            t = max(0.0, min(1.0, ((Vector((x, y)) - c).dot(out) - far + 17) / 17))
            return H - drop * (1 - math.sqrt(1 - t * t * .995))
        g.walls(k.offset(o, -5), 0, z0, None, "LL_Glass", 3, cell=lambda i, j: g.vary("46565C", .1))
        for x, y in k.resample(k.offset(o, -1.6), 9.5, True):
            g.cyl((x, y, 0), .7, z0, WHITE, sides=12, cap=False)
        g.cap(o, z0 - .1, "D5D6D2", up=False)
        top, f = storeys - 3, 4
        while f < top:                                             # storeys are counted from the ground, as in the building
            z = z0 + (f - 4) * fh
            if f in trusses:
                _truss(g, o, z, fh)
                f += 1
            elif f in gardens:
                _garden_floor(g, o, z, fh)
                f += 1
            else:
                run = 1
                while f + run < top and f + run not in trusses and f + run not in gardens:
                    run += 1
                _curtain(g, o, z, run, fh)
                f += run
        zb = z0 + (top - 4) * fh
        ring = k.resample(o, 2.6, True)
        g.walls(ring, zb, lambda x, y: crown(x, y), None, "LL_Glass", 6, cell=lambda i, j: g.vary("46687A" if j % 2 else "A3BEBD", .06))
        g.cap(ring, lambda x, y: crown(x, y), "A9B8BA", step=4)
        edge = [Vector((x, y, crown(x, y) + .2)) for x, y in ring]
        g.tube(edge, .55, WHITE, sides=6, closed=True, smooth=False)
        rail = [Vector((x, y, crown(x, y) + 2.4)) for x, y in k.offset(ring, .5)]
        g.tube(rail, .16, WHITE, sides=5, closed=True)
        for i in range(0, len(ring), 2):                           # an open lattice stands above the roof edge
            g.beam(edge[i], rail[(i + 1) % len(ring)], .14, .14, WHITE, caps=False)
            g.beam(edge[i], rail[i - 1], .14, .14, WHITE, caps=False)
        return H
    tops = [tower(k.poly(L, "w173033567"), 24, (4, 12, 19), (8,)), tower(k.poly(L, "w173033568"), 22, (4, 11, 17), (7,)), tower(k.poly(L, "w173033570"), 22, (4, 11, 17), (8,))]
    # low floors of shops that tie the three towers together
    pod = k.poly(L, "w175841411")
    g.facade(k.offset(pod, -5.5), 0, 3, 4.2, ("5D7B80", "6B898C"), bay=4, band=.6, depth=.6, band_color=WHITE, vary=.07, parapet=.8, roof="C4C0B4")
    # the theatre: a great grey sphere held between the towers, five to ten storeys up
    ball, R = (heart.x, heart.y, 34.0), 10.8
    g.ball(ball, R, "8F989D", "LL_Metal", nu=48, nv=28)
    for q in range(1, 9):
        t = math.pi * q / 9
        g.tube([(ball[0] + (R + .04) * math.sin(t) * math.cos(a), ball[1] + (R + .04) * math.sin(t) * math.sin(a), ball[2] + (R + .04) * math.cos(t)) for a in (TAU * j / 48 for j in range(48))], .07, "6F787D", sides=4, closed=True)
    for q in range(12):
        a = TAU * q / 12
        g.tube([(ball[0] + (R + .04) * math.sin(t) * math.cos(a), ball[1] + (R + .04) * math.sin(t) * math.sin(a), ball[2] + (R + .04) * math.cos(t)) for t in np.linspace(.25, math.pi - .25, 17)], .07, "6F787D", sides=4, caps=False)
    g.cyl((ball[0], ball[1], 12), 3.0, 14, "BFC3C2", sides=20, cap=False)
    # the arched glass concourse that leads in from the street
    a, b, r = Vector((-66.4, -60.0)), Vector((-55.6, -36.5)), 7.3
    d = (b - a).normalized()
    s = Vector((-d.y, d.x))
    arch = [[(*(a + (b - a) * i / 9 + s * r * math.cos(t)), 11.5 + r * math.sin(t)) for t in np.linspace(0, math.pi, 15)] for i in range(10)]
    g.grid(arch, None, "LL_Glass", True, flip=True, cell=lambda i, j: g.vary("86AAAC", .07))
    g.grid(arch, "6E8F93", "LL_Glass", True)
    for row in arch:
        g.tube(row, .24, WHITE, sides=6)
    for j in range(0, 15, 2):
        g.tube([r_[j] for r_ in arch], .13, WHITE, sides=5)
    canopy = k.poly(L, "w683302175")
    g.prism(canopy, 6.2, 6.6, "DDE3E0", top="B9CBCB", bottom=True)
    for x, y in k.resample(k.offset(canopy, -1.2), 9, True):
        g.cyl((x, y, 0), .25, 6.2, WHITE, sides=8, cap=False)
    # sky bridges
    for p, q, z in (((-21.5, -21), (-24.5, -2.5), 58.5), ((-21.5, -21), (-24.5, -2.5), 79.5), ((-60.5, -10), (-51, -9), 58.5), ((-60.5, -10), (-51, -9), 75.5)):
        g.beam((*p, z), (*q, z), 3.4, .5, WHITE)
        g.beam((*p, z + 3.4), (*q, z + 3.4), 3.6, .4, WHITE)
        g.beam((*p, z + 1.8), (*q, z + 1.8), 3.0, 2.9, "5F8088", "LL_Glass")

    # ---- Galaxis: a 17-storey block that folds round a plaza, with a lower wing to the north
    main = k.ccw([(-5.2, -21.8), (-3.4, -26.2), (4.6, -30.7), (38.8, -16.5), (47.9, -12.3), (48.5, -6.2), (45.6, -1.3), (91.7, 95.9), (70.2, 98.6), (57.5, 90.2), (44.4, 66.9), (22.9, 28.8), (17.5, 31.1), (9, 21.6), (2.8, 7.2), (-4.1, -16.3)])
    main = k.ccw(k.fillet(main, 5, 4))
    gh, gz = 4.2, 0.0
    for lo, hi, kind in ((0, 1, "lobby"), (1, 5, "glass"), (5, 6, "garden"), (6, 11, "glass"), (11, 12, "garden"), (12, 17, "glass")):
        z = gz + lo * gh
        if kind == "glass":
            g.facade(main, z, hi - lo, gh, ("6E99A3", "7DA6AE", "5F8A96"), bay=2.6, band=.55, depth=.45, band_color="E6EAE7", vary=.05, fin=.3, fin_w=.12, fin_color="DCE2E0", fin_every=2, top_band=False, roof=None)
        elif kind == "garden":
            _garden_floor(g, main, z, gh)
        else:
            g.walls(k.offset(main, -4), z, z + gh, None, "LL_Glass", cell=lambda i, j: g.vary("5D7B80", .1))
            g.cap(main, z + gh - .05, "D5D6D2", up=False)
            for x, y in k.resample(k.offset(main, -1), 9, True):
                g.cyl((x, y, 0), .5, gh, WHITE, sides=10, cap=False)
    H = gz + 17 * gh
    g.band(main, -.4, .9, H - .3, H + 1.4, WHITE, inner=True)
    g.cap(main, H + .05, "BDB9AE", step=7)
    for q in range(5):                                             # roof plant and gardens
        x, y = lerp((40, 12), (72, 82), q / 4)
        g.box((x, y, H), (13, 9, 3.4), "D3D6D3", rot=1.128)
    for _ in range(20):
        x, y = rng.uniform(0, 40), rng.uniform(-24, 18)
        if k.inside((x, y), k.offset(main, -4)):
            g.tree((x, y, H), rng.uniform(3.5, 5.5), blobs=3)
    wing = [(70.2, 98.6), (49.6, 104.2), (24.3, 118.4), (20, 120.7), (16.8, 115), (21.1, 112.7), (7.5, 88.6), (44.4, 66.9), (57.5, 90.2)]
    g.facade(wing, 0, 5, 4.4, ("6E99A3", "7DA6AE"), bay=3, band=.8, depth=.7, band_color="E6EAE7", vary=.06, parapet=1.0, roof=None)
    g.lawn(k.offset(k.ccw(wing), -1.4), 22.15, "leaf")
    for _ in range(14):
        x, y = rng.uniform(12, 62), rng.uniform(72, 116)
        if k.inside((x, y), k.offset(k.ccw(wing), -3)):
            g.tree((x, y, 22.1), rng.uniform(4, 6), blobs=3)
    ids = ["w175841411", "w173033567", "w173033568", "w173033570", "w683302175", "w175841412"]
    return Model(L, "Fusionopolis and Galaxis", g, height=max(tops) + 2.5, replaces=ids, outlines=[k.poly(L, i) for i in ids], plan=(125, 125, (0, 20)), ao=10,
                 about="Researchers, companies and shops share these linked towers at one-north. The round shape between them holds a theatre.",
                 source="https://trendsideas.com/stories/power-house-1",
                 shots=[("street", (-168, -206, 8), (-30, -14, 50), 30, (220, 42)), ("air", (-210, -220, 170), (0, 15, 40), 38, (220, 48)), ("mouth", (-86, -96, 6), (-56, -34, 30), 26, (215, 45)), ("east", (250, -60, 60), (12, 24, 40), 34, (120, 40))])


# ================================================================ 13. The National Library
def national_library():
    L = "national_library"
    g = Geo(131)
    rng = g.rng
    fh, z0, n, top = 5.1, 13.2, 12, 90.0
    H = z0 + n * fh
    glass = ("6C9094", "7B9EA0", "5F8388")
    with g.frame(k.place((-63.7, -7.4), (.797, -.604))):           # X runs along the south-west wall, Y towards the north-east
        A = k.rect(.6, 94.4, .2, 37.5)
        pod, R = (81.6, 84.6), 8.2                                 # a round tower at the east corner carries the glass Pod
        long = [(-3.6, 57), (-6.4, 66.4), (-4.6, 78), (-.6, 88.6), (4.4, 94.6), (9, 93.6), (13, 90.2), (25, 84.6), (36, 82), (46.5, 81), (57, 81), (67, 82)]
        bend = [(pod[0] + R * math.cos(t), pod[1] + R * math.sin(t)) for t in np.linspace(3.3, -.2, 14).tolist()]
        rest = [(94.2, 79), (94.4, 66), (94.4, 53), (80, 50.5), (62, 50.5), (45, 52.4), (25, 55), (10, 56)]
        B, foot = k.ccw([*long, *bend, *rest]), k.ccw([*long, (75.6, 87), (81.6, 91.6), (88, 87), *rest])
        # an open civic plaza under both blocks
        for o, feet in ((A, A), (B, foot)):
            g.walls(k.offset(feet, -7), 0, z0, None, "LL_Glass", 2, cell=lambda i, j: g.vary("56757A", .1))
            g.cap(o, z0, "DDDCD5", up=False)
            for x, y in k.resample(k.offset(feet, -1.3), 9.2, True):
                g.cyl((x, y, 0), .62, z0, WHITE, sides=12, cap=False)
        g.cap(k.rect(-4, 97, -2, 97), .08, "C6BFB1", step=9)

        def side(o, i, deep=1.7, skip=None):
            """One glazed wall with deep white sunshade blades at every floor and slimmer ones between."""
            a, b = Vector(o[i]), Vector(o[(i + 1) % len(o)])
            ln = (b - a).length
            d = (b - a) / ln
            nr = Vector((d.y, -d.x))
            m = max(1, round(ln / 2.7))
            for f in range(n):
                if skip and f in skip:
                    continue
                z = z0 + f * fh
                g.grid([[(*(a + d * ln * j / m), zz) for zz in (z, z + 1.1, z + fh)] for j in range(m + 1)], None, "LL_Glass", False, cell=lambda j, r: g.vary("C3CFCC" if r == 0 else glass[(j + f) % 3], .05))
                c = a + d * ln / 2 + nr * deep / 2
                rot = math.atan2(d.y, d.x)
                g.box((*c, z - .12), (ln + .1, deep, .24), WHITE, rot=rot, bottom=True)
                c = a + d * ln / 2 + nr * deep * .3
                g.box((*c, z + fh * .62), (ln, deep * .6, .14), WHITE, rot=rot, bottom=True)
        # the long south-west wall is solid white panels that keep out the afternoon sun
        cols, rows = 34, n * 2
        end = .6 + 93.8 * 4 / cols                                 # the west corner is glass and open terraces instead
        g.grid([[(.6 + 93.8 * i / cols, .2, z0 + n * fh * j / rows) for j in range(rows + 1)] for i in range(cols + 1)], None, "LL_Paint", False, cell=lambda i, j: g.vary("EFEEE9", .022) if i > 3 else None)
        for i in range(4, cols + 1):
            x = .6 + 93.8 * i / cols
            g.beam((x, .12, z0), (x, .12, H), .08, .1, "D2D2CC", up=(0, 1, 0), caps=False)
        for _ in range(26):
            i, j = rng.randrange(5, cols - 1), rng.randrange(1, rows - 1)
            x, z = .6 + 93.8 * i / cols, z0 + n * fh * j / rows
            g.box((x + 1.38, .12, z + .5), (2.0, .14, 1.5), glass[1], "LL_Glass", bottom=True)
        side(A, 1)                                                 # south-east, atrium and Victoria Street sides
        side(A, 2, 1.0)
        a = [(.6, 37.5), (.6, 13)]
        side(k.ccw([a[0], a[1], (50, 13), (50, 37.5)]), next(i for i, p in enumerate(k.ccw([a[0], a[1], (50, 13), (50, 37.5)])) if p == (.6, 37.5)))
        for f in range(n):                                         # sky terraces open the corner in two tall steps
            z = z0 + f * fh
            if f in (1, 2, 5, 6):
                if f in (1, 5):
                    g.cap(k.rect(.6, end, .3, 13), z + .05, "B9AF9C")
                    g.walls(k.rect(end, end + .8, .3, 13), z, z + 2 * fh, "D9DAD4")
                    g.quad((.6, 13, z), (end, 13, z), (end, 13, z + 2 * fh), (.6, 13, z + 2 * fh), "DDDDD7")
                    g.cap(k.rect(.6, end, .3, 13), z + 2 * fh - .05, "DDDCD5", up=False)
                    for x, y in ((1.2, 1), (1.2, 12.3), (end - .6, 1)):
                        g.beam((x, y, z), (x, y, z + 2 * fh), .9, .9, WHITE, caps=False)
                    for q in range(6):
                        g.tree((rng.uniform(3.4, 8.6), rng.uniform(3.4, 10), z), rng.uniform(4.5, 6.8), blobs=3)
                    g.beam((.7, .3, z + .5), (.7, 13, z + .5), .2, 1.1, "C9D3D2")
                    g.beam((.7, .3, z + .5), (end, .3, z + .5), .2, 1.1, "C9D3D2")
            else:
                g.grid([[(.6, y, zz) for zz in (z, z + 1.1, z + fh)] for y in np.linspace(13, .2, 6)], None, "LL_Glass", False, cell=lambda j, r: g.vary("C3CFCC" if r == 0 else glass[j % 3], .05))
                g.grid([[(x, .2, zz) for zz in (z, z + 1.1, z + fh)] for x in np.linspace(.6, end, 5)], None, "LL_Glass", False, cell=lambda j, r: g.vary("C3CFCC" if r == 0 else glass[j % 3], .05))
                g.box((-.25, 5.8, z - .12), (1.7, 14.4, .24), WHITE, bottom=True)
                g.box((end / 2 + .8, -.55, z - .12), (end - .4, 1.7, .24), WHITE, bottom=True)
        g.cap(A, H + .02, "BDB8AB", step=7)
        # the curved block: a white grid on its hollow north-east face, bands of glass elsewhere
        for i in range(len(B)):
            p, q = B[i], B[(i + 1) % len(B)]
            mid = lerp(p, q, .5)
            if p in bend and q in bend:                            # the rounded corner
                g.grid([[(*e, z0 + f * fh + d) for f in range(n) for d in (0, 1.1)] + [(*e, H)] for e in (p, q)], None, "LL_Glass", False, cell=lambda j, r: g.vary(glass[(i + r) % 3] if r % 2 else "C3CFCC", .05))
            elif mid[1] > 80 and 9 < mid[0] < 93:                  # concave grid
                P, Q = Vector(p), Vector(q)
                ln = (Q - P).length
                d = (Q - P) / ln
                nr = Vector((d.y, -d.x))
                m = max(1, round(ln / 5.2))
                g.grid([[(*(P + d * ln * j / m - nr * 1.0), z0 + fh * f) for f in range(n + 1)] for j in range(m + 1)], None, "LL_Glass", False, cell=lambda j, f: g.vary(("3F545B", "4C646B", "37494F")[(j + 2 * f) % 3], .08))
                for f in range(n + 1):
                    c = P + d * ln / 2 - nr * .35
                    g.box((*c, z0 + f * fh - .3), (ln + .1, 1.5, .6), WHITE, rot=math.atan2(d.y, d.x), bottom=True)
                for j in range(m):
                    c = P + d * ln * j / m
                    g.beam((*c, z0), (*c, H), 1.05, 1.1, WHITE, up=(nr.x, nr.y, 0), caps=False)
            elif mid[0] < 10 and mid[1] > 56 and i % 2:            # white panels on part of the rounded end
                g.grid([[(*lerp(p, q, j / 3), z0 + fh * f / 2) for f in range(2 * n + 1)] for j in range(4)], None, "LL_Paint", False, cell=lambda j, f: g.vary("EFEEE9", .02))
            else:
                side(B, i, 1.5 if mid[1] > 58 else .8)
        for f in range(n):
            z = z0 + f * fh
            g.revolve([(R - .3, z - .12), (R + 1.5, z - .12), (R + 1.5, z + .12), (R - .3, z + .12)], (*pod, 0), WHITE, sides=30, smooth=False, a0=-.26, a1=3.36)
        g.cap(B, H + .02, "BDB8AB", step=7)
        # bridges across the atrium, and the louvred fans that shade its mouth
        for f in range(1, n):
            z = z0 + f * fh
            for x in ((22, 70) if f % 2 else (46,)):
                far = float(np.interp(x, (10, 25, 45, 62, 80), (56, 55, 52.4, 50.5, 50.5)))
                g.beam((x, 37.5, z), (x, far, z), 3.2, .5, "D9DAD4")
                for e in (-1.55, 1.55):
                    g.beam((x + e, 37.5, z + .8), (x + e, far, z + .8), .08, 1.1, "8FB0B2", "LL_Glass")
            if f % 2:
                fan = [(.6, 37.8), (-3.4, 41), (-5.4, 46), (-5.4, 51.5), (-3.8, 56.6), (6, 56), (6, 38)]
                g.band(k.ccw(fan), -.35, .1, z + 1.8, z + 2.3, WHITE, inner=True)
                for q in range(15):
                    t = q / 14
                    g.beam((-5.0 * math.sin(math.pi * min(1, .12 + t * .82)) ** .7, 38.4 + 17.6 * t, z + 2.05), (6, 38.4 + 17.6 * t, z + 2.05), .5, .1, "DADCD6", caps=False)
                g.beam((3, 38, z - 1.6), (-4.6, 47, z + 1.9), .3, .3, WHITE, caps=False)
                g.beam((3, 56, z - 1.6), (-4.6, 50, z + 1.9), .3, .3, WHITE, caps=False)
        # roof gardens under a great louvred brim
        for o, reach in ((k.ccw(k.fillet(A, 9, 5)), 3.0), (k.ccw([*long, (67, 50.5), *rest[4:]]), 3.2)):
            g.band(o, -4.6, reach, top - 1.4, top - .5, WHITE, inner=True)
            g.band(o, reach - .1, reach + .35, top - 1.8, top, "F6F5F1", inner=True)
            inner = k.offset(o, -4.6)
            lo, hi = min(p[0] for p in inner), max(p[0] for p in inner)
            for x in np.arange(lo + .8, hi, 1.5).tolist():         # open louvres reach in from the brim
                ts = k.cut(inner, (x, 0), (0, 1))
                if len(ts) > 1:
                    a, b = ts[0], ts[-1]
                    for s, e in ([(a, b)] if b - a < 15 or min(x - lo, hi - x) < 7 else [(a, a + 7), (b - 7, b)]):
                        g.beam((x, s, top - 1.0), (x, e, top - 1.0), .3, .34, WHITE)
            for x, y in k.resample(k.offset(o, -1.8), 11, True):
                g.cyl((x, y, H), .42, top - 1.4 - H, WHITE, sides=10, cap=False)
            body = k.offset(o, -8)
            g.facade(body, H, 2, 4.4, glass, bay=3, band=.4, depth=.3, band_color=WHITE, vary=.06, parapet=.4, roof="CFCBC0")
            for x, y in k.resample(k.offset(o, -4.2), 6.5, True):
                g.tree((x, y, H), rng.uniform(4, 6), blobs=3)
        # The Pod: a round glass room that looks out from the top of the corner
        r, zp = R + .5, 78.4
        g.revolve([(R - 1.6, H), (R - 1.6, zp - 2.2), (r + .3, zp - .9), (r + .4, zp - .1), (r, zp)], (*pod, 0), WHITE, sides=40)
        g.loft([[(pod[0] + rr * math.cos(TAU * i / 40), pod[1] + rr * math.sin(TAU * i / 40), z) for i in range(40)] for rr, z in ((r, zp), (r + .9, zp + 5.6))], None, "LL_Glass", False, cell=lambda i, j: g.vary("4F827C", .08))
        for i in range(20):
            t = TAU * i / 20
            g.beam((pod[0] + r * math.cos(t), pod[1] + r * math.sin(t), zp), (pod[0] + (r + .95) * math.cos(t), pod[1] + (r + .95) * math.sin(t), zp + 5.6), .16, .24, WHITE, up=(math.cos(t), math.sin(t), 0), caps=False)
        g.revolve([(r + .8, zp + 5.6), (r + 2.2, zp + 5.8), (r + 2.3, zp + 6.6), (r, zp + 7.4), (3, zp + 8.3), (0, zp + 8.4)], (*pod, 0), WHITE, sides=40)
        for x, y in ((-2.5, 8), (-2.5, 20), (-2.6, 32), (97.5, 12), (97.5, 26), (97.5, 40), (97.3, 64)):
            g.tree((x, y, 0), rng.uniform(9, 12))
    return Model(L, "National Library", g, height=top, replaces=["w44414539"], outlines=[k.poly(L, "w44414539")], plan=(78, 105, (0, 0)), ao=10,
                 about="Bridges join the two blocks of this 16-storey library. White blades shade its windows and light shelves bring in daylight.",
                 source="https://www.nlb.gov.sg/main/article-detail?cmsuuid=513772a1-771d-4c18-bbc1-72522ebc0ba7",
                 shots=[("victoria", (-140, 118, 8), (-14, 10, 45), 27, (285, 42)), ("northeast", (150, 96, 12), (8, 6, 46), 29, (60, 42)), ("air", (-150, 80, 170), (0, 2, 46), 34, (260, 50)), ("south", (-88, -150, 20), (-12, -4, 45), 29, (230, 40))])


# ================================================================ 14. Ministry of Education
def moe_hq():
    L = "moe_hq"
    g = Geo(141)
    rng = g.rng
    stone, slab = "CFCBC3", "DAD6CE"
    green = ("4F7470", "5C827C", "456863")
    p = lambda i: k.poly(L, "w15630307" + str(i))

    # ---- the taller tower: glass behind deep sunshades, with granite corners
    o, n, H = p(86), 23, 80.5
    fh = H / n
    g.walls(o, 0, H, None, "LL_Glass", n, cell=lambda i, j: g.vary(green[(i + j) % 3], .07))
    for f in range(1, n + 1):
        z = f * fh
        g.band(o, 0, .45, z - .5, z + .22, slab)
        if f < n:
            for h, d in ((.36, 1.25), (.52, 1.05), (.68, .85)):    # three slim shades to every window
                g.band(o, d - .32, d, z + fh * h, z + fh * h + .07, "C3C2BC", inner=True)
    for i, (x, y) in enumerate(o):
        a, b = Vector(o[i - 1]), Vector(o[(i + 1) % len(o)])
        c = Vector((x, y))
        if (c.x - a.x) * (b.y - c.y) - (c.y - a.y) * (b.x - c.x) > 0:   # a corner that points outwards
            for q in (a, b):
                d = (q - c).normalized()
                m = c + d * 1.1
                nr = Vector((d.y, -d.x)) if q is b else Vector((-d.y, d.x))
                g.box((*(m + nr * .35), 0), (2.2, 1.5, H + .3), stone, rot=math.atan2(d.y, d.x))
        nxt = Vector(o[(i + 1) % len(o)])
        ln = (nxt - c).length
        if ln > 20:                                                # upright brackets carry the shades
            d = (nxt - c) / ln
            nr = Vector((d.y, -d.x))
            for q in range(1, round(ln / 4.2)):
                e = c + d * ln * q / round(ln / 4.2) + nr * .75
                g.beam((*e, fh), (*e, H - .5), .14, 1.0, "BDBBB4", up=(nr.x, nr.y, 0), caps=False)
    # a glazed top floor under a broad wing of a roof
    crown = p(76)
    g.facade(crown, H, 2, 3.9, green, bay=3, band=.4, depth=.3, band_color=slab, vary=.06, parapet=.2, roof="B9B6AE")
    wing = k.ccw([(-54.0, 6.5), (-26.6, -15.2), (-4.2, 12.6), (-13.2, 19.7), (-22.8, 27.1), (-31.8, 34.2)])
    c = Vector(k.centroid(wing))
    ax = Vector((.777, -.62)).normalized()
    lift = lambda x, y: 89.4 + 2.4 * (((Vector((x, y)) - c).dot(ax)) / 19) ** 2
    big = k.resample(k.offset(wing, 1.6), 3.5, True)
    g.cap(big, lift, "D9DAD6", step=4)
    g.cap(big, lambda x, y: lift(x, y) - 1.0, "C2C4C0", up=False, step=4)
    g.walls(big, lambda x, y: lift(x, y) - 1.0, lift, "E6E6E1")
    for x, y in k.resample(k.offset(crown, .8), 9, True):
        g.beam((x, y, H + .3), (*lerp((x, y), tuple(c), -.12), lift(x, y) - .9), .4, .4, slab, caps=False)

    # ---- the second tower: a plain grid of square windows, and the lift core behind it
    o2 = p(77)
    g.pierced(o2, 0, 18, 70 / 18, 3.4, slab, green, .8, .55, .3)
    g.band(o2, -.4, .35, 69.6, 71.4, slab, inner=True)
    g.cap(o2, 70.02, "B9B6AE")
    core = p(85)
    g.prism(core, 70, 100, stone, top="B9B6AE", steps=8)
    for q in range(1, 8):
        g.band(core, 0, .12, 70 + q * 3.75 - .06, 70 + q * 3.75 + .06, "B5B2AA")

    # ---- the podium: offices, a drum-shaped hall and the long curved glass front
    for i, z1 in ((78, 21.0), (84, 21.0), (80, 21.0)):
        g.facade(p(i), 0, 5, z1 / 5, green, bay=3.2, band=.9, depth=.4, band_color=slab, vary=.07, parapet=.8, roof="C4C0B6")
    drum = p(82)
    g.facade(drum, 21, 1, 5.0, green, bay=2.4, band=0, vary=.06, top_band=False, roof=None)
    g.band(drum, -.4, .5, 25.4, 27.0, slab, inner=True)
    g.cap(drum, 26.2, "C4C0B6")
    pod = k.ccw([tuple(q) for q in k.spline(p(81), 28, closed=True)])
    g.walls(pod, 0, 29, None, "LL_Glass", 9, cell=lambda i, j: g.vary(("6F9C98", "7FA9A3")[(i + j) % 2], .06))
    for q in range(1, 10):
        g.band(pod, 0, .12, 29 * q / 9 - .08, 29 * q / 9 + .08, "C3C8C4")
    g.band(pod, -.3, .3, 28.6, 29.6, slab, inner=True)
    g.cap(pod, 29, "C4C0B6")
    front = p(79)
    g.prism(front, 7.6, 17.4, slab, top="C4C0B6", bottom=True)
    arc = k.spline([(-37.3, -7.6), (-30, -15.9), (-25, -20.4), (-20.3, -23.3), (-15.7, -25.7), (-8.5, -28.6), (-.8, -31.1), (6.3, -32.7), (12.5, -33.6), (21.2, -34), (28.1, -33.8), (34.6, -33.1), (40.3, -31.9), (45.1, -30.5)], 45)
    t = np.gradient(arc, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nr = np.stack([t[:, 1], -t[:, 0]], 1)
    lean = lambda z: .5 + .05 * (z - 7) if z > 7 else .5            # the glass leans out a little as it climbs
    zs = np.linspace(7.4, 19.6, 9)
    g.grid([[(*(a + m * lean(z)), z) for z in zs] for a, m in zip(arc, nr)], None, "LL_Glass", True, cell=lambda i, j: g.vary(("5C827C", "6B918A", "527873")[(i + j) % 3], .06))
    for z in np.linspace(7.4, 20.2, 12):                           # long rails that sweep round the front
        g.tube([(*(a + m * (lean(z) + .45)), z) for a, m in zip(arc, nr)], .1, "BDBEB8", sides=5)
    for i in range(0, 45, 3):
        a, m = arc[i], nr[i]
        g.beam((*(a + m * (lean(7.4) + .25)), 7.2), (*(a + m * (lean(20.2) + .25)), 20.4), .14, .4, "C9CAC4", up=(*m, 0), caps=False)
        if i % 6 == 0:
            q = a - m * 1.6
            g.cyl((*q, 0), .75, 7.7, stone, sides=14, cap=False)
    # the fan-shaped louvred roof over the terrace
    m = 34
    inner = [arc[8 + i] - nr[8 + i] * 13.5 for i in range(m)]
    outer = [arc[8 + i] - nr[8 + i] * 1.5 for i in range(m)]
    rise = lambda i, v: 25.6 + 4.2 * math.sin(math.pi * (i / (m - 1) * .8 + .1)) * (1 - .35 * v)
    for v in np.linspace(0, 1, 15):
        g.tube([(*(inner[i] * (1 - v) + outer[i] * v), rise(i, v)) for i in range(0, m, 2)] + [(*(inner[-1] * (1 - v) + outer[-1] * v), rise(m - 1, v))], .13 if 0 < v < 1 else .34, "E3E3DD", sides=4)
    for i in range(0, m, 4):
        g.tube([(*(inner[i] * (1 - v) + outer[i] * v), rise(i, v) - .25) for v in np.linspace(0, 1, 6)], .2, "D3D3CC", sides=5)
        b = inner[i] * .5 + outer[i] * .5
        g.tube([(*b, 17.4), (*b, rise(i, .5) - .2)], .2, "D3D3CC", sides=7, caps=False)
    court = k.ccw([(-14.4, -.1), (-6.1, 10.3), (13.7, -5.5), (5.3, -15.8)])
    g.lawn(k.offset(court, -1), .1, "leaf")
    for x, y in ((-6, 0), (2, -5), (4, -9), (-2, 4)):
        g.tree((x, y, .1), rng.uniform(8, 11))
    for i in (4, 13, 22, 31, 40):
        q = arc[i] + nr[i] * 5.5
        g.tree((*q, 0), rng.uniform(8, 10.5))
    ids = ["r21452129"] + ["w15630307" + str(i) for i in (75, 76, 77, 78, 79, 80, 81, 82, 84, 85, 86)]
    return Model(L, "Ministry of Education", g, height=100.0, replaces=ids, outlines=[k.poly(L, "r21452129"), p(86), p(77), p(82)], plan=(68, 115, (2, 5)), ao=9,
                 about="The people who plan Singapore's schools work in this 24-storey building, which the ministry moved into in 2000.",
                 source="https://www.nlb.gov.sg/main/image-detail?cmsuuid=7b062873-7ea3-4433-848e-3a6170866f93",
                 shots=[("road", (18, -146, 6), (-6, 0, 44), 28, (200, 44)), ("air", (118, -140, 130), (-6, 2, 40), 34, (160, 46)), ("west", (-168, -70, 24), (-10, 5, 48), 32, (240, 40))])


# ================================================================ 24. Lifelong Learning Institute
def lifelong_learning():
    """Matched to the architects' photographs: golden fins on grey and glass, and two dark granite prows with a gap of planted balconies between them."""
    L = "lifelong_learning"
    g = Geo(241)
    rng = g.rng
    outline = k.poly(L, "w306787830")
    n, fh = 9, 4.8
    H = n * fh
    glass, panel, gold, steel, timber, line = ("587A80", "6A8B8E", "4B6B73"), "8B8F93", "E3A93C", "4B4E53", "C08552", "D9DCDC"
    M = k.place((-73.5, 31.7), (65.2, 12.6))                       # X runs east along the north front, Y out towards the road
    back = M.inverted()
    F, SW, _, _, SE, NE, NW, Q, P1, P2 = [tuple((back @ Vector((*p, 0))).xy) for p in outline]
    base = [F, SW, SE, NE, NW, Q, P1, P2]
    c0, c1, deep = 41.4, 48.0, 2.4                                 # a planted slit divides the north front
    body = [F, SW, SE, NE, (c1, 0), (c1, -deep), (c0, -deep), (c0, 0), NW, Q, P1, P2]

    def skin(a, b, gaps=()):
        """Floors of glass and grey panels in a shifting rhythm, with golden fins, from a to b (outside on the right)."""
        a, b = Vector(a), Vector(b)
        ln = (b - a).length
        d = (b - a) / ln
        nr, rot = Vector((d.y, -d.x)), math.atan2(d.y, d.x)
        m = round(ln / 1.15)
        w, rows = ln / m, []
        for f in range(n):
            q = rng.randrange(6)
            rows.append(["ygoygg"[(j + q) % 6] if rng.random() < .88 else rng.choice("go") for j in range(m)])
        free = lambda j, f: not any(s0 < (j + .5) * w < s1 and f0 <= f < f1 for s0, s1, f0, f1 in gaps)
        P = [[(*(a + d * w * j), f * fh) for f in range(n + 1)] for j in range(m + 1)]
        g.grid(P, None, "LL_Glass", False, cell=lambda j, f: g.vary(rng.choice(glass), .07) if rows[f][j] == "g" and free(j, f) else None)
        g.grid(P, None, "LL_Paint", False, cell=lambda j, f: g.vary(panel, .05) if rows[f][j] != "g" and free(j, f) else None)
        for f, row in enumerate(rows):
            ends = [0.0, *(e for s0, s1, f0, f1 in sorted(gaps) if f0 < f < f1 for e in (s0, s1)), ln]
            for s0, s1 in zip(ends[::2], ends[1::2]):
                g.box((*(a + d * (s0 + s1) / 2 + nr * .1), f * fh - .1), (s1 - s0, .2, .2), line, rot=rot, bottom=True)
            for j, c in enumerate(row):
                if c == "y" and free(j, f):
                    g.box((*(a + d * w * (j + .5) + nr * .13), f * fh + .16), (.68, .26, fh - .32), g.vary(gold, .04), rot=rot, bottom=True)

    def picture(a, b, s0, s1, f0, f1, out=1.6, t=.6):
        """A white picture frame that stands out from the wall, lined with timber, round a balcony and a glass room."""
        with g.frame(k.place(a, Vector(b) - Vector(a))):            # X along the wall, Y into the building
            z0, z1 = f0 * fh + (.15 if f0 else .1), f1 * fh - .15
            ring = lambda e, y, sill: [(s0 + e, y, z0 + sill), (s1 - e, y, z0 + sill), (s1 - e, y, z1 - e), (s0 + e, y, z1 - e)]
            wall, lip, front, room = ring(0, .05, 0), ring(0, -out, 0), ring(t, -out, .35 if f0 else .02), ring(t + 1.1, 2.6, .35 if f0 else .02)
            for i in range(4):
                j = (i + 1) % 4
                g.quad(wall[i], wall[j], lip[j], lip[i], WHITE)
                g.quad(lip[i], lip[j], front[j], front[i], WHITE)
                g.quad(front[i], front[j], room[j], room[i], "CFC6B6" if i == 0 else g.vary(timber, .05))
            m, rows = max(2, round((s1 - s0) / 1.5)), 2 * (f1 - f0)
            g.grid([[(*lerp(room[0][:2], room[1][:2], i / m), lerp(room[0][2], room[2][2], j / rows)) for j in range(rows + 1)] for i in range(m + 1)], None, "LL_Glass", False, cell=lambda i, j: g.vary(rng.choice(glass), .08))
            for i in range(m + 1):
                x = lerp(room[0][0], room[1][0], i / m)
                g.beam((x, 2.52, room[0][2]), (x, 2.52, room[2][2]), .1, .12, steel, up=(0, 1, 0), caps=False)
            if f0:
                x0, x1, z = s0 + t, s1 - t, z0 + .35
                g.box(((x0 + x1) / 2, -out + .25, z), (x1 - x0, .06, 1.05), "A9C0BF", "LL_Glass")
                g.beam((x0, -out + .25, z + 1.08), (x1, -out + .25, z + 1.08), .1, .07, line, caps=False)
                g.hedge([(x0 + .5, -out + .85, z), (x1 - .5, -out + .85, z)], .7, .8, "leaf")

    def granite(a, b, top):
        """Dark stone laid in long upright strips, a few of them pale."""
        ln = math.dist(a, b)
        m, rows, tones = max(4, round(ln / .7)), 24, []
        for _ in range(m):
            c, strip = rng.random(), []
            for _ in range(rows):
                c = rng.random() if rng.random() < .3 else c
                strip.append(c)
            tones.append(strip)
        g.grid([[(*lerp(a, b, i / m), top * j / rows) for j in range(rows + 1)] for i in range(m + 1)], None, "LL_Paint", False, cell=lambda i, j: mix("43454A", "94979A", tones[i][j] ** 3))
        d = (Vector(b) - Vector(a)) / ln
        inward = Vector((-d.y, d.x)) * .3
        g.beam((*(Vector(a) + inward), top - .8), (*(Vector(b) + inward), top - .8), .58, 1.6, "4A4C51")

    with g.frame(M):
        gaps = [(3.0, 16.0, 0, 2), (5.2, 18.0, 6, 8)]
        skin(NE, (c1, 0), gaps)
        for q in gaps:
            picture(NE, (c1, 0), *q)
        skin((c0, 0), (6, 0), [(17.4, 27.0, 5, 6)])
        picture((c0, 0), (6, 0), 17.4, 27.0, 5, 6)
        skin(P2, F, [(6.4, 18.0, 0, 2)])
        picture(P2, F, 6.4, 18.0, 0, 2)
        skin(F, SW, [(10.5, 29.0, 2, 4)])
        picture(F, SW, 10.5, 29.0, 2, 4)
        skin(SW, SE)
        skin(SE, NE)
        for a, b in (((6, 0), NW), (NW, Q), (P1, P2)):
            granite(a, b, H + 1.7)
        # the slit: climbing plants on a steel trellis, two metres deep
        for a, b, c in (((c1, 0), (c1, -deep), "7A7E82"), ((c1, -deep), (c0, -deep), "565B5F"), ((c0, -deep), (c0, 0), "7A7E82")):
            g.quad((*a, 0), (*b, 0), (*b, H), (*a, H), c)
        for x in np.arange(c0 + .35, c1, .55):
            g.beam((x, -.35, 0), (x, -.35, H + 1.2), .08, .08, "A7ABAD", caps=False)
        for z in np.arange(2.4, H + 1, 2.4):
            g.beam((c0, -.4, z), (c1, -.4, z), .07, .1, "A7ABAD", caps=False)
        for _ in range(520):
            z = H * rng.random() ** .85
            g.tuft((rng.uniform(c0 + .2, c1 - .2), -.35, z), (0, 1, .2), rng.uniform(.5, 1.05), rng.choice(("leaf", "leaf_dark", "leaf_light", "sage")), 6, droop=.5)
        # the gap between the prows: planted balconies on every floor, above an open way in
        away = Vector((P1[1] - Q[1], Q[0] - P1[0])).normalized()   # out of the gap, towards the road junction
        rot = math.atan2(P1[1] - Q[1], P1[0] - Q[0])
        for f in range(2, n):
            z = f * fh
            m = 9
            g.grid([[(*lerp(Q, P1, i / m), zz) for zz in (z, z + 1.0, z + fh)] for i in range(m + 1)], None, "LL_Glass", False, cell=lambda i, j: g.vary("B8C6C2" if j == 0 else rng.choice(("6F8F8F", "7F9C98", "A89B78")), .07))
            e0, e1 = lerp(Q, NW, .36), lerp(P1, P2, .36)
            g.prism(k.ccw([e0, Q, P1, e1]), z - .55, z, "D5D6D0", top="C3BFB3", bottom=True)
            mid = Vector(lerp(e0, e1, .5)) - away * .3
            g.box((*mid, z), (math.dist(e0, e1), .55, .95), "DEDFD9", rot=rot, bottom=True)
            g.hedge([(*(Vector(lerp(e0, e1, t)) - away * .25), z + .85) for t in (.03, .5, .97)], .75, .75, rng.choice(("leaf", "leaf_dark", "leaf_light")), step=1.2)
        g.quad((*Q, H - .6), (*P1, H - .6), (*P1, H + 1.1), (*Q, H + 1.1), line)
        e0, e1 = lerp(Q, NW, .93), lerp(P1, P2, .93)
        terrace = k.ccw([e0, Q, P1, e1])
        g.prism(terrace, 2 * fh - .6, 2 * fh, WHITE, top="C9BFAC", bottom=True)
        mid = Vector(lerp(e0, e1, .5)) - away * .25
        g.box((*mid, 2 * fh - .75), (math.dist(e0, e1), .5, 1.85), WHITE, rot=rot, bottom=True)
        g.hedge([(*(Vector(lerp(e0, e1, t)) - away * .9), 2 * fh) for t in (.04, .5, .96)], 1.1, 1.3, "leaf", step=1.2)
        for t in (.1, .37, .63, .9):
            g.cyl((*(Vector(lerp(e0, e1, t)) - away * 1.1), 0), .42, 2 * fh - .6, "DEDFD9", sides=14, cap=False)
        e0, e1 = lerp(Q, NW, .22), lerp(P1, P2, .22)
        g.grid([[(*lerp(e0, e1, i / 8), zz) for zz in (.1, 3.2, 6.2, 9.0)] for i in range(9)], None, "LL_Glass", False, cell=lambda i, j: g.vary("8FA9A4", .1))
        for i in range(9):
            p = Vector(lerp(e0, e1, i / 8)) + away * .06
            g.beam((*p, .1), (*p, 9.0), .12, .12, steel, up=(*away, 0), caps=False)
        # a two-storey glass room along the foot of the north front
        g.facade(k.rect(6.2, c0 - .6, -.1, 2.6), 0, 2, 4.4, glass, bay=2.35, band=.26, depth=.1, band_color=steel, fin=.14, fin_w=.1, fin_color=steel, vary=.08, parapet=.25, roof="A7A8A6")

        # ---- the roof: a skylight over the atrium, a roof terrace, gardens and a steel lattice that floats over the edges
        g.cap(body, H + .02, "BBB8AF", step=6)
        g.band(body, -.35, .14, H - .1, H + 1.1, line, inner=True)
        x0, x1, y0, y1, m = 5, 51, -34, -19, 18
        g.prism(k.rect(x0, x1, y0, y1), H, H + 1.1, "D5D6D0")
        rib = [[(lerp(x0 + .3, x1 - .3, i / m), y, H + z) for y, z in ((y0 + .3, 1.12), ((y0 + y1) / 2, 3.1), (y1 - .3, 1.12))] for i in range(m + 1)]
        g.grid(rib, None, "LL_Glass", False, cell=lambda i, j: g.vary("8DA9AE", .08))
        for r in rib:
            for a, b in zip(r, r[1:]):
                g.beam((a[0], a[1], a[2] + .08), (b[0], b[1], b[2] + .08), .22, .22, steel, caps=False)
        for r, s in ((rib[0], 1), (rib[-1], -1)):
            g.add(r, [(0, 1, 2)[::s]], "8DA9AE", "LL_Glass")
        g.facade(k.rect(49.5, 63.5, -12, -2.2), H, 1, 3.6, ("9DB8B4", "ABC4BF"), bay=1.8, band=0, fin=.12, fin_w=.09, fin_color="C9CDCD", vary=.05, parapet=.3, roof="C9CDC9")
        g.box((34, -46, H), (26, 9, 3.2), "A9ACAD")
        g.box((-8, -45, H), (12, 9, 2.8), "A9ACAD")
        for x, y, w, h in ((20, -11.5, 24, 5), (-17, -30, 10, 14)):
            bed = k.fillet(k.rect(x - w / 2, x + w / 2, y - h / 2, y + h / 2), 2, 4)
            g.lawn(bed, H + .1, "leaf")
            for _ in range(7):
                g.tree((x + rng.uniform(-.42, .42) * w, y + rng.uniform(-.38, .38) * h, H), rng.uniform(3, 4.6), blobs=3)
        outer, inner = k.offset(base, 1.1), k.offset(base, -6.2)

        def lattice(i, t0, t1, za, zb):
            j = (i + 1) % len(base)
            m = max(2, round(math.dist(base[i], base[j]) * (t1 - t0) / 2.3))
            rows = []
            for q in range(m + 1):
                t = lerp(t0, t1, q / m)
                rows.append([(*lerp(lerp(outer[i], outer[j], t), lerp(inner[i], inner[j], t), u), H + lerp(za, zb, q / m)) for u in (0, .33, .67, 1)])
            for u, w in ((0, .5), (1, .24), (2, .24), (3, .42)):
                for p, q in zip(rows, rows[1:]):
                    g.beam(p[u], q[u], w, w * .9, steel, caps=False)
            for r in rows:
                g.beam(r[0], r[3], .2, .3, steel, caps=False)
            for r in rows[1:-1:3]:
                g.beam((*r[2][:2], H), r[2], .3, .3, steel, up=(1, 0, 0), caps=False)
        lattice(3, 25 / math.dist(NE, NW), 1, 3.0, 4.6)
        lattice(4, 0, 1, 4.6, 4.6)
        lattice(6, 0, 1, 4.6, 4.6)
        lattice(7, 0, 1, 4.6, 4.4)
        lattice(0, 0, 1, 4.4, 3.4)
        for a, b in ((P2, F), (F, SW)):                            # plants spill over the west parapet
            d = (Vector(b) - Vector(a)).normalized()
            nr = Vector((d.y, -d.x))
            g.hedge([(*(Vector(lerp(a, b, t)) - nr * .5), H + .7) for t in (.02, .5, .98)], 1.2, 1.1, "leaf", step=1.4)
            for _ in range(70):
                g.tuft((*(Vector(lerp(a, b, rng.random())) + nr * .15), H + rng.uniform(.2, 1.1)), (nr.x, nr.y, .1), rng.uniform(.7, 1.3), rng.choice(("leaf", "leaf_light", "leaf_dark")), 6, droop=.7)

        # ---- the forecourt: open paving round the front and the way in, with benches and trees
        hull = [F, SW, SE, NE, NW, P2]
        edge = lambda d: [(NE[0], d), k.offset(hull, d)[4], k.offset(hull, d)[5], k.offset(hull, d)[0], tuple(Vector(lerp(F, SW, .45)) + Vector((SW[1] - F[1], F[0] - SW[0])).normalized() * d)]
        court = k.ccw([(NE[0], -3), *edge(8.0), lerp(F, SW, .45), (-10, -28), (4, -16)])
        g.prism(court, 0, .15, "BDB3A0", top="CFC6B4")
        for d, w in ((3.4, .9), (5.0, .3), (7.6, .5)):
            path = edge(d)
            g.ribbon(path, w, "A59D8F", z=.17)
        for (x, y), h in zip(k.resample(edge(6.3), 9.5), (7, 8, 7.5, 6.5, 8, 7, 0, 0, 0, 7.5, 8, 7, 6.5, 7.5, 8)):
            if h:                                                  # the way in stays open
                ring = [(x + 1.25 * math.cos(t), y + 1.25 * math.sin(t)) for t in (TAU * i / 18 for i in range(18))]
                g.band(ring, -.35, .1, .15, .62, "E6E3DA", inner=True)
                g.cap(k.offset(ring, -.3), .5, "6B5140")
                g.tree((x, y, .45), h, blobs=4)
        for t, s in ((.2, 1), (.8, -1)):                           # white stone benches by the way in
            p = Vector(lerp(k.offset(hull, 3.4)[4], k.offset(hull, 3.4)[5], t))
            g.loft([[(p.x + r * a, p.y + r * b + s * .1, z) for a, b in ((-1.9, -.45), (1.7, -.35), (1.9, .4), (-1.6, .5))] for r, z in ((.86, .15), (1.0, .6))], "EFEEE9", smooth=False, cap1="F6F4EE")
    return Model(L, "Lifelong Learning Institute", g, height=H + 4.9, replaces=["w306787830"], outlines=[outline], plan=(75, 60, (-45, 8)), ao=8,
                 about="Adults learn new skills at this Paya Lebar campus, finished in 2013. Its architects wanted an open place that anyone can walk into.",
                 source="https://www.saaarchitects.com.sg/projects/lifelong-learning-institute/",
                 shots=[("corner", (-150, 82, 7), (-62, 12, 24), 25, (300, 42)), ("front", (-62, 150, 9), (-44, 30, 22), 30, (330, 42)), ("air", (-160, 118, 96), (-52, 8, 16), 32, (310, 48)), ("court", (-112, 52, 2.4), (-76, 18, 13), 20, (300, 44))])
