"""Places to sit, eat and meet: benches, hawker furniture, the void-deck chess table, kiosk and planters. Registered by kit_street.py."""
import math
import random

import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
from kit_street import STEEL, STEEL_DARK, STEEL_LIGHT, base_plate, post
from kit_street_road import CONCRETE, LAMP, RAIL_GREEN, bars
from mathutils import Matrix, Vector, noise

VIEWS = [(30, 0.42, 1.15), (208, 0.35, 1.15)]


def flecks(o, chips, amount=0.12, size=0.045, seed=1):
    """Terrazzo in vertex colour: every face shifts a little towards one of the chip colours."""
    rng = random.Random(seed)
    at = o.data.color_attributes["Color"]
    tones = [ll.rgb(c) for c in chips]
    for p in o.data.polygons:
        c, k = rng.choice(tones), rng.uniform(0, amount)
        for li in p.loop_indices:
            q = at.data[li].color
            at.data[li].color = (*[a * (1 - k) + b * k for a, b in zip(q[:3], c)], q[3])
    return o


def chips_on(r, z, count, tones, rng, at=(0, 0), size=(0.007, 0.016)):
    """Loose terrazzo chips on a round top."""
    from kit_sets import chip_scatter

    def where(g):
        q, a = (r - 0.03) * math.sqrt(g.random()), g.random() * math.tau
        return at[0] + q * math.cos(a), at[1] + q * math.sin(a)
    return chip_scatter(count, where, tones, size, z, rng)


# ---------------------------------------------------------------- everyday furniture

@K.asset("street", "SM_Bench", views=VIEWS, ao_distance=0.4, extra={"seat_z": 0.42, "seats": [[-0.42, -0.05, 0.42, 0], [0.42, -0.05, 0.42, 0]]})
def bench():
    """A park bench: warm slats on bent steel frames, with a middle armrest to help you up."""
    p, rng = [], random.Random(3)
    c = ll.mix("charcoal", "loop_green", 0.35)
    # side view (y, z): the sitter faces -Y
    seat = [(-0.225, 0.430), (-0.135, 0.418), (-0.045, 0.410), (0.045, 0.406), (0.135, 0.408)]
    back = [(0.215, 0.500, 78), (0.238, 0.610, 78), (0.262, 0.720, 78), (0.285, 0.825, 78)]
    for y, z in seat:
        p.append(K.slab("slat", (1.80, 0.076, 0.030), (0, y, z), K.vary("timber", 0.08, rng), r=0.008))
    for y, z, a in back:
        s = K.slab("slat", (1.80, 0.082, 0.028), (0, 0, -0.014), K.vary("timber", 0.08, rng), r=0.008)
        p.append(K.place(s, (0, y, z), (a, 0, 0)))
    for x in (-0.72, 0.72):
        p.append(K.pipe("frame", [(x, -0.27, 0.010), (x, -0.235, 0.395), (x, 0.155, 0.385), (x, 0.310, 0.90)], 0.021, c, "LL_Gloss", 8, bend=0.07, seg=3))
        p.append(K.pipe("leg", [(x, 0.060, 0.390), (x, 0.270, 0.010)], 0.021, c, "LL_Gloss", 8))
        p += [K.lathe("foot", [(0.042, 0), (0.042, 0.010), (0.024, 0.016)], (x, y, 0), c, sides=8) for y in (-0.271, 0.272)]
    for x in (-0.80, 0.0, 0.80):
        p.append(K.pipe("arm", [(x, -0.20, 0.42), (x, -0.215, 0.645), (x, 0.235, 0.640)], 0.017, c, "LL_Gloss", 7, bend=0.06, seg=3))
    p += [K.slab("plaque", (0.16, 0.006, 0.045), (0, 0.246, 0.865), ll.mix("orange", "sun", 0.4), "LL_Metal", r=0.002, rot=(-12, 0, 0))]
    return K.grade(ll.join("SM_Bench", p), 0.84, 1.05)


@K.asset("street", "SM_Bin", views=VIEWS, ao_distance=0.4)
def bin_():
    """A pair: green for litter, blue for recycling, with openings you can tell apart by shape."""
    p = []
    for x, c, kind in ((-0.27, "loop_green", "slot"), (0.27, "sea", "round")):
        p.append(K.lathe("body", [(0.215, 0.02), (0.222, 0.05), (0.232, 0.70), (0.240, 0.715), (0.240, 0.745), (0.226, 0.755)], (x, 0, 0), c, "LL_Gloss", sides=18, colors=[K.dim(c, 0.6), c, c, ll.mix(c, "white", 0.25), ll.mix(c, "white", 0.25)]))
        p.append(K.lathe("lid", [(0.232, 0.755), (0.236, 0.945), (0.250, 0.955), (0.246, 0.985), (0.170, 1.050), (0, 1.075)], (x, 0, 0), c, "LL_Gloss", sides=18, colors=[ll.mix("charcoal", c, 0.15), c, c, ll.mix(c, "white", 0.12), ll.mix(c, "white", 0.12)]))
        for turn in (0, 180):
            hole = K.rrect(-0.115, 0.800, 0.115, 0.895, 0.045, 3) if kind == "slot" else K.circle(0.062, 14, (0, 0.848))
            ring = K.offset_loop(K.ccw(hole), 0.022)
            q = [K.decal("rim", ring, (0, -0.2415, 0), "loop_cream"), K.decal("hole", hole, (0, -0.2435, 0), "25282E")]
            sign = K.circle(0.055, 14, (0, 0.50))
            q += [K.decal("badge", sign, (0, -0.2325, 0), "loop_cream")]
            if kind == "round":
                for k in range(3):
                    a = k * math.tau / 3
                    arc = [(0.030 * math.sin(a + t), 0.50 + 0.030 * math.cos(a + t)) for t in (0.0, 0.5, 1.0, 1.45)]
                    q.append(K.ribbon("arrow", arc, 0.010, (0, -0.2345, 0), c))
            else:
                q += [K.decal("icon", [(-0.022, 0.475), (0.022, 0.475), (0.028, 0.522), (-0.028, 0.522)], (0, -0.2345, 0), c), K.decal("icon", K.rrect(-0.032, 0.527, 0.032, 0.536, 0), (0, -0.2345, 0), c)]
            o = ll.join("face", q)
            for v in o.data.vertices:                       # wrap the printed parts round the drum
                a, r = v.co.x / 0.236, -v.co.y
                v.co.x, v.co.y = r * math.sin(a), -r * math.cos(a)
            p.append(K.place(K.place(o, (0, 0, 0), (0, 0, turn)), (x, 0, 0)))
    p += [K.slab("plinth", (1.08, 0.50, 0.035), (0, 0, 0), CONCRETE, r=0.010), ll.tube("link", [(-0.05, 0, 0.90), (0.05, 0, 0.90)], 0.018, "steel", "LL_Metal", sides=6, caps=False)]
    return K.grade(ll.join("SM_Bin", p), 0.84, 1.05)


