"""Boards, screens and lab equipment. Registered by kit_school.py. Surfaces the game draws on are separate objects called `screen`."""
import math
import random

import kit_art as A
import kit_skin as S
import kit_util as K
import ll
from kit_fit import bottle, quads
from kit_school import METAL_LEG, drawer_front, mug, wood_top
from kit_school_early import done, upright
from kit_school_furniture import LAMINATE, OAK, STEEL_LIGHT, cushion, glide
from kit_school_work import BRASS, RESIN
from mathutils import Matrix, Vector

BOARD_WHITE = ll.mix("white", "sky", 0.06)
DARK = ll.mix("charcoal", "navy", 0.12)
ALU = ll.mix("steel", "white", 0.45)


# ---------------------------------------------------------------- boards

def marker(x, y, z, color, turn=0.0):
    """A whiteboard pen lying down, cap to +X."""
    p = [ll.tube("pen", [(-0.060, 0, 0), (0.034, 0, 0)], 0.0082, "white", "LL_Gloss", sides=7), ll.tube("cap", [(0.030, 0, 0), (0.066, 0, 0)], 0.0092, color, "LL_Gloss", sides=7)]
    return K.place(ll.join("marker", p), (x, y, z), (0, 0, turn))


def pen_tray(w, y, z):
    """The ledge under a board, with four pens and an eraser."""
    p = [K.slab("tray", (w, 0.070, 0.008), (0, y - 0.035, z), ALU, "LL_Metal", r=0.002), K.slab("tray_lip", (w, 0.007, 0.020), (0, y - 0.068, z), ALU, "LL_Metal", r=0.002)] + [K.slab("tray_end", (0.012, 0.074, 0.026), (s * w / 2, y - 0.036, z - 0.002), "charcoal", "LL_Gloss", r=0.004) for s in (-1, 1)]
    p += [marker(-w * 0.32 + 0.155 * k, y - 0.030 - 0.006 * (k % 2), z + 0.017, c, t) for k, (c, t) in enumerate((("charcoal", 3), ("sea", -4), ("red", 5), ("leaf", 0)))]
    p += [K.slab("eraser", (0.125, 0.048, 0.024), (w * 0.33, y - 0.034, z + 0.018), "sea", "LL_Gloss", r=0.007), K.slab("felt", (0.121, 0.044, 0.012), (w * 0.33, y - 0.034, z + 0.008), "charcoal", "LL_Cloth", r=0)]
    return p


@K.asset("school", "SM_Whiteboard", views=[(24, 0.10, 1.15), (6, 0.05, 2.6, (0.4, 0, 0.95))], ao_distance=0.12, extra={"mount": "wall", "stand": [[-0.9, -0.55, 180], [0.9, -0.55, 180]]})
def whiteboard():
    """Wall board, 2.4 x 1.2 m. The white surface is the separate object `screen`."""
    w, h, z0 = 2.46, 1.26, 0.86
    p = [K.plate("frame", K.rrect(-w / 2, z0, w / 2, z0 + h, 0.030, 3), 0, 0.022, ALU, "LL_Metal", r=0.005, holes=[K.rrect(-w / 2 + 0.030, z0 + 0.030, w / 2 - 0.030, z0 + h - 0.030, 0.004, 1)], rot=(90, 0, 0))]
    p += [K.place(K.plate("corner", K.rrect(-0.035, -0.035, 0.035, 0.035, 0.016, 2), 0, 0.026, "charcoal", "LL_Gloss", r=0.005, rot=(90, 0, 0)), (sx * (w / 2 - 0.032), 0, z0 + h / 2 + sz * (h / 2 - 0.032))) for sx in (-1, 1) for sz in (-1, 1)]
    p += pen_tray(1.30, -0.020, z0 - 0.008)
    for k, c in enumerate(("coral", "loop_yellow", "teal", "sea")):
        p.append(K.lathe("magnet", [(0.017, 0), (0.017, 0.006), (0.012, 0.009), (0, 0.009)], (w / 2 - 0.075, -0.0132, z0 + h - 0.085 - 0.048 * k), c, "LL_Gloss", sides=12, rot=(90, 0, 0)))
    return [done("SM_Whiteboard", p, 0.94, 1.03), K.screen("screen", w - 0.058, h - 0.058, (0, -0.013, z0 + h / 2), color=BOARD_WHITE)]


