"""Lab, workshop, lecture, clinic and library furniture, and the small things that sit on tables. Registered by kit_school.py."""
import math
import random

import kit_art as A
import kit_skin as S
import kit_util as K
import ll
from kit_fit import bottle
from kit_school import METAL_LEG, WARM_WHITE, drawer_front, hard_book, laptop, mug, wood_top
from kit_school_early import done, upright
from kit_school_furniture import LAMINATE, OAK, STEEL_LIGHT, WALNUT, bent_shell, cushion, glide, seat_pan
from kit_sets import basin, tap
from mathutils import Matrix, Vector

RESIN = ll.mix("charcoal", "navy", 0.22)
BRASS = ll.mix("orange", "sun", 0.42)


# ---------------------------------------------------------------- laboratory and workshop

@K.asset("school", "SM_LabBench", views=[(28, 0.38, 1.12), (152, 0.45, 1.12)], ao_distance=0.45, extra={"top_z": 0.90, "stand": [[-0.45, 0.66, 0], [0.15, 0.66, 0], [-0.45, -0.66, 180]], "clear": "the left two thirds of the top (x from -0.85 to 0.25)"})
def lab_bench():
    """An island bench: dark resin top, sink at one end, gas and power down the middle."""
    w, d, h = 1.86, 0.80, 0.90
    sx0, sx1, sy0, sy1 = 0.46, 0.82, -0.26, 0.12           # inside the cupboards, which stop at y = 0.15
    p = [K.plate("top", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.03, 3), h - 0.032, h, RESIN, "LL_Gloss", r=0.007, holes=[K.rrect(sx0, sy0, sx1, sy1, 0.05, 3)], seg=2)]
    white = ll.mix("cream", "white", 0.5)
    p += [S.drop(K.slab("carcass", (w - 0.08, 0.50, h - 0.032 - 0.10), (0, -0.10, 0.10), white, r=0.006), lambda c, n: abs(n.z) > 0.9), K.slab("plinth", (w - 0.14, 0.44, 0.10), (0, -0.10, 0), METAL_LEG, r=0)]
    p += [K.slab("end", (0.030, d - 0.06, h - 0.032), (s * (w / 2 - 0.055), 0, 0), white, r=0.006) for s in (-1, 1)]
    n, cw = 4, (w - 0.14) / 4
    for i in range(n):                                     # cupboards and drawers face the front
        x = -(w - 0.14) / 2 + cw * (i + 0.5)
        tone = ll.mix("sage", "white", 0.10 + 0.10 * (i % 2))
        if i == 1:
            for k in range(3):
                p += drawer_front(cw - 0.016, 0.232, (x, -0.352, 0.118 + 0.242 * k), tone, face=-1)
        else:
            p.append(K.slab("door", (cw - 0.016, 0.018, 0.718), (x, -0.359, 0.118), tone, r=0.005))
            hx = x + (cw / 2 - 0.055) * (1 if i in (0, 2) else -1)
            p.append(K.pipe("handle", [(hx, -0.360, 0.60), (hx, -0.392, 0.60), (hx, -0.392, 0.76), (hx, -0.360, 0.76)], 0.0055, "steel", "LL_Metal", 5, bend=0.012, seg=2, caps=False))
    bowl = ll.mesh("bowl", [(sx0, sy0, h - 0.030), (sx1, sy0, h - 0.030), (sx1, sy1, h - 0.030), (sx0, sy1, h - 0.030), (sx0 + 0.03, sy0 + 0.03, h - 0.24), (sx1 - 0.03, sy0 + 0.03, h - 0.24), (sx1 - 0.03, sy1 - 0.03, h - 0.24), (sx0 + 0.03, sy1 - 0.03, h - 0.24)], [(1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4), (4, 5, 6, 7)], K.dim(RESIN, 1.5), "LL_Gloss")
    p.append(K.double(bowl))
    p.append(K.lathe("drain", [(0.026, 0), (0.026, 0.003), (0.010, 0.003), (0, 0.001)], ((sx0 + sx1) / 2, (sy0 + sy1) / 2, h - 0.24), "steel", "LL_Metal", sides=10))
    t = tap((0, 0, 0), 0.30, 0.17)
    t = ll.join("tap", t) if isinstance(t, (list, tuple)) else t
    p.append(K.place(t, ((sx0 + sx1) / 2, 0.195, h)))
    for x in (-0.55, 0.12):                                # gas: two taps on a turret, yellow levers
        p += [K.lathe("turret", [(0.034, 0), (0.034, 0.010), (0.020, 0.018), (0.018, 0.085), (0.024, 0.095), (0.020, 0.110), (0, 0.114)], (x, 0, h), "steel", "LL_Metal", sides=12)]
        for s in (-1, 1):
            p += [ll.tube("nozzle", [(x, 0, h + 0.070), (x, s * 0.055, h + 0.074), (x, s * 0.098, h + 0.070)], [0.010, 0.008, 0.005], "steel", "LL_Metal", sides=7), K.slab("lever", (0.040, 0.011, 0.007), (x + 0.014, s * 0.040, h + 0.086), "loop_yellow", "LL_Gloss", r=0.002)]
    p += [K.slab("power", (0.24, 0.075, 0.062), (-0.215, 0, h), white, "LL_Gloss", r=0.014)] + [K.decal("socket", K.rrect(-0.026, -0.018, 0.026, 0.018, 0.004, 1), (-0.215 + s * 0.055, y * 0.0382, h + 0.033), "charcoal", (90, 0, 0 if y < 0 else 180)) for s in (-1, 1) for y in (-1, 1)]
    # a rack of test tubes and two beakers by the sink, somebody's titration
    rx, ry = 0.31, -0.24
    p += [K.slab("rack", (0.20, 0.060, 0.012), (rx, ry, h + z), OAK, r=0.003) for z in (0.0, 0.055)] + [K.slab("rack_end", (0.010, 0.060, 0.080), (rx + s * 0.095, ry, h), OAK, r=0.003) for s in (-1, 1)]
    for k, c in enumerate(("coral", "loop_yellow", "mint", "sea", "lilac")):
        p.append(K.lathe("tube", [(0.0, 0.0), (0.009, 0.004), (0.011, 0.014), (0.011, 0.055 + 0.008 * (k % 3)), (0.011, 0.120), (0.013, 0.122)], (rx - 0.068 + 0.034 * k, ry, h + 0.010), c, "LL_Gloss", sides=8, colors=[c, c, c, ll.mix("sky", "white", 0.6), "white"]))
    p += [bottle((0.36, 0.25, h), 0.040, 0.105, "sky", kind="beaker", sides=10), bottle((0.255, 0.285, h), 0.044, 0.120, "pink", kind="flask", sides=10)]
    return done("SM_LabBench", p, 0.90, 1.03, 0, 0.9)


