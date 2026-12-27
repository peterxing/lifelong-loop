"""Furniture for the rooms: desks, chairs, tables, sofa and bed. Registered by kit_school.py.

Where people go is written in each `extra`: chairs = [x, y, yaw] for a loose chair, seats = [x, y, z, yaw] for a fixed one.
A chair with yaw 0 faces -Y. Desks with a public face (student, teacher, office) are used from the +Y side; desks that
stand against a wall (study, computer) have their back at +Y and are used from the -Y side.
"""
import math
import random

import kit_art as A
import kit_skin as S
import kit_util as K
import ll
from kit_fit import pillow
from kit_school import METAL_LEG, drawer_front, exercise_book, hard_book, laptop, mug, pencil_pot, wood_top
from kit_school_early import WOOD, done, tiny_chair, upright
from mathutils import Matrix, Vector

SHELL = ll.mix("sea", "teal", 0.30)
OAK = ll.mix("timber", "cream", 0.22)
WALNUT = ll.mix("timber_dark", "terracotta", 0.18)
STEEL_LIGHT = ll.mix("steel", "white", 0.30)
LAMINATE = ll.mix("cream", "white", 0.55)


def glide(x, y, r=0.017):
    """The rubber foot at the end of a leg."""
    return K.lathe("glide", [(r, 0), (r, 0.012), (r * 0.7, 0.018)], (x, y, 0), "charcoal", sides=7)


class Bend(S.Skin):
    """A sheet drawn flat as (x, z) and bent like a chair back: hollow side to the front (-Y)."""

    def __init__(self, w, h, curve, belly, y=0.0):
        self.hw, self.h, self.curve, self.belly, self.y = w / 2, h, curve, belly, y

    def point(self, s, v):
        return Vector((s, self.y - self.curve * (s / self.hw) ** 2 - self.belly * math.sin(math.pi * min(1, max(0, v / self.h))), v))


def bent_shell(w, h, thick, curve, color, at, tip=-8, corner=(0.04, 0.04, 0.08, 0.08), mat="LL_Gloss", belly=0.0, cuts=5, holes=()):
    """A curved back panel, hollow side forwards: foot at `at`, tipped back by `tip` degrees."""
    k, r = Bend(w, h, curve, belly, -thick), min(0.006, thick * 0.4)
    outline, holes = K.ccw(K.rrect(-w / 2, 0, w / 2, h, corner, 5)), [K.ccw(q) for q in holes]
    us, vs = [-w / 2 + w * i / (cuts + 1) for i in range(1, cuts + 1)], [h * q for q in ((0.25, 0.5, 0.75) if belly else (0.5,))]
    p = [k.sheet("back", K.offset_loop(outline, -r), holes, (), us, vs, color=color, mat=mat), k.sheet("back", K.offset_loop(outline, -r), holes, (), us, vs, depth=thick, color=color, mat=mat, flip=True)]
    p.append(k.edge("rim", outline, [(-r, 0, 0), (0, r, 90), (0, thick - r, 90), (-r, thick, 180)], color, mat, hole=False))
    p += [k.edge("rim", q, [(0, 0, 60), (0, thick, 120)], color, mat) for q in holes]
    return K.place(ll.join("back", p), at, (tip, 0, 0))


def seat_pan(w, d, z, color, corner=0.07, thick=0.022, mat="LL_Gloss", drop=0.022, at=(0, 0)):
    """A moulded seat: dished in the middle, front edge rolling down so it never cuts into your legs. z is its top."""
    o = K.stack("seat", K.rrect(-w / 2, -d / 2, w / 2, d / 2, corner, 3), [(0.012, -thick), (0.0, -thick * 0.55), (0.0, -thick * 0.15), (0.010, 0.0), (0.055, -0.004), (0.12, -0.010)], color, mat, (at[0], at[1], z), angle=60)
    for v in o.data.vertices:
        t = (v.co.y - at[1]) / (d / 2)
        v.co.z += -drop * max(0.0, -t - 0.25) ** 2 / 0.56 + 0.010 * max(0.0, t) ** 2
    o.data.update()
    return K.crisp(o, 60)


def cushion(size, at, color, r=0.035, turn=0.0, puff=0.10):
    """A soft block whose top swells a little."""
    w, d, h = size
    o = K.stack("cushion", K.rrect(-w / 2, -d / 2, w / 2, d / 2, r * 1.4, 2), [(r * 0.5, 0.0), (0.0, r * 0.6), (0.0, h - r), (r * 0.7, h), (min(w, d) * 0.22, h * (1 + puff))], color, "LL_Cloth", angle=75)
    return K.place(o, at, (0, 0, turn))


# ---------------------------------------------------------------- classroom

