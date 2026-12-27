"""Makers, carers and stargazers: 3D printer, server rack, nursing bed, drone kit, telescope, sewing kit.

Registered by kit_school.py. Things that move are separate objects with their origin on the hinge, slide or pivot.
"""
import math
import random

import kit_art as A
import kit_util as K
import ll
from kit_fit import quads
from kit_school import METAL_LEG, WARM_WHITE
from kit_school_early import done, upright
from kit_school_furniture import OAK, STEEL_LIGHT, WALNUT, cushion
from kit_school_life import strap
from kit_school_tech import ALU, DARK
from kit_school_work import BRASS
from mathutils import Matrix, Vector


# ---------------------------------------------------------------- 3D printer

@K.asset("school", "SM_3DPrinter", views=[(26, 0.22, 1.15), (0, 0.12, 1.4), (205, 0.25, 1.15)], ao_distance=0.10, extra={"slide": {"head": {"axis": "x", "range": [-0.11, 0.11]}}})
def printer_3d():
    """A closed printer, two thirds of the way through a small yellow bus. `head` slides along X."""
    w, d, h = 0.46, 0.46, 0.54
    shell, trim = ll.mix("loop_cream", "white", 0.4), "loop_green"
    p = [K.slab("base", (w, d, 0.105), (0, 0, 0.012), shell, "LL_Gloss", r=0.016, seg=2), K.slab("roof", (w, d, 0.050), (0, 0, h - 0.050), shell, "LL_Gloss", r=0.016, seg=2), K.slab("belt", (w + 0.002, d + 0.002, 0.010), (0, 0, 0.100), trim, "LL_Gloss", r=0.002)]
    p += [K.slab("post", (0.040, 0.040, h - 0.13), (sx * (w / 2 - 0.022), sy * (d / 2 - 0.022), 0.100), shell, "LL_Gloss", r=0.009) for sx in (-1, 1) for sy in (-1, 1)] + [K.lathe("foot", [(0.020, 0), (0.022, 0.014)], (sx * 0.18, sy * 0.18, 0), "charcoal", sides=9) for sx in (-1, 1) for sy in (-1, 1)]
    p += [K.slab("wall", (0.008, d - 0.07, h - 0.14), (s * (w / 2 - 0.012), 0, 0.105), ll.mix(shell, "steel", 0.15), r=0) for s in (-1, 1)] + [K.slab("wall", (w - 0.07, 0.008, h - 0.14), (0, d / 2 - 0.012, 0.105), ll.mix(shell, "steel", 0.15), r=0)]
    p += [K.decal("panel", K.rrect(0.065, 0.032, 0.185, 0.090, 0.006, 2), (0, -d / 2 - 0.0005, 0), DARK, mat="LL_Gloss"), K.decal("lcd", K.rrect(0.073, 0.040, 0.150, 0.083, 0.003, 1), (0, -d / 2 - 0.0010, 0), ll.mix("sky", "mint", 0.4), mat="LL_Emit"), K.decal("bar", K.rrect(0.080, 0.048, 0.126, 0.055, 0.002, 1), (0, -d / 2 - 0.0014, 0), "loop_yellow", mat="LL_Emit"), K.lathe("dial", [(0.012, 0), (0.012, 0.008), (0.009, 0.011), (0, 0.011)], (0.168, -d / 2 - 0.0006, 0.061), "coral", "LL_Gloss", sides=12, rot=(90, 0, 0))]
    p.append(K.slab("glow", (0.30, 0.018, 0.008), (0, -d / 2 + 0.050, h - 0.058), ll.mix("sun", "white", 0.75), "LL_Emit", r=0))
    # inside: bed, screws, gantry rods and the job
    zb = 0.200
    p += [K.slab("bed", (0.30, 0.29, 0.010), (0, 0.010, zb), DARK, "LL_Metal", r=0.003), K.slab("bed_arm", (0.05, 0.10, 0.016), (0, 0.17, zb - 0.016), "steel", "LL_Metal", r=0)] + [ll.tube("screw", [(x, 0.195, 0.110), (x, 0.195, h - 0.05)], 0.006, "steel", "LL_Metal", sides=6, caps=False) for x in (-0.10, 0.10)]
    p += [ll.tube("rod", [(-0.195, y, 0.386), (0.195, y, 0.386)], 0.0045, "steel", "LL_Metal", sides=6, caps=False) for y in (-0.018, 0.018)] + [ll.tube("side_rod", [(s * 0.195, -0.175, 0.386), (s * 0.195, 0.180, 0.386)], 0.0045, "steel", "LL_Metal", sides=6, caps=False) for s in (-1, 1)] + [K.slab("carriage", (0.020, 0.062, 0.030), (s * 0.195, 0, 0.371), trim, "LL_Gloss", r=0.004) for s in (-1, 1)]
    y0, z, job = 0.0, zb + 0.010, "loop_yellow"            # the bus is printed lying along X, windows open, top not there yet
    p += [K.slab("brim", (0.205, 0.095, 0.0012), (0, y0, z), job, "LL_Gloss", r=0)]
    p += [K.slab("layer", (0.180 - 0.002 * (k % 2), 0.072 - 0.002 * (k % 2), 0.0125), (0, y0, z + 0.0010 + 0.0125 * k), K.dim(job, 1.0 - 0.05 * (k % 2)), "LL_Gloss", r=0.0012) for k in range(4)]
    for k in range(5):
        p += [K.slab("pillar", (0.008, 0.070, 0.028), (-0.084 + 0.042 * k, y0, z + 0.051), job, "LL_Gloss", r=0)]
    p.append(K.slab("deck", (0.178, 0.071, 0.006), (0, y0, z + 0.079), K.dim(job, 0.96), "LL_Gloss", r=0.0012))
    p += [K.slab("layer", (0.178 - 0.002 * (k % 2), 0.071 - 0.002 * (k % 2), 0.0110), (0, y0, z + 0.085 + 0.011 * k), K.dim(job, 1.0 - 0.05 * (k % 2)), "LL_Gloss", r=0.0012) for k in range(2)]
    p += [K.lathe("wheel", [(0.013, 0), (0.013, 0.006), (0, 0.006)], (x, y0 - 0.036, z + 0.014), job, "LL_Gloss", sides=10, rot=(90, 0, 0)) for x in (-0.055, 0.055)]
    # spool on the back, filament running in over the top
    p += [K.lathe("spool", [(0.030, 0), (0.095, 0), (0.095, 0.006), (0.078, 0.008), (0.078, 0.052), (0.095, 0.054), (0.095, 0.060), (0.030, 0.060), (0.030, 0.0)], (0, d / 2 + 0.006, 0.33), job, "LL_Gloss", sides=20, rot=(-90, 0, 0), colors=["charcoal", "charcoal", "charcoal", job, "charcoal", "charcoal", "charcoal", "charcoal"]), ll.tube("filament", K.spline([(0.070, d / 2 + 0.035, 0.40), (0.05, d / 2 + 0.030, 0.55), (0.02, 0.12, 0.575), (0.0, 0.05, h - 0.004)], 3), 0.0030, job, "LL_Gloss", sides=4)]
    # the door: tinted clear, shut
    q = K.rrect(-0.200, 0.122, 0.200, h - 0.060, 0.016, 3)
    p.append(K.plate("door_frame", K.rrect(-0.208, 0.114, 0.208, h - 0.052, 0.020, 3), 0, 0.008, DARK, "LL_Gloss", r=0.002, holes=[K.offset_loop(q, -0.006)], rot=(90, 0, 0)))
    K.place(p[-1], (0, -d / 2 + 0.006, 0))
    p.append(K.slab("handle", (0.012, 0.016, 0.070), (-0.186, -d / 2 - 0.008, 0.290), trim, "LL_Gloss", r=0.004))
    body = done("SM_3DPrinter", p, 0.93, 1.03)
    pane = K.decal("pane", q, (0, -d / 2 + 0.002, 0), ll.mix("glass", "white", 0.45), mat="LL_GlassClear")
    head = [K.slab("block", (0.062, 0.058, 0.052), (0, 0, 0.360), DARK, "LL_Gloss", r=0.007), K.slab("fan", (0.046, 0.010, 0.040), (0, -0.034, 0.366), trim, "LL_Gloss", r=0.004), K.lathe("nozzle", [(0.0015, 0.0), (0.006, 0.008), (0.010, 0.010), (0.010, 0.036)], (0, 0, 0.326), BRASS, "LL_Metal", sides=8), ll.tube("lead", K.spline([(0, 0.01, 0.410), (0, 0.03, 0.450), (0.03, 0.09, 0.468), (0.06, 0.16, 0.470)], 3), 0.0055, "charcoal", sides=5)]
    return [ll.join("SM_3DPrinter", [body, pane]), K.pivot(K.place(ll.join("head", head), (0.042, 0, 0)), (0.042, 0, 0.386), "head")]


