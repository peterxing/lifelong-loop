"""Roads, paths and bridges: poles, lamps, signals, linkways, the overhead bridge, the lift lobby and the plaza. Registered by kit_street.py."""
import math
import random

import kit_art as A
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from kit_street import STEEL, STEEL_DARK, STEEL_LIGHT, base_plate, post
from mathutils import Matrix, Vector

LAMP = ll.mix("sun", "white", 0.65)
RAIL_GREEN = ll.mix("loop_green", "leaf_dark", 0.45)
CONCRETE = ll.mix("concrete", "cream", 0.25)
BRASS = ll.mix("orange", "sun", 0.40)
GREEN_LEAF = [(0.0, "2F6033"), (0.5, "3F7833"), (1.0, "86B24C")]
TALL = [(28, 0, 0.92, None, 1.7), (205, 0.30, 0.95)]


class Ground(S.Skin):
    """A level surface drawn as (x, y), for patterned floors made of one clean sheet."""

    def __init__(self, z):
        self.z = z

    def point(self, s, v):
        return Vector((s, v, self.z))

    def frame(self, s, v, e=0):
        return Vector((s, v, self.z)), Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))


def bars(points, z0, z1, color, w=0.018):
    """Slim upright bars at the given (x, y) positions, each a flat strip seen from both sides. z0 and z1 may be lists."""
    vs, fs = [], []
    for i, (x, y, dx, dy) in enumerate(points):
        a, b = (z0[i], z1[i]) if hasattr(z0, "__len__") else (z0, z1)
        k = len(vs)
        n = math.hypot(dx, dy)
        dx, dy = dx / n * w / 2, dy / n * w / 2
        vs += [(x - dx, y - dy, a), (x + dx, y + dy, a), (x + dx, y + dy, b), (x - dx, y - dy, b)]
        fs += [(k, k + 1, k + 2, k + 3)]
    return K.double(ll.mesh("bars", vs, fs, color))


# ---------------------------------------------------------------- stops and lamps