@K.asset("street", "SM_BikeRack", views=VIEWS, ao_distance=0.35)
def bike_rack():
    p = []
    for i, x in enumerate((-1.2, -0.6, 0.0, 0.6, 1.2)):
        c = "loop_yellow" if i == 2 else "loop_green"
        p.append(K.pipe("hoop", [(x, -0.36, 0.045), (x, -0.36, 0.80), (x, 0.36, 0.80), (x, 0.36, 0.045)], 0.026, c, "LL_Gloss", 8, bend=0.20, seg=4))
    for y in (-0.36, 0.36):
        p.append(K.slab("rail", (2.76, 0.085, 0.040), (0, y, 0.005), STEEL_DARK, r=0.010))
        p += [ll.cylinder("bolt", 0.014, 0.014, (x, y, 0.045), "steel", "LL_Metal", sides=6) for x in (-1.32, -0.9, 0.9, 1.32)]
    return K.grade(ll.join("SM_BikeRack", p), 0.86, 1.05)


@K.asset("street", "SM_PostBox", views=VIEWS, ao_distance=0.4)
def post_box():
    """The pale steel letter box on every other street corner, two slots and a painted street along its foot."""
    w, d, h, white = 0.86, 0.52, 1.42, ll.mix("white", "steel", 0.12)
    p = [K.slab("plinth", (w - 0.04, d - 0.04, 0.09), (0, 0, 0), ll.mix("charcoal", "steel", 0.3), r=0.008), K.slab("body", (w, d, h - 0.13), (0, 0, 0.09), white, "LL_Gloss", r=0.018, cuts=(0.25, 0.75)), K.slab("roof", (w + 0.06, d + 0.06, 0.05), (0, 0, h - 0.045), ll.mix("steel", "white", 0.45), "LL_Gloss", r=0.014, taper=(0.97, 0.95))]
    f = -d / 2
    p.append(K.slab("door", (w - 0.08, 0.018, 0.94), (0, f - 0.006, 0.42), white, "LL_Gloss", r=0.006))
    p += [K.slab("hinge", (0.028, 0.030, 0.10), (w / 2 - 0.030, f - 0.018, z), "steel", "LL_Metal", r=0.004) for z in (0.52, 1.18)]
    l = A.Layers(0.0010)
    l.y = f - 0.0152
    for i, (x, c) in enumerate(((-0.19, "coral"), (0.19, "sea"))):
        l.add(K.rrect(x - 0.145, 1.255, x + 0.145, 1.315, 0.010, 1), ll.mix(c, "white", 0.10), same=i > 0)
    l.add(K.rrect(-0.15, 0.93, 0.15, 1.08, 0.012, 1), ll.mix("sky", "white", 0.55)).add(K.rrect(-0.125, 1.035, 0.125, 1.060, 0), "sea")
    for k in range(3):
        l.add(K.rrect(-0.125, 1.005 - 0.024 * k, 0.03 + 0.03 * (k % 2), 1.013 - 0.024 * k, 0), ll.mix("steel", "navy", 0.3), same=k > 0)
    # an envelope with a heart where a crest might be
    l.add(K.rrect(-0.095, 0.690, 0.095, 0.815, 0.008, 1), "coral").add([(-0.095, 0.815), (0, 0.735), (0.095, 0.815)], ll.mix("coral", "white", 0.35)).add([(0.0, 0.716), (0.022, 0.741), (0.013, 0.757), (0.0, 0.748), (-0.013, 0.757), (-0.022, 0.741)], "loop_cream")
    # a little street along the bottom: flats, a shophouse, trees and the bus
    base = 0.105
    l.add(K.rrect(-w / 2 + 0.02, base, w / 2 - 0.02, base + 0.018, 0), "navy")
    for i, (x, bw, bh, c) in enumerate(((-0.37, 0.12, 0.23, "sea"), (-0.22, 0.09, 0.15, "coral"), (0.10, 0.11, 0.26, "navy"), (0.24, 0.09, 0.17, "sea"))):
        l.add(K.rrect(x, base + 0.018, x + bw, base + bh, 0), c, same=i > 0)
    for i, (x, bw, bh) in enumerate(((-0.37, 0.12, 0.23), (0.10, 0.11, 0.26))):
        for a in range(3):
            for b in range(4):
                l.add(K.rrect(x + bw * (a + 0.28) / 3, base + 0.045 + 0.047 * b, x + bw * (a + 0.72) / 3, base + 0.068 + 0.047 * b, 0), ll.mix("sky", "white", 0.4), same=i + a + b > 0)
    for i, (x, r) in enumerate(((-0.085, 0.042), (0.055, 0.034), (0.375, 0.040))):
        l.add(K.circle(r, 10, (x, base + 0.018 + r * 1.7)), "leaf", same=i > 0).add(K.rrect(x - 0.005, base + 0.018, x + 0.005, base + 0.018 + r, 0), "bark", same=True)
    p.append(l.join("street"))
    for x in (-0.19, 0.19):
        p += [K.decal("slot", K.rrect(x - 0.13, 1.165, x + 0.13, 1.205, 0.006, 1), (0, f - 0.0165, 0), "25282E"), K.slab("flap", (0.285, 0.055, 0.012), (x, f - 0.038, 1.210), "steel", "LL_Metal", r=0.003, rot=(14, 0, 0))]
    p.append(K.lathe("lock", [(0.014, 0), (0.014, 0.010), (0, 0.011)], (-w / 2 + 0.085, f - 0.014, 0.88), "steel", "LL_Metal", sides=8, rot=(90, 0, 0)))
    return K.grade(ll.join("SM_PostBox", p), 0.90, 1.04)