# ---------------------------------------------------------------- server rack

@K.asset("school", "SM_ServerRack", views=[(24, 0.12, 1.12), (0, 0.05, 1.9, (0, 0, 1.25)), (205, 0.14, 1.12)], ao_distance=0.25, extra={"hinge": {"door": {"axis": "z", "open_deg": 110}}})
def server_rack():
    """A 42U rack: switches, a colour-coded patch panel, eight servers and their small lights. `door` swings on its left edge."""
    w, d, h, rng = 0.62, 1.00, 2.04, random.Random(40)
    p = [K.slab("roof", (w, d, 0.05), (0, 0, h - 0.05), DARK, "LL_Gloss", r=0.012), K.slab("floor", (w, d, 0.07), (0, 0, 0.045), DARK, "LL_Gloss", r=0.012)] + [K.slab("post", (0.048, 0.050, h - 0.10), (sx * (w / 2 - 0.024), sy * (d / 2 - 0.032), 0.06), DARK, "LL_Gloss", r=0.008) for sx in (-1, 1) for sy in (-1, 1)]
    p += [K.slab("side", (0.014, d - 0.10, h - 0.12), (s * (w / 2 - 0.009), 0, 0.075), ll.mix(DARK, "steel", 0.10), "LL_Gloss", r=0) for s in (-1, 1)] + [K.slab("rear", (w - 0.09, 0.014, h - 0.12), (0, d / 2 - 0.018, 0.075), ll.mix(DARK, "steel", 0.10), "LL_Gloss", r=0)]
    p += [K.lathe("foot", [(0.024, 0), (0.024, 0.012), (0.012, 0.016), (0.012, 0.05)], (sx * 0.24, sy * 0.42, 0), "charcoal", sides=9) for sx in (-1, 1) for sy in (-1, 1)]
    p += [K.decal("grille", K.rrect(-0.20, 0.16 + 0.030 * k, 0.20, 0.175 + 0.030 * k, 0.006, 1), (0, d / 2 - 0.0105, 0), K.dim(DARK, 0.55), (90, 0, 180)) for k in range(56) if k % 14 < 11]
    y, U, z = -d / 2 + 0.085, 0.0445, 0.135                # front of the equipment, one unit, first unit
    flat, lit = [], []

    def tile(x0, z0, x1, z1, c, up=0.0012, glow=False):
        (lit if glow else flat).append((((x0, y - up, z0), (x1, y - up, z0), (x1, y - up, z1), (x0, y - up, z1)), c))

    def unit(n, color, r=0.003):
        nonlocal z
        p.append(K.slab("unit", (0.490, 0.62, n * U - 0.005), (0, y + 0.31, z), color, "LL_Gloss", r=r))
        z += n * U
        return z - n * U, n * U - 0.005
    a, b = unit(3, ll.mix(DARK, "steel", 0.22))            # battery backup
    tile(-0.21, a + 0.025, -0.06, a + 0.095, ll.mix("mint", "teal", 0.2), glow=True)
    for k in range(9):
        tile(0.02 + 0.021 * k, a + 0.020, 0.032 + 0.021 * k, a + b - 0.020, K.dim(DARK, 0.6))
    for s in range(8):                                     # servers: eight drive trays, two lights each
        a, b = unit(2, ll.mix("steel", "white", 0.12 + 0.05 * (s % 2)))
        for k in range(8):
            x = -0.205 + 0.049 * k
            tile(x, a + 0.012, x + 0.043, a + b - 0.012, K.vary(ll.mix(DARK, "steel", 0.25), 0.06, rng))
            tile(x + 0.005, a + 0.018, x + 0.012, a + 0.025, "mint" if rng.random() < 0.8 else "loop_yellow", 0.0020, True)
            tile(x + 0.017, a + 0.018, x + 0.024, a + 0.025, "sky" if rng.random() < 0.6 else ll.mix("navy", "sea", 0.4), 0.0020, True)
        tile(0.196, a + 0.020, 0.226, a + 0.050, "coral" if s == 5 else "sea")
        if s in (2, 5):
            unit(1, DARK)
    z += U
    ports = []
    for n in range(2):                                     # patch panels
        a, b = unit(1, ll.mix("loop_cream", "white", 0.3))
        for k in range(16):
            x = -0.212 + 0.0275 * k
            tile(x, a + 0.011, x + 0.018, a + b - 0.011, "charcoal")
            ports.append((n, k, x + 0.009, a + b / 2))
    for n in range(2):                                     # switches
        a, b = unit(1, ll.mix("teal", "navy", 0.35))
        for k in range(16):
            x = -0.212 + 0.0275 * k
            tile(x, a + 0.008, x + 0.018, a + b - 0.016, "charcoal")
            tile(x + 0.002, a + b - 0.012, x + 0.008, a + b - 0.007, "mint" if rng.random() < 0.7 else "orange", glow=True)
            if (k + n) % 2 == 0:
                q = next(o for o in ports if o[0] == n and o[1] == (k * 3 + n) % 16)
                c = ("coral", "loop_yellow", "sea", "mint", "lilac", "orange")[(k + n) % 6]
                p.append(ll.tube("patch", K.spline([(q[2], y - 0.004, q[3]), (q[2], y - 0.030, q[3] - 0.004), ((q[2] + x) / 2, y - 0.042 - 0.002 * (k % 5), (q[3] + a) / 2 - 0.012), (x + 0.009, y - 0.030, a + 0.012), (x + 0.009, y - 0.004, a + 0.016)], 2), 0.0032, c, "LL_Gloss", sides=4))
    unit(1, DARK)
    unit(2, DARK)
    p += [K.slab("rail", (0.022, 0.026, h - 0.17), (s * 0.258, y + 0.006, 0.12), "steel", "LL_Metal", r=0) for s in (-1, 1)]
    p += [quads("front", flat, "LL_Gloss"), quads("lights", lit, "LL_Emit")]
    p.append(ll.tube("trunk", K.spline([(0.12, 0.30, h - 0.02), (0.12, 0.30, h + 0.05), (0.13, 0.36, h + 0.11), (0.13, 0.46, h + 0.12)], 3), 0.026, "charcoal", sides=7))
    body = done("SM_ServerRack", p, 0.92, 1.03)
    yd = -d / 2 - 0.004
    door = [K.plate("door_frame", K.rrect(-w / 2 + 0.004, 0.120, w / 2 - 0.004, h - 0.055, 0.012, 2), 0, 0.020, DARK, "LL_Gloss", r=0.003, holes=[K.rrect(-w / 2 + 0.050, 0.170, w / 2 - 0.050, h - 0.105, 0.012, 2)], rot=(90, 0, 0)), K.slab("latch", (0.018, 0.018, 0.13), (-w / 2 + 0.027, -0.026, 1.02), "steel", "LL_Metal", r=0.005)]
    door.append(K.decal("pane", K.rrect(-w / 2 + 0.048, 0.168, w / 2 - 0.048, h - 0.103, 0.012, 2), (0, -0.010, 0), ll.mix("glass", "charcoal", 0.25), mat="LL_GlassClear"))
    o = K.place(ll.join("door", door), (0, yd, 0))
    return [body, K.pivot(o, (w / 2 - 0.006, yd, 0.120), "door")]