def gear(r, teeth, thick, color, at, hub=0.3, mat="LL_Metal", rot=(0, 0, 0), turn=0.0):
    """A spur gear lying flat, with real teeth and no underside."""
    out, h, w = [], r * 0.16, math.tau / teeth
    for k in range(teeth):
        a = turn + w * k
        out += [(q * math.cos(a + w * t), q * math.sin(a + w * t)) for q, t in ((r - h, -0.5), (r, -0.17), (r, 0.17))]
    o = S.drop(K.plate("gear", out, 0, thick, color, mat, r=0, holes=[K.circle(r * hub, 8)]), lambda c, n: n.z < -0.9)
    ll.shade(o, 30)
    return K.place(o, at, rot)


def desk_fan(at, turn=0.0):
    """A table fan with its front guard off, mid-repair."""
    body, blade = ll.mix("sky", "teal", 0.25), ll.mix("mint", "white", 0.35)
    p = [K.lathe("base", [(0.0, 0.0), (0.100, 0.0), (0.106, 0.008), (0.098, 0.024), (0.040, 0.036), (0.022, 0.050), (0.018, 0.150), (0.0, 0.152)], color=body, mat="LL_Gloss", sides=14)]
    p += [K.decal("key", K.rrect(-0.010, -0.007, 0.010, 0.007, 0.002, 1), ((k - 1) * 0.026, -0.072, 0.0300), ("coral", "loop_cream", "loop_cream")[k], (14, 0, 0)) for k in range(3)]
    z, y = 0.235, 0.0
    p.append(K.lathe("motor", [(0.0, -0.050), (0.040, -0.048), (0.056, -0.030), (0.058, 0.030), (0.046, 0.062), (0.020, 0.074), (0.0, 0.075)], (0, y + 0.050, z), body, "LL_Gloss", sides=14, rot=(-90, 0, 0)))
    p.append(ll.tube("neck", [(0, 0.028, 0.140), (0, 0.042, 0.185)], 0.017, body, "LL_Gloss", sides=8, caps=False))
    p.append(K.lathe("coil", [(0.030, 0.0), (0.045, 0.006), (0.045, 0.020), (0.030, 0.026)], (0, y + 0.002, z), ll.mix("orange", "terracotta", 0.5), "LL_Metal", sides=14, rot=(90, 0, 0)))
    for k in range(4):                                     # blades: twisted petals
        vs, n = [], 5
        for i in range(n + 1):
            t = i / n
            r = 0.018 + 0.125 * t
            half = 0.042 * math.sin(math.pi * (0.16 + 0.70 * t)) + 0.004
            for s in (-1, 1):
                a = math.radians(34)
                vs.append((s * half * math.cos(a) + 0.018 * t, -s * half * math.sin(a) * (1 - 0.45 * t), r))
        o = K.double(ll.mesh("blade", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], blade, "LL_Gloss", smooth=True))
        p.append(K.place(K.place(o, (0, 0, 0), (0, 90 * k + 20, 0)), (0, y - 0.052, z)))
    p.append(K.lathe("hub", [(0.026, 0.0), (0.026, 0.026), (0.016, 0.036), (0, 0.038)], (0, y - 0.036, z), blade, "LL_Gloss", sides=12, rot=(90, 0, 0)))
    ring = [(0.158 * math.cos(a), y + 0.004, z + 0.158 * math.sin(a)) for a in (k * math.tau / 24 for k in range(24))]
    p += [ll.tube("guard", ring, 0.0042, "steel", "LL_Metal", sides=4, closed=True), ll.tube("guard", [(0.090 * math.cos(a), y + 0.022, z + 0.090 * math.sin(a)) for a in (k * math.tau / 16 for k in range(16))], 0.0025, "steel", "LL_Metal", sides=3, closed=True)]
    p += [ll.tube("wire", [(0.052 * math.cos(a), y + 0.026, z + 0.052 * math.sin(a)), (0.158 * math.cos(a), y + 0.004, z + 0.158 * math.sin(a))], 0.0018, "steel", "LL_Metal", sides=3, caps=False) for a in (k * math.tau / 16 for k in range(16))]
    return K.place(ll.join("fan", p), at, (0, 0, turn))


def guard_ring(at, r=0.160, rot=(0, 0, 0)):
    """The fan's front guard, waiting on the bench."""
    p = [ll.tube("ring", [(q * math.cos(a), q * math.sin(a), z) for a in (k * math.tau / n for k in range(n))], t, "steel", "LL_Metal", sides=4, closed=True) for q, z, t, n in ((r, 0.004, 0.0042, 24), (r * 0.62, 0.026, 0.0024, 16))]
    p += [ll.tube("wire", [(0.026 * math.cos(a), 0.026 * math.sin(a), 0.034), (r * 0.62 * math.cos(a), r * 0.62 * math.sin(a), 0.027), (r * math.cos(a), r * math.sin(a), 0.004)], 0.0018, "steel", "LL_Metal", sides=3, caps=False) for a in (k * math.tau / 16 for k in range(16))]
    p.append(K.lathe("badge", [(0.030, 0.030), (0.030, 0.036), (0, 0.040)], color="coral", mat="LL_Gloss", sides=12))
    return K.place(ll.join("guard", p), at, rot)


def vice(at, turn=0.0):
    """A cast-iron bench vice with a sliding handle. Jaws open towards -Y."""
    c, dark = ll.mix("sea", "teal", 0.4), ll.mix("steel", "charcoal", 0.4)
    p = [K.slab("foot", (0.14, 0.15, 0.022), (0, 0.02, 0), c, "LL_Gloss", r=0.007), K.slab("body", (0.085, 0.13, 0.060), (0, 0.02, 0.020), c, "LL_Gloss", r=0.016), K.slab("jaw", (0.135, 0.032, 0.060), (0, -0.030, 0.062), c, "LL_Gloss", r=0.010), K.slab("jaw", (0.135, 0.032, 0.060), (0, -0.092, 0.062), c, "LL_Gloss", r=0.010),
         K.slab("slide", (0.050, 0.17, 0.040), (0, -0.095, 0.026), dark, "LL_Metal", r=0.006), K.slab("front", (0.080, 0.036, 0.075), (0, -0.095, 0.022), c, "LL_Gloss", r=0.012)]
    p += [K.slab("plate", (0.120, 0.006, 0.030), (0, y, 0.092), "steel", "LL_Metal", r=0.001) for y in (-0.049, -0.073)]
    p += [ll.tube("screw", [(0, -0.110, 0.046), (0, -0.205, 0.046)], 0.013, "steel", "LL_Metal", sides=8), ll.tube("handle", [(-0.075, -0.190, 0.080), (0.075, -0.190, 0.012)], 0.0055, "steel", "LL_Metal", sides=6), ll.sphere("knob", 0.010, (-0.075, -0.190, 0.080), "steel", "LL_Metal", detail=1), ll.sphere("knob", 0.010, (0.075, -0.190, 0.012), "steel", "LL_Metal", detail=1)]
    return K.place(ll.join("vice", p), at, (0, 0, turn))