# ---------------------------------------------------------------- eating together

@K.asset("street", "SM_HawkerTable", views=VIEWS, ao_distance=0.5, extra={"top_z": 0.75, "seat_z": 0.45, "seats": [[round(0.8 * math.cos(math.radians(90 + 72 * i)), 3), round(0.8 * math.sin(math.radians(90 + 72 * i)), 3), 0.45, [0, 72, 144, -144, -72][i]] for i in range(5)]})
def hawker_table():
    """The round table that seats strangers together, five stools on one steel frame."""
    rng, p = random.Random(4), []
    top = ll.mix("cream", "white", 0.25)
    disc = K.lathe("top", [(0.10, 0.700), (0.575, 0.700), (0.612, 0.712), (0.620, 0.728), (0.612, 0.744), (0.585, 0.750), (0.30, 0.750), (0, 0.750)], color=top, sides=28, colors=[top, "teal", "teal", "teal", ll.mix("teal", "white", 0.1), top, top])
    p += [disc, chips_on(0.56, 0.7515, 70, [ll.mix(c, top, 0.35) for c in ("terracotta", "sage", "steel", "bark")], rng)]
    p.append(K.lathe("stem", [(0.105, 0.012), (0.060, 0.05), (0.052, 0.10), (0.052, 0.62), (0.16, 0.695)], color=STEEL_LIGHT, sides=12))
    p.append(K.lathe("foot", [(0.19, 0), (0.19, 0.012), (0.105, 0.020)], color=STEEL_DARK, sides=14))
    for i in range(5):
        a = math.radians(90 + 72 * i)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = ("coral", "loop_yellow", "teal", "orange", "sea")[i]
        p.append(K.pipe("arm", [d * 0.04 + Vector((0, 0, 0.17)), d * 0.80 + Vector((0, 0, 0.17)), d * 0.80 + Vector((0, 0, 0.415))], 0.027, STEEL_LIGHT, "LL_Paint", 8, bend=0.09, seg=3))
        p.append(K.lathe("stool", [(0.06, 0.408), (0.155, 0.410), (0.172, 0.424), (0.172, 0.442), (0.155, 0.456), (0.08, 0.450), (0, 0.446)], d * 0.80, K.vary(c, 0.04, rng), "LL_Gloss", sides=16))
        p.append(ll.tube("strut", [d * 0.80 + Vector((0, 0, 0.16)), d * 0.80 + Vector((0, 0, 0.0))], 0.016, STEEL_DARK, sides=6))
        p.append(K.lathe("pad", [(0.045, 0), (0.045, 0.010), (0.018, 0.016)], d * 0.80, STEEL_DARK, sides=8))
    # tissue packet: this seat is taken
    p += [K.slab("tissue", (0.105, 0.072, 0.022), (0.24, -0.30, 0.7505), ll.mix("sky", "white", 0.3), "LL_Gloss", r=0.006, rot=(0, 0, 24)), K.place(K.decal("print", K.rrect(-0.052, -0.012, 0.052, 0.012, 0), (0, 0, 0.0228), "coral", (0, 0, 0)), (0.24, -0.30, 0.7505), (0, 0, 24))]
    return K.grade(ll.join("SM_HawkerTable", p), 0.84, 1.05)


