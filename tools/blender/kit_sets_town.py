"""Room sets from around town: the canteen, the community garden and the void deck. Registered by kit_sets.py."""
import math

import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
from kit_sets import CUT, D, FZ, H, LAMP, PALE, T, W, Room, basin, board, box, chip_scatter, lamp_dome, room_asset, socket, tap
from mathutils import Matrix, Vector


def dish(l, kind, x, z, r):
    """A plate of food seen from above, for menu pictures."""
    l.add(K.circle(r, 14, (x, z)), "white").add(K.circle(r * 0.82, 12, (x, z)), {"laksa": "orange", "rice": ll.mix("mint", "white", 0.4), "noodle": "loop_yellow", "curry": ll.mix("orange", "terracotta", 0.5), "ice": ll.mix("sky", "white", 0.4), "soup": ll.mix("timber", "sun", 0.4)}[kind])
    if kind == "laksa":
        l.line([(x - r * 0.5, z + r * 0.1), (x - r * 0.1, z + r * 0.3), (x + r * 0.4, z + r * 0.05)], r * 0.13, "cream").line([(x - r * 0.4, z - r * 0.2), (x, z), (x + r * 0.45, z - r * 0.25)], r * 0.13, "cream", same=True).add(K.circle(r * 0.18, 7, (x + r * 0.2, z + r * 0.42)), "coral")
    elif kind == "rice":
        l.add(K.circle(r * 0.40, 10, (x - r * 0.15, z + r * 0.05)), "white").add(K.circle(r * 0.20, 8, (x + r * 0.42, z + r * 0.15)), "loop_yellow").add(K.rrect(x - r * 0.1, z - r * 0.58, x + r * 0.5, z - r * 0.32, r * 0.1, 1), "terracotta").add(K.rrect(x + r * 0.1, z + r * 0.35, x + r * 0.45, z + r * 0.5, 0), "leaf", same=True)
    elif kind == "noodle":
        l.line([(x - r * 0.5, z), (x - r * 0.2, z + r * 0.35), (x + r * 0.2, z), (x + r * 0.5, z + r * 0.3)], r * 0.12, "orange").add(K.circle(r * 0.16, 7, (x - r * 0.2, z - r * 0.35)), "coral").add(K.circle(r * 0.16, 7, (x + r * 0.25, z - r * 0.3)), "leaf", same=True)
    elif kind == "curry":
        l.add(K.circle(r * 0.22, 8, (x - r * 0.25, z + r * 0.15)), "loop_yellow").add(K.circle(r * 0.20, 8, (x + r * 0.28, z - r * 0.05)), "bark", same=True).add(A.leaf(r * 0.4, r * 0.2, (x, z + r * 0.2), 0.8), "leaf")
    elif kind == "ice":
        l.add([(x - r * 0.5, z - r * 0.3), (x + r * 0.5, z - r * 0.3), (x, z + r * 0.6)], "white").add([(x - r * 0.24, z + r * 0.12), (x, z + r * 0.12), (x, z + r * 0.6)], "coral").add([(x, z + r * 0.12), (x + r * 0.24, z + r * 0.12), (x, z + r * 0.6)], "leaf_light", same=True)
    else:
        for i, (a, b) in enumerate(((-0.3, 0.2), (0.25, 0.3), (0.0, -0.25))):
            l.add(K.circle(r * 0.2, 8, (x + r * a, z + r * b)), "cream", same=i > 0)


# ---------------------------------------------------------------- 6. canteen