@K.asset("school", "SM_Workbench", views=[(26, 0.36, 1.12), (-28, 0.50, 1.12), (12, 0.45, 2.2, (0.10, 0, 1.0))], ao_distance=0.4, extra={"top_z": 0.88, "stand": [[0.05, -0.66, 180]], "back": "+Y"})
def workbench():
    """A fan with its guard off, a gearbox with its lid off, and a pupil about to understand both."""
    w, d, h = 1.76, 0.74, 0.88
    p, rng = [], random.Random(9)
    for k in range(7):                                     # laminated beech top
        p.append(K.slab("plank", (w, d / 7 - 0.002, 0.058), (0, -d / 2 + d / 7 * (k + 0.5), h - 0.058), K.vary(ll.mix("timber", "cream", 0.10), 0.07, rng), r=0.006))
    frame = ll.mix("teal", "navy", 0.25)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p += [K.slab("leg", (0.070, 0.070, h - 0.058), (sx * (w / 2 - 0.10), sy * (d / 2 - 0.075), 0), frame, "LL_Gloss", r=0.010), K.slab("pad", (0.095, 0.095, 0.012), (sx * (w / 2 - 0.10), sy * (d / 2 - 0.075), 0), "charcoal", r=0.003)]
        p += [K.slab("tie", (0.045, d - 0.20, 0.060), (sx * (w / 2 - 0.10), 0, z), frame, "LL_Gloss", r=0.007) for z in (0.14, h - 0.125)]
    p += [K.slab("rail", (w - 0.26, 0.040, 0.065), (0, s * (d / 2 - 0.075), h - 0.127), frame, "LL_Gloss", r=0.007) for s in (-1, 1)]
    p.append(K.slab("shelf", (w - 0.20, d - 0.16, 0.024), (0, 0, 0.200), ll.mix("timber", "warm_grey", 0.25), r=0.005))
    # under the bench: drawers and two tool boxes
    p.append(K.slab("unit", (0.42, 0.52, 0.44), (-0.48, -0.01, 0.300), frame, "LL_Gloss", r=0.008))
    for k in range(3):
        p += drawer_front(0.40, 0.128, (-0.48, -0.275, 0.314 + 0.138 * k), ll.mix(frame, "white", 0.12), face=-1)
    p += [K.slab("toolbox", (0.44, 0.22, 0.17), (0.10, -0.02, 0.224), "coral", "LL_Gloss", r=0.014), K.slab("toolbox_lid", (0.45, 0.23, 0.050), (0.10, -0.02, 0.388), K.dim("coral", 0.85), "LL_Gloss", r=0.014), K.pipe("toolbox_grip", [(0.00, -0.02, 0.432), (0.00, -0.02, 0.475), (0.20, -0.02, 0.475), (0.20, -0.02, 0.432)], 0.008, "charcoal", "LL_Gloss", 6, bend=0.02, seg=2)]
    p += [K.slab("crate", (0.34, 0.36, 0.16), (0.56, 0.02, 0.224), "loop_yellow", "LL_Gloss", r=0.012), K.slab("crate_in", (0.30, 0.32, 0.004), (0.56, 0.02, 0.3835), K.dim("charcoal", 0.8), r=0)]
    p += [ll.tube("stock", [(0.44 + 0.055 * k, -0.10 + 0.03 * k, 0.38), (0.47 + 0.05 * k, 0.12, 0.47 + 0.02 * (k % 3))], 0.013, ("steel", BRASS, "steel", "charcoal", "steel")[k], "LL_Metal", sides=6) for k in range(5)]
    # back rail with hand tools in a row
    y = d / 2 - 0.020
    p += [K.slab("back", (w, 0.022, 0.27), (0, y, h), OAK, r=0.006), K.slab("holder", (0.92, 0.050, 0.020), (0.28, y - 0.034, h + 0.175), ll.mix("timber_dark", "timber", 0.4), r=0.004)]
    for k, c in enumerate(("coral", "loop_yellow", "sea", "sage", "coral", "loop_yellow", "teal")):
        x = -0.10 + 0.075 * k
        p += [ll.tube("driver", [(x, y - 0.036, h + 0.105 - 0.008 * (k % 3)), (x, y - 0.036, h + 0.185)], 0.0040, "steel", "LL_Metal", sides=5), K.lathe("grip", [(0.007, 0), (0.0125, 0.012), (0.0110, 0.045), (0.0125, 0.070), (0, 0.080)], (x, y - 0.036, h + 0.187), c, "LL_Gloss", sides=7)]
    for k in range(3):
        x = 0.48 + 0.10 * k
        p.append(K.place(K.plate("spanner", K.round_poly([(-0.008, 0.02), (-0.018, 0.0), (-0.012, -0.018), (-0.005, -0.006), (0.005, -0.006), (0.012, -0.018), (0.018, 0.0), (0.008, 0.02), (0.0075, 0.150 - 0.02 * k), (0.013, 0.165 - 0.02 * k), (0.0, 0.182 - 0.02 * k), (-0.013, 0.165 - 0.02 * k), (-0.0075, 0.150 - 0.02 * k)], 0.003, 1), 0, 0.005, "steel", "LL_Metal", r=0, rot=(90, 0, 0)), (x, y - 0.0125, h + 0.045)))
    p.append(vice((-0.70, -0.235, h), 0))
    p.append(desk_fan((0.46, 0.02, h), 16))
    p.append(guard_ring((0.72, -0.20, h + 0.002)))
    # the gearbox: a cast housing cut open, three gears in mesh
    gx, gy, house = -0.14, 0.06, ll.mix("steel", "white", 0.12)
    out, hole = K.rrect(-0.165, -0.095, 0.165, 0.095, 0.045, 3), K.rrect(-0.150, -0.080, 0.150, 0.080, 0.034, 3)
    b = [K.plate("housing", out, 0.0, 0.115, house, "LL_Metal", r=0.005, holes=[hole]), K.plate("housing_floor", K.rrect(-0.155, -0.085, 0.155, 0.085, 0.04, 2), 0.004, 0.014, K.dim(house, 0.7), "LL_Metal", r=0)]
    b += [K.lathe("ear", [(0.015, 0), (0.015, 0.115), (0.006, 0.116), (0, 0.108)], (sx * 0.150, sy * 0.100, 0), house, "LL_Metal", sides=8) for sx in (-1, 1) for sy in (-1, 1)]
    for x, yy, r, teeth, z, c, turn in ((-0.088, 0.0, 0.058, 16, 0.070, BRASS, 0.0), (0.004, 0.018, 0.038, 11, 0.070, "steel", 0.16), (0.090, -0.004, 0.054, 15, 0.070, BRASS, 0.12)):
        b += [gear(r, teeth, 0.022, c, (x, yy, z), 0.22, turn=turn), ll.tube("shaft", [(x, yy, 0.014), (x, yy, 0.128)], r * 0.21, "steel", "LL_Metal", sides=8)]
    b.append(gear(0.030, 10, 0.020, "steel", (-0.088, 0.0, 0.094), 0.25))
    p.append(K.place(ll.join("gearbox", b), (gx, gy, h), (0, 0, -9)))
    lid = K.plate("lid", K.rrect(-0.165, -0.095, 0.165, 0.095, 0.045, 3), 0, 0.012, house, "LL_Metal", r=0.004, holes=[K.circle(0.014, 8, (-0.088, 0)), K.circle(0.014, 8, (0.090, 0))])
    p.append(K.place(lid, (-0.40, 0.215, h + 0.004), (62, 0, 10)))
    p += [gear(0.034, 12, 0.014, BRASS, (0.12, -0.17, h + 0.0005)), K.lathe("dish", [(0.040, 0), (0.046, 0.016), (0.041, 0.016), (0, 0.004)], (-0.33, -0.17, h), "coral", "LL_Gloss", sides=14)]
    p += [ll.cylinder("nut", 0.0055, 0.006, (-0.33 + 0.018 * math.cos(k * 2.4) * (k % 3) / 2, -0.17 + 0.018 * math.sin(k * 2.4) * (k % 3) / 2, h + 0.006), "steel", "LL_Metal", sides=6) for k in range(6)]
    # a multimeter with its leads, a rag, a screwdriver
    m = [K.slab("meter", (0.078, 0.150, 0.034), (0, 0, 0), "loop_yellow", "LL_Gloss", r=0.009), K.decal("face", K.rrect(-0.030, -0.066, 0.030, 0.064, 0.005, 1), (0, 0, 0.0345), "charcoal", (0, 0, 0), "LL_Gloss"), K.decal("lcd", K.rrect(-0.024, 0.024, 0.024, 0.054, 0.003, 1), (0, 0, 0.0350), "mint", (0, 0, 0), "LL_Emit"), K.lathe("dial", [(0.018, 0), (0.016, 0.006), (0, 0.007)], (0, -0.012, 0.0345), "steel", "LL_Gloss", sides=12)]
    p.append(K.place(ll.join("meter", m), (0.24, -0.235, h), (0, 0, 24)))
    for c, a, e in (("red", (0.205, -0.290, 0.02), (0.05, -0.285, 0.006)), ("charcoal", (0.235, -0.305, 0.02), (0.08, -0.325, 0.006))):
        q = [Vector(a) + Vector((0, 0, h)), Vector(((a[0] + e[0]) / 2, a[1] - 0.030, h + 0.004)), Vector(e) + Vector((0, 0, h))]
        p.append(ll.tube("lead", K.spline(q, 4), 0.0028, c, "LL_Gloss", sides=4))
        p.append(ll.tube("probe", [q[2], q[2] + Vector((-0.060, 0.012, 0.0)), q[2] + Vector((-0.080, 0.016, -0.002))], [0.0055, 0.0045, 0.001], c, "LL_Gloss", sides=6))
    p += [ll.tube("bit", [(-0.52, -0.02, h + 0.011), (-0.44, -0.06, h + 0.007)], 0.004, "steel", "LL_Metal", sides=5), ll.tube("bit_grip", [(-0.595, 0.018, h + 0.013), (-0.585, 0.013, h + 0.013), (-0.525, -0.018, h + 0.012), (-0.518, -0.021, h + 0.011)], [0.008, 0.013, 0.013, 0.006], "sage", "LL_Gloss", sides=8)]
    return done("SM_Workbench", p, 0.88, 1.03, 0, 0.9)


