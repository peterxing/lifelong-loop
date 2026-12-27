"""Trees, shrubs, flowers and rocks for the Lifelong Loop kit.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_nature.py -- [names] [--look]

With no names it builds everything. Each asset is one object: LL_Paint wood, LL_Leaf foliage with wind weight in alpha.
Trees are here (grown by kit_trees.py); shrubs, flowers, water plants and rocks are in kit_plants.py.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ll
import kit_util as K
import numpy as np
from kit_trees import DEEP, GOLDEN, GREEN, OLIVE, UP, forest, frond, palm, rounded, umbrella
from mathutils import Matrix, Vector

TREE_VIEWS = [(25, 0, 1.25, None, 1.7), (200, 1.6, 1.15), (40, 0.42, 1.15)]
FOREST_VIEWS = [(25, 0, 1.2, None, 2.0), (200, 1.6, 1.15), (40, 0.9, 1.15)]


# ---------------------------------------------------------------- street trees

@K.asset("nature", "SM_RainTree_A", views=TREE_VIEWS, ao_distance=2.5)
def rain_a():
    return umbrella("SM_RainTree_A", 16.0, 22.0, seed=3, hull=2340, leaves=226)


@K.asset("nature", "SM_RainTree_B", views=TREE_VIEWS, ao_distance=2.5)
def rain_b():
    return umbrella("SM_RainTree_B", 17.5, 24.0, seed=11, pads=64, limbs=5, fork=2.7, girth=0.78, lean=(0.9, 0.3), stretch=1.08, rim=0.57, hull=2340, leaves=212)


@K.asset("nature", "SM_RainTree_C", views=TREE_VIEWS, ao_distance=2.5)
def rain_c():
    return umbrella("SM_RainTree_C", 14.0, 18.5, seed=23, pads=50, limbs=5, fork=3.8, girth=0.56, lean=(-0.5, 0.4), stretch=0.95, rim=0.62, hull=2050, leaves=210, lower=6, wood_tris=800)


@K.asset("nature", "SM_Angsana_A", views=TREE_VIEWS, ao_distance=2.0)
def angsana_a():
    return rounded("SM_Angsana_A", 14.0, 13.0, 7, base=3.7, pads=36, skirt=13, fork=2.6, girth=0.55, limbs=6, hull=1950, leaves=300, wood_tris=560, spray=(0.34, 0.62), spray_width=0.26, hang=0.45, droop=0.25, lump=(0.60, 1.35), roots=6, far=(0.42, 0.60))


@K.asset("nature", "SM_Angsana_B", views=TREE_VIEWS, ao_distance=2.0)
def angsana_b():
    return rounded("SM_Angsana_B", 12.6, 11.4, 19, base=3.2, pads=32, squash=0.92, skirt=12, fork=2.3, girth=0.50, limbs=5, hull=1800, leaves=270, wood_tris=520, spray=(0.34, 0.62), spray_width=0.26, hang=0.45, droop=0.25, lump=(0.60, 1.30), roots=6, far=(0.42, 0.62),
                   stops=[(0.0, "2E5A30"), (0.25, "3A6B34"), (0.55, "4F8A38"), (0.80, "6BA542"), (1.0, "98C255")])


@K.asset("nature", "SM_YellowFlame_A", views=TREE_VIEWS, ao_distance=2.0)
def yellow_flame():
    gold = [(0.0, "B5730F"), (0.4, "DE9716"), (0.8, "F2AE1C"), (1.0, "F9BE33")]
    pods = [(0.0, "5E3524"), (1.0, "8A4A2C")]
    return rounded("SM_YellowFlame_A", 13.0, 13.0, 31, base=5.4, pads=34, low=-0.25, fork=3.4, girth=0.44, limbs=6, hull=1650, leaves=170, wood_tris=560, lump=(0.62, 1.25), far=(0.45, 0.62), stops=DEEP, spray=(0.40, 0.75), moss=0.2,
                   blossom=[{"stops": gold, "count": 190, "length": (0.45, 0.85), "width": 0.34, "lift": 0.72, "leaves": 4, "pick": lambda p, n: n.z > 0.30 and math.sin(p.x * 1.3 + 1) + math.sin(p.y * 1.5) + math.sin(p.x * 0.7 - p.y * 0.8) > -0.5, "spread": 0.55},
                            {"stops": pods, "count": 34, "length": (0.35, 0.6), "width": 0.22, "lift": 0.15, "leaves": 3, "pick": lambda p, n: -0.2 < n.z < 0.6}])


@K.asset("nature", "SM_Tabebuia_A", views=TREE_VIEWS, ao_distance=2.0)
def tabebuia():
    pink = [(0.0, "A8567F"), (0.25, "C9749B"), (0.55, "E596B4"), (0.80, "F3B4C8"), (1.0, "FBD6DF")]
    o = rounded("tree", 11.0, 9.6, 43, base=4.1, pads=30, low=-0.35, fork=2.7, girth=0.34, limbs=6, hull=1500, leaves=230, wood_tris=560, lump=(0.60, 1.05), fine=(0.16, 0.5), far=(0.45, 0.62), climb=(0.45, 0.60), stops=pink, spray=(0.32, 0.55), spray_width=0.46, voxel=0.20, moss=0.0,
                tones=(ll.mix("warm_grey", "bark", 0.30), ll.mix("bark", "warm_grey", 0.35)), wood_voxel=0.10, roots=4,
                blossom=[{"stops": [(0, "3B6B34"), (1, "7FB04C")], "count": 40, "length": (0.35, 0.6), "width": 0.34, "lift": 0.4, "leaves": 3, "pick": lambda p, n: n.z < 0.5}])
    # a scatter of fallen trumpets, the week everyone stops to take photographs
    rng = random.Random(6)
    vs, fs, cols = [], [], []
    for _ in range(54):
        r, a = 4.6 * math.sqrt(rng.random()), rng.random() * math.tau
        s, t = rng.uniform(0.05, 0.09), rng.random() * math.tau
        k = len(vs)
        c = Vector((r * math.cos(a), r * math.sin(a), 0.012))
        for j, q in enumerate((1.0, 0.7, 1.0, 0.7)):
            vs.append(c + Vector((math.cos(t + j * math.pi / 2), math.sin(t + j * math.pi / 2), 0)) * s * q + Vector((0, 0, 0.012 * (j % 2))))
        fs.append((k, k + 1, k + 2, k + 3))
        cols += [K.vary("F3B4C8", 0.08, rng)] * 4
    return ll.join("SM_Tabebuia_A", [o, K.leaf_object("petals", vs, fs, cols, [0.0] * len(vs), soften=0.9)])


@K.asset("nature", "SM_Frangipani_A", views=TREE_VIEWS, ao_distance=1.0)
def frangipani():
    """Candelabra branches as thick as a wrist, a rosette of long leaves at every tip, white stars with yellow hearts."""
    rng = random.Random(12)
    limbs, tips = [], []

    def split(p, d, L, r, depth, first=False):
        q = p + d * L
        side = d.orthogonal().normalized()
        limbs.append(([p, (p + q) / 2 + side * rng.uniform(-0.08, 0.08) * L, q], [r, r * 0.92, r * 0.84]))
        if not depth:
            tips.append((q, d))
            return
        n = 3 if first or rng.random() < 0.30 else 2
        turn = rng.random() * math.tau
        for i in range(n):
            a = turn + i * math.tau / n + rng.uniform(-0.25, 0.25)
            out = side * math.cos(a) + d.cross(side) * math.sin(a)
            t = math.radians(rng.uniform(34, 50))
            nd = (d * math.cos(t) + out * math.sin(t) + UP * 0.22).normalized()
            split(q, nd, L * rng.uniform(0.70, 0.86), r * 0.73, depth - 1)

    split(Vector((0, 0, -0.12)), Vector((0.10, 0.03, 1)).normalized(), 1.35, 0.185, 4, True)
    trunk = K.wood("trunk", limbs, 1000, voxel=0.055, sides=8, smooth=3, knots=0.012, seed=2)
    K.bark(trunk, light=ll.mix("warm_grey", "sage", 0.25), dark=ll.mix("bark", "warm_grey", 0.45), streak=0.25, seed=2)
    vs, fs, cols, sway, petals = [], [], [], [], ([], [], [])
    for i, (p, d) in enumerate(tips):
        turn = rng.random() * math.tau
        for k in range(8):
            up = k % 2
            K.blade(vs, fs, cols, sway, p - d * 0.03, turn + k * math.tau / 8, rng.uniform(0.40, 0.52), 0.135, math.radians(rng.uniform(42, 62) if up else rng.uniform(12, 32)), math.radians(rng.uniform(45, 70)),
                    (ll.mix("leaf_dark", "leaf", 0.4), ll.mix("leaf", "leaf_light", rng.uniform(0.2, 0.6))), segs=2, wide_at=0.62, tip=0.08)
        if i % 5 != 0:
            for j in range(rng.choice((4, 5, 6))):
                a = rng.random() * math.tau
                c = p + d * 0.17 + Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.03, 0.15) + UP * rng.uniform(0.0, 0.07)
                n = (d + UP * 0.6 + Vector((math.cos(a), math.sin(a), 0)) * 0.7).normalized()
                e1 = n.orthogonal().normalized()
                e2 = n.cross(e1)
                for m in range(5):
                    t0, t1 = m * math.tau / 5, m * math.tau / 5 + 0.75
                    k = len(petals[0])
                    petals[0].extend([c, c + (e1 * math.cos(t0) + e2 * math.sin(t0)) * 0.090 + n * 0.018, c + (e1 * math.cos(t1) + e2 * math.sin(t1)) * 0.102 + n * 0.030])
                    petals[1].append((k, k + 1, k + 2))
                    petals[2].extend(["loop_yellow", "white", "white"])
    leaf = K.leaf_object("leaves", vs, fs, cols, [0.25 + 0.5 * s for s in sway], soften=0.45)
    bloom = K.leaf_object("flowers", *petals, [0.4] * len(petals[0]), soften=0.6)
    return ll.join("SM_Frangipani_A", [trunk, leaf, bloom])


# ---------------------------------------------------------------- palms

@K.asset("nature", "SM_RoyalPalm_A", views=TREE_VIEWS, ao_distance=1.2)
def royal_palm():
    rng = random.Random(4)
    prof, z = [(0.40, -0.1), (0.36, 0.25), (0.28, 0.9)], 0.9
    while z < 10.2:
        z += 0.93
        r = 0.245 + 0.065 * math.exp(-((z - 5.0) / 2.6) ** 2) - 0.055 * max(0, (z - 6) / 5)
        prof += [(r + 0.010, z - 0.05), (r, z)]
    trunk = K.lathe("trunk", prof + [(0.195, 10.75)], color=ll.mix("warm_grey", "white", 0.22), sides=12, angle=30)
    K.tint(trunk, lambda p, n, c: c * (0.92 + 0.10 * np.cos(p[:, 2] * math.tau / 0.93))[:, None])
    K.mottle(trunk, 0.05, 1.2, 3)
    shaft = K.lathe("shaft", [(0.205, 10.70), (0.215, 10.95), (0.190, 11.6), (0.145, 12.25), (0.085, 12.6)], color="leaf", mat="LL_Gloss", sides=12, colors=[ll.mix("leaf", "leaf_yellow", 0.25), "leaf", ll.mix("leaf", "leaf_light", 0.3), "leaf_light"])
    out = ([], [], [], [], [])
    n = 15
    for i in range(n):
        t = i / (n - 1)
        frond(out, (0.05 * math.cos(i * GOLDEN), 0.05 * math.sin(i * GOLDEN), 12.15 + 0.35 * t), i * GOLDEN + rng.uniform(-0.15, 0.15), math.radians(8 + 70 * t ** 1.2), rng.uniform(3.5, 4.0), math.radians(118 - 40 * t), 0.86, 15, ("leaf_dark", ll.mix("leaf", "leaf_light", 0.45)), fall=0.65, segs=6, rib=0.045)
    spear = ll.tube("spear", [(0, 0, 12.4), (0.02, 0, 13.3), (0.05, 0.02, 14.3)], [0.060, 0.045, 0.006], ll.mix("leaf_light", "leaf_yellow", 0.4), "LL_Leaf", sides=5)
    ll.wind(spear, lambda v: 0.4 * max(0, (v.z - 12.4) / 1.9))
    return palm("SM_RoyalPalm_A", trunk, out, [shaft, spear], ll.mix("leaf", "leaf_yellow", 0.3))


@K.asset("nature", "SM_CoconutPalm_A", views=TREE_VIEWS, ao_distance=1.2)
def coconut_palm():
    rng = random.Random(9)
    path = K.spline([(0, 0, -0.1), (0.12, 0.02, 0.5), (0.85, 0.10, 3.2), (1.70, 0.20, 6.6), (2.05, 0.24, 9.9)], 5)
    n = len(path)
    rad = [0.34, 0.27, 0.22] + [0.205 - 0.065 * (i / n) + (0.010 if i % 2 else 0) for i in range(3, n)]
    trunk = ll.tube("trunk", path, rad, ll.mix("warm_grey", "bark", 0.42), sides=9)
    K.tint(trunk, lambda p, m, c: c * (0.88 + 0.16 * (np.sin(p[:, 2] * 9.5) > 0) + 0.05 * m[:, 2])[:, None])
    K.mottle(trunk, 0.07, 0.8, 5, 0.04)
    top = Vector(path[-1])
    out = ([], [], [], [], [])
    m = 17
    for i in range(m):
        t = i / (m - 1)
        frond(out, top + Vector((0.10 * math.cos(i * GOLDEN), 0.10 * math.sin(i * GOLDEN), 0.05 + 0.25 * t)), i * GOLDEN + rng.uniform(-0.15, 0.15), math.radians(-28 + 100 * t ** 1.1), rng.uniform(3.3, 4.1), math.radians(105 - 35 * t), 0.92, 14, (ll.mix("leaf_dark", "leaf", 0.2), ll.mix("leaf", "leaf_yellow", 0.42)), fall=0.95, segs=6, rib=0.045)
    extras = [ll.sphere("heart", 0.26, top + Vector((0, 0, 0.05)), ll.mix("bark", "timber", 0.4), scale=(1, 1, 1.3), detail=1)]
    for i in range(7):
        a = i * GOLDEN + 0.4
        c = ("leaf", ll.mix("leaf_yellow", "orange", 0.35), ll.mix("leaf", "leaf_yellow", 0.4))[i % 3]
        extras.append(K.lathe("coconut", [(0.02, -0.16), (0.115, -0.07), (0.120, 0.04), (0.05, 0.14), (0, 0.15)], top + Vector((0.30 * math.cos(a), 0.30 * math.sin(a), -0.24 - 0.10 * (i % 2))), c, "LL_Gloss", sides=7, angle=70))
    return palm("SM_CoconutPalm_A", trunk, out, extras, ll.mix("leaf", "leaf_yellow", 0.45))


# ---------------------------------------------------------------- rainforest and shore

@K.asset("nature", "SM_Forest_A", views=FOREST_VIEWS, ao_distance=3.0)
def forest_a():
    return forest("SM_Forest_A", 26.0, 17.0, 3, base=13.0, stops=DEEP, pads=17, low=-0.15, fork=11.5, girth=0.62, pad=(0.28, 0.40), thick=(0.50, 0.68), hull=720, leaves=54)


@K.asset("nature", "SM_Forest_B", views=FOREST_VIEWS, ao_distance=3.0)
def forest_b():
    return forest("SM_Forest_B", 21.0, 14.0, 8, base=8.0, stops=GREEN, pads=15, low=-0.40, fork=7.0, girth=0.50, pad=(0.30, 0.42), thick=(0.66, 0.86), hull=690, leaves=52)


@K.asset("nature", "SM_Forest_C", views=FOREST_VIEWS, ao_distance=3.0)
def forest_c():
    return forest("SM_Forest_C", 24.0, 11.0, 14, base=7.0, stops=OLIVE, pads=14, low=-0.65, fork=6.5, girth=0.44, pad=(0.34, 0.46), thick=(0.95, 1.25), hull=640, leaves=48, limbs=3, roots=4)


@K.asset("nature", "SM_Mangrove_A", views=TREE_VIEWS, ao_distance=1.2)
def mangrove():
    """Stilt roots that arch out of the trunk and step into the water, and a dense, waxy crown."""
    o = rounded("tree", 6.6, 6.0, 21, base=2.5, pads=22, low=-0.35, fork=2.1, girth=0.17, limbs=5, hull=1000, leaves=130, wood_tris=300, lump=(0.42, 0.85), fine=(0.10, 0.4), voxel=0.15, wood_voxel=0.07, spray=(0.26, 0.46), stops=[(0.0, "2C5231"), (0.3, "3A6735"), (0.6, "55843B"), (0.85, "7BA646"), (1.0, "A4C25A")], roots=0, twig_r=0.05, moss=0.0,
                tones=(ll.mix("bark", "terracotta", 0.22), ll.mix("bark_dark", "terracotta", 0.10)))
    rng = random.Random(5)
    roots, tone = [], ll.mix("bark", "terracotta", 0.22)
    for i in range(15):
        a = i * GOLDEN
        z = 0.55 + 1.25 * (i / 14)
        r = rng.uniform(0.75, 1.10) * (0.65 + 0.55 * i / 14)
        s, d = Vector((0.10 * math.cos(a), 0.10 * math.sin(a), z)), Vector((math.cos(a), math.sin(a), 0))
        pts = [s, s + d * r * 0.42 + UP * 0.10, s + d * r * 0.82 - UP * z * 0.36, Vector((d.x * r, d.y * r, -0.45))]
        roots.append(ll.tube("root", K.spline(pts, 2), [0.050, 0.048, 0.044, 0.041, 0.038, 0.036, 0.034], tone, sides=5, caps=False))
        if i % 3 == 0:
            q = pts[2]
            roots.append(ll.tube("root", [q, q + d * 0.16 + Vector((-d.y, d.x, 0)) * 0.18 - UP * 0.2, Vector((q.x + d.x * 0.24 - d.y * 0.30, q.y + d.y * 0.24 + d.x * 0.30, -0.45))], [0.034, 0.030, 0.026], tone, sides=4, caps=False))
    web = ll.join("roots", roots)
    K.tint(web, lambda p, n, c: c * (0.62 + 0.42 * K.smooth01(p[:, 2] / 0.9))[:, None])          # the tide line
    return ll.join("SM_Mangrove_A", [o, web])


if __name__ == "__main__":
    import kit_plants  # noqa: F401  (shrubs, flowers, water plants, rocks)
    K.run("nature")
