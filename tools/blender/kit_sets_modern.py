"""Room sets for grown-up chapters: the office, the counsellor's room and the makerspace. Registered by kit_sets.py."""
import math

import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
from kit_sets import ALU, CUT, D, H, LAMP, PALE, T, W, Room, basin, board, box, case, cupboard, lamp_dome, room_asset, socket, tap
from mathutils import Matrix, Vector


# ---------------------------------------------------------------- 11. office

@room_asset("SM_Set_Office")
def office():
    deep = ll.mix("loop_green", "navy", 0.42)
    r = Room("SM_Set_Office", inside=ll.mix("white", "cream", 0.30), outside=ll.mix("sea", "cream", 0.52), skirt=ll.mix("steel", "charcoal", 0.5))
    rng = r.rng
    base = ll.mix("steel", "cream", 0.32)
    r.tiles(1.0, 0.25, lambda i, j, g: K.vary(ll.mix(base, ("steel", "teal", "warm_grey", "steel")[g.randrange(4)], 0.16), 0.03, g), shift=0.001)

    # the city beyond the glass
    wu, wz, ww, wh = 1.12, 0.92, 4.30, 1.78
    r.window("b", wu, wz, ww, wh, cols=4, frame="charcoal")
    F.vista(r, "b", wu, wz, ww, wh, T, night=False, seed=11, depth=0.22)
    # a long low credenza beneath it, crowded with plants
    p = cupboard(4.30, 0.60, 0.42, 6, ll.mix("timber", "cream", 0.30), at=(wu, 0, 0), top="timber", pulls=None, plinth=0.07)
    p += [K.decal("grip", K.rrect(wu - 2.15 + 0.7167 * (k + 0.5) - 0.08, 0.545, wu - 2.15 + 0.7167 * (k + 0.5) + 0.08, 0.565, 0.010, 1), (0, -0.4395, 0), "bark") for k in range(6)]
    for x, s, pot, kind, sd in ((-0.72, 0.42, "white", "fern", 3), (-0.22, 0.56, "terracotta", "broad", 5), (0.36, 0.34, "teal", "trailing", 6), (1.72, 0.50, "loop_yellow", "strap", 8), (2.72, 0.44, "white", "fern", 2)):
        p.append(A.pot_plant((x, -0.21, 0.635), s, pot, kind, sd))
    p += [F.books_flat((1.12, -0.21, 0.635), ("navy", "coral", "loop_yellow", "sage"), 0.20, 0.27, 8), K.place(A.framed(0.24, 0.19, "family", "timber", seed=9), (2.22, -0.17, 0.73), (-8, 0, -6))]
    r.add(p, wall="b")

    # a glass meeting booth in the corner
    bx, by, bh, bar = -1.50, 0.55, 2.36, 0.050
    dark = ll.mix("charcoal", "navy", 0.2)
    def post(x, y, h=bh):
        return K.slab("post", (bar, bar, h), (x, y, 0), dark, "LL_Gloss", r=0.005)
    posts = [(bx, by), (bx, 1.52), (bx, 2.475), (-2.42, by), (-3.475, by)]
    r.add([post(x, y) for x, y in posts])
    for z in (0.0, bh - bar):
        r.add(K.slab("rail", (bar, 2.5 - by, bar), (bx, (2.5 + by) / 2, z), dark, "LL_Gloss", r=0.005), K.slab("rail", (1.08, bar, bar), (-2.94, by, z), dark, "LL_Gloss", r=0.005))
    r.add(K.slab("rail", (0.92, bar, bar), (-1.96, by, bh - bar), dark, "LL_Gloss", r=0.005))
    def pane(x0, y0, x1, y1):
        return K.double(ll.mesh("glass", [(x0, y0, 0.05), (x1, y1, 0.05), (x1, y1, bh - 0.05), (x0, y0, bh - 0.05)], [(0, 1, 2, 3)], F.GLASS, "LL_GlassClear"))
    r.add(pane(bx, by, bx, 1.52), pane(bx, 1.52, bx, 2.475), pane(-3.475, by, -2.42, by))
    # a band of dots, so nobody walks into the glass
    dots = []
    for k in range(13):
        for j in range(2):
            y = by + 0.12 + k * 0.142
            q = K.decal("dot", K.circle(0.020, 6, (0, 0)), (0, 0, 0), "white")
            dots.append(K.place(q, (bx + 0.004, y, 1.18 + j * 0.11), (0, 0, 90)))
    for k in range(6):
        for j in range(2):
            dots.append(K.decal("dot", K.circle(0.020, 6, (0, 0)), (-3.32 + k * 0.15, by - 0.004, 1.18 + j * 0.11), "white"))
    r.add(dots)
    # its door, standing a little open
    dw = 0.86
    leaf = [S.trim(K.rrect(-dw / 2, 0.02, dw / 2, bh - 0.07, 0), 0.0, -0.045, -0.018, 0.018, dark), ll.tube("pull", [(0.32, -0.055, 0.85), (0.32, -0.055, 1.35)], 0.012, "steel", "LL_Metal", sides=6)] + [ll.tube("lug", [(0.32, -0.055, z), (0.32, 0.0, z)], 0.007, "steel", "LL_Metal", sides=4) for z in (0.92, 1.28)]
    lens = [K.double(K.decal("doorglass", K.rrect(-dw / 2 + 0.04, 0.06, dw / 2 - 0.04, bh - 0.11, 0), (0, 0, 0), F.GLASS, mat="LL_GlassClear"))]
    for o in leaf + lens:
        K.place(o, (-1.955, by, 0))
    r.move(leaf, "door_booth", (-1.955 - dw / 2, by, 0.02), None, lens)
    # booth fittings: felt wall, bench, small screen, a lamp
    r.add(K.plate("felt", K.rrect(-3.44, 0.40, -1.56, 2.30, 0.03, 2), 0.0, 0.03, ll.mix("coral", "terracotta", 0.2), "LL_Cloth", r=0.008, rot=(90, 0, 0)), wall="b")
    r.add([K.ribbon("groove", [(-3.44 + 0.235 * k, 0.42), (-3.44 + 0.235 * k, 2.28)], 0.008, (0, -0.0312, 0), ll.mix("terracotta", "bark", 0.35)) for k in range(1, 8)], wall="b")
    r.add(box((1.86, 0.46, 0.34), (-2.50, 0, 0), ll.mix("timber", "cream", 0.3), r=0.010), K.slab("seat", (1.84, 0.46, 0.10), (-2.50, -0.235, 0.34), deep, "LL_Cloth", r=0.035), F.pillow((-3.12, -0.12, 0.62), "loop_yellow", 0.36, (66, 0, 6)), F.pillow((-1.92, -0.12, 0.62), ll.mix("mint", "white", 0.2), 0.36, (66, 0, -8)), wall="b")
    r.add(K.plate("tv", K.rrect(-0.46, -0.27, 0.46, 0.27, 0.012, 2), 0.02, 0.05, "charcoal", "LL_Gloss", r=0.006, rot=(90, 0, 0), at=(1.45, 0, 1.45)), wall="l")
    r.move([K.screen("screen", 0.89, 0.51, (1.45, -0.0515, 1.45), color=ll.mix("sea", "navy", 0.3))], "screen", (1.45, -0.0515, 1.45), "l")

    # left wall towards the front: a board of ideas
    p = [K.plate("board", K.rrect(-0.92, 0.95, 0.92, 2.15, 0.02, 2), 0.0, 0.025, "white", "LL_Gloss", r=0.006, rot=(90, 0, 0))]
    for k in range(1, 4):
        p.append(K.ribbon("lane", [(-0.92 + 0.46 * k, 1.00), (-0.92 + 0.46 * k, 2.10)], 0.006, (0, -0.0262, 0), ll.mix("steel", "white", 0.3)))
    for k, n in enumerate((4, 3, 4, 2)):
        p.append(K.decal("head", K.rrect(-0.86 + 0.46 * k, 2.00, -0.52 + 0.46 * k, 2.045, 0.02, 1), (0, -0.0262, 0), ("coral", "loop_yellow", "teal", "leaf")[k]))
        for j in range(n):
            p.append(K.place(A.sticky(-0.77 + 0.46 * k + 0.16 * (j % 2), 1.86 - 0.17 * j, ("loop_yellow", "pink", ll.mix("sky", "white", 0.2), "mint")[(j + k) % 4], 0.13, rng.uniform(-5, 5)), (0, -0.026, 0)))
    r.add(p, wall="l", u=-1.05)

    # right wall: a living wall, the door and a coat rail
    r.painted["r"].append((K.rrect(-2.5, 0.0, 2.5, H - 0.03, 0), deep))
    p = [K.plate("planter", K.rrect(-0.95, 0.55, 0.95, 2.45, 0.04, 2), 0.0, 0.06, ll.mix("bark_dark", "leaf_dark", 0.4), r=0.012, rot=(90, 0, 0))]
    p.append(F.climbers([[(-0.82 + 0.205 * k, -0.06, 0.66), (-0.82 + 0.205 * k, -0.06, 2.34)] for k in range(9)], 330, 0.26, ("leaf_dark", ll.mix("leaf", "leaf_light", 0.5)), 17, 0.12, sway=0.15))
    p.append(F.climbers([[(-0.7, -0.09, 0.9), (0.0, -0.09, 1.8), (0.75, -0.09, 2.2)], [(-0.8, -0.09, 2.1), (-0.3, -0.09, 1.3), (0.6, -0.09, 0.85)]], 60, 0.24, (ll.mix("leaf_light", "cream", 0.35), "leaf_light"), 19, 0.16, sway=0.15))
    r.add(p, wall="r", u=-1.05)
    r.door("r", 0.95, 0.96, 2.12, color=ll.mix("timber", "terracotta", 0.12), frame="white", vision="slot")
    p = [box((0.62, 0.018, 0.07), (0, 0, 1.55), "timber", r=0.005)] + [ll.tube("hook", [(x, -0.016, 1.585), (x, -0.058, 1.58), (x, -0.066, 1.605)], 0.007, "steel", "LL_Metal", sides=4) for x in (-0.2, 0.05, 0.25)]
    p += [K.slab("jacket", (0.36, 0.10, 0.66), (-0.12, -0.072, 0.93), ll.mix("cream", "warm_grey", 0.3), "LL_Cloth", r=0.04, taper=(0.68, 0.85)), K.slab("bag", (0.26, 0.10, 0.30), (0.24, -0.072, 1.06), "coral", "LL_Cloth", r=0.035, taper=(0.9, 0.8)), ll.tube("strap", [(0.16, -0.06, 1.35), (0.22, -0.055, 1.60), (0.28, -0.055, 1.60), (0.32, -0.06, 1.35)], 0.008, K.dim("coral", 0.75), "LL_Cloth", sides=4, caps=False)]
    r.add(p, wall="r", u=1.95)
    r.add(K.place(A.clock(0.16, "white", (5, 40)), (0, 0, 2.55)), wall="r", u=0.95)
    r.add(A.pot_plant((3.08, 1.62, 0), 1.45, ll.mix("cream", "white", 0.3), "broad", 14))
    r.add(socket(2.9, 0.30), wall="b")
    return r.finish()


