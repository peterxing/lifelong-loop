"""Preschool and play props: tiny chairs, a reading corner, blocks, a tricycle, balloons. Registered by kit_school.py."""
import math
import random

import kit_art as A
import kit_util as K
import ll
from kit_fit import pillow, quads
from kit_sets import case
from mathutils import Matrix, Vector

PAPER = ll.mix("white", "cream", 0.35)
WOOD = ll.mix("timber", "cream", 0.18)


def done(name, parts, low=0.90, high=1.04, z0=0.0, z1=None):
    """Join and give the house shading: a touch darker at the foot, lighter on top."""
    return K.grade(ll.join(name, parts), low, high, z0, z1)


def upright(name, outline, thick, color, at=(0, 0, 0), rot=(0, 0, 0), mat="LL_Paint", r=0.005, holes=(), seg=1):
    """A board standing on edge: outline in (x, z), front face at y = -thick, back at y = 0."""
    o = K.plate(name, outline, 0, thick, color, mat, r=r, holes=holes, rot=(90, 0, 0), seg=seg)
    return K.place(o, at, rot)


def tiny_chair(color, at=(0, 0, 0), turn=0.0):
    """A chair for a four-year-old: seat at 28 cm, a hole to carry it by. Faces -Y."""
    p = [K.stack("seat", K.rrect(-0.150, -0.140, 0.150, 0.140, 0.045, 2), [(0.006, 0.0), (0.0, 0.006), (0.0, 0.015), (0.010, 0.023), (0.050, 0.019)], color, "LL_Gloss", (0, 0, 0.262), angle=60)]
    p.append(upright("back", K.rrect(-0.150, 0.0, 0.150, 0.165, (0.03, 0.03, 0.07, 0.07), 3), 0.014, color, (0, 0.152, 0.375), (-9, 0, 0), "LL_Gloss", holes=[K.rrect(-0.045, 0.100, 0.045, 0.130, 0.014, 2)]))
    for s in (-1, 1):
        p.append(ll.tube("leg", [(s * 0.118, -0.108, 0.266), (s * 0.145, -0.145, 0.0)], [0.0135, 0.0105], WOOD, sides=6))
        p.append(ll.tube("leg", [(s * 0.122, 0.166, 0.440), (s * 0.120, 0.128, 0.262), (s * 0.145, 0.165, 0.0)], [0.0105, 0.0135, 0.0105], WOOD, sides=6))
    p.append(ll.tube("rung", [(-0.130, 0.140, 0.13), (0.130, 0.140, 0.13)], 0.007, WOOD, sides=5, caps=False))
    return K.place(ll.join("chair", p), at, (0, 0, turn))


# ---------------------------------------------------------------- preschool

@K.asset("school", "SM_ChildTable", views=[(30, 0.55, 1.15), (0, 0.25, 1.15)], ao_distance=0.3, extra={"seat_z": 0.28, "top_z": 0.50})
def child_table():
    """Round, low, four tiny chairs, and a drawing somebody has just abandoned."""
    top = ll.mix("cream", "white", 0.45)
    p = [K.lathe("top", [(0.0, 0.0), (0.515, 0.0), (0.545, 0.006), (0.550, 0.014), (0.546, 0.024), (0.535, 0.028), (0.0, 0.028)], (0, 0, 0.472), top, "LL_Gloss", sides=32, colors=[WOOD, WOOD, "teal", "teal", "teal", top])]
    p.append(K.lathe("apron", [(0.40, 0.0), (0.40, 0.055)], (0, 0, 0.418), WOOD, sides=20))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        c, s = math.cos(a), math.sin(a)
        p.append(ll.tube("leg", [(c * 0.38, s * 0.38, 0.474), (c * 0.44, s * 0.44, 0.0)], [0.026, 0.018], WOOD, sides=8))
    for k, c in enumerate(("coral", "loop_yellow", "sea", "sage")):
        a = math.radians(90 * k + (0, 8, -5, 12)[k])
        r = (0.62, 0.60, 0.66, 0.60)[k]
        p.append(tiny_chair(c, (math.sin(a) * r * -1, math.cos(a) * r, 0), math.degrees(a) + (0, -6, 9, 4)[k]))
    z = 0.5006
    for kind, x, y, t in (("bus", 0.02, 0.24, 186), ("rainbow", -0.20, -0.14, 100), ("cat", 0.22, -0.16, -20)):
        p.append(K.place(K.place(A.child_art(kind, tape=False), (0, 0, 0), (-90, 0, 0)), (x, y, z), (0, 0, t)))
    p.append(K.lathe("pot", [(0.038, 0), (0.044, 0.060), (0.038, 0.060), (0, 0.018)], (0.02, 0.02, z), "teal", "LL_Gloss", sides=10))
    for k, c in enumerate(("coral", "sun", "sea", "leaf_light", "magenta", "orange")):
        a = k * math.tau / 6
        p.append(ll.tube("crayon", [(0.02 + 0.010 * math.cos(a), 0.02 + 0.010 * math.sin(a), z + 0.02), (0.02 + 0.034 * math.cos(a), 0.02 + 0.034 * math.sin(a), z + 0.088), (0.02 + 0.038 * math.cos(a), 0.02 + 0.038 * math.sin(a), z + 0.100)], [0.0065, 0.0065, 0.002], c, sides=5))
    for x, y, t, c in ((0.18, 0.08, 40, "red"), (-0.10, 0.10, -70, "sea"), (0.10, -0.30, 15, "leaf")):
        d = Vector((math.cos(math.radians(t)), math.sin(math.radians(t)), 0)) * 0.045
        p.append(ll.tube("crayon", [Vector((x, y, z + 0.0055)) - d, Vector((x, y, z + 0.0055)) + d, Vector((x, y, z + 0.0055)) + d * 1.25], [0.0055, 0.0055, 0.0015], c, sides=5))
    return done("SM_ChildTable", p)


def picture_book(kind, color, w=0.20, h=0.24):
    """A picture book seen face-on: back at y = 0, standing at z = 0."""
    p = [upright("cover", K.rrect(-w / 2, 0, w / 2, h, 0.006, 1), 0.016, color, r=0)]
    ll.paint(p[0], PAPER, where=lambda c, n: n.x > 0.9 or n.z > 0.9)
    pic = A.child_art(kind, w * 0.82, h * 0.62, tape=False, paper=ll.mix(color, "white", 0.62))
    p.append(K.place(pic, (0, -0.0165, h * 0.42)))
    p.append(K.decal("title", K.rrect(-w * 0.32, h * 0.82, w * 0.32, h * 0.90, h * 0.03, 2), (0, -0.0170, 0), ll.mix(color, "white", 0.75)))
    return ll.join("picture_book", p)