# ---------------------------------------------------------------- nursing bed

@K.asset("school", "SM_HospitalBed_Training", views=[(35, 0.35, 1.12), (-40, 0.55, 1.12), (150, 0.35, 1.12)], ao_distance=0.4, extra={"top_z": 0.70, "lie": [[0.0, -0.05, 0.72, 0]], "stand": [[0.85, 0.25, -90], [-0.85, 0.25, 90]], "note": "`manikin` is a separate object: leave it out to put a person in the bed"})
def hospital_bed():
    """A ward bed for nursing students, backrest up, drip stand ready, a training manikin under the blanket."""
    w, cream, sea = 0.94, ll.mix("loop_cream", "white", 0.45), ll.mix("sea", "teal", 0.35)
    frame, up = STEEL_LIGHT, math.radians(28)
    p = [K.slab("chassis", (0.075, 1.62, 0.060), (s * 0.30, 0, 0.165), frame, "LL_Gloss", r=0.012) for s in (-1, 1)] + [K.slab("chassis_x", (0.68, 0.070, 0.050), (0, y, 0.170), frame, "LL_Gloss", r=0.010) for y in (-0.62, 0.62)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 0.355, sy * 0.76
            p += [K.lathe("castor", [(0.020, -0.022), (0.066, -0.020), (0.070, -0.010), (0.070, 0.010), (0.066, 0.020), (0.020, 0.022)], (x, y, 0.070), "charcoal", "LL_Gloss", sides=14, rot=(0, 90, 0), colors=[frame, "charcoal", "charcoal", "charcoal", frame]), K.slab("fork", (0.060, 0.062, 0.075), (x, y, 0.110), cream, "LL_Gloss", r=0.014), K.slab("brake", (0.040, 0.050, 0.010), (x, y - 0.075, 0.095), "coral", "LL_Gloss", r=0.003)]
    p += [K.slab("lift", (0.13, 0.13, 0.36), (0, y, 0.195), cream, "LL_Gloss", r=0.018) for y in (-0.42, 0.42)] + [K.slab("skirt", (0.62, 1.50, 0.050), (0, 0, 0.500), cream, "LL_Gloss", r=0.014)]
    zd, yh = 0.560, 0.16                                   # deck height, hinge of the backrest
    seg = lambda y0, y1, t, c, m, r, z, wide=w - 0.06: K.slab("deck", (wide, y1 - y0, t), (0, (y0 + y1) / 2, z), c, m, r=r, seg=2 if t > 0.05 else 1)
    p += [seg(-0.98, yh - 0.01, 0.030, frame, "LL_Gloss", 0.006, zd), seg(-0.97, yh - 0.005, 0.115, sea, "LL_Cloth", 0.030, zd + 0.030, w - 0.09)]
    back = [seg(yh, 0.96, 0.030, frame, "LL_Gloss", 0.006, zd), seg(yh, 0.95, 0.115, sea, "LL_Cloth", 0.030, zd + 0.030, w - 0.09)]
    pil = K.stack("pillow", K.rrect(-0.29, 0.56, 0.29, 0.90, 0.07, 3), [(0.045, 0.0), (0.0, 0.040), (0.050, 0.090), (0.12, 0.100)], "white", "LL_Cloth", at=(0, 0, zd + 0.142), angle=80)
    back.append(K.clean(pil))
    tip = Matrix.Translation((0, yh, zd)) @ Matrix.Rotation(up, 4, "X") @ Matrix.Translation((0, -yh, -zd))
    for o in back:
        o.data.transform(tip)
        o.data.update()
    p += back + [ll.tube("actuator", [(0, yh - 0.30, 0.52), tuple(tip @ Vector((0, yh + 0.42, zd)))], 0.022, "steel", "LL_Metal", sides=8)]
    # head and foot boards, split side rails
    for y, hh in ((1.05, 1.02), (-1.02, 0.86)):
        board = upright("board", K.rrect(-w / 2 + 0.01, 0.40, w / 2 - 0.01, hh, (0.03, 0.03, 0.13, 0.13), 4), 0.038, cream, r=0.012, mat="LL_Gloss", holes=[K.rrect(-0.17, hh - 0.115, 0.17, hh - 0.070, 0.022, 2)])
        panel = [upright("inlay", K.rrect(-w / 2 + 0.09, 0.47, w / 2 - 0.09, hh - 0.17, 0.05, 3), 0.044, OAK, r=0.004)]
        p.append(K.place(ll.join("board", [board] + panel), (0, y + 0.02, 0)))
    for s in (-1, 1):
        for y0, y1, tilt in ((-0.34, 0.14, 0), (0.20, 0.78, 1)):
            q = K.plate("rail", K.rrect(y0, 0.655, y1, 0.955, 0.075, 3), 0, 0.028, cream, "LL_Gloss", r=0.009, holes=[K.rrect(y0 + 0.075, 0.835, y1 - 0.075, 0.905, 0.034, 2), K.rrect(y0 + 0.075, 0.725, y1 - 0.075, 0.785, 0.028, 2)])
            q.data.transform(Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
            if tilt:
                q.data.transform(Matrix.Translation((0, 0, 0.055)) @ Matrix.Translation((0, 0.49, 0.8)) @ Matrix.Rotation(up * 0.35, 4, "X") @ Matrix.Translation((0, -0.49, -0.8)))
            q.data.update()
            p += [K.place(q, (s * (w / 2 + 0.012) - 0.014, 0, 0)), ll.tube("rail_arm", [(s * (w / 2 + 0.012), (y0 + y1) / 2, 0.70), (s * (w / 2 - 0.03), (y0 + y1) / 2, 0.52)], 0.013, "steel", "LL_Metal", sides=6)]
    p += [K.slab("handset", (0.055, 0.022, 0.13), (w / 2 + 0.045, 0.42, 0.80), DARK, "LL_Gloss", r=0.008, rot=(12, 0, 0))] + [K.lathe("key", [(0.007, 0), (0.007, 0.003), (0, 0.004)], (w / 2 + 0.0725, 0.425 + 0.004 * k, 0.835 + 0.026 * k), c, "LL_Gloss", sides=7, rot=(0, 90, 0)) for k, c in enumerate(("mint", "loop_yellow", "coral"))]
    # drip stand at the head, on the bed's own socket
    x, y = -0.38, 1.10
    p += [ll.tube("drip_pole", [(x, y, 0.45), (x, y, 1.92)], 0.0105, "steel", "LL_Metal", sides=8), ll.tube("drip_hook", K.spline([(x - 0.11, y, 1.945), (x - 0.10, y, 1.915), (x, y, 1.920), (x + 0.10, y, 1.915), (x + 0.11, y, 1.945)], 2), 0.0055, "steel", "LL_Metal", sides=5)]
    p += [K.slab("bag", (0.115, 0.030, 0.185), (x + 0.10, y, 1.70), ll.mix("sky", "white", 0.55), "LL_Gloss", r=0.013), K.slab("bag_label", (0.075, 0.0315, 0.070), (x + 0.10, y, 1.76), "white", r=0), ll.tube("bag_loop", [(x + 0.10, y, 1.885), (x + 0.10, y, 1.920)], 0.004, "white", sides=4, caps=False), K.lathe("chamber", [(0.009, 0), (0.011, 0.045), (0.004, 0.050)], (x + 0.10, y, 1.645), ll.mix("sky", "white", 0.5), "LL_Gloss", sides=8), ll.tube("line", K.spline([(x + 0.10, y, 1.645), (x + 0.10, y - 0.03, 1.35), (x + 0.02, y - 0.16, 1.12), (x + 0.02, 0.66, 1.02), (-0.30, 0.40, 0.93)], 4), 0.0030, ll.mix("sky", "white", 0.5), "LL_Gloss", sides=4)]
    p.append(K.slab("folded_sheet", (0.52, 0.17, 0.050), (0, -0.86, zd + 0.145), ll.mix("mint", "white", 0.4), "LL_Cloth", r=0.018))
    body = done("SM_HospitalBed_Training", p, 0.90, 1.03)
    # the manikin: plain, friendly, clearly a doll
    skin, gown = ll.mix("D9A273", "loop_cream", 0.28), ll.mix("mint", "white", 0.25)
    top = zd + 0.145
    m = [K.loft("torso", [[(x_, y_, top + z_) for x_, z_ in ((bw * math.cos(a), bh * (0.5 + 0.5 * math.sin(a))) for a in (k * math.tau / 14 for k in range(14)))] for y_, bw, bh in ((-0.10, 0.170, 0.185), (0.10, 0.160, 0.190), (0.30, 0.175, 0.205), (0.42, 0.190, 0.195), (0.49, 0.150, 0.150), (0.525, 0.070, 0.105))], gown, "LL_Cloth", angle=75)]
    m.append(ll.tube("neck", [(0, 0.50, top + 0.075), (0, 0.585, top + 0.088)], 0.048, skin, "LL_Gloss", sides=10, caps=False))
    head = K.lathe("head", [(0, -0.112), (0.040, -0.104), (0.066, -0.078), (0.080, -0.030), (0.083, 0.015), (0.074, 0.062), (0.050, 0.096), (0.022, 0.110), (0, 0.112)], color=skin, mat="LL_Gloss", sides=16, angle=80)
    face = [head, ll.sphere("nose", 0.013, (0, -0.086, -0.012), skin, "LL_Gloss", (0.8, 1, 1.1), 1)] + [ll.sphere("ear", 0.017, (s * 0.083, 0.006, -0.008), skin, "LL_Gloss", (0.5, 0.8, 1.2), 1) for s in (-1, 1)]
    curve = lambda cx, cz, wide, dip: [(cx + wide * q, -(0.0832 * math.sqrt(max(0, 1 - ((cx + wide * q) / 0.083) ** 2)) + 0.0004), cz - dip * (1 - q * q)) for q in (-1, -0.5, 0, 0.5, 1)]
    face += [ll.tube("lid", curve(s * 0.031, 0.014, 0.014, 0.006), 0.0018, "bark_dark", sides=4) for s in (-1, 1)]
    face.append(ll.tube("smile", [(q[0], q[1] * 0.945, q[2]) for q in curve(0, -0.047, 0.018, 0.006)], 0.0018, ll.mix("terracotta", "bark", 0.3), sides=4))
    hair = K.lathe("cap", [(0.0845, 0.030), (0.0780, 0.066), (0.0535, 0.100), (0.0240, 0.115), (0, 0.117)], color=ll.mix(skin, "bark", 0.45), mat="LL_Gloss", sides=16, angle=80)
    face.append(hair)
    m.append(K.place(ll.join("head", face), (0, 0.690, top + 0.128), (-90 + 14, 0, 0)))
    for s in (-1, 1):
        m += [ll.tube("sleeve", [(s * 0.175, 0.425, top + 0.105), (s * 0.235, 0.335, top + 0.085), (s * 0.255, 0.265, top + 0.075)], [0.062, 0.058, 0.055], gown, "LL_Cloth", sides=9), ll.tube("arm", [(s * 0.252, 0.285, top + 0.075), (s * 0.268, 0.13, top + 0.062), (s * 0.245, -0.05, top + 0.075)], [0.040, 0.036, 0.027], skin, "LL_Gloss", sides=9), ll.sphere("hand", 0.036, (s * 0.238, -0.095, top + 0.078), skin, "LL_Gloss", (0.85, 1.45, 0.55), 1)]
    for o in m:                                            # everything above the hips leans back with the bed
        for v in o.data.vertices:
            k = K.smooth01((v.co.y - (yh - 0.12)) / 0.24)
            v.co = v.co.lerp(tip @ v.co, float(k))
        o.data.update()
    blanket, vs, prof = ll.mix("loop_yellow", "loop_cream", 0.35), [], [(-0.475, -0.165), (-0.470, -0.03), (-0.440, 0.012), (-0.30, 0.030), (-0.17, 0.135), (0.0, 0.175), (0.17, 0.135), (0.30, 0.030), (0.440, 0.012), (0.470, -0.03), (0.475, -0.165)]
    ys = (-0.74, -0.66, -0.45, -0.20, 0.0, 0.16)
    for j, y_ in enumerate(ys):
        lump = (0.42, 0.72, 0.68, 0.86, 1.0, 1.02)[j]
        vs += [(x_ * (1 + 0.006 * math.sin(j * 2 + i)), y_, top + (z_ * lump if z_ > 0 else z_ + 0.008 * math.sin(i + j * 1.7))) for i, (x_, z_) in enumerate(prof)]
    n = len(prof)
    cover = ll.mesh("blanket", vs, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1)], blanket, "LL_Cloth")
    K.slice_at(cover, "y", [-0.60, -0.55, 0.05, 0.10])
    ll.paint(cover, "loop_cream", where=lambda c, q: -0.60 < c.y < -0.55 or 0.05 < c.y < 0.10)
    for v in cover.data.vertices:
        k = K.smooth01((v.co.y - (yh - 0.12)) / 0.24)
        v.co = v.co.lerp(tip @ v.co, float(k))
    cover.data.update()
    ll.shade(cover, 70)
    m.append(cover)
    return [body, K.pivot(done("manikin", m, 0.94, 1.03), (0, 0, top), "manikin")]