@K.asset("street", "SM_HawkerStall", views=[(24, 0.30, 1.15), (-30, 0.25, 1.15), (0, 0, 1.9, (0, -0.4, 1.35), 1.6)], ao_distance=0.8, extra={"top_z": 0.90, "stand": [[-0.6, 0.35, 0]], "sign": {"centre": [0, -1.112, 2.62], "size": [2.62, 0.44], "faces": ["-y"]}})
def hawker_stall():
    """One stall, 3 m wide: a lit blank signboard, a glass case, pots on the fire and a queue's worth of bowls."""
    from kit_sets_town import dish
    p, rng = [], random.Random(8)
    W, D, H = 1.5, 1.15, 3.0
    wall = ll.mix("cream", "white", 0.4)
    p += [K.slab("side", (0.09, 2 * D, H), (s * (W - 0.045), 0, 0), ll.mix("steel", "white", 0.5), r=0.012, cuts=(0.33,)) for s in (-1, 1)]
    p += [K.slab("back", (2 * W - 0.18, 0.06, H), (0, D - 0.03, 0), wall, r=0), K.slab("lid", (2 * W, 2 * D, 0.08), (0, 0, H), ll.mix("steel", "white", 0.3), r=0.012), K.slab("floor", (2 * W - 0.18, 2 * D - 0.1, 0.03), (0, 0, 0), ll.mix("terracotta", "concrete", 0.4), r=0)]
    # tiles behind the stove
    items = []
    for i in range(19):
        for j in range(8):
            x, z = -W + 0.09 + (2 * W - 0.18) * i / 19, 0.92 + 0.155 * j
            c = ("sea", ll.mix("sky", "white", 0.5), "white", ll.mix("sky", "white", 0.5))[(i + 2 * j) % 4]
            items.append((F.rect(x + 0.003, z + 0.003, x + (2 * W - 0.18) / 19 - 0.003, z + 0.152, D - 0.0625), K.vary(c, 0.05, rng)))
    p.append(K.clean(F.quads("tiles", items, "LL_Gloss")))
    # signboard: blank, glowing, framed in red
    y = -D + 0.07
    p += [K.slab("sign", (2 * W, 0.18, 0.60), (0, y - 0.05, 2.32), "coral", "LL_Gloss", r=0.03, seg=2), K.decal("face", K.rrect(-1.34, 2.38, 1.34, 2.86, 0.05, 3), (0, y - 0.1415, 0), ll.mix("loop_cream", "white", 0.3), mat="LL_Emit")]
    p.append(K.ribbon("trim", K.rrect(-1.40, 2.345, 1.40, 2.895, 0.07, 3), 0.018, (0, y - 0.1425, 0), "loop_yellow", closed=True))
    # menu pictures under the sign, blank lines where words would go
    kinds = ("laksa", "rice", "noodle", "curry", "soup", "ice")
    for k in range(6):
        cx = -1.10 + 0.44 * k
        l = A.Layers()
        l.add(K.rrect(-0.20, -0.145, 0.20, 0.145, 0.02, 2), ("loop_yellow", "coral", "teal")[k % 3])
        dish(l, kinds[k], 0, 0.035, 0.088)
        l.add(K.rrect(-0.13, -0.112, 0.13, -0.090, 0), "loop_cream")
        p.append(K.place(ll.join("menu", [l.join("dish"), K.slab("card", (0.40, 0.012, 0.29), (0, 0.007, -0.145), "charcoal", r=0)]), (cx, y - 0.05, 2.165)))
    # counter with a stainless top and a glass case
    p += [K.slab("counter", (2 * W - 0.18, 0.62, 0.86), (0, y + 0.29, 0.0), ll.mix("teal", "loop_green", 0.3), r=0.008, cuts=(0.12,)), K.slab("ledge", (2 * W - 0.18, 0.80, 0.040), (0, y + 0.24, 0.86), "steel", "LL_Metal", r=0.010), K.slab("kick", (2 * W - 0.18, 0.02, 0.10), (0, y - 0.022, 0), "charcoal", r=0)]
    for k in range(8):
        p.append(K.decal("panel", K.rrect(-1.35 + 0.345 * k, 0.16, -1.35 + 0.345 * k + 0.285, 0.80, 0.02, 1), (0, y - 0.0215, 0), ll.mix("teal", "white", 0.12 if k % 2 else 0.22)))
    gx0, gx1 = -1.38, 0.30
    p += [K.double(ll.mesh("case", [(gx0, y - 0.05, 0.90), (gx1, y - 0.05, 0.90), (gx1, y + 0.02, 1.32), (gx0, y + 0.02, 1.32), (gx1, y + 0.34, 1.32), (gx0, y + 0.34, 1.32)], [(0, 1, 2, 3), (3, 2, 4, 5)], F.GLASS, "LL_GlassClear"))]
    p += [ll.tube("stay", [(x, y - 0.05, 0.90), (x, y + 0.02, 1.32), (x, y + 0.34, 1.32), (x, y + 0.34, 0.90)], 0.009, "steel", "LL_Metal", sides=5) for x in (gx0, gx1)]
    p += [K.slab("shelf", (gx1 - gx0 - 0.03, 0.26, 0.014), ((gx0 + gx1) / 2, y + 0.18, 1.11), "steel", "LL_Metal", r=0)]
    for k, (c, d) in enumerate((("leaf", "leaf_light"), ("orange", "terracotta"), ("loop_yellow", "orange"), ("cream", "white"), ("coral", "red"))):
        cx = -1.20 + 0.33 * k
        p.append(K.stack("tray", K.rrect(-0.145, -0.115, 0.145, 0.115, 0.02, 1), [(0.0, 0.0), (0.0, 0.040), (0.010, 0.042), (0.016, 0.024)], "steel", "LL_Metal", (cx, y + 0.17, 0.90)))
        vs = [(cx - 0.13 + 0.26 * i / 4, y + 0.07 + 0.20 * j / 3, 0.925 + 0.045 * math.sin(math.pi * i / 4) * math.sin(math.pi * j / 3) ** 0.5 + rng.uniform(0, 0.012)) for i in range(5) for j in range(4)]
        o = ll.mesh("food", vs, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(4) for j in range(3)], c)
        ll.paint(o, d, where=lambda q, n: math.sin(q.x * 70) * math.sin(q.y * 80) > 0.1)
        p.append(o)
    for k in range(6):
        p.append(K.lathe("bowl", [(0.035, 0), (0.072, 0.036), (0.076, 0.046), (0, 0.036)], (-1.22 + 0.265 * k, y + 0.18, 1.124), ("white", "coral", "white", "teal", "white", "loop_yellow")[k], "LL_Gloss", sides=10))
    # soup pots on the fire, steam hood above
    for x, r, h in ((0.62, 0.19, 0.30), (1.08, 0.17, 0.24)):
        p += [K.lathe("pot", [(r * 0.94, 0), (r, 0.02), (r, h), (r * 1.05, h + 0.012), (r * 0.92, h + 0.004), (r * 0.90, h - 0.05), (0, h - 0.05)], (x, y + 0.30, 0.90), "steel", "LL_Metal", sides=16, colors=["steel"] * 5 + [ll.mix("orange", "terracotta", 0.4) if x < 1 else ll.mix("timber", "sun", 0.3)])]
        p += [ll.tube("ear", [(x + s * r, y + 0.26, 0.90 + h * 0.72), (x + s * (r + 0.05), y + 0.27, 0.90 + h * 0.75), (x + s * (r + 0.05), y + 0.33, 0.90 + h * 0.75), (x + s * r, y + 0.34, 0.90 + h * 0.72)], 0.009, "charcoal", sides=5, caps=False) for s in (-1, 1)]
    p.append(ll.tube("ladle", [(0.66, y + 0.27, 1.12), (0.74, y + 0.22, 1.36)], 0.008, "steel", "LL_Metal", sides=5))
    for k in range(5):
        p.append(K.lathe("bowls", [(0.045, 0), (0.095, 0.05), (0.10, 0.062), (0, 0.05)], (0.42, y + 0.05, 0.90 + 0.022 * k), "white", "LL_Gloss", sides=10, colors=["white", "sea", "white"]))
    for k, c in enumerate(("red", "bark_dark", "leaf_light", "loop_yellow")):
        p.append(F.bottle((0.88 + k * 0.12, y - 0.04, 0.90), 0.028, 0.15, c, "white", sides=8))
    # back of the stall: worktop, shelf of tins, extractor hood
    p += [K.slab("bench", (2 * W - 0.18, 0.55, 0.88), (0, D - 0.34, 0), ll.mix("steel", "white", 0.25), "LL_Metal", r=0.008), K.slab("hood", (1.35, 0.62, 0.34), (0.55, D - 0.38, 2.02), "steel", "LL_Metal", r=0.015, taper=(0.72, 0.62)), K.lathe("duct", [(0.14, 0), (0.14, 0.64)], (0.55, D - 0.36, 2.36), "steel", "LL_Metal", sides=12)]
    p += [K.slab("shelf", (1.10, 0.24, 0.025), (-0.75, D - 0.18, 1.62), "steel", "LL_Metal", r=0)] + [K.lathe("tin", [(0.055, 0), (0.055, 0.15), (0.05, 0.16), (0, 0.16)], (-1.16 + 0.16 * k, D - 0.18, 1.645), ("red", "loop_yellow", "teal", "coral", "navy", "leaf")[k], "LL_Gloss", sides=9) for k in range(6)]
    p += [K.lathe("wok", [(0.05, 0), (0.15, 0.04), (0.21, 0.11), (0.19, 0.10), (0, 0.04)], (0.45, D - 0.36, 0.90), "charcoal", "LL_Metal", sides=14), ll.tube("handle", [(0.45, D - 0.57, 1.00), (0.45, D - 0.74, 1.05)], 0.012, "timber", sides=6)]
    p += [K.slab("tube", (2.4, 0.08, 0.03), (0, -0.25, H - 0.03), LAMP, "LL_Emit", r=0.008)]
    return K.grade(ll.join("SM_HawkerStall", p), 0.90, 1.02, 0, 1.4)


