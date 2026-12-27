"""Room sets from everyday life: the HDB living room and a teenager's bedroom. Registered by kit_sets.py."""
import math

import kit_art as A
import kit_fit as F
import kit_sets as R
import kit_util as K
import ll
from kit_sets import ALU, D, H, LAMP, PALE, T, W, Room, basin, board, box, case, cupboard, lamp_dome, room_asset, socket, tap
from mathutils import Vector


def shoes(at, color, turn=0.0, size=0.25, strap=False):
    """A pair of shoes or school shoes, toes to -Y."""
    p = []
    for s in (-1, 1):
        o = K.stack("shoe", [(-0.030, 0.0), (0.026, 0.0), (0.040, -0.05), (0.046, -0.19), (0.010, -0.255), (-0.030, -0.245), (-0.046, -0.17), (-0.038, -0.05)], [(0.0, 0.0), (0.0, 0.020), (0.010, 0.062)], color, "LL_Paint", angle=60, colors=["cream", color])
        for v in o.data.vertices:
            if v.co.y < -0.12 and v.co.z > 0.03:
                v.co.z -= 0.016
        p.append(K.place(o, (s * 0.055, 0, 0), (0, 0, s * 3), (s, 1, 1)))
    k = size / 0.25
    return K.place(ll.join("shoes", p), at, (0, 0, turn), (k, k, k))


def standing_fan(r, x, y, turn=0.0):
    """The living-room floor fan; its blades are a separate object."""
    c = ll.mix("white", "sky", 0.25)
    p = [K.lathe("base", [(0.19, 0), (0.19, 0.02), (0.15, 0.038), (0.03, 0.05)], (0, 0, 0), c, "LL_Gloss", sides=14), ll.tube("pole", [(0, 0, 0.04), (0, 0, 1.06)], 0.016, "steel", "LL_Metal", sides=7),
         K.lathe("head", [(0, 0), (0.050, 0.004), (0.060, 0.03), (0.060, 0.13), (0.03, 0.16), (0, 0.162)], (0, 0.15, 1.13), c, "LL_Gloss", sides=10, rot=(90, 0, 0)), K.slab("controls", (0.10, 0.05, 0.09), (0, 0, 0.98), c, "LL_Gloss", r=0.015)]
    for rr, yy in ((0.205, -0.045), (0.205, -0.115), (0.115, -0.128)):
        p.append(ll.tube("cage", [(rr * math.cos(a), yy, 1.13 + rr * math.sin(a)) for a in (k * math.tau / 14 for k in range(14))], 0.006, "white", "LL_Gloss", sides=3, closed=True))
    for k in range(10):
        a = k * math.tau / 10
        p.append(ll.tube("wire", [(0.20 * math.cos(a), -0.045, 1.13 + 0.20 * math.sin(a)), (0.205 * math.cos(a), -0.115, 1.13 + 0.205 * math.sin(a)), (0.03 * math.cos(a), -0.135, 1.13 + 0.03 * math.sin(a))], 0.0035, "white", "LL_Gloss", sides=3, caps=False))
    blades = [K.lathe("nub", [(0.034, 0), (0.030, 0.025), (0, 0.032)], (0, -0.060, 1.13), "sea", "LL_Gloss", sides=10, rot=(90, 0, 0))]
    for i in range(3):
        b = K.plate("blade", K.round_poly([(-0.022, 0.02), (0.022, 0.02), (0.085, 0.11), (0.055, 0.185), (-0.045, 0.180), (-0.055, 0.09)], 0.03, 1), -0.002, 0.002, ll.mix("sky", "sea", 0.45), "LL_Gloss", r=0, rot=(90, 0, 0))
        b = K.place(b, (0, 0, 0), (0, 0, 14))
        blades.append(K.place(b, (0, -0.075, 1.13), (0, 120 * i, 0)))
    for o in p:
        K.place(o, (x, y, 0), (0, 0, turn))
    for o in blades:
        K.place(o, (x, y, 0), (0, 0, turn))
    a = math.radians(turn)
    r.add(p)
    r.move(blades, "fan_1", (x + 0.075 * math.sin(a), y - 0.075 * math.cos(a), 1.13))


# ---------------------------------------------------------------- 4. home