@K.asset("school", "SM_StudentDesk", views=[(-30, 0.40, 1.15), (150, 0.45, 1.15)], ao_distance=0.35, extra={"top_z": 0.735, "chairs": [[0.0, 0.42, 0]]})
def student_desk():
    """One pupil's kingdom: a laminate top, a steel tray full of books, a hook for the bag."""
    w, d, h = 0.68, 0.50, 0.735
    p = [wood_top("top", w, d, 0.022, (0, 0, h - 0.022), OAK, corner=0.045, cells=(5, 3), amount=0.05)]
    tw, td, z = 0.52, 0.36, h - 0.145
    p += [K.slab("tray", (tw, td, 0.008), (0, 0, z), STEEL_LIGHT, "LL_Paint", r=0), K.slab("tray_front", (tw, 0.008, 0.120), (0, -td / 2, z), STEEL_LIGHT, "LL_Paint", r=0.002)]
    p += [K.slab("tray_side", (0.008, td, 0.120), (s * tw / 2, 0, z), STEEL_LIGHT, "LL_Paint", r=0.002) for s in (-1, 1)]
    for s in (-1, 1):
        p.append(K.pipe("leg", [(s * 0.305, -0.215, 0.012), (s * 0.292, -0.190, h - 0.036), (s * 0.292, 0.190, h - 0.036), (s * 0.305, 0.215, 0.012)], 0.0135, METAL_LEG, "LL_Paint", 7, bend=0.05, seg=2))
        p += [glide(s * 0.305, y) for y in (-0.215, 0.215)]
        p.append(ll.tube("rung", [(s * 0.3005, -0.2060, 0.18), (s * 0.3005, 0.2060, 0.18)], 0.0095, METAL_LEG, sides=6, caps=False))
    p.append(ll.tube("stretcher", [(-0.300, -0.206, 0.18), (0.300, -0.206, 0.18)], 0.0095, METAL_LEG, sides=6, caps=False))
    p.append(K.pipe("hook", [(0.292, 0.02, h - 0.10), (0.330, 0.02, h - 0.11), (0.330, 0.02, h - 0.075)], 0.005, "steel", "LL_Metal", 5, bend=0.012, seg=2))
    zz = z + 0.008
    for k, (c, x, t) in enumerate((("sage", -0.12, 88), ("coral", -0.105, 93), ("loop_yellow", -0.125, 90), ("sea", -0.115, 86))):
        p.append(exercise_book((x, 0.045 + 0.004 * k, zz + 0.0078 * k), c, t))
    p.append(K.slab("case", (0.20, 0.060, 0.045), (0.13, 0.085, zz), "coral", "LL_Cloth", r=0.016, rot=(0, 0, 8)))
    p.append(ll.tube("zip", [(0.035, 0.072, zz + 0.0455), (0.225, 0.099, zz + 0.0455)], 0.003, "loop_yellow", sides=4))
    return done("SM_StudentDesk", p)


@K.asset("school", "SM_StudentChair", views=[(30, 0.35, 1.15), (208, 0.35, 1.15)], ao_distance=0.3, extra={"seat_z": 0.43, "seats": [[0.0, -0.01, 0.43, 0]]})
def student_chair():
    """The stacking classroom chair: two moulded shells on a bent steel frame."""
    p = [seat_pan(0.42, 0.40, 0.430, SHELL), bent_shell(0.42, 0.265, 0.013, 0.040, SHELL, (0, 0.215, 0.570), -9, holes=[K.rrect(-0.055, 0.195, 0.055, 0.225, 0.014, 2)])]
    for s in (-1, 1):
        p.append(K.pipe("frame", [(s * 0.205, -0.195, 0.012), (s * 0.188, -0.172, 0.398), (s * 0.188, 0.165, 0.398), (s * 0.172, 0.238, 0.800)], 0.0115, METAL_LEG, "LL_Paint", 7, bend=0.05, seg=2))
        p.append(K.pipe("rear", [(s * 0.188, 0.02, 0.390), (s * 0.188, 0.110, 0.388), (s * 0.208, 0.235, 0.012)], 0.0115, METAL_LEG, "LL_Paint", 7, bend=0.04, seg=2))
        p += [glide(s * 0.205, -0.195, 0.015), glide(s * 0.208, 0.235, 0.015)]
        p.append(K.lathe("rivet", [(0.008, 0), (0.006, 0.004), (0, 0.005)], (s * 0.160, 0.1855, 0.625), "steel", "LL_Metal", sides=6, rot=(90 - 9, 0, 0)))
    p += [ll.tube("cross", [(-0.188, y, 0.396), (0.188, y, 0.396)], 0.0095, METAL_LEG, sides=6, caps=False) for y in (-0.12, 0.12)]
    return done("SM_StudentChair", p)


# ---------------------------------------------------------------- office and staff room