@K.asset("street", "SM_BusStopPole", views=TALL, extra={"sign": {"centre": [0.37, -0.017, 2.00], "size": [0.54, 0.50], "faces": ["-y", "+y"]}})
def bus_stop_pole():
    """A flag you can read from down the road, and a blank plate below for the stop's name."""
    p = post(0, 0, 3.10, 0.045, STEEL_LIGHT)
    p.append(K.lathe("cap", [(0.049, 0), (0.049, 0.02), (0, 0.045)], (0, 0, 3.10), "loop_green", sides=10))
    x0, x1 = 0.07, 0.67
    p.append(K.plate("flag", K.rrect(x0, 2.36, x1, 3.03, 0.07, 3), -0.016, 0.016, "loop_green", r=0.005, rot=(90, 0, 0)))
    p.append(K.plate("name", K.rrect(x0, 1.72, x1, 2.28, 0.05, 3), -0.016, 0.016, "loop_cream", r=0.005, rot=(90, 0, 0)))
    for z in (2.55, 2.86, 1.86, 2.14):
        p.append(K.slab("bracket", (0.075, 0.05, 0.03), (0.055, 0, z), STEEL_DARK, r=0.005))
    cx = (x0 + x1) / 2
    for turn in (0, 180):
        l = A.Layers(0.0012)
        l.y = -0.016
        l.add(K.rrect(-0.155, -0.175, 0.155, 0.185, 0.055, 3), "loop_cream").add(K.rrect(-0.125, -0.020, 0.125, 0.110, 0.025, 2), "loop_green").add(K.rrect(-0.085, 0.130, 0.085, 0.158, 0.014, 2), "loop_yellow", same=True)
        for i, s in enumerate((-1, 1)):
            l.add(K.circle(0.024, 9, (s * 0.098, -0.090)), "loop_yellow", same=i > 0).add(K.rrect(s * 0.105 - 0.028, -0.215, s * 0.105 + 0.028, -0.170, 0.008, 1), "loop_cream", same=True).add(K.rrect(s * 0.190 - 0.016, -0.030, s * 0.190 + 0.016, 0.070, 0.012, 1), "loop_cream", same=True)
        l.add(K.rrect(-0.050, -0.105, 0.050, -0.075, 0.014, 2), "loop_green")
        p.append(K.place(K.place(l.join("pictogram"), (0, 0, 0), (0, 0, turn)), (cx, 0, 2.70)))
        p.append(K.place(K.place(K.ribbon("edge", K.rrect(-0.268, -0.248, 0.268, 0.248, 0.035, 3), 0.012, (0, -0.0172, 0), "loop_green", closed=True), (0, 0, 0), (0, 0, turn)), (cx, 0, 2.00)))
    # a small solar cap and a tactile plate at hand height
    p += [K.slab("card", (0.17, 0.022, 0.26), (0, -0.055, 1.16), "loop_green", r=0.012), K.decal("cardface", K.rrect(-0.066, 1.185, 0.066, 1.395, 0.010, 2), (0, -0.0675, 0), "loop_cream")]
    p += [K.lathe("dot", [(0.007, 0), (0.005, 0.004), (0, 0.005)], (-0.045 + 0.022 * (k % 5), -0.0675, 1.23 + 0.022 * (k // 5)), "loop_green", sides=5, rot=(90, 0, 0)) for k in range(10) if k not in (2, 6)]
    return K.grade(ll.join("SM_BusStopPole", p), 0.90, 1.03, 0, 1.2)


@K.asset("street", "SM_LampPost", views=TALL, ao_distance=1.0)
def lamp_post():
    """Roadside lamp, 9 m: a tapered steel pole whose arm reaches over the road (-Y)."""
    p = [K.lathe("pole", [(0.125, 0), (0.122, 0.05), (0.118, 1.2), (0.104, 3.2), (0.084, 6.2), (0.070, 8.3)], (0, 0, 0.02), STEEL, sides=8, angle=30)] + base_plate(0, 0, 0.23, sides=12)
    p += [K.slab("hatch", (0.11, 0.012, 0.42), (0, -0.113, 0.50), K.dim(STEEL, 0.82), r=0.004), K.decal("plate", K.rrect(-0.055, 1.90, 0.055, 2.05, 0.01, 1), (0, -0.1135, 0), "loop_cream")]
    arm = K.spline([(0, 0, 8.30), (0, -0.06, 8.70), (0, -0.55, 9.00), (0, -1.70, 9.10)], 3)
    p.append(ll.tube("arm", arm, [0.068 - 0.028 * i / (len(arm) - 1) for i in range(len(arm))], STEEL, sides=8))
    head = K.stack("head", K.rrect(-0.155, -0.46, 0.155, 0.46, 0.14, 3), [(0.035, 0.0), (0.0, 0.022), (0.0, 0.050), (0.035, 0.088), (0.085, 0.102)], STEEL_LIGHT, angle=55)
    for v in head.data.vertices:
        if v.co.y > 0.1 and v.co.z > 0.03:
            v.co.z += 0.05 * (v.co.y - 0.1)
    p += [K.place(head, (0, -2.05, 9.055), (-3, 0, 0)), K.place(K.decal("led", K.rrect(-0.105, -0.24, 0.105, 0.36, 0.08, 3), (0, 0, 0), LAMP, (180, 0, 0), "LL_Emit"), (0, -2.05, 9.050), (-3, 0, 0))]
    return K.grade(ll.join("SM_LampPost", p), 0.88, 1.03, 0, 2)


@K.asset("street", "SM_LampPost_Path", views=TALL, ao_distance=0.6)
def lamp_path():
    """Park lamp, 4 m: a dark slim post with a floating disc of light."""
    c = ll.mix("charcoal", "loop_green", 0.35)
    p = [K.lathe("pole", [(0.075, 0), (0.072, 0.60), (0.050, 0.68), (0.044, 2.4), (0.040, 3.62)], (0, 0, 0.02), c, sides=10, angle=30)] + base_plate(0, 0, 0.15)
    p.append(K.lathe("band", [(0.054, 0), (0.060, 0.01), (0.060, 0.045), (0.052, 0.055)], (0, 0, 0.66), "loop_yellow", "LL_Gloss", sides=10))
    p.append(K.lathe("glow", [(0.040, 0), (0.135, 0.03), (0.150, 0.11), (0.135, 0.19), (0.040, 0.215)], (0, 0, 3.62), LAMP, "LL_Emit", sides=14))
    p.append(K.lathe("disc", [(0.12, 0.0), (0.36, 0.012), (0.375, 0.030), (0.355, 0.050), (0.18, 0.085), (0, 0.098)], (0, 0, 3.835), c, "LL_Gloss", sides=20, colors=[ll.mix("white", "sun", 0.2), c, c, c, c]))
    p += [ll.tube("stay", [(0.158 * math.cos(a), 0.158 * math.sin(a), 3.63), (0.170 * math.cos(a), 0.170 * math.sin(a), 3.84)], 0.007, c, sides=4, caps=False) for a in (k * math.tau / 3 for k in range(3))]
    return K.grade(ll.join("SM_LampPost_Path", p), 0.90, 1.05, 0, 1)


# ---------------------------------------------------------------- signals and signs

def visor(z, r=0.108, reach=0.19, y=-0.135):
    """The hood over a signal lamp, longer at the top than at the sides."""
    n, vs = 9, []
    for i in range(n + 1):
        a = math.radians(-22 + 224 * i / n)
        q = reach * (0.42 + 0.58 * max(0, math.sin(a)) ** 0.8)
        x, h = r * math.cos(a), r * math.sin(a)
        vs += [(x, y, z + h), (x * 1.02, y - q, z + h * 1.02)]
    return K.double(ll.mesh("visor", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], ll.mix("charcoal", "asphalt", 0.2), smooth=True))


def lens(name, at, r, color):
    """A domed signal lamp with its origin at its centre."""
    o = K.lathe(name, [(r, 0), (r * 0.93, r * 0.10), (r * 0.62, r * 0.24), (0, r * 0.32)], color=color, mat="LL_Emit", sides=16, rot=(90, 0, 0))
    o.location = at
    return o


def signal_post(h):
    p = [K.lathe("pole", [(0.066, 0), (0.066, 0.03), (0.066, 0.62), (0.066, 0.63), (0.060, 0.64), (0.058, h)], (0, 0, 0.02), STEEL_LIGHT, sides=10, angle=30, colors=["charcoal", "charcoal", "charcoal", STEEL_LIGHT, STEEL_LIGHT]), K.lathe("cap", [(0.060, 0), (0.050, 0.03), (0, 0.045)], (0, 0, h + 0.02), "charcoal", sides=10)]
    return p + base_plate(0, 0, 0.14)


def push_button(z=1.02):
    """The yellow box at child height, with one big button."""
    return [K.slab("button_box", (0.115, 0.075, 0.24), (0, -0.090, z - 0.10), "loop_yellow", "LL_Gloss", r=0.018), K.lathe("button", [(0.036, 0), (0.036, 0.006), (0.030, 0.014), (0, 0.016)], (0, -0.127, z + 0.055), "steel", "LL_Metal", sides=12, rot=(90, 0, 0)), K.decal("wait", K.circle(0.014, 8, (0, z - 0.030)), (0, -0.1290, 0), "red", mat="LL_Emit")]


@K.asset("street", "SM_TrafficLight", views=TALL, ao_distance=0.6)
def traffic_light():
    dark = ll.mix("charcoal", "asphalt", 0.25)
    p = signal_post(3.42) + push_button()
    zs = (3.20, 2.90, 2.60)
    p.append(K.plate("board", K.rrect(-0.27, 2.36, 0.27, 3.44, 0.06, 3), 0.060, 0.072, dark, r=0.003, rot=(90, 0, 0)))
    p.append(K.ribbon("border", K.rrect(-0.250, 2.38, 0.250, 3.42, 0.045, 3), 0.022, (0, -0.0732, 0), "white", closed=True))
    p.append(K.slab("housing", (0.27, 0.085, 0.96), (0, -0.100, 2.42), dark, r=0.030, seg=2))
    for z in zs:
        p += [K.lathe("ring", [(0.118, 0), (0.118, 0.012), (0.102, 0.016), (0.100, 0.004)], (0, -0.140, z), dark, "LL_Gloss", sides=16, rot=(90, 0, 0)), visor(z)]
    p += [K.slab("clamp", (0.10, 0.10, 0.05), (0, -0.02, z), STEEL_DARK, r=0.008) for z in (2.55, 3.18)]
    body = K.grade(ll.join("SM_TrafficLight", p), 0.92, 1.03, 0, 1)
    return [body] + [lens(n, (0, -0.146, z), 0.098, c) for n, z, c in (("lamp_red", zs[0], "red"), ("lamp_amber", zs[1], "orange"), ("lamp_green", zs[2], ll.mix("leaf_light", "teal", 0.35)))]


@K.asset("street", "SM_PedestrianLight", views=TALL, ao_distance=0.6)
def pedestrian_light():
    dark = ll.mix("charcoal", "asphalt", 0.25)
    p = signal_post(2.92) + push_button()
    p.append(K.slab("housing", (0.34, 0.12, 0.72), (0, -0.115, 2.20), dark, r=0.030, seg=2))
    for z in (2.72, 2.38):
        p.append(K.decal("window", K.rrect(-0.13, z - 0.13, 0.13, z + 0.13, 0.02, 2), (0, -0.1765, 0), "25282E", mat="LL_Gloss"))
        q = [(-0.150, z - 0.06), (-0.150, z + 0.150), (0.150, z + 0.150), (0.150, z - 0.06)]
        hood = [(x, y, h) for x, h in q for y in (-0.172, -0.255 if h > z else -0.20)]
        p.append(K.double(ll.mesh("hood", hood, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)], dark)))
    body = K.grade(ll.join("SM_PedestrianLight", p), 0.92, 1.03, 0, 1)
    stand = [K.circle(0.022, 9, (0, 0.078)), K.round_poly([(-0.034, 0.046), (-0.034, -0.030), (-0.022, -0.034), (-0.020, -0.105), (-0.003, -0.105), (-0.002, -0.045), (0.002, -0.045), (0.003, -0.105), (0.020, -0.105), (0.022, -0.034), (0.034, -0.030), (0.034, 0.046)][::-1], 0.006, 1)]
    walk = [K.circle(0.022, 9, (0.006, 0.080)), K.round_poly([(-0.018, 0.050), (-0.060, 0.012), (-0.050, -0.002), (-0.016, 0.018), (-0.020, -0.018), (-0.062, -0.095), (-0.040, -0.106), (0.002, -0.036), (0.030, -0.058), (0.030, -0.106), (0.050, -0.106), (0.052, -0.046), (0.022, -0.012), (0.022, 0.016), (0.052, -0.004), (0.062, 0.010), (0.026, 0.050)][::-1], 0.006, 1)]
    lamps = []
    for name, z, shapes, c in (("lamp_red", 2.72, stand, "red"), ("lamp_green", 2.38, walk, ll.mix("leaf_light", "teal", 0.30))):
        o = ll.join(name, [K.decal("figure", s, (0, 0, 0), c, mat="LL_Emit") for s in shapes])
        o.data.attributes.remove(o.data.attributes["clean"])
        o.location = (0, -0.1785, z)
        lamps.append(o)
    return [body] + lamps


@K.asset("street", "SM_RoadSign_Gantry", views=[(24, 0, 1.2, None, 1.7), (205, 0.25, 1.15)], ao_distance=1.5, extra={"signs": [{"centre": [-2.35, -0.40, 6.55], "size": [4.0, 1.9], "faces": ["-y"]}, {"centre": [2.35, -0.40, 6.55], "size": [4.0, 1.9], "faces": ["-y"]}], "clear_height": 5.3})
def gantry():
    """A sign bridge over the road, 13.4 m between the posts, with two blank green boards."""
    p, W = [], 6.7
    for s in (-1, 1):
        p.append(K.slab("footing", (0.95, 0.95, 0.28), (s * W, 0, 0), CONCRETE, r=0.03, taper=(0.86, 0.86)))
        p.append(K.slab("column", (0.34, 0.34, 6.75), (s * W, 0, 0.27), STEEL, r=0.05, taper=(0.80, 0.80), cuts=(0.08, 0.4)))
        p.append(K.slab("flange", (0.60, 0.60, 0.035), (s * W, 0, 0.275), STEEL_DARK, r=0.006))
        for k in range(4):                                # warning bands low on the post
            c = "loop_yellow" if k % 2 == 0 else "charcoal"
            p.append(K.slab("band", (0.355 - 0.003 * k, 0.355 - 0.003 * k, 0.22), (s * W, 0, 0.55 + 0.22 * k), c, r=0.052))
        p.append(ll.tube("knee", [(s * (W - 0.12), 0, 5.15), (s * (W - 1.05), 0, 6.08)], 0.060, STEEL, sides=6, caps=False))
    for z in (6.05, 6.95):
        p.append(K.slab("chord", (2 * W + 0.30, 0.16, 0.16), (0, 0, z), STEEL, r=0.022))
    n = 12
    for i in range(n):
        x0, x1 = -W + 0.2 + (2 * W - 0.4) * i / n, -W + 0.2 + (2 * W - 0.4) * (i + 1) / n
        a, b = ((x0, 0, 6.18), (x1, 0, 6.98)) if i % 2 == 0 else ((x0, 0, 6.98), (x1, 0, 6.18))
        p.append(ll.tube("web", [a, b], 0.045, STEEL, sides=5, caps=False))
    for cx in (-2.35, 2.35):
        p.append(K.plate("board", K.rrect(cx - 2.10, 5.52, cx + 2.10, 7.58, 0.12, 4), 0.34, 0.38, ll.mix("loop_green", "leaf_dark", 0.25), r=0.010, rot=(90, 0, 0)))
        p.append(K.ribbon("border", K.rrect(cx - 2.00, 5.62, cx + 2.00, 7.48, 0.10, 4), 0.055, (0, -0.3825, 0), "loop_cream", closed=True))
        for x in (cx - 1.4, cx, cx + 1.4):
            p += [K.slab("rib", (0.07, 0.08, 1.96), (x, 0.0 - 0.30, 5.57), STEEL_DARK, r=0), *[K.slab("arm", (0.07, 0.24, 0.07), (x, -0.16, z + 0.045), STEEL_DARK, r=0) for z in (6.05, 6.95)]]
        for x in (cx - 1.2, cx + 1.2):                     # lights lean out under each board
            p += [ll.tube("light_arm", [(x, -0.36, 5.56), (x, -0.85, 5.40)], 0.018, STEEL_DARK, sides=5), K.slab("light", (0.40, 0.12, 0.06), (x, -0.90, 5.36), STEEL_DARK, r=0.012, rot=(24, 0, 0)), K.place(K.decal("glow", K.rrect(-0.17, -0.045, 0.17, 0.045, 0.01, 1), (0, 0, 0.0615), LAMP, (0, 0, 0), "LL_Emit"), (x, -0.90, 5.36), (24, 0, 0))]
    return K.grade(ll.join("SM_RoadSign_Gantry", p), 0.88, 1.03, 0, 2.5)


# ---------------------------------------------------------------- walkways and railings

@K.asset("street", "SM_CoveredWalkway_4m", views=[(35, 0, 1.15, None, 1.6), (40, 0.75, 1.15)], ao_distance=1.2, extra={"repeat": {"axis": "y", "length": 4.0}})
def covered_walkway():
    """One bay of the covered linkway that keeps a whole town dry. Bays meet end to end along Y; the posts stand mid-bay."""
    p, w = [], 1.45
    for s in (-1, 1):
        p.append(K.slab("post", (0.13, 0.13, 2.52), (s * w, 0, 0), STEEL, r=0.016, cuts=(0.04, 0.14, 0.9)))
        p += [K.slab("flange", (0.25, 0.25, 0.022), (s * w, 0, 0), STEEL_DARK, r=0.004)] + [ll.cylinder("bolt", 0.013, 0.02, (s * w + dx, dy, 0.02), "steel", "LL_Metal", sides=5) for dx in (-0.095, 0.095) for dy in (-0.095, 0.095)]
        p.append(K.slab("band", (0.137, 0.137, 0.10), (s * w, 0, 1.45), "loop_yellow", r=0.017))
    top = [(-1.95, 2.64), (-0.65, 2.735), (0.65, 2.735), (1.95, 2.64)]
    outline = [(x, z + 0.050) for x, z in top] + [(x, z) for x, z in top[::-1]]
    roof = K.plate("roof", outline, -2.0, 2.0, "loop_cream", r=0, rot=(90, 0, 0))
    K.slice_at(roof, "y", (-1.0, -0.12, 0.12, 1.0))
    K.crisp(roof, 30)
    ll.paint(roof, ll.mix("teal", "steel", 0.35), where=lambda c, n: n.z > 0.5)
    p.append(roof)
    for s in (-1, 1):
        p += [K.slab("fascia", (0.055, 4.0, 0.145), (s * 1.965, 0, 2.530), STEEL, r=0), K.slab("runner", (0.09, 4.0, 0.10), (s * w, 0, 2.545), STEEL, r=0)]
    p.append(K.profile_x("beam", [(-1.93, 2.60), (-1.93, 2.545), (-1.40, 2.48), (1.40, 2.48), (1.93, 2.545), (1.93, 2.60), (0.65, 2.735), (-0.65, 2.735)], -0.045, 0.045, STEEL, r=0))
    K.place(p[-1], (0, 0, 0), (0, 0, 90))
    for y in (-1.0, 1.0):
        p.append(K.slab("purlin", (3.86, 0.05, 0.07), (0, y, 2.620), STEEL, r=0))
    p += [K.slab("fitting", (0.13, 1.25, 0.05), (0, -1.0 + 1.0, 2.44), "white", r=0.012), K.slab("tube", (0.075, 1.18, 0.022), (0, 0, 2.424), LAMP, "LL_Emit", r=0.008)]
    return K.grade(ll.join("SM_CoveredWalkway_4m", p), 0.88, 1.03, 0, 2.0)


@K.asset("street", "SM_Railing_2m", views=[(28, 0.30, 1.2)], ao_distance=0.4, extra={"repeat": {"axis": "x", "length": 2.0}})
def railing():
    """The green roadside railing. Posts stand inside each 2 m length, so lengths run on without doubling up."""
    c = RAIL_GREEN
    p = [ll.tube("rail", [(-1, 0, z), (1, 0, z)], r, c, "LL_Gloss", sides=8, caps=False) for z, r in ((1.06, 0.030), (0.20, 0.020))] + [ll.tube("rail", [(-1, 0, 0.90), (1, 0, 0.90)], 0.018, c, "LL_Gloss", sides=6, caps=False)]
    for x in (-0.5, 0.5):
        p += [ll.tube("post", [(x, 0, 0.0), (x, 0, 0.25), (x, 0, 1.06)], 0.030, c, "LL_Gloss", sides=8, caps=False)] + base_plate(x, 0, 0.075, K.dim(c, 0.8), bolts=4, sides=8)
    xs = [-1 + 0.125 * (k + 0.5) for k in range(16)]
    p += [ll.tube("bar", [(x, 0, 0.20), (x, 0, 0.90)], 0.0095, c, "LL_Gloss", sides=4, caps=False) for x in xs]
    return K.grade(ll.join("SM_Railing_2m", p), 0.82, 1.06)


@K.asset("street", "SM_Bollard", views=[(28, 0.35, 1.1)], ao_distance=0.35)
def bollard():
    c = ll.mix("charcoal", "loop_green", 0.30)
    p = [K.lathe("bollard", [(0.085, 0), (0.085, 0.03), (0.070, 0.05), (0.066, 0.70), (0.074, 0.715), (0.074, 0.80), (0.066, 0.815), (0.064, 0.86), (0.050, 0.905), (0, 0.925)], color=c, sides=14, angle=30, colors=[K.dim(c, 0.8), c, c, "loop_yellow", "loop_yellow", "loop_yellow", c, c, c])]
    p += base_plate(0, 0, 0.12, bolts=4)
    return K.grade(ll.join("SM_Bollard", p), 0.90, 1.06)


# ---------------------------------------------------------------- the overhead bridge

DECK = 5.60


def flower_trough(x0, x1, y, z, seed, side):
    """A planted edge: a line of bougainvillea spilling over the outside of the bridge."""
    n = round((x1 - x0) / 0.50)
    rng = random.Random(seed)
    blobs = [((x0 + (x1 - x0) * (i + 0.5) / n, y + side * 0.03, z + 0.08 + rng.uniform(-0.03, 0.08)), (0.40, 0.25, rng.uniform(0.17, 0.25))) for i in range(n)]
    blobs += [((x0 + (x1 - x0) * (i + 0.5) / n + rng.uniform(-0.15, 0.15), y + side * 0.24, z - 0.10 - rng.uniform(0.0, 0.18)), (0.30, 0.11, rng.uniform(0.16, 0.30))) for i in range(n)]
    mass = K.leaf_mass("trough", blobs, 23 * n, voxel=0.10, lump=(0.10, 0.36), fine=(0.0, 0.2), seed=seed)
    lit = K.daylight(mass, reach=0.9, rays=30)
    rose = [(0.0, "8E2A5B"), (0.4, "C43B78"), (0.75, "E45C97"), (1.0, "F79ABF")]
    from kit_trees import DEEP
    from mathutils import noise
    sway = lambda v: 0.15 + 0.4 * max(0, z + 0.1 - v[2])
    drift = lambda p, m: m.z > -0.6 and abs(p.x) < x1 - 0.12 and noise.noise(Vector((p.x * 0.9 + seed, 3.0, p.z * 1.4))) > -0.16
    bract = K.sprays("bracts", mass, lit, rose, int(9.5 * n), length=(0.15, 0.24), width=0.58, sway=sway, seed=seed, lift=0.42, droop=0.04, leaves=3, bright=1.15, pick=drift, spread=0.55, sink=0.0)
    leaf = K.sprays("tufts", mass, lit, GREEN_LEAF, int(3 * n), length=(0.14, 0.24), width=0.34, sway=sway, seed=seed + 9, lift=0.3, droop=0.1, leaves=2, bright=1.1, pick=lambda p, m: m.z > -0.6 and abs(p.x) < x1 - 0.12, sink=0.0)
    K.set_vertex_colors(mass, K.leaf_colors(mass, DEEP, lit, seed=6, lump=0.36), [sway(v.co) for v in mass.data.vertices])
    return [mass, bract, leaf]


def canopy_section(x, half=1.62, z=DECK + 2.62):
    """A shallow arched roof section at x: (points on top, points underneath)."""
    pts = [(-half + 2 * half * i / 6, z + 0.30 * (1 - (2 * i / 6 - 1) ** 2)) for i in range(7)]
    return [(x, y, h + 0.05) for y, h in pts], [(x, y, h) for y, h in pts]


@K.asset("street", "SM_OverheadBridge_Span_10m", views=[(26, 0, 1.25, None, 1.7), (30, 0.55, 1.2)], ao_distance=1.6, extra={"repeat": {"axis": "x", "length": 10.0}, "deck_z": DECK, "clear_height": 4.98})
def bridge_span():
    """10 m of pedestrian bridge: a concrete deck with flowers along both edges and a light steel roof. Runs along X."""
    p = []
    sec = [(-1.30, 4.98), (1.30, 4.98), (1.62, 5.16), (1.80, 5.30), (1.80, 5.98), (1.70, 5.98), (1.70, 5.62), (1.40, 5.62), (1.40, 5.98), (1.30, 5.98), (1.30, DECK), (-1.30, DECK), (-1.30, 5.98), (-1.40, 5.98), (-1.40, 5.62), (-1.70, 5.62), (-1.70, 5.98), (-1.80, 5.98), (-1.80, 5.30), (-1.62, 5.16)]
    deck = K.profile_x("deck", sec, -5.0, 5.0, CONCRETE, r=0, cuts=(-3, -1, 1, 3), angle=25)
    ll.paint(deck, ll.mix("terracotta", "concrete", 0.45), where=lambda c, n: n.z > 0.9 and abs(c.y) < 1.3 and c.z < 5.7)
    ll.paint(deck, "bark_dark", where=lambda c, n: n.z > 0.9 and abs(c.y) > 1.38 and c.z < 5.7)
    p.append(deck)
    p += [K.slab("stripe", (10.0, 0.012, 0.09), (0, s * 1.805, 5.36), "loop_green", r=0) for s in (-1, 1)]
    for s in (-1, 1):
        p += flower_trough(-5.0, 5.0, s * 1.55, 5.96, 5 + s, s)
        y = s * 1.24
        p += [ll.tube("handrail", [(-5, y, DECK + 1.10), (5, y, DECK + 1.10)], 0.030, "steel", "LL_Metal", sides=7, caps=False), ll.tube("rail", [(-5, y, DECK + 0.12), (5, y, DECK + 0.12)], 0.018, "steel", "LL_Metal", sides=5, caps=False)]
        p.append(bars([(-5 + 10 * (k + 0.5) / 66, y, 1, 0) for k in range(66)], DECK + 0.12, DECK + 1.10, ll.mix("steel", "white", 0.15)))
        for x in (-3.75, -1.25, 1.25, 3.75):
            p.append(K.slab("roof_post", (0.09, 0.09, 2.66), (x, s * 1.35, DECK + 0.0), STEEL, r=0.012, cuts=(0.42,)))
    top, low = [], []
    xs = (-5.0, -3.75, -1.25, 1.25, 3.75, 5.0)
    for x in xs:
        a, b = canopy_section(x)
        top.append(a)
        low.append(b)
    p.append(K.loft("roof", [q[::-1] for q in top], ll.mix("teal", "steel", 0.35), closed=False, angle=60))
    p.append(K.loft("ceiling", low, "loop_cream", closed=False, angle=60))
    for s in (0, -1):
        p.append(K.slab("gutter", (10.0, 0.06, 0.13), (0, top[0][s][1], top[0][s][2] - 0.115), STEEL, r=0))
    for x in (-3.75, -1.25, 1.25, 3.75):
        _, b = canopy_section(x)
        p.append(ll.tube("rib", [(x, y, h - 0.045) for _, y, h in b], 0.042, STEEL, sides=5, caps=False))
    for x in (-2.5, 2.5):
        p += [K.slab("fitting", (1.3, 0.13, 0.05), (x, 0, DECK + 2.80), "white", r=0.012), K.slab("tube", (1.2, 0.08, 0.022), (x, 0, DECK + 2.785), LAMP, "LL_Emit", r=0.008)]
    return K.grade(ll.join("SM_OverheadBridge_Span_10m", p), 0.90, 1.02, 4.9, 6.5)


@K.asset("street", "SM_OverheadBridge_Stairs", views=[(-52, 0, 1.15, None, 1.7), (125, 0.45, 1.15), (-60, 0.55, 1.15)], ao_distance=1.6, extra={"attach": {"point": [1.30, 5.25, DECK], "direction": "+x", "note": "centre of the span's end, at deck level"}, "deck_z": DECK})
def bridge_stairs():
    """Two flights up to the bridge. The span joins the top landing on its +X side; turn it round for the far kerb."""
    p, rng = [], random.Random(1)
    hw, rise, go = 1.05, DECK / 32, 0.30
    # sawtooth profile: ground at the -Y end, a landing half way, the top landing at the +Y end
    y, z, pts, nose = -6.85, 0.0, [(-6.85, 0.0)], []
    for flight in range(2):
        for k in range(16):
            z += rise
            pts.append((y, z))
            nose.append((y, z))
            y += go if k < 15 else (1.5 if flight == 0 else 0)
            pts.append((y, z))
    y_top = y
    pts = [q for i, q in enumerate(pts) if i == 0 or q != pts[i - 1]]
    pts.append((6.85, DECK))
    under = [(6.85, DECK - 0.42), (y_top + 0.10, DECK - 0.42), (y_top - 4.55, DECK / 2 - 0.34), (y_top - 4.55 - 1.4, DECK / 2 - 0.34), (-6.35, 0.0)]
    flight = K.profile_x("stairs", pts + under, -hw - 0.12, hw + 0.12, CONCRETE, r=0, cuts=(-0.6, 0.6), angle=25)
    ll.paint(flight, ll.mix("terracotta", "concrete", 0.55), where=lambda c, n: n.z > 0.9)
    p.append(flight)
    p.append(K.slab("landing", (2.60, 3.60, 0.62), (0, 5.25, DECK - 0.62), CONCRETE, r=0.02))
    p.append(K.decal("floor", K.rrect(-1.28, 3.47, 1.28, 7.03, 0.0), (0, 0, DECK + 0.002), ll.mix("terracotta", "concrete", 0.45), (0, 0, 0)))
    p += [K.decal("nosing", K.rrect(-hw, y0 - 0.002, hw, y0 + 0.05, 0), (0, 0, z0 + 0.002), "loop_yellow", (0, 0, 0)) for y0, z0 in nose]
    mid_y = -6.85 + 15 * go + 0.75
    for cy, top, r in ((5.25, DECK - 0.62, 0.36), (mid_y, DECK / 2 - 0.34, 0.27)):
        p.append(K.lathe("pier", [(r * 1.5, 0), (r * 1.5, 0.12), (r, 0.20), (r, top - 0.40), (r * 1.7, top)], (0, cy, 0), CONCRETE, sides=16, angle=30))
        K.slice_at(p[-1], "z", (1.0,))
    # railings follow the slope, then guard the landing on its two outer sides
    line = [(-6.80, 0.0 + rise), (-6.85 + 15 * go, DECK / 2), (-6.85 + 15 * go + 1.5, DECK / 2 + rise), (y_top, DECK), (3.47, DECK)]
    level = lambda y0: float(np.interp(y0, [q[0] for q in line], [q[1] for q in line]))
    for s in (-1, 1):
        x = s * (hw + 0.02)
        for h, r in ((1.02, 0.028), (0.10, 0.018)):
            p.append(ll.tube("rail", [(x, y0, z0 + h) for y0, z0 in line], r, "steel", "LL_Metal", sides=6))
        n = 62
        ys = [-6.72 + (3.40 + 6.72) * k / (n - 1) for k in range(n)]
        p.append(bars([(x, y0, 0, 1) for y0 in ys], [level(y0) + 0.10 for y0 in ys], [level(y0) + 1.02 for y0 in ys], ll.mix("steel", "white", 0.15)))
    guard = [(-1.24, 3.50), (-1.24, 7.0), (1.24, 7.0)]
    for h, r in ((1.10, 0.030), (0.12, 0.018)):
        p.append(ll.tube("rail", [(a, b, DECK + h) for a, b in guard], r, "steel", "LL_Metal", sides=6))
    p.append(bars([(-1.24, 3.60 + 0.15 * k, 0, 1) for k in range(23)] + [(-1.16 + 0.15 * k, 7.0, 1, 0) for k in range(16)], DECK + 0.12, DECK + 1.10, ll.mix("steel", "white", 0.15)))
    # a roof that climbs with you
    roof = [(-5.6, level(-5.6) + 2.62), (-6.85 + 15 * go, DECK / 2 + 2.62), (-6.85 + 15 * go + 1.5, DECK / 2 + rise + 2.62), (y_top, DECK + 2.62), (7.05, DECK + 2.62)]
    top, low = [], []
    for y0, z0 in roof:
        arc = [(-1.62 + 3.24 * i / 6, 0.30 * (1 - (2 * i / 6 - 1) ** 2)) for i in range(7)]
        top.append([(a, y0, z0 + h + 0.05) for a, h in arc])
        low.append([(a, y0, z0 + h) for a, h in arc][::-1])
    p += [K.loft("roof", top, ll.mix("teal", "steel", 0.35), closed=False, angle=40), K.loft("ceiling", low, "loop_cream", closed=False, angle=40)]
    for s in (-1, 1):
        p.append(ll.tube("gutter", [(s * 1.62, y0, z0 + 0.0) for y0, z0 in roof], 0.055, STEEL, sides=5))
    for y0 in (-5.2, -2.35, -0.85, 1.6, 3.62, 6.88):
        z0 = level(min(y0, 3.47))
        zr = float(np.interp(y0, [q[0] for q in roof], [q[1] for q in roof]))
        for s in (-1, 1):
            x = s * (hw + 0.17 if y0 < 3.5 else 1.24)
            p.append(K.slab("roof_post", (0.09, 0.09, zr + 0.05 - z0 + 0.25), (x, y0, z0 - 0.25), STEEL, r=0.012))
        p.append(ll.tube("rib", [(-1.62 + 3.24 * i / 6, y0, zr + 0.30 * (1 - (2 * i / 6 - 1) ** 2) - 0.045) for i in range(7)], 0.040, STEEL, sides=5, caps=False))
    for y0 in (-1.60, 5.2):
        zr = float(np.interp(y0, [q[0] for q in roof], [q[1] for q in roof]))
        p += [K.slab("fitting", (0.13, 1.1, 0.05), (0, y0, zr + 0.17), "white", r=0.012), K.slab("tube", (0.08, 1.0, 0.022), (0, y0, zr + 0.155), LAMP, "LL_Emit", r=0.008)]
    return K.grade(ll.join("SM_OverheadBridge_Stairs", p), 0.88, 1.02, 0, 4.0)


# ---------------------------------------------------------------- lift lobby and plaza

@K.asset("street", "SM_LiftLobby", views=[(24, 0.25, 1.15), (0, 0, 1.5, (0, 0, 1.4), 1.6), (200, 0.4, 1.1)], ao_distance=0.9)
def lift_lobby():
    """The foot of an HDB block: two lifts in a tiled wall. Each door leaf slides as a separate object."""
    p, rng = [], random.Random(6)
    W, H, back = 2.45, 3.05, 0.95
    tone, tile = ll.mix("cream", "white", 0.3), (ll.mix("teal", "mint", 0.35), ll.mix("mint", "white", 0.35))
    openings = [K.rrect(cx - 0.52, 0.0, cx + 0.52, 2.12, 0) for cx in (-1.15, 1.15)]
    regions = [(K.rrect(-W, 0, W, 2.30, 0), tile[1])]
    us, vs = [-W + 0.35 * k for k in range(1, 14)], [0.23 * k for k in range(1, 11)]
    wall = S.FLAT.sheet("wall", [(-W, 0), (-1.67, 0), (-1.67, 2.12), (-0.63, 2.12), (-0.63, 0), (0.63, 0), (0.63, 2.12), (1.67, 2.12), (1.67, 0), (W, 0), (W, H), (-W, H)], (), regions, us, vs, color=tone)
    at = wall.data.color_attributes["Color"]
    for q in wall.data.polygons:                            # tiles in a quiet chequer
        if q.center.z < 2.30:
            i, j = int((q.center.x + W) / 0.35), int(q.center.z / 0.23)
            c = K.vary(tile[0] if (i * 3 + j * 5) % 7 == 0 else tile[1], 0.04, random.Random(i * 31 + j))
            for li in q.loop_indices:
                at.data[li].color = (*c, 1)
    p.append(wall)
    p.append(K.slab("block", (2 * W, 0.9, H), (0, 0.60 + 0.02, 0), ll.mix("coral", "cream", 0.55), r=0))
    S.drop(p[-1], lambda c, n: n.y < -0.9)
    p += [K.slab("side", (0.02, 0.18, H), (s * (W - 0.01), 0.09, 0), tone, r=0) for s in (-1, 1)]
    doors = []
    for i, cx in enumerate((-1.15, 1.15)):
        door = [(cx - 0.52, 0), (cx - 0.52, 2.12), (cx + 0.52, 2.12), (cx + 0.52, 0)]
        p.append(S.FLAT.edge("jamb", door, [(0.075, 0.0, 0), (0.07, -0.02, 0), (0.0, -0.02, 0), (0.0, 0.16, 90)], "steel", "LL_Metal", closed=False))
        p.append(K.slab("sill", (1.04, 0.16, 0.012), (cx, 0.08, 0), "steel", "LL_Metal", r=0))
        for s in (-1, 1):
            leaf = [K.slab("leaf", (0.515, 0.03, 2.09), (cx + s * 0.2585, 0.115, 0.014), ll.mix("steel", "white", 0.30), "LL_Metal", r=0.004)]
            leaf.append(K.decal("pane", K.rrect(-0.10, 1.10, 0.10, 1.74, 0.03, 2), (cx + s * 0.2585, 0.0985, 0), ll.mix("glass", "steel", 0.3), mat="LL_Glass"))
            leaf.append(K.decal("band", K.rrect(-0.255, 0.62, 0.255, 0.70, 0), (cx + s * 0.2585, 0.0985, 0), "loop_yellow"))
            name = f"door_{i + 1}{'l' if s < 0 else 'r'}"
            doors.append(K.pivot(ll.join(name, leaf), (cx + s * 0.516, 0.115, 0.014), name))
        p += [K.slab("indicator", (0.46, 0.05, 0.17), (cx, -0.035, 2.34), "charcoal", "LL_Gloss", r=0.014), K.decal("floor_up", [(-0.13 + cx, 2.395), (-0.05 + cx, 2.395), (-0.09 + cx, 2.455)], (0, -0.0615, 0), "loop_yellow", mat="LL_Emit"), K.decal("floor_no", K.rrect(cx + 0.01, 2.385, cx + 0.15, 2.465, 0.012, 1), (0, -0.0615, 0), "orange", mat="LL_Emit")]
    p.append(K.slab("panel", (0.20, 0.035, 0.44), (0, -0.018, 0.92), "steel", "LL_Metal", r=0.010))
    for z in (1.10, 1.24):
        p += [K.lathe("button", [(0.036, 0), (0.036, 0.008), (0.030, 0.014), (0, 0.015)], (0, -0.036, z), "white", "LL_Gloss", sides=12, rot=(90, 0, 0)), K.decal("arrow", [(-0.014, z - 0.010), (0.014, z - 0.010), (0, z + 0.014)] if z > 1.2 else [(-0.014, z + 0.010), (0, z - 0.014), (0.014, z + 0.010)], (0, -0.0525, 0), "coral", mat="LL_Emit")]
    p += [K.slab("canopy", (2 * W + 0.30, 1.45, 0.16), (0, -0.45, H), ll.mix("terracotta", "coral", 0.4), r=0.02), K.slab("roof", (2 * W + 0.1, 1.0, 0.12), (0, 0.58, H), CONCRETE, r=0.01), K.slab("fitting", (1.4, 0.16, 0.05), (0, -0.62, H - 0.045), "white", r=0.012), K.slab("tube", (1.3, 0.09, 0.022), (0, -0.62, H - 0.06), LAMP, "LL_Emit", r=0.008)]
    p += [K.slab("mat", (2 * W, 1.10, 0.03), (0, -0.56, 0), ll.mix("concrete", "warm_grey", 0.3), r=0.008)]
    p += [K.decal("tactile", K.rrect(cx - 0.45, -0.42, cx + 0.45, -0.12, 0), (0, 0, 0.032), "loop_yellow", (0, 0, 0)) for cx in (-1.15, 1.15)]
    p += [K.lathe("stud", [(0.017, 0), (0.012, 0.006), (0, 0.007)], (cx - 0.375 + 0.15 * a, -0.35 + 0.08 * b * 1.0, 0.032), K.dim("loop_yellow", 0.9), sides=5) for cx in (-1.15, 1.15) for a in range(6) for b in range(3)]
    p.append(K.place(A.pinboard(0.62, 0.86, 5, 14, frame="loop_green", cork=ll.mix("sage", "cream", 0.4)), (-2.07 + 0.0, 0, 1.45)))
    p.append(K.place(A.pinboard(0.62, 0.86, 4, 15, frame="loop_green", cork=ll.mix("sage", "cream", 0.4)), (2.07, 0, 1.45)))
    body = K.grade(ll.join("SM_LiftLobby", p), 0.90, 1.03, 0, 1.6)
    return [body] + doors


@K.asset("street", "SM_Plaza_24m", views=[(0, 1.3, 1.2), (20, 0, 1.6, (0, -3, 0), 2.2)], ao=False, extra={"floor_z": 0.06, "loop_radius": 8.6, "stops": 10})
def plaza():
    """A round terrazzo floor with one brass line that sets off, visits ten small stops, and comes home."""
    R, z, rng = 12.0, 0.06, random.Random(24)
    ring = lambda r, n=96: K.circle(r, n)
    base, warm, cool = ll.mix("cream", "concrete", 0.32), ll.mix("terracotta", "cream", 0.30), ll.mix("sage", "cream", 0.15)
    loop, w = 8.6, 0.10
    stops = [(loop * math.cos(math.radians(90 + 36 * i)), loop * math.sin(math.radians(90 + 36 * i))) for i in range(10)]
    tones = ("coral", "orange", "loop_yellow", "leaf_light", "loop_green", "teal", "sea", "lilac", "magenta", "terracotta")      # one colour for each chapter
    def spokes(r0, r1):
        out = []
        for i in range(20):
            a = math.radians(18 * i + 9)
            c, s = math.cos(a), math.sin(a)
            out.append(([(x * c - y * s, x * s + y * c) for x, y in ((r0, -0.014), (r1, -0.014), (r1, 0.014), (r0, 0.014))], BRASS, "LL_Metal"))
        return out

    # brass: divider strips, the loop itself and a collar round every stop
    paint = "LL_Paint"
    regions = [(ring(11.55), base), (ring(10.15), warm), (ring(9.95), base)] + spokes(loop + w, 11.53) + [(ring(loop + w), BRASS, "LL_Metal"), (ring(loop - w), base, paint), (ring(7.25), ll.mix(cool, "white", 0.15), paint), (ring(7.05), base, paint)] + spokes(4.32, loop - w)
    regions += [(ring(4.30), cool, paint), (ring(4.10), ll.mix(base, "white", 0.30), paint), (ring(1.75, 48), warm, paint), (ring(1.60, 48), ll.mix("sun", "cream", 0.45), paint)]
    for i, (x, y) in enumerate(stops):
        regions += [(K.circle(0.46, 28, (x, y)), BRASS, "LL_Metal"), (K.circle(0.36, 24, (x, y)), ll.mix(tones[i], "cream", 0.08), paint), (K.circle(0.12, 12, (x, y)), "loop_cream", paint)]
    top = Ground(z).sheet("top", ring(R - 0.035), (), regions, color=ll.mix(warm, "concrete", 0.5))
    edge = K.lathe("edge", [(R + 0.02, 0), (R, z - 0.03), (R - 0.010, z - 0.008), (R - 0.035, z)], color=ll.mix("concrete", "terracotta", 0.35), sides=96, angle=60)
    from kit_sets import chip_scatter
    dull = lambda c, t: ll.mix(c, base, t)

    def where(g):
        r, a = 11.8 * math.sqrt(g.random()), g.random() * math.tau
        return r * math.cos(a), r * math.sin(a)

    near = lambda x, y: abs(math.hypot(x, y) - loop) > 0.18 and min(math.hypot(x - q[0], y - q[1]) for q in stops) > 0.52
    chips = chip_scatter(1500, where, [dull(c, 0.40) for c in ("terracotta", "charcoal", "white", "sage", "bark", "steel")], (0.030, 0.075), z + 0.0025, rng, near)
    chips.data.attributes.remove(chips.data.attributes["clean"])
    return ll.join("SM_Plaza_24m", [top, edge, chips])