@K.asset("street", "SM_VoidDeckTable", views=VIEWS, ao_distance=0.5, extra={"top_z": 0.745, "seat_z": 0.46, "seats": [[0.0, -0.78, 0.46, 180], [0.78, 0.0, 0.46, -90], [0.0, 0.78, 0.46, 0], [-0.78, 0.0, 0.46, 90]]})
def void_deck_table():
    """The terrazzo chess table at the foot of the block, a game half played."""
    rng, p = random.Random(12), []
    stone, edge = ll.mix("concrete", "cream", 0.45), ll.mix("terracotta", "cream", 0.15)
    p.append(K.plate("top", K.rrect(-0.44, -0.44, 0.44, 0.44, 0.07, 3), 0.665, 0.745, stone, r=0.012, seg=2))
    ll.paint(p[-1], edge, where=lambda c, n: abs(n.z) < 0.4)
    from kit_sets import chip_scatter
    tones = [ll.mix(c, stone, 0.30) for c in ("terracotta", "charcoal", "white", "sage", "bark")]
    p.append(chip_scatter(70, lambda g: (g.uniform(-0.41, 0.41), g.uniform(-0.41, 0.41)), tones, (0.007, 0.015), 0.7462, rng, keep=lambda x, y: max(abs(x), abs(y)) > 0.285))
    items, s = [], 0.066
    for i in range(8):
        for j in range(8):
            x, y = (i - 4) * s, (j - 4) * s
            c = ll.mix("loop_cream", "white", 0.2) if (i + j) % 2 else ll.mix("loop_green", "charcoal", 0.25)
            items.append((((x, y, 0.7465), (x + s, y, 0.7465), (x + s, y + s, 0.7465), (x, y + s, 0.7465)), K.vary(c, 0.04, rng)))
    p += [K.clean(F.quads("board", items)), K.ribbon("frame", K.rrect(-4 * s, -4 * s, 4 * s, 4 * s, 0), 0.016, (0, 0, 0.7472), edge, (0, 0, 0), closed=True)]
    p.append(K.lathe("stem", [(0.20, 0.0), (0.20, 0.05), (0.155, 0.08), (0.140, 0.35), (0.165, 0.60), (0.26, 0.668)], color=stone, sides=16, colors=[edge, stone, stone, stone, stone]))
    p = [q for q in p if q]
    for i in range(4):
        a = i * math.pi / 2
        x, y = 0.78 * math.cos(a), 0.78 * math.sin(a)
        c = ("coral", "loop_yellow", "teal", "sea")[i]
        p.append(K.lathe("stool", [(0.150, 0), (0.158, 0.03), (0.128, 0.20), (0.158, 0.395), (0.172, 0.410), (0.172, 0.440), (0.156, 0.456), (0, 0.458)], (x, y, 0), stone, sides=16, colors=[stone, stone, stone, ll.mix(c, "cream", 0.1), ll.mix(c, "cream", 0.1), ll.mix(c, "cream", 0.2), ll.mix(stone, "white", 0.2)]))
        p.append(chips_on(0.150, 0.4595, 16, tones, rng, (x, y)))
    # chessmen: simple turned shapes
    def man(kind, i, j, c):
        x, y = (i - 3.5) * s, (j - 3.5) * s
        h = {"pawn": 0.040, "rook": 0.048, "bishop": 0.062, "queen": 0.074, "king": 0.080}[kind]
        prof = [(0.018, 0), (0.018, 0.006), (0.009, 0.013), (0.007, h * 0.62), (0.013, h * 0.70), (0.012, h * 0.88), (0, h)]
        if kind == "rook":
            prof = [(0.019, 0), (0.019, 0.008), (0.012, 0.014), (0.011, h * 0.7), (0.016, h * 0.78), (0.016, h), (0, h)]
        return K.lathe("man", prof, (x, y, 0.7468), c, "LL_Gloss", sides=7, angle=50)
    light, dark = ll.mix("cream", "timber", 0.25), ll.mix("bark_dark", "charcoal", 0.4)
    for kind, i, j, c in (("pawn", 0, 1, light), ("pawn", 1, 2, light), ("pawn", 4, 3, light), ("pawn", 6, 1, light), ("rook", 0, 0, light), ("bishop", 2, 3, light), ("queen", 3, 1, light), ("king", 5, 0, light), ("pawn", 0, 6, dark), ("pawn", 2, 5, dark), ("pawn", 4, 4, dark), ("pawn", 7, 6, dark), ("rook", 7, 7, dark), ("bishop", 5, 5, dark), ("queen", 3, 7, dark), ("king", 6, 7, dark)):
        p.append(man(kind, i, j, c))
    return K.grade(ll.join("SM_VoidDeckTable", p), 0.86, 1.05)