# ---------------------------------------------------------------- 12. counsellor's room

def feelings(w=1.5, h=1.05):
    """A chart of faces: every feeling has a colour, and none of them is wrong."""
    p = [K.plate("card", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.04, 3), 0, 0.02, ll.mix("cream", "white", 0.5), r=0.005, rot=(90, 0, 0))]
    l = A.Layers(0.0010)
    l.y = -0.0205
    tones = ("loop_yellow", ll.mix("coral", "white", 0.15), ll.mix("sky", "sea", 0.25), "mint", ll.mix("lilac", "plum", 0.12), "orange", "leaf_light", ll.mix("pink", "white", 0.05), ll.mix("teal", "white", 0.25), ll.mix("steel", "white", 0.35), ll.mix("sun", "cream", 0.3), ll.mix("sage", "white", 0.15))
    s = 0.135
    spots = [(-0.525 + 0.35 * (i % 4), 0.32 - 0.32 * (i // 4)) for i in range(12)]
    for i, (x, z) in enumerate(spots):
        l.add(K.circle(s, 16, (x, z)), tones[i], same=i > 0)
    for i, (x, z) in enumerate(spots):
        ink = K.dim(tones[i], 0.32)
        shut = i in (3, 8)                          # calm and sleepy faces close their eyes
        for side in (-1, 1):
            ex = x + side * s * 0.36
            if shut:
                l.line([(ex - 0.018, z + 0.026), (ex, z + 0.016), (ex + 0.018, z + 0.026)], 0.007, ink, same=i + side > -1)
            else:
                l.add(K.circle(0.013 if i != 5 else 0.018, 7, (ex, z + 0.026)), ink, same=i + side > -1)
        mouth = {0: 1.0, 1: 0.55, 2: -0.8, 3: 0.5, 4: -0.45, 5: None, 6: 0.8, 7: 0.7, 8: 0.25, 9: 0.0, 10: 0.9, 11: -0.25}[i]
        if mouth is None:
            l.add(K.circle(0.022, 9, (x, z - 0.052)), ink, same=True)
        else:
            l.line([(x + s * 0.40 * t, z - 0.045 - 0.040 * mouth * (1 - t * t) + 0.010 * mouth) for t in (-1, -0.6, -0.2, 0.2, 0.6, 1)], 0.009, ink, same=True)
        if i in (2, 4):                             # worried brows
            for side in (-1, 1):
                l.line([(x + side * s * 0.18, z + 0.066), (x + side * s * 0.52, z + 0.050)], 0.007, ink, same=True)
        if i == 2:
            l.add([(x + s * 0.36 - 0.010, z - 0.012), (x + s * 0.36, z - 0.022), (x + s * 0.36 + 0.010, z - 0.012), (x + s * 0.36, z + 0.012)], "white", same=True)
    p.append(l.join("faces"))
    return ll.join("feelings", p)


@room_asset("SM_Set_Clinic")
def clinic():
    r = Room("SM_Set_Clinic", inside=ll.mix("coral", "cream", 0.80), outside=ll.mix("sage", "cream", 0.50), skirt=ll.mix("timber", "cream", 0.40))
    rng = r.rng
    pale, sage = ll.mix("timber", "cream", 0.48), ll.mix("sage", "white", 0.28)
    r.boards(pale, 0.20, 1.5, 0.04)
    oval = lambda a, b, n=40: [(a * math.cos(t), b * math.sin(t)) for t in (k * math.tau / n for k in range(n))]
    r.add(K.decal("rug", oval(2.05, 1.32), (0, 0.55, 0.002), ll.mix("sage", "white", 0.45), (0, 0, 0)), K.decal("rug", oval(1.88, 1.18), (0, 0.55, 0.0035), ll.mix("cream", "white", 0.4), (0, 0, 0)), K.ribbon("ring", oval(1.52, 0.90), 0.045, (0, 0.55, 0.005), ll.mix("coral", "cream", 0.40), (0, 0, 0), closed=True), K.ribbon("ring", oval(1.36, 0.78), 0.020, (0, 0.55, 0.005), ll.mix("sage", "white", 0.2), (0, 0, 0), closed=True))

    # an arched alcove, just wide enough for two chairs
    deep, nx, spring, top = 0.62, 1.42, 1.32, 3.0
    arch = [(-nx, 0)] + [(-nx, spring)] + [(-nx * math.cos(math.pi * k / 14), spring + 1.12 * math.sin(math.pi * k / 14)) for k in range(1, 14)] + [(nx, spring), (nx, 0)]
    outline = [(-3.5, 0)] + arch + [(3.5, 0), (3.5, top), (-3.5, top)]
    wood = ll.mix(sage, "white", 0.10)
    r.add(K.plate("facing", outline, 0, 0.03, wood, r=0.0, rot=(90, 0, 0), at=(0, -deep + 0.03, 0)), wall="b")
    n = len(arch)
    warm = ll.mix("loop_yellow", "cream", 0.62)
    vs = [(x, -deep + 0.01, z) for x, z in arch] + [(x, -0.001, z) for x, z in arch]
    r.add(ll.mesh("lining", vs, [(k, k + 1, n + k + 1, n + k) for k in range(n - 1)][::1], warm, smooth=True), wall="b")
    K.crisp(r.parts[-1], 50)
    r.add(S.FLAT.edge("archtrim", arch[::-1], [(0.055, 0.004, 0), (0.05, -0.012, 0), (0.0, -0.012, 0), (-0.004, 0.02, 80)], ll.mix("timber", "cream", 0.2), closed=False), wall="b")
    o = r.parts[-1]
    o.data.transform(Matrix.Translation((0, -deep, 0)))
    r.add(K.decal("alcove", arch, (0, -0.004, 0), warm), wall="b")
    r.add(box((7.0, deep, 0.03), (0, 0, top - 0.03), wood, r=0.0, bottom=False), wall="b")
    r.add([box((3.5 - nx - 0.055, 0.016, 0.10), (s * (3.5 + nx + 0.055) / 2, -deep, 0), ll.mix("timber", "cream", 0.40), r=0.005) for s in (-1, 1)], wall="b")
    # open shelves let into either side, holding calm things
    for s in (-1, 1):
        cx = s * 2.52
        for z, h in ((0.62, 0.62), (1.36, 0.62), (2.10, 0.50)):
            q = K.rrect(cx - 0.72, z, cx + 0.72, z + h, 0.05, 2)
            r.add(K.decal("recess", q, (0, -deep - 0.0015, 0), K.dim(wood, 0.62)), S.FLAT.edge("lip", K.ccw(q), [(0.022, 0.0, 0), (0.018, -0.014, 0), (0.0, -0.014, 0), (0.0, 0.002, 90)], ll.mix("timber", "cream", 0.2)), box((1.40, 0.17, 0.028), (cx, -deep, z - 0.004), ll.mix("timber", "cream", 0.2), r=0.006, bottom=False), wall="b")
            r.parts[-2].data.transform(Matrix.Translation((0, 0, 0)))
    y = -deep - 0.09
    edges = [o for o in r.parts if o.name.startswith("lip")]
    for o in edges:
        o.data.transform(Matrix.Translation((0, -deep, 0)))
    z1, z2, z3 = 0.644, 1.384, 2.124
    r.add(A.book_run(-3.16, -2.62, z1, deep + 0.15, rng, h=(0.17, 0.26), w=(0.035, 0.06), front=deep + 0.02), F.books_flat((-2.20, y, z1), ("sage", "coral", "cream"), 0.24, 0.14, 0), K.lathe("jar", [(0.055, 0), (0.060, 0.12), (0.045, 0.14), (0.045, 0.16), (0, 0.165)], (-1.93, y, z1), ll.mix("sky", "white", 0.4), "LL_Gloss", sides=10, colors=["sage", "timber", "timber", "timber"]), wall="b")
    r.add(A.pot_plant((-3.0, y, z2), 0.36, "white", "trailing", 3), K.place(A.framed(0.26, 0.20, "sea", "timber"), (-2.52, y + 0.02, z2 + 0.10), (-8, 0, 0)), wall="b")
    # smooth stones, stacked
    for k, (rr, c) in enumerate(((0.075, "warm_grey"), (0.058, "steel"), (0.044, ll.mix("terracotta", "cream", 0.4)), (0.030, "white"))):
        r.add(ll.sphere("stone", rr, (-2.05 + 0.006 * k, y, z2 + 0.026 + k * 0.046), c, scale=(1, 0.9, 0.42), detail=1), wall="b")
    r.add(K.lathe("bowl", [(0.05, 0), (0.12, 0.05), (0.125, 0.06), (0, 0.03)], (-2.9, y, z3), ll.mix("coral", "cream", 0.3), "LL_Gloss", sides=12), A.pot_plant((-2.15, y, z3), 0.30, "terracotta", "strap", 6), wall="b")
    # on the right: little wooden animals, a small fish tank, puzzles
    tank = [box((0.62, 0.17, 0.03), (2.62, -deep, z2), "charcoal", "LL_Gloss", r=0.006), K.slab("water", (0.58, 0.14, 0.27), (2.62, y, z2 + 0.03), ll.mix("sea", "sky", 0.35), "LL_Glass", r=0.004), box((0.62, 0.17, 0.045), (2.62, -deep, z2 + 0.30), "charcoal", "LL_Gloss", r=0.008)]
    face = y - 0.0712
    l = A.Layers(0.0008)
    l.add(K.rrect(-0.28, 0.0, 0.28, 0.255, 0), ll.mix("sea", "sky", 0.55)).add([(-0.28, 0.0), (0.28, 0.0), (0.28, 0.035), (0.05, 0.05), (-0.28, 0.03)], ll.mix("sun", "timber", 0.3))
    for i, (fx, fz, c) in enumerate(((-0.13, 0.17, "orange"), (0.10, 0.12, "coral"), (0.02, 0.20, "loop_yellow"))):
        l.add(K.circle(0.030, 9, (fx, fz), 0.017), c, same=i > 0).add([(fx + 0.024, fz), (fx + 0.050, fz + 0.018), (fx + 0.050, fz - 0.018)], c, same=True)
    for i, fx in enumerate((-0.22, 0.20, 0.24)):
        l.line([(fx, 0.02), (fx + 0.012, 0.07), (fx - 0.006, 0.12), (fx + 0.008, 0.155)], 0.013, ("leaf", "leaf_light", "leaf")[i], same=i > 0)
    tank.append(K.place(l.join("fish"), (2.62, face, z2 + 0.035)))
    r.add(tank, wall="b")
    for k, (ax, s, c) in enumerate(((1.98, 1.0, "timber"), (2.16, 0.7, ll.mix("timber", "cream", 0.4)))):          # an elephant and her calf
        e = [K.slab("body", (0.15, 0.075, 0.09), (0, 0, 0.055), c, r=0.022), K.slab("head", (0.075, 0.07, 0.075), (0.10, 0, 0.085), c, r=0.022), ll.tube("trunk", [(0.135, 0, 0.12), (0.160, 0, 0.07), (0.160, 0, 0.02)], [0.014, 0.010, 0.007], c, sides=5)] + [K.slab("leg", (0.030, 0.030, 0.06), (lx, ly, 0), K.dim(c, 0.88), r=0) for lx in (-0.05, 0.05) for ly in (-0.02, 0.02)]
        r.add(K.place(ll.join("elephant", e), (ax, y, z1), (0, 0, 0), (s, s, s)), wall="b")
    r.add(A.book_run(2.45, 3.12, z1, deep + 0.15, rng, h=(0.17, 0.26), w=(0.035, 0.06), front=deep + 0.02), box((0.34, 0.15, 0.20), (2.28, -deep - 0.005, z3), ll.mix("timber", "cream", 0.3), r=0.02), A.pot_plant((2.86, y, z3), 0.32, "teal", "fern", 8), wall="b")

    # two chairs turned a little towards each other; between them a low table with tissues and water
    r.add(F.armchair(ll.mix("coral", "cream", 0.22), at=(-0.80, 2.02, 0), turn=16, cushion=ll.mix("sage", "white", 0.3)), F.armchair(ll.mix("teal", "white", 0.30), at=(0.80, 2.02, 0), turn=-16, cushion=ll.mix("sun", "cream", 0.3)))
    r.add(K.lathe("table", [(0.15, 0), (0.14, 0.015), (0.022, 0.03), (0.020, 0.44), (0.215, 0.45), (0.225, 0.462), (0.220, 0.475), (0, 0.476)], (0, 2.10, 0), "timber", "LL_Paint", sides=18))
    t = [K.slab("tissues", (0.20, 0.11, 0.075), (0, 0, 0), ll.mix("sky", "white", 0.25), r=0.008), K.decal("slot", K.circle(0.055, 12, ry=0.018), (0, 0, 0.0756), ll.mix("steel", "charcoal", 0.3), (0, 0, 0)), K.decal("wave", K.rrect(-0.085, 0.018, 0.085, 0.040, 0.010, 1), (0, -0.0556, 0), "white")]
    t.append(ll.mesh("tissue", [(-0.05, -0.004, 0.072), (0.05, 0.004, 0.072), (0.065, -0.018, 0.115), (0.012, 0.014, 0.135), (-0.035, -0.016, 0.150), (-0.070, 0.012, 0.110)], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], "white", "LL_Cloth", smooth=True))
    r.add(K.place(ll.join("tissue_box", t), (-0.065, 2.06, 0.476), (0, 0, 12)), F.bottle((0.10, 2.05, 0.476), 0.030, 0.085, ll.mix("sky", "white", 0.5), kind="beaker", sides=9), F.bottle((0.075, 2.17, 0.476), 0.030, 0.085, ll.mix("sky", "white", 0.5), kind="beaker", sides=9))
    r.add(lamp_dome((0, 2.12, 1.92), 0.19, ll.mix("loop_yellow", "cream", 0.35), cord=(0, 2.12, 2.42)))

    # left wall: a window with sheers and a bench; right wall: the chart of feelings, and the door
    r.window("l", 0.10, 0.95, 2.00, 1.45, cols=2, frame="white")
    soft = ll.mix("white", "sage", 0.22)
    r.add(F.rod(-1.35, 1.55, 2.56, color="timber"), F.curtain(-1.32, -0.82, 0.12, 2.55, soft, 5), F.curtain(1.02, 1.52, 0.12, 2.55, soft, 5), wall="l")
    r.add(box((1.56, 0.36, 0.36), (0.10, 0, 0), ll.mix("timber", "cream", 0.40), r=0.012), K.slab("pad", (1.54, 0.35, 0.08), (0.10, -0.18, 0.36), ll.mix("sage", "white", 0.15), "LL_Cloth", r=0.03), F.pillow((-0.42, -0.12, 0.60), ll.mix("coral", "cream", 0.3), 0.32, (66, 0, 8)), F.pillow((0.62, -0.12, 0.60), ll.mix("lilac", "white", 0.3), 0.32, (66, 0, -10)), wall="l")
    bear = ll.mix("timber", "cream", 0.25)
    r.add(ll.sphere("toy", 0.075, (0.18, -0.16, 0.50), bear, "LL_Cloth", detail=1), ll.sphere("toy", 0.058, (0.18, -0.17, 0.615), bear, "LL_Cloth", detail=1), *[ll.sphere("ear", 0.022, (0.18 + s * 0.045, -0.165, 0.665), bear, "LL_Cloth", detail=0) for s in (-1, 1)], *[ll.sphere("foot", 0.030, (0.18 + s * 0.05, -0.235, 0.465), "cream", "LL_Cloth", detail=0) for s in (-1, 1)], wall="l")
    r.add(K.place(A.framed(0.56, 0.72, "leaf", "timber"), (0, 0, 1.62)), wall="l", u=-1.90)
    r.add(K.place(feelings(), (0, 0, 1.55)), wall="r", u=0.95)
    r.door("r", -0.72, 0.94, 2.10, color=ll.mix("sage", "teal", 0.25), frame="white", vision="half", hinge=1)
    r.add(K.place(A.clock(0.13, ll.mix("timber", "cream", 0.2), (3, 30)), (0, 0, 2.42)), wall="r", u=0.95)
    r.add(A.pot_plant((3.10, 1.52, 0), 1.35, ll.mix("cream", "white", 0.2), "broad", 25), A.pot_plant((-3.05, -1.75, 0), 0.92, ll.mix("coral", "cream", 0.3), "strap", 26))
    return r.finish()


# ---------------------------------------------------------------- 15. makerspace

def printer(at, frame, thing, spool):
    """A small open-frame 3D printer with something half finished on its bed."""
    p = [K.slab("base", (0.40, 0.38, 0.06), (0, 0, 0), "charcoal", "LL_Gloss", r=0.012), K.slab("bed", (0.30, 0.28, 0.012), (0, 0, 0.082), ll.mix("steel", "charcoal", 0.3), "LL_Metal", r=0)]
    p += [K.slab("upright", (0.030, 0.045, 0.40), (s * 0.185, 0.06, 0.05), frame, "LL_Gloss", r=0) for s in (-1, 1)] + [K.slab("crown", (0.40, 0.045, 0.030), (0, 0.06, 0.445), frame, "LL_Gloss", r=0)]
    p += [ll.tube("rod", [(-0.18, 0.035, z), (0.18, 0.035, z)], 0.0055, "steel", "LL_Metal", sides=3, caps=False) for z in (0.255, 0.285)]
    p += [K.slab("head", (0.065, 0.065, 0.075), (0.02, 0.020, 0.232), "charcoal", "LL_Gloss", r=0), K.lathe("nozzle", [(0.004, 0), (0.014, 0.02)], (0.02, 0.020, 0.213), "orange", "LL_Metal", sides=5)]
    p.append(K.lathe("spool", [(0.082, 0), (0.066, 0.010), (0.066, 0.052), (0.082, 0.062)], (-0.031, 0.06, 0.560), spool, "LL_Gloss", sides=10, rot=(0, 90, 0), colors=["charcoal", spool, "charcoal"]))
    p.append(K.decal("panel", K.rrect(-0.05, 0.012, 0.05, 0.048, 0.004, 1), (0.10, -0.1912, 0), ll.mix("sky", "white", 0.3), mat="LL_Emit"))
    if thing == "rocket":
        p += [K.lathe("print", [(0.040, 0), (0.046, 0.05), (0.040, 0.10), (0.032, 0.118), (0, 0.118)], (0.02, -0.01, 0.094), spool, "LL_Gloss", sides=9)] + [K.place(K.slab("fin", (0.035, 0.006, 0.05), (0.052, 0, 0), spool, "LL_Gloss", r=0), (0.02, -0.01, 0.094), (0, 0, a)) for a in (30, 150, 270)]
    elif thing == "vase":
        p.append(K.lathe("print", [(0.030, 0), (0.055, 0.035), (0.050, 0.075), (0.032, 0.115), (0.028, 0.115), (0, 0.09)], (0.02, -0.01, 0.094), spool, "LL_Gloss", sides=9))
    else:
        for k in range(3):
            p.append(K.plate("print", [(q * math.cos(a), q * math.sin(a)) for a, q in ((j * math.tau / 14, 0.055 if j % 2 else 0.041) for j in range(14))], 0, 0.018, spool, "LL_Gloss", r=0, at=((-0.07, 0.03, -0.02)[k], (-0.03, 0.02, 0.08)[k], 0.094)))
    return K.place(ll.join("printer", p), at)


@room_asset("SM_Set_Makerspace")
def makerspace():
    r = Room("SM_Set_Makerspace", inside=ll.mix("white", "cream", 0.35), outside=ll.mix("loop_yellow", "cream", 0.50), skirt="charcoal")
    rng = r.rng
    ply = ll.mix("timber", "cream", 0.42)
    floor = ll.mix("concrete", "warm_grey", 0.12)
    r.tiles(1.75, 1.6667, lambda i, j, g: K.vary(floor, 0.022, g), joint=K.dim(floor, 0.84), joint_w=0.006)
    # bold shapes on the floor mark the bays
    r.add(K.decal("bay", K.rrect(1.30, -2.15, 3.5, 1.05, (0.35, 0, 0, 0.35), 6), (0, 0, 0.003), ll.mix("teal", "mint", 0.35), (0, 0, 0)), K.decal("bay", [(-3.5, -0.3), (-2.1, 1.7), (-3.5, 1.7)], (0, 0, 0.003), ll.mix("coral", "cream", 0.15), (0, 0, 0)), K.ribbon("walk", [(-3.5, -1.55), (-1.6, -1.55), (-0.2, -0.75), (0.35, 0.95), (0.35, 1.70)], 0.075, (0, 0, 0.0045), "loop_yellow", (0, 0, 0)))
    # plywood wainscot with visible sheets
    for wall, spans in (("b", ((-3.5, 3.5, 5),)), ("r", ((-2.5, 2.5, 4),))):
        for a, b, n in spans:
            for k in range(n):
                x0, x1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
                r.add(K.decal("sheet", K.rrect(x0 + 0.004, 0.10, x1 - 0.004, 1.20, 0), (0, -0.004, 0), K.vary(ply, 0.035, rng)), wall=wall)
            r.add(box((b - a, 0.020, 0.022), ((a + b) / 2, 0, 1.20), K.dim(ply, 0.85), r=0.004, bottom=False), wall=wall)

    # pegboard of tools and things to make things with
    peg = ll.mix("teal", "white", 0.12)
    p = [K.plate("pegboard", K.rrect(-1.20, 1.32, 1.20, 2.56, 0.03, 2), 0.02, 0.045, peg, "LL_Paint", r=0.006, rot=(90, 0, 0))]
    p.append(K.clean(F.quads("pegs", [(F.rect(-1.08 + i * 0.154 - 0.007, 1.42 + j * 0.175 - 0.007, -1.08 + i * 0.154 + 0.007, 1.42 + j * 0.175 + 0.007, -0.0462), K.dim(peg, 0.5)) for i in range(15) for j in range(7)])))
    shade = ll.mix(peg, "white", 0.35)
    hung = (("hammer", 0.33, "coral", -1.00, 2.46), ("saw", 0.42, "coral", -0.74, 2.46), ("square", 0.32, "coral", -0.52, 2.46), ("ruler", 0.50, "coral", -0.18, 2.46), ("clamp", 0.32, "loop_yellow", 0.02, 2.46), ("clamp", 0.28, "coral", 0.26, 2.46), ("wrench", 0.30, "coral", 0.52, 2.46), ("wrench", 0.25, "coral", 0.64, 2.46), ("pliers", 0.20, "coral", 0.80, 2.46), ("pliers", 0.20, "loop_yellow", 0.97, 2.46), ("driver", 0.26, "coral", -1.02, 1.95), ("driver", 0.24, "loop_yellow", -0.92, 1.95), ("driver", 0.26, "leaf", -0.82, 1.95), ("driver", 0.22, "magenta", -0.72, 1.95))
    for kind, L, c, x, z in hung:
        p.append(K.place(F.tool(kind, L, c, shadow=shade), (x, -0.036, z)))
    for i, c in enumerate(("red", "orange", "loop_yellow", "leaf_light", "sea", "lilac")):                           # rainbow of tape
        p.append(K.place(K.lathe("tape", [(0.062, 0), (0.062, 0.038), (0.030, 0.038), (0.030, 0.0)], color=c, mat="LL_Gloss", sides=11, rot=(90, 0, 0)), (0.02 + i * 0.145, -0.05, 1.86)))
    p += [K.slab("cup", (0.12, 0.09, 0.11), (-1.02 + i * 0.16, -0.095, 1.42), c, "LL_Gloss", r=0.012) for i, c in enumerate(("loop_yellow", "coral", "sea", "leaf", "orange"))]
    for i in range(12):
        cx = -1.05 + (i % 4) * 0.022 + (i // 4) * 0.32
        p.append(ll.tube("brush", [(cx, -0.10 + 0.012 * (i % 3), 1.50), (cx + rng.uniform(-0.03, 0.03), -0.10 + 0.012 * (i % 3), 1.60 + 0.02 * (i % 3))], 0.005, ("timber", "coral", "charcoal")[i % 3], sides=3))
    p += [box((0.80, 0.10, 0.10), (0.62, -0.045, 1.40), ply, r=0.006)] + [K.lathe("paint", [(0.028, 0), (0.028, 0.10), (0.014, 0.115), (0, 0.136)], (0.29 + i * 0.094, -0.095, 1.45), c, "LL_Gloss", sides=6, colors=[c, c, "white"]) for i, c in enumerate(("red", "orange", "loop_yellow", "leaf", "teal", "sea", "plum", "charcoal"))]
    r.add(p, wall="b", u=0.55)

    # printers on their shelf, beneath a wall of filament
    p, cells = case(2.05, 0.92, 0.50, 3, 2, ply, ll.mix("timber_dark", "bark", 0.2), x=-2.28, base=0.06)
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            p.append(box((x1 - x0 - 0.05, 0.42, z1 - z0 - 0.08), ((x0 + x1) / 2, -0.04, z0), ("coral", "loop_yellow", "teal", "sea", "leaf", "orange")[i + k * 3], "LL_Gloss", r=0.018))
            p.append(K.decal("grip", K.rrect(-0.055, 0, 0.055, 0.024, 0.012, 1), ((x0 + x1) / 2, -0.4615, z0 + 0.20), "charcoal"))
    for i, (c, thing, sp) in enumerate((("orange", "rocket", "loop_yellow"), ("teal", "gears", "coral"), ("loop_yellow", "vase", "sea"))):
        p.append(printer((-2.92 + i * 0.64, -0.25, 0.92), c, thing, sp))
    for j in range(2):
        z = 1.98 + j * 0.30
        p.append(ll.tube("rail", [(-3.24, -0.10, z), (-1.32, -0.10, z)], 0.010, "steel", "LL_Metal", sides=5))
        for i in range(7):
            c = ("red", "coral", "orange", "loop_yellow", "leaf_light", "teal", "sea", "lilac", "magenta", "white", "charcoal", "pink", "sky", "leaf")[i + 7 * j]
            p.append(K.lathe("spool", [(0.105, 0), (0.080, 0.014), (0.080, 0.058), (0.105, 0.072)], (-3.18 + i * 0.262, -0.10, z - 0.045), c, "LL_Gloss", sides=9, rot=(0, 90, 0), colors=["charcoal", c, "charcoal"]))
    r.add(p, wall="b")

    # the big table bay: a long bench out from the right-hand wall, with power dropping from a yellow gantry
    tx, ty, tw, td = 2.94, -0.55, 1.12, 2.90
    r.add(K.slab("bench", (tw, td, 0.055), (tx, ty, 0.86), ply, r=0.012, cuts=None), K.slab("matt", (0.70, 0.95, 0.006), (tx - 0.10, ty - 0.55, 0.915), ll.mix("leaf_dark", "teal", 0.35), r=0))
    r.add([K.ribbon("grid", [(tx - 0.45 + 0.10 * k, ty - 1.02), (tx - 0.45 + 0.10 * k, ty - 0.08)], 0.003, (0, 0, 0.9215), ll.mix("mint", "white", 0.2), (0, 0, 0)) for k in range(1, 7)])
    for y in (ty - td / 2 + 0.12, ty + td / 2 - 0.12):
        r.add(K.pipe("leg", [(tx - tw / 2 + 0.10, y, 0), (tx - tw / 2 + 0.10, y, 0.84), (tx + tw / 2 - 0.10, y, 0.84), (tx + tw / 2 - 0.10, y, 0)], 0.028, "loop_yellow", "LL_Gloss", 6, bend=0.05, seg=2))
    r.add(K.slab("shelf", (tw - 0.24, td - 0.34, 0.03), (tx, ty, 0.24), ply, r=0.005))
    for k, (y, c, h) in enumerate(((-1.45, "coral", 0.26), (-0.85, "sea", 0.32), (-0.25, "loop_yellow", 0.22), (0.35, "leaf", 0.30))):
        r.add(K.slab("crate", (0.62, 0.46, h), (tx + 0.02, y, 0.27), c, "LL_Gloss", r=0.02, taper=(1.04, 1.04)))
    gy0, gy1, gx = ty - td / 2 + 0.05, ty + td / 2 - 0.05, tx - 0.10
    r.add(K.pipe("gantry", [(3.40, gy0, 0.90), (3.40, gy0, 2.55), (gx, gy0, 2.55), (gx, gy1, 2.55), (3.40, gy1, 2.55), (3.40, gy1, 0.90)], 0.030, "loop_yellow", "LL_Gloss", 7, bend=0.16, seg=3))
    for k, y in enumerate((-1.35, -0.55, 0.25)):
        r.add(lamp_dome((gx, y, 1.94), 0.17, ("coral", "teal", "coral")[k], cord=(gx, y, 2.55)))
    for y in (-0.95, -0.15):
        coil = [(gx + 0.024 * (1 if k % 2 else -1), y, 2.54 - 0.047 * k) for k in range(16)]
        r.add(ll.tube("coil", coil, 0.0065, "charcoal", "LL_Gloss", sides=3, caps=False), K.slab("socket", (0.085, 0.085, 0.10), (gx, y, 1.74), "orange", "LL_Gloss", r=0.014))
    # work in progress on the bench: a cardboard windmill and a wooden car
    m = [K.lathe("tower", [(0.085, 0), (0.050, 0.26), (0.055, 0.27), (0, 0.33)], (0, 0, 0), ll.mix("timber", "cream", 0.3), sides=8), K.decal("door", K.rrect(-0.022, 0.0, 0.022, 0.07, 0.02, 2), (0, -0.0845, 0), "bark_dark")] + [K.place(K.decal("sail", [(-0.008, 0.02), (0.008, 0.02), (0.040, 0.06), (0.040, 0.19), (-0.008, 0.19)], (0, 0, 0), ("coral", "loop_yellow", "sea", "leaf_light")[a]), (0, -0.068, 0.27), (0, 90 * a + 20, 0)) for a in range(4)]
    r.add(K.place(ll.join("windmill", m), (tx + 0.18, 0.42, 0.915), (0, 0, -70)))
    c = [K.slab("chassis", (0.13, 0.26, 0.045), (0, 0, 0.028), ply, r=0.012), K.slab("cabin", (0.10, 0.12, 0.05), (0, 0.02, 0.073), "coral", "LL_Gloss", r=0.018)] + [K.place(K.lathe("w", [(0.034, 0), (0.034, 0.02), (0, 0.022)], (0, 0, 0), "charcoal", "LL_Gloss", sides=9, rot=(0, 90 * s, 0)), (s * 0.065, y, 0.034)) for s in (-1, 1) for y in (-0.08, 0.08)]
    r.add(K.place(ll.join("toycar", c), (tx - 0.18, -0.72, 0.921), (0, 0, 28)))

    # left: roller window to the workshop yard, project shelf and a door
    r.window("l", 0.35, 1.30, 2.10, 1.20, cols=3, frame="coral")
    p, cells = case(2.30, 0.98, 0.38, 4, 2, ply, ll.mix("timber_dark", "bark", 0.2), x=0.35, base=0.05)
    k = 0
    for row in cells:
        for x0, x1, z0, z1 in row:
            cx = (x0 + x1) / 2
            c = ("coral", "loop_yellow", "sea", "leaf_light", "lilac", "orange", "teal", "pink")[k]
            if k % 4 == 0:                                                                     # a cardboard robot
                p += [K.slab("robot", (0.17, 0.12, 0.15), (cx, -0.20, z0 + 0.05), ll.mix("timber", "cream", 0.15), r=0.008), K.slab("robot", (0.13, 0.11, 0.11), (cx, -0.20, z0 + 0.21), ll.mix("timber", "cream", 0.30), r=0.008), *[K.decal("eye", K.circle(0.017, 8, (cx + s * 0.030, z0 + 0.275)), (0, -0.2565, 0), "teal") for s in (-1, 1)], K.decal("heart", K.circle(0.024, 8, (cx, z0 + 0.13)), (0, -0.2615, 0), c), *[K.slab("leg", (0.045, 0.06, 0.05), (cx + s * 0.045, -0.20, z0), "charcoal", r=0) for s in (-1, 1)]]
            elif k % 4 == 1:                                                                   # blocks of colour, stacked
                p += [K.slab("cube", (0.10, 0.10, 0.10), (cx + dx, -0.20 + dy, z0 + dz), q, "LL_Gloss", r=0) for dx, dy, dz, q in ((-0.09, 0, 0, c), (0.03, 0.02, 0, "teal"), (0.14, -0.01, 0, "coral"), (-0.02, 0.0, 0.10, "sea"), (0.09, 0.01, 0.10, "leaf_light"), (0.03, 0.0, 0.20, "orange"))]
            elif k % 4 == 2:
                p.append(box((x1 - x0 - 0.06, 0.32, z1 - z0 - 0.10), (cx, -0.03, z0), c, "LL_Gloss", r=0.018))
            else:                                                                              # rolls of paper
                p += [ll.tube("roll", [(cx - 0.18 + 0.075 * q, -0.06, z0 + 0.036), (cx - 0.18 + 0.075 * q, -0.34, z0 + 0.036)], 0.035, ("white", c, "sky", "loop_yellow", "coral")[q], sides=6) for q in range(5)]
                p += [ll.tube("roll", [(cx - 0.14 + 0.075 * q, -0.06, z0 + 0.100), (cx - 0.14 + 0.075 * q, -0.34, z0 + 0.100)], 0.035, ("teal", "white", "pink", c)[q], sides=6) for q in range(4)]
            k += 1
    p.append(A.pot_plant((1.25, -0.18, 0.98), 0.38, "loop_yellow", "strap", 7))
    r.add(p, wall="l")
    r.door("l", -1.62, 0.98, 2.12, color="coral", frame="white", vision="round")
    r.add(A.bunting(-0.72, 1.42, 2.88, 0.10, 9, 0.14), wall="l")
    r.add(K.place(A.pinboard(1.10, 0.90, 8, 23, frame="coral", cork=ll.mix("sun", "cream", 0.4)), (0, 0, 1.92)), wall="r", u=-1.80)
    return r.finish()
