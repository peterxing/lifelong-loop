"""Room sets for work and study. Registered by kit_sets.py."""
import math

import kit_art as A
import kit_fit as F
import kit_sets as R
import kit_util as K
import ll
from kit_sets import ALU, D, H, LAMP, PALE, T, W, Room, basin, board, box, case, cupboard, lamp_dome, room_asset, socket, tap
from mathutils import Matrix, Vector


def roster(w=1.5, h=0.9, cols=6, rows=8, seed=2):
    """A duty roster: a grid of colour blocks on a white board."""
    import random
    rng = random.Random(seed)
    p = [K.plate("frame", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.012, 1), 0, 0.022, "steel", "LL_Metal", r=0.005, rot=(90, 0, 0), holes=[K.rrect(-w / 2 + 0.02, -h / 2 + 0.02, w / 2 - 0.02, h / 2 - 0.02, 0)]), K.decal("face", K.rrect(-w / 2 + 0.01, -h / 2 + 0.01, w / 2 - 0.01, h / 2 - 0.01, 0), (0, -0.010, 0), "white")]
    items, a, b = [], (w - 0.12) / cols, (h - 0.12) / rows
    for i in range(cols):
        for j in range(rows):
            if j == rows - 1:
                c = "teal"
            elif i == 0:
                c = ll.mix("steel", "white", 0.4)
            elif rng.random() < 0.62:
                c = ll.mix(rng.choice(("coral", "loop_yellow", "sea", "sage", "lilac")), "white", 0.25)
            else:
                continue
            items.append((F.rect(-w / 2 + 0.06 + i * a + 0.008, -h / 2 + 0.06 + j * b + 0.008, -w / 2 + 0.06 + (i + 1) * a - 0.008, -h / 2 + 0.06 + (j + 1) * b - 0.008, -0.0115), c))
    p.append(K.clean(F.quads("blocks", items)))
    return ll.join("roster", p)


# ---------------------------------------------------------------- 3. staff room