def otter(at, turn=0.0):
    """A plush smooth-coated otter, the unofficial mascot of every canal in Singapore."""
    fur, pale, dark = ll.mix("bark", "timber", 0.35), ll.mix("cream", "timber", 0.15), "bark_dark"
    p = [K.lathe("body", [(0.0, 0.0), (0.085, 0.006), (0.118, 0.045), (0.122, 0.095), (0.098, 0.165), (0.068, 0.215), (0.0, 0.225)], color=fur, mat="LL_Cloth", sides=12, angle=80)]
    ll.paint(p[0], pale, where=lambda c, n: c.y < -0.055 and 0.02 < c.z < 0.19)
    head = K.lathe("head", [(0.0, -0.072), (0.055, -0.062), (0.082, -0.020), (0.080, 0.022), (0.050, 0.060), (0.0, 0.070)], color=fur, mat="LL_Cloth", sides=12, angle=80)
    p.append(K.place(head, (0, -0.012, 0.268), (10, 0, 0), (1.08, 1.0, 0.92)))
    p.append(ll.sphere("muzzle", 0.042, (0, -0.080, 0.250), pale, "LL_Cloth", (1.25, 0.8, 0.8), 1))
    p.append(ll.sphere("nose", 0.014, (0, -0.114, 0.262), dark, "LL_Gloss", (1.3, 0.8, 0.8), 1))
    for s in (-1, 1):
        p += [ll.sphere("ear", 0.018, (s * 0.074, 0.004, 0.318), fur, "LL_Cloth", (1, 0.6, 1), 1), ll.sphere("eye", 0.0095, (s * 0.038, -0.083, 0.287), "22242A", "LL_Gloss", (1, 0.6, 1), 1),
              ll.tube("arm", [(s * 0.088, -0.020, 0.185), (s * 0.110, -0.075, 0.135), (s * 0.060, -0.118, 0.115)], [0.030, 0.027, 0.022], fur, "LL_Cloth", sides=7), ll.tube("foot", [(s * 0.065, -0.030, 0.030), (s * 0.085, -0.120, 0.030), (s * 0.090, -0.150, 0.036)], [0.038, 0.034, 0.020], fur, "LL_Cloth", sides=7)]
    p.append(ll.tube("tail", K.spline([(0, 0.075, 0.045), (0.06, 0.165, 0.030), (0.16, 0.190, 0.026), (0.22, 0.165, 0.022)], 2), [0.042, 0.038, 0.034, 0.028, 0.022, 0.016, 0.008], fur, "LL_Cloth", sides=7))
    return K.place(ll.join("otter", p), at, (0, 0, turn))


@K.asset("school", "SM_ReadingCorner", views=[(24, 0.42, 1.15), (-30, 0.75, 1.1)], ao_distance=0.35)
def reading_corner():
    """A round rug like a rainbow, floor cushions, a low shelf of picture books, and an otter to read to."""
    p = [K.lathe("rug", [(1.18, 0.0), (1.20, 0.006), (1.17, 0.014), (0.0, 0.014)], (0, -0.10, 0), "teal", "LL_Cloth", sides=36)]
    for k, (r, c) in enumerate(((1.04, "loop_yellow"), (0.84, "coral"), (0.64, "loop_cream"), (0.44, "sea"), (0.24, "sage"))):
        p.append(K.decal("ring", K.circle(r, 32 - 3 * k), (0, -0.10, 0.0150 + 0.0012 * k), c, (0, 0, 0), "LL_Cloth"))
    for x, y, c, r, t in ((-0.66, -0.42, "coral", 0.25, 10), (0.70, -0.30, "teal", 0.26, 40), (0.30, -0.88, "loop_yellow", 0.23, 75)):
        o = K.stack("cushion", K.circle(r, 14), [(0.055, 0.0), (0.0, 0.035), (0.0, 0.070), (0.055, 0.108), (r * 0.62, 0.118), (r * 0.9, 0.104)], c, "LL_Cloth", angle=75)
        p.append(K.place(o, (x, y, 0.018), (0, 0, t)))
        p.append(ll.sphere("button", 0.014, (x, y, 0.124), ll.mix(c, "white", 0.4), "LL_Cloth", (1, 1, 0.6), 1))
    p.append(pillow((-0.42, 0.44, 0.215), "lilac", 0.40, (62, 0, -14)))
    # the shelf: picture books face out above, spines below
    parts, cells = case(1.36, 0.74, 0.34, 2, 2, WOOD, ll.mix("mint", "white", 0.35), heights=[0.0, 0.30])
    rng = random.Random(3)
    kinds = [("bus", "sea"), ("fish", "teal"), ("cat", "loop_yellow"), ("rocket", "navy"), ("house", "coral"), ("flower", "sage")]
    for i, (a, b, z0, z1) in enumerate(cells[1]):
        for k in range(3):
            kind, c = kinds[i * 3 + k]
            parts.append(K.place(picture_book(kind, c, 0.185, 0.235 + 0.02 * (k % 2)), (a + (b - a) * (k + 0.5) / 3, -0.13, z0 + 0.004), (-12, 0, (k - 1) * -2)))
        parts.append(K.slab("lip", (b - a, 0.016, 0.040), ((a + b) / 2, -0.330, z0), WOOD, r=0.004))
    for a, b, z0, z1 in cells[0]:
        parts.append(A.book_run(a + 0.012, b - 0.09, z0, 0.24, rng, (0.17, 0.25), (0.016, 0.036), gap=0.08))
    shelf = ll.join("shelf", parts)
    p.append(K.place(shelf, (0, 0.98, 0)))
    p += [K.stack("pebble", K.circle(0.10, 12), [(0.03, 0), (0, 0.03), (0.02, 0.07), (0.07, 0.085)], "sky", "LL_Gloss", (0.46, 0.80, 0.742), angle=70), A.pot_plant((-0.50, 0.82, 0.742), 0.34, "coral", "trailing", 5)]
    p.append(otter((-0.05, 0.36, 0.016), -8))
    # an open book on the rug
    for s in (-1, 1):
        p.append(K.place(K.slab("page", (0.17, 0.23, 0.010), (s * 0.086, 0, 0), PAPER, r=0), (0.02, -0.42, 0.022), (0, 0, 14)))
        art = K.place(A.child_art("fish" if s < 0 else "bus", 0.15, 0.20, tape=False), (0, 0, 0), (-90, 0, 0))
        p.append(K.place(K.place(art, (s * 0.086, 0, 0.0105)), (0.02, -0.42, 0.022), (0, 0, 14)))
    return done("SM_ReadingCorner", p)


