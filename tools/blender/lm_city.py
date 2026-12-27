"""Around the city: Jewel and the control tower at Changi, the National Stadium, The Pinnacle@Duxton and The Interlace."""
import math

import numpy as np
from mathutils import Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, mix, tone
from lm_model import Model


# ================================================================ 15. Jewel Changi Airport
def _zip(n0, o0, n1, o1):
    """Triangles between a lower ring of n0 points and an upper one of n1, whose first points sit o0 and o1 cells round."""
    out, i, j = [], 0, 0
    while i < n0 or j < n1:
        if j >= n1 or (i < n0 and (i + 1 + o0) / n0 <= (j + 1 + o1) / n1):
            out.append((0, i % n0, 0, (i + 1) % n0, 1, j % n1))
            i += 1
        else:
            out.append((0, i % n0, 1, (j + 1) % n1, 1, j % n1))
            j += 1
    return out


def jewel_changi():
    L = "jewel_changi"
    g, clear, w = Geo(151), Geo(152), Geo(153)
    rng = g.rng
    # the mapped outline without the stubs of its link bridges
    edge = [(-95, -2), (-90.1, -15), (-82.8, -27.8), (-75.4, -37.3), (-67.2, -45.7), (-58.4, -53.3), (-47.3, -60.9), (-35.9, -67.2), (-22.8, -72.9), (-10.4, -76.7), (2.5, -79.3), (13.2, -80.6), (26.2, -80.7), (38.1, -79.4),
            (45.4, -78), (52.5, -76), (59.3, -73.5), (66, -70.1), (74.9, -64.4), (80, -60), (85.4, -54.4), (90, -47.9), (93.7, -40.9), (95.8, -35.2), (98.1, -25), (98.4, -12.7), (96.8, -1.5), (93.8, 8.8), (88.9, 19), (84.8, 26),
            (78, 34.9), (69.2, 44.4), (61.8, 51.1), (55.4, 56.1), (46.5, 62), (30.6, 70), (17.1, 75), (3, 78.4), (-4.6, 79.7), (-17.4, 80.6), (-29.5, 80), (-43.3, 77.7), (-57.7, 73.2), (-70.2, 66.6), (-78.5, 60.2), (-85.3, 52.7),
            (-90.3, 45.1), (-93, 39.5), (-96.7, 27.8), (-97.7, 16), (-96.2, 3.6)]
    n = 432
    O, C = k.spline(edge, n, closed=True), np.array((7.0, -5.0))
    eye, crest, foot, ridge = 26.0, 37.0, 3.4, .46

    def height(s):
        if s < ridge:
            return crest - (crest - eye) * ((ridge - s) / ridge) ** 2
        return foot + (crest - foot) * max(0, 1 - ((s - ridge) / (1 - ridge)) ** 2.6) ** .55

    def at(t, s, z=None):
        """A point of the shell: t = share of the way round, s = 0 at the eye and 1 at the rim."""
        x = (t % 1) * n
        i, f = int(x) % n, x - int(x)
        o = O[i] * (1 - f) + O[(i + 1) % n] * f
        d = o - C
        q = C + d / np.linalg.norm(d) * 5.5
        p = q + (o - q) * s
        return float(p[0]), float(p[1]), height(s) if z is None else z
    lane = np.linspace(1, 0, 900)
    ln = np.concatenate([[0], np.cumsum(np.hypot(np.diff(lane) * 82, np.diff([height(v) for v in lane])))])
    rows = np.interp(np.linspace(0, ln[-1], 25), ln, lane)
    V, start, F, count = [], [], [], [108 if v > .42 else 54 if v > .17 else 27 for v in rows]
    for r, (v, c) in enumerate(zip(rows, count)):
        start.append(len(V))
        V += [at((i + .5 * (r % 2)) / c, v) for i in range(c)]
    edges = set()
    for r in range(len(rows) - 1):
        for a in _zip(count[r], .5 * (r % 2), count[r + 1], .5 * ((r + 1) % 2)):
            t = tuple(start[r + a[q]] + a[q + 1] for q in (0, 2, 4))
            F.append(t)
            edges |= {tuple(sorted((t[q], t[q - 1]))) for q in range(3)}
    tint = [clear.vary("5F8C98" if rng.random() > .14 else "A8C6CB", .07) for _ in F]
    clear.add(V, F, tint, "LL_GlassClear")
    clear.add(V, [f[::-1] for f in F], tint, "LL_GlassClear")
    for a, b in edges:
        g.tube([V[a], V[b]], .11, "CBD2D1", sides=3, caps=False)
    # ring beam, glazed foot and the four garden gateways under low arches
    rim = k.ccw([at(i / 144, 1)[:2] for i in range(144)])
    foot_line = k.offset(rim, -1.3)
    g.walls(foot_line, 0, 2.9, None, "LL_Glass", cell=lambda i, j: g.vary("6E8A90", .1))
    g.band(rim, -1.6, .45, 2.7, 3.7, "E9E8E2", inner=True)
    for x, y in k.offset(rim, -.5)[::4]:
        g.cyl((x, y, 0), .28, 2.8, "E4E2DA", sides=8, cap=False)
    for t0, wide in ((.005, .055), (.345, .05), (.53, .05), (.81, .055)):
        arch = []
        for q in range(25):
            a = math.pi * q / 24
            z = foot + .4 + 10.5 * math.sin(a)
            u = max(0, 1 - ((z - foot) / (crest - foot)) ** (1 / .55)) ** (1 / 2.6)
            arch.append(Vector(at(t0 + wide * math.cos(a), ridge + u * (1 - ridge))))
        g.tube(arch, .55, "F2F1EC", sides=8, flat=.7)
        a, b, c = Vector(at(t0 - wide * .8, 1, 0)), Vector(at(t0 + wide * .8, 1, 0)), Vector((*C, 0))
        out = ((a + b) / 2 - c).normalized()
        g.prism([tuple((a - out * 1).xy), tuple((b - out * 1).xy), tuple((b + out * 6).xy), tuple((a + out * 6).xy)], 3.9, 4.4, "EFEDE6", top="D9D6CC", bottom=True)
        for p in (a + out * 5.2, b + out * 5.2, (a + b) / 2 + out * 5.2):
            g.cyl((p.x, p.y, 0), .2, 3.9, "E4E2DA", sides=8, cap=False)
    g.cap(k.offset(rim, -1.4), .06, "CBC1B0", step=7)

    # five floors of shops in curving cream galleries, stepped back from the valley
    m = 96
    ring = lambda s, z: [at(i / m, s, z) for i in range(m)]

    def gallery(si, so, z):
        I, U = ring(si, z), ring(so, z)
        lo = lambda R, d: [(x, y, zz + d) for x, y, zz in R]
        g.grid(list(zip(I, U)), "D8CFBF", "LL_Paint", False, wrap_i=True, flip=True)
        g.grid(list(zip(lo(I, -.8), lo(U, -.8))), "C9A982", "LL_Paint", False, wrap_i=True)
        g.grid(list(zip(lo(I, -.8), lo(I, .95))), "F0E6D2", "LL_Paint", False, wrap_i=True, flip=True)
        g.grid(list(zip(lo(U, -.8), lo(U, .95))), "F0E6D2", "LL_Paint", False, wrap_i=True)
    for f in range(1, 5):
        z = 5.0 * f
        s_out = next(v for v in np.linspace(.985, .5, 200) if height(v) > z + 4.2) - .035
        gallery(.345 + .032 * f, s_out, z)
        shop, back = ring(.345 + .032 * f + .05, z - 5 + .1), ring(s_out - .035, z - 5 + .1)
        g.grid([[p, (p[0], p[1], z - .8)] for p in shop], None, "LL_Glass", False, wrap_i=True, flip=True, cell=lambda i, j: g.vary(("9C7F55", "7C8B86", "B08D5C")[(i // 3) % 3], .12))
        g.grid([[p, (p[0], p[1], z - .8)] for p in back], None, "LL_Glass", False, wrap_i=True, cell=lambda i, j: g.vary("6F8388", .12))
    # the canopy park on top, and the tree-like columns that hold the roof
    top = 20.0
    for i in range(12):
        a, wide = i / 12, .032
        bed = k.ccw([at(a + wide * math.cos(q), .60 + .085 * math.sin(q))[:2] for q in (TAU * j / 20 for j in range(20))])
        g.lawn(bed, top + .12, rng.choice(("leaf", "leaf_dark")))
        for _ in range(6):
            q, r = rng.uniform(0, TAU), rng.uniform(.1, .85)
            x, y, _z = at(a + wide * r * math.cos(q), .60 + .085 * r * math.sin(q))
            (g.palm if rng.random() < .3 else g.tree)((x, y, top), rng.uniform(5, 9))
    for i in range(14):
        base = Vector(at((i + .5) / 14, .49, top))
        for dt, ds in ((-.012, -.04), (.012, -.04), (0, .06)):
            head = Vector(at((i + .5) / 14 + dt, .49 + ds))
            g.tube([base, base + Vector((0, 0, 5)), head], [.34, .3, .2], "E4E2DA", sides=7, caps=False)
    # the forest valley: planted stone terraces that climb away from the pool
    for r in range(7):
        s0, s1, z = .085 + .041 * r, .085 + .041 * (r + 1) + .004 if r < 6 else .478, .5 + 2.75 * r
        a, b = ring(s0, z), ring(s1, z)
        g.grid([[(x, y, zz - 2.75 if r else 0), (x, y, zz)] for x, y, zz in a], None, "LL_Paint", False, wrap_i=True, flip=True, cell=lambda i, j: g.vary("8C8577", .12))
        g.grid(list(zip(a, b)), lambda p: (*tone("leaf_dark", rng.uniform(.65, 1.05)), 0.0), "LL_Leaf", False, wrap_i=True, flip=True)
        for _ in range(34 + 17 * r):
            x, y, _z = at(rng.random(), rng.uniform(s0 + .004, s1 - .006))
            u = rng.random()
            if u < .22:
                g.tree((x, y, z), rng.uniform(4, 9), blobs=3)
            elif u < .36:
                g.palm((x, y, z), rng.uniform(4, 9))
            else:
                g.tuft((x, y, z), (0, 0, 1), rng.uniform(.8, 1.7), rng.choice(("leaf", "leaf_dark", "leaf_light", "sage", "leaf", "coral", "magenta")), 8, droop=.1)
    g.cap([(C[0] + 9.6 * math.cos(a), C[1] + 9.6 * math.sin(a)) for a in (TAU * i / 48 for i in range(48))], .35, "5FA3AC", "LL_Water", step=2.5)
    g.revolve([(10.6, .06), (10.6, .62), (9.6, .62), (9.6, .3)], (*C, 0), "B7AE9E", sides=48, smooth=False)
    g.tube([(C[0] + 5.5 * math.cos(a), C[1] + 5.5 * math.sin(a), eye) for a in (TAU * i / 48 for i in range(48))], .4, "E9E8E2", sides=8, closed=True)
    # the Rain Vortex: a round curtain of water that draws in as it falls from the eye of the roof to the pool
    fall = lambda z: 1.7 + 3.35 * (z / eye) ** 1.7
    zs = np.linspace(.4, eye - .2, 22)
    w.loft([[(C[0] + fall(z) * math.cos(a), C[1] + fall(z) * math.sin(a), z) for a in (TAU * i / 60 for i in range(60))] for z in zs], None, "LL_Water", True, cell=lambda i, j: w.vary("DDEFF3" if j % 3 else "F6FBFC", .04))
    for q in range(54):
        a, wob = TAU * q / 54 + w.rng.uniform(-.03, .03), w.rng.uniform(0, TAU)
        w.tube([(C[0] + (fall(z) + .1) * math.cos(a + .02 * math.sin(z * .5 + wob)), C[1] + (fall(z) + .1) * math.sin(a + .02 * math.sin(z * .5 + wob)), z) for z in zs[::2]], w.rng.uniform(.05, .13), "F8FCFD", "LL_Water", sides=4, caps=False)
    for _ in range(170):
        a, r = w.rng.uniform(0, TAU), w.rng.uniform(1.2, 5.5)
        k_ = w.rng.uniform(.05, .2)
        c = (C[0] + r * math.cos(a), C[1] + r * math.sin(a), .5 + w.rng.uniform(0, 2.4) * (1 - r / 6))
        w.ball(c, k_, "F6FBFC", "LL_Water", nu=5, nv=4)
    outline = k.poly(L, "w744520551")
    return Model(L, "Jewel Changi Airport", g, clear=clear, height=37.0, replaces=["w744520551", "w744528858", "w743758480", "w743758495"], outlines=[outline], plan=(125, 60, (0, 0)), parts={"water": (w, (0, 0, 0))},
                 about="More than 9,000 pieces of glass cover a forest and the Rain Vortex, the tallest indoor waterfall in the world at 40 m.",
                 source="https://en.wikipedia.org/wiki/Jewel_Changi_Airport",
                 shots=[("air", (-150, -215, 125), (0, 0, 10), 42, (215, 48)), ("side", (-20, -270, 16), (0, 0, 15), 45, (200, 38)), ("valley", (46, 24, 23.5), (4, -8, 13), 18, (180, 62)), ("above", (60, -90, 105), (6, -6, 10), 40, (150, 60))])


# ================================================================ Changi Airport control tower
def changi_tower():
    L = "changi_tower"
    g = Geo(161)
    c = (.1, .55)
    white, glass = "F0ECE6", ("33506A", "3C5B75", "2D4860")
    octo = lambda r, z: [(c[0] + r * math.cos(a), c[1] + r * math.sin(a), z) for a in (TAU * (i + .5) / 8 for i in range(8))]
    zs = [0, 1.2] + [1.2 + 3.05 * i for i in range(1, 17)]
    R = lambda z: 4.35 - .5 * z / 50
    for a, b in zip(zs, zs[1:]):                                   # the shaft, floor by floor
        g.loft([octo(R(a), a), octo(R(b), b - .1), octo(R(b) - .06, b - .1), octo(R(b) - .06, b)], g.vary(white, .02), "LL_Paint", False)
        for q in range(4):                                         # a strip of blue windows up each of four sides
            t = TAU * q / 4
            n, s, r = Vector((math.cos(t), math.sin(t), 0)), Vector((-math.sin(t), math.cos(t), 0)), R((a + b) / 2) * math.cos(TAU / 16) + .06
            o = Vector((*c, 0)) + n * r
            if a > 1:
                g.quad(o - s * .85 + Vector((0, 0, a + .25)), o + s * .85 + Vector((0, 0, a + .25)), o + s * .85 + Vector((0, 0, b - .3)), o - s * .85 + Vector((0, 0, b - .3)), g.vary(glass[q % 3], .1), "LL_Glass")
    g.revolve([(6.2, 0), (6.2, 3.4), (5.9, 3.8), (4.4, 4.2)], (*c, 0), "D9D4C8", sides=40, smooth=False)
    # the head flares out in rings of white and glass
    n = 48
    spin = lambda prof, col, mat="LL_Paint", smooth=True: g.revolve(prof, (*c, 0), col, mat, sides=n, smooth=smooth)
    pane = lambda r0, z0, r1, z1: g.loft([[(c[0] + r * math.cos(TAU * i / n), c[1] + r * math.sin(TAU * i / n), z) for i in range(n)] for r, z in ((r0, z0), (r1, z1))], None, "LL_Glass", False, cell=lambda i, j: g.vary(glass[j % 3], .06))
    ribs = lambda r0, z0, r1, z1, m, wide=.22: [g.beam((c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a), z0), (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a), z1), wide, .3, white, up=(math.cos(a), math.sin(a), 0), caps=False) for a in (TAU * (i + .5) / m for i in range(m))]
    spin([(3.85, 49.4), (4.6, 51.2), (7.6, 54.2), (11.3, 56.6), (11.9, 57.0)], "DCD7CD")
    ribs(4.4, 50.6, 11.9, 56.8, 24, .3)
    for prof in ([(11.9, 57), (12.0, 58.8)], [(12.0, 58.8), (11.0, 58.9)], [(11.4, 61.9), (12.3, 62.1)], [(12.3, 62.1), (12.4, 63.1)], [(12.4, 63.1), (11.5, 63.15)], [(12.7, 66.9), (13.3, 67.1)], [(13.3, 67.1), (13.35, 68.3)], [(13.35, 68.3), (12.9, 68.35), (12.9, 67.7), (8.2, 67.7)],
                 [(7.6, 67.7), (7.7, 70.0)], [(8.9, 73.9), (9.7, 74.1)], [(9.7, 74.1), (9.6, 75.0)], [(9.6, 75.0), (6.0, 75.7), (0, 75.8)]):
        spin(prof, white)
    pane(11.0, 58.9, 11.5, 61.9)
    ribs(11.1, 58.9, 11.6, 61.9, 24)
    pane(11.5, 63.1, 12.7, 66.9)
    ribs(11.6, 63.1, 12.8, 66.9, 24)
    pane(7.7, 70.0, 8.9, 73.9)
    ribs(7.8, 70, 9.0, 73.9, 16, .14)
    for r, z in ((13.1, 69.4), (13.1, 68.9), (9.3, 76.0)):         # rails
        g.tube([(c[0] + r * math.cos(TAU * i / 48), c[1] + r * math.sin(TAU * i / 48), z) for i in range(48)], .05, "C9CED0", "LL_Metal", sides=4, closed=True)
    for i in range(24):
        a = TAU * i / 24
        g.beam((c[0] + 13.1 * math.cos(a), c[1] + 13.1 * math.sin(a), 68.3), (c[0] + 13.1 * math.cos(a), c[1] + 13.1 * math.sin(a), 69.4), .07, .07, "C9CED0", "LL_Metal", caps=False)
    g.revolve([(3.2, 75.7), (3.1, 76.0)], (*c, 0), "D9D4C8", sides=32)
    g.ball((*c, 77.7), 3.45, "D8B77C", nu=32, nv=20)                # the pale gold radar dome
    for a, r, h in ((.6, 6.4, 4.2), (2.7, 6.8, 3.2), (4.6, 6.2, 5.0)):
        g.tube([(c[0] + r * math.cos(a), c[1] + r * math.sin(a), 75.5), (c[0] + r * math.cos(a), c[1] + r * math.sin(a), 75.5 + h)], [.09, .03], "C9CED0", "LL_Metal", sides=5)
    ids = ["w173010406"] + [i for i, p in k.MORE[L]["polys"].items() if p["kind"] == "part" and max(math.hypot(*q) for q in p["outline"]) < 15]
    return Model(L, "Changi Airport Control Tower", g, height=81.0, replaces=ids, outlines=[k.poly(L, "w173010406")], plan=(30, 90, (0, 0)),
                 about="Controllers guide planes from the top of this tower. Built in 1981, it is the highest point of Changi Airport, 81 m above the sea.",
                 source="https://nowboarding.changiairport.com/discover-changi/things-about-changi-control-tower.html",
                 shots=[("low", (-88, -96, 12), (0, 0, 44), 36, (225, 42)), ("head", (-40, -46, 82), (0, 0, 66), 48, (225, 42))])


# ================================================================ 16. National Stadium
def national_stadium():
    L = "national_stadium"
    g = Geo(171)
    rng = g.rng
    C = Vector((-6.0, .6, 0))
    A = Vector((.76, .65, 0)).normalized()                         # along the pitch: -A looks over the water to the city
    B = Vector((-A.y, A.x, 0))
    half, a0, a1, r0, ball, apex = 40.5, -138.0, 64.0, 153.5, 201.0, 82.6
    dome = lambda r: apex - (ball - math.sqrt(max(0, ball * ball - r * r)))
    at = lambda a, b, z: tuple(C + A * a + B * b + Vector((0, 0, z)))
    skin = lambda a, b, dz=0.0: at(a, b, dome(math.hypot(a, b)) + dz)
    white = "ECEEEB"

    # ---- the fixed shell: rings that run from the opening to the rim
    corners = [math.atan2(b, a) for a, b in ((a1, half), (a0, half), (a0, -half), (a1, -half))]
    ang = sorted([-math.pi + TAU * i / 168 for i in range(168)] + corners)

    def inner(t):
        c, s = math.cos(t), math.sin(t)
        return min((a1 if c > 0 else -a0) / max(abs(c), 1e-9), half / max(abs(s), 1e-9))
    top, low = 10, 18                                              # solid panels, then louvres
    rad = [[*np.linspace(inner(t), max(inner(t), 117), top + 1), *np.linspace(max(inner(t), 117), r0, low + 1)[1:]] for t in ang]
    shell = lambda dz: [[skin(r * math.cos(t), r * math.sin(t), dz) for r in rr] for t, rr in zip(ang, rad)]
    out, under = shell(0), shell(-2.6)

    def look(i, j):                                                # solid panels above, open louvres near the ground
        return g.vary(white, .018) if j < top else tone("F2F3F0" if (j - top) % 2 else "6C787E", rng.uniform(.98, 1.02))
    g.grid(out, None, "LL_Paint", True, wrap_i=True, flip=True, cell=look)
    g.grid(under, None, "LL_Paint", True, wrap_i=True, cell=lambda i, j: g.vary("7C848A", .04))
    g.grid([[u[0], o[0]] for u, o in zip(under, out)], "DADDD9", "LL_Paint", False, wrap_i=True, flip=True)
    g.grid([[u[-1], o[-1]] for u, o in zip(under, out)], "DADDD9", "LL_Paint", False, wrap_i=True)
    # arched ribs lean both ways from the ground and meet in a lattice
    m = 28
    for q in range(m):
        for s in (-1, 1):
            pts = []
            for u in range(12):
                r = r0 + 1.5 - (r0 - 78) * u / 11
                t = TAU * (q + s * .92 * u / 11) / m
                if r < inner(t) - 1:
                    break
                pts.append(Vector(skin(r * math.cos(t), r * math.sin(t), .55)))
            if len(pts) > 2:
                nrm = (pts[1] - (C + Vector((0, 0, apex - ball)))).normalized()
                g.tube(pts, [1.75 - .75 * u / 11 for u in range(len(pts))], "F7F8F5", sides=6, flat=.42, up=tuple(nrm))
    for b in (-half, half):                                        # the two great arches along the opening
        g.tube([skin(a0 + (a1 - a0) * i / 40, b, .3) for i in range(41)], 1.5, "F7F8F5", sides=8)
    for a in (a0, a1):
        g.tube([skin(a, -half + 2 * half * i / 14, .2) for i in range(15)], 1.2, "F7F8F5", sides=8)
    # runway trusses across it
    for a in (-104, -66, -28, 10, 44):
        N = 14
        bs = [-half + 2 * half * i / N for i in range(N + 1)]
        for da, dz, r in ((-1.7, 0, .34), (1.7, 0, .34), (0, -4.4, .38)):
            g.tube([skin(a + da, b, dz) for b in bs], r, "E4E7E4", sides=6)
        for i in range(N):
            for da in (-1.7, 1.7):
                g.tube([skin(a + da, bs[i], 0), skin(a, (bs[i] + bs[i + 1]) / 2, -4.4), skin(a + da, bs[i + 1], 0)], .17, "E4E7E4", sides=4, caps=False)
            g.tube([skin(a - 1.7, bs[i], 0), skin(a + 1.7, bs[i], 0)], .15, "E4E7E4", sides=4, caps=False)
    # the moving roof, slid open to either side
    for s in (-1, 1):
        rows = [[skin(-112 + 174 * i / 29, s * (half + 1.5 + 39 * j / 8), 3.6 + .5 * math.sin(math.pi * j / 8)) for j in range(9)] for i in range(30)]
        low = [[(x, y, z - 1.9) for x, y, z in r] for r in rows]
        g.grid(rows, None, "LL_Paint", True, flip=s < 0, cell=lambda i, j: tone("FAFAF7", .955 if i % 3 == 2 else 1.0))
        g.grid(low, "8E969B", "LL_Paint", True, flip=s > 0)
        for q, fl in ((0, s < 0), (8, s > 0)):
            g.grid([[l[q], r[q]] for l, r in zip(low, rows)], "D3D7D4", "LL_Paint", False, flip=fl)
        for q, fl in ((0, s > 0), (29, s < 0)):
            g.grid([[low[q][j], rows[q][j]] for j in range(9)], "D3D7D4", "LL_Paint", False, flip=fl)

    # ---- inside: the pitch and a horseshoe of red and white seats, low on the city side
    egg = lambda t, ra, rb, p=2.4: (ra * math.copysign(abs(math.cos(t)) ** (2 / p), math.cos(t)), rb * math.copysign(abs(math.sin(t)) ** (2 / p), math.sin(t)))
    M, Q = 112, 19
    rows = []
    for i in range(M):
        t = TAU * i / M
        dip = 1 - .66 * math.exp(-(((t - math.pi) / .52) ** 2))
        r = []
        for j in range(Q + 1):
            f = j / Q
            a, b = egg(t, 88 + 34 * f, 58 + 62 * f)
            z = 2.2 + (21.5 * f ** 1.2 + (2 if f > .36 else 0) + (2.4 if f > .68 else 0)) * dip
            r.append(at(a, b, min(z, dome(math.hypot(a, b)) - 4)))
        rows.append(r)
    seats = ("C7362B", "D4483B", "B92E25", "EFE9DF", "E2DBD0", "CC3F32")
    g.grid(rows, None, "LL_Paint", False, wrap_i=True, flip=True, cell=lambda i, j: g.vary(seats[rng.randrange(6)], .05))
    ground = [at(*egg(TAU * i / 64, 88.5, 58.5), 0)[:2] for i in range(64)]
    g.cap(ground, 2.0, "B5AE9F", step=9)
    for i in range(14):                                            # mown stripes
        x0, x1 = -60 + 120 * i / 14, -60 + 120 * (i + 1) / 14
        g.add([at(x0, -39, 2.12), at(x1, -39, 2.12), at(x1, 39, 2.12), at(x0, 39, 2.12)], [(0, 1, 2, 3)], (*tone("6DAA4A" if i % 2 else "5E9A40", 1), 0.0), "LL_Leaf", alpha=0.0)

    # ---- the dark louvred base and the planted promenade round the dome
    base = k.poly(L, "w182827369")
    ring = k.resample(base, 7.5, True)
    g.walls(ring, 0, 11.4, None, "LL_Paint", 10, cell=lambda i, j: g.vary("AF3A30", .06) if (i * 7 + 3) % 23 < 2 and j in (3, 4, 5) else tone("3C4147" if j % 2 else "565C62", rng.uniform(.93, 1.07)))
    hole = [at(150.5 * math.cos(TAU * i / 96), 150.5 * math.sin(TAU * i / 96), 0)[:2] for i in range(96)]
    hole = [q for q in hole if k.inside(q, k.offset(base, -.6))]
    g.cap(base, 11.4, "C2BBAE", holes=[hole] if len(hole) > 90 else (), step=9)
    g.band(base, -.5, .25, 11.1, 12.5, "4A4F55", inner=True)
    rim = k.offset(k.ccw(ring), -2.4)
    for i in range(0, len(rim) - 8, 11):
        g.hedge([(*q, 11.4) for q in rim[i:i + 7]], 2.0, 1.5, rng.choice(("leaf", "leaf_dark")), step=2)
    ids = ["w182827369"] + sorted({i.split("#")[0] for i, p in k.MORE[L]["polys"].items() if i.startswith(("w5307276", "w5307277")) and p["tags"].get("min_height") and float(p["tags"].get("height", 0)) > 15})
    return Model(L, "National Stadium", g, height=83.0, replaces=ids, outlines=[base, k.poly(L, "w530727676"), k.poly(L, "w530727673")], plan=(175, 110, (0, 0)),
                 about="Its 310 m dome is one of the largest in the world. The roof slides open to the sky and keeps the crowd in the shade.",
                 source="https://en.wikipedia.org/wiki/National_Stadium,_Singapore",
                 shots=[("city", (-430, -330, 120), (-6, 0, 28), 48, (235, 42)), ("low", (-120, -310, 16), (0, -10, 34), 38, (205, 42)), ("air", (-90, -150, 300), (-6, 0, 10), 40, (200, 55)), ("side", (330, -190, 40), (0, 0, 34), 44, (150, 40))])


# ================================================================ 17. The Pinnacle@Duxton
def pinnacle_duxton():
    L = "pinnacle_duxton"
    g = Geo(181)
    rng = g.rng
    H, floors, z0 = 150.0, 48, 6.0
    fh = (H - z0) / floors
    white = "ECEBE6"
    glass = ("3F5560", "4C646E", "35474F", "587079")
    crowns = {"w97585679": "w325829316", "w97585687": "w325836606", "w97585681": "w325836610", "w97585684": "w325836607", "w97585685": "w325836605", "w97585682": "w325836608", "w97585683": "w325829315"}
    for tower, crown in crowns.items():
        o = k.poly(L, tower)
        inner = k.offset(o, -.32)
        g.prism(k.offset(o, -3.2), 0, z0, "BDB8AC")                 # an open void deck on columns
        for x, y in k.resample(k.offset(o, -.7), 6.2, True):
            g.box((x, y, 0), (.9, .9, z0), "DAD7CE")
        g.cap(o, z0, "CFCAC0", up=False)
        for f in range(floors + 1):
            z = z0 + f * fh
            g.band(inner, 0, .32, z - .16, z + .24, "D3D2CC")
        for e in range(4):
            a, b = Vector(o[e]), Vector(o[(e + 1) % 4])
            ln = (b - a).length
            d = (b - a) / ln
            nr = Vector((d.y, -d.x))
            n = round(ln / 3.05)
            wide = ln / n
            at = lambda s, z, dd=0.0: (*(a + d * s + nr * dd), z)
            blank = ln < 30                                         # the short ends are calmer
            for j in range(n):
                g.grid([[at(s, z0 + fh * f, -.32) for f in range(floors + 1)] for s in (j * wide, (j + 1) * wide)], None, "LL_Glass", False, cell=lambda i, f: g.vary(glass[rng.randrange(4)], .07))
                f = 0
                while f < floors:                                   # white panels that slip sideways every few floors, like a barcode
                    run = min(floors - f, rng.randint(3, 9))
                    w = rng.choice((.75, 1.05, 1.05, 1.4)) * (1.45 if blank else 1)
                    x = j * wide + rng.choice((.02, .34, .66)) * (wide - w)
                    p, q = at(x + w / 2, z0 + f * fh + .02, -.12), at(x + w / 2, z0 + (f + run) * fh - .02, -.12)
                    g.beam(p, q, w, .5, g.vary(white, .02), up=(nr.x, nr.y, 0), caps=False)
                    f += run
                for _ in range(2 if blank else 5):                  # bay windows, balconies and planter boxes
                    f, w, dd = rng.randrange(floors), rng.choice((1.5, 1.9, 2.3)), rng.choice((.55, .8))
                    x, z = (j + rng.uniform(.25, .75)) * wide, z0 + f * fh + .3
                    x = min(max(x, w / 2 + .2), ln - w / 2 - .2)
                    c = a + d * x + nr * dd / 2
                    h = rng.choice((1.0, 1.0, fh - .7))
                    g.box((*c, z), (w, dd, h), g.vary("DEDCD5", .03), rot=math.atan2(d.y, d.x), bottom=True)
                    if h > 1.2:
                        c = a + d * x + nr * (dd + .015)
                        g.box((*c, z + .35), (w - .4, .03, h - .7), glass[0], "LL_Glass", rot=math.atan2(d.y, d.x))
        # crown: tall white blades round the roof plant
        g.cap(o, H + .05, "B9A488", step=6)
        c = k.poly(L, crown)
        g.prism(k.offset(c, -.8), H, H + 5.2, "4A4F54", top="8E9296")
        for e in range(4):
            a, b = Vector(c[e]), Vector(c[(e + 1) % 4])
            n = max(2, round((b - a).length / 1.9))
            for j in range(n + 1):
                if rng.random() < .82:
                    p = a + (b - a) * j / n
                    d = (b - a).normalized()
                    g.beam((*p, H), (*p, H + 6), rng.choice((.7, 1.0)), .35, white, up=(d.y, -d.x, 0))
    # the sky gardens that join all seven, on the 26th and 50th storeys
    seen = []
    for key, p in k.MORE[L]["polys"].items():
        if key.split("#")[0] not in ("r4714989", "r4714990"):
            continue
        low = key.startswith("r4714989")
        z, o = (75.0 if low else H), k.ccw(p["outline"])
        seen.append(o)
        g.prism(o, z - 3, z, "41464C", top="A98B68", bottom=True)
        g.band(o, -.1, .35, z - .5, z + .1, "D3D2CC")
        cx, cy = k.centroid(o)
        for i in range(len(o)):
            a, b = o[i], o[(i + 1) % len(o)]
            if math.dist(a, b) < 3:
                continue
            line = [lerp(a, b, q / 6) for q in range(7)]
            line = [lerp(q, (cx, cy), .07) for q in line]
            g.hedge([(*q, z) for q in line], 1.3, 1.1, rng.choice(("leaf", "leaf_dark")), step=1.6)
            g.tube([(*a, z + 1.35), (*b, z + 1.35)], .05, "C9CED0", "LL_Metal", sides=4, caps=False)
        for _ in range(max(2, round(k.area(o) / 55))):
            q = lerp((cx, cy), rng.choice(o), rng.uniform(.15, .75))
            if k.inside(q, o):
                g.tree((*q, z), rng.uniform(3.5, 6), blobs=3)
        s = sorted(range(len(o)), key=lambda i: -math.dist(o[i], o[(i + 1) % len(o)]))[:2]
        for i in s:                                                 # the steel trusses that carry them
            a, b = Vector((*o[i], 0)), Vector((*o[(i + 1) % len(o)], 0))
            m = max(2, round((b - a).length / 5))
            for q in range(m):
                p0, p1 = a + (b - a) * q / m, a + (b - a) * (q + 1) / m
                up = Vector((0, 0, z - 2.7)), Vector((0, 0, z - .5))
                g.beam(p0 + up[q % 2], p1 + up[1 - q % 2], .35, .35, "5A6066", caps=False)
    ids = list(crowns) + sorted(crowns.values()) + ["w325829318", "r4714989", "r4714990"]
    return Model(L, "The Pinnacle@Duxton", g, height=156.0, replaces=ids, outlines=[k.poly(L, t) for t in crowns] + seen, plan=(165, 170, (15, 42)), ao=9,
                 about="Seven 50-storey blocks of public homes are joined by sky gardens on the 26th and 50th floors, each 500 m long.",
                 source="https://en.wikipedia.org/wiki/The_Pinnacle@Duxton",
                 shots=[("street", (240, -190, 22), (22, 40, 82), 40, (150, 40)), ("air", (-250, -170, 235), (15, 45, 80), 42, (220, 48)), ("bridge", (112, 28, 158), (20, 30, 146), 36, (130, 45))])


# ================================================================ 23. The Interlace
def interlace():
    L = "interlace"
    g = Geo(231)
    rng = g.rng
    polys = k.MORE[L]["polys"]
    podium, fh = 6.4, 3.705                                         # which brings the highest parapet to its real 88.7 m
    base = lambda storey: podium + (storey - 2) * fh if storey > 2 else podium
    tiers = {}
    for key, p in polys.items():                                   # half-blocks, by the storeys they fill
        lo, hi = int(p["tags"].get("building:min_level", 0)), int(p["tags"].get("building:levels", 0))
        if p["kind"] == "part" and hi >= 6:
            tiers.setdefault((lo, hi), []).append((key, k.ccw(p["outline"])))
    deck, holes = k.poly(L, "r7441127"), k.holes(L, "r7441127")
    g.prism(deck, 0, podium, "B9B3A6", top="C4BBA9", holes=holes, steps=2)
    g.lawn(k.offset(deck, -4), podium + .05, "leaf", .14, holes=[k.offset(h, 4) for h in holes])
    for i, (_, o) in enumerate(o for (lo, _), ps in tiers.items() if lo == 2 for o in ps):
        g.cap(k.offset(o, 3.2), podium + .08 + .004 * i, "C4BBA9")   # paving round the foot of every block
    for (lo, hi), parts in sorted(tiers.items()):
        z0, z1 = base(lo), base(hi)
        floors = hi - lo
        for key, o in parts:
            twin = [q for i, q in parts if i != key]
            shared = lambda i, a, b: any(k.inside(lerp(a, b, .5), k.offset(q, .6)) for q in twin)
            free = [not shared(i, o[i], o[(i + 1) % len(o)]) for i in range(len(o))]
            g.facade(o, z0, floors, fh, ("435560", "50646F", "3A4A53"), bay=4.6, band=1.05, depth=.55, band_color="EFEEE9", vary=.07, parapet=.75, roof=None, skip=shared)
            g.cap(o, z0 - .5, "D9D7D0", up=False)
            above = [q for (l2, _), ps in tiers.items() if l2 == hi for _, q in ps]
            g.cap(o, z1 + .04, "BDB5A4")
            c = k.centroid(o)
            for i in range(len(o)):                                # planted balconies on the open sides
                a, b = Vector(o[i]), Vector(o[(i + 1) % len(o)])
                ln = (b - a).length
                if not free[i] or ln < 8:
                    continue
                d = (b - a) / ln
                nr = Vector((d.y, -d.x))
                for _ in range(round(ln * floors / 52)):
                    w, f, s = rng.choice((3.1, 6.2)), rng.randrange(floors), rng.uniform(3, ln - 6)
                    m = a + d * (s + w / 2) + nr * 1.0
                    z = z0 + f * fh
                    g.box((*m, z - .3), (w, 1.7, .32), "E4E2DB", rot=math.atan2(d.y, d.x), bottom=True)
                    m2 = a + d * (s + w / 2) + nr * 1.78
                    g.box((*m2, z), (w, .1, .95), "C9D2D2", rot=math.atan2(d.y, d.x))
                    if rng.random() < .6:
                        g.hedge([(*(a + d * (s + .3) + nr * 1.55), z + .55), (*(a + d * (s + w - .3) + nr * 1.55), z + .55)], .55, .8, rng.choice(("leaf", "leaf_dark", "leaf_light")), step=1.6)
            open_roof = [(x, y) for x, y in ((lerp(c, rng.choice(o), rng.uniform(.05, .8))) for _ in range(40)) if not any(k.inside((x, y), k.offset(q, 1.2)) for q in above)]
            if len(open_roof) > 8:                                 # roof gardens wherever no block sits on top
                bed = k.offset(o, -2.0)
                if not above or not any(k.inside(q, a) for q in o for a in above):
                    g.lawn(bed, z1 + .12, "leaf")
                for q in open_roof[:12]:
                    u = rng.random()
                    if u < .35:
                        g.tree((*q, z1), rng.uniform(3, 5.2), blobs=3, detail=0)
                    else:
                        g.tuft((*q, z1 + .1), (0, 0, 1), rng.uniform(.8, 1.4), rng.choice(("leaf", "leaf_dark", "leaf_light", "coral")), 8, droop=.1)
    # courtyards: a garden pavilion where one is mapped, lawns, pools and rain trees on the deck
    club = k.poly(L, "w172481865")
    g.facade(k.offset(club, -1.2), podium, 1, 3.6, ("5F7F88", "6B8B93"), bay=2.4, band=0, vary=.06, top_band=False, roof=None)
    g.band(club, -1.3, .4, podium + 3.5, podium + 4.1, "EFEEE9", inner=True)
    g.lawn(k.offset(club, -.6), podium + 3.98, "leaf")
    blocks = [o for (lo, _), ps in tiers.items() if lo == 2 for _, o in ps] + [club]
    clear_of = lambda q, d: k.inside(q, k.offset(deck, -d)) and not any(k.inside(q, k.offset(b, d)) for b in blocks) and not any(k.inside(q, k.offset(h, d)) for h in holes)
    xs, ys = [p[0] for p in deck], [p[1] for p in deck]
    spots = [q for q in ((rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))) for _ in range(900)) if clear_of(q, 7)]
    kept = []
    for q in spots:
        if all(math.dist(q, o) > 17 for o in kept):
            kept.append(q)
            r = rng.uniform(5.5, 7)
            ring = [(q[0] + r * math.cos(t) * (1 + .15 * math.sin(2 * t)), q[1] + r * .8 * math.sin(t)) for t in (TAU * i / 26 for i in range(26))]
            if len(kept) % 4 == 0:
                g.band(ring, -.3, 1.3, podium, podium + .35, "E4E2DB", inner=True)
                g.cap(ring, podium + .22, lambda p: (*mix("teal", "sky", rng.uniform(.2, .5)), 1.0), "LL_Water", step=2.5)
            else:
                g.lawn(ring, podium + .16, rng.choice(("leaf_light", "leaf_dark", "sage")))
                for _ in range(2):
                    t, d = rng.uniform(0, TAU), rng.uniform(1, r * .6)
                    g.tree((q[0] + d * math.cos(t), q[1] + d * math.sin(t), podium), rng.uniform(8, 12), blobs=3)
    ids = ["r7441127", "w172481865"] + sorted({i.split("#")[0] for i, p in polys.items() if p["tags"].get("building:part") == "yes" and "name" not in p["tags"]})
    return Model(L, "The Interlace", g, height=base(24) + .8, replaces=ids, outlines=[deck] + [o for ps in tiers.values() for _, o in ps], plan=(185, 110, (-8, -8)), ao=10,
                 about="Thirty-one apartment blocks, each six storeys tall, are stacked in hexagons round eight courtyards instead of standing in towers.",
                 source="https://en.wikipedia.org/wiki/The_Interlace",
                 shots=[("road", (250, -300, 24), (-5, -5, 40), 42, (150, 40)), ("air", (-290, -260, 230), (-5, -5, 28), 36, (225, 48)), ("court", (-24, -46, 9), (30, 20, 34), 20, (200, 55))])