# ---------------------------------------------------------------- drone, telescope, sewing

@K.asset("school", "SM_Drone_Kit", views=[(26, 0.55, 1.15), (-20, 0.95, 1.15)], ao_distance=0.08, extra={"used_from": "-Y", "note": "`drone` is a separate object with its origin at its centre, ready to take off"})
def drone_kit():
    """A quadcopter two propellers short of flying, on a cutting mat with its tools and radio."""
    p, mat_c, grid = [], ll.mix("teal", "loop_green", 0.35), []
    p.append(K.plate("mat", K.rrect(-0.33, -0.23, 0.33, 0.23, 0.014, 3), 0, 0.003, mat_c, r=0))
    for k in range(-6, 7):
        grid.append((((k * 0.05 - 0.0006, -0.21, 0.0034), (k * 0.05 + 0.0006, -0.21, 0.0034), (k * 0.05 + 0.0006, 0.21, 0.0034), (k * 0.05 - 0.0006, 0.21, 0.0034)), ll.mix(mat_c, "white", 0.28)))
    for k in range(-4, 5):
        grid.append((((-0.31, k * 0.05 - 0.0006, 0.0036), (0.31, k * 0.05 - 0.0006, 0.0036), (0.31, k * 0.05 + 0.0006, 0.0036), (-0.31, k * 0.05 + 0.0006, 0.0036)), ll.mix(mat_c, "white", 0.28)))
    p.append(quads("grid", grid))

    def propeller(color, r=0.066):
        vs, n = [], 6
        for side in (1, -1):
            for i in range(n + 1):
                t = i / n
                half = 0.0105 * math.sin(math.pi * (0.12 + 0.76 * t)) + 0.002
                a = math.radians(24 * (1 - 0.6 * t))
                x = side * (0.006 + (r - 0.006) * t)
                vs += [(x, side * -half * math.cos(a), -half * math.sin(a)), (x, side * half * math.cos(a), half * math.sin(a))]
        fs = [(b + 2 * i, b + 2 * i + 2, b + 2 * i + 3, b + 2 * i + 1) for b in (0, 2 * (n + 1)) for i in range(n)]
        o = K.double(ll.mesh("blade", vs, fs, color, "LL_Gloss", smooth=True))
        return ll.join("propeller", [o, K.lathe("hub", [(0.0075, -0.003), (0.0075, 0.004), (0.004, 0.006), (0, 0.006)], color=color, mat="LL_Gloss", sides=9)])

    cx, cy, z = -0.095, 0.040, 0.0036
    body, carbon = [], ll.mix("charcoal", "steel", 0.12)
    for a in (45, 135, 225, 315):
        arm = K.plate("arm", bone_flat(0.150), 0.0, 0.005, carbon, "LL_Gloss", r=0.001)
        body.append(K.place(arm, (0, 0, 0.018), (0, 0, a)))
        q = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)) * 0.128
        body += [K.lathe("motor", [(0.013, 0.0), (0.0155, 0.003), (0.0155, 0.007), (0.0155, 0.020), (0.012, 0.024), (0.004, 0.025), (0.004, 0.034), (0, 0.035)], tuple(q + Vector((0, 0, 0.023))), "steel", "LL_Metal", sides=9, colors=["steel", "steel", "coral", "coral", "steel", "steel", "steel"]), K.lathe("leg", [(0.005, 0), (0.0065, 0.018)], tuple(q), "loop_yellow", "LL_Gloss", sides=7)]
        if a in (45, 225):
            body.append(K.place(propeller("loop_yellow" if a == 45 else "loop_cream"), tuple(q + Vector((0, 0, 0.053))), (0, 0, a * 1.7)))
    body += [K.plate("deck", K.round_poly([(-0.030, -0.052, 0.012), (0.030, -0.052, 0.012), (0.036, 0.0, 0.02), (0.030, 0.058, 0.012), (-0.030, 0.058, 0.012), (-0.036, 0.0, 0.02)], 0.012, 2), 0.016, 0.0205, carbon, "LL_Gloss", r=0.001), K.plate("top_deck", K.rrect(-0.024, -0.050, 0.024, 0.050, 0.010, 2), 0.046, 0.0495, carbon, "LL_Gloss", r=0.001)]
    body += [ll.cylinder("standoff", 0.0032, 0.0255, (sx * 0.018, sy * 0.042, 0.0205), "coral", "LL_Metal", sides=6) for sx in (-1, 1) for sy in (-1, 1)]
    body += [K.slab("board", (0.036, 0.036, 0.0025), (0, 0, 0.026), "leaf", "LL_Gloss", r=0), K.slab("chip", (0.012, 0.012, 0.003), (0.004, 0.002, 0.0285), "charcoal", "LL_Gloss", r=0), K.slab("plug", (0.010, 0.006, 0.005), (-0.010, 0.012, 0.0285), "white", "LL_Gloss", r=0), K.slab("battery", (0.036, 0.074, 0.021), (0, 0.004, 0.0495), ll.mix("sea", "teal", 0.3), "LL_Gloss", r=0.003), K.slab("tie", (0.040, 0.013, 0.0235), (0, 0.004, 0.0492), "loop_yellow", "LL_Cloth", r=0.001)]
    body += [K.slab("camera", (0.018, 0.012, 0.016), (0, -0.056, 0.026), "charcoal", "LL_Gloss", r=0.002), K.lathe("lens", [(0.006, 0), (0.006, 0.006), (0.004, 0.006), (0, 0.004)], (0, -0.062, 0.034), "charcoal", "LL_Gloss", sides=10, rot=(90, 0, 0), colors=["charcoal", "steel", "sea"]), ll.tube("antenna", [(0.010, 0.056, 0.045), (0.018, 0.085, 0.075)], 0.0018, "charcoal", sides=4), ll.tube("lead", K.spline([(0.0, 0.040, 0.062), (0.012, 0.062, 0.060), (0.020, 0.052, 0.042), (0.012, 0.030, 0.030)], 3), 0.0024, "red", "LL_Gloss", sides=4)]
    drone = K.place(ll.join("drone", body), (cx, cy, z), (0, 0, 9))
    p += [K.place(propeller("loop_yellow"), (0.080, 0.135, 0.0075), (0, 0, 24)), K.place(propeller("loop_cream"), (0.125, 0.085, 0.0075), (0, 0, -38))]
    # radio: two sticks, a lit screen, an aerial
    rad = [K.stack("shell", K.round_poly([(-0.080, -0.048, 0.024), (-0.030, -0.040, 0.02), (0.030, -0.040, 0.02), (0.080, -0.048, 0.024), (0.085, 0.040, 0.026), (-0.085, 0.040, 0.026)], 0.02, 3), [(0.004, 0.0), (0.0, 0.006), (0.0, 0.022), (0.007, 0.031)], "coral", "LL_Gloss", angle=50), K.decal("screen", K.rrect(-0.022, -0.026, 0.022, -0.004, 0.003, 1), (0, 0, 0.0314), "mint", (0, 0, 0), "LL_Emit")]
    for s in (-1, 1):
        rad += [K.lathe("gimbal", [(0.019, 0), (0.019, 0.002), (0.015, 0.002), (0, 0.0006)], (s * 0.048, 0.004, 0.0308), "charcoal", "LL_Gloss", sides=14), ll.tube("stick", [(s * 0.048, 0.004, 0.032), (s * 0.048 + 0.003, 0.007 * s + 0.004, 0.052)], 0.0022, "steel", "LL_Metal", sides=5), K.lathe("stick_cap", [(0.0045, 0), (0.0055, 0.003), (0, 0.0045)], (s * 0.048 + 0.003, 0.007 * s + 0.004, 0.050), "charcoal", "LL_Gloss", sides=8), K.lathe("trim", [(0.005, 0), (0.005, 0.004), (0, 0.005)], (s * 0.017, 0.012, 0.031), "loop_yellow", "LL_Gloss", sides=8)]
    rad.append(ll.tube("aerial", [(0.060, 0.038, 0.020), (0.064, 0.060, 0.030), (0.078, 0.118, 0.062)], 0.0038, "charcoal", "LL_Gloss", sides=6))
    p.append(K.place(ll.join("radio", rad), (0.215, -0.095, z), (0, 0, -16)))
    # hex drivers, a tray of screws, a coil of wire, tape
    for k, c in enumerate(("sea", "loop_yellow", "coral")):
        a, b = Vector((0.030 + 0.026 * k, -0.195, 0.0100)), Vector((0.022 + 0.026 * k, -0.075, 0.0055))
        m = a.lerp(b, 0.42)
        p += [ll.tube("grip", [a, a.lerp(m, 0.12), a.lerp(m, 0.88), m], [0.0045, 0.0062, 0.0062, 0.0040], c, "LL_Gloss", sides=7), ll.tube("bit", [m, b], 0.0015, "steel", "LL_Metal", sides=5)]
    p += [K.plate("tray", K.rrect(-0.310, -0.215, -0.205, -0.135, 0.010, 2), z, z + 0.014, "loop_cream", "LL_Gloss", r=0.002, holes=[K.rrect(-0.305, -0.210, -0.260, -0.140, 0.006, 1), K.rrect(-0.255, -0.210, -0.210, -0.140, 0.006, 1)])]
    rng = random.Random(5)
    for k in range(9):
        x, y = (-0.283 if k < 5 else -0.233) + rng.uniform(-0.014, 0.014), -0.175 + rng.uniform(-0.025, 0.025)
        p.append(ll.cylinder("screw", 0.0028, 0.005, (x, y, z), ("steel", BRASS)[k > 4], "LL_Metal", sides=6))
    p += [ll.tube("wire", [(0.235 + 0.030 * math.cos(a), 0.110 + 0.030 * math.sin(a), 0.0065 + 0.0011 * a) for a in (k * math.tau / 9 for k in range(22))], 0.0022, "red", "LL_Gloss", sides=4), ll.tube("wire_end", K.spline([(0.265, 0.110, 0.0205), (0.285, 0.135, 0.018), (0.275, 0.170, 0.007), (0.240, 0.185, 0.006)], 3), 0.0022, "red", "LL_Gloss", sides=4)]
    p.append(K.lathe("tape", [(0.020, 0), (0.032, 0), (0.032, 0.016), (0.020, 0.016), (0.020, 0.0)], (-0.265, 0.165, z), "loop_yellow", "LL_Cloth", sides=18, colors=["loop_yellow", "loop_yellow", "loop_yellow", "warm_grey"]))
    return [done("SM_Drone_Kit", p, 0.96, 1.02), K.pivot(drone, (cx, cy, z + 0.030), "drone")]