# ---------------------------------------------------------------- lecture hall, clinic, library

@K.asset("school", "SM_LectureSeats_4", views=[(28, 0.32, 1.12), (205, 0.38, 1.12)], ao_distance=0.4, extra={"seat_z": 0.45, "seats": [[round((i - 1.5) * 0.57, 3), -0.03, 0.45, 0] for i in range(4)], "repeat": {"axis": "x", "length": 2.28}, "row_pitch_y": 0.95})
def lecture_seats():
    """Four tip-up seats sharing five arms, each with a writing board folded at its side."""
    cloth, pitch = ll.mix("teal", "navy", 0.22), 0.57
    p, dark = [], ll.mix("charcoal", "steel", 0.15)
    for i in range(4):
        x = (i - 1.5) * pitch
        c = K.vary(cloth, 0.03)
        p.append(K.slab("seat_shell", (0.47, 0.44, 0.022), (x, -0.030, 0.375), WALNUT, r=0.009))
        s = cushion((0.46, 0.43, 0.062), (x, -0.030, 0.396), c, 0.030, puff=0.0)
        for v in s.data.vertices:
            v.co.z -= 0.022 * max(0.0, (-0.12 - v.co.y) / 0.13) ** 2
        s.data.update()
        p.append(K.crisp(s, 70))
        p.append(bent_shell(0.50, 0.50, 0.016, 0.030, WALNUT, (x, 0.245, 0.420), -13, (0.03, 0.03, 0.09, 0.09), "LL_Paint", cuts=4))
        p.append(bent_shell(0.45, 0.42, 0.045, 0.030, c, (x, 0.240, 0.455), -13, (0.05, 0.05, 0.08, 0.08), "LL_Cloth", belly=0.012, cuts=4))
    for k in range(5):
        x = (k - 2) * pitch
        p += [K.slab("post", (0.048, 0.080, 0.55), (x, 0.12, 0.018), dark, "LL_Gloss", r=0.010), K.slab("base", (0.060, 0.30, 0.020), (x, 0.08, 0), dark, "LL_Gloss", r=0.006), K.slab("arm", (0.058, 0.33, 0.030), (x, 0.005, 0.630), WALNUT, r=0.011), K.slab("arm_post", (0.040, 0.065, 0.10), (x, 0.115, 0.540), dark, "LL_Gloss", r=0.008)]
        if k:
            t = K.plate("tablet", K.round_poly([(-0.12, 0.0), (0.12, 0.0), (0.145, 0.24), (-0.10, 0.27)], 0.04, 2), 0, 0.014, OAK, r=0.004)
            p.append(K.place(t, (x - 0.044, 0.08, 0.340), (90, 0, 90)))
    p.append(K.slab("beam", (4 * pitch - 0.06, 0.055, 0.050), (0, 0.13, 0.335), dark, "LL_Gloss", r=0.010))
    return done("SM_LectureSeats_4", p, 0.88, 1.04)


