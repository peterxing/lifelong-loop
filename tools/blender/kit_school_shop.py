"""Workshop and training machines: robot arm, lathe, electric car chassis.

Registered by kit_school.py. Things that move are separate objects with their origin on the joint.
"""
import math
import random

import kit_art as A
import kit_util as K
import ll
from kit_cars import road_wheel
from kit_fit import quads
from kit_school import METAL_LEG
from kit_school_early import done, upright
from kit_school_furniture import OAK, STEEL_LIGHT, cushion
from kit_school_tech import ALU, DARK
from kit_school_work import BRASS, gear
from mathutils import Matrix, Vector

HV = ll.mix("orange", "coral", 0.12)                       # high-voltage orange


def bone(a, b, ra, rb, n=7):
    """The outline round two circles, for arms and links: a, b are centres in (y, z)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    t = math.atan2(d.y, d.x)
    out = [(a.x + ra * math.cos(q), a.y + ra * math.sin(q)) for q in (t + math.pi / 2 + math.pi * k / n for k in range(n + 1))]
    return out + [(b.x + rb * math.cos(q), b.y + rb * math.sin(q)) for q in (t - math.pi / 2 + math.pi * k / n for k in range(n + 1))]


def drum(name, r, x0, x1, at, color, mat="LL_Gloss", sides=18, lip=0.006):
    """A cylinder lying along X from x0 to x1, at = (y, z) of its axis, with soft rims and closed ends."""
    L = x1 - x0
    o = K.lathe(name, [(0, 0), (r - lip, 0), (r, lip), (r, L - lip), (r - lip, L), (0, L)], color=color, mat=mat, sides=sides, angle=50)
    return K.place(o, (x0, at[0], at[1]), (0, 90, 0))


# ---------------------------------------------------------------- robot arm

JOINTS = [{"name": "joint_1", "parent": "SM_RobotArm", "axis": [0, 0, 1], "range": [-170, 170]}, {"name": "joint_2", "parent": "joint_1", "axis": [1, 0, 0], "range": [-60, 70]},
          {"name": "joint_3", "parent": "joint_2", "axis": [1, 0, 0], "range": [-70, 80]}, {"name": "joint_4", "parent": "joint_3", "axis": [0, -0.9845, -0.1756], "range": [-180, 180]},
          {"name": "joint_5", "parent": "joint_4", "axis": [1, 0, 0], "range": [-100, 100]}, {"name": "joint_6", "parent": "joint_5", "axis": [0, 0, 1], "range": [-360, 360]},
          {"name": "finger_l", "parent": "joint_6", "slide": [1, 0, 0], "range": [-0.012, 0.030]}, {"name": "finger_r", "parent": "joint_6", "slide": [-1, 0, 0], "range": [-0.012, 0.030]}]


@K.asset("school", "SM_RobotArm", views=[(38, 0.25, 1.15), (-60, 0.30, 1.15), (205, 0.30, 1.15)], ao_distance=0.25, extra={"joints": JOINTS, "stand": [[0.95, 0.25, -75]]})
def robot_arm():
    """A six-axis training arm holding one small brass gear. Every joint turns; `joints` in kit.json gives the chain."""
    paint, dark, cap = "loop_yellow", DARK, "loop_cream"
    P0, P1 = Vector((0, 0.86)), Vector((0.10, 1.40))
    tip = math.atan2(0.10, 0.56)
    base = [K.slab("plate", (0.52, 0.52, 0.022), (0, 0, 0), METAL_LEG, r=0.006), K.slab("column", (0.32, 0.32, 0.545), (0, 0, 0.022), "loop_green", "LL_Gloss", r=0.022, seg=2), K.slab("cap", (0.36, 0.36, 0.030), (0, 0, 0.560), METAL_LEG, r=0.008)]
    base += [ll.cylinder("bolt", 0.016, 0.014, (sx * 0.215, sy * 0.215, 0.022), "steel", "LL_Metal", sides=6) for sx in (-1, 1) for sy in (-1, 1)]
    stripes = [[(-0.150 + 0.060 * k, 0.455), (-0.120 + 0.060 * k, 0.455), (-0.095 + 0.060 * k, 0.505), (-0.125 + 0.060 * k, 0.505)] for k in range(5)]
    for t in (0, 90, 180, 270):                            # a hazard band round the pedestal
        band = ll.join("band", [K.decal("band", K.rrect(-0.142, 0.455, 0.142, 0.505, 0), (0, -0.1606, 0), "loop_yellow")] + [K.decal("dash", [(max(-0.142, min(0.142, x)), z) for x, z in q], (0, -0.1612, 0), dark) for q in stripes])
        base.append(K.place(band, (0, 0, 0), (0, 0, t)))
    base += [K.lathe("socle", [(0.130, 0.0), (0.130, 0.028), (0.112, 0.045), (0.112, 0.095), (0, 0.095)], (0, 0, 0.590), dark, "LL_Gloss", sides=22), ll.tube("hose", K.spline([(0.0, 0.110, 0.64), (0.0, 0.215, 0.60), (0.0, 0.215, 0.40), (0.0, 0.175, 0.12)], 3), 0.015, dark, sides=6)]
    base.append(K.lathe("estop", [(0.020, 0), (0.020, 0.010), (0.026, 0.014), (0.026, 0.024), (0.016, 0.030), (0, 0.031)], (0.085, -0.160, 0.36), "red", "LL_Gloss", sides=12, rot=(90, 0, 0), colors=["loop_yellow", "loop_yellow", "red", "red", "red"]))
    j1 = [K.lathe("turret", [(0.108, 0.0), (0.112, 0.006), (0.112, 0.040), (0.095, 0.060), (0, 0.060)], (0, 0, 0.686), paint, "LL_Gloss", sides=22), drum("shoulder", 0.094, -0.052, 0.052, P0, paint, sides=22), K.slab("saddle", (0.104, 0.150, 0.120), (0, 0, 0.735), paint, "LL_Gloss", r=0.014), K.slab("motor", (0.095, 0.110, 0.125), (0, 0.125, 0.745), dark, "LL_Gloss", r=0.014)]
    j2 = []
    for s in (-1, 1):                                      # the upper arm: two plates either side of the shoulder
        x0, x1 = sorted((s * 0.056, s * 0.086))
        j2 += [K.profile_x("plate", bone(P0, P1, 0.082, 0.066), x0, x1, paint, "LL_Gloss", r=0.007), drum("cover", 0.058, *sorted((s * 0.084, s * 0.112)), P0, cap, sides=18), drum("cover", 0.046, *sorted((s * 0.084, s * 0.106)), P1, cap, sides=16)]
    mid = P0.lerp(P1, 0.52)
    j2.append(drum("spacer", 0.034, -0.060, 0.060, mid, dark, sides=12))
    j2.append(ll.tube("hose", [(0, mid.x + 0.034, mid.y - 0.17), (0, mid.x + 0.100, mid.y - 0.05), (0, mid.x + 0.110, mid.y + 0.10), (0, P1.x + 0.062, P1.y - 0.03)], 0.011, dark, sides=6))
    # forearm drawn level, then tipped down a little about the elbow
    lean = Matrix.Translation((0, P1.x, P1.y)) @ Matrix.Rotation(tip, 4, "X") @ Matrix.Translation((0, -P1.x, -P1.y))
    ring = lambda y, w, h, up=0.0: [(x, y, P1.y + up + z) for x, z in K.rrect(-w, -h, w, h, min(w, h) * 0.45, 2)]
    j3 = [drum("elbow", 0.072, -0.052, 0.052, P1, paint, sides=20), K.loft("forearm", [ring(P1.x + 0.055, 0.046, 0.050, 0.018), ring(P1.x + 0.010, 0.050, 0.064, 0.012), ring(P1.x - 0.12, 0.049, 0.056, 0.004), ring(P1.x - 0.32, 0.042, 0.043)], paint, "LL_Gloss", angle=50), K.slab("motor", (0.078, 0.110, 0.070), (0, P1.x + 0.105, P1.y - 0.022), dark, "LL_Gloss", r=0.012)]
    j3.append(K.decal("loop", K.circle(0.024, 18, (-0.17, P1.y)), (0.0496, P1.x, 0), "loop_green", (90, 0, 90), "LL_Gloss", holes=[K.circle(0.017, 18, (-0.17, P1.y))]))
    L = 0.5689
    j4 = [K.lathe("roll", [(0, 0.0), (0.040, 0.0), (0.043, 0.006), (0.043, 0.075), (0.038, 0.085), (0, 0.085)], (0, P1.x - 0.324, P1.y), dark, "LL_Gloss", sides=16, rot=(90, 0, 0))]
    j4 += [K.profile_x("fork", bone((P1.x - 0.405, P1.y), (P1.x - L, P1.y), 0.030, 0.034, 5), *sorted((s * 0.030, s * 0.047)), paint, "LL_Gloss", r=0.004) for s in (-1, 1)] + [drum("fork_cap", 0.023, *sorted((s * 0.046, s * 0.058)), (P1.x - L, P1.y), cap, sides=14, lip=0.003) for s in (-1, 1)]
    for o in j3 + j4:
        o.data.transform(lean)
        o.data.update()
    P2 = lean @ Vector((0, P1.x - L, P1.y))
    j5 = [drum("wrist", 0.033, -0.028, 0.028, (P2.y, P2.z), dark, sides=16), K.lathe("neck", [(0.026, -0.075), (0.028, -0.020), (0, -0.018)], tuple(P2), dark, "LL_Gloss", sides=14)]
    z = P2.z - 0.075
    j6 = [K.lathe("flange", [(0, -0.026), (0.034, -0.026), (0.036, -0.022), (0.036, -0.004), (0.032, 0.0), (0, 0.0)], (0, P2.y, z), "steel", "LL_Metal", sides=18), K.slab("gripper", (0.112, 0.052, 0.050), (0, P2.y, z - 0.076), dark, "LL_Gloss", r=0.010), K.slab("rail", (0.120, 0.024, 0.012), (0, P2.y, z - 0.088), "steel", "LL_Metal", r=0.002), K.decal("lamp", K.circle(0.007, 8, (0.030, z - 0.050)), (0, P2.y - 0.0266, 0), "mint", mat="LL_Emit")]
    held = gear(0.026, 12, 0.014, BRASS, (0, P2.y, z - 0.156), 0.26)
    j6.append(held)
    fingers = []
    for s, n in ((1, "finger_l"), (-1, "finger_r")):
        f = K.profile_x("finger", [(P2.y - 0.013, z - 0.088), (P2.y + 0.013, z - 0.088), (P2.y + 0.011, z - 0.160), (P2.y - 0.011, z - 0.160)], *sorted((s * 0.0275, s * 0.0415)), "steel", "LL_Metal", r=0.002)
        fingers.append(K.pivot(ll.join(n, [f, K.slab("pad", (0.004, 0.022, 0.026), (s * 0.0275, P2.y, z - 0.158), "coral", r=0)]), (s * 0.0345, P2.y, z - 0.088), n))
    out = [done("SM_RobotArm", base, 0.88, 1.03, 0, 0.6)]
    for n, parts, at in (("joint_1", j1, (0, 0, 0.686)), ("joint_2", j2, (0, P0.x, P0.y)), ("joint_3", j3, (0, P1.x, P1.y)), ("joint_4", j4, tuple(lean @ Vector((0, P1.x - 0.324, P1.y)))), ("joint_5", j5, tuple(P2)), ("joint_6", j6, (0, P2.y, z))):
        out.append(K.pivot(ll.join(n, parts), at, n))
    return out + fingers


# ---------------------------------------------------------------- lathe

def handwheel(at, r, rot=(0, 0, 0), spokes=3, color="steel"):
    """A rim, spokes, a hub and a crank handle; it faces -Y until turned."""
    p = [ll.tube("rim", [(r * math.cos(a), 0, r * math.sin(a)) for a in (k * math.tau / 16 for k in range(16))], r * 0.11, color, "LL_Metal", sides=6, closed=True), K.lathe("hub", [(r * 0.22, 0), (r * 0.22, r * 0.30), (0, r * 0.32)], (0, r * 0.14, 0), color, "LL_Metal", sides=10, rot=(90, 0, 0))]
    p += [ll.tube("spoke", [(0, 0, 0), (r * 0.97 * math.cos(a), 0, r * 0.97 * math.sin(a))], r * 0.07, color, "LL_Metal", sides=5, caps=False) for a in (k * math.tau / spokes + 0.5 for k in range(spokes))]
    p.append(K.lathe("crank", [(r * 0.10, 0), (r * 0.15, r * 0.25), (r * 0.12, r * 0.62), (0, r * 0.66)], (r * 0.88 * math.cos(0.5), -r * 0.05, r * 0.88 * math.sin(0.5)), "charcoal", "LL_Gloss", sides=8, rot=(90, 0, 0)))
    return K.place(ll.join("handwheel", p), at, rot)


@K.asset("school", "SM_Lathe", views=[(24, 0.28, 1.12), (-30, 0.40, 1.12), (0, 0.20, 2.0, (-0.05, 0, 1.0))], ao_distance=0.4, extra={"stand": [[0.05, -0.75, 180]], "spin": {"chuck": "x"}})
def lathe():
    """An engineering lathe with a brass bar in the chuck. `chuck` spins about X."""
    paint, pale, dark, zc = ll.mix("sage", "teal", 0.55), ll.mix("cream", "white", 0.4), DARK, 1.02
    p = [K.slab("cabinet", (0.52, 0.52, 0.60), (-0.58, 0.02, 0.05), paint, "LL_Gloss", r=0.016, cuts=(0.15, 0.85)), K.slab("cabinet", (0.36, 0.52, 0.60), (0.66, 0.02, 0.05), paint, "LL_Gloss", r=0.016, cuts=(0.15, 0.85))] + [K.slab("plinth", (w - 0.04, 0.46, 0.05), (x, 0.02, 0), "charcoal", r=0) for x, w in ((-0.58, 0.52), (0.66, 0.36))]
    p += [K.slab("door", (0.40, 0.012, 0.46), (-0.58, -0.243, 0.12), pale, "LL_Gloss", r=0.006), K.lathe("latch", [(0.016, 0), (0.016, 0.010), (0, 0.012)], (-0.42, -0.249, 0.36), "charcoal", "LL_Gloss", sides=10, rot=(90, 0, 0))]
    p.append(K.plate("tray", K.rrect(-0.90, -0.33, 0.90, 0.33, 0.04, 2), 0.650, 0.700, dark, "LL_Metal", r=0.006))
    p.append(K.decal("chips", A.blob([(0.02, -0.10), (0.20, -0.16), (0.42, -0.11), (0.45, 0.02), (0.25, 0.08), (0.05, 0.05)], 3), (0, 0, 0.7012), ll.mix(BRASS, "cream", 0.25), (0, 0, 0), "LL_Metal"))
    p += [K.slab("bed", (1.22, 0.24, 0.150), (0.26, 0, 0.700), paint, "LL_Gloss", r=0.014)] + [K.slab("way", (1.22, 0.045, 0.022), (0.26, y, 0.850), "steel", "LL_Metal", r=0.005) for y in (-0.085, 0.085)]
    # headstock: gearbox, controls, speed levers
    p += [K.slab("headstock", (0.50, 0.38, 0.52), (-0.60, 0, 0.700), paint, "LL_Gloss", r=0.030, seg=2, cuts=(0.3, 0.7)), K.slab("top_tray", (0.40, 0.28, 0.024), (-0.60, 0, 1.217), dark, "LL_Cloth", r=0.006), K.decal("panel", K.rrect(-0.805, 0.760, -0.395, 0.900, 0.012, 2), (0, -0.1906, 0), dark, mat="LL_Gloss"), K.decal("chart", K.rrect(-0.80, 0.935, -0.53, 1.075, 0.008, 1), (0, -0.1906, 0), pale)]
    p += [K.decal("rule", K.rrect(-0.785, 0.955 + 0.024 * k, -0.545, 0.957 + 0.024 * k, 0), (0, -0.1910, 0), "steel") for k in range(5)]
    for x, zz, c in ((-0.76, 0.83, "leaf"), (-0.70, 0.83, "loop_yellow")):
        p.append(K.lathe("button", [(0.017, 0), (0.017, 0.008), (0.012, 0.012), (0, 0.012)], (x, -0.1906, zz), c, "LL_Gloss", sides=10, rot=(90, 0, 0)))
    p += [K.lathe("estop_plate", [(0.036, 0), (0.036, 0.004), (0, 0.004)], (-0.60, -0.1906, 0.83), "loop_yellow", "LL_Gloss", sides=14, rot=(90, 0, 0)), K.lathe("estop", [(0.014, 0.004), (0.014, 0.016), (0.026, 0.020), (0.026, 0.032), (0.016, 0.038), (0, 0.039)], (-0.60, -0.1906, 0.83), "red", "LL_Gloss", sides=14, rot=(90, 0, 0))]
    for x, a in ((-0.49, 25), (-0.43, -20)):
        d = Vector((math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
        q = Vector((x, -0.205, 1.02))
        p += [K.lathe("lever_hub", [(0.020, 0), (0.020, 0.020), (0, 0.022)], (x, -0.190, 1.02), "steel", "LL_Metal", sides=10, rot=(90, 0, 0)), ll.tube("lever", [q, q + d * 0.085], 0.006, "steel", "LL_Metal", sides=6), ll.sphere("lever_knob", 0.014, tuple(q + d * 0.092), "charcoal", "LL_Gloss", detail=1)]
    # tailstock
    p += [K.slab("tail_foot", (0.17, 0.23, 0.050), (0.66, 0, 0.872), paint, "LL_Gloss", r=0.010), K.slab("tail_body", (0.150, 0.120, 0.175), (0.66, 0, 0.918), paint, "LL_Gloss", r=0.030, seg=2), ll.tube("quill", [(0.590, 0, zc), (0.470, 0, zc), (0.440, 0, zc), (0.395, 0, zc)], [0.026, 0.026, 0.020, 0.001], "steel", "LL_Metal", sides=12), handwheel((0.775, 0, zc), 0.062, (0, 0, 90))]
    p.append(ll.tube("tail_lever", [(0.66, -0.05, 1.095), (0.70, -0.10, 1.150)], 0.006, "steel", "LL_Metal", sides=5))
    # carriage
    x = 0.13
    p += [K.slab("saddle", (0.27, 0.36, 0.030), (x, -0.010, 0.873), paint, "LL_Gloss", r=0.008), K.slab("apron", (0.27, 0.050, 0.165), (x, -0.185, 0.725), paint, "LL_Gloss", r=0.012), handwheel((x - 0.065, -0.222, 0.800), 0.055), K.slab("cross_slide", (0.105, 0.30, 0.036), (x, -0.045, 0.903), "steel", "LL_Metal", r=0.006), handwheel((x, -0.215, 0.920), 0.034)]
    p += [K.slab("top_slide", (0.085, 0.13, 0.034), (x, -0.085, 0.939), dark, "LL_Metal", r=0.005, rot=(0, 0, 20)), K.slab("tool_post", (0.074, 0.074, 0.062), (x, -0.075, 0.973), "steel", "LL_Metal", r=0.006), K.slab("tool", (0.018, 0.105, 0.016), (x - 0.022, -0.050, 0.998), dark, "LL_Metal", r=0), K.slab("insert", (0.018, 0.012, 0.012), (x - 0.022, 0.001, 1.003), BRASS, "LL_Metal", r=0)]
    p += [ll.cylinder("bolt", 0.0065, 0.018, (x + sx * 0.024, -0.075 + sy * 0.024, 1.035), "charcoal", "LL_Metal", sides=6) for sx in (-1, 1) for sy in (-1, 1)] + [ll.tube("post_lever", [(x, -0.075, 1.040), (x + 0.02, -0.090, 1.060), (x + 0.075, -0.125, 1.085)], 0.0055, "steel", "LL_Metal", sides=5)]
    p += [ll.tube("rod", [(-0.36, -0.150, zz), (0.86, -0.150, zz)], rr, "steel", "LL_Metal", sides=8) for zz, rr in ((0.790, 0.013), (0.745, 0.009))] + [K.slab("rod_end", (0.040, 0.060, 0.110), (0.86, -0.140, 0.720), paint, "LL_Gloss", r=0.008)]
    p.append(K.slab("splash", (1.62, 0.018, 0.52), (0.06, 0.300, 0.690), pale, "LL_Gloss", r=0.006))
    p.append(ll.tube("brake", [(-0.32, -0.200, 0.135), (0.48, -0.200, 0.135)], 0.013, "loop_yellow", "LL_Gloss", sides=7))
    p += [ll.tube("lamp_arm", K.spline([(0.36, 0.285, 1.10), (0.36, 0.265, 1.34), (0.30, 0.14, 1.47), (0.24, 0.05, 1.43)], 3), 0.010, dark, "LL_Gloss", sides=6)]
    shade = [K.lathe("shade", [(0.056, -0.050), (0.058, -0.045), (0.030, 0.0), (0.016, 0.020), (0, 0.022)], color="loop_yellow", mat="LL_Gloss", sides=14), K.decal("lit", K.circle(0.050, 14), (0, 0, -0.040), ll.mix("sun", "white", 0.6), (180, 0, 0), "LL_Emit")]
    p.append(K.place(ll.join("lamp", shade), (0.235, 0.045, 1.415), (-24, 14, 0)))
    arc = [(0.165 * math.cos(a), 0.165 * math.sin(a)) for a in (math.radians(20 + 14 * k) for k in range(10))]
    vs = [(gx, y, zc + zz) for gx in (-0.345, -0.215) for y, zz in arc]
    guard = K.double(ll.mesh("guard", vs, [(k, k + 1, 11 + k, 10 + k) for k in range(9)], ll.mix("glass", "white", 0.4), "LL_GlassClear", smooth=True))
    p += [ll.tube("guard_rim", [(gx, y, zc + zz) for y, zz in arc], 0.006, "loop_yellow", "LL_Gloss", sides=4) for gx in (-0.345, -0.215)]
    c = [K.lathe("chuck", [(0, 0.0), (0.082, 0.0), (0.092, 0.008), (0.092, 0.060), (0.084, 0.068), (0.034, 0.068), (0.030, 0.050), (0, 0.050)], color="steel", mat="LL_Metal", sides=22, angle=45)]
    for k in range(3):
        a = math.tau * k / 3 + 0.4
        c.append(K.place(K.slab("jaw", (0.052, 0.024, 0.030), (0.047, 0, 0.066), dark, "LL_Metal", r=0.003), (0, 0, 0), (0, 0, math.degrees(a))))
        c.append(K.place(ll.cylinder("key", 0.008, 0.003, (0, 0, 0), "charcoal", "LL_Metal", sides=4), (0.0905 * math.cos(a + 1.05), 0.0905 * math.sin(a + 1.05), 0.034), (0, 90, math.degrees(a + 1.05))))
    c.append(K.lathe("bar", [(0.021, 0.050), (0.021, 0.340), (0.015, 0.350), (0.015, 0.440), (0.013, 0.445), (0.012, 0.560), (0, 0.560)], color=BRASS, mat="LL_Metal", sides=12, angle=40))
    chuck = K.place(ll.join("chuck", c), (-0.350, 0, zc), (0, 90, 0))
    body = done("SM_Lathe", p, 0.90, 1.03)
    return [ll.join("SM_Lathe", [body, guard]), K.pivot(chuck, (-0.350, 0, zc), "chuck")]


# ---------------------------------------------------------------- electric car chassis

def coil(at, r, h, turns, wire, color, n=9):
    x, y, z = at
    k = int(turns * n)
    return ll.tube("coil", [(x + r * math.cos(math.tau * i / n), y + r * math.sin(math.tau * i / n), z + h * i / k) for i in range(k + 1)], wire, color, "LL_Gloss", sides=4)


@K.asset("school", "SM_EVChassis", views=[(35, 0.35, 1.15), (150, 0.35, 1.15), (0, 1.1, 1.1), (60, 0.30, 2.3, (0.2, 1.2, 0.6))], size=(1000, 640), ao_distance=0.35, extra={"stand": [[1.35, 0.4, -90], [-1.35, -0.6, 90]], "axle_z": 0.60})
def ev_chassis():
    """An electric car with its clothes off, on stands at working height: battery, motor, cooling, steering, brakes. Wheels spin."""
    rail, dark, teal = ALU, DARK, ll.mix("teal", "white", 0.08)
    za, yf, yr, tr = 0.60, -1.36, 1.34, 0.76               # axle height, axles, half track
    p = []
    for s in (-1, 1):
        p += [K.slab("sill", (0.10, 2.10, 0.13), (s * 0.74, 0.0, 0.50), rail, "LL_Metal", r=0.018), K.slab("front_rail", (0.085, 1.00, 0.11), (s * 0.44, -1.47, 0.56), rail, "LL_Metal", r=0.016), K.slab("rear_rail", (0.085, 0.95, 0.11), (s * 0.44, 1.45, 0.56), rail, "LL_Metal", r=0.016)]
        for y in (yf, yr):                                 # suspension towers
            p.append(K.slab("tower", (0.16, 0.20, 0.36), (s * 0.45, y, 0.64), rail, "LL_Metal", r=0.020, taper=(0.8, 0.8)))
    p += [K.slab("cross", (1.58, 0.10, 0.12), (0, y, 0.505), rail, "LL_Metal", r=0.016) for y in (-1.02, 1.02)] + [K.slab("bumper", (1.36, 0.075, 0.13), (0, y, 0.545), rail, "LL_Metal", r=0.024, seg=2) for y in (-2.00, 1.95)]
    # battery: a tray of ten modules, one with its cover off
    p += [K.plate("tray", K.rrect(-0.67, -0.95, 0.67, 0.95, 0.05, 3), 0.450, 0.560, dark, "LL_Gloss", r=0.008)]
    items, y0 = [], -0.90
    for r in range(5):
        for c in range(2):
            x, y = (c - 0.5) * 0.64, y0 + 0.36 * (r + 0.5)
            opened = (r, c) == (1, 1)
            p.append(K.slab("module", (0.60, 0.335, 0.085), (x, y, 0.556), STEEL_LIGHT if opened else teal, "LL_Metal" if opened else "LL_Gloss", r=0.008))
            if opened:
                for i in range(9):
                    for j in range(5):
                        cx, cy = x - 0.248 + 0.062 * i, y - 0.122 + 0.061 * j
                        items.append((((cx - 0.021, cy - 0.021, 0.6416), (cx + 0.021, cy - 0.021, 0.6416), (cx + 0.021, cy + 0.021, 0.6416), (cx - 0.021, cy + 0.021, 0.6416)), "mint" if (i + j) % 2 else "sky"))
            else:
                items.append((((x - 0.19, y - 0.045, 0.6416), (x + 0.19, y - 0.045, 0.6416), (x + 0.19, y + 0.045, 0.6416), (x - 0.19, y + 0.045, 0.6416)), ll.mix(teal, "white", 0.28)))
            p.append(K.slab("busbar", (0.040, 0.10, 0.012), (x + (0.255 if c == 0 else -0.255), y + 0.18, 0.642), HV, "LL_Gloss", r=0) if r < 4 else K.slab("link", (0.10, 0.040, 0.012), (0, y, 0.642), HV, "LL_Gloss", r=0) if c == 0 else K.slab("fuse", (0.07, 0.05, 0.03), (0.30, y + 0.10, 0.641), "loop_yellow", "LL_Gloss", r=0.004))
    p.append(quads("cells", items))
    # rear drive unit
    p += [drum("motor", 0.150, -0.30, 0.10, (yr, za), STEEL_LIGHT, "LL_Metal", 20, 0.014), drum("gearbox", 0.170, 0.09, 0.24, (yr, za), ll.mix("steel", "charcoal", 0.25), "LL_Metal", 18, 0.020), K.slab("inverter", (0.40, 0.30, 0.10), (-0.06, yr - 0.02, 0.742), teal, "LL_Gloss", r=0.016)]
    p += [drum("fin", 0.160, -0.262 + 0.080 * k, -0.246 + 0.080 * k, (yr, za), STEEL_LIGHT, "LL_Metal", 16, 0.002) for k in range(4)]
    p += [ll.tube("half_shaft", [(s * a, yr, za) for a in (0.22, 0.31, 0.33, 0.55, 0.57, 0.68)], [0.040, 0.052, 0.020, 0.020, 0.052, 0.038], dark, "LL_Metal", sides=10) for s in (-1, 1)]
    # front: charger, 12-volt battery, radiator with a fan, coolant bottle
    p += [K.slab("charger", (0.44, 0.34, 0.15), (0.10, -1.26, 0.665), teal, "LL_Gloss", r=0.016), K.slab("small_battery", (0.22, 0.16, 0.17), (-0.26, -1.22, 0.665), "charcoal", "LL_Gloss", r=0.010)] + [ll.cylinder("terminal", 0.012, 0.022, (-0.26 + s * 0.07, -1.22, 0.835), c, "LL_Metal", sides=8) for s, c in ((-1, "red"), (1, "steel"))]
    p += [K.slab("fin_plate", (0.30, 0.012, 0.020), (0.10, -1.36 + 0.05 * k, 0.814), ll.mix(teal, "white", 0.2), "LL_Gloss", r=0) for k in range(5)]
    p += [K.slab("radiator", (0.80, 0.055, 0.36), (0, -1.885, 0.60), dark, "LL_Metal", r=0.010), K.slab("radiator_tank", (0.055, 0.075, 0.37), (-0.42, -1.885, 0.595), rail, "LL_Metal", r=0.010), K.slab("radiator_tank", (0.055, 0.075, 0.37), (0.42, -1.885, 0.595), rail, "LL_Metal", r=0.010)]
    p.append(ll.tube("fan_ring", [(0.150 * math.cos(a), -1.840, 0.78 + 0.150 * math.sin(a)) for a in (k * math.tau / 18 for k in range(18))], 0.012, "charcoal", "LL_Gloss", sides=5, closed=True))
    p += [K.place(K.place(K.slab("vane", (0.045, 0.006, 0.130), (0, 0, 0.012), "loop_cream", "LL_Gloss", r=0), (0, 0, 0), (0, 0, 28)), (0, 0, 0), (0, 60 * k, 0)) for k in range(6)]
    for o in p[-6:]:
        K.place(o, (0, -1.842, 0.78))
    p += [K.lathe("fan_hub", [(0.032, 0), (0.028, 0.018), (0, 0.020)], (0, -1.834, 0.78), "charcoal", "LL_Gloss", sides=10, rot=(-90, 0, 0)), K.slab("coolant", (0.13, 0.11, 0.15), (0.52, -1.70, 0.665), ll.mix("mint", "white", 0.5), "LL_Gloss", r=0.022), K.lathe("coolant_cap", [(0.028, 0), (0.028, 0.022), (0, 0.024)], (0.52, -1.70, 0.812), "coral", "LL_Gloss", sides=10)]
    # cables and hoses
    for pts, r, c in (([(0.10, -1.09, 0.72), (0.12, -1.00, 0.74), (0.02, -0.92, 0.70), (0.0, -0.86, 0.655)], 0.016, HV), ([(-0.05, 0.90, 0.655), (-0.05, 1.02, 0.72), (-0.10, 1.12, 0.80), (-0.10, 1.20, 0.815)], 0.016, HV), ([(0.06, 0.90, 0.655), (0.07, 1.02, 0.73), (0.03, 1.12, 0.80), (0.03, 1.20, 0.815)], 0.016, HV),
                      ([(0.30, -1.25, 0.76), (0.50, -1.20, 0.78), (0.72, -0.95, 0.74), (0.735, -0.80, 0.645)], 0.014, HV), ([(0.38, -1.85, 0.86), (0.48, -1.78, 0.90), (0.52, -1.72, 0.835)], 0.013, dark), ([(-0.38, -1.85, 0.70), (-0.36, -1.60, 0.76), (-0.10, -1.45, 0.76), (-0.05, -1.40, 0.74)], 0.015, ll.mix("sea", "teal", 0.3))):
        p.append(ll.tube("cable", K.spline(pts, 2), r, c, "LL_Gloss", sides=5))
    p += [K.slab("port", (0.05, 0.13, 0.13), (0.775, -0.80, 0.62), "loop_cream", "LL_Gloss", r=0.014), K.lathe("port_face", [(0.044, 0), (0.044, 0.006), (0, 0.006)], (0.800, -0.80, 0.685), "charcoal", "LL_Gloss", sides=12, rot=(0, 90, 0))]
    # steering: rack, tie rods, column and wheel on the right, a bare seat
    p += [ll.tube("rack", [(-0.40, yf + 0.16, 0.56), (0.40, yf + 0.16, 0.56)], 0.026, "steel", "LL_Metal", sides=8)] + [ll.tube("tie_rod", [(s * 0.38, yf + 0.16, 0.56), (s * 0.64, yf + 0.12, 0.57)], 0.012, "steel", "LL_Metal", sides=6) for s in (-1, 1)]
    hub = Vector((-0.36, -0.60, 1.08))
    p += [ll.tube("column", [(-0.30, yf + 0.16, 0.58), (-0.34, -0.98, 0.78), hub], 0.016, "steel", "LL_Metal", sides=7), ll.tube("dash_beam", [(-0.72, -0.88, 0.82), (0.72, -0.88, 0.82)], 0.026, rail, "LL_Metal", sides=8)] + [ll.tube("dash_leg", [(s * 0.72, -0.88, 0.82), (s * 0.74, -0.90, 0.60)], 0.022, rail, "LL_Metal", sides=7, caps=False) for s in (-1, 1)]
    wheel = [ll.tube("steer", [(0.175 * math.cos(a), 0.175 * math.sin(a), 0) for a in (k * math.tau / 20 for k in range(20))], 0.015, "charcoal", "LL_Gloss", sides=6, closed=True), K.lathe("boss", [(0.050, -0.015), (0.052, 0.008), (0.036, 0.020), (0, 0.022)], color="charcoal", mat="LL_Gloss", sides=14)] + [ll.tube("arm", [(0, 0, 0), (0.17 * math.cos(a), 0.17 * math.sin(a), 0)], 0.011, "steel", "LL_Metal", sides=5, caps=False) for a in (math.pi * 0.0, math.pi, math.pi * 1.5)]
    p.append(K.place(ll.join("wheel", wheel), tuple(hub), (-62 + 0, 0, 0)))
    sc = ll.mix("charcoal", "warm_grey", 0.25)
    p += [K.slab("seat_rail", (0.40, 0.44, 0.030), (-0.36, 0.02, 0.645), rail, "LL_Metal", r=0.004), cushion((0.48, 0.48, 0.11), (-0.36, 0.02, 0.675), sc, 0.035, puff=0.05)]
    b = cushion((0.46, 0.60, 0.10), (0, 0, 0), sc, 0.035, puff=0.12)
    p += [K.place(K.place(b, (0, 0, 0), (90, 0, 0)), (-0.36, 0.295, 1.065), (-14, 0, 0)), K.slab("head", (0.26, 0.09, 0.15), (-0.36, 0.385, 1.36), sc, "LL_Cloth", r=0.032, rot=(-14, 0, 0)), ll.tube("post", [(-0.36, 0.345, 1.26), (-0.36, 0.385, 1.40)], 0.010, "steel", "LL_Metal", sides=5)]
    # each corner: arms, spring, disc, caliper
    for s in (-1, 1):
        for y in (yf, yr):
            x1 = s * 0.635
            p += [ll.tube("arm", [(s * 0.44, y - 0.17, 0.52), (x1, y, 0.50), (s * 0.44, y + 0.17, 0.52)], 0.019, dark, "LL_Metal", sides=6), ll.tube("link", [(s * 0.44, y, 0.90), (x1, y, 0.72)], 0.015, dark, "LL_Metal", sides=6), K.slab("upright", (0.050, 0.10, 0.26), (x1, y, 0.475), rail, "LL_Metal", r=0.010)]
            p += [ll.tube("damper", [(s * 0.575, y + 0.055, 0.520), (s * 0.50, y + 0.055, 0.96)], 0.018, "steel", "LL_Metal", sides=7), K.lathe("mount", [(0.045, 0), (0.045, 0.014), (0, 0.018)], (s * 0.50, y + 0.055, 0.955), dark, "LL_Metal", sides=10)]
            spring = coil((0, 0, 0), 0.042, 0.235, 4.5, 0.0088, "coral", 7)
            K.place(spring, (0, 0, 0), (0, -s * 9.7, 0))
            p.append(K.place(spring, (s * 0.550, y + 0.055, 0.690)))
            p += [drum("disc", 0.152, *sorted((s * 0.660, s * 0.676)), (y, za), "steel", "LL_Metal", 14, 0.002), K.slab("caliper", (0.050, 0.075, 0.13), (s * 0.668, y + 0.125, za - 0.02), "coral", "LL_Gloss", r=0.012)]
    # four yellow stands under the sills
    for s in (-1, 1):
        for y in (-0.80, 0.80):
            p += [K.slab("stand_foot", (0.26, 0.26, 0.014), (s * 0.74, y, 0), "loop_yellow", "LL_Gloss", r=0.004), K.slab("stand", (0.17, 0.17, 0.32), (s * 0.74, y, 0.014), "loop_yellow", "LL_Gloss", r=0.010, taper=(0.42, 0.42)), ll.tube("stand_post", [(s * 0.74, y, 0.32), (s * 0.74, y, 0.47)], 0.024, "steel", "LL_Metal", sides=8), K.slab("saddle", (0.10, 0.12, 0.034), (s * 0.74, y, 0.466), "steel", "LL_Metal", r=0.006)]
    body = done("SM_EVChassis", p, 0.92, 1.03, 0.0, 1.0)
    wheels = []
    for tag, s, y in (("wheel_fl", 1, yf), ("wheel_fr", -1, yf), ("wheel_rl", 1, yr), ("wheel_rr", -1, yr)):
        o = road_wheel(tag, 0.315, 0.20, s * 0.80, y, s, None, 5)
        o.location = (s * 0.80, y, za)
        wheels.append(o)
    return [body] + wheels