@K.asset("school", "SM_OfficeDesk", views=[(-28, 0.42, 1.12), (152, 0.45, 1.12)], ao_distance=0.45, extra={"top_z": 0.74, "chairs": [[0.20, 0.66, 0]]})
def office_desk():
    """A sit-stand desk with a felt screen, a drawer unit you can sit on, and one grommet full of cables."""
    w, d, h = 1.50, 0.75, 0.74
    p = [wood_top("top", w, d, 0.026, (0, 0, h - 0.026), LAMINATE, corner=0.04, cells=(5, 2), amount=0.015)]
    ll.paint(p[0], OAK, where=lambda c, n: abs(n.z) < 0.5)
    for s in (-1, 1):
        x = s * 0.60
        p += [K.slab("foot", (0.075, 0.68, 0.032), (x, 0, 0.012), METAL_LEG, r=0.010), K.slab("column", (0.085, 0.060, 0.40), (x, 0.03, 0.040), METAL_LEG, r=0.010), K.slab("column", (0.068, 0.045, 0.27), (x, 0.03, 0.435), STEEL_LIGHT, "LL_Metal", r=0.008), K.slab("arm", (0.060, 0.58, 0.030), (x, 0, h - 0.056), METAL_LEG, r=0.008)]
        p += [glide(x, y, 0.020) for y in (-0.31, 0.31)]
    p.append(K.slab("beam", (1.14, 0.05, 0.05), (0, 0.03, h - 0.080), METAL_LEG, r=0.008))
    p.append(K.slab("tray", (0.80, 0.11, 0.05), (0.05, -0.20, h - 0.130), METAL_LEG, r=0.012))
    p.append(K.slab("paddle", (0.10, 0.045, 0.018), (0.50, 0.335, h - 0.045), "charcoal", "LL_Gloss", r=0.006))
    p.append(K.lathe("grommet", [(0.034, 0), (0.034, 0.0025), (0.024, 0.0025), (0, 0.0015)], (0.52, -0.26, h), "charcoal", sides=14, colors=["steel", "steel", "charcoal"]))
    p.append(ll.tube("cable", K.spline([(0.52, -0.26, h - 0.01), (0.50, -0.25, 0.50), (0.56, -0.18, 0.25), (0.62, -0.02, 0.05)], 3), 0.006, "charcoal", sides=5))
    felt = ll.mix("sage", "teal", 0.20)
    p.append(upright("screen", K.rrect(-0.70, 0, 0.70, 0.40, (0.02, 0.02, 0.06, 0.06), 3), 0.022, felt, (0, -d / 2 + 0.032, h), mat="LL_Cloth", r=0.007))
    p += [K.slab("clamp", (0.05, 0.05, 0.030), (s * 0.45, -d / 2 + 0.022, h), "charcoal", "LL_Gloss", r=0.006) for s in (-1, 1)]
    notes = [K.place(A.child_art("bus", 0.17, 0.12, tape=False), (0.38, 0, 0.255), (0, 3, 0)), A.sticky(0.18, 0.27, "loop_yellow", turn=-4), A.sticky(0.09, 0.265, "pink", turn=5), A.sticky(0.17, 0.17, "mint", turn=2)]
    p += [K.place(K.place(n, (0, 0, 0), (0, 0, 180)), (0, -d / 2 + 0.0325, h)) for n in notes]
    x = -0.325                                             # drawer unit, on the right hand of whoever sits here
    p += [K.slab("unit", (0.40, 0.50, 0.44), (x, 0.03, 0.055), LAMINATE, r=0.010), K.slab("unit_seat", (0.40, 0.50, 0.050), (x, 0.03, 0.495), "coral", "LL_Cloth", r=0.020)]
    for k, hh in enumerate((0.215, 0.095, 0.095)):
        p += drawer_front(0.38, hh, (x, 0.282, (0.065, 0.286, 0.387)[k]), ll.mix(LAMINATE, "warm_grey", 0.12))
    p += [K.lathe("castor", [(0.022, 0), (0.026, 0.012), (0.026, 0.036), (0.016, 0.056)], (x + sx * 0.155, 0.03 + sy * 0.20, 0), "charcoal", sides=8) for sx in (-1, 1) for sy in (-1, 1)]
    return done("SM_OfficeDesk", p, z1=0.75)


@K.asset("school", "SM_OfficeChair", views=[(30, 0.35, 1.15), (205, 0.35, 1.15)], ao_distance=0.3, extra={"seat_z": 0.47, "seats": [[0.0, -0.02, 0.47, 0]]})
def office_chair():
    """Five castors, one lever, a mesh back."""
    cloth, dark = ll.mix("teal", "navy", 0.20), ll.mix("charcoal", "steel", 0.10)
    p = []
    for k in range(5):
        a = math.tau * k / 5 + math.radians(90)
        arm = K.slab("arm", (0.27, 0.050, 0.030), (0.155, 0, 0.062), dark, "LL_Gloss", r=0.009)
        for v in arm.data.vertices:
            t = (v.co.x - 0.02) / 0.27
            v.co.z += 0.030 * (1 - t)
            v.co.y *= 1.15 - 0.45 * t
        arm.data.update()
        castor = K.lathe("castor", [(0.012, -0.021), (0.026, -0.019), (0.028, -0.006), (0.028, 0.006), (0.026, 0.019), (0.012, 0.021)], color="charcoal", mat="LL_Gloss", sides=10, rot=(90, 0, 0))
        K.place(castor, (0.292, 0, 0.028), (0, 0, 0))
        stem = K.slab("stem", (0.030, 0.026, 0.030), (0.286, 0, 0.045), dark, "LL_Gloss", r=0.006)
        p.append(K.place(ll.join("arm", [arm, castor, stem]), (0, 0, 0), (0, 0, math.degrees(a))))
    p += [K.lathe("hub", [(0.050, 0.060), (0.052, 0.095), (0.034, 0.108), (0.034, 0.24), (0.031, 0.245), (0.020, 0.247), (0.020, 0.40)], color=dark, mat="LL_Gloss", sides=12, colors=[dark, dark, dark, dark, dark, "steel"]), K.slab("mechanism", (0.17, 0.24, 0.045), (0, 0.02, 0.375), dark, "LL_Gloss", r=0.012)]
    p.append(ll.tube("lever", [(0.08, 0.02, 0.395), (0.20, 0.01, 0.392), (0.245, 0.01, 0.385)], [0.005, 0.005, 0.009], "steel", "LL_Metal", sides=6))
    p.append(K.slab("pan", (0.44, 0.44, 0.022), (0, 0, 0.410), dark, "LL_Gloss", r=0.009))
    s_ = cushion((0.49, 0.48, 0.055), (0, -0.01, 0.422), cloth, 0.030, puff=0.0)
    for v in s_.data.vertices:                             # waterfall front edge
        v.co.z -= 0.026 * max(0.0, (-0.10 - v.co.y) / 0.15) ** 2
    s_.data.update()
    p.append(K.crisp(s_, 70))
    p.append(K.pipe("spine", [(0, 0.09, 0.39), (0, 0.275, 0.395), (0, 0.300, 0.62), (0, 0.318, 0.84)], 0.020, dark, "LL_Gloss", 6, bend=0.07, seg=2))
    p.append(K.clean(bent_shell(0.455, 0.54, 0.014, 0.055, K.dim(cloth, 0.92), (0, 0.270, 0.530), -7, (0.07, 0.07, 0.11, 0.11), "LL_Cloth", belly=0.028)))
    rim = [(x, z) for x, z in K.rrect(-0.2275, 0, 0.2275, 0.54, (0.07, 0.07, 0.11, 0.11), 5)]
    frame = [(x, 0.0 - 0.055 * (x / 0.2275) ** 2 - 0.028 * math.sin(math.pi * z / 0.54) - 0.007, z) for x, z in rim]
    t = Matrix.Translation((0, 0.270, 0.530)) @ Matrix.Rotation(math.radians(-7), 4, "X")
    p.append(ll.tube("rim", [t @ Vector(q) for q in frame], 0.0115, dark, "LL_Gloss", sides=5, closed=True))
    for s in (-1, 1):
        p += [K.pipe("arm_post", [(s * 0.13, 0.05, 0.398), (s * 0.292, 0.05, 0.402), (s * 0.292, 0.05, 0.655)], 0.013, dark, "LL_Gloss", 6, bend=0.05, seg=2), K.slab("arm_pad", (0.070, 0.245, 0.026), (s * 0.288, 0.02, 0.655), "charcoal", "LL_Cloth", r=0.011)]
    return done("SM_OfficeChair", p, 0.94)