@K.asset("street", "SM_Umbrella_Table", views=[(30, 0.30, 1.1), (200, 0.8, 1.1)], ao_distance=0.7, extra={"top_z": 0.73, "seat_z": 0.46, "seats": [[0.0, -0.78, 0.46, 180], [0.78, 0.0, 0.46, -90], [0.0, 0.78, 0.46, 0], [-0.78, 0.0, 0.46, 90]]})
def umbrella_table():
    p, rng = [], random.Random(3)
    c1, c2 = "coral", "loop_cream"
    n, r, z0, z1 = 8, 1.28, 2.10, 2.62
    vs, fs, tones = [], [], []
    for side, dz in ((1, 0.012), (-1, 0.0)):
        for i in range(n):
            a0, a1 = i * math.tau / n, (i + 1) * math.tau / n
            am = (a0 + a1) / 2
            k = len(vs)
            m = 0.55
            vs += [Vector((0, 0, z1 + dz)), Vector((m * r * math.cos(a0), m * r * math.sin(a0), z1 - 0.20 + dz)), Vector((m * r * 0.94 * math.cos(am), m * r * 0.94 * math.sin(am), z1 - 0.225 + dz)), Vector((m * r * math.cos(a1), m * r * math.sin(a1), z1 - 0.20 + dz)),
                   Vector((r * math.cos(a0), r * math.sin(a0), z0 + dz)), Vector((r * 0.93 * math.cos(am), r * 0.93 * math.sin(am), z0 - 0.01 + dz)), Vector((r * math.cos(a1), r * math.sin(a1), z0 + dz)),
                   Vector((r * 1.005 * math.cos(a0), r * 1.005 * math.sin(a0), z0 - 0.12)), Vector((r * 0.935 * math.cos(am), r * 0.935 * math.sin(am), z0 - 0.15)), Vector((r * 1.005 * math.cos(a1), r * 1.005 * math.sin(a1), z0 - 0.12))]
            q = [(k, k + 1, k + 2), (k, k + 2, k + 3), (k + 1, k + 4, k + 5, k + 2), (k + 2, k + 5, k + 6, k + 3), (k + 4, k + 7, k + 8, k + 5), (k + 5, k + 8, k + 9, k + 6)]
            fs += q if side > 0 else [f[::-1] for f in q]
            t = c1 if i % 2 else c2
            tones += [t if side > 0 else ll.mix(t, "bark", 0.12)] * 4 + [ll.mix(t, "white", 0.12) if side > 0 else ll.mix(t, "bark", 0.12)] * 2
    o = ll.mesh("canopy", vs, fs, c1, "LL_Cloth")
    at = o.data.color_attributes["Color"]
    for q, t in zip(o.data.polygons, tones):
        for li in q.loop_indices:
            at.data[li].color = (*ll.rgb(t), 1)
    p.append(K.crisp(o, 30))
    p += [ll.tube("pole", [(0, 0, 0.05), (0, 0, 0.8), (0, 0, z1 + 0.05)], 0.022, "timber", sides=8), ll.sphere("finial", 0.038, (0, 0, z1 + 0.06), "timber", detail=1)]
    p += [ll.tube("rib", [(0, 0, z1 - 0.52), (0.72 * math.cos(a), 0.72 * math.sin(a), z1 - 0.245)], 0.008, "timber", sides=4, caps=False) for a in (i * math.tau / n for i in range(n))]
    p.append(K.lathe("base", [(0.30, 0), (0.30, 0.05), (0.26, 0.075), (0.045, 0.085), (0.040, 0.24), (0.026, 0.25)], color=CONCRETE, sides=18))
    p.append(K.lathe("table", [(0.03, 0.695), (0.375, 0.700), (0.395, 0.712), (0.390, 0.728), (0, 0.730)], color="white", mat="LL_Gloss", sides=24, colors=[STEEL_DARK, "white", "white", ll.mix("white", "cream", 0.3)]))
    p += [ll.tube("leg", [(0.05 * math.cos(a), 0.05 * math.sin(a), 0.69), (0.30 * math.cos(a), 0.30 * math.sin(a), 0.01)], 0.014, STEEL_DARK, sides=6) for a in (math.radians(45 + 90 * k) for k in range(4))]
    for k in range(4):
        a = math.radians(90 * k)
        tone = ("teal", "loop_yellow", "teal", "loop_yellow")[k]
        q = [K.stack("seat", K.rrect(-0.20, -0.20, 0.20, 0.20, 0.07, 2), [(0.02, 0.430), (0.0, 0.440), (0.0, 0.455), (0.02, 0.464), (0.07, 0.456)], tone, "LL_Gloss", angle=60), K.plate("back", K.rrect(-0.19, -0.13, 0.19, 0.13, 0.08, 3), -0.008, 0.008, tone, "LL_Gloss", r=0.004, rot=(80, 0, 0), at=(0, 0.225, 0.70))]
        q += [ll.tube("leg", [(sx * 0.15, sy * 0.14, 0.44), (sx * 0.19, sy * 0.20, 0.0)], 0.012, STEEL_DARK, sides=5) for sx in (-1, 1) for sy in (-1, 1)] + [ll.tube("stay", [(sx * 0.12, 0.17, 0.44), (sx * 0.12, 0.225, 0.66)], 0.011, STEEL_DARK, sides=5) for sx in (-1, 1)]
        chair = K.place(ll.join("chair", q), (0, 0, 0), (0, 0, -90 * k + rng.uniform(-12, 12)))
        p.append(K.place(chair, (0.78 * math.sin(a), 0.78 * math.cos(a), 0)))
    import kit_school as C
    p += [C.mug((0.16, -0.12, 0.7305), "sea", turn=70, sides=10), C.mug((-0.15, 0.13, 0.7305), "sage", turn=200, sides=10)]
    return K.grade(ll.join("SM_Umbrella_Table", p), 0.88, 1.03)