@K.asset("school", "SM_SmartBoard", views=[(26, 0.18, 1.12), (205, 0.22, 1.12)], ao_distance=0.35, extra={"stand": [[-1.15, -0.35, 150], [1.15, -0.35, -150]]})
def smart_board():
    """A big touch screen on a rolling stand. The picture is the separate object `screen`."""
    w, h, z = 1.96, 1.18, 1.42
    p = [K.plate("bezel", K.rrect(-w / 2, z - h / 2, w / 2, z + h / 2, 0.022, 3), 0.0, 0.052, DARK, "LL_Gloss", r=0.007, rot=(90, 0, 0), seg=2)]
    p.append(K.plate("edge", K.rrect(-w / 2 - 0.004, z - h / 2 - 0.004, w / 2 + 0.004, z + h / 2 + 0.004, 0.026, 3), 0.004, 0.030, ALU, "LL_Metal", r=0.003, rot=(90, 0, 0)))
    y, foot = -0.0524, z - h / 2
    p += [K.decal("speaker", K.rrect(s * 0.62 - 0.26, foot + 0.022, s * 0.62 + 0.26, foot + 0.052, 0.012, 2), (0, y - 0.0004, 0), ll.mix(DARK, "steel", 0.25)) for s in (-1, 1)]
    p.append(K.decal("power", K.circle(0.006, 8, (0, foot + 0.037)), (0, y - 0.0006, 0), "mint", mat="LL_Emit"))
    p += [ll.tube("stylus", [(0.12 + 0.15 * k, y - 0.006, foot + 0.034), (0.235 + 0.15 * k, y - 0.006, foot + 0.034)], 0.006, ("white", "coral")[k], "LL_Gloss", sides=6) for k in (0, 1)]
    frame = METAL_LEG
    p += [K.slab("hump", (0.74, 0.050, 0.62), (0, 0.022, z - 0.31), DARK, "LL_Gloss", r=0.014)]
    for s in (-1, 1):
        x = s * 0.40
        p += [K.slab("post", (0.070, 0.050, 1.62), (x, 0.070, 0.095), frame, "LL_Gloss", r=0.012, cuts=(0.3, 0.6)), K.slab("foot", (0.075, 0.74, 0.045), (x, 0.02, 0.066), frame, "LL_Gloss", r=0.012), K.slab("arm", (0.050, 0.035, 0.66), (x, 0.040, z - 0.33), frame, "LL_Gloss", r=0.006)]
        for yy in (-0.31, 0.35):
            p += [K.lathe("castor", [(0.012, -0.016), (0.031, -0.014), (0.034, 0.0), (0.031, 0.014), (0.012, 0.016)], (x, yy, 0.034), "charcoal", "LL_Gloss", sides=10, rot=(0, 90, 0)), K.slab("fork", (0.046, 0.040, 0.030), (x, yy, 0.044), ALU, "LL_Metal", r=0.006)]
    p += [K.slab("cross", (0.80, 0.040, 0.060), (0, 0.070, zz), frame, "LL_Gloss", r=0.010) for zz in (0.12, 0.70)] + [K.slab("shelf", (0.84, 0.30, 0.018), (0, -0.030, 0.760), OAK, r=0.006)]
    p += [mug((0.30, -0.05, 0.778), "loop_yellow", turn=40)]
    return [done("SM_SmartBoard", p, 0.90, 1.04), K.screen("screen", w - 0.060, h - 0.105, (0, y - 0.0006, z + 0.027), color=ll.mix("sky", "white", 0.25))]


@K.asset("school", "SM_NoticeBoard", views=[(20, 0.08, 1.15), (0, 0.05, 1.7, (-0.3, 0, 1.45))], ao_distance=0.08, extra={"mount": "wall"})
def notice_board():
    """A felt board with a scalloped border: art on one side, news on the other, everybody's birthdays in the middle."""
    w, h, z0 = 1.86, 1.16, 0.92
    zc, felt = z0 + h / 2, ll.mix("sky", "teal", 0.30)
    p = [K.plate("frame", K.rrect(-w / 2, z0, w / 2, z0 + h, 0.016, 2), 0, 0.030, OAK, r=0.006, holes=[K.rrect(-w / 2 + 0.040, z0 + 0.040, w / 2 - 0.040, z0 + h - 0.040, 0)], rot=(90, 0, 0)), K.decal("felt", K.rrect(-w / 2 + 0.03, z0 + 0.03, w / 2 - 0.03, z0 + h - 0.03, 0), (0, -0.012, 0), felt, mat="LL_Cloth")]
    x1, zt = w / 2 - 0.040, h / 2 - 0.040
    nx, nz, tones = 17, 10, ("coral", "loop_yellow", "loop_cream")
    scallop = lambda r, turn: [(r * math.cos(turn + math.pi * k / 5), r * math.sin(turn + math.pi * k / 5)) for k in range(6)]
    k = 0
    for i in range(nx):
        x, r = -x1 + 2 * x1 * (i + 0.5) / nx, x1 / nx
        for s, a in ((1, math.pi), (-1, 0.0)):
            p.append(K.decal("scallop", [(x + u, zc + s * zt + v) for u, v in scallop(r, a)], (0, -0.0135, 0), tones[(i + (s > 0)) % 3]))
    for i in range(nz):
        zz, r = zc - zt + 2 * zt * (i + 0.5) / nz, zt / nz
        for s, a in ((1, math.pi / 2), (-1, -math.pi / 2)):
            p.append(K.decal("scallop", [(s * x1 + u, zz + v) for u, v in scallop(r, a)], (0, -0.0133, 0), tones[(i + (s > 0)) % 3]))
    ribbon = A.Layers()
    ribbon.add([(-0.30, -0.045), (0.30, -0.045), (0.265, 0.0), (0.30, 0.045), (-0.30, 0.045), (-0.265, 0.0)], K.dim("coral", 0.85)).add(K.rrect(-0.235, -0.052, 0.235, 0.052, 0.012, 2), "coral")
    ribbon.add(A.star(0.026, at=(-0.17, 0)), "loop_yellow").add(A.star(0.026, at=(0.17, 0)), "loop_yellow", same=True).add(K.rrect(-0.115, -0.010, 0.115, 0.010, 0.008, 2), "loop_cream", same=True)
    p.append(K.place(ribbon.join("ribbon"), (0, -0.0145, z0 + h - 0.165)))
    for kind, x, z, t in (("bus", -0.60, 0.185, -3), ("rainbow", -0.63, -0.075, 4), ("rocket", -0.58, -0.330, -2), ("friends", -0.225, -0.330, 2), ("fish", 0.60, -0.330, 3)):
        p.append(K.place(A.child_art(kind, tape=False, seed=2), (x, -0.0140, zc + z), (0, t, 0)))
        p.append(K.decal("pin", K.circle(0.009, 7, (x, zc + z + 0.092)), (0, -0.0235, 0), ("red", "loop_yellow", "sea")[int(abs(x * 100)) % 3], mat="LL_Gloss"))
    p.append(K.place(A.notices(0.60, 0.50, 4, seed=11), (0.60, -0.0140, zc + 0.095)))
    cake = A.Layers()                                      # the birthday wheel: twelve slices
    for k in range(12):
        a0, a1 = math.tau * k / 12, math.tau * (k + 1) / 12
        cake.add([(0, 0)] + [(0.165 * math.sin(a0 + (a1 - a0) * q / 2), 0.165 * math.cos(a0 + (a1 - a0) * q / 2)) for q in (2, 1, 0)], ("coral", "loop_yellow", "mint", "pink", "sky", "loop_cream")[k % 6], same=k > 0)
    cake.add(K.circle(0.050, 14), "white").add(A.star(0.034), "loop_yellow")
    p.append(K.place(cake.join("wheel"), (-0.115, -0.0140, zc + 0.030)))
    return done("SM_NoticeBoard", p, 0.96, 1.02)


