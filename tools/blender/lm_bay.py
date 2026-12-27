"""Marina Bay: Marina Bay Sands, Esplanade, Singapore Flyer, Supertree Grove, the garden domes and ArtScience Museum.
Each function builds one landmark and returns a lm_model.Model."""
import math

import numpy as np
from mathutils import Matrix, Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, mix, tone
from lm_model import Model


# ================================================================ 1. Marina Bay Sands
# Tower 1 seen end-on, matched to photographs: height, then the west slab's outer and inner faces and the east slab's inner
# and outer faces, in metres from the tower's centre line. The two slabs lean on each other above the 23rd storey.
MBS_PROFILE = [(0, -22.0, -9.4, 33.6, 49.4), (10.5, -20.9, -8.4, 29.0, 44.0), (27, -19.2, -6.9, 22.6, 37.0), (48, -17.4, -5.3, 15.0, 28.8), (60, -16.5, -4.4, 10.9, 24.4),
               (71, -15.7, -3.7, 7.2, 21.0), (90, -14.7, -2.8, 3.0, 16.8), (111, -14.2, -2.0, 1.1, 13.7), (125, -14.3, -1.6, 0.8, 12.9), (152, -15.3, -1.2, 0.8, 13.6), (183, -17.2, -0.8, 0.8, 17.2)]
MBS_TOP, MBS_DECK = 183.0, 199.3


def _mbs_profile(spread, west):
    """Profile lookup for one tower. spread scales how far the east leg kicks out at the bottom (Tower 1 = 1)."""
    tab = k.spline([(z, a, b, c, d) for z, a, b, c, d in MBS_PROFILE], 160)

    def at(z):
        a, b, c, d = (float(np.interp(z, tab[:, 0], tab[:, i])) for i in range(1, 5))
        if z < 125:
            c, d = 0.8 + (c - 0.8) * spread, 12.9 + (d - 12.9) * spread
            a, b = -14.3 + (a + 14.3) * west, -1.6 + (b + 1.6) * west
        return a, b, c, d
    return at


def _mbs_tower(g, M, L, at, west_len, glass_ends=(True, True)):
    """One tower in its own frame: x across (west -, east +), y along (south 0, north L)."""
    fh, floors = MBS_TOP / 55, 55
    wall, white = "E9E2D2", "F1EDE3"
    dark = ["2A343B", "34424A", "4A4640"]
    rng = g.rng
    with g.frame(M):
        zs = [fh * i for i in range(floors + 1)]
        pr = [at(z) for z in zs]
        # west: a smooth glass wall with upright glass fins
        n = round((west_len - 1.8) / 2.45)
        ys = [0.9 + (west_len - 1.8) * j / n for j in range(n + 1)]
        g.grid([[(pr[f][0], y, zs[f]) for f in range(floors + 1)] for y in ys], None, "LL_Glass", False, flip=True, cell=lambda j, f: tone("84A9B8", (.97, 1.03, 1.0, 1.05, .98)[j % 5] * (.96 + .08 * f / floors)))
        for f in range(1, floors):
            x = pr[f][0]
            g.grid([[(x - .02, y, zs[f] + .22), (x - .16, y, zs[f] + .2), (x - .16, y, zs[f] - .2), (x - .02, y, zs[f] - .22)] for y in (ys[0], ys[-1])], "A9BFC7", "LL_Paint", False)
        for y in ys:
            g.grid([[(at(z)[0], y - .07, z), (at(z)[0] - .5, y - .07, z), (at(z)[0] - .5, y + .07, z), (at(z)[0], y + .07, z)] for z in (MBS_TOP * i / 16 for i in range(17))], "C6D6DA", "LL_Paint", False, flip=True)
        # east: a stack of planted balconies that spreads into terraces near the ground
        bays = round((L - 1.8) / 4.9)
        yb = [0.9 + (L - 1.8) * j / bays for j in range(bays + 1)]
        for f in range(1, floors):
            z, z1, xo, xn = zs[f], zs[f] + fh, pr[f][3], pr[f + 1][3]
            xg = min(xo, xn) - 1.75
            xs = min(xo, pr[f - 1][3]) - 1.8
            two = yb[::2] if len(yb) % 2 else yb[::2] + yb[-1:]
            face = lambda *p, c, m="LL_Paint": g.grid([[(x, y, zz) for x, zz in p] for y in two], None, m, False, cell=lambda i, j: g.vary(c, .025))
            face((xo, z - .3), (xo, z + .95), (xo - .5, z + .95), c=white)
            face((xs, z - .3), (xo, z - .3), c="D8D2C4")
            face((xo - .5, z + .02), (xg, z + .02), c="B9A98F")
            g.grid([[(xg, y, z), (xg, y, z1 - .3)] for y in yb], None, "LL_Glass", False, cell=lambda i, j: g.vary(dark[rng.randrange(3)], .3))
            for y in yb[1:-1]:
                g.grid([[(xg, y - .1, zz), (xo - .45, y - .1, zz), (xo - .45, y + .1, zz), (xg, y + .1, zz)] for zz in (z, z1 - .3)], "E4DDCE", "LL_Paint", False, flip=True)
            for _ in range(3 if z < 60 else 2):
                y = rng.uniform(1.6, L - 1.6)
                g.blob((xo - .15, y, z + 1.0), rng.uniform(.55, .95), rng.choice(("leaf", "leaf_dark", "leaf_light", "sage")), .7, 0, wind=.3)
        # the cream end walls, one per slab, standing just proud of the facades
        for y0, y1, w in ((0, .9, True), (west_len - .9, west_len, True), (0, .9, False), (L - .9, L, False)):
            rings = []
            for f in range(floors + 1):
                a, b = (pr[f][0] - .6, pr[f][1]) if w else (pr[f][2], pr[f][3] + .3)
                rings.append([(a, y0, zs[f]), ((a + b) / 2, y0, zs[f]), (b, y0, zs[f]), (b, y1, zs[f]), ((a + b) / 2, y1, zs[f]), (a, y1, zs[f])])
            shades = [tone(wall, 1 + rng.uniform(-.035, .035)) for _ in range(floors)]
            g.loft(rings, None, "LL_Paint", False, cell=lambda i, j: shades[i], cap1=wall)
        # the glazed slot between the slabs, and their inner faces
        for end, (y, yr, sgn) in enumerate(((0.9, 2.6, 1), (west_len - .9, west_len - 2.6, -1))):
            if not glass_ends[end]:
                continue
            for f in range(floors):
                (a0, b0, c0, d0), (a1, b1, c1, d1) = pr[f], pr[f + 1]
                z, z1 = zs[f], zs[f + 1]
                cols = max(1, round((c0 - b0) / 3))
                P = [[lerp((b0, yr, z), (c0, yr, z), i / cols), lerp((b1, yr, z1 - .35), (c1, yr, z1 - .35), i / cols)] for i in range(cols + 1)]
                g.grid(P, None, "LL_Glass", False, flip=sgn < 0, cell=lambda i, j: g.vary("4F7F7A", .1))
                P = [[(b1, yr - .12 * sgn, z1 - .35), (b1, yr - .12 * sgn, z1)], [(c1, yr - .12 * sgn, z1 - .35), (c1, yr - .12 * sgn, z1)]]
                g.grid(P, "A9B8B6", "LL_Paint", False, flip=sgn < 0)
            for idx, fl in ((1, sgn > 0), (2, sgn < 0)):
                g.grid([[(pr[f][idx], yy, zs[f]) for f in range(floors + 1)] for yy in (y, yr)], wall, "LL_Paint", False, flip=not fl)
        # roof, glass sky lobby and the V-shaped props that carry the SkyPark
        a, b, c, d = pr[-1]
        g.quad((a, .5, MBS_TOP - .02), (d, .5, MBS_TOP - .02), (d, L - .5, MBS_TOP - .02), (a, L - .5, MBS_TOP - .02), "concrete")
        if west_len < L:  # the longer east slab's own inner face where the west slab stops short
            g.grid([[(pr[f][2], yy, zs[f]) for f in range(floors + 1)] for yy in (west_len - 3, L - .5)], wall, "LL_Paint", False, flip=True)
        g.facade([(a + 3.4, 3.5), (d - 3.4, 3.5), (d - 3.4, west_len - 3.5), (a + 3.4, west_len - 3.5)], MBS_TOP, 1, 6.2, ("5B8080", "658B8A"), bay=3.2, band=0, vary=.06, fin=.25, fin_w=.14, fin_color="B9CCD1", top_band=False, roof=None)
        for t in (.045, .32, .62, .9):
            for s in (-1, 1):
                foot = (s * 6.4, t * L + 1.2, MBS_TOP)
                for ex in (-4.4, 4.4):
                    top = (s * 6.4 + ex, t * L + 1.2, 191.6 + (.9 if s * ex > 0 else 0))
                    g.beam(foot, top, .95, .95, white, up=(0, 1, 0))
    return pr