@K.asset("street", "SM_PlanterBox", views=VIEWS, ao_distance=0.5, extra={"seat_z": 0.44, "seats": [[-0.40, -0.52, 0.44, 0], [0.40, -0.52, 0.44, 0]]})
def planter_box():
    """A bench-height planter with a timber seat on one side, full of leaves."""
    from kit_plants import DEEP, OLIVE, bush, flower_heads
    p, rng = [], random.Random(5)
    w, d, h = 1.70, 0.72, 0.52
    tub = K.stack("tub", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.09, 3), [(0.030, 0.0), (0.030, 0.05), (0.0, 0.055), (0.0, h - 0.014), (0.014, h), (0.055, h), (0.060, h - 0.06)], CONCRETE, colors=[K.dim(CONCRETE, 0.55), K.dim(CONCRETE, 0.55), CONCRETE, CONCRETE, ll.mix(CONCRETE, "white", 0.2), CONCRETE, "bark_dark"], angle=35)
    p.append(tub)
    p += [K.slab("slat", (1.52, 0.085, 0.035), (0, -d / 2 - 0.06 - 0.10 * k, 0.405), K.vary("timber", 0.08, rng), r=0.009) for k in range(4)]
    p += [K.slab("bracket", (0.05, 0.40, 0.05), (x, -d / 2 - 0.19, 0.352), STEEL_DARK, r=0.006, taper=(1, 1)) for x in (-0.55, 0.55)]
    p += [ll.tube("stay", [(x, -d / 2 - 0.34, 0.36), (x, -d / 2 + 0.01, 0.12)], 0.013, STEEL_DARK, sides=5) for x in (-0.55, 0.55)]
    blobs = [((-0.60 + 0.30 * i, 0.03 * math.sin(i * 2.2), h + 0.09 + 0.05 * math.sin(i * 1.9)), (0.27, 0.27, 0.22)) for i in range(5)]
    mass, tufts, lit, sway = bush("mass", blobs, 220, OLIVE, 4, 0.9, leaves=74, spray=(0.08, 0.15), width=0.30, lump=(0.13, 0.26))
    p += [mass, tufts, flower_heads(mass, 16, 0.045, ("loop_yellow", "orange", ll.mix("coral", "orange", 0.4)), 4, sway, pick=lambda q, n: n.z > 0.0 and q.z > h)]
    for x in (-0.45, 0.10, 0.52):
        p.append(F.tuft((x, 0.05, h - 0.03), 10, 0.62, 0.050, ("leaf_dark", ll.mix("leaf", "leaf_yellow", 0.35)), int(x * 100) + 60, (62, 86), (20, 65), 0.05, segs=3, wide_at=0.4, sway=0.5))
    return ll.join("SM_PlanterBox", [K.grade(ll.join("box", p[:1] + p[1:9]), 0.88, 1.05)] + p[9:])


# ---------------------------------------------------------------- flag and kiosk

@K.asset("street", "SM_FlagPole", views=[(28, 0, 0.95, None, 1.7), (28, 0, 2.2, (0.9, 0, 7.2), 5.5)], ao_distance=0.6, extra={"flag": {"size": [1.80, 1.20], "note": "UVs 0 to 1, hoist at u = 0; the game can swap in any flag"}})
def flag_pole():
    """An 8 m pole. The flag is a separate object with 0 to 1 UVs, so any flag can be drawn on it."""
    p = [K.lathe("step", [(0.46, 0), (0.46, 0.10), (0.44, 0.12), (0.30, 0.12), (0.30, 0.22), (0.28, 0.24), (0.07, 0.24)], color=CONCRETE, sides=24, colors=[CONCRETE, CONCRETE, ll.mix(CONCRETE, "white", 0.2), CONCRETE, CONCRETE, ll.mix(CONCRETE, "white", 0.2)]), K.lathe("pole", [(0.068, 0.22), (0.064, 1.2), (0.052, 4.5), (0.038, 8.0)], color=ll.mix("white", "steel", 0.25), mat="LL_Gloss", sides=10, angle=30), K.lathe("collar", [(0.095, 0.23), (0.095, 0.27), (0.068, 0.30)], color="steel", mat="LL_Metal", sides=12), ll.sphere("ball", 0.072, (0, 0, 8.05), ll.mix("orange", "sun", 0.4), "LL_Metal", detail=2)]
    p += [ll.tube("rope", [(0.060, -0.02, 7.86), (0.082, -0.02, 4.0), (0.078, -0.02, 1.25)], 0.006, "white", sides=3, caps=False), K.slab("cleat", (0.03, 0.05, 0.16), (0.072, -0.01, 1.15), "steel", "LL_Metal", r=0.006)]
    pole = K.grade(ll.join("SM_FlagPole", p), 0.90, 1.03, 0, 1)
    w, h = 1.80, 1.20

    class Cloth(S.Skin):
        def point(self, u, v):
            return Vector((0.07 + w * u * 0.985, -0.01 + 0.13 * max(u, 0) ** 0.8 * math.sin(u * 7.5 - v * 1.4), 6.55 + h * v - 0.10 * u * u))

    ring = lambda r: K.circle(r / w, 28, (0.46, 0.50), ry=r / h)
    dot = lambda r: K.circle(r / w, 14, (0.46 + 0.335 * math.cos(0.7) / w, 0.50 + 0.335 * math.sin(0.7) / h), ry=r / h)
    flag = Cloth().sheet("flag", [(0, 0), (1, 0), (1, 1), (0, 1)], (), [(ring(0.37), "loop_yellow"), (ring(0.29), "loop_green"), (dot(0.135), "loop_green"), (dot(0.105), "loop_cream")], [k / 12 for k in range(1, 12)], [k / 5 for k in range(1, 5)], color="loop_green", mat="LL_Cloth", uv=True)
    return [pole, K.pivot(flag, (0.07, -0.01, 6.55), "flag")]


