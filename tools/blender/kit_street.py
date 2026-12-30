"""Street furniture and vehicles for the Lifelong Loop kit.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_street.py -- [names] [--look]

With no names it builds everything. Street pieces go to Art/street, vehicles to Art/vehicles (built in kit_vehicles.py).
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ll
import kit_util as K
import numpy as np
from mathutils import Matrix, Vector

STEEL = ll.mix("steel", "warm_grey", 0.30)
STEEL_DARK = ll.mix("steel", "charcoal", 0.62)
STEEL_LIGHT = ll.mix("steel", "white", 0.35)
STREET = [(28, 0.36, 1.12), (205, 0.30, 1.12)]


# ---------------------------------------------------------------- shared parts

def base_plate(x, y, r=0.13, color=STEEL_DARK, bolts=4, sides=10):
    """Where a post meets the pavement: a flange with bolts."""
    out = [K.lathe("flange", [(r, 0), (r, 0.014), (r - 0.012, 0.022), (0.02, 0.024)], (x, y, 0), color, "LL_Paint", sides=sides)]
    for i in range(bolts):
        a = math.tau * (i + 0.5) / bolts
        out.append(ll.cylinder("bolt", 0.013, 0.018, (x + math.cos(a) * r * 0.8, y + math.sin(a) * r * 0.8, 0.022), "steel", "LL_Metal", sides=5))
    return out


def post(x, y, h, r=0.05, color=STEEL, mat="LL_Paint", sides=10, base=True, r2=None, z0=0.0, loops=(0.03, 0.30), bolts=4):
    """A round post with extra rings near the foot and head, so contact shadows stay where they belong."""
    r2 = r if r2 is None else r2
    zs = [0.0] + [z for z in loops if z < h * 0.45] + [h - z for z in reversed(loops) if z < h * 0.45] + [h]
    prof = [(r + (r2 - r) * z / h, z) for z in zs] + [(0, h)]
    out = [K.lathe("post", prof, (x, y, z0), color, mat, sides=sides)]
    return out + (base_plate(x, y, r * 1.0 + 0.06, bolts=bolts) if base else [])


def moulded_seat(at, color="orange", w=0.48, d=0.44, turn=0.0):
    """The orange fibreglass seat every Singaporean has waited on."""
    o = K.stack("seat", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.075, 2), [(0.035, 0.0), (0.0, 0.022), (0.0, 0.050), (0.016, 0.066), (0.050, 0.058), (0.13, 0.038)], K.vary(color, 0.04), "LL_Gloss", angle=60)
    for v in o.data.vertices:
        t = v.co.y / (d / 2)
        v.co.z += 0.075 * max(0, t) ** 2.2 - 0.020 * max(0, -t) ** 3
    o.data.update()
    K.crisp(o, 60)
    return K.place(o, at, (0, 0, turn))


# ---------------------------------------------------------------- bus stop

@K.asset("street", "SM_BusShelter", views=[(28, 0.22, 1.2), (205, 0.45, 1.2), (12, 0, 1.9, (0.3, 0, 1.25), 1.5)], ao_distance=1.3, extra={"seat_z": 0.44, "seats": [[x, 0.20, 0.44, 0] for x in (-0.75, -0.25, 0.25, 0.75, 1.70, 2.20)], "stand": [[-2.4, -0.2, 0], [-1.7, -0.5, 20], [3.0, -0.5, 0]]})
def bus_shelter():
    rng = random.Random(8)
    parts = []
    posts_x = (-3.3, -1.1, 1.1, 3.3)
    py = 0.55

    # roof: a wing that lifts towards the road and drains to the back
    top = K.spline([(-1.60, 2.790), (-1.05, 2.885), (-0.25, 2.880), (0.55, 2.745), (1.20, 2.545)], 3)
    n = len(top)
    under = []
    for i, (y, z) in enumerate(top):
        t = i / (n - 1)
        under.append((y, z - (0.024 + 0.036 * math.sin(math.pi * t) ** 0.6)))
    cuts = [-3.72, -2.2, -0.42, 0.42, 2.2, 3.72] + [x + d for x in posts_x for d in (-0.10, 0.10)]
    roof = K.profile_x("roof", top + under[::-1], -4.0, 4.0, "loop_cream", "LL_Paint", r=0.012, cuts=cuts, angle=35)
    ll.paint(roof, "white", where=lambda c, m: m.z < -0.3)
    parts.append(roof)
    for i in range(8):
        x = -3.5 + i
        parts.append(ll.tube("seam", [(x, y, z + 0.003) for y, z in top[1:-1:2] + [top[-2]]], 0.014, K.dim("loop_cream", 0.90), sides=3, caps=False))
    parts.append(K.slab("fascia", (8.06, 0.045, 0.085), (0, -1.60, 2.735), STEEL, r=0.012, cuts=None))
    parts.append(K.slab("gutter", (8.06, 0.11, 0.075), (0, 1.215, 2.475), STEEL, r=0.016))
    parts.append(K.pipe("downpipe", [(3.3, 1.20, 2.48), (3.3, 1.20, 2.30), (3.3, 0.68, 2.02), (3.3, 0.68, 0.02)], 0.028, STEEL, "LL_Paint", sides=6, bend=0.10, seg=2))

    # ribs and posts
    def rib(x):
        pts_top = [(y, z) for y, z in under[1:-1:2]] + [under[-2]]
        low = []
        for y, z in reversed(pts_top):
            d = abs(y - py)
            reach = 1.95 if y < py else 0.62
            low.append((y, z - (0.045 + 0.215 * max(0, 1 - d / reach) ** 1.5)))
        return K.profile_x("rib", pts_top + low, x - 0.032, x + 0.032, STEEL, r=0.007, angle=30)

    for x in posts_x:
        parts.append(rib(x))
        parts += post(x, py, 2.50, 0.072, STEEL)
        parts.append(K.lathe("collar", [(0.070, 0), (0.088, 0.008), (0.088, 0.052), (0.070, 0.06)], (x, py, 2.36), STEEL_LIGHT, sides=10))
    for y, z in ((-1.02, 2.80), (-0.10, 2.78)):
        parts.append(ll.tube("purlin", [(x, y, z) for x in (-3.96, 0, 3.96)], 0.026, STEEL, "LL_Paint", sides=5))

    # lights
    for x in (-2.2, 0.0, 2.2):
        parts.append(K.slab("fitting", (1.30, 0.13, 0.05), (x, -0.55, 2.775), "white", r=0.012))
        parts.append(K.slab("tube", (1.20, 0.07, 0.025), (x, -0.55, 2.752), ll.mix("sun", "white", 0.65), "LL_Emit", r=0.010))

    # two benches of moulded seats, and a gap for a wheelchair or a pram beside the lean rail
    for x0, count in ((0.0, 4), (1.95, 2)):
        span = count * 0.50
        parts.append(K.slab("beam", (span + 0.06, 0.09, 0.055), (x0, 0.22, 0.345), STEEL_DARK, r=0.012))
        for k in range(count):
            parts.append(moulded_seat((x0 + (k - (count - 1) / 2) * 0.50, 0.22, 0.398), "orange"))
        for x in (x0 - span / 2 + 0.16, x0 + span / 2 - 0.16):
            parts.append(K.slab("leg", (0.06, 0.08, 0.33), (x, 0.22, 0.015), STEEL_DARK, r=0.012, cuts=(0.15,)))
            parts.append(K.slab("foot", (0.12, 0.30, 0.02), (x, 0.22, 0), STEEL_DARK, r=0.006))
    parts.append(K.pipe("lean", [(1.1, py - 0.02, 0.72), (3.3, py - 0.02, 0.72)], 0.021, "steel", "LL_Metal", 6))
    parts.append(K.pipe("lean", [(2.52, py + 0.02, 0.98), (2.52, py - 0.24, 0.98), (3.22, py - 0.24, 0.98), (3.22, py + 0.02, 0.98)], 0.024, "loop_yellow", "LL_Gloss", 8, bend=0.09))

    # rain screens behind the seats
    for a, b in ((-1.1, 1.1), (1.1, 3.3)):
        parts.append(K.slab("pane", (b - a - 0.20, 0.012, 1.10), ((a + b) / 2, py + 0.02, 1.06), ll.mix("sky", "white", 0.5), "LL_GlassClear", r=0))
        for z in (1.035, 2.155):
            parts.append(K.slab("rail", (b - a - 0.13, 0.035, 0.032), ((a + b) / 2, py + 0.02, z), STEEL, r=0.007))

    # route panel: header, blank service tiles and a map of one loop, with no words anywhere
    px, pz = -2.2, 0.62
    face = py - 0.066
    parts.append(K.slab("board", (1.62, 0.07, 1.50), (px, py - 0.03, pz), STEEL_DARK, r=0.022, seg=2))
    parts.append(K.decal("sheet", K.rrect(-0.76, 0, 0.76, 1.40, 0.02, 2), (px, face - 0.003, pz + 0.05), "loop_cream"))
    parts.append(K.decal("header", K.rrect(-0.76, 0, 0.76, 0.24, (0, 0, 0.02, 0.02), 2), (px, face - 0.006, pz + 1.21), "teal"))
    parts.append(K.decal("roundel", K.circle(0.075, 14), (px - 0.63, face - 0.009, pz + 1.33), "loop_cream"))
    parts.append(K.decal("name", K.rrect(0, 0, 0.62, 0.07, 0.035, 2), (px - 0.50, face - 0.009, pz + 1.295), ll.mix("teal", "white", 0.55)))
    for row in range(2):
        for col in range(5):
            tone = "mint" if (row, col) not in ((0, 1), (1, 3)) else ll.mix("sun", "cream", 0.35)
            parts.append(K.decal("tile", K.rrect(-0.135, 0, 0.135, 0.135, 0.02, 1), (px - 0.60 + col * 0.30, face - 0.006, pz + 1.03 - row * 0.155), K.vary(tone, 0.05, rng)))
    loop = K.round_poly([(-0.62, 0.0), (0.62, 0.0), (0.62, 0.52), (0.12, 0.52), (0.12, 0.30), (-0.20, 0.30), (-0.20, 0.52), (-0.62, 0.52)], 0.10, 4)
    parts.append(K.ribbon("line", loop, 0.030, (px, face - 0.006, pz + 0.17), "loop_green", closed=True))
    for i, t in enumerate((0, 0.12, 0.24, 0.36, 0.47, 0.58, 0.70, 0.82, 0.91)):
        x, z = loop[int(t * len(loop))]
        parts.append(K.decal("stop", K.circle(0.030 if i else 0.050, 10), (px + x, face - 0.010, pz + 0.17 + z), "loop_yellow" if i else "coral"))

    # arrival board, hung where people look up the road
    parts.append(K.slab("arrivals", (1.10, 0.09, 0.27), (0.0, -0.95, 2.36), "charcoal", r=0.02))
    for x in (-0.42, 0.42):
        parts.append(ll.tube("hanger", [(x, -0.95, 2.61), (x, -0.95, 2.80)], 0.012, STEEL, sides=5, caps=False))
    for i, w in enumerate((0.16, 0.42, 0.20)):
        for row in range(2):
            parts.append(K.decal("led", K.rrect(-w / 2, 0, w / 2, 0.055, 0.012, 1), (-0.38 + (0, 0.34, 0.72)[i], -0.999, 2.405 + row * 0.10), "orange" if i != 1 else "sun", mat="LL_Emit"))
    o = ll.join("SM_BusShelter", parts)
    return K.grade(o, 0.90, 1.03)


# where passengers sit in the Loop bus, [x, y, z, yaw]; must match interior() in kit_loopbus.py
BUS_LOWER = [[s * x, y, z, 0] for s, y, z in ((1, 0.52, 0.82), (1, 1.30, 0.82), (1, -2.02, 0.82), (-1, 1.30, 0.82), (1, 4.02, 1.04), (-1, 4.02, 1.04), (1, 4.76, 1.04), (-1, 4.76, 1.04)) for x in (0.985, 0.545)] + [[round((k - 2) * 0.445, 3), 5.42, 1.03, 0] for k in range(5)]
BUS_UPPER = [[s * x, round(-4.98 + 0.785 * k, 3), 3.01, 0] for k in range(13) for s in (1, -1) if s > 0 or not -2.95 < -4.98 + 0.785 * k < -0.05 for x in (0.985, 0.545)] + [[round((k - 2) * 0.445, 3), 5.24, 3.01, 0] for k in range(5)]


if __name__ == "__main__":
    # vehicles live in their own files but are part of this script
    @K.asset("vehicles", "SM_LoopBus", ao=False, size=(1200, 760), views=[(32, 0.20, 1.25), (148, 0.28, 1.25), (-40, 0.10, 1.25), (0, 0.06, 1.35), (75, 0.9, 1.25)], extra={"floor_z": 0.36, "upper_floor_z": 2.55, "driver": [-0.70, -4.60, 1.00, 0], "seats": BUS_LOWER + BUS_UPPER, "standing": [[0.0, y, 0] for y in (-3.4, -2.6, -1.6, -0.8, 0.0, 0.8)]})
    def loop_bus():
        import kit_loopbus
        return kit_loopbus.build()

    import kit_street_play  # noqa: F401  (dragon and modern playgrounds, swings, fitness bar, hoop)
    import kit_street_road  # noqa: F401  (poles, lamps, signals, linkway, bridge, lift lobby, plaza)
    import kit_street_social  # noqa: F401  (benches, bins, hawker furniture, chess table, kiosk)
    import kit_bike  # noqa: F401  (the Loop bike, its riders' helmet and hands, and the sign where you park)
    import kit_fleet  # noqa: F401  (city bus, metro)
    import kit_rides  # noqa: F401  (motorbike, bicycle, mobility scooter, bumboat)
    import kit_vehicles  # noqa: F401  (cars, taxi, van, lorry)
    K.run("street", "vehicles")