@room_asset("SM_Set_Canteen")
def canteen():
    r = Room("SM_Set_Canteen", inside=ll.mix("cream", "white", 0.35), dado=ll.mix("mint", "white", 0.25), dado_h=1.30, line="loop_green", outside=ll.mix("mint", "cream", 0.45), skirt=ll.mix("teal", "charcoal", 0.35))
    rng = r.rng
    a, b = ll.mix("cream", "white", 0.1), ll.mix("terracotta", "cream", 0.42)
    r.tiles(0.5, 0.5, lambda i, j, g: K.vary(a if (i + j) % 2 else b, 0.035, g))

    # stall counter: a tiled front in two greens, a steel top, food behind glass
    x0, x1, yf, yb = -2.35, 2.35, 1.30, 1.78
    w, mid = x1 - x0, (x0 + x1) / 2
    r.add(K.slab("carcass", (w, yb - yf - 0.012, 0.88), (mid, (yf + yb) / 2 + 0.006, 0.0), ll.mix("teal", "charcoal", 0.3), r=0))
    cols, rows, items = 26, 5, []
    tw, th = w / cols, 0.76 / rows
    greens = (ll.mix("loop_green", "teal", 0.4), ll.mix("mint", "white", 0.2), "loop_cream", ll.mix("teal", "mint", 0.4))
    for i in range(cols):
        for j in range(rows):
            c = greens[0] if (i + j) % 4 == 0 or (i - j) % 4 == 0 else greens[1] if (i + j) % 2 else greens[2]
            g = 0.004
            items.append((F.rect(x0 + i * tw + g, 0.10 + j * th + g, x0 + (i + 1) * tw - g, 0.10 + (j + 1) * th - g, yf - 0.002), K.vary(c, 0.05, rng)))
    r.add(K.clean(F.quads("tiles", items, "LL_Gloss")), K.decal("grout", K.rrect(x0, 0.0, x1, 0.88, 0), (0, yf, 0), ll.mix("concrete", "white", 0.4)))
    r.add(K.slab("top", (w + 0.10, yb - yf + 0.16, 0.045), (mid, (yf + yb) / 2 - 0.03, 0.88), "steel", "LL_Metal", r=0.010), K.slab("kick", (w, 0.03, 0.09), (mid, yf - 0.006, 0), "charcoal", r=0))
    # trays of food and a glass guard
    foods = (("leaf", "leaf_light"), ("orange", "terracotta"), ("loop_yellow", "orange"), ("bark", "terracotta"), ("cream", "white"), ("coral", "red"), ("leaf_dark", "leaf"))
    for k, (c, d) in enumerate(foods):
        cx = -1.95 + k * 0.42
        r.add(K.stack("tray", K.rrect(-0.19, -0.14, 0.19, 0.14, 0.02, 1), [(0.0, 0.0), (0.0, 0.05), (0.012, 0.052), (0.020, 0.030)], "steel", "LL_Metal", (cx, 1.56, 0.925)))
        vs = [(cx - 0.17 + 0.34 * i / 4, 1.44 + 0.24 * j / 3, 0.955 + 0.050 * math.sin(math.pi * i / 4) * math.sin(math.pi * j / 3) ** 0.5 + rng.uniform(0, 0.014)) for i in range(5) for j in range(4)]
        o = ll.mesh("food", vs, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(4) for j in range(3)], c)
        ll.paint(o, d, where=lambda q, n: math.sin(q.x * 60) * math.sin(q.y * 70) > 0.1)
        r.add(o)
    gx0, gx1 = -2.20, 0.80
    r.add(K.double(ll.mesh("guard", [(gx0, 1.34, 0.93), (gx1, 1.34, 0.93), (gx1, 1.42, 1.32), (gx0, 1.42, 1.32), (gx1, 1.70, 1.36), (gx0, 1.70, 1.36)], [(0, 1, 2, 3), (3, 2, 4, 5)], F.GLASS, "LL_GlassClear")))
    for x in (gx0, (gx0 + gx1) / 2, gx1):
        r.add(ll.tube("stay", [(x, 1.34, 0.925), (x, 1.42, 1.325), (x, 1.70, 1.365)], 0.010, "steel", "LL_Metal", sides=5))
    r.add(ll.tube("stay", [(gx0, 1.42, 1.325), (gx1, 1.42, 1.325)], 0.009, "steel", "LL_Metal", sides=5))
    # tray pile, chopsticks, sauces, a stack of bowls
    for k in range(7):
        r.add(K.slab("trays", (0.44, 0.32, 0.018), (2.05 + rng.uniform(-0.006, 0.006), 1.52, 0.925 + k * 0.021), ("coral", "loop_yellow")[k > 3], "LL_Gloss", r=0.006))
    r.add(K.lathe("caddy", [(0.055, 0), (0.060, 0.12), (0.053, 0.12), (0.050, 0.03), (0, 0.03)], (1.66, 1.46, 0.925), "loop_yellow", "LL_Gloss", sides=10))
    for k in range(9):
        t = k * 2.4
        r.add(ll.tube("chopstick", [(1.66 + 0.02 * math.cos(t), 1.46 + 0.02 * math.sin(t), 0.96), (1.66 + 0.045 * math.cos(t), 1.46 + 0.045 * math.sin(t), 1.15)], 0.004, ("timber", "coral")[k % 2], sides=3))
    for k, c in enumerate(("red", "bark_dark", "leaf_light")):
        r.add(F.bottle((1.18 + k * 0.11, 1.45, 0.925), 0.030, 0.16, c, "white", sides=8))
    for k in range(5):
        r.add(K.lathe("bowl", [(0.045, 0), (0.095, 0.050), (0.100, 0.065), (0, 0.055)], (1.30, 1.66, 0.925 + k * 0.022), "white", "LL_Gloss", sides=10, colors=["white", "teal", "white"]))

    # posts, a wide blank signboard and hanging lamps
    for x in (x0 + 0.05, x1 - 0.05):
        r.add(K.slab("post", (0.10, 0.10, 2.86), (x, yf + 0.10, 0), "loop_green", r=0.015, cuts=(0.33,)))
    r.add(K.slab("sign", (w + 0.26, 0.16, 0.60), (mid, yf + 0.06, 2.28), "loop_green", "LL_Gloss", r=0.03, seg=2))
    r.add(K.decal("signface", K.rrect(x0 + 0.08, 2.36, x1 - 0.08, 2.80, 0.06, 3), (0, yf - 0.0225, 0), "loop_cream"), K.ribbon("signline", K.rrect(x0 + 0.03, 2.325, x1 - 0.03, 2.835, 0.08, 3), 0.022, (0, yf - 0.0215, 0), LAMP, closed=True, mat="LL_Emit"))
    bowl = A.Layers()
    bowl.add([(x, z) for x, z in [(-0.17 + 0.34 * k / 8, -0.10 * math.sin(math.pi * k / 8)) for k in range(9)]], "coral").add(K.rrect(-0.19, -0.005, 0.19, 0.020, 0.012, 1), "terracotta").line([(-0.06, 0.05), (-0.03, 0.09), (-0.06, 0.13), (-0.03, 0.165)], 0.014, "teal").line([(0.06, 0.05), (0.09, 0.09), (0.06, 0.13), (0.09, 0.165)], 0.014, "teal", same=True)
    r.add(K.place(bowl.join("bowlsign"), (x0 + 0.42, yf - 0.024, 2.555)))
    for i, x in enumerate((-1.75, -0.60, 0.60, 1.75)):
        r.add(lamp_dome((x, yf - 0.02, 1.90), 0.15, ("coral", "loop_yellow")[i % 2], cord=(x, yf - 0.02, 2.29)))
    # the kitchen wall behind: menu boards with pictures, no words; shelves, hood and a wok
    q = [K.decal("splash", K.rrect(-2.35, 0.9, 2.35, 2.95, 0), (0, -0.002, 0), ll.mix("steel", "white", 0.45))]
    q.append(box((4.62, 0.40, 0.88), (0, 0, 0), ll.mix("steel", "white", 0.15), "LL_Metal", r=0.008))
    kinds = ("laksa", "rice", "curry", "noodle", "soup", "ice")
    for k in range(3):
        cx = -1.42 + k * 1.42
        q.append(K.plate("menu", K.rrect(-0.64, -0.30, 0.64, 0.30, 0.03, 2), 0.01, 0.05, "charcoal", r=0.008, rot=(90, 0, 0), at=(cx, 0, 1.90)))
        l = A.Layers()
        for j in range(2):
            dish(l, kinds[k * 2 + j], -0.36 + j * 0.62, 0.06, 0.15)
            l.add(K.rrect(-0.52 + j * 0.62, -0.18, -0.20 + j * 0.62, -0.15, 0), ll.mix("cream", "charcoal", 0.25)).add(K.rrect(-0.46 + j * 0.62, -0.235, -0.26 + j * 0.62, -0.21, 0), "loop_yellow", same=True)
        q.append(K.place(l.join("dishes"), (cx, -0.051, 1.90)))
    q.append(box((1.50, 0.42, 0.26), (-1.45, 0, 1.30), "steel", "LL_Metal", r=0.012, taper=(0.8, 0.7)))
    q += [K.lathe("wok", [(0.03, 0), (0.12, 0.03), (0.19, 0.10), (0.20, 0.11), (0.18, 0.10), (0, 0.035)], (-1.45, -0.22, 0.895), "charcoal", "LL_Metal", sides=14), ll.tube("handle", [(-1.27, -0.24, 0.99), (-1.10, -0.28, 1.05)], 0.012, "timber", sides=6)]
    q += [K.lathe("pot", [(0.14, 0), (0.15, 0.02), (0.15, 0.24), (0.158, 0.25), (0.13, 0.275), (0.02, 0.29), (0.02, 0.31), (0, 0.312)], (-0.55 + k * 0.38, -0.2, 0.88), "steel", "LL_Metal", sides=12) for k in range(2)]
    q.append(box((1.50, 0.24, 0.025), (1.35, 0, 1.30), "steel", "LL_Metal", r=0.004, bottom=False))
    for k in range(4):
        q.append(K.lathe("bowls", [(0.05, 0), (0.09, 0.05), (0.09, 0.14 + 0.04 * (k % 2)), (0, 0.13)], (0.80 + k * 0.32, -0.12, 1.325), ("white", "coral", "white", "teal")[k], "LL_Gloss", sides=10))
    r.add(q, wall="b")

    # tray return on the left, in two clearly separate halves; handwash basins on the right
    q = []
    for i, (c, x) in enumerate((("leaf", -0.36), ("sea", 0.36))):
        q += [box((0.68, 0.46, 1.62), (x, 0, 0.06), K.dim(ll.mix(c, "steel", 0.35), 0.8), r=0.014), box((0.70, 0.48, 0.14), (x, 0, 1.68), c, "LL_Gloss", r=0.02)]
        for z in (0.42, 0.86, 1.28):
            q.append(K.decal("slot", K.rrect(x - 0.29, z - 0.30, x + 0.29, z + 0.06, 0.02, 1), (0, -0.4615, 0), "charcoal"))
            q.append(K.slab("tray", (0.50, 0.10, 0.018), (x, -0.44, z - 0.29), ("loop_yellow", "coral")[i], "LL_Gloss", r=0.004))
            q.append(K.lathe("bowl", [(0.04, 0), (0.075, 0.05), (0, 0.04)], (x - 0.12, -0.43, z - 0.27), "white", "LL_Gloss", sides=9))
        q.append(K.decal("arrow", [(x - 0.10, 1.70), (x + 0.10, 1.70), (x, 1.79)][::-1], (0, -0.4815, 0), "loop_cream"))
    r.add(q, wall="l", u=0.55)
    r.door("l", -1.42, 1.15, 2.20, frame="loop_green", leaf=False, arch=True)
    r.add(K.place(A.clock(0.17, "loop_green", (12, 10)), (0, 0, 2.45)), wall="l", u=0.55)
    q = [box((1.90, 0.40, 0.16), (0, 0, 0.72), "white", "LL_Gloss", r=0.035, bottom=False), K.decal("trough", K.rrect(-0.90, -0.17, 0.90, 0.15, 0.06, 2), (0, -0.20, 0.8815), ll.mix("steel", "white", 0.35), (0, 0, 0))]
    q += [box((0.10, 0.22, 0.72), (x, 0, 0), ll.mix("concrete", "white", 0.4), r=0.01) for x in (-0.7, 0.7)]
    for x in (-0.62, 0.0, 0.62):
        q += tap((x, -0.05, 0.88), 0.20, 0.13)
        q.append(K.plate("mirror", K.rrect(-0.24, -0.32, 0.24, 0.32, 0.10, 3), 0.0, 0.014, "loop_green", r=0.003, rot=(90, 0, 0), at=(x, 0, 1.68)))
        q.append(K.decal("glass", K.rrect(-0.215, -0.295, 0.215, 0.295, 0.085, 3), (x, -0.0152, 1.68), ll.mix("sky", "white", 0.6), mat="LL_Metal"))
        q.append(box((0.08, 0.07, 0.15), (x + 0.31, 0, 1.14), "loop_yellow", "LL_Gloss", r=0.014))
    r.add(q, wall="r", u=0.65)
    r.window("r", -1.40, 1.45, 1.05, 1.00, cols=2, frame="white")
    r.add(A.pot_plant((-3.12, 2.12, 0), 1.15, "terracotta", "broad", 4), A.pot_plant((3.10, 2.10, 0), 1.0, "teal", "strap", 5))
    return r.finish()