@room_asset("SM_Set_StaffRoom")
def staff_room():
    r = Room("SM_Set_StaffRoom", inside=ll.mix("cream", "white", 0.25), outside=ll.mix("sage", "cream", 0.45), skirt=ll.mix("timber_dark", "timber", 0.4))
    rng = r.rng
    carpet = ll.mix("teal", "steel", 0.60)
    r.tiles(0.5, 0.5, lambda i, j, g: K.vary(ll.mix(carpet, "navy", 0.10 if (i + j) % 2 else 0.18), 0.035, g))
    # pantry corner has its own tiled floor
    items = []
    for i in range(8):
        for j in range(5):
            x, y, s, q = 1.10 + i * 0.30, 1.00 + j * 0.30, 0.30, 0.004
            items.append((((x + q, y + q, 0.004), (x + s - q, y + q, 0.004), (x + s - q, y + s - q, 0.004), (x + q, y + s - q, 0.004)), K.vary(ll.mix("cream", "white", 0.3) if (i + j) % 2 else ll.mix("terracotta", "cream", 0.55), 0.04, rng)))
    r.add(F.quads("pantry_floor", items), K.decal("grout", K.rrect(1.08, 0.98, 3.5, 2.5, 0), (0, 0, 0.002), "timber_dark", (0, 0, 0)))

    # files to the ceiling
    p, cells = case(2.30, 2.30, 0.34, 3, 6, "timber", x=-2.32, base=0.04)
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            n = (i + k * 2) % 7
            if n == 3:
                p.append(F.books_flat(((x0 + x1) / 2 - 0.16, -0.17, z0), ("sea", "coral", "sage", "sea", "loop_yellow", "teal", "lilac"), 0.21, 0.28, 4, seed=k))
                p.append(F.books_flat(((x0 + x1) / 2 + 0.17, -0.17, z0), ("coral", "sage", "loop_yellow", "sea"), 0.21, 0.28, -6, seed=k + 9))
            elif n == 5:
                p += [box((0.30, 0.26, 0.24), ((x0 + x1) / 2 - 0.17 + 0.34 * q, -0.03, z0), ll.mix("timber", "cream", 0.5), r=0.006) for q in range(2)]
                p += [K.decal("label", K.rrect(-0.06, 0.07, 0.06, 0.14, 0), ((x0 + x1) / 2 - 0.17 + 0.34 * q, -0.2915, z0), "white") for q in range(2)]
            else:
                p.append(A.files(x0 + 0.008, x1 - (0.13 if n == 1 else 0.0), z0, 0.29, rng, h=0.30, w=0.075))
    p.append(A.pot_plant((-3.10, -0.17, 2.30), 0.42, ll.mix("teal", "white", 0.3), "trailing", 3))
    p.append(box((0.34, 0.26, 0.22), (-2.05, -0.03, 2.30), "coral", r=0.01))
    r.add(p, wall="b")

    # pigeonholes over a cupboard, one for every teacher
    p = cupboard(1.62, 0.90, 0.44, 3, "sage", at=(-0.12, 0, 0), top="timber")
    q, cells = case(1.56, 1.14, 0.32, 6, 6, "timber", ll.mix("timber", "cream", 0.45), z=0.935, x=-0.12, edge=0.018)
    p += q
    tones = ("coral", "loop_yellow", "teal", "lilac", "sea", "pink", "sage", "orange")
    items = []
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            c = rng.random()
            items.append((F.rect(x0 + 0.05, z0 - 0.0135, x1 - 0.05, z0 - 0.002, -0.3225), tones[(i + k * 3) % 8]))
            if c < 0.36:
                p.append(F.books_flat(((x0 + x1) / 2, -0.17, z0), [rng.choice(tones) for _ in range(rng.choice((2, 3)))], 0.19, 0.27, 0, seed=i * 9 + k))
            elif c < 0.72:
                for s in range(2):
                    o = K.slab("paper", (0.19, 0.27, 0.004), (0, 0, 0), ("white", ll.mix("sun", "white", 0.5), ll.mix("sky", "white", 0.4))[(i + s) % 3], r=0)
                    p.append(K.place(o, ((x0 + x1) / 2, -0.18 - 0.02 * s, z0 + 0.012 + s * 0.016), (rng.uniform(-4, 4), rng.uniform(-5, 5), rng.uniform(-6, 6))))
    p.append(K.clean(F.quads("tags", items)))
    p += [F.mini_mug((-0.62, -0.16, 2.075), "coral", 40), K.lathe("trophy", [(0.05, 0), (0.05, 0.03), (0.012, 0.05), (0.055, 0.15), (0.062, 0.21), (0, 0.17)], (-0.12, -0.16, 2.075), "loop_yellow", "LL_Metal", sides=9, colors=["bark_dark", "bark_dark"] + ["loop_yellow"] * 3), K.place(A.framed(0.26, 0.20, "family", seed=5), (0.30, -0.10, 2.175), (-7, 0, 0))]
    r.add(p, wall="b")

    # pantry: sink under the window, kettle, a mug for everyone, fridge covered in drawings
    tone = ll.mix("mint", "white", 0.30)
    p = cupboard(2.38, 0.86, 0.58, 4, tone, at=(2.31, 0, 0), top="timber", pulls="h")
    p += basin(0.52, 0.36, 0.14, (2.05, -0.30, 0.895)) + tap((2.05, -0.09, 0.895), 0.26, 0.17)
    p += [F.kettle((1.38, -0.28, 0.895), "steel", 150), K.lathe("tin", [(0.055, 0), (0.055, 0.14), (0.060, 0.14), (0.060, 0.17), (0, 0.175)], (1.62, -0.16, 0.895), "coral", "LL_Gloss", sides=11, colors=["coral", "loop_cream", "loop_cream", "loop_cream"]), K.lathe("tin", [(0.050, 0), (0.050, 0.11), (0.054, 0.11), (0.054, 0.135), (0, 0.14)], (1.75, -0.18, 0.895), "loop_yellow", "LL_Gloss", sides=11, colors=["loop_yellow", "teal", "teal", "teal"]), F.mini_mug((2.55, -0.24, 0.895), "sea", 60), F.mini_mug((2.68, -0.32, 0.895), "loop_yellow", 200)]
    r.add(p, wall="b")
    r.window("b", 2.20, 1.18, 1.70, 1.10, cols=2, frame="white")
    p = cupboard(0.90, 0.86, 0.58, 2, tone, at=(-1.47, 0, 0), top="timber", pulls="h")
    p += [box((0.48, 0.34, 0.27), (-1.55, -0.08, 0.895), "charcoal", "LL_Gloss", r=0.015), K.decal("oven", K.rrect(-0.20, 0.045, 0.09, 0.225, 0.02, 2), (-1.55, -0.4215, 0.895), ll.mix("glass", "charcoal", 0.3), mat="LL_Glass"), K.decal("dial", K.circle(0.022, 9, (0.165, 0.10)), (-1.55, -0.4215, 0.895), "steel"), K.decal("clock", K.rrect(0.13, 0.17, 0.20, 0.20, 0), (-1.55, -0.4215, 0.895), "mint", mat="LL_Emit")]
    p += cupboard(1.36, 0.62, 0.32, 3, tone, at=(-1.70, 0, 1.55), plinth=0.0, pulls="h")
    p += [ll.tube("rail", [(-2.3, -0.10, 1.50), (-1.1, -0.10, 1.50)], 0.008, "steel", "LL_Metal", sides=5)]
    for i, c in enumerate(("coral", "teal", "loop_yellow", "lilac", "sage", "sea", "pink")):
        p.append(F.mini_mug((-2.18 + i * 0.165, -0.115, 1.43), c, 90, True))
    r.add(p, wall="r")
    r.add(F.fridge(0.60, 0.62, 1.62, ll.mix("sky", "white", 0.45)), wall="r", u=-0.68)
    r.add(A.pot_plant((-0.68, -0.30, 1.62), 0.34, "terracotta", "strap", 5), wall="r")
    r.add(K.place(roster(1.55, 0.95), (0, 0, 1.75)), wall="r", u=1.10)
    r.add(box((1.2, 0.05, 0.06), (0, 0, 1.12), "timber", r=0.006), *[ll.tube("hook", [(x, -0.045, 1.15), (x, -0.085, 1.145), (x, -0.092, 1.17)], 0.006, "steel", "LL_Metal", sides=4) for x in (-0.45, -0.15, 0.15, 0.45)], K.slab("tote", (0.32, 0.09, 0.36), (-0.45, -0.075, 0.68), "loop_yellow", "LL_Cloth", r=0.03, taper=(0.9, 0.7)), ll.tube("strap", [(-0.53, -0.07, 1.03), (-0.47, -0.07, 1.17), (-0.43, -0.07, 1.17), (-0.37, -0.07, 1.03)], 0.008, K.dim("loop_yellow", 0.8), "LL_Cloth", sides=4, caps=False), wall="r", u=1.10)

    # left wall: door, notices, the copier
    r.door("l", -1.55, 0.94, 2.10, color="loop_green", frame="white", vision="half")
    r.add(K.place(A.pinboard(1.75, 1.05, 11, 6, frame="timber"), (0, 0, 1.85)), wall="l", u=0.55)
    r.add(K.place(A.clock(0.15, "charcoal", (7, 5)), (0, 0, 2.66)), wall="l", u=0.55)
    c = ll.mix("white", "steel", 0.22)
    p = [box((0.64, 0.60, 0.72), (0, 0, 0.04), c, "LL_Gloss", r=0.018), box((0.62, 0.58, 0.20), (0, 0, 0.77), ll.mix("steel", "white", 0.35), "LL_Gloss", r=0.02), box((0.66, 0.54, 0.075), (0, -0.02, 0.98), "charcoal", "LL_Gloss", r=0.02)]
    p += [K.decal("drawer", K.rrect(-0.29, z, 0.29, z + 0.19, 0.015, 1), (0, -0.6015, 0), ll.mix(c, "steel", 0.25)) for z in (0.08, 0.30, 0.52)] + [K.decal("grip", K.rrect(-0.08, z + 0.145, 0.08, z + 0.165, 0.01, 1), (0, -0.6025, 0), "charcoal") for z in (0.08, 0.30, 0.52)]
    p += [K.place(K.slab("panel", (0.30, 0.15, 0.03), (0, 0, 0), "charcoal", "LL_Gloss", r=0.01), (0.10, -0.62, 0.95), (28, 0, 0)), K.place(K.decal("touch", K.rrect(-0.09, -0.05, 0.05, 0.05, 0.005, 1), (0, 0, 0.0315), "sky", (0, 0, 0), "LL_Emit"), (0.10, -0.62, 0.95), (28, 0, 0)), box((0.30, 0.40, 0.012), (-0.02, -0.08, 0.875), "white", r=0)]
    r.add(p, wall="l", u=1.98)
    r.add(A.pot_plant((-3.10, -0.58, 0), 0.95, "terracotta", "broad", 12))
    return r.finish()