@K.asset("school", "SM_Lectern", views=[(26, 0.22, 1.12), (200, 0.35, 1.15)], ao_distance=0.35, extra={"top_z": 1.06, "top_slope_deg": 14, "stand": [[0.0, 0.58, 0]]})
def lectern():
    """Where people are nervous first and wise later. A brass loop on the front, a glass of water at the back."""
    panel = ll.mix("teal", "loop_green", 0.40)
    # the body's top follows the slope of the reading board
    body = K.profile_x("body", [(-0.190, 0.040), (0.150, 0.040), (0.165, 0.996), (-0.205, 1.088)], -0.26, 0.26, WALNUT, r=0.010)
    p = [K.slab("base", (0.62, 0.48, 0.045), (0, 0, 0), WALNUT, r=0.012), K.slice_at(body, "z", [0.12, 0.35, 0.60, 0.85])]
    K.mottle(p[1], 0.06, 0.25, 6)
    face = upright("face", K.rrect(-0.225, 0.10, 0.225, 0.90, 0.030, 3), 0.014, panel, (0, 0, 0), r=0.004)
    p.append(K.place(face, (0, -0.1945, 0.0), (1.05, 0, 0)))
    p.append(K.place(K.lathe("loop", [(0.098, 0.0), (0.098, 0.006), (0.094, 0.009), (0.078, 0.009), (0.074, 0.006), (0.074, 0.0)], color=BRASS, mat="LL_Metal", sides=32), (0, -0.2175, 0.585), (91, 0, 0)))
    a = -0.05
    p += [K.lathe("stop", [(0.013, 0.0), (0.013, 0.010), (0, 0.012)], (0.086 * math.cos(a), -0.2175, 0.585 + 0.086 * math.sin(a)), "loop_cream", "LL_Metal", sides=10, rot=(91, 0, 0))]
    top = K.plate("top", K.rrect(-0.33, -0.25, 0.33, 0.25, 0.030, 3), 0, 0.024, WALNUT, r=0.007, seg=2)
    p.append(K.place(ll.join("top", [top, K.slab("lip", (0.60, 0.014, 0.022), (0, 0.238, 0.022), WALNUT, r=0.004)]), (0, 0.0, 1.035), (-14, 0, 0)))
    slope = Matrix.Translation((0, 0, 1.035)) @ Matrix.Rotation(math.radians(-14), 4, "X")
    sheet = []
    for x, y, t, tone in ((-0.095, 0.045, 3, WARM_WHITE), (0.105, 0.050, -4, WARM_WHITE)):
        q = [K.decal("page", K.rrect(-0.095, -0.130, 0.095, 0.130, 0.003, 1), (0, 0, 0.0250), tone, (0, 0, 0))]
        q += [K.decal("line", K.rrect(-0.075, 0, 0.075 - 0.030 * ((k * 5) % 3) * 0.5, 0.0040, 0), (0, 0.095 - 0.026 * k, 0.0256), ll.mix("steel", "navy", 0.3), (0, 0, 0)) for k in range(7)]
        o = K.place(ll.join("page", q), (0, 0, 0), (0, 0, 180 + t))
        sheet.append(K.place(o, (x, y, 0)))
    pages = ll.join("pages", sheet)
    pages.data.transform(slope)
    p.append(pages)
    p.append(K.slab("shelf", (0.50, 0.12, 0.018), (0, 0.205, 0.62), WALNUT, r=0.004))
    p.append(K.lathe("glass", [(0.026, 0), (0.030, 0.060), (0.030, 0.095), (0.027, 0.095), (0.026, 0.062), (0, 0.060)], (0.15, 0.215, 0.638), ll.mix("sky", "white", 0.4), "LL_Gloss", sides=12))
    p.append(ll.tube("mic", K.spline([slope @ Vector((-0.02, -0.215, 0.024)), slope @ Vector((-0.02, -0.225, 0.17)), slope @ Vector((-0.015, -0.13, 0.30)), slope @ Vector((-0.010, -0.02, 0.33))], 3), 0.0055, "charcoal", "LL_Gloss", sides=6))
    p.append(ll.tube("mic_head", [slope @ Vector((-0.012, -0.045, 0.3265)), slope @ Vector((-0.010, -0.018, 0.331)), slope @ Vector((-0.008, 0.028, 0.337)), slope @ Vector((-0.007, 0.040, 0.338))], [0.010, 0.017, 0.017, 0.007], "charcoal", "LL_Cloth", sides=8))
    p.append(ll.tube("light_arm", K.spline([slope @ Vector((0.24, -0.215, 0.024)), slope @ Vector((0.24, -0.220, 0.14)), slope @ Vector((0.19, -0.15, 0.20))], 3), 0.0045, BRASS, "LL_Metal", sides=5))
    lamp = [K.lathe("lamp", [(0, -0.095), (0.020, -0.095), (0.022, -0.090), (0.022, 0.090), (0.020, 0.095), (0, 0.095)], color=BRASS, mat="LL_Metal", sides=12), K.decal("lit", K.rrect(-0.080, -0.010, 0.080, 0.010, 0.008, 1), (0, 0, 0), ll.mix("sun", "white", 0.6), (0, 0, 0), "LL_Emit")]
    K.place(lamp[0], (0, 0, 0), (0, 90, 0))
    K.place(lamp[1], (0, 0, -0.0225), (180, 0, 0))
    o = ll.join("lamp", lamp)
    o.data.transform(slope @ Matrix.Translation((0.10, -0.135, 0.205)))
    p.append(o)
    return done("SM_Lectern", p, 0.88, 1.04, 0, 1.1)