@K.asset("school", "SM_Whiteboard_Mobile", views=[(24, 0.18, 1.12), (0, 0.06, 1.7, (0, 0, 1.32)), (200, 0.18, 1.12)], ao_distance=0.12, extra={"stand": [[-0.45, -0.60, 180], [0.50, -0.55, 170]], "note": "both sides are covered in notes; nothing on it moves"})
def whiteboard_mobile():
    """A rolling board mid-brainstorm: three clusters of notes on the front, a loop with ten stops on the back."""
    rng, w, h, z = random.Random(31), 1.56, 1.00, 1.33
    p = [K.plate("frame", K.rrect(-w / 2, z - h / 2, w / 2, z + h / 2, 0.028, 3), -0.017, 0.017, ALU, "LL_Metal", r=0.005, holes=[K.rrect(-w / 2 + 0.024, z - h / 2 + 0.024, w / 2 - 0.024, z + h / 2 - 0.024, 0.004, 1)], rot=(90, 0, 0))]
    p.append(K.clean(K.slab("panel", (w - 0.04, 0.020, h - 0.04), (0, 0, z - h / 2 + 0.02), BOARD_WHITE, "LL_Gloss", r=0)))
    for s in (-1, 1):
        x = s * (w / 2 + 0.035)
        p += [K.slab("post", (0.032, 0.040, 1.72), (x, 0, 0.085), METAL_LEG, "LL_Gloss", r=0.008), K.slab("foot", (0.040, 0.60, 0.036), (x, 0, 0.062), METAL_LEG, "LL_Gloss", r=0.010), K.lathe("knob", [(0.012, 0), (0.026, 0.006), (0.026, 0.020), (0.018, 0.026), (0, 0.026)], (x + s * 0.016, 0, z), "coral", "LL_Gloss", sides=10, rot=(0, 90 * s, 0))]
        for y in (-0.26, 0.26):
            p += [K.lathe("castor", [(0.010, -0.013), (0.027, -0.012), (0.030, 0.0), (0.027, 0.012), (0.010, 0.013)], (x, y, 0.030), "charcoal", "LL_Gloss", sides=10, rot=(0, 90, 0)), K.slab("fork", (0.036, 0.034, 0.026), (x, y, 0.040), ALU, "LL_Metal", r=0.005)]
    p.append(K.slab("tie", (w + 0.07, 0.030, 0.040), (0, 0, 0.115), METAL_LEG, "LL_Gloss", r=0.008))
    p += pen_tray(0.80, -0.015, z - h / 2 - 0.004)
    face = -0.0108
    ink = lambda pts, c, wide=0.0065, side=1: p.append(K.place(K.ribbon("ink", pts, wide, (0, face, 0), c), (0, 0, z), (0, 0, 0 if side > 0 else 180)))
    # front: three groups, each with a ruled heading and an arrow to the next
    for cx, tones, rows, cols, head in ((-0.50, ("loop_yellow", "sun"), 4, 3, "coral"), (0.02, ("pink", "coral"), 3, 3, "sea"), (0.51, ("mint", "sky"), 4, 3, "leaf")):
        ink([(cx - 0.17, 0.375), (cx - 0.05, 0.383), (cx + 0.08, 0.377), (cx + 0.17, 0.382)], head, 0.009)
        for r in range(rows):
            for c in range(cols):
                if rng.random() < 0.12:
                    continue
                col = ll.mix(tones[(r + c) % 2], "white", rng.uniform(0.05, 0.25))
                n = A.sticky(cx + (c - 1) * 0.112 + rng.uniform(-0.008, 0.008), 0.295 - r * 0.112 + rng.uniform(-0.008, 0.008), col, 0.088, rng.uniform(-6, 6), lines=1 + (r + c) % 2)
                p.append(K.place(n, (0, face, z)))
    for x in (-0.265, 0.245):
        ink([(x - 0.045, 0.045), (x, 0.062), (x + 0.045, 0.045)], "charcoal")
        ink([(x + 0.020, 0.070), (x + 0.047, 0.044), (x + 0.016, 0.026)], "charcoal")
    ink([(0.02 + 0.115 * math.cos(a), -0.265 + 0.085 * math.sin(a)) for a in (0.25 + k * 0.42 for k in range(16))], "coral", 0.008)
    ink([(-0.02, -0.262), (0.008, -0.292), (0.066, -0.232)], "leaf", 0.010)
    # back: a loop with ten stops
    loop = [(0.56 * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)), 0.29 * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a))) for a in (k * math.tau / 40 for k in range(40))]
    p.append(K.place(K.ribbon("loop", loop, 0.022, (0, face, 0), "loop_green", closed=True), (0, 0, z), (0, 0, 180)))
    for k in range(10):
        x, zz = loop[k * 4]
        for r, c, d in ((0.030, "loop_green", 0.0004), (0.020, "loop_yellow" if k == 3 else "white", 0.0008)):
            p.append(K.place(K.decal("stop", K.circle(r, 12, (x, zz)), (0, face - d, 0), c), (0, 0, z), (0, 0, 180)))
        out = 1.0 if abs(zz) > 0.15 else 0.0
        n = A.sticky(x * 1.0 + (0 if out else math.copysign(0.115, x)), zz + math.copysign(0.100, zz) * out, ll.mix(("sun", "pink", "mint", "sky", "loop_yellow")[k % 5], "white", 0.15), 0.082, rng.uniform(-6, 6))
        p.append(K.place(K.place(n, (0, face, z)), (0, 0, 0), (0, 0, 180)))
    p.append(K.place(K.place(A.child_art("bus", 0.32, 0.22, tape=False, paper=BOARD_WHITE), (0, face, z)), (0, 0, 0), (0, 0, 180)))
    return done("SM_Whiteboard_Mobile", p, 0.93, 1.03)