def marina_bay_sands():
    L = "marina_bay_sands"
    g, clear = Geo(11), Geo(12)
    rng = g.rng
    sky = k.poly(L, "w116800998")

    # ---- the three towers, each set square to its own footprint and centred under the deck
    towers = {}
    for name, oid, spread, west in (("T1", "w116801004", 1.0, 1.0), ("T2", "w172307472", .48, .9), ("T3", "w172307471", .22, .7)):
        p = k.poly(L, oid)
        if name == "T3":
            sw, se, ne, nw = (23.71, 81.49), (53.62, 73.08), (68.57, 125.53), (36.36, 125.92)
        else:
            i = min(range(4), key=lambda j: p[j][1])  # the southernmost corner is the south-east one
            se, ne, nw, sw = (p[(i + j) % 4] for j in range(4))
        t = Vector((ne[0] - se[0], ne[1] - se[1], 0))
        length = t.length
        t.normalize()
        n = Vector((t.y, -t.x, 0))
        mid = (Vector((*sw, 0)) + Vector((*se, 0))) / 2 + t * length / 2
        ts = k.cut(sky, (mid.x, mid.y), (n.x, n.y))
        c = mid + n * (ts[0] + ts[-1]) / 2 - t * length / 2
        M = Matrix(((n.x, t.x, 0, c.x), (n.y, t.y, 0, c.y), (0, 0, 1, 0), (0, 0, 0, 1)))
        at = _mbs_profile(spread, west)
        _mbs_tower(g, M, length, at, 46.4 if name == "T3" else length)
        towers[name] = (M, length, at)

    # Tower 1's great glazed atrium end, facing south: canopy, stepped room ends and the level 23 truss
    M, length, at = towers["T1"]
    with g.frame(M):
        b, c = at(59)[1], at(59)[2]
        g.box(((b + c) / 2, -.2, 57.6), (c - b + 1.2, 7.4, 3.4), "F1EDE3", bottom=True)
        for f in range(3, 18):
            z = f * MBS_TOP / 55
            xe, xw = at(z)[2], at(z)[1]
            g.box((xe - .9, 1.6, z - .3), (2.6, 3.2, .55), "F1EDE3", bottom=True)
            g.box((xw + .7, 1.4, z - .3), (1.4, 2.6, .4), "F1EDE3", bottom=True)
        (b0, c0), (b1, c1) = at(70)[1:3], at(80)[1:3]
        for p, q in (((b0, 2.1, 70), (c0, 2.1, 70)), ((b1, 2.1, 80), (c1, 2.1, 80)), ((b0, 2.1, 70), (c1, 2.1, 80))):
            g.beam(p, q, .9, .9, "D8D4C8")

    # glazed halls that link the towers at the ground
    for oid, h in (("w827847308", 18.0), ("w827847309", 13.5)):
        p = k.poly(L, oid)
        g.facade(p, 0, 4 if h > 15 else 3, h / (4 if h > 15 else 3) - .6, ("4A7370", "426865"), bay=2.6, vary=.08, band=.3, depth=.2, band_color="C9D3D2", fin=.3, fin_w=.12, roof="B7BDBB", parapet=1.4)
    p = k.poly(L, "w172307472")  # the drop-off podium along Tower 2's west side, planted on top
    M2, len2, at2 = towers["T2"]
    n2, t2 = Vector((M2[0][0], M2[1][0])), Vector((M2[0][1], M2[1][1]))
    a, b = Vector(p[p.index(min(p, key=lambda q: q[0]))]), None
    b = a + t2 * len2
    strip = [tuple(a), tuple(a + n2 * 7.5), tuple(b + n2 * 7.5), tuple(b)]
    g.prism(strip, 0, 8.2, "D9D2C2", top="B9B2A7")
    g.hedge([(*(a + n2 * 1.4), 8.2), (*(b + n2 * 1.4), 8.2)], 2.2, 1.5, "leaf")

    for M, length, at in towers.values():
        n, t, o = (Vector((M[0][c], M[1][c], 0)) for c in (0, 1, 3))
        x0 = at(0)[3]
        for row, w, h in ((1.6, 2.6, 1.3), (4.2, 2.8, .9)):
            g.hedge([tuple(o + n * (x0 + row) + t * (length * j / 8)) for j in range(9)], w, h, "leaf" if row < 2 else "leaf_dark", step=2.6)
        for j in range(5):
            g.tree(tuple(o + n * (x0 + 4) + t * (length * (j + rng.uniform(.2, .8)) / 5)), rng.uniform(6, 9), blobs=3)

    # ---- the SkyPark: a boat-shaped hull, 340 m long, lofted between its two mapped edges
    W = [(-73.5, -131.0), (-79.6, -122.0), (-81.8, -116.1), (-65.6, -95.9), (-42.0, -63.1), (-37.1, -56.6), (-25.4, -37.5), (-6.9, -3.3), (7.1, 27.7), (13.95, 44.7), (20.8, 63), (31.9, 98), (39.6, 126.8), (47.1, 148.6), (51, 163.7), (54, 169.8), (58, 174.7), (61.3, 176.8), (64.2, 177.1)]
    E = [(-73.5, -131.0), (-66.8, -135.7), (-52.0, -140.1), (-17.1, -96.2), (-2.1, -71.5), (19.8, -35.8), (35.1, -4.6), (49.1, 27.1), (58.7, 55.1), (65.3, 78), (71, 99.5), (74.7, 122.8), (77.7, 143.7), (74.9, 164.6), (73.2, 170.1), (70.7, 173.7), (67.2, 176.4), (64.2, 177.1)]
    N = 84
    we, ee = k.spline(W, N), k.spline(E, N)
    rim, depth = 197.2, 8.6

    def hull_depth(u):
        south, north = min(1.0, u / .085), min(1.0, (1 - u) / .2)
        return depth * math.sqrt(max(0, 1 - (1 - south) ** 2)) * max(0, 1 - (1 - north) ** 2.4) ** .62
    rows = []
    for i in range(N):
        u, a, b = i / (N - 1), we[i], ee[i]
        d = hull_depth(u)
        row = []
        for j in range(19):
            v = -math.cos(math.pi * j / 18)
            q = lerp(tuple(a), tuple(b), (v + 1) / 2)
            row.append((*q, rim - d * max(0, 1 - abs(v) ** 2.3) ** .72))
        rows.append(row)
    g.grid(rows, None, "LL_Metal", True, cell=lambda i, j: g.vary("CFD2CE", .035))
    loop = k.ccw([tuple(p) for p in we[1:]] + [tuple(p) for p in ee[1:-1]][::-1] + [tuple(we[0])])
    inner = k.offset(loop, -1.0)
    top = [[(*p, rim) for p in loop], [(*p, 199.0) for p in k.offset(loop, -.25)], [(*p, 200.4) for p in k.offset(loop, -.75)]]
    g.loft(top, "E3E3DD", "LL_Metal", True)
    g.loft([[(*p, 200.4) for p in k.offset(loop, -.75)], [(*p, 200.4) for p in inner]], "D6D6D0", "LL_Metal", False)
    g.walls(inner, MBS_DECK, 200.4, "C9C4B8", inward=True)
    clear.walls(k.offset(loop, -.85), 200.4, 201.5, mix("sky", "white", .4), "LL_GlassClear")
    clear.walls(k.offset(loop, -.87), 200.4, 201.5, mix("sky", "white", .4), "LL_GlassClear", inward=True)
    # deck paving, in strips so the colour and shading have something to hold on to
    across = lambda i, v, z=MBS_DECK: (*lerp(tuple(we[i]), tuple(ee[i]), v), z)
    g.grid([[across(i, .02 + .96 * j / 10) for j in range(11)] for i in range(1, N - 1)], None, "LL_Paint", False, flip=True, cell=lambda i, j: g.vary("C2A27C" if 2 <= j <= 4 or i > 68 else "CDC5B4", .05))

    def spot(u, v, z=MBS_DECK):
        x = u * (N - 1)
        i = min(N - 2, int(x))
        return (*lerp(lerp(tuple(we[i]), tuple(we[i + 1]), x - i), lerp(tuple(ee[i]), tuple(ee[i + 1]), x - i), v), z)

    def heading(u):
        a, b = spot(u - .01, .5), spot(u + .01, .5)
        return math.atan2(b[1] - a[1], b[0] - a[0])

    # the 150 m infinity pool on the city side
    pool = k.poly(L, "w251802411")
    g.prism(pool, MBS_DECK, 200.15, "E8E4DA", top="E8E4DA")
    g.cap(k.offset(pool, -.55), 200.2, lambda p: (*mix("teal", "sky", rng.uniform(.25, .55)), 1.0), "LL_Water")
    for i in range(46):  # sun loungers and palms beside it
        u = .235 + .385 * i / 45
        x, y, z = spot(u, .37)
        g.box((x, y, z), (2.0, .75, .45), "F4F1EA", rot=heading(u) + math.pi / 2)
        if i % 2 == 0:
            g.palm(spot(u, .315), rng.uniform(7.5, 9.5), rng.choice(("leaf", "leaf_light", "sage")), fronds=9, r=3.0)
        if i % 5 == 2:
            x, y, z = spot(u + .004, .42)
            g.cyl((x, y, z), .06, 2.6, "timber", sides=5, cap=False)
            g.revolve([(1.7, 2.3), (0, 3.0)], (x, y, z), "F6EBD3", sides=8, smooth=False)
            g.cap([(x + 1.7 * math.cos(t), y + 1.7 * math.sin(t)) for t in (TAU * q / 8 for q in range(8))], z + 2.3, "D9CFBA", up=False)

    def oval(u, v, ru, rv, z0, z1, color, top_c, steps=26, glass=None):
        h, (x, y, _) = heading(u), spot(u, v)
        pts = [(x + ru * math.cos(t) * math.cos(h) - rv * math.sin(t) * math.sin(h), y + ru * math.cos(t) * math.sin(h) + rv * math.sin(t) * math.cos(h)) for t in (TAU * j / steps for j in range(steps))]
        if glass:
            g.prism(k.offset(k.ccw(pts), -1.4), MBS_DECK, z0, glass, mat="LL_Glass", top=color, top_mat="LL_Paint")
        g.prism(pts, z0, z1, color, top=top_c, bottom=True)
        return pts

    def slab(u, v, lu, lv, z0, h, color, top_c=None, mat="LL_Paint"):
        x, y, _ = spot(u, v)
        g.box((x, y, z0), (lu, lv, h), color, mat, rot=heading(u), top=top_c, bottom=True)
    glass = "3F5B5E"
    # south restaurant (over Tower 1) with its rounded roof, then the lift house
    oval(.085, .5, 18.5, 14.5, 203.4, 204.3, "ECE9E1", "DAD8D1", glass=glass)
    oval(.085, .5, 13.5, 10.0, 204.3, 205.0, "E4E1D8", "CFCDC6")
    slab(.166, .47, 13, 15, MBS_DECK, 7.7, "B4B6B3", "9EA19F")
    slab(.166, .47, 10, 12, 207.0, .22, mix("navy", "charcoal", .4), mat="LL_Glass")
    # the long low club roofs over Tower 2, carrying solar panels
    for u in (.405, .452, .499, .546):
        slab(u, .74, 14.6, 13.4, 203.2, .8, "F1EEE6", "E9E6DD")
        slab(u, .74, 13.0, 9.0, MBS_DECK, 3.9, glass, mat="LL_Glass")
        for q in (-.09, .09):
            x, y, _ = spot(u, .74 + q)
            g.box((x, y, 204.02), (11.5, 4.4, .16), mix("navy", "charcoal", .35), "LL_Glass", rot=heading(u))
    # north restaurant and lift house over Tower 3, with its red parasols, then the open observation deck
    oval(.80, .52, 18.5, 12.8, 203.0, 203.9, "ECE9E1", "D8D6CF", glass=glass)
    slab(.80, .5, 12.5, 10.5, 203.9, 3.6, "BEC0BC", "A9ACAA")
    for u0, u1, m in ((.70, .728, 5), (.862, .875, 6)):
        for i in range(m):
            for j in range(2):
                x, y, z = spot(u0 + (u1 - u0) * j, .16 + .66 * i / (m - 1) if u0 > .8 else .10 + .28 * i / (m - 1))
                g.cyl((x, y, z), .07, 2.5, "white", sides=5, cap=False)
                g.revolve([(2.3, 2.45), (2.25, 2.6), (0, 3.4)], (x, y, z), "red", sides=8, smooth=False)
                g.cap([(x + 2.3 * math.cos(-t), y + 2.3 * math.sin(-t)) for t in (TAU * q / 8 for q in range(8))], z + 2.45, "B53526", up=False)
    # groves of trees, exactly where the real ones grow, and a green edge
    for u0, u1, v0, v1, m in ((.20, .375, .52, .93, 34), (.585, .735, .5, .93, 34), (.12, .19, .82, .93, 6), (.03, .12, .06, .12, 5)):
        for _ in range(m):
            p = spot(rng.uniform(u0, u1), rng.uniform(v0, v1))
            if rng.random() < .22:
                g.palm(p, rng.uniform(7, 10), rng.choice(("leaf", "leaf_light")), fronds=8, r=2.8)
            else:
                g.tree(p, rng.uniform(5.5, 8.5), rng.uniform(2.6, 3.7), rng.choice(("leaf_dark", "leaf_dark", "leaf", "sage")), blobs=3)
    g.hedge([spot(.10 + .72 * i / 90, .965, 200.3) for i in range(91)], 1.3, .9, "leaf_dark", step=3)

    # ---- the podium: three halls under shell roofs that step like armour, each strip as mapped
    halls = {"w172014440": [f"w8278472{i}" for i in range(64, 81)], "w172014442": [f"w8278472{i}" for i in range(81, 95)], "w172014438": [f"w827847{i}" for i in range(295, 308)]}
    roof0 = 22.0
    for hall, strips in halls.items():
        p = k.poly(L, hall)
        g.facade(p, 0, 5, 4.4, ("323E47", "3A4852"), bay=7, vary=.1, band=1.25, depth=.9, band_color="CFC8BA", parapet=1.2, roof="C4C0B6")
        cx, cy = k.centroid(p)
        for s in strips:
            q, h = k.poly(L, s), float(k.tag(L, s, "height"))
            i = max(range(len(q)), key=lambda j: math.dist(q[j - 1], q[j]))
            far = max(((a, b) for a in q for b in q), key=lambda ab: math.dist(*ab))
            d = Vector((far[1][0] - far[0][0], far[1][1] - far[0][1])).normalized()
            nrm = Vector((-d.y, d.x))
            o = Vector(k.centroid(q))
            ss = [(Vector(v) - o).dot(d) for v in q]
            lo, hi, S = min(ss), max(ss), 15
            left, right = [], []
            for m in range(S):
                f = m / (S - 1)
                c = o + d * (lo + (hi - lo) * (.012 + .976 * f))
                ts = k.cut(q, c, nrm)
                if len(ts) < 2:
                    continue
                z = roof0 + 1.6 + (h + 1.2 - roof0 - 1.6) * (1 - abs(2 * f - 1) ** 2.3)
                left.append((*(c + nrm * ts[0]), z))
                right.append((*(c + nrm * ts[-1]), z))
            col = g.vary("EFECE4", .02)
            P = [[(a[0], a[1], roof0), (a[0], a[1], a[2] - 1.0), a, b, (b[0], b[1], b[2] - 1.0), (b[0], b[1], roof0)] for a, b in zip(left, right)]
            g.grid([r[1:5] for r in P], col, "LL_Paint", False, flip=False)
            g.grid([r[0:2] for r in P], "33414A", "LL_Glass", False)
            g.grid([r[4:6] for r in P], "33414A", "LL_Glass", False)
            for r, rev in ((P[0], False), (P[-1], True)):
                g.add(r, [(0, 1, 2, 3, 4, 5) if not rev else (5, 4, 3, 2, 1, 0)], col)

    # ---- The Shoppes: a long arcade along the water under a ribbed glass vault
    mall, hole = k.poly(L, "r2298319"), k.holes(L, "r2298319")
    g.prism(mall, 0, 11.5, "D9D2C2", top="CBC6BA", holes=hole, steps=2)
    g.band(mall, 0, .7, 10.6, 12.6, "EDE9DF")
    n = len(mall)
    for i in range(n):  # shopfront glass along every long side
        a, b = mall[i], mall[(i + 1) % n]
        ln = math.dist(a, b)
        if ln < 6:
            continue
        nx, ny = (b[1] - a[1]) / ln, (a[0] - b[0]) / ln
        m = max(1, round(ln / 5))
        g.grid([[(*(lerp(a, b, j / m)[0] + nx * .12, lerp(a, b, j / m)[1] + ny * .12), z) for z in (.4, 4.9, 9.8)] for j in range(m + 1)], None, "LL_Glass", False, cell=lambda j, f: g.vary("6A9195", .1))
        for j in range(m + 1):
            x, y = lerp(a, b, j / m)
            g.beam((x + nx * .3, y + ny * .3, 0), (x + nx * .3, y + ny * .3, 10.6), .35, .5, "EDE9DF", up=(nx, ny, 0), caps=False)
    spine = k.spline([(-362, -174), (-328, -144), (-283, -92.5), (-248.4, -48), (-221, -6), (-203, 34), (-174, 92), (-153, 134), (-140, 166), (-131, 194), (-119, 219), (-105, 237), (-88, 251), (-67, 262), (-45, 267), (-20, 264), (-1, 259)], 120)
    tan = np.gradient(spine, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    vault = []
    for i, (p, t) in enumerate(zip(spine, tan)):
        w = 11.5 if 3 < i < 116 else 10.5
        vault.append([(p[0] + t[1] * w * math.cos(a), p[1] - t[0] * w * math.cos(a), 11.5 + 7.6 * math.sin(a)) for a in (math.pi * j / 10 for j in range(11))])
    g.grid(vault, None, "LL_Glass", True, flip=True, cell=lambda i, j: g.vary("7F999D", .07))
    for i in range(0, 120, 2):
        g.tube([(x + (x - spine[i][0]) * .012, y + (y - spine[i][1]) * .012, z + .12) for x, y, z in vault[i]], .3, "EFECE4", sides=4, caps=False)
    for i, rev in ((0, False), (119, True)):
        g.add(vault[i], [tuple(range(11)) if rev else tuple(range(11))[::-1]], "456A6E", "LL_Glass")
    outer = [(p[0] - t[1] * 15.5, p[1] + t[0] * 15.5, 11.5) for p, t in zip(spine[4:112], tan[4:112])]
    keep = [q for q in outer if k.inside(q, k.offset(mall, -1.5))]
    g.hedge(keep, 3.4, 1.8, "leaf", step=3.2)

    replaces = ["w116800998", "w172307472", "w116801004", "w172307471", "w827847308", "w827847309", "r2298319", "w395907258", "w172014440", "w172014442", "w172014438", "w1056849313", "w1056849314", "w1056849315"] + sum(halls.values(), [])
    outlines = [k.poly(L, i) for i in replaces if i not in ("w395907258", "w1056849313", "w1056849314", "w1056849315")]
    return Model(L, "Marina Bay Sands", g, clear=clear, height=207.5, replaces=replaces,
                 about="Three 55-storey hotel towers carry the SkyPark, a 340 m long rooftop garden that reaches more than 65 m beyond the last tower.",
                 source="https://en.wikipedia.org/wiki/Marina_Bay_Sands", outlines=outlines, plan=(330, 230, (-120, 10)),
                 shots=[("west", (-900, 330, 60), (-30, 20, 88), 50, (290, 42)), ("southwest", (-545, -690, 14), (-30, -20, 92), 52, (215, 40)), ("east", (900, -240, 150), (-20, 10, 95), 52, (110, 45)),
                        ("air", (330, -560, 420), (-60, 20, 90), 45, (140, 50)), ("deck", (-190, -330, 330), (10, 10, 195), 50, (170, 50)), ("foot", (-190, -300, 30), (-40, -95, 60), 45, (215, 38)), ("north", (170, 480, 30), (40, 100, 100), 50, (320, 40))])


# ================================================================ 2. Esplanade - Theatres on the Bay
def _durian(g, outline, zrim, ztop, n=60, tip=1.0):
    """One of the two shells: a glass skin under rows of folded aluminium sunshades that follow the sun.

    A square net of n x n cells is eased into the footprint, so the rows run parallel to the rim on all four sides, as on the
    real domes, and the surface stays smooth from corner to corner. zrim(x, y) is the height of the brim."""
    rim = k.spline(outline, 720, closed=True)
    c = rim.mean(0)
    w, v = np.linalg.eigh(np.cov((rim - c).T))
    d = v[:, 1]
    e = np.array((-d[1], d[0]))
    a, b = (rim - c) @ d, (rim - c) @ e
    ang = np.arctan2(b / np.abs(b).max(), a / np.abs(a).max())
    order = np.argsort(ang)
    ang, rim = ang[order], rim[order]

    def at(i, j, lift=0.0):
        x, y = 2 * i / n - 1, 2 * j / n - 1
        u, w = x * math.sqrt(1 - y * y / 2), y * math.sqrt(1 - x * x / 2)      # square to disc
        r = min(1.0, math.hypot(u, w))
        phi = math.atan2(w, u)
        q = np.array([np.interp(phi, ang, rim[:, m], period=TAU) for m in (0, 1)])
        psi = r * math.pi / 2
        out, up = math.sin(psi) ** .9, math.cos(psi) ** .84 if r < 1 - 1e-6 else 0.0
        q2 = c + (q - c) * out
        z0 = zrim(q[0], q[1])
        return Vector((q2[0], q2[1], z0 + (ztop - z0) * up + lift))
    N = [[at(i, j) for j in range(n + 1)] for i in range(n + 1)]
    m = n // 2
    g.grid([[tuple(N[2 * i][2 * j] - Vector((0, 0, .25))) for j in range(m + 1)] for i in range(m + 1)], None, "LL_Glass", True, cell=lambda i, j: g.vary("3C5556", .08))
    lid, sides = ([], [], []), ([], [], [])
    bright, left, right, back = "EFEADC", "E6E1D3", "D8D2C3", "A39D90"
    for i in range(n):
        for j in range(n):
            x, y = (i + .5) / n * 2 - 1, (j + .5) / n * 2 - 1
            e0 = (1 if x > 0 else 3) if abs(x) >= abs(y) else (2 if y > 0 else 0)
            Q = [N[i][j], N[i + 1][j], N[i + 1][j + 1], N[i][j + 1]]
            L0, L1, U1, U0 = (Q[(e0 + q) % 4] for q in range(4))
            nrm = (L1 - L0 + U1 - U0).cross(U0 - L0 + U1 - L1)
            if nrm.length < 1e-6:
                continue
            nrm.normalize()
            r = max(abs(x), abs(y))
            size = min((L1 - L0).length + (U1 - U0).length, (U0 - L0).length + (U1 - L1).length) / 2
            side = abs(nrm.x) / (abs(nrm.x) + abs(nrm.y) + 1e-6)          # facing the low sun: 1 = due east or west
            reach = size * tip * (.62 + .3 * k.smoothstep(.15, .6, r)) * (1.0 - .22 * side)
            drop = .30 - .34 * side
            T = (L0 + L1) / 2 * (1 - drop) + (U0 + U1) / 2 * drop + nrm * reach
            s = g.rng.uniform(.95, 1.05)
            for (V, F, C), tris in ((lid, [(2, 3, 4, bright)]), (sides, [(0, 4, 3, left), (4, 1, 2, right), (4, 3, 2, back), (3, 4, 0, back), (2, 1, 4, back)])):
                b0 = len(V)
                V += [L0, L1, U1, U0, T]
                F += [(b0 + t[0], b0 + t[1], b0 + t[2]) for t in tris]
                C += [tone(t[3], s) for t in tris]
    g.add(*lid, "LL_Paint")                                     # sunlit upper faces
    g.add(*sides, "LL_Metal")


def esplanade():
    L = "esplanade"
    g = Geo(21)
    rng = g.rng
    base = k.poly(L, "w97582570")
    halls = {"w256163012": (lambda x, y: 13.6 - 3.4 * k.smoothstep(20, 95, y)), "w256163011": (lambda x, y: 13.6 - 3.8 * k.smoothstep(-15, -82, x))}

    # the low building that ties the two halls together, faced in rose granite
    g.facade(base, 0, 3, 4.3, ("36444A", "3D4D53"), bay=4.2, band=2.3, depth=.35, band_color="CBAF9C", parapet=1.0, vary=.1, roof="D3C6B4")
    top = 12.95
    for oid, zr in halls.items():
        o = k.poly(L, oid)
        smooth = [tuple(q) for q in k.spline(o, 132, closed=True)]
        smooth = k.ccw(smooth)
        shell = k.offset(smooth, -3.0)
        _durian(g, shell, lambda x, y: zr(x, y) + .5, 35.0)
        # the cream brim
        prof = [(-3.4, .7), (-2.6, .95), (-.5, .35), (0, -.35), (-.35, -1.15), (-2.6, -2.5), (-4.4, -2.7)]
        rings = [[(x, y, zr(x, y) + dz) for x, y in k.offset(smooth, dd)] for dd, dz in prof]
        g.loft(rings[::-1], None, "LL_Paint", True, cell=lambda i, j: "EFE8D8" if i >= 3 else "DDD4C2")
        # leaning glass wall under it, with mullions
        foot, head = k.offset(smooth, -6.0), k.offset(smooth, -4.3)
        lev = [0, .27, .52, .77, 1]
        P = [[(*lerp(f, h, t), t * (zr(*h) - 2.4)) for t in lev] for f, h in zip(foot, head)]
        g.grid(P, None, "LL_Glass", False, wrap_i=True, cell=lambda i, j: g.vary("4F7472" if j < 3 else "5C827F", .1))
        for i in range(0, len(P), 2):
            q = [Vector(v) for v in P[i]]
            out = Vector((head[i][0] - foot[i][0], head[i][1] - foot[i][1], 0)).normalized() * .12
            g.beam(q[0] + out, q[-1] + out, .16, .3, "C9CFCB", up=out, caps=False)
        for t in lev[1:4]:
            g.tube([Vector(p[lev.index(t)]) for p in P], .07, "C9CFCB", sides=4, closed=True)
        # white Y-shaped props on granite piers
        posts = len(smooth) // 5
        for i in range(posts):
            a = i * len(smooth) // posts
            pier, hold = k.offset(smooth, -2.3)[a], zr(*smooth[a]) - 1.9
            if hold < 2:
                continue
            nxt = k.offset(smooth, -1.7)[(a + 3) % len(smooth)]
            prv = k.offset(smooth, -1.7)[(a - 1) % len(smooth)]
            h0 = hold * .42
            ang = math.atan2(nxt[1] - prv[1], nxt[0] - prv[0])
            g.box((*pier, 0), (1.15, 1.15, h0), "CBAF9C", rot=ang)
            for q, w in ((nxt, .55), (prv, .55)):
                g.beam((*pier, h0 - .2), (*q, zr(*q) - 1.5), .75, .6, "F1ECE0", w2=w, h2=.5, caps=False)

    # the ribbed metal roof over the foyer, spread like a fan between the halls
    hub, spokes = Vector((-6.5, -8.5)), 15
    west = [(-62.6, -21.0), (-61.8, -6.0), (-58.4, 6.4), (-52.6, 18.2), (-45.4, 29.6), (-37.9, 37.4), (-31.6, 43.0)]
    arc = k.spline(west, spokes)
    rows = []
    for i, a in enumerate(arc):
        near = lerp(tuple(hub), tuple(a), .16)
        rows.append([(*lerp(near, tuple(a), t), 13.4 + 2.6 * math.sin(math.pi * (.15 + .85 * t)) + (.35 if i % 2 else 0)) for t in (0, .2, .4, .6, .8, 1)])
    g.grid(rows, None, "LL_Paint", False, flip=True, cell=lambda i, j: g.vary("9DA3A4", .05))
    for r in rows[::2]:
        g.tube([Vector(v) + Vector((0, 0, .12)) for v in r], .22, "B9BDBE", sides=4)
    # the round concourse roof, its glazed ring, and the drum beside the concert hall
    cx, cy = 53.0, 3.0
    g.cyl((cx, cy, top), 13.5, 2.6, "7FA09D", "LL_Glass", 40, top="D9D2C4")
    g.revolve([(15.2, 2.6), (15.4, 3.1), (12, 3.9), (6, 4.6), (0, 4.9)], (cx, cy, top), "DCD9CF", sides=40)
    for i in range(20):
        a = TAU * i / 20
        g.beam((cx + 1 * math.cos(a), cy + 1 * math.sin(a), top + 5.0), (cx + 15 * math.cos(a), cy + 15 * math.sin(a), top + 3.3), .3, .22, "B7B6AE")
    g.revolve([(18.5, 0), (18.5, 2.2), (17.6, 2.5), (9, 3.3), (0, 3.6)], (3.0, -63.5, top), "A3A8A6", sides=36, smooth=False)
    # roof garden: lawns, planters and trees on the terrace
    for x, y, rx, ry in ((74, -48, 13, 7), (80, -24, 11, 8), (81, 6, 8, 9), (30, -42, 9, 6), (62, 27, 7, 5)):
        pts = [(x + rx * math.cos(t), y + ry * math.sin(t)) for t in (TAU * q / 18 for q in range(18))]
        if not all(k.inside(q, base) for q in pts):
            continue
        g.prism(pts, top, top + .5, "BBB0A0", top="8A7B66")
        g.lawn(k.offset(pts, -.4), top + .56, "leaf")
        for _ in range(4):
            a, r = rng.uniform(0, TAU), rng.uniform(.2, .75)
            g.tree((x + rx * r * math.cos(a), y + ry * r * math.sin(a), top + .5), rng.uniform(4.5, 7), blobs=3)
    return Model(L, "Esplanade - Theatres on the Bay", g, height=35.6, replaces=["w97582570", *halls],
                 about="Two glass domes hold a concert hall and a theatre. Thousands of spiky sunshades keep them cool, so people call them the durian.",
                 source="https://en.wikipedia.org/wiki/Esplanade_%E2%80%93_Theatres_on_the_Bay", outlines=[base, *(k.poly(L, h) for h in halls)], plan=(115, 60, (8, 5)),
                 shots=[("bay", (-60, -330, 26), (0, 0, 14), 50, (215, 42)), ("air", (150, -210, 190), (5, 0, 8), 45, (200, 48)), ("west", (-260, 20, 40), (-10, 0, 14), 50, (260, 35)), ("close", (-90, -130, 12), (-45, -55, 16), 40, (215, 45))])


# ================================================================ 3. Singapore Flyer
def singapore_flyer():
    L = "singapore_flyer"
    g, w = Geo(31), Geo(32)
    rng = g.rng
    hub = Vector((-6.4, 3.4, 90.0))
    along = Vector((111.85, 87.35, 0)).normalized()            # the wheel's plane, from the mapped slices of the wheel
    axle = Vector((-along.y, along.x, 0))
    up = Vector((0, 0, 1))
    white = "EDEEEA"
    R, gauge = 68.6, 2.35                                        # rim radius, half the width between its two chords

    # ---- the wheel (its own object, origin on the axle)
    p = lambda a, r, s: axle * s + (along * math.sin(a) + up * math.cos(a)) * r
    n = 112
    for s in (-gauge, gauge):
        w.tube([p(TAU * i / n, R, s) for i in range(n)], .46, white, "LL_Paint", sides=8, closed=True)
    w.tube([p(TAU * i / n, R - 1.5, 0) for i in range(n)], .2, white, "LL_Paint", sides=6, closed=True)
    for i in range(56):
        a, b = TAU * i / 56, TAU * (i + 1) / 56
        w.tube([p(a, R, -gauge), p(a, R, gauge)], .24, white, sides=6, caps=False)
        s = 1 if i % 2 else -1
        w.tube([p(a, R, -gauge * s), p(b, R, gauge * s)], .15, white, sides=5, caps=False)
        for q in (-1, 1):
            w.tube([p(a, R, gauge * q), p(a, R - 1.5, 0)], .12, white, sides=4, caps=False)
    for i in range(28):                                          # 112 spokes, crossing from either end of the hub
        a = TAU * (i + .5) / 28
        for j, (end, rim) in enumerate(((-6.2, -gauge), (6.2, gauge), (-6.2, gauge), (6.2, -gauge))):
            b = a + (j - 1.5) * TAU / 112
            lean = .28 if j % 2 else -.28
            w.tube([p(b + lean, 2.3, end), p(b, R, rim)], .075, "C9CDCC", "LL_Metal", sides=3, caps=False)
    ring = lambda s, r: [p(TAU * j / 28, r, s) for j in range(28)]
    prof = [(-8.6, .9), (-8.4, 1.5), (-6.9, 1.6), (-6.8, 2.5), (-5.6, 2.5), (-5.5, 1.5), (5.5, 1.5), (5.6, 2.5), (6.8, 2.5), (6.9, 1.6), (8.4, 1.5), (8.6, .9)]
    w.grid([ring(s, r) for s, r in prof], white, "LL_Paint", False, wrap_j=True, flip=True)
    w.add(ring(-8.6, .9), [tuple(range(28))[::-1]], white)
    w.add(ring(8.6, .9), [tuple(range(28))], white)
    Rc, rc, half = 72.7, 2.05, 3.5                              # 28 capsules, each 4 m across and 7 m long
    for i in range(28):
        a = TAU * i / 28
        c = p(a, Rc, 0)
        e1, e2 = p(a, 1, 0), p(a + math.pi / 2, 1, 0)
        circ = lambda s, r: [c + axle * s + (e1 * math.cos(t) + e2 * math.sin(t)) * r for t in (TAU * j / 20 for j in range(20))]
        glass = ("2F5568", "3A6478", "33596B")
        w.grid([circ(s, rc) for s in (-3.1, -1.6, 0, 1.6, 3.1)], None, "LL_Glass", True, wrap_j=True, flip=True, cell=lambda q, j: w.vary(glass[(q + j // 4) % 3], .06))
        for s0, s1 in ((-half, -3.1), (3.1, half)):
            w.grid([circ(s, r) for s, r in ((s0, rc - .28 if s0 < 0 else rc + .12), (s0 + .12, rc + .12), (s1 - .12, rc + .12), (s1, rc + .12 if s0 < 0 else rc - .28))], white, "LL_Paint", False, wrap_j=True, flip=True)
        for s, fl in ((-half, True), (half, False)):
            q = circ(s, rc - .28)
            w.add(q, [tuple(range(20))[::-1] if fl else tuple(range(20))], w.vary("4A7A8E", .05), "LL_Glass")
            for h in (-.75, .75):
                y = math.sqrt((rc - .28) ** 2 - h * h)
                w.beam(c + axle * (s * 1.004) + e1 * h - e2 * y, c + axle * (s * 1.004) + e1 * h + e2 * y, .09, .09, white, up=axle, caps=False)
        for s in (-1.7, 1.7):                                    # the ring mounts that hold it to the rim
            w.grid([circ(s + ds, rc + dr) for ds, dr in ((-.18, .05), (-.18, .3), (.18, .3), (.18, .05))], white, "LL_Paint", False, wrap_j=True, flip=True)
            for q in (-1, 1):
                w.tube([p(a, R + .3, gauge * q * .8), c + axle * s - e1 * (rc + .1)], .2, white, sides=5, caps=False)

    # ---- the two leaning columns, their feet and the stays
    foot = [Vector((hub.x, hub.y, 0)) + axle * (s * 15.5) for s in (-1, 1)]
    head = [hub + axle * (s * 9.6) for s in (-1, 1)]
    for f, h in zip(foot, head):
        pts = [f + (h - f) * t for t in (0, .02, .5, .985, 1)]
        g.tube(pts, [1.75, 1.42, 1.42, 1.3, 1.3], white, sides=20)
        g.cyl(tuple(f), 3.2, 1.2, "C9C4B8", sides=20)
        g.ball(tuple(h), 1.95, white, nu=18, nv=12)
        d = (h - f).normalized()
        for t in (.93, .955):
            q = f + (h - f) * t
            g.tube([q - d * .25, q + d * .25], 1.75, "C9CDCC", "LL_Metal", sides=20)
        for q in (-1, 1):                                        # four groups of stays run down to the ground
            anchor = Vector((hub.x, hub.y, 0)) + along * (q * 54) + axle * (35 if (h - hub).dot(axle) > 0 else -35)
            anchor.z = 7.4 if k.inside((anchor.x, anchor.y), k.poly(L, "r7227094")) else .2
            for j in range(4):
                off = along * ((j % 2 - .5) * 1.1) + axle * ((j // 2 - .5) * 1.1)
                g.tube([h + off * .5, anchor + off], .11, "B9BDBE", "LL_Metal", sides=4, caps=False)
            g.box((anchor.x, anchor.y, anchor.z - .2), (4.2, 4.2, 1.3), "C9C4B8", rot=math.atan2(along.y, along.x))

    # ---- the terminal: three sweeping white decks round a small rainforest
    tiers = [("r7227094", 0, 7.0), ("r7227093", 7.0, 14.0), ("r7227092", 14.0, 20.6)]
    hole = k.holes(L, "r7227094")[0]
    hs = k.ccw([tuple(q) for q in k.spline(hole, 72, closed=True)])
    for i, (oid, z0, z1) in enumerate(tiers):
        o = k.ccw([tuple(q) for q in k.spline(k.poly(L, oid), 108, closed=True)])
        wall = k.offset(o, -4.2)
        g.grid([[(x, y, z) for z in (z0, z0 + (z1 - z0) * .5, z1 - .8)] for x, y in wall], None, "LL_Glass", False, wrap_i=True, cell=lambda a, b: g.vary(("6B8A8E", "7E9C9E")[b], .07))
        for a in range(0, len(wall), 3):
            x, y = wall[a]
            q = o[a]
            g.beam((x, y, z0), (x, y, z1 - .8), .3, .3, "C9A27A" if i < 2 else "E6E1D5", caps=False)
            if a % 6 == 0:
                x, y = lerp(tuple(wall[a]), tuple(q), .72)
                g.cyl((x, y, z0), .28, z1 - z0 - .8, "EFECE4", sides=8, cap=False)
        # deck edge: a rounded white band with a warm timber underside
        lip = [(-4.4, -.9), (-1.0, -.75), (-.15, -.45), (0, .15), (-.1, .95), (-.5, 1.0), (-.5, .25)]
        rings = [[(x, y, z1 + dz) for x, y in k.offset(o, dd)] for dd, dz in lip]
        g.loft(rings, None, "LL_Paint", True, cell=lambda a, b: "B98A5E" if a == 0 else "F1EDE4")
        inner = k.offset(o, -.5)
        g.cap(inner, z1 + .25, "CFC7B8", holes=[hs], step=6)
        g.walls(hs, z0, z1 - .9, None, "LL_Glass", inward=True, steps=2, cell=lambda a, b: g.vary("7E9C9E", .08))
        g.band(hs, -.05, .35, z1 - .9, z1 + .3, "EFEBE1")
        g.walls(hs, z1 - .9, z1 + 1.1, "EFEBE1", inward=True)
        g.band(hs, -.5, 0, z1 + .25, z1 + 1.1, "F1EDE4", bottom=False)
        if i < 2:                                                # planted edge on the open terraces
            line = [(*q, z1 + .3) for q in k.offset(o, -1.7)]
            for a in range(0, 108, 12):
                if a % 24 == 0:
                    g.hedge(line[a:a + 9], 1.1, 1.0, rng.choice(("leaf", "leaf_dark", "sage")), step=2.2)
        else:                                                    # light sails on the top deck
            for a in range(0, 108, 9):
                x, y = k.offset(o, -5.0)[a]
                g.cyl((x, y, z1 + .2), .08, 3.0, "white", sides=5, cap=False)
                g.revolve([(2.2, 2.7), (0, 3.7)], (x, y, z1 + .2), "F6EBD3", sides=8, smooth=False)
                g.cap([(x + 2.2 * math.cos(t), y + 2.2 * math.sin(t)) for t in (TAU * q / 8 for q in range(8))], z1 + 2.9, "CFC3AB", up=False)
    # the rainforest in the middle and the boarding bridge above it
    g.lawn(hs, .15, "leaf_dark", .25)
    for _ in range(90):
        x, y = rng.uniform(-37, 37), rng.uniform(-21, 37)
        if k.inside((x, y), k.offset(hs, -2.5)) and abs((Vector((x, y, 0)) - Vector((hub.x, hub.y, 0))).dot(axle)) > 5.5:
            (g.palm if rng.random() < .4 else g.tree)((x, y, .1), rng.uniform(8, 17))
    for s in (-1, 1):
        a = Vector((hub.x, hub.y, 0)) + axle * (s * 6.6)
        b = a + axle * (s * 16)
        rot = math.atan2(along.y, along.x)
        g.box((*a.xy, 12.2), (30, 4.4, .7), "D9D2C2", rot=rot, bottom=True)
        for q in (-1, 1):
            c = a + along * (q * 10)
            g.beam((c.x, c.y, 0), (c.x, c.y, 12.2), .9, .9, "2C6FA0", up=along)
            g.beam((c.x, c.y, 12.6), (c + axle * (s * 15)).to_tuple()[:2] + (12.6,), 3.2, .6, "D9D2C2")
    model = Model(L, "Singapore Flyer", g, height=165.0, replaces=["w51761904", "w230082125", "r7227094", "r7227093", "r7227092"] + [i for i in k.MORE[L]["polys"] if i.startswith("w4921199")],
                  about="This giant observation wheel stands 165 m tall. Its 28 glass capsules take about half an hour to go round once.",
                  source="https://en.wikipedia.org/wiki/Singapore_Flyer", outlines=[k.poly(L, i) for i in ("r7227094", "r7227092", "w230082125")] + [k.holes(L, "r7227094")[0]], plan=(85, 170, (0, 5)),
                  parts={"wheel": (w, tuple(hub))}, pivots={"wheel": tuple(axle)},
                  shots=[("bay", (210, -330, 14), (-6, 3, 84), 42, (200, 40)), ("side", (330, 90, 30), (-6, 3, 84), 42, (130, 35)), ("deck", (60, -100, 55), (-4, 0, 12), 40, (190, 50)), ("capsule", (60, -52, 118), (28, 32, 146), 50, (190, 45))])
    w.v = [(x + hub.x, y + hub.y, z + hub.z) for x, y, z in w.v]
    return model


# ================================================================ 4. Supertree Grove
# centre, trunk radius at the foot, height, canopy radius (positions and trunks as mapped)
SUPERTREES = [((-1.5, 1.5), 6.9, 50, 22.5), ((24.1, 44.1), 4.8, 42, 18.5), ((-24.3, -37.7), 4.8, 42, 18.5), ((-40.0, 41.0), 3.9, 37, 15), ((41.9, 8.1), 3.6, 37, 15), ((58.9, 29.3), 3.2, 32, 12.8),
              ((-11.8, 55.8), 2.9, 30, 11.8), ((-53.6, 8.0), 2.9, 30, 11.8), ((52.0, -19.5), 2.7, 30, 11.8), ((20.2, -29.9), 2.5, 28, 11), ((50.4, 62.8), 2.5, 27, 10.6), ((-31.9, -68.8), 2.2, 25, 10)]
SKYWAY = [(-29.8, -34.5), (-32.1, -30.0), (-34.2, -27.2), (-36.1, -24.2), (-37.8, -20.9), (-39.7, -16.5), (-40.9, -12.0), (-41.8, -6.3), (-42.1, .3), (-41.6, 6.3), (-40.1, 12.5), (-37.8, 18.8), (-34.1, 26.2), (-29.9, 32.4),
          (-25.7, 37.8), (-19.5, 43.5), (-13.2, 47.1), (-5.6, 49.6), (1.0, 50.6), (4.5, 50.3), (13.3, 47.9), (18.2, 46.4)]


def _supertree(g, lights, at, r0, H, R):
    """A planted concrete trunk inside a cage of steel stems that flare and fork into the canopy."""
    rng = g.rng
    x, y = at
    big = H > 45
    waist, neck = r0 * .64, H * .60
    # the living skin: a lumpy patchwork of bromeliads, ferns and climbers
    greens = ("2A5A2E", "2F6B34", "34622F", "3E7A3A", "4A6E34")
    rows, sides = max(16, round(H * .55)), 24
    patch = [[rng.choice(greens) for _ in range(sides + 1)] for _ in range(rows + 1)]
    rad = lambda t: r0 + (waist - r0) * k.smoothstep(0, .75, t) if t < .8 else waist * (1 + (t - .8) * .35)
    skin = [[(x + (rad(i / rows) + rng.uniform(-.13, .3)) * math.cos(TAU * j / sides), y + (rad(i / rows) + rng.uniform(-.13, .3)) * math.sin(TAU * j / sides), neck * i / rows) for j in range(sides)] for i in range(rows + 1)]
    look = {}
    for i, r in enumerate(skin):
        for j, q in enumerate(r):
            look[q] = (*tone(patch[i][j], rng.uniform(.55, 1.1)), .05)
    g.loft(skin, lambda q: look[q], "LL_Leaf", True)
    drift = [(rng.uniform(0, TAU), rng.uniform(.1, .8), rng.choice(("magenta", "C2577A", "B5475F", "D98A3D", "leaf_yellow"))) for _ in range(9)]
    for _ in range(round(H * r0 * (1.55 if big else 1.9))):       # sprays of ferns and bromeliads, with drifts of flower colour
        t, a = rng.uniform(.01, .99), rng.uniform(0, TAU)
        rr = rad(t) + .05
        col = rng.choice(("leaf", "leaf_dark", "4F8F3C", "leaf_light", "sage", "3E7A3A"))
        for da, dt, dc in drift:
            if abs((a - da + math.pi) % TAU - math.pi) < .28 and abs(t - dt) < .16 and rng.random() < .75:
                col = dc
        g.tuft((x + rr * math.cos(a), y + rr * math.sin(a), neck * t), (math.cos(a), math.sin(a), .35), rng.uniform(.55, 1.05), col, 6)
    # the canopy's inner funnel and its round top with solar panels
    prof = lambda t: (waist + (R - waist) * t ** 1.55, neck + (H * .985 - neck) * (1 - max(0, 1 - t) ** 2.1))
    fun = [(waist * .96, neck - .2)] + [(prof(t)[0] * .93, prof(t)[1] + .15) for t in (.12, .24, .36, .46, .54)]
    g.revolve(fun, (x, y, 0), "CFC8B9", sides=28)
    rt, zt = fun[-1]
    if big:                                                      # the tallest one carries the round lookout
        g.revolve([(rt + .2, zt), (rt + 1.4, zt + .5)], (x, y, 0), "E4DED0", sides=36)
        g.cyl((x, y, zt + .5), rt + .9, 2.7, "7FA3A6", "LL_Glass", 36)
        g.revolve([(rt + 1.6, zt + 3.2), (rt + 1.7, zt + 3.7), (rt * .4, zt + 4.3), (0, zt + 4.4)], (x, y, 0), "E9E4D8", sides=36)
        zt += 4.0
    top = [(x + rt * math.cos(TAU * j / 32), y + rt * math.sin(TAU * j / 32)) for j in range(32)]
    g.walls(top, zt - .1, zt + .7, "EDE9DF")
    for j in range(16):
        a0, a1 = TAU * j / 16, TAU * (j + 1) / 16
        am, h = (a0 + a1) / 2, zt + .6
        P = lambda r, a, dz=0: (x + r * math.cos(a), y + r * math.sin(a), h + dz)
        c = mix("navy", "glass", .5) if j % 2 or not big else "D9E0DC"
        g.add([P(rt * .3, a0), P(rt * .97, a0), P(rt * .97, am), P(rt * .97, a1), P(rt * .3, a1)], [(0, 1, 2, 3, 4)], "DCE3DC")
        q = .13
        g.add([P(rt * .4, a0 + q, .06), P(rt * .86, a0 + q * .6, .06), P(rt * .86, a1 - q * .6, .06), P(rt * .4, a1 - q, .06)], [(0, 1, 2, 3)], c, "LL_Glass")
        g.beam(P(rt * .28, a0, .1), P(rt * 1.0, a0, .1), .22, .3, "F1EFE8")
    g.cyl((x, y, zt + .5), rt * .3, .5, "leaf", "LL_Leaf", 16)
    # steel stems: straight up the trunk, then a flaring, forking crown
    steel, tipc = "7A3A55", "A85C7C"
    n = max(14, round(r0 * 5.2))
    n -= n % 2
    for i in range(n):
        a = TAU * i / n
        w = rng.uniform(-.05, .05)
        pts = [(x + (rad(t) + .32) * math.cos(a + w * t), y + (rad(t) + .32) * math.sin(a + w * t), neck * t) for t in (0, .3, .6, .85)]
        pts += [(x + prof(t)[0] * math.cos(a), y + prof(t)[0] * math.sin(a), prof(t)[1]) for t in (.06, .2, .36, .5, .6)]
        g.tube(pts, [.17] * 5 + [.16, .15, .14, .13], lambda q, z0=neck: mix(steel, tipc, k.smoothstep(z0, H, q[2])), sides=4, caps=False)
    level = [(TAU * i / n, .6) for i in range(n)]
    for ring_t, fork, rr in ((.74, True, .115), (.86, True, .1), (.95, False, .085), (1.03, R > 9.8, .075)):
        nxt = []
        gap = TAU / len(level)
        for a, t in level:
            kids = (-.26, .26) if fork else (rng.choice((-.2, .2, .12, -.12)),)
            for s in kids:
                b, u = a + s * gap * rng.uniform(.75, 1.25), ring_t + rng.uniform(-.028, .028)
                p0, p1 = prof(min(t, 1.06)), prof(min(u, 1.06))
                A = (x + p0[0] * math.cos(a), y + p0[0] * math.sin(a), p0[1])
                B = (x + p1[0] * math.cos(b), y + p1[0] * math.sin(b), p1[1] + rng.uniform(-.25, .35))
                g.tube([A, B], rr, tipc, sides=3, caps=False)
                nxt.append((b, u))
                if ring_t > .9 and rng.random() < (.42 if big else .5):
                    lights.add(*_spark(B, .17), rng.choice(("FFD9A0", "FFC9E0", "E3B8FF", "FFE9C4")), "LL_Emit")
        level = nxt
    for j in range(n):                                           # warm lamps up the trunk
        t, a = rng.uniform(.15, .95), rng.uniform(0, TAU)
        lights.add(*_spark((x + (rad(t) + .5) * math.cos(a), y + (rad(t) + .5) * math.sin(a), neck * t), .13), "FFCB8A", "LL_Emit")
    # planting bed with a stone kerb
    bed = r0 + 2.0
    g.revolve([(bed + .5, 0), (bed + .5, .5), (bed, .5), (bed, .3)], (x, y, 0), "CFC6B5", sides=36, smooth=False)
    g.cap([(x + bed * math.cos(TAU * j / 24), y + bed * math.sin(TAU * j / 24)) for j in range(24)], .32, "6B4E3A")
    for _ in range(round(bed * 9)):
        a, r = rng.uniform(0, TAU), rng.uniform(r0 + .1, bed - .2)
        g.tuft((x + r * math.cos(a), y + r * math.sin(a), .3), (0, 0, 1), rng.uniform(.7, 1.4), rng.choice(("leaf", "leaf_light", "leaf_dark", "leaf", "coral")), 7, droop=.1)


def _spark(c, r):
    x, y, z = c
    return [(x + r, y, z), (x, y + r, z), (x - r, y, z), (x, y - r, z), (x, y, z + r), (x, y, z - r)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]


def supertree_grove():
    L = "supertree_grove"
    g, lights = Geo(41), Geo(42)
    for at, r0, H, R in SUPERTREES:
        _supertree(g, lights, at, r0, H, R)
    # OCBC Skyway: a golden walkway 22 m up, hung from the two 42 m trees
    z, w = 22.0, 1.25
    gold, deck = "D9A441", "8B6A45"
    path = k.spline(SKYWAY, 90)
    tan = np.gradient(path, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    nrm = np.stack([-tan[:, 1], tan[:, 0]], 1)

    def walkway(P, N, closed=False, cables=True, hang=None):
        sec = [(-w, .12), (-w - .12, .12), (-w - .12, -.35), (-w * .5, -.75), (w * .5, -.75), (w + .12, -.35), (w + .12, .12), (w, .12)]
        rows = [[(*(p + n * s), z + dz) for s, dz in sec] for p, n in zip(P, N)]
        g.grid(rows, gold, "LL_Paint", False, wrap_i=closed)
        g.grid([[(*(p + n * s), z + .1) for s in (-w, w)] for p, n in zip(P, N)], None, "LL_Paint", False, flip=False, wrap_i=closed, cell=lambda i, j: g.vary(deck, .1))
        g.grid([[(*(p + n * s), z + .1) for s in (-w, w)] for p, n in zip(P, N)], None, "LL_Paint", False, flip=True, wrap_i=closed, cell=lambda i, j: g.vary(deck, .1))
        for s in (-w - .06, w + .06):
            g.tube([(*(p + n * s), z + 1.25) for p, n in zip(P, N)], .055, gold, sides=4, closed=closed, caps=False)
            g.tube([(*(p + n * s), z + .7) for p, n in zip(P, N)], .03, gold, sides=3, closed=closed, caps=False)
            for p, n in zip(P[::1], N[::1]):
                q = p + n * s
                g.beam((*q, z + .1), (*q, z + 1.27), .05, .05, gold, caps=False)
    walkway(path, nrm)
    for (cx, cy), r in ((SUPERTREES[1][0], 6.2), (SUPERTREES[2][0], 6.2)):    # the rings round the two trunks
        t = np.linspace(0, TAU, 32, endpoint=False)
        P = np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], 1)
        walkway(P, np.stack([-np.cos(t), -np.sin(t)], 1), closed=True)
    for i in range(3, 88, 2):
        p = path[i]
        (cx, cy), _, H, R = min(SUPERTREES[1:3], key=lambda s: math.dist(s[0], p))
        a = math.atan2(p[1] - cy, p[0] - cx)
        d = math.dist((cx, cy), p)
        r = min(R * .82, d * .8)
        zc = H * (.60 + .385 * (1 - (1 - ((r - 3) / (R - 3)) ** (1 / 1.55)) ** 2.1))
        for s in (-1, 1):
            q = p + nrm[i] * s * (w + .06)
            a2 = a + s * .05
            g.tube([(*q, z + 1.2), (cx + r * math.cos(a2), cy + r * math.sin(a2), zc)], .03, "B9BDBE", "LL_Metal", sides=3, caps=False)
    ids = [i for i, q in k.MORE[L]["polys"].items() if q["kind"] != "area" and any(math.dist(k.centroid(k.ccw(q["outline"])), s[0]) < 2.2 for s in SUPERTREES)]
    return Model(L, "Supertree Grove", g, height=51.0, replaces=sorted({i.split("#")[0] for i in ids}) + ["w687915906"], parts={"lights": (lights, (0, 0, 0))}, ao=8,
                 about="Twelve steel and concrete trees up to 50 m tall wear living skins of ferns, orchids and climbers. A walkway joins two of them.",
                 source="https://en.wikipedia.org/wiki/Gardens_by_the_Bay", outlines=[k.ccw(k.MORE[L]["polys"][i]["outline"]) for i in ids if k.MORE[L]["polys"][i]["tags"].get("height") == "0.5"] + [[*SKYWAY]], plan=(85, 60, (0, 0)),
                 shots=[("lawn", (120, 210, 7), (0, 5, 24), 45, (320, 40)), ("air", (-150, -170, 95), (0, 4, 18), 42, (230, 48)), ("walk", (-66, -46, 25), (-10, 26, 23), 28, (250, 42)), ("under", (-10, -62, 1.7), (-14, -12, 28), 24, (200, 50))])


# ================================================================ 5. The Flower Dome and the Cloud Forest
def _shell(g, clear, inland, water, H, ribs, peak=.56, full=.62, U=52, V=30, off=1.9, rib_w=1.5):
    """A glass shell under a fan of white arches. inland / water: where each arch lands on either side, as plan curves."""
    A, B = k.spline(inland, 121), k.spline(water, 121)
    p = math.log(.5) / math.log(peak)

    def at(u, v):
        x = u * 120
        i = min(119, int(x))
        a, b = A[i] + (A[i + 1] - A[i]) * (x - i), B[i] + (B[i + 1] - B[i]) * (x - i)
        h = H * max(0.0, math.sin(math.pi * u ** .94)) ** full
        t = v ** p
        q = a + (b - a) * v
        return Vector((q[0], q[1], h * max(0.0, math.sin(math.pi * t)) ** .70))

    def normal(u, v):
        e = .006
        d1 = at(min(1, u + e), v) - at(max(0, u - e), v)
        d2 = at(u, min(1, v + e)) - at(u, max(0, v - e))
        n = d1.cross(d2)
        n = -n if n.z < 0 else n
        return n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
    vv = [.5 - .5 * math.cos(math.pi * j / V) for j in range(V + 1)]          # closer together near the ground, where it curves most
    uu = [.012 + .976 * i / U for i in range(U + 1)]
    P = [[at(u, v) for v in vv] for u in uu]
    turn = (P[U // 2 + 1][V // 2] - P[U // 2][V // 2]).cross(P[U // 2][V // 2 + 1] - P[U // 2][V // 2]).z < 0
    tint = lambda i, j: clear.vary("BFDDE0", .06)
    clear.grid(P, None, "LL_GlassClear", True, flip=turn, cell=tint)
    clear.grid(P, None, "LL_GlassClear", True, flip=not turn, cell=tint)
    for i in range(0, U + 1, 2):                                               # the fine steel net that holds the glass
        g.tube(P[i], .11, "E3E8E6", sides=3, caps=False)
    for j in range(1, V):
        g.tube([P[i][j] for i in range(U + 1)], .11, "E3E8E6", sides=3, caps=False)
    for i in range(ribs):                                                      # the big arches, standing clear of the glass
        u = .035 + .93 * i / (ribs - 1)
        ring = []
        for v in vv:
            q, n = at(u, v), normal(u, v)
            lift = off * (.55 + .45 * math.sin(math.pi * v))
            c = q + n * lift
            t = (at(u, min(1, v + .01)) - at(u, max(0, v - .01))).normalized()
            s = t.cross(n).normalized()
            ww, dd = rib_w / 2 * (1.25 - .35 * math.sin(math.pi * v)), .62
            ring.append([tuple(c + s * a * ww + n * b * dd) for a, b in ((-1, -1), (1, -1), (.8, 1), (-.8, 1))])
        ring[0] = [(x, y, 0) for x, y, _ in ring[0]]
        ring[-1] = [(x, y, 0) for x, y, _ in ring[-1]]
        g.grid(ring, "F3F1EB", "LL_Paint", False, wrap_j=True)
        for r in (ring[0], ring[-1]):                                          # concrete feet
            c = sum((Vector(q) for q in r), Vector()) / 4
            g.box((c.x, c.y, 0), (2.6, 2.6, .7), "CFC8B9")
    edge = [tuple(P[i][0].xy) for i in range(U + 1)] + [tuple(P[i][-1].xy) for i in range(U, -1, -1)]
    edge = k.ccw(edge)
    g.band(edge, -.6, .7, 0, 1.0, "D9D2C2", inner=True)
    return at, edge


def garden_domes():
    L = "garden_domes"
    g, clear = Geo(51), Geo(52)
    rng = g.rng
    # the Flower Dome: low and wide, 38 m high
    f_in = [(6.5, 5.5), (2.5, .5), (-6, -2), (-18.5, -7), (-32, -12.6), (-46, -16.6), (-60, -18.4), (-76, -19.2), (-90, -17.6), (-100, -13.8), (-111, -5.5), (-119.5, 3), (-127, 16)]
    f_out = [(9.5, 17), (4, 27), (-6, 40.4), (-19.4, 53), (-34.8, 64.4), (-52, 72.6), (-70, 79), (-90, 83), (-112, 83.7), (-133, 80.8), (-147.5, 75.8), (-151, 67), (-149, 55)]
    at, edge = _shell(g, clear, f_in, f_out, 35.6, 21)
    # the Cloud Forest: smaller on the ground, 58 m high to the top of its arches
    c_in = [(37, 1), (31.5, -6.5), (28.6, -16), (28.8, -28), (31, -41), (35, -54), (42, -67), (51.5, -77.2), (64, -81.8), (80, -84.4), (97, -84.4), (110, -83.2), (119, -82.3)]
    c_out = [(42, 3.4), (50.5, 5.5), (60, 5.4), (73, 3.7), (87, 0), (101, -7), (114.5, -18.4), (124, -31), (129, -43), (131, -58), (131, -70), (129.2, -77)]
    at2, edge2 = _shell(g, clear, c_in, c_out, 55.6, 17, full=.66)

    # Flower Dome: terraces of dry-country trees and flower beds
    e0 = k.offset(edge, -1.2)
    g.cap(e0, .25, "D8C7A2")
    c = Vector(k.centroid(edge))
    for t, z, col in ((.80, 1.6, "CDBB95"), (.6, 3.2, "C7B48C"), (.4, 5.0, "C2AE85")):
        ter = [tuple(c + (Vector(q) - c) * t + Vector((-6, 6)) * (1 - t)) for q in e0]
        g.prism(ter, .2, z, "B8A88B", top=col)
        for i in range(0, len(ter), 2):
            q = ter[i]
            g.blob((q[0], q[1], z + .1), rng.uniform(1.0, 1.9), rng.choice(("pink", "magenta", "sun", "coral", "lilac", "leaf_light", "leaf", "sage")), .55, 1, wind=.2)
    for _ in range(110):
        u, v = rng.uniform(.1, .92), rng.uniform(.12, .88)
        q = at(u, v)
        h = min(q.z * .62, rng.uniform(4.5, 11))
        if h > 3 and k.inside(q.xy, e0):
            d = (Vector(q.xy) - c).length / 60
            base = 5.0 if d < .33 else 3.2 if d < .5 else 1.6 if d < .7 else .2
            (g.palm if rng.random() < .4 else g.tree)((q.x, q.y, base), h, color=rng.choice(("leaf", "sage", "leaf_dark", "leaf_light")))

    # Cloud Forest: the 35 m planted mountain, its waterfall and two aerial walks
    e1 = k.offset(edge2, -1.2)
    g.cap(e1, .25, "7D8B6A")
    mx, my, mh = 84.0, -43.0, 39.0
    rings, sides = 22, 34
    lob = [rng.uniform(-1, 1) for _ in range(8)]

    def mount(i, j):
        t, a = i / rings, TAU * j / sides
        r = 17.0 * (1 - .50 * t ** .85) * (1 + .07 * math.sin(3 * a + lob[0] * 3) + .05 * math.sin(5 * a + 4 * t + lob[1] * 3)) + rng.uniform(-.7, .7)
        if t > .93:
            r *= .8
        return (mx + r * math.cos(a) + 2.5 * t, my + r * math.sin(a) * .92, mh * t + rng.uniform(-.4, .4))
    M = [[mount(i, j) for j in range(sides)] for i in range(rings + 1)]
    greens = ("leaf_dark", "leaf_dark", "leaf", "3F7F3C", "5B9444", "leaf_light", "8A4358")
    pal = [[rng.choice(greens) for _ in range(sides // 2 + 1)] for _ in range(rings // 2 + 1)]
    look = {q: (*tone(pal[i // 2][j // 2], rng.uniform(.6, 1.3)), .1) for i, r in enumerate(M) for j, q in enumerate(r)}
    g.loft(M, lambda q: look[q], "LL_Leaf", True, cap1=None)
    g.add([*M[-1], (mx + 2.5, my, mh + 1.2)], [(j, (j + 1) % sides, sides) for j in range(sides)], lambda q: (*tone("leaf", rng.uniform(.8, 1.2)), .1), "LL_Leaf", True)
    for _ in range(150):
        i, j = rng.randrange(rings), rng.randrange(sides)
        g.blob(M[i][j], rng.uniform(.8, 1.7), rng.choice(greens[:6] + ("pink", "coral", "sun")), .75, 0, wind=.25)
    fa = math.radians(200)                                                     # the waterfall faces the visitor as they come in
    fpts = [(mx + 2.5 * t + (17.0 * (1 - .50 * t ** .85) + 1.7) * math.cos(fa), my + (17.0 * (1 - .50 * t ** .85) + 1.7) * .92 * math.sin(fa), mh * t) for t in (.97, .94, .8, .6, .4, .2, .02)]
    side = Vector((-math.sin(fa), math.cos(fa), 0))
    g.grid([[tuple(Vector(q) + side * s * (1.5 + .25 * i)) for s in (1, .5, 0, -.5, -1)] for i, q in enumerate(fpts)], None, "LL_Water", True, cell=lambda i, j: g.vary("DCEFF2", .05))
    g.cap([(fpts[-1][0] - 1 + 5 * math.cos(t), fpts[-1][1] + 6 * math.sin(t)) for t in (TAU * q / 20 for q in range(20))], .5, "8FC7D0", "LL_Water")
    for zz, r0, col, bow in ((33.5, 11.5, "4A4C52", (13, 250, 1.0)), (21.5, 14.5, "B9BDBE", (12, 300, 1.2))):
        loop = []
        for j in range(48):                                                    # a walkway that swings out from the mountain and back
            a = TAU * j / 48
            d = abs((math.degrees(a) - bow[1] + 180) % 360 - 180)
            loop.append((mx + 2 + (r0 + bow[0] * bow[2] * math.exp(-(d / 34) ** 2)) * math.cos(a), my + (r0 + bow[0] * bow[2] * math.exp(-(d / 34) ** 2)) * math.sin(a) * .92, zz))
        g.tube(loop, 1.15, col, sides=4, closed=True, smooth=False, flat=.38)
        for q in (1.0, -1.0):
            g.tube([(x + q * (x - mx) / math.hypot(x - mx, y - my), y + q * (y - my) / math.hypot(x - mx, y - my), z + 1.3) for x, y, z in loop], .06, "D9DCDC", sides=3, closed=True)
        for j in range(0, 48, 6):
            x, y, z = loop[j]
            g.tube([(x, y, z - .3), (mx + 2 + (x - mx - 2) * .45, my + (y - my) * .45, z - 6)], .16, col, sides=4, caps=False)
    for _ in range(70):
        a, r = rng.uniform(0, TAU), rng.uniform(20, 46)
        x, y = mx - 4 + r * math.cos(a), my + r * math.sin(a)
        if k.inside((x, y), k.offset(edge2, -7)):
            (g.palm if rng.random() < .5 else g.tree)((x, y, .2), rng.uniform(4, 9), color=rng.choice(("leaf", "leaf_dark", "leaf_light")))

    # the leaf-shaped canopy between them
    canopy = k.poly(L, "w172297160")
    zf = lambda x, y: 8.4 + 1.9 * math.exp(-((x - 8) ** 2 + (y + 18) ** 2) / 900) + .5 * math.sin(x * .16 + y * .1)
    g.cap(canopy, zf, "DAD6CB", step=5)
    g.cap(canopy, lambda x, y: zf(x, y) - .9, "B9A98E", up=False, step=5)
    g.walls(canopy, lambda x, y: zf(x, y) - .9, zf, "EFEBE1")
    P = k.resample(canopy, 9, True)
    for x, y in k.offset(k.ccw(P), -1.6)[::2]:
        if k.inside((x, y), canopy):
            g.cyl((x, y, 0), .22, zf(x, y) - .8, "EFEBE1", sides=8, cap=False)
    for x0, y0, x1, y1, col in ((2, 10, 24, 6, "coral"), (4, -2, 26, -6, "sun"), (0, -14, 21, -17, "coral"), (2, -24, 19, -27, "orange"), (-14, -18, -30, -25, "sun"), (6, -48, 14, -48, "coral")):
        g.grid([[(*lerp((x0, y0), (x1, y1), t), zf(*lerp((x0, y0), (x1, y1), t)) + .12) for t in (0, .25, .5, .75, 1)], [(*lerp((x0, y0 + 1.6), (x1, y1 + 1.6), t), zf(*lerp((x0, y0 + 1.6), (x1, y1 + 1.6), t)) + .12) for t in (0, .25, .5, .75, 1)]], col, "LL_Paint", False, flip=True)
    for oid in ("w530421065", "w530421066"):
        g.facade(k.poly(L, oid), 0, 1, 6.2, ("5E7F84", "6B8C90"), bay=2.6, band=.4, depth=.3, band_color="E9E4D8", parapet=.5, roof="C9C4B8")
    return Model(L, "Flower Dome and Cloud Forest", g, clear=clear, height=58.0, replaces=["w171142595", "w171142597", "w172297160", "w530421065", "w530421066"],
                 about="Two cool glasshouses with no columns inside. The taller one, the Cloud Forest, holds a planted mountain and a 35 m waterfall.",
                 source="https://divisare.com/projects/213453", outlines=[k.poly(L, i) for i in ("w171142595", "w171142597", "w172297160")], plan=(165, 80, (-12, 0)),
                 shots=[("water", (-330, 420, 26), (-10, 0, 20), 60, (300, 42)), ("air", (-260, -250, 170), (-8, 0, 12), 42, (210, 50)), ("cloud", (170, -170, 40), (84, -40, 24), 45, (150, 45)), ("south", (-120, -230, 24), (-55, 20, 16), 48, (190, 45))])


# ================================================================ 7. ArtScience Museum
def artscience():
    L = "artscience"
    g = Geo(71)
    rng = g.rng
    C = Vector((-6.3, -5.5, 0))
    # each finger: compass-free angle, reach (to the mapped outline, less the bulge of its back), height, how far round the curve it goes, tip thickness
    fingers = [(71, 39.8, 60, 90, 7.0), (28, 41.5, 54, 87, 7.0), (-7, 49.4, 49, 82, 6.6), (-40, 52.6, 44.5, 77, 6.2), (-74, 48.4, 39.5, 71, 5.8), (-108, 31.4, 35, 63, 5.0), (-142, 30.9, 33.5, 61, 4.8), (-177, 29.8, 33.0, 60, 4.8), (146, 30.5, 33.0, 60, 4.8), (109, 31.8, 34.0, 61, 4.8)]
    zb, white = 11.8, "F2EFE8"
    n = len(fingers)
    for q, (deg, R, H, phi, tip) in enumerate(fingers):
        th = math.radians(deg)
        lo = math.radians((deg - fingers[(q + 1) % n][0]) % 360) / 2       # half the angle to the neighbour on either side
        hi = math.radians((fingers[q - 1][0] - deg) % 360) / 2
        er, et = Vector((math.cos(th), math.sin(th), 0)), Vector((-math.sin(th), math.cos(th), 0))
        pe, tall = math.radians(phi), H > 37
        S = 22
        rows = []
        p1 = (R - tip - 2, 31) if phi > 80 else (R - tip - 6, 30) if tall else ((R - tip) * .62, 28.6)
        p2 = (R - tip, H) if tall else (R - tip * .82, H + 1.6)
        for i in range(S + 1):
            s = .06 + .94 * i / S
            f = pe * s
            ro, zo = R * math.sin(f) / math.sin(pe), zb + ((H if tall else H - 2.6) - zb) * (1 - math.cos(f)) / (1 - math.cos(pe))
            t = s ** .92
            ri = (1 - t) ** 2 * 6.0 + 2 * t * (1 - t) * p1[0] + t * t * p2[0]
            zi = (1 - t) ** 2 * 27.4 + 2 * t * (1 - t) * p1[1] + t * t * p2[1]
            wide = (23.5 - 10.0 * k.smoothstep(.55, 1, s)) if tall else (18.5 - 5.5 * k.smoothstep(.6, 1, s))
            left, right = min(ro * math.tan(hi * .985), wide / 2), min(ro * math.tan(lo * .985), wide / 2)
            li, rr = min(ri * math.tan(hi * .95), wide * .36), min(ri * math.tan(lo * .95), wide * .36)
            row = []
            for j in range(9):                                            # outer face, gently rounded, right to left
                v = -1 + j / 4
                y = v * (left if v > 0 else right)
                bulge = .055 * (left + right) * (1 - v * v)
                row.append(tuple(C + er * (math.sqrt(max(ro * ro - y * y, .01)) + bulge) + et * y + Vector((0, 0, zo - bulge * .5 * math.cos(f)))))
            for v in (1, .5, 0, -.5, -1):                                 # inner face
                y = v * (li if v > 0 else rr)
                row.append(tuple(C + er * ri + et * y + Vector((0, 0, zi - .5 * (1 - v * v)))))
            rows.append(row)
        g.grid(rows, None, "LL_Paint", True, wrap_j=True, flip=True, cell=lambda i, j: g.vary(white if j < 8 else "E9E6DE", .012))
        # the fingertip: a white frame round a skylight
        last = [Vector(v) for v in rows[-1]]
        mid = sum(last, Vector()) / len(last)
        out = (Vector(rows[-1][4]) - Vector(rows[-2][4])).normalized()
        inner = [mid + (v - mid) * .84 for v in last]
        g.add([*last, *inner], [(j, (j + 1) % 14, 14 + (j + 1) % 14, 14 + j) for j in range(14)], "E4E1D9")
        deep = [v - out * .5 for v in inner]
        g.add([*inner, *deep], [(j, (j + 1) % 14, 14 + (j + 1) % 14, 14 + j) for j in range(14)], "CFCBC2")
        c0 = sum(deep, Vector()) / 14
        g.add([*deep, c0], [(j, (j + 1) % 14, 14) for j in range(14)], "4E6E76", "LL_Glass")
        if not tall:                                                       # mullions in the west-facing windows
            for a, b in ((1, 13), (3, 11), (5, 10), (7, 9)):
                if b < 14:
                    g.beam(inner[a], inner[b], .16, .3, "E9E6DE", up=out, caps=False)
    # roof bowl round the rain oculus, the underside ring, and the thread of rainwater that falls through
    g.revolve([(4.4, 26.6), (4.6, 27.6), (6.0, 27.8), (9.5, 28.6)], tuple(C), "ECE9E1", sides=40)
    g.revolve([(4.4, 12.4), (4.4, 26.6)], tuple(C), "B9B6AE", sides=40)
    g.revolve([(4.4, 26.6), (4.4, 12.4)], tuple(C), "8E8C86", sides=40)
    g.revolve([(3.4, 12.0), (4.0, 11.9), (4.4, 12.2)], tuple(C), "D8D5CD", sides=40)
    for i in range(10):
        a = TAU * i / 10
        g.tube([(C.x + 1.3 * math.cos(a), C.y + 1.3 * math.sin(a), 26.5), (C.x + 1.1 * math.cos(a), C.y + 1.1 * math.sin(a), 14), (C.x + 1.2 * math.cos(a), C.y + 1.2 * math.sin(a), .3)], .07, "E6F3F5", "LL_Water", sides=4, caps=False)
    # ten leaning columns, and the white steel basket in the middle
    for i in range(10):
        a = TAU * (i + .3) / 10
        foot = C + Vector((11.8 * math.cos(a), 11.8 * math.sin(a), 0))
        head = C + Vector((15.6 * math.cos(a + .16), 15.6 * math.sin(a + .16), 15.4))
        g.beam(foot, head, 1.5, 1.0, "6E7F88", up=(math.cos(a), math.sin(a), 0), w2=1.1, h2=1.0)
    for i in range(18):
        for s in (-1, 1):
            a, b = TAU * i / 18, TAU * (i + 2.4 * s) / 18
            g.tube([C + Vector((5.0 * math.cos(a), 5.0 * math.sin(a), .1)), C + Vector((7.2 * math.cos(b), 7.2 * math.sin(b), 13.0))], .2, "F1EFE9", sides=6, caps=False)
    for z, r in ((3.2, 5.5), (6.6, 6.1), (10, 6.7)):
        g.tube([C + Vector((r * math.cos(TAU * j / 36), r * math.sin(TAU * j / 36), z)) for j in range(36)], .13, "F1EFE9", sides=5, closed=True)
    for deg in (165, 255):                                                 # stair towers with white landings
        a = math.radians(deg)
        o = C + Vector((19 * math.cos(a), 19 * math.sin(a), 0))
        for f in range(5):
            g.box((o.x, o.y, .6 + 3.1 * f), (6.2, 3.4, .35), "F1EFE9", rot=a, bottom=True)
            g.box((o.x, o.y, .6 + 3.1 * f + .35), (6.2, 3.4, .9), "DAD7CF", rot=a, top="C9C4B8")
        g.box((o.x, o.y, 0), (1.6, 1.6, 15.5), "9AA6AE", rot=a)
    # the glass entrance hall
    hall = k.poly(L, "w827855854")
    g.facade(hall, 0, 1, 5.4, ("6F9298", "7C9EA3"), bay=2.4, band=.3, depth=.2, band_color="E9E6DE", fin=.25, fin_w=.12, parapet=.45, roof=None)
    g.cap(k.offset(hall, -.2), lambda x, y: 5.5 + 3.4 * k.smoothstep(34, 8, math.hypot(x - C.x, y - C.y)), "8FADB1", "LL_Glass", step=4)
    # the lily pond
    for oid in ("w827855855", "w687668442", "w827855909"):
        o = k.poly(L, oid)
        g.band(o, -.55, .15, 0, .42, "BDB7AB", inner=True)
        g.cap(k.offset(o, -.5), .24, lambda p: (*tone("3F7F78", rng.uniform(.85, 1.1)), 1.0), "LL_Water", step=5)
        xs, ys = [p[0] for p in o], [p[1] for p in o]
        for _ in range(round(k.area(o) * .16)):
            x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            if k.inside((x, y), k.offset(o, -1.2)):
                r, a = rng.uniform(.28, .62), rng.uniform(0, TAU)
                pad = [(x + r * math.cos(a + t), y + r * math.sin(a + t), .27) for t in (.25, 1.2, 2.15, 3.1, 4.05, 5.0, 6.0)]
                g.add([(x, y, .27), *pad], [(0, i, i + 1) for i in range(1, 7)], lambda p, c=g.vary(rng.choice(("leaf", "sage", "leaf_light", "leaf_dark")), .1): (*c, 0.0), "LL_Leaf")
                if rng.random() < .09:
                    g.tuft((x, y, .28), (0, 0, 1), .3, rng.choice(("pink", "F6EBD3")), 7, droop=-.1)
    # white trellis shelters along the promenade
    for oid in ("w172471576", "w620580651", "w172471575"):
        o = k.poly(L, oid)
        g.band(o, -.35, 0, 3.0, 3.3, "F3F1EB", inner=True)
        d = max(((o[i - 1], o[i]) for i in range(len(o))), key=lambda e: math.dist(*e))
        u = Vector((d[1][0] - d[0][0], d[1][1] - d[0][1])).normalized()
        v = Vector((-u.y, u.x))
        c0 = Vector(k.centroid(o))
        for i in range(-60, 61):
            ts = k.cut(o, c0 + u * i * .8, v)
            if len(ts) >= 2:
                a, b = c0 + u * i * .8 + v * (ts[0] + .1), c0 + u * i * .8 + v * (ts[-1] - .1)
                g.beam((*a, 3.15), (*b, 3.15), .3, .1, "EFECE4", caps=False)
        for x, y in k.offset(k.ccw(k.resample(o, 6, True)), -.7):
            g.cyl((x, y, 0), .13, 3.0, "F3F1EB", sides=6, cap=False)
    parts = [i for i, p in k.MORE[L]["polys"].items() if p["kind"] == "part" and (i.startswith("w8278558") or i.startswith("w8278559"))]
    return Model(L, "ArtScience Museum", g, height=60.0, replaces=["w261191086", "w827855854", "w172471576", "w620580651", "w172471575", *parts],
                 about="A white museum shaped like an open lotus. Its ten fingers hold galleries lit from their tips, and the tallest is 60 m high.",
                 source="https://www.marinabaysands.com/content/dam/singapore/marinabaysands/master/main/home/company-information/media-centre/factsheets/amenities/artscience-museum.pdf",
                 outlines=[k.poly(L, i) for i in ("w261191086", "w827855855", "w687668442", "w827855909", "w827855854")], plan=(68, 64, (0, 0)),
                 shots=[("bay", (-250, 210, 12), (-4, -5, 27), 60, (290, 38)), ("north", (165, 160, 60), (-4, -6, 27), 50, (20, 40)), ("air", (-120, -110, 130), (-5, -5, 20), 45, (230, 50)), ("pond", (-46, 24, 2.2), (-2, -6, 24), 26, (280, 45))])
