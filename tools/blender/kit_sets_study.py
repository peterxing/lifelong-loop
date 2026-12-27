"""Room sets for study: the science lab, the lecture hall and the library. Registered by kit_sets.py."""
import math

import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
from kit_sets import ALU, CUT, D, H, LAMP, PALE, T, W, Room, basin, board, box, case, chip_scatter, cupboard, room_asset, socket, tap
from mathutils import Matrix, Vector


def vinyl(r, base, flecks, count=300, sheet=1.75):
    """Welded sheet vinyl: wide calm strips with a fine fleck."""
    r.tiles(sheet, D, lambda i, j, g: K.vary(base, 0.012, g))
    r.add([K.decal("weld", K.rrect(-W / 2 + k * sheet - 0.004, -D / 2, -W / 2 + k * sheet + 0.004, D / 2, 0), (0, 0, 0.0015), K.dim(base, 0.86), (0, 0, 0)) for k in range(1, round(W / sheet))])
    r.add(chip_scatter(count, lambda g: (g.uniform(-W / 2, W / 2), g.uniform(-D / 2, D / 2)), [ll.mix(c, base, 0.45) for c in flecks], (0.008, 0.020), 0.002, r.rng))


# ---------------------------------------------------------------- 8. science lab

@room_asset("SM_Set_Lab")
def lab():
    r = Room("SM_Set_Lab", inside=ll.mix("white", "mint", 0.16), outside=ll.mix("teal", "cream", 0.55), skirt=ll.mix("teal", "charcoal", 0.30))
    rng = r.rng
    vinyl(r, ll.mix("sky", "concrete", 0.62), ("sea", "white", "charcoal", "teal"))
    white, epoxy = ll.mix("white", "steel", 0.10), ll.mix("charcoal", "navy", 0.25)

    # fume cupboard: a glass sash half raised over the work inside, and a flue to carry the air away
    x, w, d = -2.42, 1.80, 0.80
    p = cupboard(w, 0.88, d, 3, ll.mix("loop_yellow", "white", 0.12), at=(x, 0, 0), top=epoxy, pulls="h")
    p += [box((0.10, d, 1.40), (x + s * (w / 2 - 0.05), 0, 0.915), white, r=0.012) for s in (-1, 1)]
    p += [box((w, d, 0.30), (x, 0, 2.05), white, r=0.014, bottom=False), K.decal("inside", K.rrect(x - w / 2 + 0.10, 0.915, x + w / 2 - 0.10, 2.05, 0), (0, -0.10, 0), ll.mix("steel", "white", 0.45))]
    p += [K.decal("baffle", K.rrect(x - 0.62, z, x + 0.62, z + 0.028, 0.012, 1), (0, -0.102, 0), "charcoal") for z in (1.00, 1.42, 1.84)]
    p.append(K.slab("glow", (1.30, 0.07, 0.02), (x, -0.55, 2.035), LAMP, "LL_Emit", r=0.006))
    p += [K.decal("sash", K.rrect(x - w / 2 + 0.10, 1.32, x + w / 2 - 0.10, 2.06, 0), (0, -d + 0.05, 0), F.GLASS, mat="LL_GlassClear"), K.slab("sashbar", (w - 0.20, 0.040, 0.050), (x, -d + 0.05, 1.29), "loop_yellow", "LL_Gloss", r=0.010)]
    p += [K.decal("panel", K.rrect(x + 0.42, 2.12, x + 0.76, 2.28, 0.015, 2), (0, -d - 0.0015, 0), "charcoal"), K.decal("reading", K.rrect(x + 0.46, 2.19, x + 0.60, 2.25, 0.006, 1), (0, -d - 0.003, 0), "mint", mat="LL_Emit"), K.decal("light", K.circle(0.018, 8, (x + 0.69, 2.22)), (0, -d - 0.003, 0), "leaf_light", mat="LL_Emit")]
    for k, c in enumerate(("coral", "sea", "loop_yellow")):
        p.append(K.lathe("valve", [(0.020, 0), (0.020, 0.02), (0.028, 0.022), (0.026, 0.045), (0, 0.047)], (x + w / 2 - 0.05, -d + 0.005, 1.02 + k * 0.11), c, "LL_Gloss", sides=8, rot=(90, 0, 0)))
    p += [K.pipe("flue", [(x, -0.42, 2.34), (x, -0.42, 2.86), (x, 0.02, 2.86)], 0.125, ll.mix("steel", "white", 0.4), "LL_Metal", 12, bend=0.15, seg=3), K.lathe("collar", [(0.16, 0), (0.16, 0.05), (0.125, 0.06)], (x, -0.42, 2.34), "steel", "LL_Metal", sides=12)]
    # an experiment under way inside
    p += [K.slab("hotplate", (0.20, 0.20, 0.07), (x - 0.35, -0.42, 0.915), "white", "LL_Gloss", r=0.012), F.bottle((x - 0.35, -0.42, 0.985), 0.075, 0.19, "magenta", kind="flask", sides=10), K.slab("standfoot", (0.24, 0.15, 0.014), (x + 0.08, -0.40, 0.915), "charcoal", "LL_Metal", r=0.003), ll.tube("rod", [(x + 0.08, -0.36, 0.92), (x + 0.08, -0.36, 1.62)], 0.007, "steel", "LL_Metal", sides=5), ll.tube("burette", [(x + 0.08, -0.46, 1.12), (x + 0.08, -0.46, 1.70)], 0.012, ll.mix("sea", "sky", 0.3), "LL_Gloss", sides=6), ll.tube("clamp", [(x + 0.08, -0.36, 1.45), (x + 0.08, -0.46, 1.45)], 0.008, "steel", "LL_Metal", sides=4), F.bottle((x + 0.08, -0.46, 0.93), 0.055, 0.13, "teal", kind="flask", sides=10)]
    p += [F.bottle((x + 0.42 + 0.14 * k, -0.35 - 0.10 * (k % 2), 0.915), 0.045, 0.15, c, "white", sides=7) for k, c in enumerate(("bark", "sea", "orange"))]
    r.add(p, wall="b")

    # wet bench with reagent shelves above
    x0, x1 = -1.42, 3.46
    mid, wide = (x0 + x1) / 2, x1 - x0
    p = cupboard(wide, 0.88, 0.62, 7, white, at=(mid, 0, 0), top=epoxy, pulls="h")
    p += basin(0.56, 0.36, 0.18, (2.72, -0.31, 0.915)) + [K.pipe("labtap", [(2.72, -0.08, 0.915), (2.72, -0.08, 1.28), (2.72, -0.28, 1.28), (2.72, -0.28, 1.16)], 0.012, "steel", "LL_Metal", 7, bend=0.07, seg=3), K.lathe("nozzle", [(0.010, 0), (0.016, 0.05), (0.012, 0.055)], (2.72, -0.28, 1.115), "steel", "LL_Metal", sides=7)]
    for gx in (-0.55, 1.10):                                       # twin gas taps
        p += [K.lathe("turret", [(0.028, 0), (0.028, 0.07), (0.018, 0.09), (0, 0.092)], (gx, -0.12, 0.915), "loop_yellow", "LL_Gloss", sides=8)] + [ll.tube("jet", [(gx, -0.12, 0.965), (gx + s * 0.075, -0.17, 0.985)], [0.012, 0.007], "steel", "LL_Metal", sides=5) for s in (-1, 1)]
    for z in (1.42, 1.82):
        p += [box((3.30, 0.24, 0.026), (0.34, 0, z), "timber", r=0.006, bottom=False), ll.tube("lip", [(-1.30, -0.235, z + 0.060), (1.98, -0.235, z + 0.060)], 0.005, "steel", "LL_Metal", sides=4)]
        p += [box((0.022, 0.20, 0.14), (bx, 0, z - 0.14), "timber_dark", r=0) for bx in (-1.0, 0.34, 1.68)]
    tones = ("bark", "bark", "sea", "coral", "loop_yellow", "teal", "white", "lilac", "orange", "leaf")
    for k, z in enumerate((1.446, 1.846)):
        bx = -1.20
        while bx < 1.88:
            q = rng.uniform(0.038, 0.058)
            tall = q * rng.uniform(3.0, 3.8)
            kind = "reagent" if rng.random() < 0.78 else rng.choice(("flask", "beaker"))
            c = K.vary(rng.choice(tones), 0.08, rng)
            p.append(F.bottle((bx, -0.12 + rng.uniform(-0.02, 0.03), z), q, tall, c, rng.choice(("white", "charcoal", "coral")), kind, sides=6))
            bx += q * 2 + rng.uniform(0.03, 0.14)
    # test tubes in a rack, a microscope-shaped silhouette left for the game's own props
    p.append(K.slab("rack", (0.34, 0.08, 0.018), (0.25, -0.30, 1.00), "timber", r=0.003))
    p += [K.slab("rackend", (0.018, 0.08, 0.13), (0.25 + s * 0.16, -0.30, 0.915), "timber", r=0.003) for s in (-1, 1)]
    for k, c in enumerate(("coral", "orange", "loop_yellow", "leaf_light", "sea", "lilac")):
        p += [ll.tube("tube", [(0.12 + k * 0.052, -0.30, 0.935), (0.12 + k * 0.052, -0.30, 1.03)], 0.011, c, "LL_Gloss", sides=6), ll.tube("tube", [(0.12 + k * 0.052, -0.30, 1.03), (0.12 + k * 0.052, -0.30, 1.085)], 0.0112, F.GLASS, "LL_Gloss", sides=6)]
    r.add(p, wall="b")

    # periodic table, told in colour alone
    items, cell = [], 0.098
    kinds = {"alkali": "coral", "earth": "orange", "metal": ll.mix("sky", "sea", 0.3), "post": "sage", "loid": "loop_yellow", "non": "leaf_light", "halo": "teal", "noble": "lilac", "lan": "pink", "act": ll.mix("magenta", "white", 0.35)}
    def tile(c0, r0, kind):
        px, pz = -0.88 + c0 * cell, 0.46 - r0 * cell
        items.append((F.rect(px + 0.005, pz - cell + 0.005, px + cell - 0.005, pz - 0.005, -0.0245), K.vary(kinds[kind], 0.05, rng)))
        items.append((F.rect(px + 0.018, pz - 0.034, px + 0.045, pz - 0.018, -0.0255), ll.mix(kinds[kind], "charcoal", 0.55)))
    for q in range(7):
        tile(0, q, "non" if q == 0 else "alkali")
        tile(17, q, "noble")
        if q:
            tile(1, q, "earth")
            for c0 in range(12, 17):
                tile(c0, q, "halo" if c0 == 16 else "non" if (c0, q) in ((13, 1), (14, 1), (15, 1), (14, 2), (15, 2), (15, 3)) else "loid" if (c0 - 12) in (q - 1, q - 2) else "post")
        if q > 2:
            for c0 in range(2, 12):
                tile(c0, q, "metal" if c0 > 2 or q < 5 else ("lan", "act")[q - 5])
    for q in range(2):
        for c0 in range(3, 17):
            tile(c0, 7.5 + q, ("lan", "act")[q])
    r.add(K.place(ll.join("elements", [K.plate("card", K.rrect(-0.95, -0.53, 0.95, 0.53, 0.02, 2), 0.0, 0.022, "white", r=0.005, rot=(90, 0, 0)), K.clean(F.quads("elements", items))]), (0, 0, 1.92)), wall="l", u=0.98)

    # coats, goggles and the door
    p = [box((1.50, 0.018, 0.08), (0, 0, 1.06), "teal", r=0.005)]
    for k in range(4):
        hx = -0.54 + k * 0.36
        p.append(ll.tube("hook", [(hx, -0.016, 1.10), (hx, -0.058, 1.095), (hx, -0.066, 1.12)], 0.007, "steel", "LL_Metal", sides=4))
        if k != 2:
            c = K.vary(ll.mix("white", "sky", 0.10), 0.02, rng)
            p += [K.slab("coat", (0.36, 0.10, 0.78), (hx, -0.072, 0.30), c, "LL_Cloth", r=0.035, taper=(0.70, 0.85)), K.slab("sleeve", (0.10, 0.08, 0.56), (hx + 0.175, -0.080, 0.46), K.dim(c, 0.92), "LL_Cloth", r=0.03, rot=(0, -5, 0)), K.decal("pocket", K.rrect(-0.05, 0, 0.05, 0.075, 0.01, 1), (hx - 0.05, -0.1240, 0.74), K.dim(c, 0.86)), K.decal("pen", K.rrect(-0.006, 0, 0.006, 0.05, 0), (hx - 0.03, -0.1250, 0.79), ("coral", "sea", "", "leaf")[k])]
        else:
            p.append(K.stack("goggles", K.rrect(hx - 0.085, -0.035, hx + 0.085, 0.035, 0.03, 2), [(0, 0), (0, 0.035), (0.008, 0.045)], "teal", "LL_Gloss", (0, -0.03, 1.00), (90, 0, 0)))
    r.add(p, wall="l", u=0.98)
    r.door("l", -1.45, 0.98, 2.12, color="teal", frame="white", vision="slot")

    # eyewash: a bowl, two soft jets, a paddle, and a sign anyone can read
    p = [K.lathe("bowl", [(0.05, 0), (0.15, 0.03), (0.185, 0.085), (0.190, 0.095), (0.172, 0.090), (0.06, 0.035), (0, 0.032)], (0, -0.21, 0.92), ll.mix("leaf", "teal", 0.25), "LL_Gloss", sides=14, colors=[ll.mix("leaf", "teal", 0.25)] * 4 + ["white", "white"]), box((0.10, 0.14, 0.10), (0, 0, 0.90), "steel", "LL_Metal", r=0.008), ll.tube("waste", [(0, -0.21, 0.92), (0, -0.21, 0.70), (0, -0.02, 0.62)], 0.022, "steel", "LL_Metal", sides=7)]
    p += [K.lathe("jet", [(0.016, 0), (0.026, 0.05), (0.022, 0.055), (0, 0.056)], (s * 0.062, -0.21, 0.985), "loop_yellow", "LL_Gloss", sides=8) for s in (-1, 1)] + [ll.tube("arm", [(-0.062, -0.21, 0.99), (0, -0.14, 0.96), (0.062, -0.21, 0.99)], 0.008, "steel", "LL_Metal", sides=5), K.plate("paddle", K.rrect(-0.055, -0.075, 0.055, 0.075, 0.02, 2), 0, 0.012, "loop_yellow", "LL_Gloss", r=0.003, rot=(100, 0, 0), at=(0.26, -0.20, 0.99))]
    sign = A.Layers()
    sign.add(K.rrect(-0.17, -0.17, 0.17, 0.17, 0.025, 2), "leaf").add([(0.115 * math.cos(t), 0.035 + 0.062 * math.sin(t) * abs(math.sin(t)) ** 0.2) for t in (k * math.tau / 18 for k in range(18))], "white").add(K.circle(0.036, 12, (0, 0.035)), "leaf").add(K.circle(0.013, 8, (0, 0.035)), "white")
    sign.add([(-0.012 + dx, -0.115) for dx in (0,)] + [(0.012, -0.115), (0.022, -0.085), (0.0, -0.040), (-0.022, -0.085)], "white")
    p.append(K.place(sign.join("sign"), (0, 0, 1.52)))
    r.add(p, wall="r", u=-0.75)
    r.window("r", 0.80, 1.05, 1.90, 1.35, cols=3, transom=2.02, louvre=6, frame="white")
    r.add(box((0.24, 0.11, 0.30), (0, 0, 1.35), "red", "LL_Gloss", r=0.014), ll.tube("tab", [(-0.05, -0.09, 1.35), (-0.05, -0.09, 1.27)], 0.012, "white", sides=4), ll.tube("tab", [(0.05, -0.09, 1.35), (0.05, -0.09, 1.27)], 0.012, "white", sides=4), wall="r", u=2.10)
    r.add(box((0.52, 0.30, 0.62), (0, 0, 0), "loop_yellow", "LL_Gloss", r=0.02), K.decal("lid", K.rrect(-0.20, 0.44, 0.20, 0.56, 0.03, 2), (0, -0.3015, 0), "charcoal"), wall="r", u=2.10)
    r.add(K.place(A.clock(0.15, "teal", (10, 8)), (0, 0, 2.52)), wall="b", u=2.75)
    r.add(K.place(A.framed(0.66, 0.50, "leaf", "timber"), (0, 0, 1.72)), wall="b", u=2.75)
    return r.finish()