# ---------------------------------------------------------------- desk with a computer, a quiet booth

def keyboard(w=0.40, d=0.125, color="charcoal"):
    """Low keyboard, keys as flat tiles; front edge towards -Y."""
    keys, kw = [], (w - 0.016) / 14
    for r in range(5):
        for k in range(14):
            if r == 0 and 3 < k < 9:
                continue
            x0, y0 = -w / 2 + 0.008 + kw * k + 0.0015, -d / 2 + 0.010 + r * (d - 0.018) / 5
            keys.append((((x0, y0, 0.0162), (x0 + kw - 0.003, y0, 0.0162), (x0 + kw - 0.003, y0 + 0.0180, 0.0162), (x0, y0 + 0.0180, 0.0162)), "coral" if (r, k) == (4, 0) else ll.mix("steel", "white", 0.35)))
    x0, x1 = -w / 2 + 0.008 + kw * 4 + 0.0015, -w / 2 + 0.008 + kw * 9 - 0.0015
    keys.append((((x0, -d / 2 + 0.010, 0.0162), (x1, -d / 2 + 0.010, 0.0162), (x1, -d / 2 + 0.028, 0.0162), (x0, -d / 2 + 0.028, 0.0162)), ll.mix("steel", "white", 0.35)))
    return ll.join("keyboard", [K.slab("deck", (w, d, 0.015), (0, 0, 0), color, "LL_Gloss", r=0.005), quads("keys", keys)])