def bone_flat(L):
    """The outline of a drone arm, from the centre out along +X."""
    return K.round_poly([(0.010, -0.0105), (L * 0.60, -0.0075), (L * 0.78, -0.0165, 0.012), (L, -0.0130, 0.012), (L, 0.0130, 0.012), (L * 0.78, 0.0165, 0.012), (L * 0.60, 0.0075), (0.010, 0.0105)], 0.006, 2)


@K.asset("school", "SM_Telescope", views=[(38, 0.15, 1.12), (150, 0.20, 1.12)], ao_distance=0.2, extra={"stand": [[0.12, 0.85, 0]], "hinge": {"tube": {"axis": "x", "note": "the mount also turns about Z"}}})
def telescope():
    """A brass-trimmed refractor on a timber tripod, pointed over the block opposite. `tube` tilts about X."""
    z, pitch = 1.30, 34
    p = [K.lathe("head", [(0.060, 0), (0.064, 0.012), (0.052, 0.030), (0.034, 0.040), (0.030, 0.095), (0, 0.095)], (0, 0, z - 0.155), DARK, "LL_Gloss", sides=16)]
    for k in range(3):
        a = math.radians(-90 + 120 * k)
        d, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        top, foot = d * 0.055 + Vector((0, 0, z - 0.150)), d * 0.50
        mid = top.lerp(foot, 0.55)
        for s in (-1, 1):                                  # two slats above, one below
            o = K.slab("slat", (0.014, 0.030, (mid - top).length + 0.05), (0, 0, 0), WALNUT, r=0.004)
            m = (mid - top).normalized()
            o.data.transform(Matrix.Translation(top + side * s * 0.024) @ Matrix((side, m.cross(side), m)).transposed().to_4x4())
            p.append(o)
        o = K.slab("lower", (0.026, 0.026, (foot - mid).length + 0.10), (0, 0, 0), WALNUT, r=0.005)
        m = (foot - top).normalized()
        o.data.transform(Matrix.Translation(mid - m * 0.10) @ Matrix((side, m.cross(side), m)).transposed().to_4x4())
        p += [o, ll.tube("foot", [foot + Vector((0, 0, 0.03)), foot], [0.017, 0.010], "charcoal", sides=8), K.slab("clamp", (0.070, 0.040, 0.030), tuple(mid - Vector((0, 0, 0.015))), BRASS, "LL_Metal", r=0.006, rot=(0, 0, math.degrees(a) + 90)), ll.tube("spreader", [Vector((0, 0, 0.62)), top.lerp(foot, 0.50)], 0.007, BRASS, "LL_Metal", sides=5)]
    p += [K.lathe("tray", [(0.02, 0), (0.115, 0), (0.120, 0.012), (0.113, 0.012), (0.110, 0.005), (0, 0.005)], (0, 0, 0.625), WALNUT, sides=20), K.slab("chart", (0.13, 0.10, 0.006), (0.02, 0.01, 0.632), "navy", r=0.001, rot=(0, 0, 20))]
    p += [K.slab("fork", (0.018, 0.070, 0.130), (s * 0.068, 0, z - 0.078), DARK, "LL_Gloss", r=0.010) for s in (-1, 1)] + [K.slab("yoke", (0.150, 0.075, 0.022), (0, 0, z - 0.090), DARK, "LL_Gloss", r=0.008), K.lathe("knob", [(0.012, 0), (0.024, 0.006), (0.024, 0.018), (0.016, 0.024), (0, 0.024)], (0.077, 0, z), "coral", "LL_Gloss", sides=12, rot=(0, 90, 0))]
    body = "loop_cream"                                    # drawn along -Y, then tipped up
    t = [K.lathe("tube", [(0, -0.40), (0.030, -0.40), (0.033, -0.36), (0.047, -0.34), (0.049, -0.33), (0.049, 0.40), (0.052, 0.405), (0.052, 0.425), (0.060, 0.430), (0.062, 0.560), (0.056, 0.565), (0.054, 0.470), (0, 0.470)], color=body, mat="LL_Gloss", sides=22, angle=45, colors=[DARK, BRASS, BRASS, BRASS, body, BRASS, BRASS, body, body, BRASS, DARK, ll.mix("sky", "navy", 0.35)], rot=(90, 0, 0))]
    t += [K.lathe("ring", [(0.050, -0.012), (0.055, -0.010), (0.055, 0.010), (0.050, 0.012)], (0, y, 0), DARK, "LL_Gloss", sides=20, rot=(90, 0, 0)) for y in (-0.075, 0.075)] + [K.slab("saddle", (0.110, 0.180, 0.026), (0, 0, -0.064), DARK, "LL_Gloss", r=0.008)]
    t += [ll.tube("draw", [(0, 0.40, 0), (0, 0.475, 0)], 0.022, BRASS, "LL_Metal", sides=12), K.slab("diagonal", (0.042, 0.046, 0.046), (0, 0.495, -0.020), DARK, "LL_Gloss", r=0.008), K.lathe("eyepiece", [(0.0155, 0), (0.0155, 0.040), (0.0185, 0.044), (0.0185, 0.060), (0.012, 0.062), (0, 0.058)], (0, 0.495, 0.024), DARK, "LL_Gloss", sides=12, colors=["steel", "charcoal", "charcoal", "charcoal", "sky"]), K.lathe("focus", [(0.014, 0), (0.016, 0.003), (0.016, 0.014), (0, 0.016)], (0.024, 0.415, 0), "coral", "LL_Gloss", sides=10, rot=(0, 90, 0))]
    t += [ll.tube("finder", [(0.045, -0.02, 0.066), (0.045, 0.24, 0.066)], [0.0125, 0.0105], BRASS, "LL_Metal", sides=10), ll.tube("finder_eye", [(0.045, 0.24, 0.066), (0.045, 0.265, 0.066)], 0.013, DARK, "LL_Gloss", sides=10)] + [K.slab("finder_foot", (0.008, 0.014, 0.030), (0.040, y, 0.036), DARK, "LL_Gloss", r=0) for y in (0.04, 0.18)]
    tube = K.place(ll.join("tube", t), (0, 0, z), (-pitch, 0, 0))
    return [done("SM_Telescope", p, 0.90, 1.03), K.pivot(tube, (0, 0, z), "tube")]