# ---------------------------------------------------------------- 9. lecture hall

TIERS = ((-1.62, -0.78, 0.16), (-2.50, -1.62, 0.32))          # front to back: y from, y to, height above the floor


@room_asset("SM_Set_LectureHall", views=[(0, 0.50, 1.18), (-30, 0.55, 1.12), (26, 0, 1.75, (0.2, 0.6, 1.55), 2.0)], extra={"tiers": [{"y": [a, b], "z": round(0.25 + z, 3)} for a, b, z in TIERS]})
def lecture_hall():
    r = Room("SM_Set_LectureHall", inside=ll.mix("timber", "cream", 0.62), outside=ll.mix("plum", "cream", 0.55), skirt=ll.mix("bark_dark", "charcoal", 0.3))
    rng = r.rng
    stage, carpet = ll.mix("timber", "terracotta", 0.12), ll.mix("plum", "navy", 0.45)
    r.boards(stage, 0.16, 1.5, 0.05)
    # two shallow tiers rise towards the viewer; steps in the aisles, a brass nosing and small lights along every edge
    y_top = TIERS[0][1]
    for y0, y1, z in TIERS:
        o = K.slab("tier", (W, y1 - y0, z), (0, (y0 + y1) / 2, 0), K.vary(carpet, 0.03, rng), r=0)
        S.drop(o, lambda c, n: n.z < -0.9 or abs(n.x) > 0.9 or (n.y < -0.9 and z < 0.3))
        K.slice_at(o, "x", (-2.9, -1.4, 0.0, 1.4, 2.9))
        ll.paint(o, CUT, where=lambda c, n: n.y < -0.9)
        ll.paint(o, ll.mix("timber", "bark", 0.35), where=lambda c, n: n.y > 0.9)
        r.add(o, K.slab("nosing", (W, 0.045, 0.014), (0, y1 - 0.020, z - 0.006), ll.mix("loop_yellow", "timber", 0.35), "LL_Metal", r=0.004))
        for k in range(9):
            r.add(K.place(K.decal("steplight", K.rrect(-0.06, 0, 0.06, 0.018, 0.008, 1), (0, 0, 0), LAMP, mat="LL_Emit"), (-3.0 + k * 0.75, y1 + 0.0015, z - 0.07), (0, 0, 180)))
    for x in (-3.05, 3.05):
        for y0, y1, z in TIERS:
            o = K.slab("halfstep", (0.90, 0.30, 0.08), (x, y1 + 0.15, z - 0.16), K.vary(carpet, 0.03, rng), r=0.006)
            r.add(S.drop(o, lambda c, n: n.z < -0.9 or n.y < -0.9), K.decal("edge", K.rrect(x - 0.45, y1 + 0.265, x + 0.45, y1 + 0.295, 0), (0, 0, z - 0.078), ll.mix("loop_yellow", "timber", 0.35), (0, 0, 0)))

    # the projection screen, and warm timber slats either side
    p = [box((4.55, 0.13, 0.15), (0, 0, 2.86), "charcoal", "LL_Gloss", r=0.02), box((4.44, 0.030, 2.05), (0, -0.02, 0.80), "charcoal", r=0.008), box((4.44, 0.05, 0.035), (0, -0.02, 0.775), "charcoal", "LL_Gloss", r=0.008)]
    for s in (-1, 1):
        back = K.rrect(s * 2.92 - 0.55, 0.12, s * 2.92 + 0.55, 2.98, 0)
        p.append(K.decal("slatback", back, (0, -0.004, 0), ll.mix("bark_dark", "charcoal", 0.45)))
        for k in range(12):
            p.append(board((0.050, 0.045, 2.86), (s * 2.92 - 0.50 + k * 0.0910, 0, 0.12), K.vary(ll.mix("timber", "terracotta", 0.10), 0.07, rng)))
        p += [box((0.26, 0.22, 0.62), (s * 2.92, -0.05, 1.95), "charcoal", "LL_Gloss", r=0.02), K.decal("cone", K.circle(0.095, 14, (s * 2.92, 2.12)), (0, -0.2715, 0), ll.mix("charcoal", "steel", 0.35)), K.decal("cone", K.circle(0.035, 9, (s * 2.92, 2.12)), (0, -0.2730, 0), "charcoal"), K.decal("cone", K.circle(0.052, 11, (s * 2.92, 2.40)), (0, -0.2715, 0), ll.mix("charcoal", "steel", 0.35))]
    r.add(p, wall="b")
    r.move([K.screen("screen", 4.30, 1.94, (0, -0.0515, 1.82), color=ll.mix("white", "sky", 0.15))], "screen", (0, -0.0515, 1.82), "b")

    # side walls: fabric panels in a slow rhythm, with uplighters between
    tones = ("coral", "terracotta", ll.mix("coral", "loop_yellow", 0.35), ll.mix("plum", "coral", 0.45))
    for wall, sg in (("l", 1), ("r", -1)):
        for k, y in enumerate((-1.90, -1.05, 1.98)):
            if k == 2:
                hh, zz = 1.95, 0.70
            else:
                hh, zz = 1.95, 0.70
            r.add(K.plate("panel", K.rrect(-0.38, 0, 0.38, hh, 0.03, 2), 0.0, 0.045, ll.mix(tones[(k + (sg < 0)) % 4], "cream", 0.18), "LL_Cloth", r=0.012, rot=(90, 0, 0), at=(sg * y, 0, zz)), wall=wall)
        for y in (-1.475, 1.45):
            r.add(K.lathe("uplight", [(0.02, -0.16), (0.055, -0.10), (0.075, 0.06), (0.066, 0.06), (0, 0.02)], (sg * y, -0.085, 1.95), "charcoal", "LL_Gloss", sides=9), K.lathe("glow", [(0.064, 0), (0, 0)], (sg * y, -0.085, 2.005), LAMP, "LL_Emit", sides=9), box((0.05, 0.05, 0.05), (sg * y, 0, 1.92), "charcoal", r=0), wall=wall)
    r.door("l", 0.62, 1.10, 2.12, color=ll.mix("plum", "bark", 0.35), frame=ll.mix("timber", "bark", 0.4), vision="slot", hinge=1)
    # the running figure over the way out
    sign = A.Layers()
    sign.add(K.rrect(-0.26, -0.10, 0.26, 0.10, 0.015, 2), "leaf", "LL_Emit").add(K.circle(0.020, 9, (-0.055, 0.060)), "white", "LL_Emit").line([(-0.075, 0.030), (-0.095, -0.015), (-0.140, -0.060)], 0.024, "white").line([(-0.095, -0.012), (-0.050, -0.030), (-0.055, -0.080)], 0.022, "white", same=True).line([(-0.120, 0.005), (-0.080, 0.032), (-0.030, 0.010)], 0.016, "white")
    sign.add([(0.06, -0.018), (0.14, -0.018), (0.14, -0.045), (0.21, 0.0), (0.14, 0.045), (0.14, 0.018), (0.06, 0.018)], "white")
    r.add(box((0.56, 0.05, 0.22), (0, 0, 2.29), "white", "LL_Gloss", r=0.012), K.place(sign.join("exit"), (0, -0.0515, 2.40)), wall="l", u=0.62)
    r.add(K.place(A.clock(0.17, "charcoal", (2, 0)), (0, 0, 2.42)), wall="r", u=-0.62)
    r.add(K.place(A.framed(0.95, 0.70, "hills", "timber", 0.05), (0, 0, 1.55)), wall="r", u=-0.62)
    r.add(socket(-0.62, 0.35), wall="r")
    return r.finish()