@K.asset("street", "SM_Kiosk", views=[(28, 0.25, 1.15), (-35, 0.35, 1.15)], ao_distance=0.8, extra={"sign": {"centre": [0, -1.055, 2.46], "size": [1.90, 0.30], "faces": ["-y"]}})
def kiosk():
    """The neighbourhood kiosk: papers, cold drinks, sweets in jars, and someone who knows your name."""
    p, rng = [], random.Random(17)
    W, D = 1.10, 0.85
    c, trim = ll.mix("loop_green", "teal", 0.35), "loop_cream"
    p += [K.slab("base", (2 * W + 0.12, 2 * D + 0.12, 0.10), (0, 0, 0), CONCRETE, r=0.015), K.slab("counter", (2 * W, 2 * D, 0.86), (0, 0, 0.10), c, r=0.02, cuts=(0.15,)), K.slab("back", (2 * W, 0.07, 1.30), (0, D - 0.035, 0.96), c, r=0.01), K.slab("ledge", (2 * W + 0.14, 0.44, 0.045), (0, -D + 0.12, 0.96), "timber", r=0.012)]
    p += [K.slab("side", (0.07, 0.62, 1.30), (s * (W - 0.035), D - 0.31, 0.96), c, r=0.01) for s in (-1, 1)] + [K.slab("post", (0.07, 0.07, 1.30), (s * (W - 0.035), -D + 0.035, 0.96), trim, r=0.01) for s in (-1, 1)]
    p += [K.slab("roof", (2 * W + 0.36, 2 * D + 0.36, 0.10), (0, 0, 2.26), trim, r=0.03, seg=2), K.slab("sign", (2 * W - 0.04, 0.12, 0.36), (0, -D - 0.14, 2.28), c, "LL_Gloss", r=0.02), K.decal("face", K.rrect(-0.95, 2.32, 0.95, 2.60, 0.04, 3), (0, -D - 0.2015, 0), trim)]
    p += [K.decal("panel", K.rrect(-1.02 + 0.52 * k, 0.20, -1.02 + 0.52 * k + 0.48, 0.86, 0.03, 2), (0, -D - 0.0015, 0), ll.mix(c, "white", 0.14 if k % 2 else 0.05)) for k in range(4)]
    # a striped awning
    n, y0, y1, z0, z1 = 10, -D - 0.06, -D - 0.80, 2.24, 1.94
    items = []
    for i in range(n):
        a, b = -W - 0.08 + (2 * W + 0.16) * i / n, -W - 0.08 + (2 * W + 0.16) * (i + 1) / n
        t = "coral" if i % 2 == 0 else "loop_cream"
        items.append((((a, y1, z1), (b, y1, z1), (b, y0, z0), (a, y0, z0)), t))
        items.append((((a, y1, z1 - 0.11), (b, y1, z1 - 0.11), (b, y1, z1), (a, y1, z1)), ll.mix(t, "white", 0.1)))
    p.append(K.double(F.quads("awning", items, "LL_Cloth")))
    p += [ll.tube("stay", [(s * W, y1 + 0.02, z1), (s * W, -D, 1.70)], 0.012, STEEL_DARK, sides=5) for s in (-1, 1)] + [ll.tube("bar", [(-W - 0.08, y1, z1), (W + 0.08, y1, z1)], 0.012, STEEL_DARK, sides=5)]
    # shelves inside, packets and jars
    tones = ("coral", "loop_yellow", "teal", "sea", "orange", "pink", "leaf_light", "lilac", "red", "navy")
    for z in (1.10, 1.44, 1.78):
        p.append(K.slab("shelf", (2 * W - 0.16, 0.26, 0.022), (0, D - 0.20, z), "timber", r=0))
        x = -W + 0.14
        while x < W - 0.20:
            w, h = rng.uniform(0.08, 0.16), rng.uniform(0.12, 0.24)
            p.append(K.slab("packet", (w, 0.13, h), (x + w / 2, D - 0.20, z + 0.022), K.vary(rng.choice(tones), 0.08, rng), "LL_Gloss", r=0))
            x += w + rng.uniform(0.01, 0.04)
    for k in range(4):                                       # sweet jars with red lids
        t = ("orange", "leaf_light", "pink", "loop_yellow")[k]
        p.append(K.lathe("jar", [(0.062, 0), (0.068, 0.02), (0.068, 0.12), (0.055, 0.145), (0.062, 0.146), (0.062, 0.175), (0, 0.18)], (-0.86 + 0.17 * k, -D + 0.08, 1.005), t, "LL_Gloss", sides=10, colors=[t, t, F.GLASS, "red", "red", "red"]))
    p.append(K.slab("till", (0.26, 0.20, 0.13), (0.66, -D + 0.14, 1.005), "charcoal", "LL_Gloss", r=0.014))
    p.append(K.decal("tillglow", K.rrect(-0.08, 1.05, 0.08, 1.11, 0.006, 1), (0.66, -D + 0.0385, 0), "mint", mat="LL_Emit"))
    for k in range(4):                                       # newspapers laid out, headlines as plain bars
        x = -0.12 + 0.17 * k
        o = K.slab("paper", (0.155, 0.24, 0.022), (0, 0, 0), "white", r=0)
        q = [o, K.decal("masthead", K.rrect(-0.065, 0.080, 0.065, 0.105, 0), (0, 0, 0.0228), ("navy", "red", "loop_green", "plum")[k], (0, 0, 0)), K.decal("photo", K.rrect(-0.065, 0.010, 0.010, 0.068, 0), (0, 0, 0.0228), ("sky", "coral", "loop_yellow", "sage")[k], (0, 0, 0))] + [K.decal("line", K.rrect(-0.065, -0.012 - 0.022 * m, 0.065 - 0.03 * (m % 2), -0.004 - 0.022 * m, 0), (0, 0, 0.0228), "steel", (0, 0, 0)) for m in range(4)]
        p.append(K.place(ll.join("news", q), (x, -D + 0.10, 1.006)))
    # drinks cooler at the side
    x = W + 0.36
    p += [K.slab("cooler", (0.58, 0.62, 1.72), (x, 0.10, 0), ll.mix("sea", "white", 0.1), "LL_Gloss", r=0.025), K.decal("glass", K.rrect(x - 0.24, 0.32, x + 0.24, 1.50, 0.02, 2), (0, 0.10 - 0.3115, 0), ll.mix("sky", "white", 0.55)), K.decal("top", K.rrect(x - 0.24, 1.55, x + 0.24, 1.66, 0.02, 2), (0, 0.10 - 0.3115, 0), ll.mix("loop_cream", "white", 0.3), mat="LL_Emit"), ll.tube("handle", [(x - 0.21, -0.245, 0.75), (x - 0.21, -0.245, 1.10)], 0.012, "steel", "LL_Metal", sides=6)]
    cans = []
    for j in range(5):
        for i in range(6):
            cx, cz = x - 0.185 + 0.078 * i, 0.36 + 0.225 * j
            t = K.vary(tones[(i // 2 + j * 3) % 10], 0.05, rng)
            cans += [(F.rect(cx - 0.030, cz, cx + 0.030, cz + 0.125, -0.2135), t), (F.rect(cx - 0.022, cz + 0.125, cx + 0.022, cz + 0.150, -0.2135), K.dim(t, 0.7))]
        cans.append((F.rect(x - 0.23, 0.345 + 0.225 * j, x + 0.23, 0.358 + 0.225 * j, -0.2140), "steel"))
    p.append(K.clean(F.quads("cans", cans)))
    p.append(A.pot_plant((-W - 0.30, -0.45, 0), 0.72, "terracotta", "broad", 6))
    return K.grade(ll.join("SM_Kiosk", p), 0.88, 1.03, 0, 1.6)