@K.asset("school", "SM_SewingKit", views=[(24, 0.60, 1.2), (-30, 0.80, 1.2)], ao_distance=0.05, extra={"used_from": "-Y"})
def sewing_kit():
    """An old biscuit tin full of thread, as the law requires; a hoop with a half-stitched bus."""
    p, tin = [], ll.mix("navy", "sea", 0.35)
    p.append(K.lathe("tin", [(0, 0), (0.098, 0), (0.101, 0.003), (0.101, 0.054), (0.103, 0.056), (0.103, 0.060), (0.099, 0.060), (0.098, 0.004), (0, 0.004)], (-0.12, 0.05, 0), tin, "LL_Gloss", sides=30, angle=45, colors=[tin, tin, tin, "loop_yellow", "loop_yellow", "loop_yellow", "steel", "steel"]))
    p.append(K.place(ll.join("tin_lid", [K.lathe("lid", [(0, 0.016), (0.098, 0.016), (0.104, 0.012), (0.104, 0.0), (0.101, 0.0), (0.100, 0.012), (0, 0.013)], color=tin, mat="LL_Gloss", sides=30, angle=45), K.decal("ring", K.circle(0.078, 26), (0, 0, 0.0164), "loop_cream", (0, 0, 0), "LL_Gloss", holes=[K.circle(0.070, 26)]), K.decal("flower", [(0.040 * (0.72 + 0.28 * math.cos(6 * a)) * math.cos(a), 0.040 * (0.72 + 0.28 * math.cos(6 * a)) * math.sin(a)) for a in (k * math.tau / 36 for k in range(36))], (0, 0, 0.0164), "coral", (0, 0, 0), "LL_Gloss")]), (-0.207, 0.075, 0.055), (0, -62, 12)))
    p[-1] = K.place(p[-1], (0, 0, 0.040))

    def spool(at, c, rot=(0, 0, 0)):
        o = K.lathe("spool", [(0.0155, 0), (0.0155, 0.0035), (0.0137, 0.005), (0.0137, 0.031), (0.0155, 0.0325), (0.0155, 0.036), (0.004, 0.036)], color=c, mat="LL_Cloth", sides=9, angle=50, colors=["timber", "timber", c, "timber", "timber", "timber"])
        return K.place(o, at, rot)
    tones = ("coral", "loop_yellow", "sea", "sage", "lilac", "teal", "pink", "orange", "loop_green")
    for k in range(9):
        a, r = k * math.tau / 8, 0.0 if k == 8 else 0.066
        q = (-0.12 + r * math.cos(a), 0.05 + r * math.sin(a), 0.004 + 0.004 * (k % 3))
        p.append(spool(q, tones[k], (0, 0, k * 30)))
        p.append(spool((q[0] * 1.0 + 0.004, q[1], q[2] + 0.036), tones[(k * 4 + 2) % 9], (7, 5 * (k % 3), 0)) if k in (1, 4, 6) else K.lathe("hole", [(0.005, 0), (0, 0)], (q[0], q[1], q[2] + 0.0364), "bark_dark", sides=6))
    p.append(spool((0.020, -0.075, 0.0155), "coral", (90, 0, 64)))
    p.append(ll.tube("thread", K.spline([(0.028, -0.066, 0.006), (0.050, -0.030, 0.002), (0.030, 0.010, 0.002), (0.060, 0.035, 0.002), (0.095, 0.030, 0.012)], 5), 0.0011, "coral", "LL_Cloth", sides=4))
    # hoop with cloth and a stitched bus
    hx, hy, tilt = 0.145, 0.045, (6, 0, -12)
    hoop = [K.decal("cloth", K.circle(0.092, 30), (0, 0, 0.0040), WARM_WHITE, (0, 0, 0), "LL_Cloth"), ll.tube("hoop", [(0.095 * math.cos(a), 0.095 * math.sin(a), 0.004) for a in (k * math.tau / 26 for k in range(26))], 0.0046, OAK, sides=5, closed=True), K.slab("screw", (0.012, 0.018, 0.010), (0, 0.103, 0), BRASS, "LL_Metal", r=0.002), ll.tube("screw_pin", [(-0.012, 0.108, 0.005), (0.012, 0.108, 0.005)], 0.0022, BRASS, "LL_Metal", sides=5)]
    hoop += [K.decal("bus", K.rrect(-0.052, -0.022, 0.052, 0.026, 0.010, 2), (0, 0, 0.0046), "loop_green", (0, 0, 0), "LL_Cloth"), K.decal("stripe", K.rrect(-0.052, -0.004, 0.052, 0.003, 0), (0, 0, 0.0050), "loop_yellow", (0, 0, 0), "LL_Cloth")] + [K.decal("window", K.rrect(-0.043 + 0.023 * k, 0.007, -0.026 + 0.023 * k, 0.020, 0.002, 1), (0, 0, 0.0050), "sky", (0, 0, 0), "LL_Cloth") for k in range(3)] + [K.decal("wheel", K.circle(0.009, 10, (x, -0.024)), (0, 0, 0.0052), "charcoal", (0, 0, 0), "LL_Cloth") for x in (-0.028, 0.030)]
    dash = lambda x0, x1, y: [K.decal("stitch", K.rrect(x0 + (x1 - x0) * k / 7, y, x0 + (x1 - x0) * (k + 0.55) / 7, y + 0.0022, 0), (0, 0, 0.0050), "coral", (0, 0, 0), "LL_Cloth") for k in range(7)]
    hoop += dash(-0.062, 0.062, -0.044) + dash(-0.045, 0.045, 0.045)
    hoop.append(ll.tube("needle", [(0.018, 0.045, 0.0055), (0.060, 0.056, 0.012)], [0.0004, 0.0011], "steel", "LL_Metal", sides=5))
    p.append(K.place(ll.join("hoop", hoop), (hx, hy, 0.004), tilt))
    # pincushion, scissors, tape measure, buttons
    q = K.stack("pincushion", K.circle(0.034, 14), [(0.010, 0.0), (0.0, 0.010), (0.003, 0.024), (0.018, 0.034)], "red", "LL_Cloth", (-0.035, 0.155, 0), angle=75)
    p += [q, K.plate("tuft", A.star(0.017, 6, 0.4), 0, 0.002, "leaf", "LL_Cloth", r=0, at=(-0.035, 0.155, 0.0338))]
    for k, c in enumerate(("loop_yellow", "white", "sea", "pink", "mint")):
        a = k * 1.35
        b = Vector((-0.035 + 0.016 * math.cos(a), 0.155 + 0.016 * math.sin(a), 0.030))
        e = b + Vector((0.008 * math.cos(a), 0.008 * math.sin(a), 0.022))
        p += [ll.tube("pin", [b, e], 0.0006, "steel", "LL_Metal", sides=3, caps=False), ll.sphere("pin_head", 0.0032, tuple(e), c, "LL_Gloss", detail=1)]
    sc = []
    for s in (-1, 1):
        sc.append(K.place(K.plate("blade", [(-0.004, 0.0), (0.005, 0.0), (0.0035, 0.060), (0.0, 0.078), (-0.004, 0.058)], 0, 0.0018, "steel", "LL_Metal", r=0), (0, 0, 0.004 + 0.0018 * (s > 0)), (0, 0, s * 9)))
        c = Vector((s * 0.015, -0.040, 0.005))
        sc += [ll.tube("shank", [(s * -0.001, 0.004, 0.005), (s * 0.006, -0.018, 0.005)], 0.0032, "coral", "LL_Gloss", sides=5), ll.tube("bow", [(c.x + 0.0115 * math.cos(a), c.y + 0.020 * math.sin(a), 0.005) for a in (k * math.tau / 11 for k in range(11))], 0.0036, "coral", "LL_Gloss", sides=4, closed=True)]
    sc.append(K.lathe("pivot", [(0.004, 0), (0.003, 0.002), (0, 0.0022)], (0, 0.002, 0.0074), BRASS, "LL_Metal", sides=8))
    p.append(K.place(ll.join("scissors", sc), (0.105, -0.120, 0), (0, 0, 72)))
    p.append(strap([(0.045 + (0.017 - 0.0007 * k) * math.cos(k * 0.85), 0.165 + (0.017 - 0.0007 * k) * math.sin(k * 0.85), 0.0065) for k in range(20)][::-1] + [(0.070, 0.180, 0.0065), (0.105, 0.172, 0.0065), (0.150, 0.180, 0.0065)], 0.012, 0.0012, "loop_yellow", (0, 0, 1)))
    for x, y, c, r in ((-0.040, -0.110, "sea", 0.009), (-0.066, -0.098, "loop_yellow", 0.008), (-0.050, -0.135, "coral", 0.010)):
        p.append(K.lathe("button", [(r, 0), (r, 0.0022), (r * 0.78, 0.0024), (r * 0.72, 0.0016), (0, 0.0016)], (x, y, 0), c, "LL_Gloss", sides=9))
        p += [K.decal("hole", K.circle(0.0011, 5, (x + dx, y + dy)), (0, 0, 0.0018), K.dim(c, 0.35), (0, 0, 0)) for dx in (-0.0024, 0.0024) for dy in (-0.0024, 0.0024)]
    return done("SM_SewingKit", p, 0.95, 1.03)