@room_asset("SM_Set_Home")
def home():
    r = Room("SM_Set_Home", inside=ll.mix("cream", "white", 0.20), outside=ll.mix("coral", "cream", 0.68), skirt=ll.mix("timber", "bark", 0.35))
    rng = r.rng
    r.parquet(ll.mix("timber", "terracotta", 0.10), 0.5, 3)

    # front door: a panelled timber leaf that opens in, and the metal gate every flat has outside it
    u = -1.42
    r.door("l", u, 0.96, 2.10, color=ll.mix("timber_dark", "terracotta", 0.18), frame=ll.mix("timber_dark", "bark", 0.3), vision=None, hinge=1, panels=True)
    g, w, y = [], 0.92, T + 0.045
    white = ll.mix("white", "sky", 0.12)
    x0, x1 = u - w / 2, u + w / 2
    g.append(ll.tube("gate", [(x0, y, 0.03), (x1, y, 0.03), (x1, y, 2.06), (x0, y, 2.06)], 0.018, white, "LL_Gloss", sides=6, closed=True))
    for k in range(1, 8):
        x = x0 + w * k / 8
        g.append(ll.tube("bar", [(x, y, 0.04), (x, y, 2.05)], 0.0075, white, "LL_Gloss", sides=4, caps=False))
    for z in (0.62, 1.42):
        g.append(ll.tube("rail", [(x0, y, z), (x1, y, z)], 0.013, white, "LL_Gloss", sides=5, caps=False))
    for z in (0.82, 1.02, 1.22):
        g.append(ll.tube("wave", [(x0 + w * k / 8, y - 0.012, z + 0.055 * (1 if k % 2 else -1) * (0 if k in (0, 8) else 1)) for k in range(9)], 0.008, white, "LL_Gloss", sides=3, caps=False))
    g.append(K.slab("lock", (0.09, 0.05, 0.15), (x0 + 0.06, y, 1.0), "steel", "LL_Metal", r=0.008))
    r.move(g, "gate", (x1, y, 0.0), "l")

    # shoe rack and the hooks by the door
    q = []
    for z in (0.09, 0.33, 0.57):
        q.append(board((1.00, 0.29, 0.022), (0.02, 0, z), "timber"))
    for x in (-0.47, 0.51):
        q.append(board((0.024, 0.29, 0.60), (x, 0, 0), "timber"))
    for i, (x, z, c, s) in enumerate(((-0.33, 0.113, "white", 0.24), (-0.05, 0.113, "white", 0.20), (0.24, 0.113, "charcoal", 0.27), (-0.33, 0.353, "coral", 0.17), (-0.05, 0.353, "sea", 0.25), (0.30, 0.353, "bark", 0.26))):
        q.append(shoes((x, -0.005, z), c, rng.uniform(-3, 3), s))
    q.append(A.pot_plant((-0.30, -0.15, 0.592), 0.30, "teal", "trailing", 5))
    q.append(K.lathe("bowl", [(0.045, 0), (0.09, 0.03), (0.10, 0.052), (0.092, 0.050), (0.04, 0.012), (0, 0.012)], (0.18, -0.15, 0.592), "loop_yellow", "LL_Gloss", sides=12))
    q.append(box((0.62, 0.018, 0.07), (0.02, 0, 1.42), "timber", r=0.005))
    for i, x in enumerate((-0.22, -0.06, 0.10, 0.26)):
        q.append(ll.tube("hook", [(x, -0.016, 1.44), (x, -0.055, 1.435), (x, -0.062, 1.46)], 0.006, "steel", "LL_Metal", sides=4))
    q.append(ll.tube("umbrella", [(0.26, -0.05, 1.43), (0.265, -0.045, 1.36), (0.27, -0.06, 0.98), (0.27, -0.06, 0.70)], [0.008, 0.030, 0.036, 0.008], "coral", "LL_Cloth", sides=8))
    q.append(K.slab("school_bag", (0.27, 0.12, 0.34), (-0.14, -0.085, 1.02), "navy", "LL_Cloth", r=0.045, taper=(0.86, 0.8)))
    q.append(ll.tube("strap", [(-0.20, -0.06, 1.35), (-0.22, -0.055, 1.44), (-0.08, -0.055, 1.44), (-0.08, -0.06, 1.35)], 0.008, "charcoal", "LL_Cloth", sides=4, caps=False))
    r.add(q, wall="l", u=0.10)
    # how tall we were: pencil marks by the shoe rack
    for i, z in enumerate((0.78, 0.86, 0.97, 1.05, 1.13, 1.20, 1.31, 1.45, 1.56)):
        r.add(K.decal("height", K.rrect(-0.05, z, 0.05 - 0.02 * (i % 2), z + 0.008, 0), (0, -0.0012, 0), ("sea", "coral")[i % 2]), wall="l", u=-0.72)
    r.add(K.place(A.framed(0.62, 0.46, "sea"), (0, 0, 1.92)), wall="l", u=1.00)

    # television console, screen and display cabinet
    p = cupboard(2.90, 0.44, 0.42, 4, ll.mix("timber", "cream", 0.35), at=(-1.30, 0, 0), pulls=None, top="timber", plinth=0.07)
    p.append(K.plate("tv", K.rrect(-0.74, -0.43, 0.74, 0.43, 0.012, 2), 0.02, 0.055, "charcoal", "LL_Gloss", r=0.008, rot=(90, 0, 0), at=(-1.45, 0, 1.30)))
    p.append(box((0.9, 0.09, 0.07), (-1.45, -0.09, 0.476), "charcoal", "LL_Gloss", r=0.012))
    p.append(A.pot_plant((-2.52, -0.21, 0.475), 0.46, ll.mix("sea", "white", 0.2), "strap", 8))
    p.append(F.books_flat((-0.22, -0.20, 0.475), ("coral", "sea", "sage"), turn=12))
    r.add(p, wall="b")
    r.move([K.screen("screen", 1.45, 0.83, (-1.45, -0.0565, 1.30), color=ll.mix("navy", "sea", 0.35))], "screen", (-1.45, -0.0565, 1.30), "b")
    tone = ll.mix("timber", "cream", 0.35)
    p, cells = case(1.36, 2.16, 0.36, 2, 5, tone, ll.mix("sun", "cream", 0.55), x=1.02, heights=[0, 0.62, 1.00, 1.38, 1.76], base=0.05)
    for i in range(2):
        cx = 1.02 + (i - 0.5) * 0.655
        p.append(box((0.632, 0.02, 0.60), (cx, -0.352, 0.075), K.vary(tone, 0.03), r=0.005))
        p.append(ll.tube("pull", [(cx + (0.27 if i == 0 else -0.27), -0.392, 0.40), (cx + (0.27 if i == 0 else -0.27), -0.392, 0.52)], 0.006, "steel", "LL_Metal", sides=5))
        hole = K.rrect(-0.275, 0.05, 0.275, 1.37, 0)
        p.append(K.plate("glassdoor", K.rrect(-0.315, 0.01, 0.315, 1.41, 0), 0.352, 0.370, tone, r=0.003, holes=[hole], rot=(90, 0, 0), at=(cx, 0, 0.70)))
        p.append(K.decal("pane", hole, (cx, -0.362, 0.70), F.GLASS, mat="LL_GlassClear"))
    z1, z2, z3, z4 = (cells[k][0][2] for k in (1, 2, 3, 4))
    a, b = 0.70, 1.35
    p += [K.place(A.framed(0.20, 0.25, "grad", seed=3), (a - 0.12, -0.16, z4 + 0.125), (-6, 0, 6)), K.place(A.framed(0.24, 0.18, "family", seed=1), (a + 0.12, -0.18, z4 + 0.09), (-6, 0, -8)), F.bottle((a - 0.12, -0.2, z2), 0.085, 0.24, ll.mix("cream", "white", 0.5), "timber", sides=9)]
    p += [F.mini_mug((a + 0.03 + 0.10 * k, -0.20 + 0.05 * (k % 2), z2), c, 60 * k) for k, c in enumerate(("coral", "mint", "loop_yellow"))]
    for x, c in ((a - 0.15, "loop_yellow"), (a + 0.02, ll.mix("steel", "white", 0.3)), (a + 0.18, "orange")):
        p.append(K.lathe("trophy", [(0.040, 0), (0.040, 0.03), (0.010, 0.045), (0.046, 0.13), (0.052, 0.185), (0, 0.15)], (x, -0.18, z3), c, "LL_Metal", sides=8, colors=["bark_dark", "bark_dark", c, c, c]))
    p += [A.book_run(b - 0.28, b + 0.10, z1, 0.22, rng, h=(0.18, 0.27)), F.books_flat((b + 0.20, -0.18, z1), ("teal", "sun"), 0.16, 0.22), A.book_run(a - 0.28, a + 0.24, z1, 0.22, rng, h=(0.18, 0.27), gap=0.1)]
    for k in range(3):
        p.append(K.lathe("plate", [(0.05, 0), (0.105, 0.012), (0.108, 0.016), (0, 0.010)], (b - 0.19 + 0.19 * k, -0.075, z4 + 0.115), ("white", ll.mix("sky", "white", 0.5), "white")[k], "LL_Gloss", sides=14, rot=(78, 0, 0), colors=["white", "sea", ("mint", "white", "pink")[k]]))
    p += [F.bottle((b - 0.16, -0.18, z2), 0.05, 0.22, ll.mix("teal", "white", 0.3), "timber", sides=10), K.lathe("vase", [(0.04, 0), (0.07, 0.07), (0.055, 0.15), (0.030, 0.19), (0.040, 0.21), (0.03, 0.20), (0, 0.14)], (b + 0.06, -0.18, z2), "sea", "LL_Gloss", sides=12, colors=["white", "sea", "white", "sea", "white", "white"]), K.lathe("tin", [(0.06, 0), (0.06, 0.15), (0.063, 0.15), (0.063, 0.18), (0, 0.185)], (b + 0.20, -0.18, z2), "red", "LL_Gloss", sides=12, colors=["red", "loop_yellow", "loop_yellow", "loop_yellow"]), A.pot_plant((b, -0.18, z3), 0.27, "white", "fern", 6)]
    r.add(p, wall="b")
    # tear-off calendar: a blank page for today
    q = [K.plate("card", K.rrect(-0.15, -0.24, 0.15, 0.24, 0.01, 1), 0, 0.006, "red", r=0.002, rot=(90, 0, 0)), K.decal("sun", K.circle(0.055, 14, (0, 0.165)), (0, -0.0072, 0), "loop_yellow"), box((0.20, 0.022, 0.24), (0, -0.006, -0.20), "white", r=0.002)]
    q += [K.decal("month", K.rrect(-0.085, 0.005, 0.085, 0.028, 0), (0, -0.0292, 0), "red"), ll.mesh("curl", [(0.02, -0.0295, -0.20), (0.10, -0.0295, -0.20), (0.10, -0.0295, -0.13), (0.045, -0.055, -0.185), (0.075, -0.055, -0.150)], [(0, 1, 3), (1, 4, 3), (1, 2, 4)], ll.mix("white", "cream", 0.6))]
    r.add(K.place(ll.join("calendar", q), (0, 0, 1.72)), wall="b", u=-2.72)

    # family photo shelf: orchids, a lamp, and everyone who matters
    q = [box((1.02, 0.19, 0.032), (0, 0, 1.36), "timber", r=0.007, bottom=False)] + [box((0.03, 0.14, 0.09), (x, 0, 1.27), "timber", r=0.004) for x in (-0.36, 0.36)]
    q += [K.place(A.framed(0.19, 0.24, "couple", "bark_dark", seed=2), (-0.33, -0.05, 1.513), (-7, 0, 0)), K.place(A.framed(0.26, 0.20, "family", ll.mix("orange", "sun", 0.4), seed=4), (-0.06, -0.05, 1.493), (-7, 0, 0)), K.place(A.framed(0.16, 0.20, "grad", "white", seed=6), (0.17, -0.05, 1.493), (-7, 0, 0))]
    q.append(K.lathe("vase", [(0.030, 0), (0.042, 0.05), (0.022, 0.12), (0.028, 0.14), (0, 0.12)], (0.38, -0.09, 1.392), ll.mix("teal", "white", 0.4), "LL_Gloss", sides=10))
    for k, (dx, dz) in enumerate(((-0.10, 0.20), (0.03, 0.27), (0.11, 0.17))):
        path = K.spline([(0.38, -0.09, 1.50), (0.38 + dx * 0.4, -0.10, 1.50 + dz * 0.8), (0.38 + dx * 1.3, -0.12, 1.50 + dz)], 3)
        q.append(ll.tube("stem", path, 0.0035, "leaf", sides=3, caps=False))
        for j in range(3, 7, 1):
            x, yy, z = path[j]
            q.append(K.decal("orchid", A.star(0.030, 5, 0.55, turn=j), (x, yy - 0.012, z), ("magenta", ll.mix("magenta", "white", 0.45))[k % 2]))
            q.append(K.decal("heart", K.circle(0.007, 5), (x, yy - 0.016, z), "loop_yellow"))
    r.add(q, wall="b", u=2.62)
    r.add(K.place(A.clock(0.15, "teal", (7, 25)), (2.62, 0, 2.32)), wall="b")
    r.add(socket(0.10, 0.30, 2), wall="b")

    # window with grille and curtains
    r.window("r", 0.10, 0.95, 2.70, 1.35, cols=3, frame=ll.mix("white", "steel", 0.2))
    gr = []
    for k in range(1, 12):
        x = -1.25 + 2.70 * k / 12
        gr.append(K.double(K.ribbon("grille", [(x, 1.00), (x, 2.25)], 0.012, (0, 0.030, 0), "white", mat="LL_Gloss")))
    for z in (1.22, 1.625, 2.03):
        gr.append(K.double(K.ribbon("grille", [(-1.20, z), (1.40, z)], 0.014, (0, 0.028, 0), "white", mat="LL_Gloss")))
    r.add(gr, wall="r")
    soft = ll.mix("teal", "white", 0.42)
    r.add(F.rod(-1.55, 1.75, 2.45), F.curtain(-1.52, -0.92, 0.10, 2.44, soft, 6), F.curtain(1.12, 1.72, 0.10, 2.44, soft, 6), wall="r")
    # a window-ledge bench below, with cushions
    q = [box((2.70, 0.42, 0.40), (0.10, 0, 0), ll.mix("timber", "cream", 0.35), r=0.012)] + [board((0.655, 0.016, 0.28), (0.10 + (k - 1.5) * 0.665, -0.418, 0.075), K.vary(ll.mix("timber", "cream", 0.25), 0.03, rng)) for k in range(4)]
    q += [K.slab("pad", (2.64, 0.40, 0.075), (0.10, -0.205, 0.40), ll.mix("terracotta", "cream", 0.35), "LL_Cloth", r=0.03), F.pillow((-0.95, -0.13, 0.63), "loop_yellow", 0.36, (68, 0, 10)), F.pillow((-0.60, -0.14, 0.62), soft, 0.34, (66, 0, -8)), F.pillow((1.15, -0.13, 0.63), "coral", 0.36, (68, 0, -6))]
    r.add(q, wall="r")
    standing_fan(r, 3.02, 1.98, -38)
    return r.finish()