@K.asset("school", "SM_ClinicChair_Row", views=[(26, 0.30, 1.12), (205, 0.35, 1.12)], ao_distance=0.35, extra={"seat_z": 0.44, "seats": [[-0.84, -0.02, 0.44, 0], [-0.28, -0.02, 0.44, 0], [0.28, -0.02, 0.44, 0]]})
def clinic_chairs():
    """Three linked seats and a table for the magazines nobody reads."""
    p, c = [], ll.mix("mint", "teal", 0.45)
    for x in (-0.84, -0.28, 0.28):
        p += [seat_pan(0.48, 0.45, 0.440, c, at=(x, -0.02)), bent_shell(0.48, 0.36, 0.014, 0.050, c, (x, 0.215, 0.470), -13, (0.05, 0.05, 0.10, 0.10), holes=[K.rrect(-0.075, 0.045, 0.075, 0.072, 0.013, 2)])]
        p += [K.pipe("bracket", [(x + s * 0.12, 0.02, 0.375), (x + s * 0.12, 0.225, 0.395), (x + s * 0.12, 0.275, 0.62)], 0.0135, STEEL_LIGHT, "LL_Metal", 6, bend=0.05, seg=2) for s in (-1, 1)]
        p.append(K.slab("plate", (0.30, 0.26, 0.012), (x, -0.01, 0.398), STEEL_LIGHT, "LL_Metal", r=0.003))
    p.append(K.slab("beam", (2.02, 0.070, 0.045), (0, 0.03, 0.340), STEEL_LIGHT, "LL_Metal", r=0.010))
    for x in (-0.56, 0.56):
        p += [K.slab("leg", (0.050, 0.060, 0.300), (x, 0.03, 0.042), STEEL_LIGHT, "LL_Metal", r=0.010), K.slab("foot", (0.052, 0.50, 0.030), (x, 0.0, 0.012), STEEL_LIGHT, "LL_Metal", r=0.010)] + [glide(x, y, 0.020) for y in (-0.22, 0.22)]
    p += [K.plate("table", K.rrect(0.61, -0.24, 1.07, 0.21, 0.06, 3), 0.386, 0.408, OAK, r=0.007), K.slab("table_plate", (0.24, 0.18, 0.016), (0.84, 0.02, 0.372), STEEL_LIGHT, "LL_Metal", r=0.003)]
    for k, (m, t) in enumerate((("sky", 12), ("coral", -8))):
        p.append(K.slab("magazine", (0.20, 0.27, 0.005), (0.80, -0.02, 0.4085 + 0.0055 * k), m, "LL_Gloss", r=0, rot=(0, 0, t)))
    p.append(A.pot_plant((0.97, 0.11, 0.408), 0.24, "loop_cream", "strap", 7))
    return done("SM_ClinicChair_Row", p, 0.90, 1.04)