# ---------------------------------------------------------------- 13. community garden

@room_asset("SM_Set_Garden", views=[(0, 0.42, 1.18), (-30, 0.55, 1.15), (24, 0, 1.8, (0.0, 0.4, 0.95), 1.6)])
def garden():
    r = Room("SM_Set_Garden", walls="", accent="leaf_light", plinth=ll.mix("concrete", "cream", 0.45))
    rng = r.rng
    soil, wood = ll.mix("bark_dark", "bark", 0.35), ll.mix("timber", "warm_grey", 0.25)
    # turf with a soft edge, stepping stones and a low timber deck you walk on
    turf = K.stack("turf", K.rrect(-3.52, -2.66, 3.52, 2.78, 0.26, 5), [(0.0, -0.02), (0.0, 0.004), (0.03, 0.018)], ll.mix("leaf", "sage", 0.35), angle=60)
    K.slice_at(turf, "x", (-2.4, -1.2, 0.0, 1.2, 2.4))
    K.slice_at(turf, "y", (-1.6, -0.5, 0.6, 1.7))
    K.mottle(turf, 0.10, 1.4, 3, 0.05)
    r.add(turf)
    dx0, dx1, dy0, dy1 = -2.35, 2.35, -2.52, 0.86
    n = 24
    for i in range(n):
        bw = (dy1 - dy0) / n
        c = K.vary(ll.mix(wood, "bark", rng.uniform(0, 0.12)), 0.05, rng)
        o = K.slab("plank", (dx1 - dx0, bw - 0.008, 0.030), (0, dy0 + bw * (i + 0.5), 0.020), c, r=0)
        r.add(S.drop(o, lambda q, m: m.z < -0.9))
    r.add(K.slab("edge", (dx1 - dx0 + 0.06, 0.04, 0.045), (0, dy0 - 0.018, 0.0), K.dim(wood, 0.72), r=0.006), K.slab("edge", (0.04, dy1 - dy0 + 0.04, 0.045), (dx0 - 0.02, (dy0 + dy1) / 2, 0.0), K.dim(wood, 0.72), r=0.006), K.slab("edge", (0.04, dy1 - dy0 + 0.04, 0.045), (dx1 + 0.02, (dy0 + dy1) / 2, 0.0), K.dim(wood, 0.72), r=0.006))
    # raised beds
    def bed(x0, y0, x1, y1, h=0.42):
        cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
        for k in range(2):
            z, hh = k * h / 2, h / 2 - 0.006
            c = K.vary(wood, 0.06, rng)
            r.add(K.slab("side", (w, 0.045, hh), (cx, y0 + 0.022, z), c, r=0.006), K.slab("side", (w, 0.045, hh), (cx, y1 - 0.022, z), c, r=0), K.slab("side", (0.045, d - 0.09, hh), (x0 + 0.022, cy, z), K.vary(c, 0.05, rng), r=0.006), K.slab("side", (0.045, d - 0.09, hh), (x1 - 0.022, cy, z), K.vary(c, 0.05, rng), r=0.006))
        for x in (x0 + 0.05, x1 - 0.05):
            for y in (y0 + 0.05, y1 - 0.05):
                r.add(K.slab("post", (0.075, 0.075, h + 0.02), (x, y, 0), K.dim(wood, 0.82), r=0.008))
        n, m = max(3, int(w / 0.28)), 3
        vs = [(x0 + 0.05 + (w - 0.1) * i / n, y0 + 0.05 + (d - 0.1) * j / m, h - 0.055 + rng.uniform(-0.012, 0.022)) for i in range(n + 1) for j in range(m + 1)]
        r.add(ll.mesh("soil", vs, [(i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(n) for j in range(m)], soil, smooth=True))
        return h - 0.05

    z = bed(-3.30, 1.52, -0.98, 2.38)
    # kangkong, lettuce and brinjal
    for i in range(7):
        r.add(F.tuft((-3.12 + i * 0.33, 1.72, z), 9, 0.24, 0.10, ("leaf", ll.mix("leaf_light", "leaf_yellow", 0.3)), i + 1, (25, 70), (20, 60), 0.03, wide_at=0.55, sway=0.35))
    for i in range(4):
        x, y = -3.0 + i * 0.58, 2.10
        r.add(ll.tube("stake", [(x + 0.03, y + 0.03, z - 0.05), (x + 0.03, y + 0.03, z + 0.86)], 0.010, "timber", sides=4), ll.tube("stem", [(x, y, z - 0.02), (x + 0.02, y, z + 0.40), (x, y + 0.01, z + 0.70)], 0.010, "leaf_dark", sides=4))
        r.add(F.climbers([[(x, y, z + 0.18), (x + 0.02, y, z + 0.45), (x, y, z + 0.76)]], 20, 0.17, ("leaf_dark", "leaf"), i + 20, 0.13, (0, -1, 0.25)))
        for k in range(3):
            q = (x + rng.uniform(-0.10, 0.10), y - 0.10 - 0.02 * k, z + 0.26 + 0.15 * k)
            r.add(F.fruit(q, 0.036 if i % 2 else 0.030, ("red", "orange")[k == 2] if i % 2 else "plum", scale=(1, 1, 1) if i % 2 else (0.9, 0.9, 2.1)))
    z = bed(1.02, 1.52, 3.30, 2.38)
    for i in range(6):
        r.add(F.tuft((1.22 + i * 0.37, 1.74, z), 14, 0.20, 0.13, (ll.mix("leaf", "leaf_light", 0.4), ll.mix("leaf_light", "leaf_yellow", 0.5)) if i % 2 else ("plum", ll.mix("coral", "plum", 0.5)), i + 40, (10, 75), (30, 70), 0.02, wide_at=0.7, sway=0.2))
    for i in range(3):
        r.add(F.tuft((1.45 + i * 0.72, 2.12, z), 13, 0.66, 0.045, ("leaf", ll.mix("leaf_light", "cream", 0.15)), i + 60, (62, 86), (25, 70), 0.03, segs=3, wide_at=0.35, sway=0.7))
    # trellis along the back with climbing beans and blue pea flowers
    y = 2.52
    for x in (-3.2, -1.6, 0.0, 1.6, 3.2):
        r.add(K.slab("tpost", (0.08, 0.08, 2.35), (x, y, 0), K.dim(wood, 0.85), r=0.012, cuts=(0.3, 0.7)))
    for zz in (0.55, 2.24):
        r.add(K.slab("rail", (6.6, 0.05, 0.07), (0, y, zz), K.dim(wood, 0.92), r=0.010))
    for k in range(1, 24):
        x = -3.2 + 6.4 * k / 24
        if k % 6:
            r.add(K.double(K.ribbon("lath", [(x, 0.60), (x, 2.26)], 0.022, (0, y - 0.012, 0), K.vary(wood, 0.06, rng))))
    for k in range(1, 6):
        r.add(K.double(K.ribbon("lath", [(-3.2, 0.60 + k * 0.275), (3.2, 0.60 + k * 0.275)], 0.022, (0, y - 0.020, 0), K.vary(wood, 0.06, rng))))
    vines = []
    for x in (-2.9, -2.45, -1.9, -1.2, 1.1, 1.75, 2.3, 2.95):
        vines.append([(x + 0.16 * math.sin(k * 1.3 + x), y - 0.03, 0.15 + 0.32 * k) for k in range(7 if abs(x) > 1.5 else 6)])
    arch = [[(-3.1 + 0.4 * k, y - 0.02, 2.20 + 0.10 * math.sin(k * 1.7)) for k in range(6)], [(1.1 + 0.4 * k, y - 0.02, 2.20 + 0.10 * math.sin(k * 1.3)) for k in range(6)]]
    r.add(F.climbers(vines + arch, 300, 0.165, ("leaf_dark", ll.mix("leaf", "leaf_light", 0.5)), 5, 0.15))
    for i in range(26):
        path = rng.choice(vines + arch)
        k = rng.randrange(len(path) - 1)
        p = Vector(path[k]).lerp(Vector(path[k + 1]), rng.random())
        r.add(K.decal("flower", A.star(0.052, 5, 0.6, turn=i), (p.x + rng.uniform(-0.12, 0.12), p.y - 0.085, p.z + rng.uniform(-0.1, 0.1)), ("sea", "lilac", "magenta")[i % 3] if i % 3 else ll.mix("navy", "lilac", 0.5)))
    # hooks with tools in the clear middle of the trellis, and a shelf of seedlings
    r.add(box((1.36, 0.24, 0.035), (0, y - 0.03, 1.02), wood, r=0.006, back=False))
    for i in range(6):
        x = -0.55 + i * 0.22
        r.add(K.lathe("pot", [(0.042, 0), (0.056, 0.085), (0.062, 0.088), (0.062, 0.105), (0, 0.095)], (x, y - 0.15, 1.055), K.vary("terracotta", 0.08, rng), sides=8, colors=["terracotta", "terracotta", "terracotta", soil]), F.tuft((x, y - 0.15, 1.15), 6, 0.11, 0.05, ("leaf", "leaf_light"), 80 + i, (40, 80), (20, 60), 0.01, sway=0.2))
    for i, (kind, c) in enumerate((("fork", "coral"), ("trowel", "teal"), ("rake", "loop_yellow"))):
        x = -0.42 + i * 0.42
        g = [ll.tube("grip", [(0, 0, 0.0), (0, 0, -0.14)], 0.017, c, "LL_Gloss", sides=7), ll.tube("shank", [(0, 0, -0.13), (0, 0, -0.22)], 0.007, "steel", "LL_Metal", sides=5)]
        if kind == "trowel":
            g.append(K.plate("blade", A.leaf(0.18, 0.085, (0, -0.39)), -0.003, 0.003, "steel", "LL_Metal", r=0, rot=(90, 0, 0)))
        else:
            g += [K.slab("bar", (0.10, 0.012, 0.014), (0, 0, -0.225), "steel", "LL_Metal", r=0)] + [ll.tube("tine", [(d, 0, -0.22), (d, -0.03 if kind == "rake" else 0, -0.33)], 0.005, "steel", "LL_Metal", sides=4) for d in (-0.042, 0, 0.042)]
        g.append(ll.tube("peg", [(0, 0.03, 0.02), (0, -0.03, 0.03)], 0.008, "timber", sides=5))
        r.add(K.place(ll.join("handtool", g), (x, y - 0.06, 1.86)))
    # watering can, compost bin and stepping stones at the sides
    can = [K.lathe("can", [(0.12, 0), (0.125, 0.01), (0.115, 0.21), (0.105, 0.225), (0.06, 0.23), (0, 0.20)], color="loop_green", mat="LL_Gloss", sides=14), ll.tube("spout", [(0.10, 0, 0.06), (0.22, 0, 0.17), (0.30, 0, 0.27)], [0.024, 0.017, 0.014], "loop_green", "LL_Gloss", sides=7), K.lathe("rose", [(0.012, 0), (0.042, 0.03), (0, 0.036)], (0.30, 0, 0.265), "loop_yellow", "LL_Gloss", sides=10, rot=(0, 45, 0)), ll.tube("hoop", [(-0.09, 0, 0.21), (-0.16, 0, 0.30), (-0.02, 0, 0.36), (0.075, 0, 0.23)], 0.011, "loop_green", "LL_Gloss", sides=6)]
    r.add(K.place(ll.join("watering_can", can), (-0.42, 1.30, 0.018), (0, 0, 25)))
    r.add(K.lathe("compost", [(0.30, 0), (0.29, 0.05), (0.24, 0.62), (0.25, 0.64), (0.25, 0.70), (0.12, 0.78), (0, 0.79)], (0.25, 1.98, 0.018), ll.mix("leaf_dark", "charcoal", 0.35), "LL_Gloss", sides=14))
    for k, (x, y0, s) in enumerate(((-2.88, 1.10, 0.23), (-2.92, 0.50, 0.25), (-2.85, -0.12, 0.22), (-2.95, -0.75, 0.24), (2.90, 0.95, 0.24), (2.86, 0.30, 0.22), (2.95, -0.38, 0.25))):
        r.add(K.plate("stone", K.offset_loop([(s * (1 + 0.12 * math.sin(3 * t + k)) * math.cos(t), s * 0.82 * (1 + 0.10 * math.cos(2 * t + k)) * math.sin(t)) for t in (j * math.tau / 9 for j in range(9))], 0), 0, 0.030, K.vary("warm_grey", 0.06, rng), r=0.008, at=(x, y0, 0.014)))
    for i in range(9):
        x, y0 = (rng.uniform(-3.35, -2.55), rng.uniform(-2.3, 1.2)) if i % 2 else (rng.uniform(2.55, 3.35), rng.uniform(-2.3, 1.2))
        r.add(F.tuft((x, y0, 0.012), 8, 0.17, 0.020, ("leaf", "leaf_light"), 100 + i, (45, 80), (20, 60), 0.03, sway=0.5))
    for x, y0, c, s in ((-2.92, -1.75, "terracotta", 0.78), (2.92, -1.45, "teal", 0.70)):
        r.add(A.pot_plant((x, y0, 0.016), s, c, "fern", 3))
    for i in range(5):
        r.add(F.fruit((2.98 + 0.13 * math.cos(i * 1.3), -0.95 + 0.13 * math.sin(i * 1.3), 0.075), 0.055, ("orange", "loop_yellow")[i % 2]))
    r.add(K.lathe("basket", [(0.14, 0), (0.20, 0.13), (0.21, 0.14), (0.19, 0.13), (0.13, 0.02), (0, 0.02)], (2.98, -0.95, 0.018), "timber", sides=12))
    return r.finish(low=0.96, high=1.02)


# ---------------------------------------------------------------- 14. void deck

def letterboxes(cols=9, rows=6, w=0.235, h=0.185, d=0.32):
    """The bank of steel letterboxes at the foot of every HDB block, back at y = 0."""
    W2, H2 = cols * w, rows * h
    p = [box((W2 + 0.10, d, H2 + 0.10), (0, 0, 0.42), ll.mix("steel", "teal", 0.45), r=0.012), box((W2 - 0.10, d - 0.08, 0.42), (0, 0, 0), ll.mix("concrete", "warm_grey", 0.4), r=0.008), box((W2 + 0.26, d + 0.16, 0.045), (0, 0, 0.42 + H2 + 0.10), "loop_green", r=0.012)]
    items, slots = [], []
    for i in range(cols):
        for j in range(rows):
            x, z = -W2 / 2 + i * w, 0.47 + j * h
            c = ll.mix("steel", "white", 0.55) if (i, j) != (3, 2) else "coral"
            y = -d - 0.004
            items.append((F.rect(x + 0.007, z + 0.007, x + w - 0.007, z + h - 0.007, y), K.vary(c, 0.03)))
            slots.append((F.rect(x + 0.035, z + h * 0.66, x + w - 0.035, z + h * 0.76, y - 0.002), "charcoal"))
            slots.append((F.rect(x + w * 0.44, z + h * 0.26, x + w * 0.56, z + h * 0.42, y - 0.002), "steel"))
    p += [K.clean(F.quads("boxes", items, "LL_Gloss")), K.clean(F.quads("slots", slots))]
    # a letter waiting in one of them
    x, z = -W2 / 2 + 6 * w, 0.47 + 3 * h
    p.append(K.place(K.slab("letter", (0.15, 0.10, 0.004), (0, 0, 0), "cream", r=0), (x + w / 2, -d - 0.02, z + h * 0.70), (-16, 0, 6)))
    return ll.join("letterboxes", p)


@room_asset("SM_Set_VoidDeck")
def void_deck():
    r = Room("SM_Set_VoidDeck", inside=ll.mix("cream", "white", 0.25), outside=ll.mix("coral", "cream", 0.62), walls="bl", skirt=ll.mix("terracotta", "charcoal", 0.25))
    rng = r.rng
    base = ll.mix("concrete", "warm_grey", 0.25)
    r.tiles(1.75, 1.6667, lambda i, j, g: K.vary(base, 0.03, g), joint=ll.mix("charcoal", "warm_grey", 0.45), joint_w=0.014)
    # a band of coloured tiles leads from the lift lobby past the letterboxes
    items = []
    for i in range(20):
        for j in range(2):
            x, y = -3.5 + i * 0.35, -1.92 + j * 0.35
            c = ("terracotta", ll.mix("cream", "white", 0.3), "sage", ll.mix("cream", "white", 0.3))[(i + 2 * j) % 4]
            q = 0.006
            items.append((((x + q, y + q, 0.003), (x + 0.35 - q, y + q, 0.003), (x + 0.35 - q, y + 0.35 - q, 0.003), (x + q, y + 0.35 - q, 0.003)), K.vary(ll.mix(c, base, 0.25), 0.04, rng)))
    r.add(F.quads("band", items))

    # mural: a morning in the neighbourhood, one road running through every age
    m = A.Layers(0.0010)
    x0, x1, z0, z1 = -3.05, 3.20, 0.30, 2.72
    m.add(K.rrect(x0, z0, x1, z1, 0.10, 3), ll.mix("sky", "white", 0.25))
    m.add([(x0, z0 + 0.7), (x1, z0 + 0.7)] + [(x1 - (x1 - x0) * k / 16, z0 + 1.30 + 0.15 * math.sin(k * 0.9)) for k in range(17)], ll.mix("sky", "sea", 0.35))
    m.add(K.circle(0.34, 22, (2.30, 2.18)), "loop_yellow")
    m.line([(2.30 + 0.47 * math.cos(t), 2.18 + 0.47 * math.sin(t)) for t in (math.pi * 2 * k / 24 for k in range(24))], 0.045, ll.mix("sun", "white", 0.3), closed=True)
    blocks = ((-2.70, 0.62, 1.32, "coral", 4), (-1.98, 0.50, 1.02, "cream", 3), (-1.38, 0.74, 1.50, ll.mix("mint", "white", 0.15), 5), (0.62, 0.60, 1.18, ll.mix("sun", "cream", 0.3), 4), (1.30, 0.52, 0.92, "terracotta", 3))
    for i, (x, w, h, c, nx) in enumerate(blocks):
        m.add(K.rrect(x, z0 + 0.55, x + w, z0 + 0.55 + h, 0), c, same=i > 0)
    for i, (x, w, h, c, nx) in enumerate(blocks):
        ny = int(h / 0.18)
        for a in range(nx):
            for b in range(ny):
                cx, cz = x + w * (a + 0.5) / nx, z0 + 0.60 + h * (b + 0.45) / ny
                m.add(K.rrect(cx - w / nx * 0.28, cz - 0.045, cx + w / nx * 0.28, cz + 0.045, 0), ll.mix("glass", c, 0.45), same=i + a + b > 0)
    hill = lambda amp, ph, lift: [(x0 + 0.01, z0 + 0.02), (x1 - 0.01, z0 + 0.02)] + [(x1 - 0.01 - (x1 - x0 - 0.02) * k / 18, z0 + lift + amp * math.sin(k * 0.55 + ph)) for k in range(19)]
    m.add(hill(0.14, 0.4, 0.66), "sage").add(hill(0.12, 2.2, 0.46), ll.mix("leaf", "sage", 0.45))
    for i, (x, z, s) in enumerate(((-0.30, 0.98, 0.40), (0.16, 0.92, 0.30), (2.18, 0.90, 0.42), (2.72, 0.94, 0.32), (-2.90, 0.90, 0.26))):
        m.add(K.rrect(x - 0.022, z - 0.22, x + 0.022, z + 0.02, 0), "bark", same=i > 0)
    for i, (x, z, s) in enumerate(((-0.30, 0.98, 0.40), (0.16, 0.92, 0.30), (2.18, 0.90, 0.42), (2.72, 0.94, 0.32), (-2.90, 0.90, 0.24))):
        m.add([(x + s * math.cos(t) * (1 + 0.08 * math.sin(5 * t)), z + 0.10 + s * 0.42 * math.sin(t) * (1 + 0.10 * math.cos(4 * t))) for t in (k * math.tau / 16 for k in range(16))], ("leaf_dark", "leaf")[i % 2], same=i > 0)
    road = [(x0 + 0.02 + (x1 - x0 - 0.04) * k / 24, z0 + 0.34 + 0.075 * math.sin(k * 0.62)) for k in range(25)]
    m.line(road, 0.20, ll.mix("charcoal", "plum", 0.25)).line(road, 0.018, "loop_yellow")
    # the green bus, and people of every age beside the road
    bx, bz = 0.75, z0 + 0.42
    m.add(K.rrect(bx - 0.36, bz, bx + 0.36, bz + 0.42, 0.07, 3), "loop_cream").add(K.rrect(bx - 0.36, bz, bx + 0.36, bz + 0.20, (0.05, 0.05, 0, 0), 2), "loop_green").add(K.rrect(bx - 0.36, bz + 0.195, bx + 0.36, bz + 0.225, 0), "loop_yellow", same=True)
    for i in range(4):
        for j in range(2):
            m.add(K.rrect(bx - 0.31 + i * 0.16, bz + 0.09 + j * 0.17, bx - 0.19 + i * 0.16, bz + 0.17 + j * 0.17, 0.012, 1), "sky", same=i + j > 0)
    m.add(K.circle(0.062, 12, (bx - 0.20, bz)), "charcoal").add(K.circle(0.062, 12, (bx + 0.20, bz)), "charcoal", same=True)
    people = ((-2.55, 0.20, "loop_yellow", 0), (-2.05, 0.28, "white", 2), (-1.55, 0.35, "sea", 1), (-1.02, 0.40, "coral", 3), (-0.52, 0.40, "navy", 4), (1.55, 0.39, "plum", 2), (2.02, 0.36, "teal", 0))
    for i, (x, h, c, s) in enumerate(people):
        zz = z0 + 0.13 + 0.03 * math.sin(i * 2.0)
        m.add(K.round_poly([(x - h * 0.24, zz), (x + h * 0.24, zz), (x + h * 0.15, zz + h * 0.72), (x - h * 0.15, zz + h * 0.72)], h * 0.09, 1), c, same=i > 0)
    for i, (x, h, c, s) in enumerate(people):
        zz = z0 + 0.13 + 0.03 * math.sin(i * 2.0)
        m.add(K.circle(h * 0.17, 10, (x, zz + h * 0.88)), A.SKINS[s], same=i > 0)
    for i, (x, h, c, s) in enumerate(people):
        zz = z0 + 0.13 + 0.03 * math.sin(i * 2.0)
        m.add([(x + h * 0.185 * math.cos(t), zz + h * 0.90 + h * 0.185 * math.sin(t)) for t in (math.radians(d) for d in (0, 45, 90, 135, 180))], ("charcoal", "bark_dark", "teal", "charcoal", "steel", "charcoal", "white")[i], same=i > 0)
    r.add(m.join("mural"), wall="b")
    r.add(K.ribbon("mural_edge", K.rrect(x0 - 0.02, z0 - 0.02, x1 + 0.02, z1 + 0.02, 0.12, 3), 0.045, (0, -0.0400, 0), "loop_cream", closed=True), wall="b")

    # letterboxes and a town notice board on the left
    r.add(K.place(letterboxes(), (0, 0, 0)), wall="l", u=0.10)
    r.add(K.place(A.pinboard(1.30, 0.86, 8, 12, frame="loop_green", cork=ll.mix("sage", "cream", 0.4)), (0, 0, 2.38)), wall="l", u=0.10)
    r.add(box((0.30, 0.10, 0.46), (0, 0, 1.02), "red", "LL_Gloss", r=0.014), K.decal("hose", K.circle(0.095, 16, (0, 1.25)), (0, -0.1015, 0), "white"), K.decal("hose", K.circle(0.062, 14, (0, 1.25)), (0, -0.1025, 0), "red"), wall="l", u=-1.75)
    # the two columns, with a painted band and a beam between them: the block overhead
    cx, cw = 3.12, 0.52
    for y in (-1.86, 1.80):
        o = K.plate("column", K.rrect(-cw / 2, -cw / 2, cw / 2, cw / 2, 0.07, 2), 0, 2.72, ll.mix("cream", "white", 0.25), r=0.0, at=(cx, y, 0))
        K.slice_at(o, "z", (0.10, 0.35, 0.95, 1.02, 1.6, 2.3))
        ll.paint(o, "terracotta", where=lambda q, n: q.z < 0.95)
        ll.paint(o, "loop_yellow", where=lambda q, n: 0.95 < q.z < 1.02)
        K.crisp(o, 50)
        r.add(o)
        r.add(K.slab("shoe", (cw + 0.05, cw + 0.05, 0.10), (cx, y, 0), ll.mix("terracotta", "charcoal", 0.35), r=0.012))
    beam = K.slab("beam", (0.42, 5.0, 0.38), (cx, 0.0, 2.72), ll.mix("cream", "white", 0.25), r=0.014, cuts=(0.5,))
    ll.paint(beam, CUT, where=lambda q, n: n.z > 0.9 or n.y < -0.9)
    r.add(beam)
    # lamps under the beam, a notice of nothing in particular, a bench by the wall and a pair of plants
    for y in (-0.95, 0.95):
        r.add(K.slab("fitting", (0.16, 1.05, 0.05), (cx, y, 2.67), "white", r=0.012), K.slab("tube", (0.09, 0.98, 0.028), (cx, y, 2.645), LAMP, "LL_Emit", r=0.010))
    r.add(A.pot_plant((cx, 0.55, 0), 1.05, "terracotta", "broad", 7), A.pot_plant((cx, 1.10, 0), 0.80, ll.mix("teal", "white", 0.2), "strap", 9), A.pot_plant((cx + 0.02, 0.05, 0), 0.62, "loop_yellow", "fern", 11))
    for y in (-0.80,):
        r.add(K.pipe("rack", [(cx - 0.30, y - 0.35, 0), (cx - 0.30, y - 0.35, 0.78), (cx - 0.30, y + 0.35, 0.78), (cx - 0.30, y + 0.35, 0)], 0.026, "steel", "LL_Metal", 7, bend=0.14, seg=3))
    return r.finish()
