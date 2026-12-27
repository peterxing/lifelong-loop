"""Everyday school life: books, bags, lunch, prizes, plants. Registered by kit_school.py."""
import math
import random

import kit_art as A
import kit_skin as S
import kit_util as K
import ll
from kit_fit import books_flat
from kit_school import WARM_WHITE
from kit_school_early import done, toy_bus, upright
from kit_school_furniture import OAK, WALNUT
from kit_school_work import BRASS
from kit_sets import case
from mathutils import Matrix, Vector, noise


def strap(points, width, thick, color, across=(1, 0, 0), mat="LL_Cloth", closed=False):
    """A flat band following a path: webbing, ribbon or leather. `across` is the direction of its width."""
    pts, wide = [Vector(q) for q in points], Vector(across).normalized()
    n, rings = len(pts), []
    for i, q in enumerate(pts):
        a, b = pts[i - 1] if i or closed else q, pts[(i + 1) % n] if i < n - 1 or closed else q
        up = (b - a).normalized().cross(wide).normalized()
        rings.append([q + wide * (sx * width / 2) + up * (sz * thick / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    vs = [v for r in rings for v in r]
    m = n if closed else n - 1
    fs = [(4 * i + k, 4 * i + (k + 1) % 4, 4 * ((i + 1) % n) + (k + 1) % 4, 4 * ((i + 1) % n) + k) for i in range(m) for k in range(4)]
    if not closed:
        fs += [(3, 2, 1, 0), tuple(4 * (n - 1) + k for k in range(4))]
    o = ll.mesh("strap", vs, fs, color, mat)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    return K.crisp(o, 40)


def tiny_star(r, color, at, rot=(90, 0, 0), thick=0.004, mat="LL_Gloss"):
    return K.place(K.plate("star", A.star(r), 0, thick, color, mat, r=0), at, rot)


# ---------------------------------------------------------------- books

@K.asset("school", "SM_Bookshelf", views=[(24, 0.14, 1.12), (0, 0.04, 1.9, (0, 0, 1.25)), (205, 0.15, 1.12)], ao_distance=0.25, extra={"back": "+Y"})
def bookshelf():
    """Five shelves in use: runs of books, a globe, a toy bus, a plant that has found its way down."""
    w, d, h, rng = 1.20, 0.34, 1.98, random.Random(17)
    parts, cells = case(w, h, d, 2, 5, OAK, ll.mix("teal", "white", 0.45), base=0.05, heights=[0.0, 0.385, 0.755, 1.125, 1.495])
    p = parts + [K.slab("back_board", (w - 0.008, 0.012, h - 0.01), (0, 0.006, 0.005), OAK, r=0)]
    full = lambda c, x0=0.012, x1=0.012, hh=(0.20, 0.31), gap=0.0: p.append(A.book_run(c[0] + x0, c[1] - x1, c[2], 0.27, rng, hh, (0.020, 0.046), gap=gap))
    full(cells[4][0], x1=0.20)
    p.append(K.place(books_flat((0, 0, 0), ("coral", "sea", "loop_cream", "sage"), turn=88, seed=3), (cells[4][0][1] - 0.115, -0.17, cells[4][0][2])))
    g = Vector(((cells[4][1][0] + cells[4][1][1]) / 2 + 0.13, -0.17, cells[4][1][2]))
    globe = ll.sphere("globe", 0.088, (0, 0, 0), "sea", "LL_Gloss", detail=3)
    ll.paint(globe, "leaf_light", where=lambda c, n: noise.noise(Vector(c) * 17 + Vector((3.1, 0.4, 7.7))) > 0.10)
    ll.paint(globe, "white", where=lambda c, n: abs(c.z) > 0.080)
    p += [K.place(globe, g + Vector((0, 0, 0.150)), (0, 23, 40)), K.lathe("globe_foot", [(0.062, 0), (0.062, 0.008), (0.016, 0.016), (0.010, 0.050), (0, 0.052)], tuple(g), WALNUT, sides=14)]
    p.append(ll.tube("meridian", [g + Vector((0.099 * math.sin(a), 0, 0.150 - 0.099 * math.cos(a))) for a in (math.radians(-8 + 21 * k) for k in range(10))], 0.0045, BRASS, "LL_Metal", sides=5))
    full(cells[4][1], x1=0.27, hh=(0.18, 0.28))
    full(cells[3][0], gap=0.10)
    full(cells[3][1], x0=0.15, hh=(0.17, 0.26))
    p.append(K.place(A.framed(0.17, 0.21, "hills", frame="loop_yellow", mount=0.018), (cells[3][1][0] + 0.095, -0.150, cells[3][1][2] + 0.108), (-9, 0, 6)))
    p.append(toy_bus((cells[2][0][0] + 0.150, -0.175, cells[2][0][2]), 62))
    full(cells[2][0], x0=0.285, hh=(0.19, 0.29))
    full(cells[2][1], hh=(0.21, 0.31))
    full(cells[1][0], hh=(0.22, 0.32))
    full(cells[1][1], x1=0.17, hh=(0.20, 0.30), gap=0.08)
    p.append(K.lathe("vase", [(0.030, 0), (0.052, 0.045), (0.046, 0.100), (0.022, 0.150), (0.028, 0.175), (0.022, 0.175), (0, 0.12)], (cells[1][1][1] - 0.085, -0.17, cells[1][1][2]), "coral", "LL_Gloss", sides=14))
    for c, tone, side in ((cells[0][0], "sage", 1), (cells[0][1], "loop_yellow", -1)):    # two boxes at the bottom
        x = (c[0] + c[1]) / 2 + side * 0.10
        p += [K.slab("box", (0.32, 0.27, 0.24), (x, -0.185, c[2]), tone, "LL_Cloth", r=0.014), K.decal("grip", K.rrect(x - 0.05, c[2] + 0.165, x + 0.05, c[2] + 0.190, 0.012, 2), (0, -0.3206, 0), K.dim(tone, 0.4))]
    full(cells[0][0], x1=0.345, hh=(0.24, 0.32))
    full(cells[0][1], x0=0.345, hh=(0.22, 0.30))
    p.append(A.pot_plant((0.40, -0.16, h), 0.34, "loop_cream", "trailing", 12))
    p.append(books_flat((-0.34, -0.17, h), ("navy", "loop_yellow", "coral"), turn=80, seed=8))
    return K.place(done("SM_Bookshelf", p, 0.90, 1.03), (0, d / 2 - 0.006, 0))


class Leaf(S.Skin):
    """The top of an open book: a page that climbs out of the spine and settles. Drawn as (x, y)."""

    def point(self, s, v):
        a = abs(s)
        return Vector((s, v, 0.0100 + 0.0150 * math.sin(math.pi / 2 * min(1, a / 0.045)) - 0.0085 * max(0.0, (a - 0.045) / 0.165) ** 1.6))


@K.asset("school", "SM_OpenBook", views=[(22, 0.70, 1.2), (30, 0.25, 1.2)], ao_distance=0.05, extra={"used_from": "-Y"})
def open_book():
    """Open at the good part: a bus on a coast road on the left, a paragraph of plain bars on the right."""
    k, W, D = Leaf(), 0.205, 0.145
    us = [s * x for s in (-1, 1) for x in (0.008, 0.018, 0.032, 0.050, 0.080, 0.115, 0.150, 0.180)]
    clip = lambda pts: [(max(-W + 0.012, min(-0.016, x)), y) for x, y in pts]
    sea = clip([(-W, -0.02), (0, -0.02), (0, 0.035), (-W, 0.035)])
    art = [(clip([(-W, -D + 0.012), (0, -D + 0.012), (0, D - 0.012), (-W, D - 0.012)]), ll.mix("sky", "white", 0.45)), (K.circle(0.020, 12, (-0.060, 0.090)), "loop_yellow"), (sea, "sea"), (clip([(-W, -D + 0.012), (0, -D + 0.012), (0, -0.045), (-0.05, -0.022), (-0.11, -0.030), (-W, -0.010)]), "leaf_light"), (clip([(-W, -0.105), (0, -0.085), (0, -0.058), (-W, -0.078)]), ll.mix("asphalt", "steel", 0.3))]
    art += [(K.rrect(-0.158, -0.078, -0.062, -0.022, 0.010, 2), "loop_green"), (K.rrect(-0.158, -0.056, -0.062, -0.050, 0), "loop_yellow")] + [(K.rrect(-0.151 + 0.023 * i, -0.044, -0.133 + 0.023 * i, -0.030, 0.002, 1), "sky") for i in range(4)] + [(K.circle(0.0085, 9, (x, -0.079)), "charcoal") for x in (-0.138, -0.082)]
    text = [(K.rrect(0.030, 0.098, 0.130, 0.112, 0.003, 1), "coral")]
    for r in range(10):
        text.append((K.rrect(0.030, 0.072 - 0.0185 * r, 0.186 - (0.055 if r in (4, 9) else 0.006 * (r % 3)), 0.0775 - 0.0185 * r, 0), ll.mix("steel", "navy", 0.25)))
    paper = ll.mix("white", "cream", 0.30)
    page = k.sheet("page", K.rrect(-W, -D, W, D, 0.004, 1), (), art + text, us, (), color=paper)
    K.clean(page)
    p = [page, k.edge("block", K.rrect(-W, -D, W, D, 0.004, 1), [(0, 0, 40), (0, 0.0065, 90)], K.dim(paper, 0.88), hole=False)]
    p += [K.slab("cover", (W + 0.008, 2 * D + 0.014, 0.0045), (s * (W + 0.008) / 2, 0, 0), "teal", r=0.0015) for s in (-1, 1)]
    p.append(strap([(0.004, D - 0.02, 0.0165), (0.006, 0.02, 0.0165), (0.012, -D + 0.01, 0.0200), (0.016, -D - 0.012, 0.0120), (0.020, -D - 0.045, 0.0016)], 0.008, 0.0010, "red"))
    return done("SM_OpenBook", p, 0.97, 1.02)


# ---------------------------------------------------------------- bags, bottle, lunch

def oval_ring(w, d, z, y=0.0, r=0.42, seg=3):
    return [(x, y + yy, z) for x, yy in K.rrect(-w / 2, -d / 2, w / 2, d / 2, min(w, d) * r, seg)]


@K.asset("school", "SM_Backpack_A", views=[(28, 0.25, 1.2), (205, 0.30, 1.2)], ao_distance=0.12)
def backpack_a():
    """A primary-school backpack: round shoulders, big pocket, a star on the zip, a bottle in the side."""
    c, deep = "coral", K.dim("coral", 0.72)
    p = [K.loft("body", [oval_ring(*q) for q in ((0.24, 0.130, 0.0), (0.285, 0.170, 0.022), (0.300, 0.185, 0.090), (0.300, 0.180, 0.240), (0.285, 0.165, 0.320), (0.240, 0.135, 0.375), (0.170, 0.090, 0.402), (0.080, 0.040, 0.410))], c, "LL_Cloth", angle=70)]
    p.append(K.loft("pocket", [oval_ring(*q) for q in ((0.18, 0.050, 0.030, -0.085), (0.220, 0.085, 0.048, -0.090), (0.228, 0.095, 0.110, -0.092), (0.220, 0.085, 0.175, -0.090), (0.180, 0.050, 0.205, -0.080))], ll.mix(c, "loop_yellow", 0.20), "LL_Cloth", angle=70))
    arch = [(0.151, 0.004, 0.10), (0.152, 0.004, 0.24), (0.140, 0.004, 0.330), (0.100, 0.004, 0.388), (0.0, 0.004, 0.414), (-0.100, 0.004, 0.388), (-0.140, 0.004, 0.330), (-0.152, 0.004, 0.24), (-0.151, 0.004, 0.10)]
    p.append(ll.tube("zip", arch, 0.0052, "loop_yellow", "LL_Gloss", sides=5))
    pz = oval_ring(0.2225, 0.0875, 0.170, -0.0902)[:8]      # the front half of the pocket's own outline, left to right
    p.append(ll.tube("zip", pz, 0.0042, "loop_yellow", "LL_Gloss", sides=5))
    p += [ll.tube("pull", [(0.072, -0.135, 0.168), (0.074, -0.141, 0.146)], 0.0022, "steel", "LL_Metal", sides=4), tiny_star(0.017, "loop_yellow", (0.075, -0.1405, 0.130), (90, 0, 0))]
    p.append(strap([(-0.034, 0.030, 0.396), (-0.030, 0.034, 0.440), (0.0, 0.036, 0.452), (0.030, 0.034, 0.440), (0.034, 0.030, 0.396)], 0.022, 0.005, deep, (0, 1, 0)))
    for s in (-1, 1):
        path = K.spline([(s * 0.060, 0.070, 0.370), (s * 0.070, 0.118, 0.345), (s * 0.082, 0.142, 0.250), (s * 0.095, 0.132, 0.140), (s * 0.110, 0.092, 0.050)], 3)
        p.append(strap(path, 0.046, 0.010, deep))
        p.append(K.slab("buckle", (0.034, 0.010, 0.020), (s * 0.097, 0.134, 0.118), "charcoal", "LL_Gloss", r=0.003, rot=(14, 0, 0)))
    p.append(K.slab("reflector", (0.150, 0.0025, 0.014), (0, -0.1385, 0.082), ll.mix("sun", "white", 0.3), "LL_Gloss", r=0))
    x = -0.172                                             # side pocket and bottle
    p += [K.lathe("net", [(0.030, 0.0), (0.040, 0.012), (0.042, 0.105), (0.036, 0.108), (0, 0.060)], (x, 0.0, 0.018), deep, "LL_Cloth", sides=10), K.lathe("bottle", [(0.030, 0.0), (0.030, 0.120), (0.022, 0.140), (0.022, 0.150), (0.025, 0.152), (0.025, 0.180), (0.010, 0.186), (0, 0.187)], (x, 0.0, 0.045), "sea", "LL_Gloss", sides=10, colors=["sea", "sea", "loop_cream", "loop_cream", "loop_cream", "loop_cream", "loop_cream"])]
    return done("SM_Backpack_A", p, 0.88, 1.05)


@K.asset("school", "SM_Backpack_B", views=[(28, 0.25, 1.2), (205, 0.30, 1.2)], ao_distance=0.12)
def backpack_b():
    """An older student's roll-top: canvas, a tan base, two straps, room for a laptop and a jacket."""
    c, tan = ll.mix("navy", "teal", 0.38), ll.mix("timber_dark", "terracotta", 0.30)
    p = [K.loft("body", [oval_ring(*q, 0.0, 0.26, 3) for q in ((0.285, 0.145, 0.105), (0.292, 0.150, 0.200), (0.290, 0.145, 0.330), (0.285, 0.110, 0.400), (0.290, 0.055, 0.435))], c, "LL_Cloth", angle=60), K.loft("base", [oval_ring(*q, 0.0, 0.26, 3) for q in ((0.255, 0.115, 0.0), (0.285, 0.142, 0.014), (0.292, 0.152, 0.060), (0.290, 0.150, 0.110))], tan, "LL_Cloth", angle=60)]
    roll = K.lathe("roll", [(0, -0.147), (0.020, -0.147), (0.026, -0.140), (0.026, 0.140), (0.020, 0.147), (0, 0.147)], color=ll.mix(c, "white", 0.08), mat="LL_Cloth", sides=10, angle=60)
    p.append(K.place(K.place(roll, (0, 0, 0), (0, 90, 0), (1, 1, 1)), (0, 0.0, 0.440)))
    p.append(K.slab("pocket", (0.200, 0.040, 0.135), (0, -0.082, 0.120), ll.mix(c, "white", 0.06), "LL_Cloth", r=0.016, seg=2))
    p.append(K.slab("flap", (0.206, 0.046, 0.046), (0, -0.083, 0.222), tan, "LL_Cloth", r=0.014))
    p.append(K.lathe("snap", [(0.008, 0), (0.007, 0.003), (0, 0.004)], (0, -0.106, 0.238), BRASS, "LL_Metal", sides=8, rot=(90, 0, 0)))
    for s in (-1, 1):
        x = s * 0.080
        p.append(strap([(x, 0.026, 0.452), (x, 0.004, 0.472), (x, -0.026, 0.460), (x, -0.050, 0.425), (x, -0.066, 0.392), (x, -0.077, 0.355), (x, -0.081, 0.320), (x, -0.082, 0.262)], 0.024, 0.005, tan))
        p.append(K.pipe("buckle", [(x - 0.017, -0.084, 0.318), (x + 0.017, -0.084, 0.318), (x + 0.017, -0.085, 0.290), (x - 0.017, -0.085, 0.290)], 0.0028, BRASS, "LL_Metal", 4, closed=True))
        path = K.spline([(s * 0.055, 0.045, 0.400), (s * 0.064, 0.098, 0.370), (s * 0.078, 0.122, 0.260), (s * 0.092, 0.112, 0.140), (s * 0.110, 0.075, 0.050)], 3)
        p.append(strap(path, 0.050, 0.010, ll.mix(c, "charcoal", 0.35)))
    p.append(strap([(-0.036, 0.040, 0.412), (-0.030, 0.052, 0.462), (0.0, 0.055, 0.474), (0.030, 0.052, 0.462), (0.036, 0.040, 0.412)], 0.020, 0.005, tan, (0, 1, 0)))
    p += [K.slab("patch", (0.052, 0.003, 0.052), (0.046, -0.1025, 0.146), "loop_cream", "LL_Cloth", r=0.001), K.decal("loop", K.circle(0.018, 16, (0.046, 0.172)), (0, -0.1062, 0), "loop_green", holes=[K.circle(0.012, 16, (0.046, 0.172))])]
    return done("SM_Backpack_B", p, 0.90, 1.05)


@K.asset("school", "SM_WaterBottle", views=[(28, 0.25, 1.25)], ao_distance=0.08)
def water_bottle():
    """Refilled twice a day, dropped once a week."""
    c = ll.mix("sea", "teal", 0.35)
    p = [K.lathe("bottle", [(0, 0.002), (0.030, 0.0), (0.0345, 0.005), (0.0350, 0.060), (0.0350, 0.068), (0.0350, 0.150), (0.0335, 0.166), (0.0240, 0.182), (0.0235, 0.188), (0, 0.188)], color=c, mat="LL_Gloss", sides=22, angle=50, colors=["loop_cream", "loop_cream", "loop_cream", "loop_yellow", c, c, c, "steel", "steel"])]
    p.append(K.lathe("cap", [(0.0265, 0.0), (0.0272, 0.003), (0.0272, 0.026), (0.0240, 0.031), (0, 0.031)], (0, 0, 0.187), "charcoal", "LL_Gloss", sides=18))
    p.append(strap([(-0.027, 0, 0.206), (-0.033, 0, 0.222), (-0.030, 0, 0.243), (-0.012, 0, 0.253), (0.012, 0, 0.253), (0.030, 0, 0.243), (0.033, 0, 0.222), (0.027, 0, 0.206)], 0.012, 0.004, "coral", (0, 1, 0), "LL_Gloss"))
    s = K.plate("sticker", A.star(0.019), 0, 0.0016, "loop_yellow", "LL_Gloss", r=0)
    K.place(s, (0, 0, 0.112), (90, 0, 0))
    for v in s.data.vertices:                              # wrap it round the bottle
        a = v.co.x / 0.035
        r = 0.0350 - v.co.y
        v.co.x, v.co.y = r * math.sin(a), -r * math.cos(a)
    s.data.update()
    return done("SM_WaterBottle", p + [s], 0.92, 1.04)


@K.asset("school", "SM_Lunchbox", views=[(24, 0.65, 1.2), (160, 0.45, 1.2)], ao_distance=0.05, extra={"used_from": "-Y"})
def lunchbox():
    """Packed by somebody who loves you: rice, egg, broccoli, carrot flowers, grapes."""
    w, d, h, c = 0.210, 0.140, 0.052, "teal"
    p = [K.plate("box", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.026, 4), 0.0, h, c, "LL_Gloss", r=0.004, holes=[K.rrect(-w / 2 + 0.006, -d / 2 + 0.006, w / 2 - 0.006, d / 2 - 0.006, 0.021, 4)]), K.decal("floor", K.rrect(-w / 2 + 0.004, -d / 2 + 0.004, w / 2 - 0.004, d / 2 - 0.004, 0.02, 3), (0, 0, 0.008), ll.mix(c, "white", 0.3), (0, 0, 0), "LL_Gloss")]
    p += [K.slab("wall", (0.004, d - 0.012, 0.036), (0.020, 0, 0.008), "loop_cream", "LL_Gloss", r=0), K.slab("wall", (0.080, 0.004, 0.036), (0.061, 0.004, 0.008), "loop_cream", "LL_Gloss", r=0)]
    rng = random.Random(2)
    rice = K.stack("rice", K.rrect(-w / 2 + 0.008, -d / 2 + 0.008, 0.017, d / 2 - 0.008, 0.018, 3), [(0, 0.010), (0.0, 0.030), (0.008, 0.041), (0.026, 0.045)], "white", "LL_Cloth", angle=70)
    p.append(K.clean(rice))
    for k in range(7):
        x, y = rng.uniform(-0.082, -0.002), rng.uniform(-0.050, 0.050)
        p.append(K.decal("sesame", K.circle(0.0022, 5, (x, y), 0.0013, k), (0, 0, 0.0456), "charcoal", (0, 0, 0)))
    for x, y, t in ((-0.062, 0.022, 20), (-0.022, 0.030, -30)):    # egg halves
        o = K.lathe("egg", [(0.016, 0.0), (0.0185, 0.006), (0.0175, 0.011), (0.0095, 0.0115), (0.0080, 0.0135), (0, 0.0145)], color="white", mat="LL_Gloss", sides=14, colors=["white", "white", "white", "sun", "sun"])
        p.append(K.clean(K.place(o, (x, y, 0.040), (0, 0, t), (0.88, 1.15, 1))))
    p.append(K.place(K.plate("leaf", A.leaf(0.050, 0.030), 0, 0.0015, "leaf", "LL_Cloth", r=0), (-0.055, -0.052, 0.0455), (0, 0, 24)))
    for k, (x, y, r) in enumerate(((0.040, -0.046, 0.0135), (0.062, -0.040, 0.0150), (0.083, -0.048, 0.0130), (0.050, -0.022, 0.0140), (0.076, -0.018, 0.0145))):
        tree = [ll.sphere("floret", r, (0, 0, 0.030), K.vary("leaf_dark" if k % 2 else "leaf", 0.08, rng), "LL_Cloth", (1, 1, 0.75), 1), ll.sphere("floret", r * 0.65, (r * 0.6, r * 0.3, 0.034), "leaf", "LL_Cloth", detail=1), ll.cylinder("stem", r * 0.42, 0.018, (0, 0, 0.010), "leaf_light", "LL_Cloth", sides=6)]
        p.append(K.place(ll.join("broccoli", tree), (x, y, 0), (0, 0, k * 70)))
    petal = [(0.0125 * (1 + 0.24 * math.cos(5 * a)) * math.cos(a), 0.0125 * (1 + 0.24 * math.cos(5 * a)) * math.sin(a)) for a in (k * math.tau / 20 for k in range(20))]
    for x, y, z, t in ((0.036, 0.022, 0.030, 12), (0.056, 0.026, 0.033, -14), (0.040, 0.046, 0.034, 8)):
        p += [K.place(K.plate("carrot", petal, 0, 0.005, "orange", "LL_Gloss", r=0), (x, y, z), (t, -t * 0.7, t * 5))]
    for x, y, z, c2 in ((0.078, 0.020, 0.026, "plum"), (0.088, 0.036, 0.026, "plum"), (0.072, 0.040, 0.027, "sage"), (0.085, 0.052, 0.026, "plum"), (0.066, 0.056, 0.025, "sage"), (0.079, 0.036, 0.038, "plum")):
        p.append(ll.sphere("grape", 0.0095, (x, y, z), c2, "LL_Gloss", detail=1))
    lid = [K.plate("lid", K.rrect(-w / 2 - 0.002, -d / 2 - 0.002, w / 2 + 0.002, d / 2 + 0.002, 0.028, 4), 0, 0.012, "loop_yellow", "LL_Gloss", r=0.004), K.decal("lid_in", K.rrect(-w / 2 + 0.010, -d / 2 + 0.010, w / 2 - 0.010, d / 2 - 0.010, 0.02, 3), (0, 0, -0.0004), K.dim("loop_yellow", 0.85), (180, 0, 0)), tiny_star(0.026, "loop_cream", (0.0, 0.0, 0.0122), (0, 0, 0), 0.0012)]
    p.append(K.place(ll.join("lid", lid), (0.014, 0.133, 0.075), (118, 0, -5)))
    fork = [K.slab("shaft", (0.008, 0.095, 0.0025), (0, 0.005, 0), "steel", "LL_Metal", r=0.0008), K.lathe("bowl", [(0, 0.0), (0.011, 0.002), (0.0135, 0.0045), (0.010, 0.0035), (0, 0.0018)], (0, 0.064, -0.0005), "steel", "LL_Metal", sides=10)]
    K.place(fork[1], (0, 0.0, 0), (0, 0, 0))
    p.append(K.place(ll.join("spoon", fork), (0.135, -0.010, 0.0005), (0, 0, 8)))
    return done("SM_Lunchbox", p, 0.93, 1.03)


# ---------------------------------------------------------------- prizes

@K.asset("school", "SM_Trophy", views=[(26, 0.20, 1.2)], ao_distance=0.08)
def trophy():
    """For most improved, which is the best one."""
    gold = ll.mix("loop_yellow", "orange", 0.22)
    p = [K.slab("base", (0.125, 0.105, 0.052), (0, 0, 0), WALNUT, r=0.006), K.slab("base_step", (0.098, 0.080, 0.016), (0, 0, 0.052), WALNUT, r=0.004), K.slab("plate", (0.070, 0.003, 0.026), (0, -0.0535, 0.013), BRASS, "LL_Metal", r=0.0008)]
    p.append(K.lathe("cup", [(0.034, 0.0), (0.034, 0.006), (0.016, 0.016), (0.009, 0.034), (0.015, 0.046), (0.009, 0.056), (0.012, 0.068), (0.040, 0.088), (0.058, 0.125), (0.064, 0.175), (0.069, 0.196), (0.066, 0.199), (0.060, 0.190), (0.052, 0.130), (0, 0.100)], (0, 0, 0.068), gold, "LL_Metal", sides=22, angle=50))
    for s in (-1, 1):
        p.append(ll.tube("handle", K.spline([(s * 0.062, 0, 0.246), (s * 0.090, 0, 0.255), (s * 0.106, 0, 0.225), (s * 0.090, 0, 0.180), (s * 0.044, 0, 0.158)], 3), 0.0052, gold, "LL_Metal", sides=6))
    p.append(tiny_star(0.024, "loop_cream", (0, -0.0585, 0.208), (82, 0, 0), 0.004, "LL_Metal"))
    ribbon = ll.mix("loop_green", "teal", 0.3)
    p += [strap([(s * 0.004, -0.013, 0.100), (s * 0.016, -0.030, 0.092), (s * 0.024, -0.045, 0.066), (s * 0.030, -0.057, 0.040)], 0.010, 0.0014, ribbon, (1, 0.2 * s, 0)) for s in (-1, 1)] + [ll.tube("knot", [(-0.013, -0.012, 0.101), (0.013, -0.012, 0.101)], 0.0055, ribbon, "LL_Cloth", sides=6)]
    return done("SM_Trophy", p, 0.92, 1.05)


@K.asset("school", "SM_GradCap", views=[(24, 0.35, 1.2), (200, 0.30, 1.2)], ao_distance=0.08, extra={"head_z": 0.0, "note": "sits on a head about 0.17 m wide; the origin is at the rim"})
def grad_cap():
    """A mortarboard, corner forwards, tassel on the left."""
    black, gold = ll.mix("charcoal", "navy", 0.25), "loop_yellow"
    p = [K.lathe("cap", [(0.089, 0.0), (0.094, 0.004), (0.092, 0.045), (0.084, 0.072), (0, 0.074)], color=black, mat="LL_Cloth", sides=22, angle=55), K.double(K.lathe("inner", [(0.080, 0.060), (0.088, 0.001)], color=K.dim(black, 0.6), mat="LL_Cloth", sides=22))]
    K.place(p[0], (0, 0, 0), (0, 0, 0), (1.0, 1.10, 1))
    K.place(p[1], (0, 0, 0), (0, 0, 0), (1.0, 1.10, 1))
    p.append(K.slab("board", (0.245, 0.245, 0.008), (0, 0, 0.072), black, "LL_Cloth", r=0.003, rot=(0, 0, 45)))
    p.append(K.lathe("button", [(0.009, 0), (0.007, 0.005), (0, 0.006)], (0, 0, 0.080), gold, "LL_Cloth", sides=9))
    e = Vector((0.150, -0.022, 0.081))
    p.append(ll.tube("cord", [(0, 0, 0.0835), tuple(e * 0.55 + Vector((0, -0.012, 0.037))), tuple(e + Vector((0, 0, 0.002))), (0.158, -0.024, 0.066), (0.158, -0.024, 0.022)], 0.0026, gold, "LL_Cloth", sides=5))
    p.append(K.lathe("tassel", [(0.010, -0.075), (0.0085, -0.040), (0.0045, -0.012), (0.0070, -0.006), (0.0055, 0.004), (0, 0.006)], (0.158, -0.024, 0.022), gold, "LL_Cloth", sides=9, colors=[gold, gold, K.dim(gold, 0.75), gold, gold]))
    return done("SM_GradCap", p, 0.95, 1.05)


@K.asset("school", "SM_Scroll", views=[(26, 0.40, 1.2)], ao_distance=0.05)
def scroll():
    """A rolled certificate tied with coral ribbon and sealed. Lies along X."""
    r, L, paper = 0.021, 0.31, ll.mix("cream", "white", 0.35)
    p = []
    turns, n = 2.6, 40                                     # the paper really is rolled: a spiral, pulled along X
    spiral = [((r - 0.0052 * k / n * turns / 2.6 - 0.0002) * math.cos(-math.tau * turns * k / n + 1.0), (r - 0.0052 * k / n * turns / 2.6 - 0.0002) * math.sin(-math.tau * turns * k / n + 1.0)) for k in range(n + 1)]
    outer = [q for q in spiral[:18]]
    vs = [(x, y, r + z) for x in (-L / 2, L / 2) for y, z in outer]
    m = len(outer)
    sheet = ll.mesh("sheet", vs, [(k, k + 1, m + k + 1, m + k) for k in range(m - 1)], paper, "LL_Cloth", smooth=True)
    p.append(sheet)
    for s in (-1, 1):                                      # the coil you see at each end
        a = [(s * L / 2, y, r + z) for y, z in spiral]
        b = [(s * (L / 2 - 0.012), y * 0.93, r + z * 0.93) for y, z in spiral]
        p.append(ll.mesh("coil", a + b, [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)], K.dim(paper, 0.86), "LL_Cloth", smooth=True))
        p.append(K.place(K.decal("dark", K.circle(r * 0.93, 14), (0, 0, 0), K.dim(paper, 0.55), (0, 0, 0), "LL_Cloth"), (s * (L / 2 - 0.013), 0, r), (0, 90 * s, 0)))
    c = "coral"
    p.append(K.place(K.lathe("ribbon", [(r + 0.0004, -0.008), (r + 0.0012, -0.007), (r + 0.0012, 0.007), (r + 0.0004, 0.008)], color=c, mat="LL_Cloth", sides=20), (0, 0, r), (0, 90, 0)))
    for s in (-1, 1):
        p.append(strap([(0, -0.006, 2 * r + 0.002), (s * 0.014, -0.012, 2 * r + 0.012), (s * 0.030, -0.014, 2 * r + 0.010), (s * 0.030, -0.014, 2 * r + 0.003), (s * 0.012, -0.010, 2 * r + 0.0015)], 0.011, 0.0010, c, (0, 1, 0)))
        p.append(strap([(s * 0.002, -0.010, 2 * r + 0.002), (s * 0.010, -0.024, 2 * r - 0.005), (s * 0.018, -0.032, 0.020), (s * 0.026, -0.040, 0.002)], 0.010, 0.0010, c, (1, 0.3 * s, 0)))
    p.append(K.lathe("seal", [(0.0135, 0.0), (0.0125, 0.003), (0.0085, 0.0025), (0, 0.0025)], (0, -0.006, 2 * r + 0.0015), "red", "LL_Gloss", sides=12))
    return done("SM_Scroll", p, 0.94, 1.03)


# ---------------------------------------------------------------- banner, plants

@K.asset("school", "SM_Banner_Stand", views=[(24, 0.12, 1.12), (205, 0.15, 1.12)], ao_distance=0.12, extra={"sign": {"object": "face", "centre": [0.0, -0.022, 1.09], "size": [0.84, 1.94], "faces": ["-y"], "note": "UVs 0 to 1"}})
def banner_stand():
    """A roll-up banner. The blank `face` is a separate object with UVs 0 to 1 for the game to print on."""
    alu = ll.mix("steel", "white", 0.45)
    p = [K.profile_x("cassette", [(-0.060, 0.022), (-0.062, 0.070), (-0.030, 0.104), (0.030, 0.104), (0.062, 0.070), (0.060, 0.022)], -0.44, 0.44, alu, "LL_Metal", r=0.004)]
    p += [K.profile_x("end", [(-0.064, 0.018), (-0.066, 0.071), (-0.032, 0.108), (0.032, 0.108), (0.066, 0.071), (0.064, 0.018)], *sorted((s * 0.440, s * 0.455)), "charcoal", "LL_Gloss", r=0.003) for s in (-1, 1)]
    p += [K.slab("foot", (0.052, 0.34, 0.018), (s * 0.27, 0.0, 0), "charcoal", "LL_Gloss", r=0.006) for s in (-1, 1)] + [ll.tube("pole", [(0, 0.020, 0.10), (0, 0.012, 2.05)], 0.0095, alu, "LL_Metal", sides=8), K.slab("rail", (0.87, 0.026, 0.030), (0, -0.018, 2.050), alu, "LL_Metal", r=0.007), K.slab("hook", (0.030, 0.045, 0.022), (0, 0.002, 2.046), "charcoal", "LL_Gloss", r=0.004)]
    p.append(K.place(K.decal("back", K.rrect(-0.42, 0.105, 0.42, 2.055, 0), (0, 0, 0), ll.mix("loop_cream", "warm_grey", 0.25), (90, 0, 180), "LL_Paint"), (0, -0.0195, 0)))
    face = K.screen("face", 0.84, 1.95, (0, -0.022, 1.080), color="loop_cream", mat="LL_Cloth")
    return [done("SM_Banner_Stand", p, 0.94, 1.03), face]


def pot(r, h, color, band=None, saucer=True):
    p = [K.lathe("pot", [(r * 0.70, 0.012), (r * 0.76, 0.016), (r * 0.93, h * 0.55), (r * 0.97, h * 0.70), (r, h * 0.86), (r * 1.07, h * 0.87), (r * 1.07, h), (r * 0.94, h), (r * 0.92, h * 0.90), (0, h * 0.90)], color=color, sides=22, angle=45, colors=[color, color, band or color, color, color, color, color, color, "bark_dark"])]
    if saucer:
        p.append(K.lathe("saucer", [(r * 0.86, 0), (r * 1.00, 0.016), (r * 0.95, 0.018), (r * 0.80, 0.008), (0, 0.008)], color=K.dim(color, 0.85), sides=20))
    return p


@K.asset("school", "SM_PlantPot_A", views=[(28, 0.25, 1.15), (0, 0.9, 1.15)], ao_distance=0.25)
def plant_a():
    """A fiddle-leaf fig that has outlasted three principals."""
    rng, size, ph = random.Random(6), 1.22, 0.30
    p, vs, fs, cols, sway = pot(0.175, ph, "terracotta"), [], [], [], []
    for s in range(3):
        a0 = s * 2.1 + 0.4
        out = Vector((math.cos(a0), math.sin(a0), 0))
        a, c = out * 0.030 + Vector((0, 0, ph * 0.88)), out * 0.15 + Vector((0, 0, size * (0.72, 0.90, 0.80)[s]))
        b = a.lerp(c, 0.5) + out * 0.035
        path = K.spline([a, b, c], 5)
        joints = path[::2] + [path[-1]] if len(path) % 2 == 0 else path[::2]
        p.append(ll.tube("stem", joints, [0.0125 - 0.0070 * i / (len(joints) - 1) for i in range(len(joints))], ll.mix("bark", "leaf_dark", 0.25), sides=6, caps=False))
        for i in range(10):
            t = 0.22 + 0.78 * i / 9
            q = Vector(path[min(len(path) - 1, round(t * (len(path) - 1)))])
            L = rng.uniform(0.20, 0.26) * (1.18 - 0.42 * t)
            K.blade(vs, fs, cols, sway, q, i * 2.4 + s * 1.3, L, L * 0.62, math.radians(8 + 58 * t ** 1.5 + rng.uniform(-8, 8)), math.radians(rng.uniform(42, 66)), ("leaf_dark", ll.mix("leaf", "leaf_light", 0.15 + 0.65 * t)), segs=3, fold=0.18, wide_at=0.58)
    p.append(K.leaf_object("leaves", vs, fs, cols, [q * 0.35 for q in sway], soften=0.30))
    return done("SM_PlantPot_A", p, 0.90, 1.04)


@K.asset("school", "SM_PlantPot_B", views=[(28, 0.25, 1.15), (0, 0.9, 1.15)], ao_distance=0.2)
def plant_b():
    """Snake plants in a glazed pot on a timber stand: impossible to kill, though classes have tried."""
    rng, ph, lift = random.Random(9), 0.235, 0.20
    p = [K.place(o, (0, 0, lift)) for o in pot(0.150, ph, "loop_cream", "loop_yellow", saucer=False)]
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p.append(ll.tube("leg", [(0.155 * math.cos(a), 0.155 * math.sin(a), lift + 0.115), (0.168 * math.cos(a), 0.168 * math.sin(a), 0.0)], [0.013, 0.010], OAK, sides=7))
    p += [K.slab("cross", (0.325, 0.022, 0.026), (0, 0, lift - 0.022), OAK, r=0.005, rot=(0, 0, t)) for t in (45, 135)]
    vs, fs, cols, sway = [], [], [], []
    for i in range(17):
        a, q = i * 2.4, math.sqrt(i / 17)
        at = Vector((math.cos(a) * 0.105 * q, math.sin(a) * 0.105 * q, lift + ph * 0.88))
        K.blade(vs, fs, cols, sway, at, a, rng.uniform(0.36, 0.58) * (1.10 - 0.42 * q), 0.052, math.radians(88 - 17 * q + rng.uniform(-3, 3)), math.radians(rng.uniform(2, 12)), ("leaf_dark", ll.mix("leaf", "leaf_yellow", rng.uniform(0.25, 0.55))), segs=3, fold=0.35, wide_at=0.42, tip=0.04)
    p.append(K.leaf_object("leaves", vs, fs, cols, [q * 0.15 for q in sway], soften=0.25))
    return done("SM_PlantPot_B", p, 0.90, 1.04)