@K.asset("school", "SM_ComputerDesk", views=[(28, 0.30, 1.12), (-34, 0.45, 1.12), (150, 0.35, 1.12)], ao_distance=0.35, extra={"top_z": 0.74, "chairs": [[0.0, -0.60, 180]], "back": "+Y"})
def computer_desk():
    """A lab desk with a monitor (separate object `screen`), keyboard, headset and a tower that hums."""
    w, d, h = 1.20, 0.66, 0.74
    p = [wood_top("top", w, d, 0.026, (0, 0, h - 0.026), OAK, corner=0.03, cells=(6, 3), amount=0.05)]
    for s in (-1, 1):
        x = s * (w / 2 - 0.045)
        p += [K.slab("leg", (0.045, 0.040, h - 0.026), (x, y, 0), METAL_LEG, r=0.008) for y in (-0.28, 0.27)] + [K.slab("tie", (0.040, 0.52, 0.035), (x, 0, zz), METAL_LEG, r=0.006) for zz in (0.06, h - 0.066)]
    p += [K.slab("modesty", (w - 0.13, 0.014, 0.34), (0, 0.255, 0.36), ll.mix("sea", "teal", 0.3), r=0.004), K.slab("shelf", (0.24, 0.50, 0.016), (0.40, 0, 0.085), METAL_LEG, r=0.004)]
    # tower
    p += [K.slab("tower", (0.185, 0.42, 0.40), (0.40, 0.0, 0.101), DARK, "LL_Gloss", r=0.012), K.slab("tower_face", (0.165, 0.010, 0.375), (0.40, -0.212, 0.113), ll.mix(DARK, "steel", 0.15), "LL_Gloss", r=0.004)]
    p += [K.decal("vent", K.rrect(0.345, 0.135 + 0.022 * k, 0.455, 0.145 + 0.022 * k, 0.003, 1), (0, -0.2175, 0), K.dim(DARK, 0.6)) for k in range(7)] + [K.decal("led", K.circle(0.006, 8, (0.40, 0.455)), (0, -0.2178, 0), "mint", mat="LL_Emit")]
    # monitor
    z, tilt = h + 0.335, 6
    head = [K.plate("bezel", K.rrect(-0.285, -0.168, 0.285, 0.168, 0.012, 3), 0, 0.024, DARK, "LL_Gloss", r=0.006, rot=(90, 0, 0)), K.slab("bulge", (0.30, 0.030, 0.20), (0, 0.012, -0.10), DARK, "LL_Gloss", r=0.012)]
    p.append(K.place(ll.join("monitor", head), (0, 0.130, z), (-tilt, 0, 0)))
    p += [K.slab("neck", (0.055, 0.022, 0.30), (0, 0.165, h + 0.008), ALU, "LL_Metal", r=0.005), K.stack("foot", K.rrect(-0.12, 0.075, 0.12, 0.255, 0.03, 3), [(0, 0), (0, 0.007), (0.004, 0.011)], ALU, "LL_Metal", (0, 0, h))]
    n = Matrix.Translation((0, 0.130, z)) @ Matrix.Rotation(math.radians(-tilt), 4, "X")
    scr = K.screen("screen", 0.546, 0.310, tuple(n @ Vector((0, -0.0248, 0.003))), (-tilt, 0, 0), ll.mix("sky", "white", 0.30))
    p += [K.place(keyboard(), (-0.04, -0.130, h)), K.stack("mouse_mat", K.rrect(0.20, -0.235, 0.42, -0.045, 0.02, 2), [(0, 0), (0.002, 0.003)], ll.mix("teal", "navy", 0.3), "LL_Cloth", (0, 0, h))]
    m = K.stack("mouse", K.circle(0.029, 12, (0, 0), 0.050), [(0.003, 0.0), (0.0, 0.010), (0.006, 0.024), (0.018, 0.031)], "white", "LL_Gloss", (0.31, -0.135, h + 0.003), angle=70)
    p.append(m)
    # headset resting on its stand
    hx, hy = -0.46, 0.13
    p += [K.lathe("stand", [(0.055, 0), (0.055, 0.008), (0.010, 0.014), (0.008, 0.225), (0, 0.227)], (hx, hy, h), OAK, sides=12), ll.tube("band", [(hx + 0.078 * math.cos(a), hy, h + 0.158 + 0.082 * math.sin(a)) for a in (math.pi * k / 10 for k in range(11))], 0.0085, "charcoal", "LL_Gloss", sides=6)]
    p += [K.lathe("cup", [(0.0, 0.0), (0.036, 0.0), (0.040, 0.008), (0.036, 0.024), (0, 0.026)], (hx + s * 0.064, hy, h + 0.145), "coral", "LL_Gloss", sides=12, rot=(0, 90 * s, 0)) for s in (-1, 1)]
    p.append(A.pot_plant((0.49, 0.18, h), 0.20, "loop_cream", "strap", 2))
    p.append(ll.tube("cable", K.spline([(0.02, 0.19, h + 0.10), (0.06, 0.30, h - 0.03), (0.22, 0.30, 0.45), (0.38, 0.235, 0.36)], 3), 0.005, "charcoal", sides=4))
    return [done("SM_ComputerDesk", p, 0.90, 1.04), scr]