# ---------------------------------------------------------------- 7. workshop

@room_asset("SM_Set_Workshop")
def workshop():
    r = Room("SM_Set_Workshop", inside=ll.mix("white", "steel", 0.12), dado=ll.mix("steel", "sea", 0.30), dado_h=1.05, line="loop_yellow", outside=ll.mix("steel", "cream", 0.40), skirt="charcoal")
    rng = r.rng
    floor = ll.mix("sage", "concrete", 0.58)
    r.tiles(1.0, 1.0, lambda i, j, g: K.vary(floor, 0.03, g), joint=K.dim(floor, 0.80), joint_w=0.008)
    # yellow safety line round the work area, and hatching by the roller door
    r.add(K.ribbon("line", K.rrect(-2.75, -1.95, 2.10, 1.18, 0.12, 3), 0.085, (0, 0, 0.003), "loop_yellow", (0, 0, 0), closed=True))
    for k in range(9):
        y = -1.72 + k * 0.32
        r.add(K.decal("hatch", [(2.42, y), (2.62, y), (3.30, y + 0.30), (3.10, y + 0.30)], (0, 0, 0.003), "loop_yellow", (0, 0, 0)))
    # pegboard with every tool's outline painted behind it
    p = [K.plate("pegboard", K.rrect(-2.30, 1.12, 2.30, 2.32, 0.03, 2), 0.02, 0.045, ll.mix("cream", "white", 0.35), r=0.006, rot=(90, 0, 0))]
    items = []
    for i in range(28):
        for j in range(7):
            x, z = -2.20 + i * 0.163, 1.20 + j * 0.17
            items.append((F.rect(x - 0.006, z - 0.006, x + 0.006, z + 0.006, -0.0462), ll.mix("warm_grey", "charcoal", 0.25)))
    p.append(K.clean(F.quads("pegs", items)))
    shade = ll.mix("steel", "cream", 0.45)
    top, low = 2.24, 1.66
    for i in range(7):
        p.append(K.place(F.tool("wrench", 0.42 - i * 0.034, shadow=shade), (-2.14 + i * 0.125, -0.036, top)))
    for i, c in enumerate(("coral", "loop_yellow", "sea", "coral", "leaf", "loop_yellow")):
        p.append(K.place(F.tool("driver", 0.33 - 0.02 * (i % 3), c, shadow=shade), (-1.18 + i * 0.105, -0.036, top)))
    for i in range(3):
        p.append(K.place(F.tool("hammer", 0.38 - 0.03 * i, shadow=shade), (-0.34 + i * 0.24, -0.036, top)))
    for i in range(2):
        p.append(K.place(F.tool("saw", 0.50 - 0.05 * i, shadow=shade), (0.52 + i * 0.28, -0.036, top)))
    p += [K.place(F.tool("square", 0.42, shadow=shade), (1.10, -0.036, top)), K.place(F.tool("ruler", 0.62, shadow=shade), (1.52, -0.036, top)), K.place(F.tool("clamp", 0.36, "loop_yellow", shadow=shade), (1.72, -0.036, top)), K.place(F.tool("clamp", 0.42, "coral", shadow=shade), (2.04, -0.036, top))]
    for i, c in enumerate(("coral", "sea", "loop_yellow", "leaf")):
        p.append(K.place(F.tool("pliers", 0.21, c, shadow=shade), (-2.10 + i * 0.17, -0.036, low)))
    # reels of cable and tape
    for i, c in enumerate(("orange", "sea", "charcoal", "leaf", "coral")):
        o = K.lathe("reel", [(0.075, 0), (0.075, 0.045), (0.030, 0.045), (0.030, 0.0)], color=c, mat="LL_Gloss", sides=12, rot=(90, 0, 0))
        p.append(K.place(o, (0.05 + i * 0.20, -0.05, 1.48)))
    p += [box((0.80, 0.14, 0.16), (1.68, -0.03, 1.40), "steel", "LL_Metal", r=0.004)] + [K.slab("bin", (0.14, 0.10, 0.09), (1.38 + i * 0.15, -0.12, 1.55), c, "LL_Gloss", r=0.01) for i, c in enumerate(("coral", "loop_yellow", "sea", "leaf", "orange"))]
    r.add(p, wall="b")
    # bench
    p = [box((4.62, 0.66, 0.065), (0, 0, 0.815), "timber", r=0.010, bottom=False), box((4.40, 0.56, 0.035), (0, -0.04, 0.20), "steel", "LL_Metal", r=0.004, bottom=False)]
    p += [box((0.07, 0.60, 0.815), (x, -0.02, 0), ll.mix("sea", "charcoal", 0.30), r=0.008) for x in (-2.2, -0.75, 0.75, 2.2)]
    for i, c in enumerate(("coral", "coral", "coral")):
        p += [box((0.62, 0.52, 0.17), (-1.85 + 0.0, -0.06, 0.62 - i * 0.185), K.vary(c, 0.04, rng), "LL_Gloss", r=0.008), ll.tube("pull", [(-2.02, -0.605, 0.73 - i * 0.185), (-1.68, -0.605, 0.73 - i * 0.185)], 0.009, "steel", "LL_Metal", sides=5)]
    for x, c, w in ((-0.38, "loop_yellow", 0.46), (0.32, "sea", 0.40), (1.35, "coral", 0.50)):
        p += [box((w, 0.26, 0.22), (x, -0.16, 0.235), c, "LL_Gloss", r=0.018), ll.tube("handle", [(x - 0.10, -0.29, 0.455), (x - 0.08, -0.29, 0.51), (x + 0.08, -0.29, 0.51), (x + 0.10, -0.29, 0.455)], 0.011, "charcoal", "LL_Gloss", sides=5, caps=False)]
    vx = 1.55
    vice = ll.mix("sea", "navy", 0.35)
    p += [K.slab("vice", (0.20, 0.24, 0.06), (vx, -0.50, 0.88), vice, "LL_Gloss", r=0.012), K.slab("vice", (0.17, 0.10, 0.14), (vx, -0.43, 0.93), vice, "LL_Gloss", r=0.014), K.slab("jaw", (0.17, 0.06, 0.13), (vx, -0.58, 0.94), vice, "LL_Gloss", r=0.012), ll.tube("screw", [(vx, -0.60, 0.97), (vx, -0.76, 0.97)], 0.014, "steel", "LL_Metal", sides=6), ll.tube("bar", [(vx - 0.10, -0.74, 0.97), (vx + 0.10, -0.74, 0.97)], 0.008, "steel", "LL_Metal", sides=5)]
    r.add(p, wall="b")

    # extraction duct: spiral pipe with three drops to flexible hoods
    zd, yd, rd = 2.70, 2.18, 0.155
    silver = ll.mix("steel", "white", 0.40)
    prof = [(rd, 0.0)]
    n = 9
    for k in range(1, n + 1):
        z = 6.5 * k / n
        prof += [(rd, z - 0.035), (rd + 0.015, z - 0.018), (rd, z)]
    r.add(K.lathe("duct", prof, (-3.25, yd, zd), silver, "LL_Metal", sides=12, rot=(0, 90, 0), angle=36))
    r.add(K.lathe("cap", [(rd + 0.02, -0.05), (rd + 0.02, 0.02), (0, 0.03)], (3.24, yd, zd), "steel", "LL_Metal", sides=14, rot=(0, 90, 0)), K.slab("fan", (0.34, 0.50, 0.50), (-3.28, yd, zd - 0.25), ll.mix("sea", "charcoal", 0.25), "LL_Gloss", r=0.03))
    for x in (-1.35, 0.55, 2.35):
        r.add(K.lathe("collar", [(0.105, 0), (0.105, 0.09), (0.085, 0.10)], (x, yd - 0.05, zd - 0.24), silver, "LL_Metal", sides=12))
        path = K.spline([(x, yd - 0.05, zd - 0.24), (x + 0.02, yd - 0.12, zd - 0.42), (x + 0.10, yd - 0.34, zd - 0.56), (x + 0.10, yd - 0.52, zd - 0.70)], 3)
        rad = [0.074 + 0.010 * (k % 2) for k in range(len(path))]
        r.add(ll.tube("hose", path, rad, "orange", "LL_Gloss", sides=8, caps=False))
        r.add(K.lathe("hood", [(0.165, 0), (0.160, 0.02), (0.080, 0.14), (0.078, 0.18)], (x + 0.10, yd - 0.56, zd - 0.88), silver, "LL_Metal", sides=12), K.lathe("mouth", [(0.155, 0.012), (0, 0.012)], (x + 0.10, yd - 0.56, zd - 0.88), "charcoal", sides=12))
        r.parts[-1].data.flip_normals()
    for x in (-2.4, 0.0, 1.6):
        r.add(K.slab("bracket", (0.05, 0.42, 0.04), (x, 2.30, zd - rd - 0.055), "charcoal", r=0.004), ll.tube("strap", [(x, yd + (rd + 0.02) * math.cos(a), zd + (rd + 0.02) * math.sin(a)) for a in (math.radians(d) for d in range(-90, 91, 45))], 0.012, "charcoal", sides=4))

    # roller door, half up
    path = [(-1.05, 0), (-1.05, 2.45), (1.25, 2.45), (1.25, 0)]
    r.doors["r"].append(path)
    s, m = [], ll.mix("steel", "white", 0.25)
    s.append(K.lathe("barrel", [(0.17, 0), (0.17, 2.44), (0, 2.45)], (-1.12, -0.10, 2.58), "steel", "LL_Metal", sides=12, rot=(0, 90, 0)))
    s.append(K.lathe("end", [(0.19, -0.05), (0.19, 0.0), (0, 0.0)][::-1], (1.32, -0.10, 2.58), "charcoal", sides=12, rot=(0, 90, 0)))
    r.add(s, wall="r")
    for x in (-1.05, 1.25):
        r.add(K.slab("guide", (0.09, 0.09, 2.52), (x, -0.045, 0), "loop_yellow", r=0.010, cuts=(0.4,)), wall="r")
    vs, n = [], 11
    for k in range(n * 2 + 1):
        z = 2.45 - 0.95 * k / (n * 2)
        vs += [(-1.02, -0.055 - 0.018 * (k % 2), z), (1.22, -0.055 - 0.018 * (k % 2), z)]
    sh = K.double(ll.mesh("slats", vs, [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(n * 2)], m, "LL_Metal"))
    r.move([sh, K.slab("foot", (2.26, 0.05, 0.075), (0.10, -0.062, 1.44), "loop_yellow", r=0.010)], "shutter", (0.10, -0.06, 2.45), "r")

    # safety corner: helmets, goggles, ear defenders, first aid and extinguisher
    p = [K.plate("board", K.rrect(-1.0, 1.35, 1.0, 2.05, 0.03, 2), 0, 0.02, ll.mix("loop_yellow", "cream", 0.30), r=0.005, rot=(90, 0, 0))]
    for i, c in enumerate(("loop_yellow", "white", "sea", "coral")):
        x = -0.72 + i * 0.36
        p.append(K.lathe("helmet", [(0.150, 0), (0.122, 0.020), (0.118, 0.07), (0.085, 0.125), (0, 0.148)], (x, -0.02, 1.86), c, "LL_Gloss", sides=12, rot=(76, 0, 0)))
        p.append(K.slab("ridge", (0.030, 0.17, 0.02), (x, -0.135, 1.875), K.dim(c, 0.9), "LL_Gloss", r=0.006, rot=(58, 0, 0)))
    for i, x in enumerate((-0.62, -0.10)):
        p += [K.stack("goggles", K.rrect(x - 0.085, -0.035, x + 0.085, 0.035, 0.03, 2), [(0, 0), (0, 0.035), (0.008, 0.045)], ("sea", "coral")[i], "LL_Gloss", (0, -0.02, 1.52), (90, 0, 0)), K.decal("lens", K.rrect(x - 0.070, -0.024, x + 0.070, 0.024, 0.022, 2), (0, -0.0665, 1.52), ll.mix("sky", "white", 0.4), mat="LL_Glass")]
    for x in (0.38, 0.72):
        p += [ll.tube("band", [(x + 0.085 * math.cos(a), -0.05, 1.50 + 0.10 * math.sin(a)) for a in (math.radians(d) for d in range(0, 181, 30))], 0.009, "charcoal", "LL_Gloss", sides=5)] + [K.lathe("cup", [(0.045, 0), (0.045, 0.03), (0.03, 0.045), (0, 0.047)], (x + s * 0.085, -0.03, 1.49), "loop_yellow", "LL_Gloss", sides=10, rot=(90, 0, 0)) for s in (-1, 1)]
    r.add(p, wall="l", u=1.10)
    p = [box((0.36, 0.13, 0.30), (0, 0, 1.45), "leaf", "LL_Gloss", r=0.014), K.decal("cross", [(-0.03, -0.09), (0.03, -0.09), (0.03, -0.03), (0.09, -0.03), (0.09, 0.03), (0.03, 0.03), (0.03, 0.09), (-0.03, 0.09), (-0.03, 0.03), (-0.09, 0.03), (-0.09, -0.03), (-0.03, -0.03)], (0, -0.1315, 1.60), "white")]
    p += [K.lathe("extinguisher", [(0.085, 0), (0.088, 0.02), (0.088, 0.40), (0.05, 0.47), (0.030, 0.48), (0.030, 0.52), (0, 0.525)], (0, -0.12, 0.28), "red", "LL_Gloss", sides=12, colors=["charcoal", "red", "red", "red", "charcoal", "charcoal"]), ll.tube("hose", [(0.02, -0.13, 0.78), (0.12, -0.14, 0.74), (0.12, -0.15, 0.50), (0.10, -0.15, 0.42)], 0.012, "charcoal", sides=5), K.slab("lever", (0.03, 0.13, 0.02), (0, -0.16, 0.80), "charcoal", r=0.005)]
    r.add(p, wall="l", u=-0.35)
    r.door("l", -1.60, 0.95, 2.10, color=ll.mix("sea", "charcoal", 0.25), frame="charcoal", vision="slot")
    # steel rack of parts bins under the safety board
    p, cells = case(1.90, 0.98, 0.36, 5, 3, "steel", K.dim("steel", 0.6), edge=0.022)
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            p.append(S_bin((x0 + x1) / 2, z0, x1 - x0 - 0.03, z1 - z0 - 0.07, ("coral", "loop_yellow", "sea", "leaf", "orange")[(i + k * 2) % 5]))
    r.add(p, wall="l", u=1.10)
    return r.finish()


def S_bin(x, z, w, h, c, d=0.33):
    """An open-fronted parts bin."""
    o = ll.mesh("partsbin", [(x - w / 2, -0.02, z), (x + w / 2, -0.02, z), (x + w / 2, -d, z), (x - w / 2, -d, z), (x - w / 2, -d - 0.025, z + h * 0.45), (x + w / 2, -d - 0.025, z + h * 0.45), (x + w / 2, -d + 0.09, z + h), (x - w / 2, -d + 0.09, z + h), (x + w / 2, -0.02, z + h), (x - w / 2, -0.02, z + h), (x - w / 2 + 0.01, -d - 0.01, z + h * 0.42), (x + w / 2 - 0.01, -d - 0.01, z + h * 0.42), (x + w / 2 - 0.01, -0.04, z + h * 0.42), (x - w / 2 + 0.01, -0.04, z + h * 0.42)],
                [(3, 2, 5, 4), (2, 1, 8, 6, 5), (0, 3, 4, 7, 9), (10, 11, 12, 13)], c, "LL_Gloss")
    ll.paint(o, K.dim(c, 0.45), where=lambda q, n: n.z > 0.9)
    return o
