"""The campus coffee cart. Registered by kit_school.py."""
import math

import kit_art as A
import kit_util as K
import ll
from kit_school_early import done
from kit_school_furniture import OAK
from kit_school_tech import DARK
from kit_school_work import BRASS
from mathutils import Vector


def cart_wheel(at, r):
    """A spoked wheel facing -Y."""
    p = [K.lathe("tyre", [(r * 0.86, 0), (r, 0.004), (r, 0.030), (r * 0.86, 0.034), (r * 0.82, 0.017), (r * 0.86, 0)], color="charcoal", mat="LL_Gloss", sides=20, angle=45, colors=["charcoal", "charcoal", "charcoal", "loop_yellow", "loop_yellow"]), K.lathe("hub", [(r * 0.17, 0), (r * 0.17, 0.036), (r * 0.09, 0.044), (0, 0.045)], color="loop_yellow", mat="LL_Gloss", sides=10)]
    p += [K.place(K.slab("spoke", (r * 0.70, 0.022, 0.014), (r * 0.48, 0, 0.010), "loop_yellow", "LL_Gloss", r=0), (0, 0, 0), (0, 0, 45 * k)) for k in range(8)]
    return K.place(ll.join("wheel", p), at, (90, 0, 0))


@K.asset("school", "SM_CoffeeCart", views=[(26, 0.18, 1.12), (0, 0.08, 1.7, (0, 0, 1.25)), (205, 0.22, 1.12)], ao_distance=0.4, extra={"top_z": 0.96, "stand": [[-0.10, 0.78, 0]], "sign": {"centre": [0.585, 0.268, 1.56], "size": [0.38, 0.50], "faces": ["-y"]}})
def coffee_cart():
    """A pedal of kopi for everyone: striped awning, coral machine, cakes under glass, and the board left blank for today's news."""
    green, cream, w, d, h = "loop_green", "loop_cream", 1.62, 0.64, 0.96
    f = -d / 2
    p = [K.slab("body", (w, d, 0.665), (0, 0, 0.260), green, "LL_Gloss", r=0.022, seg=2, cuts=(0.2, 0.8)), K.slab("belt", (w + 0.012, d + 0.012, 0.030), (0, 0, 0.852), "loop_yellow", "LL_Gloss", r=0.006), K.plate("counter", K.rrect(-w / 2 - 0.05, f - 0.05, w / 2 + 0.05, -f + 0.05, 0.05, 4), h - 0.038, h, OAK, r=0.010, seg=2)]
    p += [K.decal("groove", K.rrect(x - 0.0035, 0.300, x + 0.0035, 0.840, 0), (0, f - 0.0008, 0), K.dim(green, 0.58)) for x in [-0.72 + 0.12 * k for k in range(13)]]
    badge = A.Layers()                                     # a cup with a curl of steam, in place of a name
    badge.add(K.circle(0.150, 28), cream, "LL_Gloss").add(K.circle(0.132, 28), green, "LL_Gloss")
    badge.add([(-0.058, 0.004), (0.058, 0.004), (0.044, -0.062), (0.026, -0.076), (-0.026, -0.076), (-0.044, -0.062)], cream).add(K.rrect(-0.078, -0.096, 0.078, -0.084, 0.006, 2), cream, same=True)
    badge.line([(0.052, -0.010), (0.078, -0.012), (0.082, -0.034), (0.066, -0.050), (0.048, -0.048)], 0.011, cream, same=True)
    for x in (-0.026, 0.004, 0.034):
        badge.line([(x, 0.020), (x + 0.010, 0.040), (x - 0.006, 0.060), (x + 0.006, 0.082)], 0.0085, "loop_yellow", same=x > -0.02)
    p.append(K.place(badge.join("badge"), (0, f - 0.0010, 0.585)))
    p += [cart_wheel((s * 0.50, f - 0.012, 0.235), 0.235) for s in (-1, 1)] + [cart_wheel((s * 0.50, -f + 0.046, 0.235), 0.235) for s in (-1, 1)] + [ll.tube("axle", [(s * 0.50, f - 0.02, 0.235), (s * 0.50, -f + 0.02, 0.235)], 0.020, DARK, "LL_Metal", sides=8) for s in (-1, 1)]
    p += [K.pipe("push", [(w / 2 - 0.02, y, 0.74), (w / 2 + 0.20, y, 0.80)], 0.013, "steel", "LL_Metal", 7) for y in (-0.22, 0.22)] + [ll.tube("grip", [(w / 2 + 0.20, -0.25, 0.80), (w / 2 + 0.20, 0.25, 0.80)], 0.017, OAK, sides=8)]
    # behind the counter: two open shelves
    for x in (-0.40, 0.40):
        p.append(K.decal("niche", K.rrect(x - 0.33, 0.33, x + 0.33, 0.80, 0.02, 2), (0, -f + 0.0010, 0), K.dim(green, 0.35), (90, 0, 180)))
        p.append(K.slab("ledge", (0.66, 0.05, 0.016), (x, -f + 0.024, 0.56), OAK, r=0.004))
    # posts and awning
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(ll.tube("post", [(sx * (w / 2 - 0.04), sy * (d / 2 - 0.045), h - 0.01), (sx * (w / 2 - 0.04), sy * (d / 2 - 0.045), 2.13 if sy < 0 else 2.19)], 0.015, cream, "LL_Gloss", sides=8, caps=False))
    n, x0, prof = 12, -w / 2 - 0.12, [(0.46, 2.105), (0.30, 2.225), (0.05, 2.265), (-0.30, 2.165), (-0.58, 2.050)]
    step = -2 * x0 / n
    vs, fs, tones = [], [], ["coral" if k % 2 else cream for k in range(n)]
    for k in range(n):
        b = len(vs)
        for x in (x0 + step * k, x0 + step * (k + 1)):
            vs += [(x, y, z) for y, z in prof]
        m = len(prof)
        fs += [(b + i, b + i + 1, b + m + i + 1, b + m + i) for i in range(m - 1)]
    top = ll.mesh("awning", vs, fs, cream, "LL_Cloth", smooth=True)
    if top.data.polygons[2].normal.z < 0:
        top.data.flip_normals()
    ll.paint(top, "coral", where=lambda c, q: int((c.x - x0) / step) % 2 == 1)
    p.append(top)
    for y, z, turn in ((-0.58, 2.050, 0), (0.46, 2.105, 180)):
        for k in range(n):
            a, r = x0 + step * (k + 0.5), step / 2
            q = [(a - r, z), (a - r, z - 0.055)] + [(a - r * math.cos(t), z - 0.055 - r * 0.75 * math.sin(t)) for t in (math.pi * i / 6 for i in range(1, 6))] + [(a + r, z - 0.055), (a + r, z)]
            p.append(K.place(K.decal("valance", [(u if turn == 0 else -u, v) for u, v in q], (0, 0, 0), tones[k], mat="LL_Cloth"), (0, y, 0), (0, 0, turn)))
    p += [ll.tube("rib", [(s * (w / 2 - 0.04), 0.44, 2.09), (s * (w / 2 - 0.04), 0.28, 2.205), (s * (w / 2 - 0.04), 0.05, 2.248), (s * (w / 2 - 0.04), -0.28, 2.155), (s * (w / 2 - 0.04), -0.56, 2.040)], 0.010, "steel", "LL_Metal", sides=5) for s in (-1, 1)]
    wire = [(x, -0.40, 1.955 - 0.045 * math.sin(math.pi * ((x + 0.8) / 1.6 * 3 % 1))) for x in [-0.78 + 0.13 * k for k in range(13)]]
    p.append(ll.tube("fairy_wire", wire, 0.0032, "charcoal", sides=3))
    p += [ll.sphere("fairy_light", 0.018, (x, y, z - 0.020), ll.mix("sun", "white", 0.35), "LL_Emit", detail=1) for x, y, z in wire[1::2]]
    # today's board, blank, hung from a rail between the back posts
    p.append(ll.tube("board_rail", [(-(w / 2 - 0.04), d / 2 - 0.045, 2.00), (w / 2 - 0.04, d / 2 - 0.045, 2.00)], 0.010, "steel", "LL_Metal", sides=6, caps=False))
    p += [ll.tube("board_cord", [(0.585 + s * 0.15, d / 2 - 0.045, 2.00), (0.585 + s * 0.15, 0.280, 1.825)], 0.0045, "charcoal", sides=4, caps=False) for s in (-1, 1)]
    p += [K.slab("menu", (0.42, 0.022, 0.54), (0.585, 0.280, 1.29), OAK, r=0.006), K.slab("menu_face", (0.38, 0.006, 0.50), (0.585, 0.2690, 1.31), ll.mix("charcoal", "teal", 0.18), r=0)]
    # the machine
    mx, z = -0.42, h
    red = "coral"
    p += [K.slab("machine", (0.50, 0.30, 0.235), (mx, -0.02, z + 0.085), red, "LL_Gloss", r=0.030, seg=2), K.slab("machine_base", (0.52, 0.42, 0.060), (mx, 0.03, z + 0.022), DARK, "LL_Gloss", r=0.012), K.slab("drip", (0.44, 0.17, 0.010), (mx, 0.145, z + 0.082), "steel", "LL_Metal", r=0.002), K.slab("cup_tray", (0.48, 0.28, 0.012), (mx, -0.02, z + 0.320), "steel", "LL_Metal", r=0.003), K.slab("trim", (0.504, 0.304, 0.012), (mx, -0.02, z + 0.140), cream, "LL_Gloss", r=0.002)]
    p += [K.lathe("foot", [(0.018, 0), (0.014, 0.024)], (mx + sx * 0.22, 0.03 + sy * 0.17, z), "charcoal", sides=8) for sx in (-1, 1) for sy in (-1, 1)] + [ll.tube("rail", [(mx - 0.23, -0.155, z + 0.365), (mx + 0.23, -0.155, z + 0.365)], 0.005, BRASS, "LL_Metal", sides=5)] + [ll.tube("rail_post", [(mx + s * 0.22, -0.155, z + 0.328), (mx + s * 0.22, -0.155, z + 0.365)], 0.005, BRASS, "LL_Metal", sides=5, caps=False) for s in (-1, 1)]
    for s in (-1, 1):                                      # two groups, each with its handle
        x = mx + s * 0.105
        p += [K.slab("brew", (0.075, 0.090, 0.050), (x, 0.165, z + 0.225), "steel", "LL_Metal", r=0.010), K.lathe("group", [(0.034, 0), (0.036, 0.006), (0.036, 0.030), (0, 0.030)], (x, 0.180, z + 0.196), "steel", "LL_Metal", sides=12), ll.tube("handle", [(x, 0.205, z + 0.206), (x + s * 0.01, 0.310, z + 0.196)], [0.009, 0.012], DARK, "LL_Gloss", sides=8), ll.tube("wand", K.spline([(mx + s * 0.215, 0.120, z + 0.230), (mx + s * 0.225, 0.175, z + 0.215), (mx + s * 0.222, 0.185, z + 0.110)], 2), 0.0055, "steel", "LL_Metal", sides=5)]

    def cup(at, c, r=0.034, hh=0.052):
        return K.lathe("cup", [(r * 0.62, 0), (r * 0.95, hh * 0.6), (r, hh), (r * 0.88, hh), (0, hh * 0.35)], at, c, "LL_Gloss", sides=10)
    for k, (dx, dy) in enumerate(((-0.18, -0.08), (-0.10, -0.08), (-0.02, -0.08), (0.06, -0.08), (0.14, -0.08), (-0.15, 0.0), (-0.06, 0.01), (0.03, 0.0), (0.12, 0.01))):
        p.append(cup((mx + dx, dy, z + 0.332), (cream, "mint", "loop_yellow", cream, "sky")[k % 5]))
        if k in (0, 2, 3):
            p.append(cup((mx + dx, dy, z + 0.384), (cream, "coral", "mint")[k % 3]))
    # grinder, take-away cups, jars
    gx = -0.045
    p += [K.slab("grinder", (0.115, 0.17, 0.225), (gx, 0.04, z), DARK, "LL_Gloss", r=0.018), K.lathe("hopper", [(0.030, 0), (0.060, 0.075), (0.062, 0.135), (0.056, 0.140), (0, 0.142)], (gx, 0.03, z + 0.222), ll.mix("bark_dark", "bark", 0.4), "LL_Gloss", sides=14, colors=["bark_dark", "bark_dark", cream, cream]), K.lathe("spout", [(0.012, 0), (0.026, 0.040)], (gx, 0.150, z + 0.120), "steel", "LL_Metal", sides=8)]
    for k, (x, y, count) in enumerate(((0.105, 0.12, 6), (0.185, 0.13, 4))):
        p.append(K.lathe("paper_cup", [(0.027, 0), (0.037, 0.095)] + [q for i in range(count) for q in ((0.040, 0.096 + 0.014 * i), (0.0375, 0.106 + 0.014 * i))] + [(0, 0.1 + 0.014 * count)], (x, y, z), ("teal", cream)[k], "LL_Paint", sides=10, colors=["teal" if k == 0 else cream] + [cream] * (2 * count + 1)))
    for x, y, c in ((0.110, -0.10, "loop_yellow"), (0.205, -0.07, "sage")):
        p += [K.lathe("jar", [(0.040, 0), (0.045, 0.010), (0.045, 0.095), (0.036, 0.108)], (x, y, z), c, "LL_Gloss", sides=14, colors=[c, c, cream]), K.lathe("jar_lid", [(0.040, 0), (0.042, 0.005), (0.040, 0.020), (0.012, 0.024), (0.012, 0.036), (0, 0.040)], (x, y, z + 0.106), OAK, sides=14)]
    # cakes under glass
    cx, cy = 0.50, -0.055
    p.append(K.lathe("stand", [(0.075, 0), (0.078, 0.006), (0.020, 0.016), (0.018, 0.070), (0.150, 0.084), (0.162, 0.096), (0.150, 0.098), (0, 0.096)], (cx, cy, z), cream, "LL_Gloss", sides=24))
    zc = z + 0.0965
    for k in range(6):                                     # red tortoise cakes on banana leaf, and golden curry puffs
        a = math.tau * k / 6 + 0.3
        x, y = cx + 0.092 * math.cos(a), cy + 0.092 * math.sin(a)
        if k % 2:
            p += [K.place(K.plate("leaf", A.leaf(0.085, 0.056, (0, -0.0425)), 0, 0.0015, "leaf", r=0), (x, y, zc + 0.0005), (0, 0, k * 60)), K.stack("cake", K.circle(0.026, 12, (0, 0), 0.033), [(0.002, 0.0), (0.0, 0.006), (0.006, 0.016), (0.016, 0.021)], ll.mix("red", "coral", 0.25), "LL_Gloss", (x, y, zc + 0.002), (0, 0, k * 60), angle=75)]
        else:
            o = K.stack("puff", [(0.038 * math.cos(t), 0.034 * math.sin(t) - 0.010) for t in (math.pi * i / 8 for i in range(9))], [(0.003, 0.0), (0.0, 0.004), (0.006, 0.014), (0.013, 0.019)], ll.mix("orange", "timber", 0.45), "LL_Paint", (x, y, zc), (0, 0, math.degrees(a) - 90), angle=75)
            p.append(o)
    p += [K.stack("cake", K.circle(0.028, 12), [(0.002, 0.0), (0.0, 0.006), (0.0, 0.022), (0.006, 0.028)], "mint", "LL_Gloss", (cx, cy, zc), angle=60), ll.sphere("cherry", 0.008, (cx, cy, zc + 0.033), "red", "LL_Gloss", detail=1)]
    p.append(ll.sphere("dome_knob", 0.013, (cx, cy, zc + 0.158), BRASS, "LL_Metal", detail=1))
    p.append(A.pot_plant((0.72, 0.12, z), 0.24, "loop_yellow", "trailing", 14))
    body = done("SM_CoffeeCart", p, 0.90, 1.04)
    dome = K.lathe("dome", [(0.140, 0.0), (0.143, 0.040), (0.134, 0.082), (0.104, 0.120), (0.058, 0.143), (0, 0.150)], (cx, cy, zc + 0.001), ll.mix("glass", "white", 0.6), "LL_GlassClear", sides=24, angle=80)
    return ll.join("SM_CoffeeCart", [body, dome])