@K.asset("school", "SM_StudyPod", views=[(30, 0.35, 1.12), (-24, 0.65, 1.12), (205, 0.25, 1.12)], ao_distance=0.5, extra={"seat_z": 0.45, "top_z": 0.73, "seats": [[-0.36, 0.33, 0.45, 0], [0.36, 0.33, 0.45, 0]]})
def study_pod():
    """A felt booth for two and a deadline: bench, small table, warm lamp."""
    w, d, h, t = 1.74, 1.46, 1.52, 0.075
    out = K.round_poly([(w / 2, -d / 2, 0.03), (w / 2, d / 2, 0.34), (-w / 2, d / 2, 0.34), (-w / 2, -d / 2, 0.03), (-w / 2 + t, -d / 2, 0.03), (-w / 2 + t, d / 2 - t, 0.27), (w / 2 - t, d / 2 - t, 0.27), (w / 2 - t, -d / 2, 0.03)], 0.03, 5)
    felt, inner = ll.mix("teal", "navy", 0.30), ll.mix("sage", "teal", 0.18)
    shell = K.plate("shell", K.ccw(out), 0.055, h, felt, "LL_Cloth", r=0.020, seg=2)
    K.slice_at(shell, "z", [0.5, 1.0])
    for v in shell.data.vertices:                          # the sides dip towards the way in
        q = max(0.0, min(1.0, (0.35 - v.co.y) / 1.05))
        if v.co.z > 1.2:
            v.co.z -= 0.30 * q * q * (3 - 2 * q)
    shell.data.update()
    K.crisp(shell, 45)

    def inside_(c, n):
        return abs(n.z) < 0.5 and (abs(c.x) < w / 2 - t * 0.7 and c.y < d / 2 - t * 0.7) and (n.x * c.x < 0.02 or n.y < -0.3)
    ll.paint(shell, inner, where=inside_)
    p = [shell]
    p += [K.slab("skid", (0.10, 0.10, 0.055), (sx * (w / 2 - 0.05), y, 0), "charcoal", r=0.008) for sx in (-1, 1) for y in (-d / 2 + 0.10, 0.25)]
    p += [K.slab("bench", (w - 2 * t - 0.02, 0.50, 0.24), (0, 0.375, 0.07), OAK, r=0.010)] + [cushion((0.76, 0.50, 0.13), (s * 0.392, 0.360, 0.312), "coral", 0.035, puff=0.06) for s in (-1, 1)]
    for s in (-1, 1):
        b = cushion((0.74, 0.40, 0.085), (0, 0, 0), ll.mix("coral", "white", 0.08), 0.030, puff=0.10)
        p.append(K.place(K.place(b, (0, 0, 0), (90, 0, 0)), (s * 0.385, 0.640, 0.665), (-7, 0, 0)))
    p += [K.plate("table", K.rrect(-0.56, -0.42, 0.56, 0.02, 0.09, 4), 0.704, 0.730, OAK, r=0.008), K.lathe("pedestal", [(0.21, 0), (0.21, 0.012), (0.032, 0.022), (0.030, 0.695), (0.13, 0.704)], (0, -0.20, 0.0), METAL_LEG, "LL_Gloss", sides=16)]
    p += [K.lathe("socket", [(0.034, 0), (0.034, 0.003), (0.026, 0.004), (0, 0.003)], (0.42, -0.08, 0.730), "charcoal", "LL_Gloss", sides=12), K.slab("shelf", (0.50, 0.14, 0.020), (0, 0.585, 1.12), OAK, r=0.005), A.pot_plant((-0.15, 0.575, 1.14), 0.24, "loop_yellow", "trailing", 9)]
    p += [K.slab("book", (0.030, 0.10, 0.165), (0.08 + 0.034 * k, 0.590, 1.14), c, r=0.002) for k, c in enumerate(("sea", "loop_cream", "coral"))]
    # an arching lamp from the back wall
    p += [ll.tube("lamp_arm", K.spline([(0.0, 0.660, 1.30), (0.0, 0.56, 1.47), (0.0, 0.30, 1.53), (0.0, 0.06, 1.42)], 4), 0.009, BRASS, "LL_Metal", sides=6)]
    shade = K.lathe("shade", [(0.105, -0.060), (0.108, -0.055), (0.070, 0.0), (0.030, 0.030), (0, 0.034)], (0, 0.04, 1.375), "loop_yellow", "LL_Gloss", sides=18)
    under = K.lathe("shade_in", [(0.066, -0.002), (0.103, -0.057)], (0, 0.04, 1.375), "cream", sides=18)
    under.data.flip_normals()
    p += [shade, under, ll.sphere("bulb", 0.032, (0, 0.04, 1.345), ll.mix("sun", "white", 0.5), "LL_Emit", detail=1)]
    return done("SM_StudyPod", p, 0.88, 1.03)


# ---------------------------------------------------------------- science

@K.asset("school", "SM_Microscope", views=[(38, 0.30, 1.2), (205, 0.30, 1.2)], ao_distance=0.08, extra={"used_from": "-Y"})
def microscope():
    """A student microscope: look, turn the big knob, look again."""
    body, dark = ll.mix("loop_cream", "white", 0.4), DARK
    p = [K.stack("base", K.round_poly([(-0.070, -0.115, 0.03), (0.070, -0.115, 0.03), (0.085, 0.10, 0.03), (-0.085, 0.10, 0.03)], 0.03, 3), [(0.002, 0.0), (0.0, 0.006), (0.0, 0.030), (0.010, 0.042)], body, "LL_Gloss", angle=50)]
    arm = K.round_poly([(0.040, 0.036), (0.096, 0.036), (0.100, 0.200, 0.05), (0.082, 0.292, 0.04), (0.010, 0.318, 0.02), (-0.040, 0.305, 0.01), (-0.040, 0.270, 0.01), (0.022, 0.264, 0.03), (0.050, 0.225, 0.03), (0.050, 0.120, 0.02)], 0.012, 3)
    p.append(K.profile_x("arm", arm, -0.021, 0.021, body, "LL_Gloss", r=0.006))
    y = -0.036
    p += [K.lathe("light", [(0.024, 0.0), (0.024, 0.016), (0.019, 0.018), (0, 0.018)], (0, y, 0.040), dark, "LL_Gloss", sides=14, colors=[dark, dark, ll.mix("sun", "white", 0.6)]), K.decal("glow", K.circle(0.016, 12, (0, y)), (0, 0, 0.0586), ll.mix("sun", "white", 0.6), (0, 0, 0), "LL_Emit")]
    p += [K.slab("stage", (0.135, 0.125, 0.011), (0, y + 0.004, 0.126), dark, "LL_Gloss", r=0.004), K.slab("bracket", (0.045, 0.050, 0.040), (0, 0.032, 0.092), dark, "LL_Gloss", r=0.006), K.lathe("condenser", [(0.013, 0.0), (0.021, 0.008), (0.021, 0.030), (0, 0.030)], (0, y, 0.092), dark, "LL_Metal", sides=12)]
    p += [K.slab("slide", (0.076, 0.026, 0.0016), (0, y, 0.1372), ll.mix("sky", "white", 0.5), "LL_Gloss", r=0), K.decal("specimen", K.circle(0.007, 9, (0, y)), (0, 0, 0.1392), "coral", (0, 0, 0))] + [K.slab("clip", (0.007, 0.055, 0.0022), (s * 0.028, y + 0.022, 0.1385), "steel", "LL_Metal", r=0, rot=(0, 0, s * 14)) for s in (-1, 1)]
    # turret with three objectives; the short yellow one is in use
    p.append(K.lathe("turret", [(0.0, -0.014), (0.028, -0.012), (0.032, 0.0), (0.030, 0.010), (0, 0.012)], (0, -0.022, 0.262), "steel", "LL_Metal", sides=16))
    for a, L, c in ((-90, 0.074, "loop_yellow"), (38, 0.060, "sea"), (142, 0.050, "coral")):
        o = K.lathe("objective", [(0.0125, 0.0), (0.0125, 0.45 * L), (0.0128, 0.46 * L), (0.0128, 0.56 * L), (0.010, 0.60 * L), (0.006, L), (0, L)], color="steel", mat="LL_Metal", sides=10, colors=["steel", c, c, "steel", "steel", "charcoal"])
        K.place(o, (0, 0, 0), (180, 0, 0))
        lean = 0 if a == -90 else 52
        o.data.transform(Matrix.Translation((0, -0.022, 0.254)) @ Matrix.Rotation(math.radians(a + 90), 4, "Z") @ Matrix.Translation((0, -0.014, 0)) @ Matrix.Rotation(math.radians(-lean), 4, "X"))
        p.append(o)
    # head with two eyepieces leaning to the viewer
    p.append(K.place(K.slab("head", (0.100, 0.060, 0.050), (0, 0, 0), body, "LL_Gloss", r=0.014, seg=2, taper=(0.9, 0.9)), (0, -0.012, 0.300), (28, 0, 0)))
    for s in (-1, 1):
        a, b = Vector((s * 0.030, -0.034, 0.330)), Vector((s * 0.030, -0.092, 0.378))
        p += [ll.tube("tube", [a, b], 0.0145, body, "LL_Gloss", sides=10), ll.tube("eyepiece", [b, b + (b - a).normalized() * 0.024], [0.0175, 0.0165], dark, "LL_Gloss", sides=10), ll.tube("lens", [b + (b - a).normalized() * 0.0238, b + (b - a).normalized() * 0.0244], 0.0105, ll.mix("sky", "white", 0.4), "LL_Gloss", sides=10)]
        p += [K.lathe("coarse", [(0.0, 0.0), (0.024, 0.0), (0.026, 0.003), (0.026, 0.015), (0.023, 0.018), (0.013, 0.018), (0.013, 0.028), (0, 0.029)], (s * 0.019, 0.072, 0.080), dark, "LL_Gloss", sides=14, rot=(0, 90 * s, 0))]
    return done("SM_Microscope", p, 0.92, 1.04)