# ---------------------------------------------------------------- canteen

STOOLS = [(x, y) for y in (-0.655, 0.655) for x in (-0.60, 0.0, 0.60)]


@K.asset("school", "SM_CanteenTable", views=[(30, 0.42, 1.12), (0, 0.20, 1.15)], ao_distance=0.5, extra={"top_z": 0.745, "seat_z": 0.44, "seats": [[x, y, 0.44, 0 if y > 0 else 180] for x, y in STOOLS]})
def canteen_table():
    """Six fixed stools and a wipe-clean top: recess for thirty years of pupils."""
    top, edge = ll.mix("mint", "white", 0.45), "teal"
    w, d, h = 1.86, 0.76, 0.745
    p = [K.plate("top", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.09, 4), h - 0.040, h, top, "LL_Gloss", r=0.008, seg=2)]
    ll.paint(p[0], edge, where=lambda c, n: abs(n.z) < 0.6 or n.z < -0.5)
    frame = ll.mix("steel", "white", 0.18)
    p.append(K.slab("beam", (1.42, 0.07, 0.05), (0, 0, 0.135), frame, "LL_Metal", r=0.010))
    for s in (-1, 1):
        x = s * 0.60
        p += [K.slab("post", (0.075, 0.075, h - 0.075), (x, 0, 0.035), frame, "LL_Metal", r=0.012), K.slab("head", (0.055, 0.56, 0.032), (x, 0, h - 0.072), frame, "LL_Metal", r=0.008), K.slab("floor", (0.085, 0.90, 0.030), (x, 0, 0.006), frame, "LL_Metal", r=0.010)]
        p += [glide(x, y, 0.024) for y in (-0.40, 0.40)]
    for i, (x, y) in enumerate(STOOLS):
        s = 1 if y > 0 else -1
        p.append(K.pipe("arm", [(x, s * 0.03, 0.160), (x, y, 0.160), (x, y, 0.405)], 0.022, frame, "LL_Metal", 7, bend=0.09, seg=3))
        c = "coral" if (i + (i // 3)) % 2 == 0 else "loop_yellow"
        p.append(K.lathe("stool", [(0.060, 0.390), (0.150, 0.402), (0.170, 0.414), (0.172, 0.428), (0.158, 0.440), (0.120, 0.438), (0.0, 0.432)], (x, y, 0), c, "LL_Gloss", sides=18, colors=[K.dim(c, 0.6)] + [c] * 5))
    return done("SM_CanteenTable", p, z1=0.75)


# ---------------------------------------------------------------- home

@K.asset("school", "SM_DiningTable", views=[(28, 0.38, 1.12)], ao_distance=0.4, extra={"top_z": 0.75, "chairs": [[-0.34, -0.60, 180], [0.34, -0.60, 180], [-0.34, 0.60, 0], [0.34, 0.60, 0]]})
def dining_table():
    """Homework until six, dinner at seven, mahjong on Sundays."""
    w, d, h = 1.42, 0.84, 0.75
    p = [wood_top("top", w, d, 0.030, (0, 0, h - 0.030), WALNUT, corner=0.10, cells=(8, 4), amount=0.09, r=0.011)]
    p += [K.slab("apron", (w - 0.34, 0.022, 0.070), (0, s * (d / 2 - 0.105), h - 0.100), K.dim(WALNUT, 0.9), r=0.005) for s in (-1, 1)] + [K.slab("apron", (0.022, d - 0.24, 0.070), (s * (w / 2 - 0.145), 0, h - 0.100), K.dim(WALNUT, 0.9), r=0.005) for s in (-1, 1)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(ll.tube("leg", [(sx * (w / 2 - 0.150), sy * (d / 2 - 0.110), h - 0.032), (sx * (w / 2 - 0.118), sy * (d / 2 - 0.085), 0.30), (sx * (w / 2 - 0.085), sy * (d / 2 - 0.060), 0.0)], [0.031, 0.026, 0.017], WALNUT, sides=10))
    return done("SM_DiningTable", p, 0.88, 1.03)


@K.asset("school", "SM_DiningChair", views=[(30, 0.35, 1.15), (208, 0.32, 1.15)], ao_distance=0.3, extra={"seat_z": 0.46, "seats": [[0.0, -0.01, 0.46, 0]]})
def dining_chair():
    """Turned timber, a bent top rail, a seat pad that ties on."""
    p = [K.stack("seat", K.round_poly([(-0.205, -0.205, 0.07), (0.205, -0.205, 0.07), (0.180, 0.195, 0.06), (-0.180, 0.195, 0.06)], 0.06, 3), [(0.014, 0.0), (0.0, 0.010), (0.0, 0.022), (0.010, 0.030)], WALNUT, at=(0, 0, 0.410), angle=50)]
    K.mottle(p[0], 0.07, 0.16, 3)
    p.append(K.stack("pad", K.round_poly([(-0.185, -0.185, 0.07), (0.185, -0.185, 0.07), (0.162, 0.170, 0.06), (-0.162, 0.170, 0.06)], 0.06, 3), [(0.012, 0.0), (0.0, 0.008), (0.004, 0.020), (0.045, 0.029)], ll.mix("coral", "terracotta", 0.30), "LL_Cloth", at=(0, 0, 0.438), angle=75))
    for s in (-1, 1):
        p.append(ll.tube("leg", [(s * 0.165, -0.165, 0.415), (s * 0.205, -0.205, 0.0)], [0.0185, 0.0115], WALNUT, sides=8))
        p.append(ll.tube("leg", [(s * 0.215, 0.300, 0.862), (s * 0.190, 0.232, 0.62), (s * 0.170, 0.178, 0.415), (s * 0.195, 0.240, 0.0)], [0.0125, 0.0165, 0.0185, 0.0115], WALNUT, sides=8))
        p.append(ll.tube("rung", [(s * 0.188, -0.188, 0.18), (s * 0.184, 0.214, 0.18)], 0.0085, WALNUT, sides=6, caps=False))
    p.append(ll.tube("rung", [(-0.186, 0.01, 0.18), (0.186, 0.01, 0.18)], 0.0085, WALNUT, sides=6, caps=False))
    rail = K.slab("rail", (0.47, 0.022, 0.105), (0, 0.292, 0.775), WALNUT, r=0.008)
    K.slice_at(rail, "x", [-0.16, -0.08, 0, 0.08, 0.16])
    for v in rail.data.vertices:
        v.co.y += 0.036 * (1 - (v.co.x / 0.235) ** 2) + (v.co.z - 0.775) * 0.20
        v.co.z += 0.016 * (1 - (v.co.x / 0.235) ** 2)
    rail.data.update()
    p.append(K.crisp(rail, 45))
    for k in range(5):
        x = (k - 2) * 0.068
        p.append(ll.tube("spindle", [(x * 0.92, 0.172, 0.430), (x, 0.262, 0.61), (x * 1.06, 0.330 - 0.036 * (x / 0.235) ** 2, 0.790)], 0.0070, WALNUT, sides=6, caps=False))
    return done("SM_DiningChair", p, 0.90, 1.04)


@K.asset("school", "SM_Sofa", views=[(28, 0.35, 1.12), (0, 0.18, 1.15)], ao_distance=0.45, extra={"seat_z": 0.44, "seats": [[-0.58, -0.10, 0.44, 0], [0.0, -0.10, 0.44, 0], [0.58, -0.10, 0.44, 0]]})
def sofa():
    """Three seats, four if they are cousins."""
    c, w = ll.mix("sage", "teal", 0.22), 2.02
    p = [K.slab("base", (w - 0.10, 0.80, 0.17), (0, 0.02, 0.135), K.dim(c, 0.90), "LL_Cloth", r=0.030)]
    for k in (-1, 0, 1):
        p.append(cushion((0.575, 0.62, 0.145), (k * 0.582, -0.075, 0.292), K.vary(c, 0.02), 0.040, puff=0.12))
        b = cushion((0.575, 0.44, 0.150), (0, 0, 0), K.vary(ll.mix(c, "white", 0.06), 0.02), 0.045, puff=0.20)
        p.append(K.place(K.place(b, (0, 0, 0), (90, 0, 0)), (k * 0.582, 0.330, 0.635), (-12, 0, 0)))
    p.append(K.slab("back", (w - 0.06, 0.17, 0.60), (0, 0.375, 0.20), c, "LL_Cloth", r=0.055, rot=(-6, 0, 0), taper=(0.97, 0.80), seg=2))
    p += [K.slab("arm", (0.165, 0.84, 0.46), (s * (w / 2 - 0.085), 0.00, 0.150), c, "LL_Cloth", r=0.055, seg=2, taper=(1, 0.97)) for s in (-1, 1)]
    p += [ll.tube("leg", [(sx * (w / 2 - 0.13), sy * 0.33, 0.150), (sx * (w / 2 - 0.10), sy * 0.365, 0.0)], [0.024, 0.014], WALNUT, sides=8) for sx in (-1, 1) for sy in (-1, 1)]
    p += [pillow((-0.72, 0.075, 0.625), "coral", 0.40, (66, 0, -12)), pillow((0.74, 0.085, 0.615), "loop_yellow", 0.38, (64, 0, 10))]
    throw, vs = ll.mix("loop_cream", "cream", 0.4), []     # a folded throw over one arm
    x0 = w / 2 - 0.085
    prof = [(-0.105, 0.360), (-0.100, 0.590), (-0.055, 0.626), (0.055, 0.626), (0.100, 0.590), (0.108, 0.300)]
    for y in (-0.20, 0.02, 0.24):
        vs += [(x0 + x, y + 0.012 * math.sin(z * 30), z) for x, z in prof]
    n = len(prof)
    t = ll.mesh("throw", vs, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(2) for i in range(n - 1)], throw, "LL_Cloth")
    ll.shade(t, 50)
    K.slice_at(t, "y", [-0.17, -0.14, 0.18, 0.21])
    ll.paint(t, "teal", where=lambda c_, n_: -0.17 < c_.y < -0.14 or 0.18 < c_.y < 0.21)
    p.append(t)
    return done("SM_Sofa", p, 0.88, 1.05)


@K.asset("school", "SM_CoffeeTable", views=[(28, 0.45, 1.15)], ao_distance=0.35, extra={"top_z": 0.40})
def coffee_table():
    """An oval top, a slatted shelf below, last month's magazines."""
    oval = lambda a, b, n=28: [(a * math.copysign(abs(math.cos(t)) ** 0.75, math.cos(t)), b * math.copysign(abs(math.sin(t)) ** 0.75, math.sin(t))) for t in (k * math.tau / n for k in range(n))]
    top = K.plate("top", oval(0.55, 0.30), 0.374, 0.400, OAK, r=0.009, seg=2)
    K.slice_at(top, "x", [-0.36, -0.18, 0, 0.18, 0.36])
    K.crisp(top, 40)
    p = [K.mottle(top, 0.07, 0.20, 5, warm=0.04)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(ll.tube("leg", [(sx * 0.345, sy * 0.170, 0.376), (sx * 0.405, sy * 0.215, 0.0)], [0.020, 0.012], OAK, sides=8))
    p += [K.slab("slat", (0.70, 0.045, 0.012), (0, (k - 2) * 0.066, 0.150), K.vary(OAK, 0.05), r=0.004) for k in range(5)] + [K.slab("bearer", (0.030, 0.375, 0.018), (s * 0.325, 0, 0.132), OAK, r=0.004) for s in (-1, 1)]
    z = 0.1622
    for k, (c, t) in enumerate((("sky", 8), ("coral", -5), ("loop_cream", 12))):
        m = K.slab("magazine", (0.21, 0.28, 0.005), (0.10 + 0.01 * k, 0.0, z + 0.0055 * k), c, "LL_Gloss", r=0, rot=(0, 0, 90 + t))
        p.append(m)
    p.append(K.place(K.place(A.child_art("cat", 0.13, 0.15, tape=False, paper="mint"), (0, 0, 0), (-90, 0, 0)), (0.12, 0.0, z + 0.0170), (0, 0, 102)))
    return done("SM_CoffeeTable", p, 0.90, 1.03)


@K.asset("school", "SM_Bed", views=[(28, 0.45, 1.12), (-40, 0.60, 1.12)], ao_distance=0.45, extra={"top_z": 0.52, "lie": [[0.0, 0.0, 0.54, 0]], "seats": [[0.40, -0.35, 0.53, 90]]})
def bed():
    """A single bed, made in a hurry before school."""
    w, L = 1.02, 2.04
    p = [K.slab("side", (0.030, L - 0.05, 0.150), (s * (w / 2 - 0.015), 0, 0.170), OAK, r=0.008) for s in (-1, 1)] + [K.slab("foot_board", (w, 0.030, 0.230), (0, -L / 2 + 0.015, 0.170), OAK, r=0.010)]
    head = upright("head_board", K.rrect(-w / 2 - 0.02, 0.170, w / 2 + 0.02, 0.960, (0.01, 0.01, 0.13, 0.13), 4), 0.034, OAK, (0, L / 2 + 0.034, 0), r=0.010)
    p.append(K.mottle(head, 0.05, 0.3, 4))
    p += [upright("inlay", K.rrect(-w / 2 + 0.07, 0.56, w / 2 - 0.07, 0.885, 0.085, 4), 0.012, ll.mix("teal", "sage", 0.35), (0, L / 2 + 0.003, 0), mat="LL_Cloth", r=0.005)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(ll.tube("leg", [(sx * (w / 2 - 0.045), sy * (L / 2 - 0.06), 0.20), (sx * (w / 2 - 0.035), sy * (L / 2 - 0.045), 0.0)], [0.028, 0.018], OAK, sides=8))
    p.append(K.slab("base", (w - 0.05, L - 0.05, 0.04), (0, 0, 0.250), K.dim(OAK, 0.6), r=0))
    p.append(K.slab("mattress", (w - 0.075, L - 0.07, 0.235), (0, 0.0, 0.285), ll.mix("white", "sky", 0.10), "LL_Cloth", r=0.055, seg=2))
    # pillow, dented by one head
    o = K.stack("pillow", K.rrect(-0.33, -0.20, 0.33, 0.20, 0.07, 3), [(0.05, 0.0), (0.0, 0.045), (0.055, 0.105), (0.13, 0.120)], "white", "LL_Cloth", angle=80)
    for v in o.data.vertices:
        v.co.z -= 0.032 * math.exp(-((v.co.x / 0.13) ** 2 + (v.co.y / 0.10) ** 2)) * (v.co.z / 0.12)
    o.data.update()
    p.append(K.place(o, (0.0, 0.735, 0.512), (6, 0, 2)))
    # the quilt: draped over both sides, turned down at the top
    rng = random.Random(4)
    top, ys = 0.532, [-0.985, -0.95, -0.70, -0.45, -0.20, 0.05, 0.25, 0.42]
    half = w / 2 + 0.012
    prof = [(-half - 0.012, 0.275), (-half - 0.004, 0.40), (-half + 0.012, top - 0.030), (-half + 0.060, top + 0.004), (-0.26, top + 0.012), (0.0, top + 0.016), (0.26, top + 0.012), (half - 0.060, top + 0.004), (half - 0.012, top - 0.030), (half + 0.004, 0.40), (half + 0.012, 0.275)]
    vs, n = [], len(prof)
    for j, y in enumerate(ys):
        for i, (x, z) in enumerate(prof):
            hem = i in (0, n - 1)
            q = 0.022 * math.sin(y * 9 + i) if hem else 0.0
            up = rng.uniform(-0.004, 0.007) if 2 < i < n - 3 else 0.0
            zz = z + q + up - (0.055 if j == 0 and not hem else 0.0)
            vs.append((x + (0.010 * math.sin(y * 13 + 1) if i in (0, 1, n - 2, n - 1) else 0), y, zz))
    base, stripe = ll.mix("sea", "sky", 0.18), "loop_cream"
    quilt = ll.mesh("quilt", vs, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1)], base, "LL_Cloth")
    K.slice_at(quilt, "y", [-0.78, -0.72, -0.30, -0.24, 0.16, 0.22])
    ll.paint(quilt, stripe, where=lambda c, q: any(a < c.y < a + 0.06 for a in (-0.78, -0.30, 0.16)))
    ll.shade(quilt, 60)
    p.append(quilt)
    fold = [(x * 0.998, 0.42 + dy, z + dz) for dy, dz in ((0.0, 0.004), (0.030, 0.020), (0.0, 0.030), (-0.115, 0.024)) for x, z in prof[1:-1]]
    m = n - 2
    turn = ll.mesh("turn", fold, [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(3) for i in range(m - 1)], "loop_cream", "LL_Cloth")
    turn.data.flip_normals()                               # its top runs back towards the foot of the bed
    ll.shade(turn, 60)
    p.append(turn)
    p.append(pillow((0.22, 0.52, 0.628), "loop_yellow", 0.30, (58, 0, 16)))
    return done("SM_Bed", p, 0.90, 1.03, 0, 0.6)


@K.asset("school", "SM_StudyDesk", views=[(28, 0.30, 1.12), (-30, 0.45, 1.12), (10, 0.35, 2.4, (0.05, 0, 0.95))], ao_distance=0.35, extra={"top_z": 0.74, "chairs": [[0.12, -0.52, 180]], "back": "+Y"})
def study_desk():
    """A teenager's desk against the wall: lamp on, laptop open, exam timetable of coloured notes."""
    w, d, h = 1.24, 0.60, 0.74
    white = ll.mix("cream", "white", 0.5)
    p = [wood_top("top", w, d, 0.026, (0, 0, h - 0.026), OAK, corner=0.025, cells=(7, 3))]
    x = -0.42                                              # drawers on the left
    p += [K.slab("unit", (0.36, 0.52, h - 0.026 - 0.06), (x, 0.02, 0.06), white, r=0.008), K.slab("plinth", (0.32, 0.46, 0.06), (x, 0.02, 0), METAL_LEG, r=0)]
    for k, hh in enumerate((0.260, 0.165, 0.165)):
        p += drawer_front(0.34, hh, (x, -0.243, (0.070, 0.338, 0.511)[k]), (ll.mix("sea", "white", 0.10), ll.mix("sea", "white", 0.28), ll.mix("sea", "white", 0.45))[k], face=-1)
    for y in (-0.24, 0.25):
        p += [ll.tube("leg", [(0.560, y * 0.94, h - 0.026), (0.590, y, 0.0)], [0.021, 0.014], OAK, sides=8)]
    p.append(K.slab("rail", (0.80, 0.020, 0.075), (0.18, 0.255, h - 0.105), OAK, r=0.005))
    # a shelf over the back half with books, a plant and a cup from the school run
    z = 1.13
    p += [K.slab("shelf", (w, 0.24, 0.022), (0, 0.18, z), white, r=0.006), K.slab("back", (w, 0.014, z - h + 0.20), (0, 0.293, h), white, r=0.004)] + [K.slab("side", (0.020, 0.235, z - h + 0.022), (s * (w / 2 - 0.010), 0.180, h), white, r=0.005) for s in (-1, 1)]
    rng = random.Random(12)
    p.append(K.place(A.book_run(-0.58, -0.12, 0, 0.19, rng, (0.17, 0.25), (0.018, 0.042), gap=0.05), (0, 0.285, z + 0.022)))
    p.append(hard_book((0.04, 0.19, z + 0.022), "coral", turn=84))
    p.append(hard_book((0.05, 0.19, z + 0.055), "teal", h=0.026, turn=96))
    p.append(A.pot_plant((0.46, 0.18, z + 0.022), 0.26, "terracotta", "trailing", 3))
    cup = K.lathe("cup", [(0.030, 0), (0.030, 0.010), (0.007, 0.018), (0.007, 0.045), (0.022, 0.055), (0.040, 0.095), (0.036, 0.095), (0, 0.060)], (0.27, 0.17, z + 0.022), "loop_yellow", "LL_Metal", sides=12)
    p.append(cup)
    p += [ll.tube("cup_ear", [(0.27 + s * 0.030, 0.17, z + 0.106), (0.27 + s * 0.056, 0.17, z + 0.100), (0.27 + s * 0.024, 0.17, z + 0.078)], 0.0035, "loop_yellow", "LL_Metal", sides=4) for s in (-1, 1)]
    for k, (sx, sz, c) in enumerate(((-0.16, 0.98, "loop_yellow"), (-0.07, 0.985, "pink"), (0.02, 0.975, "mint"), (-0.155, 0.885, "sky"), (-0.065, 0.89, "loop_yellow"), (0.24, 0.96, "coral"))):
        p.append(K.place(A.sticky(sx, sz, c, turn=(k * 37 % 9) - 4), (0, 0.2855, 0)))
    # lamp: two arms and a cone, lit
    bx, by = 0.47, 0.13
    a, b, c = Vector((bx, by, h + 0.018)), Vector((bx + 0.07, by + 0.06, h + 0.235)), Vector((bx - 0.10, by - 0.10, h + 0.335))
    p += [K.lathe("lamp_base", [(0.072, 0), (0.074, 0.008), (0.066, 0.016), (0.014, 0.022)], (bx, by, h), "coral", "LL_Gloss", sides=16), ll.tube("lamp_arm", [a, b], 0.0055, "steel", "LL_Metal", sides=6), ll.tube("lamp_arm", [b, c], 0.0055, "steel", "LL_Metal", sides=6), ll.sphere("joint", 0.011, tuple(b), "coral", "LL_Gloss", detail=1)]
    shade = [K.lathe("shade", [(0.070, -0.060), (0.072, -0.056), (0.050, -0.004), (0.022, 0.018), (0.014, 0.030), (0, 0.032)], color="coral", mat="LL_Gloss", sides=16), K.lathe("shade_in", [(0.048, -0.006), (0.068, -0.058)], color=ll.mix("cream", "white", 0.5), sides=16)]
    shade[1].data.flip_normals()
    bulb = ll.sphere("bulb", 0.024, (0, 0, -0.030), ll.mix("sun", "white", 0.55), "LL_Emit", detail=1)
    p.append(K.place(ll.join("head", shade + [bulb]), c, (-14, 10, 0)))
    body, scr = laptop((0.10, 0.02, h + 0.0002), 0, glow=ll.mix("sky", "white", 0.35))
    p += [body, pencil_pot((-0.42, 0.10, h + 0.0002), "teal", 4), mug((-0.24, -0.06, h + 0.0002), "sea", turn=-60)]
    p += [exercise_book((-0.45, -0.12, h + 0.0002 + 0.0078 * k), c_, 90 + t) for k, (c_, t) in enumerate((("sage", 4), ("loop_yellow", -7), ("coral", 9)))]
    p.append(ll.tube("pen", [(0.32, -0.16, h + 0.005), (0.40, -0.10, h + 0.005), (0.412, -0.091, h + 0.005)], [0.0045, 0.0045, 0.0012], "sea", "LL_Gloss", sides=6))
    return [done("SM_StudyDesk", p, 0.90, 1.04), scr]


# ---------------------------------------------------------------- preschool, as separate pieces

@K.asset("school", "SM_LowTable", views=[(28, 0.50, 1.15)], ao_distance=0.3, extra={"top_z": 0.50, "chairs": [[0.0, -0.62, 180], [0.62, 0.0, -90], [0.0, 0.62, 0], [-0.62, 0.0, 90]]})
def low_table():
    """The round preschool table on its own, for the game to set."""
    top = ll.mix("cream", "white", 0.45)
    p = [K.lathe("top", [(0.0, 0.0), (0.515, 0.0), (0.545, 0.006), (0.550, 0.014), (0.546, 0.024), (0.535, 0.028), (0.0, 0.028)], (0, 0, 0.472), top, "LL_Gloss", sides=32, colors=[WOOD, WOOD, "teal", "teal", "teal", top]), K.lathe("apron", [(0.40, 0.0), (0.40, 0.055)], (0, 0, 0.418), WOOD, sides=20)]
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p.append(ll.tube("leg", [(math.cos(a) * 0.38, math.sin(a) * 0.38, 0.474), (math.cos(a) * 0.44, math.sin(a) * 0.44, 0.0)], [0.026, 0.018], WOOD, sides=8))
    return done("SM_LowTable", p)


@K.asset("school", "SM_LowChair", views=[(30, 0.40, 1.2), (205, 0.35, 1.2)], ao_distance=0.2, extra={"seat_z": 0.28, "seats": [[0.0, -0.01, 0.28, 0]]})
def low_chair():
    """One preschool chair, seat at 28 cm."""
    return done("SM_LowChair", [tiny_chair("coral")], 0.92, 1.04)