# ---------------------------------------------------------------- 5. bedroom

@room_asset("SM_Set_Bedroom")
def bedroom():
    wall = ll.mix("lilac", "white", 0.52)
    r = Room("SM_Set_Bedroom", inside=wall, outside=ll.mix("lilac", "cream", 0.50), skirt="white")
    rng = r.rng
    r.boards(ll.mix("timber", "cream", 0.22), 0.16, 1.3, 0.05)
    # a big sunrise painted behind the bed
    arc = lambda rad, x: [(x + rad * math.cos(math.pi * k / 20), 0.10 + rad * math.sin(math.pi * k / 20)) for k in range(21)]
    for i, (rad, c) in enumerate(((2.02, ll.mix("lilac", "plum", 0.22)), (1.62, ll.mix("coral", "lilac", 0.45)), (1.20, ll.mix("orange", "coral", 0.45)))):
        pts = [(max(-3.5, x), z) for x, z in arc(rad, -2.20)]
        r.add(K.decal("sunrise", [p for j, p in enumerate(pts) if j == 0 or p != pts[j - 1]], (0, -0.0012 * (i + 1), 0), c), wall="b")
    r.add(K.decal("rug", K.circle(1.18, 36), (0.35, -0.55, 0.002), ll.mix("navy", "lilac", 0.45), (0, 0, 0)), K.decal("rug", K.circle(1.02, 36), (0.35, -0.55, 0.0035), ll.mix("cream", "lilac", 0.35), (0, 0, 0)), K.decal("rug", K.circle(0.52, 28), (0.35, -0.55, 0.005), ll.mix("coral", "cream", 0.45), (0, 0, 0)))

    # built-in bed with drawers, along the back wall
    tone = ll.mix("timber", "cream", 0.45)
    p = [box((2.16, 1.10, 0.36), (-2.42, 0, 0), tone, r=0.012), box((0.05, 1.10, 0.86), (-3.475, 0, 0), tone, r=0.012), box((0.05, 1.10, 0.60), (-1.335, 0, 0), tone, r=0.012)]
    for k in range(3):
        p.append(box((0.67, 0.016, 0.25), (-2.42 + (k - 1) * 0.69, -1.098, 0.055), ll.mix(tone, "white", 0.25), r=0.005))
        p.append(K.decal("grip", K.rrect(-0.07, 0, 0.07, 0.022, 0.011, 2), (-2.42 + (k - 1) * 0.69, -1.1155, 0.235), K.dim(tone, 0.45)))
    p.append(K.slab("mattress", (2.04, 1.02, 0.17), (-2.41, -0.55, 0.355), "white", "LL_Cloth", r=0.05))
    # duvet: a soft sheet that falls over the front edge, turned back at the pillow
    n, m = 9, 7
    vs = []
    for i in range(n + 1):
        for j in range(m + 1):
            x = -2.92 + 1.58 * i / n
            t = j / m
            y = -0.03 - 1.10 * min(1, t * 1.28)
            z = 0.545 + 0.018 * math.sin(i * 1.9 + j * 1.3) + 0.012 * math.sin(i * 0.9 - j * 2.1)
            if t * 1.28 > 1:
                y = -1.125 - 0.010 * math.sin(i * 2.2)
                z = 0.54 - (t * 1.28 - 1) * 1.10 * 0.85
            elif t * 1.28 > 0.9:
                z -= 0.012
            vs.append((x, y, z))
    fs = [(i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j) for i in range(n) for j in range(m)]
    duvet = ll.mesh("duvet", vs, fs, ll.mix("sea", "navy", 0.25), "LL_Cloth", smooth=True)
    ll.paint(duvet, ll.mix("sky", "white", 0.35), where=lambda c, nn: c.x < -2.72)
    ll.paint(duvet, ll.mix("sea", "sky", 0.35), where=lambda c, nn: -1.98 < c.x < -1.80)
    p.append(duvet)
    p += [F.pillow((-3.20, -0.52, 0.575), "white", 0.58, (0, -10, 90), 0.07), F.pillow((-3.17, -0.44, 0.70), "loop_yellow", 0.34, (0, 62, 90))]
    # a much-loved bear
    fur = ll.mix("timber", "orange", 0.25)
    p += [ll.sphere("bear", 0.085, (-2.80, -0.28, 0.63), fur, "LL_Cloth", (1, 0.9, 1), 2), ll.sphere("bear", 0.066, (-2.80, -0.295, 0.765), fur, "LL_Cloth", detail=2), ll.sphere("snout", 0.028, (-2.80, -0.355, 0.755), "cream", "LL_Cloth", detail=1)]
    p += [ll.sphere("ear", 0.024, (-2.80 + s * 0.052, -0.29, 0.825), fur, "LL_Cloth", detail=1) for s in (-1, 1)] + [ll.sphere("paw", 0.035, (-2.80 + s * 0.085, -0.35, 0.585 + 0.07 * k), fur, "LL_Cloth", detail=1) for s in (-1, 1) for k in (0, 1)]
    p += [K.decal("eye", K.circle(0.007, 6), (-2.80 + s * 0.024, -0.3585, 0.785), "charcoal") for s in (-1, 1)]
    # shelf above the bed, and a string of lights
    p += [box((1.95, 0.22, 0.032), (-2.42, 0, 1.52), "white", r=0.007, bottom=False), A.book_run(-3.36, -2.62, 1.552, 0.17, rng, h=(0.15, 0.24), gap=0.06), A.pot_plant((-2.40, -0.11, 1.552), 0.30, "coral", "trailing", 9)]
    p.append(K.lathe("trophy", [(0.040, 0), (0.040, 0.03), (0.010, 0.045), (0.012, 0.085), (0.046, 0.13), (0.052, 0.185), (0.044, 0.185), (0, 0.10)], (-2.08, -0.11, 1.552), "loop_yellow", "LL_Metal", sides=10, colors=["bark_dark", "bark_dark"] + ["loop_yellow"] * 5))
    p += [K.place(A.framed(0.17, 0.21, "couple", "white", seed=8), (-1.88, -0.07, 1.66), (-7, 0, 0)), ll.sphere("ball", 0.075, (-1.62, -0.11, 1.63), "orange", "LL_Gloss", detail=2)]
    wire = [(-3.42 + 2.1 * k / 12, 2.42 - 0.10 * abs(math.sin(k * math.pi / 4))) for k in range(13)]
    p.append(K.ribbon("wire", wire, 0.005, (0, -0.012, 0), "charcoal"))
    for k, (x, z) in enumerate(wire[1:-1]):
        p.append(ll.sphere("bulb", 0.019, (x, -0.022, z - 0.022), ll.mix(("sun", "coral", "sun", "sky")[k % 4], "white", 0.35), "LL_Emit", detail=0))
    r.add(p, wall="b")

    # the study corner beneath a window full of lit flats
    r.window("b", 0.55, 1.02, 1.90, 1.22, cols=2, frame="white")
    F.vista(r, "b", 0.55, 1.02, 1.90, 1.22, T, night=True, seed=5)
    soft = ll.mix("plum", "lilac", 0.45)
    r.add(F.rod(-0.72, 1.82, 2.40, color="white"), F.curtain(-0.70, -0.32, 0.80, 2.39, soft, 4), F.curtain(1.42, 1.80, 0.80, 2.39, soft, 4), wall="b")
    p = [box((3.05, 0.62, 0.036), (0.55, 0, 0.714), "timber", r=0.010, bottom=False), box((0.42, 0.56, 0.714), (-0.72, 0, 0), "white", r=0.010), box((0.036, 0.58, 0.714), (2.04, 0, 0), "white", r=0.006)]
    for k, (z, h) in enumerate(((0.05, 0.24), (0.30, 0.19), (0.50, 0.19))):
        p.append(box((0.395, 0.016, h), (-0.72, -0.558, z), ("lilac", ll.mix("lilac", "white", 0.3), ll.mix("lilac", "white", 0.55))[k], r=0.005))
        p.append(ll.sphere("knob", 0.014, (-0.72, -0.586, z + h * 0.6), "white", "LL_Gloss", detail=1))
    # desk lamp, books, headphones, a half-finished cube
    lx = 1.62
    p += [K.lathe("lampbase", [(0.075, 0), (0.075, 0.016), (0.012, 0.026)], (lx, -0.20, 0.75), "coral", "LL_Gloss", sides=12), ll.tube("lamparm", [(lx, -0.20, 0.77), (lx + 0.10, -0.18, 1.00), (lx - 0.06, -0.26, 1.18)], 0.009, "coral", "LL_Gloss", sides=5)]
    shade = K.lathe("lampshade", [(0.070, 0), (0.060, 0.03), (0.022, 0.085), (0, 0.09)], (0, 0, 0), "coral", "LL_Gloss", sides=12)
    glow = K.lathe("lampglow", [(0.066, 0.004), (0, 0.004)], (0, 0, 0), LAMP, "LL_Emit", sides=12)
    glow.data.flip_normals()
    p.append(K.place(ll.join("lamphead", [shade, glow]), (lx - 0.09, -0.29, 1.14), (24, 22, 0)))
    p += [A.book_run(-0.86, -0.42, 0.75, 0.20, rng, h=(0.18, 0.28)), F.books_flat((1.86, -0.30, 0.75), ("navy", "coral", "mint", "sun"), 0.19, 0.26, 8)]
    import kit_school as C
    p.append(C.pencil_pot((-0.24, -0.16, 0.75), "teal", 7))
    p.append(C.mug((1.28, -0.36, 0.75), "sea", turn=200))
    # pinboard with ticket-stub memories, above the desk's right end
    r.add(p, wall="b")
    r.add(K.place(A.pinboard(0.86, 0.86, 7, 9, frame="white", cork=ll.mix("sky", "white", 0.4), sizes=((0.15, 0.20), (0.20, 0.15), (0.12, 0.12))), (2.44, 0, 1.70)), wall="b")
    # right wall: door, hooks and a guitar
    r.door("r", 1.55, 0.90, 2.08, color="white", frame="white", vision=None, panels=True)
    g = [K.stack("guitar", A.blob([(0, -0.36), (0.17, -0.30), (0.18, -0.16), (0.115, -0.04), (0.135, 0.08), (0.0, 0.14), (-0.135, 0.08), (-0.115, -0.04), (-0.18, -0.16), (-0.17, -0.30)], 2), [(0.0, 0.0), (0.0, 0.075), (0.012, 0.085)], ll.mix("orange", "timber", 0.45), "LL_Gloss", colors=[ll.mix("bark", "terracotta", 0.3), "loop_cream"], angle=40)]
    K.place(g[0], (0, 0, 0), (90, 0, 0))
    g += [K.decal("hole", K.circle(0.046, 12, (0, -0.06)), (0, -0.0865, 0), "bark_dark"), K.slab("neck", (0.048, 0.022, 0.52), (0, -0.090, 0.05), "bark_dark", r=0.006), K.slab("head", (0.070, 0.020, 0.13), (0, -0.085, 0.565), "bark", r=0.008, taper=(1.15, 1)), K.slab("bridge", (0.12, 0.012, 0.022), (0, -0.090, -0.20), "bark_dark", r=0.003)]
    g += [K.ribbon("string", [(d, -0.19), (d * 0.8, 0.60)], 0.0016, (0, -0.1035, 0), "steel") for d in (-0.015, -0.005, 0.005, 0.015)]
    r.add(K.place(ll.join("guitar", g), (0, 0, 1.42), (0, 5, 0)), wall="r", u=-0.45)
    q = [box((0.62, 0.018, 0.07), (0, 0, 1.62), "white", r=0.005)] + [ll.tube("hook", [(x, -0.016, 1.65), (x, -0.055, 1.645), (x, -0.062, 1.67)], 0.006, "steel", "LL_Metal", sides=4) for x in (-0.2, 0.0, 0.2)]
    q.append(K.slab("hoodie", (0.40, 0.11, 0.60), (-0.12, -0.075, 1.02), "teal", "LL_Cloth", r=0.05, taper=(0.72, 0.85)))
    q.append(K.slab("sleeve", (0.11, 0.09, 0.52), (0.08, -0.080, 1.05), K.dim("teal", 0.88), "LL_Cloth", r=0.04, rot=(0, -7, 0)))
    q.append(K.lathe("cap", [(0.092, 0), (0.090, 0.035), (0.060, 0.080), (0, 0.095)], (0.20, -0.03, 1.60), "coral", "LL_Cloth", sides=12, rot=(80, 0, 0)))
    r.add(q, wall="r", u=0.55)
    # left wall: posters of far places, and a skateboard
    r.add(K.place(A.framed(0.62, 0.84, "moon", "charcoal", 0.0), (0, 0, 1.75)), wall="l", u=0.35)
    r.add(K.place(A.framed(0.50, 0.66, "hills", "white", 0.0), (0, 0, 1.68)), wall="l", u=-0.42)
    deck = K.plate("deck", K.rrect(-0.10, -0.40, 0.10, 0.40, 0.099, 5), 0.0, 0.012, "timber", r=0.003, rot=(90, 0, 0))
    ll.paint(deck, "coral", where=lambda c, nn: nn.y < -0.6 and abs(c.z) < 0.5)
    sk = [deck] + [K.lathe("roller", [(0.026, 0), (0.026, 0.034), (0, 0.034)], (s * 0.085 - 0.017, -0.045, z), "loop_yellow", "LL_Gloss", sides=10, rot=(0, 90, 0)) for s in (-1, 1) for z in (-0.25, 0.25)] + [K.slab("truck", (0.13, 0.035, 0.05), (0, -0.030, z - 0.025), "steel", "LL_Metal", r=0) for z in (-0.25, 0.25)]
    r.add(K.place(ll.join("skateboard", sk), (0, -0.09, 0.42), (-9, 0, 0)), wall="l", u=-1.35)
    r.add(box((0.72, 0.16, 0.026), (0, 0, 2.30), "white", r=0.006, bottom=False), A.book_run(-0.30, 0.10, 2.326, 0.13, rng, h=(0.15, 0.22)), wall="l", u=-1.35)
    r.add(socket(0.0, 0.30, 2), wall="b", u=2.60)
    return r.finish()