@K.asset("school", "SM_Easel", views=[(28, 0.30, 1.15), (200, 0.35, 1.15)], ao_distance=0.25)
def easel():
    """Two sides, two painters, one tray of colours in the middle."""
    lean, h = 13, 1.16
    k = math.tan(math.radians(lean))
    p = []
    for s in (-1, 1):
        for q in (-1, 1):
            p.append(ll.tube("leg", [(s * 0.32, q * 0.022, h), (s * 0.32, q * (0.022 + h * k), 0.0)], 0.016, WOOD, sides=6))
        p.append(K.slab("cap", (0.05, 0.10, 0.030), (s * 0.32, 0, h - 0.008), WOOD, r=0.008))
        p.append(ll.tube("tie", [(s * 0.32, -0.022 - 0.86 * k, h - 0.86), (s * 0.32, 0.022 + 0.86 * k, h - 0.86)], 0.007, "steel", "LL_Metal", sides=5, caps=False))
    for q, kind, tone in ((-1, "flower", ll.mix("white", "cream", 0.3)), (1, "tree", "charcoal")):
        side = [upright("panel", K.rrect(-0.325, 0.30, 0.325, 1.10, 0.02, 2), 0.012, tone, r=0.004)]
        side.append(upright("rail", K.rrect(-0.335, 1.075, 0.335, 1.125, 0.012, 1), 0.026, "teal" if q < 0 else "coral", r=0.004))
        art = A.child_art(kind, 0.42, 0.54, tape=False, paper=ll.mix("sky", "white", 0.55) if q < 0 else ll.mix("sun", "white", 0.55))
        side.append(K.place(art, (0, -0.0135, 0.755)))
        for x in (-0.14, 0.14):
            side.append(K.slab("clip", (0.05, 0.022, 0.05), (x, -0.020, 1.015), "loop_yellow", "LL_Gloss", r=0.006))
        o = K.place(ll.join("side", side), (0, 0, -h), (0, 0, 0))
        K.place(o, (0, -0.030, h), (-lean, 0, 0))
        p.append(o if q < 0 else K.place(o, (0, 0, 0), (0, 0, 180)))
    for q in (-1, 1):
        y = q * (0.022 + (h - 0.40) * k + 0.055)
        p += [K.slab("tray", (0.66, 0.095, 0.014), (0, y, 0.395), WOOD, r=0.004), K.slab("tray_lip", (0.66, 0.012, 0.040), (0, y + q * 0.046, 0.395), WOOD, r=0.004)]
        for i, c in enumerate(("coral", "loop_yellow", "sea", "leaf_light") if q < 0 else ("magenta", "orange", "teal", "white")):
            x = -0.21 + 0.14 * i
            p.append(K.lathe("paint", [(0.030, 0), (0.032, 0.060), (0.027, 0.060), (0.027, 0.050), (0, 0.050)], (x, y, 0.409), PAPER, "LL_Gloss", sides=10, colors=[PAPER, PAPER, PAPER, c]))
            if i % 2 == 0:
                p.append(ll.tube("brush", [(x - 0.008, y, 0.425), (x + 0.012, y + q * 0.012, 0.560), (x + 0.016, y + q * 0.014, 0.590)], [0.004, 0.005, 0.0015], ("timber", "terracotta")[i // 2], sides=4))
    drip = [(-0.21, 0.040, "coral"), (0.07, 0.060, "sea")]
    p += [K.decal("drip", K.rrect(x - 0.006, -L, x + 0.006, 0, 0.005, 2), (0, -(0.022 + (h - 0.40) * k + 0.055) - 0.0530, 0.436), c) for x, L, c in drip]
    return done("SM_Easel", p)


@K.asset("school", "SM_BlockTower", views=[(28, 0.30, 1.15), (120, 0.45, 1.15)], ao_distance=0.2)
def block_tower():
    """A wobbling castle of wooden blocks, at the moment just before the last one goes on."""
    rng = random.Random(8)
    p = []

    def cube(x, y, z, w, d, h, c, t=0.0):
        p.append(K.slab("block", (w, d, h), (x, y, z), K.vary(c, 0.04, rng), r=0.006, rot=(0, 0, t)))

    def flat(outline, x, z, c, d=0.075, y=0.0, t=0.0):
        o = K.plate("block", outline, -d / 2, d / 2, K.vary(c, 0.04, rng), r=0.005, rot=(90, 0, 0))
        p.append(K.place(o, (x, y, z), (0, 0, t)))
    arch_ = lambda w, h, r: [(-w / 2, 0), (-r, 0)] + [(-r * math.cos(math.pi * k / 8), r * math.sin(math.pi * k / 8)) for k in range(1, 8)] + [(r, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    tones = ["coral", "sea", "loop_yellow", "sage", WOOD, "teal", "lilac", WOOD]
    for i, (x, y, t) in enumerate(((-0.165, 0, 3), (0.165, 0.004, -4), (-0.165, 0.09, 0), (0.165, 0.09, 2))):
        cube(x, y, 0, 0.075, 0.075, 0.150, tones[i], t)
    flat(arch_(0.26, 0.13, 0.085), 0, 0, "loop_yellow", y=0.045)
    cube(0, 0.045, 0.151, 0.42, 0.16, 0.036, WOOD, 1)
    for x, c in ((-0.15, "teal"), (0.0, "coral"), (0.15, "sea")):
        p.append(K.lathe("drum", [(0.030, 0), (0.034, 0.004), (0.034, 0.106), (0.030, 0.110), (0, 0.110)], (x, 0.045, 0.187), K.vary(c, 0.04, rng), sides=12))
    cube(0.004, 0.045, 0.297, 0.385, 0.11, 0.034, "sage", -2)
    flat(arch_(0.20, 0.10, 0.060), -0.055, 0.332, "lilac", y=0.045, t=3)
    cube(0.125, 0.045, 0.332, 0.070, 0.070, 0.070, "loop_yellow", 14)
    cube(0.122, 0.047, 0.402, 0.064, 0.064, 0.064, "coral", -9)
    cube(-0.05, 0.045, 0.433, 0.17, 0.085, 0.030, WOOD, 4)
    cube(-0.055, 0.045, 0.463, 0.062, 0.062, 0.085, "sea", -12)
    flat([(-0.055, 0), (0.055, 0), (0, 0.070)], 0.122, 0.467, "teal", 0.07, 0.047, -9)
    p.append(K.lathe("spire", [(0.044, 0), (0.046, 0.005), (0.0, 0.095)], (-0.055, 0.045, 0.549), "loop_yellow", sides=12))
    # the ones that fell, and the ones still to come
    for x, y, w, d, h, c, t in ((-0.30, -0.16, 0.070, 0.070, 0.070, "loop_yellow", 24), (0.31, -0.13, 0.13, 0.065, 0.034, "coral", -32), (0.10, -0.22, 0.066, 0.066, 0.066, "teal", 50)):
        cube(x, y, 0, w, d, h, c, t)
    p.append(K.lathe("drum", [(0.030, -0.052), (0.034, -0.048), (0.034, 0.048), (0.030, 0.052), (0, 0.052)], (-0.10, -0.20, 0.034), "sage", sides=12, rot=(90, 0, 62)))
    flat([(-0.05, 0), (0.05, 0), (0, 0.065)], 0.28, 0.0, "lilac", 0.065, 0.08, 70)
    return done("SM_BlockTower", p, 0.94, 1.03)


def toy_bus(at, turn=0.0, rot=(0, 0)):
    """The Loop bus as a 21 cm toy. Front to -Y."""
    p = [K.slab("bus", (0.10, 0.21, 0.115), (0, 0, 0.006), "loop_green", "LL_Gloss", r=0.018, seg=2), K.slab("bus_top", (0.096, 0.205, 0.030), (0, 0, 0.092), "loop_cream", "LL_Gloss", r=0.012)]
    p += [K.slab("stripe", (0.103, 0.212, 0.012), (0, 0, 0.058), "loop_yellow", "LL_Gloss", r=0.002), quads("windows", [(((s * 0.0508, y - s * 0.022, 0.074), (s * 0.0508, y + s * 0.022, 0.074), (s * 0.0508, y + s * 0.022, 0.102), (s * 0.0508, y - s * 0.022, 0.102)), "sky") for s in (-1, 1) for y in (-0.066, -0.012, 0.042)], "LL_Glass")]
    p += [K.lathe("wheel", [(0.022, 0), (0.024, 0.004), (0.024, 0.014), (0.010, 0.016), (0, 0.016)], (s * 0.040, y, 0.024), "charcoal", "LL_Gloss", sides=10, rot=(0, 90 * s, 0), colors=["charcoal", "charcoal", "charcoal", "loop_yellow"]) for s in (-1, 1) for y in (-0.062, 0.062)]
    return K.place(ll.join("toy_bus", p), at, (rot[0], rot[1], turn))


@K.asset("school", "SM_ToyBin", views=[(28, 0.45, 1.15), (0, 0.9, 1.15)], ao_distance=0.2)
def toy_bin():
    """A canvas-lined timber crate that never quite closes."""
    w, d, h = 0.62, 0.42, 0.36
    p = []
    for s in (-1, 1):
        for k in range(3):
            p.append(K.slab("slat", (w, 0.018, 0.100), (0, s * (d / 2 - 0.009), 0.030 + 0.110 * k), K.vary(WOOD, 0.05), r=0.005))
            p.append(K.slab("slat", (0.018, d - 0.036, 0.100), (s * (w / 2 - 0.009), 0, 0.030 + 0.110 * k), K.vary(WOOD, 0.05), r=0.005))
        for q in (-1, 1):
            p.append(K.slab("post", (0.030, 0.030, h), (s * (w / 2 - 0.028), q * (d / 2 - 0.028), 0.0), K.dim(WOOD, 0.85), r=0.005))
    p += [K.slab("base", (w - 0.04, d - 0.04, 0.02), (0, 0, 0.035), WOOD, r=0), K.stack("heap", K.rrect(-w / 2 + 0.03, -d / 2 + 0.03, w / 2 - 0.03, d / 2 - 0.03, 0.03, 1), [(0, 0.18), (0.05, 0.24), (0.16, 0.27)], ll.mix("sea", "white", 0.3), "LL_Cloth", angle=60)]
    for s in (-1, 1):
        p.append(K.decal("badge", A.star(0.055), (0, s * (d / 2 + 0.0012), 0.195), "loop_yellow", (90, 0, 0 if s < 0 else 180)))
    # what pokes out: a ball, a bus, a rabbit, blocks, a ring stack
    ball = ll.sphere("ball", 0.105, (-0.15, 0.03, 0.335), "coral", "LL_Gloss", detail=2)
    ll.paint(ball, "loop_cream", where=lambda c, n: abs(n.x * 0.5 + n.z * 0.7) < 0.22)
    p.append(ball)
    p.append(toy_bus((0.125, -0.030, 0.275), -42, (-34, 6)))
    fur = ll.mix("lilac", "white", 0.45)
    rabbit = [ll.sphere("head", 0.062, (0, 0, 0), fur, "LL_Cloth", (1.05, 0.95, 0.95), 2), ll.sphere("nose", 0.008, (0, -0.060, -0.004), "pink", "LL_Cloth", detail=1)]
    rabbit += [ll.tube("ear", [(s * 0.026, 0.006, 0.045), (s * 0.040, 0.010, 0.110), (s * 0.052, 0.004, 0.165)], [0.017, 0.020, 0.008], fur, "LL_Cloth", sides=6) for s in (-1, 1)] + [ll.sphere("eye", 0.007, (s * 0.023, -0.055, 0.012), "22242A", "LL_Gloss", detail=1) for s in (-1, 1)]
    p.append(K.place(ll.join("rabbit", rabbit), (0.03, 0.115, 0.345), (8, 6, -6)))
    p.append(K.slab("block", (0.062, 0.062, 0.062), (-0.005, -0.115, 0.255), "loop_yellow", r=0.006, rot=(22, 10, 28)))
    p.append(K.slab("block", (0.055, 0.055, 0.055), (0.235, 0.10, 0.255), "sea", r=0.006, rot=(-16, 20, 12)))
    p.append(ll.tube("ring", [(0.215 + 0.050 * math.cos(a), 0.135 + 0.02 * math.sin(a), 0.345 + 0.048 * math.sin(a)) for a in (k * math.tau / 14 for k in range(14))], 0.013, "orange", "LL_Gloss", sides=6, closed=True))
    return done("SM_ToyBin", p)


@K.asset("school", "SM_Cubbies", views=[(26, 0.28, 1.15), (-30, 0.45, 1.15)], ao_distance=0.3)
def cubbies():
    """One hook, one shelf, one picture for each child: everybody knows which is theirs."""
    w, d, n = 1.66, 0.38, 5
    parts, cells = case(w, 1.18, d, n, 3, WOOD, ll.mix("cream", "white", 0.4), heights=[0.0, 0.20, 0.86])
    p, signs = parts, ("star", "leaf", "fish", "sun", "heart")
    tones = ("coral", "sage", "sea", "loop_yellow", "pink")
    p.append(K.slab("header", (w - 0.045, 0.020, 0.112), (0, -d + 0.012, 1.18 - 0.136), WOOD, r=0.004))
    for i in range(n):
        a, b, z0, z1 = cells[2][i]
        x = (a + b) / 2
        tag = A.Layers()
        tag.add(K.circle(0.052, 14), ll.mix(tones[i], "white", 0.72))
        shape = {"star": A.star(0.038), "leaf": A.leaf(0.074, 0.044, (0, -0.037)), "fish": A.blob([(-0.036, 0.0), (-0.004, 0.022), (0.022, 0.004), (0.040, 0.020), (0.040, -0.020), (0.022, -0.004), (-0.004, -0.022)], 3), "sun": A.star(0.040, 9, 0.70), "heart": [(0.017 * (16 * math.sin(t) ** 3) / 8, 0.017 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)) / 8) for t in (k * math.tau / 16 for k in range(16))]}[signs[i]]
        tag.add(K.ccw(shape), tones[i])
        p.append(K.place(tag.join("tag"), (x, -d + 0.0016, 1.18 - 0.080), (0, 0, 0), (0.92, 1, 0.92)))
        # top shelf: hats, boxes, a folded towel
        if i % 2 == 0:
            p.append(K.slab("box", (0.20, 0.24, 0.11), (x, -0.20, z0), ll.mix(tones[i], "white", 0.25), "LL_Gloss", r=0.012))
        else:
            for k in range(2):
                p.append(K.slab("towel", (0.22, 0.24, 0.045), (x, -0.20, z0 + 0.046 * k), ll.mix(tones[(i + k) % 5], "white", 0.45), "LL_Cloth", r=0.018))
        # the tall middle: a small bag on its hook
        a, b, z0, z1 = cells[1][i]
        p.append(K.pipe("hook", [(x, -0.02, z1 - 0.085), (x, -0.075, z1 - 0.10), (x, -0.075, z1 - 0.065)], 0.006, "steel", "LL_Metal", 5, bend=0.015, seg=2))
        if i != 3:
            c = tones[(i + 2) % 5]
            y = -0.135
            p += [K.slab("bag", (0.215, 0.125, 0.27), (x, y, z0 + 0.165), c, "LL_Cloth", r=0.040, seg=2, taper=(0.86, 0.80)), K.slab("pocket", (0.150, 0.035, 0.115), (x, y - 0.070, z0 + 0.185), K.dim(c, 0.82), "LL_Cloth", r=0.014)]
            p.append(ll.tube("loop", [(x - 0.030, -0.10, z0 + 0.43), (x, -0.078, z1 - 0.090), (x + 0.030, -0.10, z0 + 0.43)], 0.007, K.dim(c, 0.7), "LL_Cloth", sides=4, caps=False))
        else:                                              # one child is still wearing theirs; a raincoat hangs instead
            p.append(K.loft("raincoat", [[(x + q * math.cos(t), -0.085 + 0.42 * q * math.sin(t), z) for t in (k * math.tau / 10 for k in range(10))] for q, z in ((0.110, z0 + 0.12), (0.100, z0 + 0.30), (0.072, z0 + 0.45), (0.022, z1 - 0.085))], "loop_yellow", "LL_Gloss", angle=60))
        # below: shoes
        a, b, z0, z1 = cells[0][i]
        for s in (-1, 1):
            c = tones[(i * 2 + 1) % 5]
            p.append(K.stack("shoe", K.round_poly([(-0.030, -0.075, 0.028), (0.030, -0.075, 0.028), (0.024, 0.0, 0.03), (0.028, 0.070, 0.022), (-0.028, 0.070, 0.022), (-0.024, 0.0, 0.03)], 0.02, 2), [(0.002, 0), (0.0, 0.012), (0.004, 0.034), (0.014, 0.046)], c, "LL_Cloth", (x + s * 0.042, -0.20, z0), (0, 0, s * -5), angle=55, colors=["white", c, c]))
    o = done("SM_Cubbies", p)
    return K.place(o, (0, d / 2, 0))


@K.asset("school", "SM_Tricycle", views=[(38, 0.35, 1.15), (215, 0.35, 1.15)], ao_distance=0.2)
def tricycle():
    """A steel trike with streamers: most people's first vehicle."""
    red, cream, dark = "coral", "loop_cream", ll.mix("charcoal", "asphalt", 0.25)
    rf, rr, yf, yr = 0.165, 0.110, -0.225, 0.275
    p = []

    def wheel(r, w, x, y):
        side = [(r * 0.90, 0.50), (r * 0.66, 0.44), (r * 0.60, 0.22), (r * 0.22, 0.30), (r * 0.18, 0.58), (0, 0.58)]
        prof = [(q, -t * w) for q, t in side[::-1]] + [(r, -0.25 * w), (r, 0.25 * w)] + [(q, t * w) for q, t in side]
        half = [dark, cream, cream, red, red]
        o = K.lathe("wheel", prof, color=dark, sides=18, colors=half[::-1] + [dark] * 3 + half)
        p.append(K.place(o, (x, y, r), (0, 90, 0)))
    wheel(rf, 0.042, 0, yf)
    wheel(rr, 0.040, 0.195, yr)
    wheel(rr, 0.040, -0.195, yr)
    head = Vector((0, -0.150, 0.395))
    for s in (-1, 1):
        p.append(ll.tube("fork", [head, (s * 0.034, -0.166, 0.345), (s * 0.034, yf, rf)], [0.013, 0.012, 0.010], red, "LL_Gloss", sides=6))
        p.append(ll.tube("crank", [(s * 0.024, yf, rf), (s * 0.046, yf, rf), (s * 0.046, yf + 0.052 * s, rf + 0.030 * s)], 0.006, "steel", "LL_Metal", sides=5))
        p.append(K.slab("pedal", (0.058, 0.050, 0.018), (s * 0.078, yf + 0.052 * s, rf + 0.030 * s - 0.009), "loop_yellow", "LL_Gloss", r=0.005))
        p.append(ll.tube("grip", [(s * 0.115, -0.105, 0.545), (s * 0.170, -0.075, 0.540)], 0.0145, "loop_yellow", "LL_Gloss", sides=7))
        for k, c in enumerate(("coral", "sea", "loop_yellow", "mint", "pink")):
            a = k * 1.3
            p.append(ll.tube("streamer", [(s * 0.170, -0.075, 0.540), (s * (0.195 + 0.008 * k), -0.060 + 0.010 * math.cos(a), 0.500), (s * (0.198 + 0.012 * k), -0.050 + 0.022 * math.cos(a), 0.420 - 0.012 * k)], [0.003, 0.003, 0.0015], c, "LL_Cloth", sides=3))
    p.append(ll.tube("steerer", [head - Vector((0, 0.012, 0.05)), head, (0, -0.118, 0.500)], 0.015, red, "LL_Gloss", sides=8))
    p.append(ll.tube("bars", K.spline([(-0.165, -0.078, 0.540), (-0.09, -0.112, 0.542), (0, -0.118, 0.510), (0.09, -0.112, 0.542), (0.165, -0.078, 0.540)], 3), 0.0095, "steel", "LL_Metal", sides=6))
    p.append(ll.tube("frame", K.spline([(0, -0.140, 0.365), (0, -0.06, 0.300), (0, 0.10, 0.262), (0, 0.215, 0.215), (0, yr, 0.135)], 3), 0.017, red, "LL_Gloss", sides=8, caps=False))
    p.append(ll.tube("axle", [(-0.205, yr, rr), (0.205, yr, rr)], 0.010, "steel", "LL_Metal", sides=6))
    p.append(K.stack("step", K.rrect(-0.165, yr - 0.045, 0.165, yr + 0.085, 0.035, 2), [(0.004, 0.128), (0.0, 0.133), (0.0, 0.142), (0.008, 0.147)], red, "LL_Gloss", angle=50))
    seat = K.stack("saddle", K.round_poly([(-0.024, -0.105, 0.02), (0.024, -0.105, 0.02), (0.036, 0.0, 0.05), (0.092, 0.085, 0.05), (0.060, 0.125, 0.04), (-0.060, 0.125, 0.04), (-0.092, 0.085, 0.05), (-0.036, 0.0, 0.05)], 0.03, 2), [(0.016, 0), (0.0, 0.014), (0.004, 0.036), (0.022, 0.048)], "charcoal", "LL_Gloss", angle=60)
    p += [K.place(seat, (0, 0.105, 0.312)), ll.tube("seat_post", [(0, 0.110, 0.255), (0, 0.120, 0.320)], 0.013, "steel", "LL_Metal", sides=6, caps=False), K.lathe("bell", [(0.020, 0), (0.020, 0.008), (0.012, 0.017), (0, 0.019)], (0.070, -0.112, 0.550), ll.mix("orange", "sun", 0.4), "LL_Metal", sides=10)]
    return done("SM_Tricycle", p)


@K.asset("school", "SM_SandTray", views=[(28, 0.55, 1.15), (0, 0.9, 1.15)], ao_distance=0.25)
def sand_tray():
    """Sand on one side, water on the other, and the science of both."""
    w, d, z = 1.20, 0.66, 0.40
    sand, blue = ll.mix("cream", "timber", 0.35), ll.mix("sea", "sky", 0.45)
    p = []
    for s in (-1, 1):
        for q in (-1, 1):
            p.append(K.slab("leg", (0.055, 0.055, z), (s * (w / 2 - 0.060), q * (d / 2 - 0.060), 0), WOOD, r=0.010))
        p.append(K.slab("rail", (w - 0.17, 0.024, 0.070), (0, s * (d / 2 - 0.060), 0.10), WOOD, r=0.006))
    half = (w - 0.02) / 2
    for s, c, tint in ((-1, "loop_yellow", sand), (1, "teal", blue)):
        x = s * (half / 2 + 0.005)
        p.append(K.plate("tub", K.rrect(x - half / 2, -d / 2, x + half / 2, d / 2, 0.060, 3), z - 0.02, z + 0.155, c, "LL_Gloss", r=0.010, holes=[K.rrect(x - half / 2 + 0.030, -d / 2 + 0.030, x + half / 2 - 0.030, d / 2 - 0.030, 0.045, 3)], seg=2))
    # sand: a small landscape
    rng, n, m = random.Random(6), 11, 11
    x0, x1, y0, y1 = -half - 0.005 + 0.025, -0.005 - 0.025, -d / 2 + 0.025, d / 2 - 0.025
    hills = [(-0.42, 0.10, 0.12, 0.085), (-0.22, -0.13, 0.10, 0.045), (-0.16, 0.18, 0.09, 0.040)]
    vs = []
    for j in range(m):
        for i in range(n):
            x, y = x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * j / (m - 1)
            vs.append((x, y, z + 0.085 + sum(h * math.exp(-((x - a) ** 2 + (y - b) ** 2) / (2 * (r * 0.55) ** 2)) for a, b, r, h in hills) + rng.uniform(-0.003, 0.003)))
    p.append(K.mottle(ll.mesh("sand", vs, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(m - 1) for i in range(n - 1)], sand, smooth=True), 0.05, 0.10, 2))
    p.append(ll.mesh("water", [(0.030, y0, z + 0.092), (half - 0.018, y0, z + 0.092), (half - 0.018, y1, z + 0.092), (0.030, y1, z + 0.092)], [(0, 1, 2, 3)], blue, "LL_Water"))
    p += [K.lathe("bucket", [(0.045, 0), (0.060, 0.095), (0.064, 0.100), (0.060, 0.104), (0.054, 0.095), (0, 0.080)], (-0.14, -0.02, z + 0.088), "coral", "LL_Gloss", sides=14, colors=["coral", "coral", "coral", "coral", sand]),
          ll.tube("handle", [(-0.14 + 0.062 * math.cos(a), -0.02 - 0.028 * math.sin(a), z + 0.190 + 0.052 * math.sin(a)) for a in (math.pi * k / 7 for k in range(8))], 0.004, "white", "LL_Gloss", sides=4, caps=False)]
    p += [K.lathe("castle", [(0.050, 0), (0.042, 0.080), (0, 0.080)], (-0.42, -0.17, z + 0.082), sand, sides=12)] + [K.slab("crenel", (0.016, 0.016, 0.016), (-0.42 + 0.034 * math.cos(a), -0.17 + 0.034 * math.sin(a), z + 0.160), sand, r=0) for a in (k * math.tau / 6 for k in range(6))]
    spade = [K.slab("blade", (0.055, 0.075, 0.008), (0, 0, 0), "sea", "LL_Gloss", r=0.003), ll.tube("shaft", [(0, 0.030, 0.006), (0, 0.140, 0.010)], 0.007, "sea", "LL_Gloss", sides=6), K.slab("grip", (0.050, 0.016, 0.014), (0, 0.140, 0.003), "sea", "LL_Gloss", r=0.005)]
    p.append(K.place(ll.join("spade", spade), (-0.29, 0.02, z + 0.100), (18, 0, 118)))
    # a paper-bright boat, a duck and a funnel on the water
    wl = z + 0.092
    boat = K.loft("boat", [[(x * 0.030, -0.075 + 0.020 * abs(x), 0.032) for x in (-1, 0, 1)] + [(0, -0.070, 0.0)], [(x * 0.042, 0, 0.026) for x in (-1, 0, 1)] + [(0, 0, -0.012)], [(x * 0.032, 0.070, 0.030) for x in (-1, 0, 1)] + [(0, 0.068, -0.006)]], "red", "LL_Gloss", angle=40)
    sail = K.double(ll.mesh("sail", [(0, -0.030, 0.035), (0, 0.045, 0.035), (0, -0.030, 0.150)], [(0, 1, 2)], "loop_cream", "LL_Cloth"))
    p += [K.place(ll.join("boat", [boat, sail, ll.tube("mast", [(0, -0.032, 0.02), (0, -0.032, 0.158)], 0.003, "timber", sides=4)]), (0.40, 0.14, wl), (0, 4, 48))]
    duck = [ll.sphere("body", 0.036, (0, 0, 0.012), "loop_yellow", "LL_Gloss", (0.9, 1.25, 0.72), 1), ll.sphere("head", 0.022, (0, -0.030, 0.050), "loop_yellow", "LL_Gloss", detail=1), K.slab("beak", (0.018, 0.016, 0.006), (0, -0.056, 0.045), "orange", "LL_Gloss", r=0)]
    p.append(K.place(ll.join("duck", duck), (0.17, -0.12, wl), (0, 0, -35)))
    p.append(K.lathe("cup", [(0.030, 0), (0.036, 0.055), (0.030, 0.055), (0, 0.010)], (0.44, -0.16, wl - 0.012), "coral", "LL_Gloss", sides=12, rot=(14, 0, 0)))
    return done("SM_SandTray", p)


# ---------------------------------------------------------------- soft and loose

@K.asset("school", "SM_BeanBag", views=[(28, 0.32, 1.15), (150, 0.35, 1.15)], ao_distance=0.35)
def bean_bag():
    """Sat in often enough to have a shape."""
    c, sides = "teal", 30
    o = K.lathe("bag", [(0.0, 0.0), (0.28, 0.0), (0.385, 0.018), (0.440, 0.060), (0.468, 0.125), (0.466, 0.200), (0.430, 0.285), (0.372, 0.370), (0.300, 0.460), (0.222, 0.550), (0.145, 0.635), (0.078, 0.695), (0.034, 0.724), (0.0, 0.73)], color=c, mat="LL_Cloth", sides=sides, angle=80)
    dent = Vector((0, -0.22, 0.47))
    for v in o.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        t = v.co.z / 0.73
        q = 1 + 0.030 * math.sin(a * 3 + 1.0) * (1 - t) + 0.020 * math.sin(a * 5 + 2.2)
        v.co.x, v.co.y = v.co.x * q, v.co.y * q + 0.10 * t ** 1.5
        d = (v.co - dent).length
        v.co += Vector((0, 0.52, -0.62)) * 0.24 * math.exp(-(d / 0.20) ** 2)
        v.co.z = max(0.0, v.co.z)
    o.data.update()
    ll.shade(o, 80)
    for i, p in enumerate(o.data.polygons):                # panels of two tones, like the real thing
        a = (math.atan2(p.center.y - 0.10 * (p.center.z / 0.73) ** 1.5, p.center.x) % math.tau) / math.tau
        if int(a * 6) % 2:
            at = o.data.color_attributes["Color"]
            for li in p.loop_indices:
                at.data[li].color = (*ll.rgb(ll.mix(c, "white", 0.10)), 1)
    handle = ll.tube("handle", [(-0.050, 0.115, 0.690), (-0.045, 0.125, 0.765), (0.045, 0.125, 0.765), (0.050, 0.115, 0.690)], 0.010, K.dim(c, 0.7), "LL_Cloth", sides=5, caps=False)
    return done("SM_BeanBag", [o, handle], 0.86, 1.04)


@K.asset("school", "SM_Balloons", views=[(20, 0.15, 1.15), (200, 0.25, 1.15)], ao_distance=0.3)
def balloons():
    """Seven balloons on a small sandbag: birthdays, open houses, results day."""
    p, knot = [], Vector((0, 0, 0.055))
    spots = [(0.0, 0.02, 1.86, "loop_yellow", 0.155), (-0.23, -0.05, 1.67, "coral", 0.150), (0.24, -0.02, 1.70, "loop_green", 0.150), (0.05, -0.23, 1.60, "sky", 0.145), (-0.10, 0.22, 1.62, "lilac", 0.145), (0.17, 0.21, 1.50, "loop_cream", 0.140), (-0.18, -0.18, 1.40, "sea", 0.132)]
    for x, y, z, c, r in spots:
        o = K.lathe("balloon", [(0.0, -1.24), (0.09, -1.20), (0.05, -1.14), (0.30, -0.94), (0.70, -0.52), (0.96, 0.0), (0.96, 0.36), (0.72, 0.78), (0.36, 0.98), (0.0, 1.05)], color=c, mat="LL_Gloss", sides=12, angle=70, colors=[K.dim(c, 0.8), K.dim(c, 0.8)] + [c] * 7)
        tilt = Vector((x, y, 0)) * 40
        K.place(o, (0, 0, 0), (0, 0, 0), (r, r, r))
        K.place(o, (x, y, z), (-tilt.y * 1.3, tilt.x * 1.3, 0))
        foot = Vector((x * 0.86, y * 0.86, z - r * 1.20))
        p += [o, ll.tube("string", [foot, foot.lerp(knot, 0.45) + Vector((x * 0.10, y * 0.10, 0)), Vector((x * 0.10, y * 0.10, 0.35)), knot], 0.0022, ll.mix("white", "steel", 0.3), sides=3, caps=False)]
    p.append(K.stack("weight", K.circle(0.062, 12), [(0.012, 0.0), (0.0, 0.016), (0.004, 0.036), (0.030, 0.056), (0.050, 0.062)], "loop_green", "LL_Cloth", angle=75))
    p += [K.slab("ribbon", (0.016, 0.075, 0.010), (s * 0.018, 0, 0.056), "loop_yellow", "LL_Cloth", r=0.003, rot=(0, s * 24, s * 38)) for s in (-1, 1)]
    return done("SM_Balloons", p, 0.95, 1.02)


@K.asset("school", "SM_Football", views=[(30, 0.35, 1.3)], ao=False)
def football():
    """Twelve pentagons, twenty hexagons, one missing window."""
    f = (1 + math.sqrt(5)) / 2
    ico = [Vector(v).normalized() for v in ((-1, f, 0), (1, f, 0), (-1, -f, 0), (1, -f, 0), (0, -1, f), (0, 1, f), (0, -1, -f), (0, 1, -f), (f, 0, -1), (f, 0, 1), (-f, 0, -1), (-f, 0, 1))]
    edge = min((a - b).length for a in ico for b in ico if a != b) * 1.01
    near = {i: [j for j in range(12) if j != i and (ico[i] - ico[j]).length < edge] for i in range(12)}
    r, faces = 0.11, []

    def around(points):
        c = sum(points, Vector()) / len(points)
        u = (points[0] - c).normalized()
        w = c.normalized().cross(u)
        return sorted(points, key=lambda q: math.atan2((q - c).dot(w), (q - c).dot(u)))
    for i in range(12):
        faces.append((around([ico[i].lerp(ico[j], 1 / 3) for j in near[i]]), "charcoal"))
    for i in range(12):
        for j in near[i]:
            for k in near[i]:
                if i < j < k and k in near[j]:
                    faces.append((around([ico[a].lerp(ico[b], 1 / 3) for a in (i, j, k) for b in (i, j, k) if a != b]), ll.mix("white", "cream", 0.35)))
    vs, fs, cs, rows = [], [], [], (0.94, 0.52)
    for loop, c in faces:                                  # each panel: a seam, a ring and a fan
        n, mid = len(loop), sum(loop, Vector()) / len(loop)
        k = len(vs)
        vs += [(q.normalized() * r * 0.982) for q in loop]
        for t in rows:
            vs += [(mid.lerp(q, t).normalized() * r) for q in loop]
        vs.append(mid.normalized() * r)
        for ring in range(2):
            for i in range(n):
                j = (i + 1) % n
                fs.append((k + ring * n + i, k + ring * n + j, k + (ring + 1) * n + j, k + (ring + 1) * n + i))
                cs.append(K.dim(c, 0.72) if ring == 0 else c)
        for i in range(n):
            fs.append((k + 2 * n + i, k + 2 * n + (i + 1) % n, k + 3 * n))
            cs.append(c)
    o = ll.mesh("ball", vs, fs, "white", "LL_Gloss", smooth=True)
    at = o.data.color_attributes["Color"]
    for q, c in zip(o.data.polygons, cs):
        for li in q.loop_indices:
            at.data[li].color = (*ll.rgb(c), 1)
    o.data.normals_split_custom_set_from_vertices([tuple(Vector(v).normalized()) for v in vs])
    K.place(o, (0, 0, r), (14, 22, 0))
    o.name = o.data.name = "SM_Football"
    return K.grade(o, 0.80, 1.03)


@K.asset("school", "SM_Cajon_Drum", views=[(30, 0.35, 1.2), (200, 0.35, 1.2)], ao_distance=0.2)
def cajon():
    """A drum you sit on: one pale tapping face, one sound hole."""
    w, d, h, z = 0.30, 0.30, 0.47, 0.014
    side, face = ll.mix("timber_dark", "terracotta", 0.25), ll.mix("timber", "cream", 0.35)
    p = [K.slab("box", (w, d - 0.012, h), (0, 0.004, z), side, r=0.007, cuts=(0.3, 0.7))]
    p.append(K.mottle(upright("tapa", K.rrect(-w / 2 + 0.001, z + 0.001, w / 2 - 0.001, z + h - 0.001, 0.008, 1), 0.008, face, (0, -d / 2 + 0.010, 0), r=0.002), 0.05, 0.12, 4))
    p.append(K.lathe("hole", [(0.066, 0.0), (0.064, 0.0025), (0.054, 0.0025), (0.053, 0.0005), (0, 0.0005)], (0, d / 2 - 0.0015, z + 0.27), "bark_dark", sides=20, rot=(-90, 0, 0), colors=[K.dim(side, 0.8), K.dim(side, 0.8), "bark_dark", ll.mix("bark_dark", "charcoal", 0.6)]))
    for s in (-1, 1):
        for zz in (0.035, 0.170, 0.310, 0.435):
            p.append(K.decal("screw", K.circle(0.0045, 7, (s * (w / 2 - 0.013), z + zz)), (0, -d / 2 + 0.0012, 0), "steel", mat="LL_Metal"))
        for q in (-1, 1):
            p.append(K.lathe("foot", [(0.016, 0), (0.018, 0.014)], (s * 0.115, q * 0.115, 0), "charcoal", sides=9))
    p.append(K.decal("inlay", K.circle(0.045, 20, (0, z + 0.36)), (0, -d / 2 + 0.0012, 0), side, holes=[K.circle(0.037, 20, (0, z + 0.36))]))
    p.append(K.slab("pad", (0.24, 0.24, 0.010), (0, 0, z + h - 0.002), "sage", "LL_Cloth", r=0.004))
    return done("SM_Cajon_Drum", p, 0.92, 1.04)