@K.asset("school", "SM_Fumehood", views=[(24, 0.12, 1.12), (0, 0.04, 2.0, (0, 0, 1.4)), (-32, 0.22, 1.12)], ao_distance=0.5, extra={"top_z": 0.90, "stand": [[0.0, -0.78, 180]], "back": "+Y", "slide": {"sash": {"axis": "z", "closed": 0.915, "now": 1.27, "open": 1.40}}})
def fumehood():
    """Sash at working height, light on, something colourful under way. `sash` is a separate object that slides up and down."""
    w, d, wt, zc, H = 1.50, 0.84, 0.90, 2.02, 2.36
    white, sage = ll.mix("cream", "white", 0.55), ll.mix("sage", "teal", 0.18)
    p = [K.slab("plinth", (w - 0.10, d - 0.16, 0.09), (0, 0.04, 0), METAL_LEG, r=0), K.slab("cabinet", (w - 0.03, d - 0.08, wt - 0.032 - 0.09), (0, 0.03, 0.09), white, r=0.006)]
    for k in (-1, 0, 1):
        x = k * 0.482
        p.append(K.slab("door", (0.470, 0.018, 0.735), (x, -d / 2 + 0.062, 0.112), "loop_yellow" if k == 1 else sage, r=0.005))
        hx = x + (0.185 if k < 1 else -0.185)
        p.append(K.pipe("handle", [(hx, -d / 2 + 0.055, 0.62), (hx, -d / 2 + 0.022, 0.62), (hx, -d / 2 + 0.022, 0.78), (hx, -d / 2 + 0.055, 0.78)], 0.006, "steel", "LL_Metal", 5, bend=0.012, seg=2, caps=False))
    p += [K.slab("worktop", (w, d, 0.034), (0, 0, wt - 0.034), RESIN, "LL_Gloss", r=0.008), K.slab("spill_lip", (w - 0.17, 0.016, 0.016), (0, -d / 2 + 0.030, wt), RESIN, "LL_Gloss", r=0.005)]
    p += [K.slab("side", (0.085, d - 0.03, H - wt), (s * (w / 2 - 0.0425), 0.005, wt), white, r=0.010) for s in (-1, 1)] + [K.slab("back", (w - 0.16, 0.030, H - wt), (0, d / 2 - 0.030, wt), white, r=0), K.slab("hood", (w - 0.16, d - 0.05, H - zc), (0, 0.010, zc), white, r=0.004), K.slab("crown", (w + 0.02, d, 0.040), (0, 0, H - 0.01), sage, r=0.010), K.slab("visor", (w - 0.17, 0.020, 0.24), (0, -d / 2 + 0.022, H - 0.27), sage, r=0.004)]
    p.append(K.slab("baffle", (w - 0.22, 0.014, 0.90), (0, d / 2 - 0.095, wt + 0.07), ll.mix(white, "steel", 0.12), r=0))
    p += [K.decal("slot", K.rrect(-0.55, zz, 0.55, zz + 0.022, 0.010, 1), (0, d / 2 - 0.1032, 0), "charcoal") for zz in (wt + 0.20, wt + 0.52, wt + 0.80)]
    p.append(K.slab("light", (1.05, 0.10, 0.020), (0, 0.02, zc - 0.018), ll.mix("sun", "white", 0.75), "LL_Emit", r=0))
    p += [K.lathe("duct", [(0.165, 0), (0.165, 0.030), (0.140, 0.034), (0.140, 0.30)], (0, 0.08, H + 0.025), ALU, "LL_Metal", sides=18)]
    y = -d / 2 + 0.018                                     # controls on the posts
    for s, items in ((1, (("sea", 1.12), ("loop_yellow", 1.24), ("coral", 1.36))), (-1, (("sea", 1.12), ("mint", 1.24)))):
        x = s * (w / 2 - 0.0425)
        for c, zz in items:
            p.append(K.lathe("knob", [(0.013, 0.0), (0.024, 0.006), (0.024, 0.020), (0.017, 0.026), (0, 0.026)], (x, y, zz), c, "LL_Gloss", sides=9, rot=(90, 0, 0)))
    p += [K.slab("panel", (0.058, 0.010, 0.130), (w / 2 - 0.0425, y + 0.002, 1.50), DARK, "LL_Gloss", r=0.004), K.decal("airflow", K.rrect(w / 2 - 0.062, 1.575, w / 2 - 0.023, 1.615, 0.003, 1), (0, y - 0.0085, 0), "mint", mat="LL_Emit")] + [K.decal("key", K.circle(0.007, 8, (w / 2 - 0.054 + 0.023 * k, 1.535)), (0, y - 0.0085, 0), ("leaf_light", "coral")[k], mat="LL_Emit") for k in (0, 1)]
    # inside: a stand holding a flask over a stirrer, bottles, a beaker
    z = wt
    p += [K.slab("stand_base", (0.20, 0.13, 0.016), (-0.26, 0.06, z), "charcoal", "LL_Gloss", r=0.004), ll.tube("stand_rod", [(-0.26, 0.105, z), (-0.26, 0.105, z + 0.56)], 0.006, "steel", "LL_Metal", sides=6), ll.tube("clamp", [(-0.26, 0.105, z + 0.33), (-0.26, 0.040, z + 0.33)], 0.007, "steel", "LL_Metal", sides=5), K.slab("boss", (0.030, 0.030, 0.030), (-0.26, 0.105, z + 0.315), "coral", "LL_Metal", r=0.005)]
    p += [K.slab("stirrer", (0.17, 0.17, 0.065), (-0.26, -0.03, z + 0.0), white, "LL_Gloss", r=0.012), K.lathe("plate", [(0.066, 0), (0.066, 0.006), (0, 0.006)], (-0.26, -0.03, z + 0.065), "charcoal", "LL_Gloss", sides=16)]
    flask = K.lathe("flask", [(0.0, 0.0), (0.036, 0.004), (0.058, 0.032), (0.061, 0.058), (0.050, 0.088), (0.020, 0.118), (0.017, 0.185), (0.021, 0.190), (0, 0.186)], (-0.26, -0.03, z + 0.072), "magenta", "LL_Gloss", sides=14, colors=["magenta", "magenta", "magenta", ll.mix("magenta", "white", 0.6)] + [ll.mix("sky", "white", 0.6)] * 4)
    p.append(flask)
    for x, y_, r, hh, c, kind in ((0.10, 0.10, 0.045, 0.20, "orange", "reagent"), (0.21, 0.13, 0.040, 0.18, "sea", "reagent"), (0.31, 0.08, 0.045, 0.20, "sage", "reagent"), (0.16, -0.10, 0.042, 0.105, "loop_yellow", "beaker"), (0.38, -0.08, 0.044, 0.13, "teal", "flask")):
        p.append(bottle((x, y_, z), r, hh, c, "white", kind, 10))
    p.append(ll.tube("tubing", K.spline([(-0.26, -0.03, z + 0.255), (-0.20, -0.02, z + 0.36), (-0.04, 0.05, z + 0.30), (0.06, 0.18, z + 0.36), (0.10, 0.30, z + 0.40)], 4), 0.005, "coral", "LL_Gloss", sides=5))
    # the sash
    sw, sh, sy, s0 = w - 0.175, 0.735, -d / 2 + 0.050, 1.27
    frame = [K.plate("sash_frame", K.rrect(-sw / 2, 0, sw / 2, sh, 0.008, 1), 0, 0.016, ALU, "LL_Metal", r=0.003, holes=[K.rrect(-sw / 2 + 0.028, 0.040, sw / 2 - 0.028, sh - 0.024, 0.006, 1)], rot=(90, 0, 0)), K.slab("grip", (0.46, 0.026, 0.020), (0, -0.026, 0.006), "coral", "LL_Gloss", r=0.007)]
    frame = K.grade(ll.join("frame", frame), 0.95, 1.02)
    pane = K.slab("pane", (sw - 0.05, 0.004, sh - 0.060), (0, -0.007, 0.038), ll.mix("glass", "white", 0.5), "LL_GlassClear", r=0)
    sash = K.place(ll.join("sash", [frame, pane]), (0, sy, s0))
    return [done("SM_Fumehood", p, 0.90, 1.03), K.pivot(sash, (0, sy, s0), "sash")]