# ---------------------------------------------------------------- 10. library

@room_asset("SM_Set_Library")
def library():
    r = Room("SM_Set_Library", inside=ll.mix("cream", "white", 0.15), outside=ll.mix("terracotta", "cream", 0.58), skirt=ll.mix("timber_dark", "bark", 0.4))
    rng = r.rng
    base = ll.mix("loop_green", "sage", 0.45)
    r.tiles(0.5, 0.5, lambda i, j, g: K.vary(ll.mix(base, "cream", 0.10 if (i + j) % 2 else 0.17), 0.03, g))
    r.add(K.ribbon("border", K.rrect(-3.12, -2.12, 3.12, 1.78, 0.10, 3), 0.07, (0, 0, 0.003), ll.mix("sun", "cream", 0.25), (0, 0, 0), closed=True))
    tone, dark = ll.mix("timber", "terracotta", 0.10), ll.mix("timber_dark", "bark", 0.25)

    # a wall of books, floor to ceiling, either side of the reading niche
    depth, top = 0.36, 2.96
    for s in (-1, 1):
        w = 2.36
        cx = s * (W / 2 - w / 2)
        heights = [0, 0.42, 0.79, 1.16, 1.53, 1.90, 2.27, 2.62]
        p, cells = case(w, top, depth, 2, 8, tone, ll.mix(dark, "bark", 0.3), x=cx, heights=heights, base=0.07)
        thick = (0.056, 0.108)
        for k, row in enumerate(cells):
            for i, (x0, x1, z0, z1) in enumerate(row):
                pick = (k * 2 + i + (s > 0)) % 7
                room = z1 - z0 - 0.03
                if pick == 3:
                    cut = x0 + (x1 - x0) * 0.52
                    p.append(A.book_run(x0 + 0.01, cut, z0, depth - 0.07, rng, h=(0.20, 0.31), w=thick, room=room))
                    p.append(F.books_flat(((cut + x1) / 2 + 0.02, -0.19, z0), rng.sample(A.KINDS and ("coral", "sea", "loop_yellow", "sage", "navy", "plum"), 3), 0.24, 0.24, 90, seed=k))
                elif pick == 5:
                    q = x1 - (x1 - x0) * 0.62
                    p.append(A.book_run(q, x1 - 0.01, z0, depth - 0.07, rng, h=(0.20, 0.31), w=thick, room=room))
                    if k in (2, 4):
                        p.append(A.pot_plant(((x0 + q) / 2, -0.19, z0), 0.28, "terracotta", "trailing", k))
                    else:
                        p.append(K.lathe("globe", [(0.05, 0), (0.05, 0.012), (0.012, 0.02), (0.012, 0.05), (0.075, 0.085), (0.095, 0.14), (0.075, 0.195), (0, 0.232)], ((x0 + q) / 2, -0.19, z0), "sea", "LL_Gloss", sides=10, colors=["bark_dark"] * 3 + ["sea", ll.mix("sea", "leaf", 0.6), "sea", "white"]))
                else:
                    p.append(A.book_run(x0 + 0.01, x1 - 0.01 - (0.10 if pick == 1 else 0), z0, depth - 0.07, rng, h=(0.20, 0.31), w=thick, room=room))
        r.add(p, wall="b")
    # rolling ladder on its brass rail
    brass = ll.mix("orange", "sun", 0.40)
    r.add(ll.tube("rail", [(1.16, 2.5 - depth - 0.05, 2.52), (3.44, 2.5 - depth - 0.05, 2.52)], 0.013, brass, "LL_Metal", sides=6))
    y_top, y_foot = 2.5 - depth - 0.075, 2.5 - depth - 0.62
    for x in (2.36, 2.80):
        r.add(K.pipe("stile", [(x, y_foot, 0.06), (x, y_top, 2.60)], 0.023, "timber_dark", "LL_Gloss", 6))
        r.add(K.lathe("wheel", [(0.055, -0.014), (0.055, 0.014), (0, 0.014)], (x, y_foot, 0.055), "charcoal", "LL_Gloss", sides=9, rot=(0, 90, 0)), ll.tube("hook", [(x, y_top, 2.56), (x, y_top + 0.01, 2.60), (x, y_top + 0.03, 2.55)], 0.010, brass, "LL_Metal", sides=4))
    for k in range(1, 8):
        t = k / 8
        r.add(K.slab("rung", (0.44, 0.085, 0.024), (2.58, y_foot + (y_top - y_foot) * t, 0.06 + 2.54 * t), "timber", r=0))

    # reading niche: an arched nook lined in warm felt, with a round window and a lamp
    nx, sill, spring = 1.10, 0.44, 1.42
    arch = [(-nx, sill), (nx, sill), (nx, spring)] + [(nx * math.cos(math.pi * k / 12), spring + 0.86 * math.sin(math.pi * k / 12)) for k in range(1, 12)] + [(-nx, spring)]
    r.holes["b"].append(K.ccw(arch))
    face = K.plate("facing", K.rrect(-1.14, 0.0, 1.14, top, 0), 0, 0.03, tone, r=0.004, holes=[K.offset_loop(K.ccw(arch), 0.004)], rot=(90, 0, 0), at=(0, -depth + 0.03, 0))
    r.add(face, S.trim(K.ccw(arch), 0.05, -0.012, -depth - 0.016, -depth + 0.10, dark, both=False), wall="b")
    y_in = T + 0.17
    felt = ll.mix("coral", "terracotta", 0.35)
    ring = K.offset_loop(K.ccw(arch), -0.014)
    n = len(ring)
    vs = [(x, -depth + 0.02, z) for x, z in ring] + [(x, y_in, z) for x, z in ring]
    shell = ll.mesh("felt", vs, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], felt, "LL_Cloth", smooth=True)
    r.add(shell, wall="b")
    win = K.circle(0.36, 20, (0, 1.42))
    r.add(K.decal("nicheback", ring, (0, y_in, 0), ll.mix(felt, "loop_yellow", 0.25), mat="LL_Cloth", holes=[win]), S.trim(K.ccw(win), 0.045, -0.02, y_in - 0.02, y_in + 0.05, "loop_cream"), K.double(K.decal("pane", K.offset_loop(K.ccw(win), -0.015), (0, y_in + 0.02, 0), F.GLASS, mat="LL_GlassClear")), K.slab("bar", (0.022, 0.03, 0.72), (0, y_in + 0.02, 1.06), "loop_cream", "LL_Gloss", r=0), K.slab("bar", (0.72, 0.03, 0.022), (0, y_in + 0.02, 1.409), "loop_cream", "LL_Gloss", r=0), wall="b")
    out = K.offset_loop(ring, 0.05)
    m = len(out)
    outer = [(x, T, z) for x, z in out] + [(x, y_in + 0.05, z) for x, z in out]
    r.add(ll.mesh("pod", outer, [((k + 1) % m, k, m + k, m + (k + 1) % m) for k in range(m)], r.outside, smooth=True), K.place(K.decal("podback", [(-x, z) for x, z in out], (0, 0, 0), r.outside, (90, 0, 180), holes=[[(-x, z) for x, z in win]]), (0, y_in + 0.05, 0)), wall="b")
    r.add(K.slab("seat", (2.16, depth + y_in - 0.05, 0.13), (0, (y_in - depth) / 2 - 0.01, sill), ll.mix("teal", "loop_green", 0.4), "LL_Cloth", r=0.045), F.pillow((-0.78, 0.02, sill + 0.30), "loop_yellow", 0.42, (62, 0, 38)), F.pillow((0.80, 0.04, sill + 0.29), ll.mix("lilac", "white", 0.2), 0.40, (62, 0, -36)), F.pillow((0.48, 0.10, sill + 0.27), "coral", 0.34, (66, 0, -14)), F.books_flat((-0.25, -0.16, sill + 0.13), ("sea", "loop_yellow", "coral"), 0.19, 0.26, 14), wall="b")
    r.add(ll.tube("cord", [(0.62, -0.08, 2.05), (0.62, -0.08, 1.86)], 0.006, "charcoal", sides=4, caps=False), K.lathe("shade", [(0.105, 0), (0.095, 0.03), (0.035, 0.115), (0, 0.12)], (0.62, -0.08, 1.75), "loop_yellow", "LL_Gloss", sides=12), wall="b")
    glow = K.lathe("glow", [(0.10, 0.006), (0, 0.006)], (0.62, -0.08, 1.75), LAMP, "LL_Emit", sides=12)
    glow.data.flip_normals()
    r.add(glow, wall="b")
    drawer = [box((1.06, 0.02, 0.30), (s * 0.55, -depth + 0.0, 0.08), tone, r=0.006) for s in (-1, 1)] + [ll.tube("pull", [(s * 0.55 - 0.10, -depth - 0.045, 0.25), (s * 0.55 + 0.10, -depth - 0.045, 0.25)], 0.008, brass, "LL_Metal", sides=5) for s in (-1, 1)]
    r.add(drawer, wall="b")

    # left: tall window and a low shelf of new arrivals, face out
    r.window("l", 0.45, 1.05, 2.30, 1.60, cols=3, transom=2.10, frame="timber")
    p, cells = case(2.50, 0.82, 0.32, 5, 2, tone, ll.mix(dark, "bark", 0.3), x=0.45)
    covers = ("coral", "sea", "loop_yellow", "plum", "sage", "teal", "orange", "navy", "pink", "leaf")
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            c = covers[(i + k * 5) % 10]
            l = A.Layers()
            l.add(K.rrect(-0.11, 0, 0.11, 0.29, 0.004, 1), c)
            l.add((K.circle(0.055, 12, (0, 0.17)), A.star(0.065, 5, 0.45, (0, 0.17)), A.leaf(0.15, 0.08, (0, 0.09)), [(-0.06, 0.12), (0.06, 0.12), (0, 0.22)], K.rrect(-0.055, 0.12, 0.055, 0.22, 0.02, 2))[(i + k) % 5], ll.mix(c, "loop_cream", 0.72)).add(K.rrect(-0.07, 0.045, 0.07, 0.057, 0), ll.mix(c, "loop_cream", 0.72), same=True)
            bk = [K.place(l.join("cover"), (0, -0.026, 0)), K.slab("block", (0.21, 0.024, 0.285), (0, -0.012, 0.0), WHITEPAGE, r=0)]
            p.append(K.place(ll.join("faceout", bk), ((x0 + x1) / 2, -0.17, z0), (-12, 0, 0)))
    p += [A.pot_plant((-0.62, -0.16, 0.82), 0.40, "coral", "fern", 2), F.books_flat((1.35, -0.17, 0.82), ("navy", "loop_yellow", "sage", "coral"), 0.20, 0.27, 20)]
    r.add(p, wall="l")
    r.door("l", -1.62, 0.96, 2.10, color=ll.mix("timber_dark", "terracotta", 0.2), frame=dark, vision="half")

    # right: a display rail of picture books and a map of the island's green heart
    p = []
    for k, z in enumerate((0.55, 1.05, 1.55)):
        p.append(box((2.05, 0.11, 0.030), (0, 0, z), tone, r=0.006, bottom=False))
        p.append(box((2.05, 0.014, 0.060), (0, -0.105, z + 0.02), tone, r=0.004))
        for i in range(6):
            c = covers[(i * 3 + k * 4 + 1) % 10]
            l = A.Layers()
            l.add(K.rrect(-0.135, 0, 0.135, 0.33, 0.005, 1), K.vary(c, 0.05, rng))
            shape = (K.circle(0.075, 12, (0, 0.19)), A.leaf(0.20, 0.11, (0, 0.08)), A.star(0.085, 5, 0.45, (0, 0.19)), [(-0.09, 0.10), (0.09, 0.10), (0.03, 0.24), (-0.05, 0.19)])[(i + k) % 4]
            l.add(shape, ll.mix(c, "loop_cream", 0.75))
            p.append(K.place(l.join("cover"), (-0.84 + i * 0.336, -0.062, z + 0.032), (-9, 0, 0)))
    r.add(p, wall="r", u=0.15)
    r.add(K.place(A.framed(1.30, 0.62, "hills", "timber", 0.05), (0, 0, 2.45)), wall="r", u=0.15)
    r.add(box((0.80, 0.46, 0.05), (0, 0, 0.98), tone, r=0.010, bottom=False), box((0.06, 0.40, 0.98), (0.35, 0, 0), dark, r=0.006), box((0.06, 0.40, 0.98), (-0.35, 0, 0), dark, r=0.006), K.place(K.plate("kiosk", K.rrect(-0.20, 0, 0.20, 0.27, 0.015, 2), 0, 0.02, "charcoal", "LL_Gloss", r=0.005, rot=(68, 0, 0)), (0, -0.24, 1.04)), K.place(K.decal("kioskglow", K.rrect(-0.18, 0.02, 0.18, 0.25, 0.008, 1), (0, 0, 0.0212), ll.mix("sky", "white", 0.4), (0, 0, 0), "LL_Emit"), (0, -0.24, 1.04), (68, 0, 0)), wall="r", u=1.78)
    r.add(A.pot_plant((3.12, 1.62, 0), 1.10, ll.mix("teal", "white", 0.2), "broad", 21))
    return r.finish()


WHITEPAGE = ll.mix("white", "cream", 0.5)