@K.asset("school", "SM_LibraryTable", views=[(28, 0.40, 1.12), (0, 0.18, 1.15)], ao_distance=0.45, extra={"top_z": 0.74, "chairs": [[x, y, 180 if y < 0 else 0] for y in (-0.72, 0.72) for x in (-0.62, 0.0, 0.62)]})
def library_table():
    """Six places, three reading lamps, and the kind of quiet that helps."""
    w, d, h = 2.10, 1.10, 0.74
    p = [wood_top("top", w, d, 0.034, (0, 0, h - 0.034), WALNUT, corner=0.035, cells=(8, 5), amount=0.08)]
    p.append(K.decal("inlay", K.rrect(-w / 2 + 0.06, -0.115, w / 2 - 0.06, 0.115, 0.03, 2), (0, 0, h + 0.0006), ll.mix("loop_green", "leaf_dark", 0.35), (0, 0, 0), "LL_Cloth"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(K.slab("leg", (0.075, 0.075, h - 0.034), (sx * (w / 2 - 0.080), sy * (d / 2 - 0.080), 0), WALNUT, r=0.010, cuts=(0.12, 0.85)))
        p.append(K.slab("apron", (0.026, d - 0.235, 0.085), (sx * (w / 2 - 0.080), 0, h - 0.119), K.dim(WALNUT, 0.9), r=0.005))
    p += [K.slab("apron", (w - 0.235, 0.026, 0.085), (0, s * (d / 2 - 0.080), h - 0.119), K.dim(WALNUT, 0.9), r=0.005) for s in (-1, 1)] + [K.slab("stretcher", (w - 0.18, 0.050, 0.036), (0, 0, 0.12), WALNUT, r=0.008)] + [K.slab("stretcher", (0.036, d - 0.18, 0.050), (s * (w / 2 - 0.080), 0, 0.112), WALNUT, r=0.008) for s in (-1, 1)]
    green, glow = ll.mix("loop_green", "leaf_dark", 0.15), ll.mix("sun", "white", 0.50)
    for x in (-0.62, 0.0, 0.62):                           # banker's lamps, simplified
        p += [K.lathe("lamp_base", [(0.070, 0), (0.072, 0.008), (0.060, 0.016), (0.014, 0.024), (0.0085, 0.040), (0.0085, 0.275), (0.0, 0.277)], (x, 0, h), BRASS, "LL_Metal", sides=14)]
        arc = [(0.075 * math.cos(math.radians(q)), 0.058 * math.sin(math.radians(q))) for q in (0, 30, 60, 90, 120, 150, 180)]
        sh = K.loft("shade", [[(x + sx, y, h + 0.262 + z) for y, z in arc] + [(x + sx, y * 0.92, h + 0.262 + z * 0.90 - 0.001) for y, z in arc[::-1]] for sx in (-0.135, -0.05, 0.05, 0.135)], green, "LL_Gloss", angle=40)
        ll.paint(sh, ll.mix("cream", "white", 0.6), where=lambda c, n: n.z < -0.05 and abs(n.x) < 0.5)
        p.append(sh)
        p.append(K.slab("tube", (0.21, 0.030, 0.020), (x, 0, h + 0.268), glow, "LL_Emit", r=0.007))
        p.append(ll.sphere("finial", 0.011, (x, 0, h + 0.327), BRASS, "LL_Metal", detail=1))
    for x in (-0.31, 0.31):
        p += [K.slab("power", (0.15, 0.060, 0.042), (x, 0, h), "charcoal", "LL_Gloss", r=0.010)]
    return done("SM_LibraryTable", p, 0.88, 1.04, 0, 0.75)


# ---------------------------------------------------------------- on the table

@K.asset("school", "SM_LaptopOpen", views=[(26, 0.45, 1.2), (200, 0.35, 1.2)], ao_distance=0.10, extra={"used_from": "-Y"})
def laptop_open():
    """The screen is its own object, for the game to draw on."""
    body, scr = laptop(open_deg=110, glow=ll.mix("sky", "white", 0.25))
    ring = K.lathe("loop", [(0.020, 0.0), (0.020, 0.0008), (0.015, 0.0008), (0.015, 0.0)], color="loop_yellow", mat="LL_Gloss", sides=24)
    K.place(ring, (0, 0, -0.0070), (180, 0, 0))            # on the back of the lid, turned with it about the hinge
    ring.data.transform(Matrix.Translation((0, 0.106, 0.012)) @ Matrix.Rotation(math.radians(70), 4, "X") @ Matrix.Translation((0, 0.108, 0)))
    return [done("SM_LaptopOpen", [body, ring], 0.94, 1.02), scr]


@K.asset("school", "SM_BookPile_A", views=[(30, 0.45, 1.2)], ao_distance=0.10, extra={"top_z": 0.163})
def book_pile_a():
    """Five textbooks, more or less square, with a ribbon marking the hard chapter."""
    p, z = [], 0.0
    for k, (c, w, d, h, t, b) in enumerate((("navy", 0.205, 0.275, 0.040, 3, "loop_yellow"), ("coral", 0.195, 0.262, 0.034, -4, "loop_cream"), ("sage", 0.200, 0.255, 0.030, 5, None), ("loop_yellow", 0.178, 0.245, 0.036, -7, "coral"), ("sea", 0.165, 0.225, 0.023, 9, None))):
        p.append(hard_book((0.004 * (k % 2), 0.003 * k, z), c, w, d, h, t, band=b))
        z += h
    p.append(K.double(ll.mesh("ribbon", [(0.012, -0.108, 0.118), (0.020, -0.108, 0.118), (0.024, -0.150, 0.100), (0.016, -0.150, 0.100), (0.022, -0.152, 0.062), (0.014, -0.150, 0.066)], [(0, 1, 2, 3), (3, 2, 4, 5)], "red", "LL_Cloth")))
    return done("SM_BookPile_A", p, 0.92, 1.04)


@K.asset("school", "SM_BookPile_B", views=[(30, 0.45, 1.2), (200, 0.45, 1.2)], ao_distance=0.10, extra={"top_z": 0.215})
def book_pile_b():
    """The leaning kind: revision week, with somebody's glasses on top."""
    p, z = [], 0.0
    tones = (("plum", 0.21, 0.28, 0.046, -6), ("teal", 0.20, 0.27, 0.028, 12), ("loop_cream", 0.19, 0.25, 0.036, -16), ("terracotta", 0.20, 0.26, 0.024, 6), ("lilac", 0.165, 0.225, 0.030, 31), ("loop_green", 0.175, 0.24, 0.026, -11), ("orange", 0.150, 0.210, 0.019, 17))
    for k, (c, w, d, h, t) in enumerate(tones):
        p.append(hard_book((0.0052 * k, -0.0035 * k + 0.006 * (k % 2), z), c, w, d, h, t, band="loop_yellow" if k in (0, 3) else None))
        z += h + 0.0002
    # glasses, folded
    at = Matrix.Translation((0.028, -0.030, z + 0.017)) @ Matrix.Rotation(math.radians(24), 4, "Z")
    for s in (-1, 1):
        ring = [at @ Vector((s * 0.031 + 0.024 * math.cos(a), 0.0, 0.016 * math.sin(a))) for a in (k * math.tau / 12 for k in range(12))]
        p.append(ll.tube("rim", ring, 0.0022, "charcoal", "LL_Gloss", sides=4, closed=True))
        p.append(ll.tube("temple", [at @ Vector((s * 0.055, 0.0, 0.006)), at @ Vector((s * 0.057, 0.045, 0.002)), at @ Vector((s * 0.052, 0.105, -0.014))], 0.0020, "charcoal", "LL_Gloss", sides=4))
    p.append(ll.tube("bridge", [at @ Vector((-0.008, 0, 0.003)), at @ Vector((0, 0, 0.007)), at @ Vector((0.008, 0, 0.003))], 0.0020, "charcoal", "LL_Gloss", sides=4, caps=False))
    return done("SM_BookPile_B", p, 0.92, 1.04)


@K.asset("school", "SM_Worksheets", views=[(24, 0.75, 1.2)], ao_distance=0.05, extra={"used_from": "-Y"})
def worksheets():
    """A spread of worksheets: sums as boxes, a graph, a circuit, a gold star. Lines and shapes only, no words."""
    p, ink = [], ll.mix("navy", "steel", 0.35)

    def sheet(x, y, t, z, paper, marks):
        q = [K.decal("sheet", K.rrect(-0.105, -0.1485, 0.105, 0.1485, 0.002, 1), (0, 0, 0), paper, (0, 0, 0))]
        for k, (kind, pts, w, c) in enumerate(marks):
            q.append(K.ribbon("ink", pts, w, (0, 0, 0.0006 + 0.00012 * k), c, (0, 0, 0)) if kind == "line" else K.decal("fill", pts, (0, 0, 0.0006 + 0.00012 * k), c, (0, 0, 0)))
        p.append(K.place(ll.join("sheet", q), (x, y, z), (0, 0, t)))
    rule = lambda y, a=-0.085, b=0.085: ("fill", K.rrect(a, y, b, y + 0.0024, 0), 0, ll.mix(ink, "white", 0.35))
    head = lambda c: ("fill", K.rrect(-0.085, 0.118, 0.085, 0.134, 0.004, 1), 0, c)
    square = lambda x, y, s: ("line", K.rrect(x, y, x + s, y + s, 0.002, 1) + [(x, y + 0.002)], 0.0016, ink)
    sheet(-0.150, 0.070, 14, 0.0004, ll.mix("mint", "white", 0.62), [head("teal")] + [rule(0.09 - 0.022 * k, b=0.085 - 0.03 * (k % 3)) for k in range(9)])
    sheet(0.160, 0.085, -11, 0.0008, ll.mix("sun", "white", 0.70), [head("coral"), ("line", [(-0.07, -0.10), (-0.07, 0.08)], 0.002, ink), ("line", [(-0.07, -0.10), (0.08, -0.10)], 0.002, ink), ("line", [(-0.07, -0.08), (-0.03, -0.055), (0.01, 0.0), (0.05, 0.030), (0.075, 0.066)], 0.003, "coral")] + [("fill", K.circle(0.0045, 7, q), 0, "sea") for q in ((-0.03, -0.055), (0.01, 0.0), (0.05, 0.030))])
    sheet(0.0, -0.020, -3, 0.0014, WARM_WHITE, [head("sea")] + [square(-0.080 + 0.062 * i, 0.052 - 0.055 * j, 0.040) for j in range(3) for i in range(3)] + [("line", [(-0.074, 0.070), (-0.066, 0.060), (-0.048, 0.088)], 0.0035, "leaf"), ("line", [(-0.012, 0.070), (-0.004, 0.060), (0.014, 0.088)], 0.0035, "leaf"), ("line", [(0.050, 0.015), (0.058, 0.005), (0.076, 0.033)], 0.0035, "leaf")])
    sheet(0.075, -0.125, 21, 0.0022, ll.mix("sky", "white", 0.66), [head("loop_yellow"), rule(0.09), rule(0.068, b=0.05), ("line", [(-0.06, -0.09), (-0.06, 0.02), (0.06, 0.02), (0.06, -0.09), (0.012, -0.09)], 0.0022, ink), ("line", [(-0.012, -0.09), (-0.06, -0.09)], 0.0022, ink), ("line", [(-0.012, -0.105), (-0.012, -0.075)], 0.0028, ink), ("line", [(0.012, -0.098), (0.012, -0.082)], 0.0040, ink), ("line", K.circle(0.018, 12, (0.0, 0.02)) + [(0.018, 0.02)], 0.0020, "coral")])
    p.append(K.decal("star", A.star(0.020), (0.0, 0.0, 0.0030), "loop_yellow", (0, 0, 14)))
    K.place(p[-1], (-0.055, -0.135, 0))
    a, b = Vector((-0.215, -0.160, 0.0052)), Vector((-0.060, -0.075, 0.0052))
    d = (b - a).normalized()
    p += [ll.tube("pencil", [a, b], 0.0040, "loop_yellow", "LL_Gloss", sides=6), ll.tube("wood", [b, b + d * 0.016], [0.0040, 0.0010], "timber", sides=6), ll.tube("lead", [b + d * 0.013, b + d * 0.018], [0.0016, 0.0003], "charcoal", sides=5), ll.tube("ferrule", [a - d * 0.010, a], 0.0043, "steel", "LL_Metal", sides=6), ll.tube("eraser", [a - d * 0.020, a - d * 0.010], 0.0040, "pink", sides=6)]
    p.append(K.slab("rubber", (0.045, 0.022, 0.012), (-0.170, -0.090, 0.0010), "white", "LL_Cloth", r=0.003, rot=(0, 0, -30)))
    p.append(K.slab("sleeve", (0.028, 0.0228, 0.0128), (-0.177, -0.086, 0.0006), "sea", r=0.003, rot=(0, 0, -30)))
    return done("SM_Worksheets", p, 0.97, 1.0)


@K.asset("school", "SM_Mug", views=[(30, 0.40, 1.3)], ao_distance=0.06, extra={"handle": "+X"})
def mug_alone():
    """The good mug, with the loop on it."""
    c = "loop_green"
    o = mug((0, 0, 0), c, r=0.042, h=0.096, sides=28, fine=True)
    band = K.lathe("band", [(0.0424, 0.030), (0.0426, 0.0305), (0.0426, 0.0375), (0.0424, 0.038)], color="loop_yellow", mat="LL_Gloss", sides=28)
    return done("SM_Mug", [o, band], 0.92, 1.03)


def slate(w, d, h, r, shell, inset, glow):
    """A phone or tablet lying on its back, top edge towards +Y. Returns (body parts, screen)."""
    p = [K.plate("shell", K.rrect(-w / 2, -d / 2, w / 2, d / 2, r, 5), 0, h, shell, "LL_Metal", r=h * 0.28, seg=2), K.decal("glass", K.rrect(-w / 2 + 0.0012, -d / 2 + 0.0012, w / 2 - 0.0012, d / 2 - 0.0012, r - 0.001, 5), (0, 0, h + 0.0002), "22242A", (0, 0, 0), "LL_Gloss")]
    p.append(K.decal("eye", K.circle(0.0016, 8, (0, d / 2 - inset * 0.55)), (0, 0, h + 0.0009), ll.mix("navy", "sea", 0.4), (0, 0, 0), "LL_Gloss"))
    p.append(K.slab("button", (0.0016, d * 0.10, h * 0.35), (w / 2 + 0.0003, d * 0.18, h * 0.32), K.dim(shell, 0.8), "LL_Metal", r=0.0004))
    q = K.rrect(-w / 2 + inset, -d / 2 + inset, w / 2 - inset, d / 2 - inset, max(0.002, r - inset), 4)
    scr = K.place(S.FLAT.sheet("screen", q, color=glow, mat="LL_Screen", uv=True), (0, 0, h + 0.0006), (-90, 0, 0))
    return p, K.pivot(scr, (0, 0, h + 0.0006), "screen")


@K.asset("school", "SM_Phone", views=[(24, 0.65, 1.25), (200, 0.30, 1.25)], ao_distance=0.02, extra={"screen_faces": "+Z", "used_from": "-Y"})
def phone():
    """Lies on its back; turn it to put it in a hand."""
    p, scr = slate(0.0725, 0.150, 0.0085, 0.0115, ll.mix("teal", "steel", 0.35), 0.0042, ll.mix("sky", "white", 0.30))
    return [done("SM_Phone", p, 0.96, 1.02), scr]


@K.asset("school", "SM_Tablet", views=[(24, 0.65, 1.25)], ao_distance=0.03, extra={"screen_faces": "+Z", "used_from": "-Y"})
def tablet():
    """A tablet on its back with a stylus beside it."""
    p, scr = slate(0.180, 0.248, 0.0075, 0.012, "steel", 0.0095, ll.mix("sky", "white", 0.35))
    p += [ll.tube("stylus", [(0.108, -0.090, 0.0044), (0.108, 0.060, 0.0044)], 0.0042, "white", "LL_Gloss", sides=8), ll.tube("nib", [(0.108, -0.104, 0.0044), (0.108, -0.090, 0.0044)], [0.0008, 0.0042], "charcoal", sides=8), ll.tube("clip", [(0.108, 0.030, 0.0092), (0.108, 0.058, 0.0092)], 0.0010, "steel", "LL_Metal", sides=4)]
    o = done("SM_Tablet", p, 0.96, 1.02)
    return [o, scr]
