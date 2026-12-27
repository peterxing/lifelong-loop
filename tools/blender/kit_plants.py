"""Shrubs, hedges, flowers, ferns, grass, water plants and rocks. Registered by kit_nature.py."""
import math
import random

import kit_util as K
import ll
import numpy as np
from kit_trees import DEEP, GOLDEN, GREEN, OLIVE, UP, frond
from mathutils import Matrix, Vector, noise

PLANT_VIEWS = [(28, 0.38, 1.15), (200, 1.7, 1.15)]
WHITEISH = ll.mix("white", "pink", 0.12)


def bush(name, blobs, hull, stops, seed, height, voxel=0.055, lump=(0.10, 0.30), fine=(0.03, 0.13), leaves=60, spray=(0.09, 0.17), width=0.34, per=3, reach=0.9, pick=None):
    """A small leaf mass on the ground with a fringe of leaves. Returns (mass, sprays, light, sway)."""
    mass = K.leaf_mass(name, blobs, hull, voxel=voxel, lump=lump, fine=fine, seed=seed)
    for v in mass.data.vertices:
        v.co.z = max(v.co.z, -0.03)
    mass.data.update()
    lit = K.daylight(mass, reach=reach)
    sway = lambda v: min(1, max(0, 0.10 + 0.55 * max(0, v[2]) / height))
    tufts = K.sprays("tufts", mass, lit, stops, leaves, length=spray, width=width, sway=sway, seed=seed, lift=0.35, droop=0.06, leaves=per, bright=1.08, pick=pick or (lambda p, n: n.z > -0.35 and p.z > 0.04), vary_by=0.10, sink=0.01)
    K.set_vertex_colors(mass, K.leaf_colors(mass, stops, lit, seed=seed, lump=lump[1], hue=0.18, crease=0.55, patch=(0.12, 0.9)), [sway(v.co) for v in mass.data.vertices])
    return mass, tufts, lit, sway


def flower_heads(mass, count, r, tones, seed, sway, pick=lambda p, n: n.z > 0.05, spread=0.8):
    """Rounded flower heads sitting on a bush: each is a faceted button of six leaning petals."""
    rng = random.Random(seed)
    me = mass.data
    me.calc_loop_triangles()
    tris = [t for t in me.loop_triangles if pick(sum((me.vertices[i].co for i in t.vertices), Vector()) / 3, t.normal)]
    rng.shuffle(tris)
    done, vs, fs, cols, w = [], [], [], [], []
    gap = r * 2.6 * spread
    for t in tris:
        p = sum((me.vertices[i].co for i in t.vertices), Vector()) / 3
        if len(done) >= count:
            break
        if any((p - q).length < gap for q in done):
            continue
        done.append(p)
        n = (t.normal + UP * 0.4).normalized()
        p = p + n * r * 0.55
        e1 = n.orthogonal().normalized()
        e2 = n.cross(e1)
        s = r * rng.uniform(0.8, 1.15)
        c = np.array(ll.rgb(K.vary(rng.choice(tones), 0.08, rng)))
        k = len(vs)
        vs.append(p + n * s * 0.75)
        cols.append(np.clip(c * 1.18, 0, 1))
        for j in range(6):
            a = j * math.tau / 6
            vs.append(p + (e1 * math.cos(a) + e2 * math.sin(a)) * s + n * s * (0.32 if j % 2 else 0.12))
            cols.append(c * (1.0 if j % 2 else 0.80))
        fs += [(k, k + 1 + j, k + 1 + (j + 1) % 6) for j in range(6)]
        w += [sway(p)] * 7
    return K.leaf_object("heads", vs, fs, cols, w, soften=0.35)


@K.asset("nature", "SM_Shrub_A", views=PLANT_VIEWS)
def shrub_a():
    """Ixora: glossy green domes dotted with coral flower heads, on every road divider."""
    blobs = [((0, 0, 0.34), (0.42, 0.40, 0.40)), ((0.34, 0.10, 0.26), (0.32, 0.30, 0.30)), ((-0.32, 0.14, 0.28), (0.33, 0.30, 0.31)), ((0.08, -0.30, 0.24), (0.33, 0.28, 0.28)), ((-0.12, 0.34, 0.24), (0.30, 0.26, 0.28))]
    mass, tufts, lit, sway = bush("mass", blobs, 230, DEEP, 4, 0.9, leaves=42, spray=(0.07, 0.12), width=0.30)
    return ll.join("SM_Shrub_A", [mass, tufts, flower_heads(mass, 30, 0.066, ("coral", "red", ll.mix("coral", "orange", 0.5)), 3, sway, pick=lambda p, n: n.z > -0.15, spread=0.72)])


@K.asset("nature", "SM_Shrub_B", views=PLANT_VIEWS)
def shrub_b():
    """Croton: upright stems of leaves splashed with yellow, coral and green."""
    rng = random.Random(8)
    vs, fs, cols, sway = [], [], [], []
    tones = (("leaf", "loop_yellow"), ("leaf_dark", "leaf_light"), (ll.mix("coral", "leaf", 0.25), "coral"), ("leaf_yellow", "loop_yellow"), (ll.mix("plum", "leaf", 0.3), ll.mix("red", "orange", 0.4)))
    for s in range(9):
        a, r = s * GOLDEN, 0.13 * math.sqrt(s)
        lean = Vector((math.cos(a), math.sin(a), 0)) * r
        h = 1.22 - 0.42 * r / 0.37 + rng.uniform(-0.08, 0.08)
        for k in range(15):
            t = (k + 2.2) / 16.5
            p = Vector((lean.x * (0.35 + 0.95 * t), lean.y * (0.35 + 0.95 * t), h * t))
            K.blade(vs, fs, cols, sway, p, k * GOLDEN + s, rng.uniform(0.24, 0.36), 0.095, math.radians(8 + 44 * t), math.radians(62), tones[(s + (k > 9)) % 5], segs=2, wide_at=0.45, tip=0.06)
    leaf = K.leaf_object("leaves", vs, fs, cols, [min(1, 0.10 + 0.5 * v.z / 1.3 + 0.25 * w) for v, w in zip(vs, sway)], soften=0.4)
    stems = [ll.tube("stem", [(math.cos(s * GOLDEN) * 0.045 * math.sqrt(s), math.sin(s * GOLDEN) * 0.045 * math.sqrt(s), -0.03), (math.cos(s * GOLDEN) * 0.15 * math.sqrt(s), math.sin(s * GOLDEN) * 0.15 * math.sqrt(s), 0.95)], [0.014, 0.007], "bark", sides=3, caps=False) for s in range(9)]
    return ll.join("SM_Shrub_B", [ll.join("stems", stems), leaf])


@K.asset("nature", "SM_Shrub_C", views=PLANT_VIEWS)
def shrub_c():
    """A low, spreading ground cover with a lilac haze of small flowers."""
    blobs = [((math.cos(i * GOLDEN) * 0.20 * math.sqrt(i), math.sin(i * GOLDEN) * 0.17 * math.sqrt(i), 0.12), (0.34, 0.32, 0.20 + 0.06 * (i % 3))) for i in range(9)]
    mass, tufts, lit, sway = bush("mass", blobs, 240, OLIVE, 9, 0.5, lump=(0.10, 0.26), leaves=52, spray=(0.10, 0.18), width=0.26)
    return ll.join("SM_Shrub_C", [mass, tufts, flower_heads(mass, 20, 0.034, ("lilac", ll.mix("lilac", "white", 0.4), "plum"), 6, sway)])


@K.asset("nature", "SM_Hedge_2m", views=PLANT_VIEWS)
def hedge():
    """A clipped hedge, 2 m long. Both ends match, so lengths butt together without a seam."""
    n, m, L = 9, 15, 2.0
    outline = K.rrect(-0.30, 0.0, 0.30, 0.92, (0.02, 0.02, 0.13, 0.13), 3)
    path = [p for i, p in enumerate(outline)]
    dense = []
    for i, a in enumerate(path):
        b = path[(i + 1) % len(path)]
        k = max(1, round(math.dist(a, b) / 0.17))
        dense += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    grown = K.offset_loop(K.ccw(dense), 1.0)
    vs, m = [], len(dense)
    for i in range(n + 1):
        t = i / n
        ring = Vector((math.cos(t * math.tau), math.sin(t * math.tau), 0)) * 0.9
        for (y, z), (y2, z2) in zip(K.ccw(dense), grown):
            q = ring + Vector((0, 0, z * 3.1)) + Vector((y * 4.1, 7.0, 0))
            d = 0.042 * noise.noise(q * 1.6) + 0.030 * noise.noise(q * 3.7) if z > 0.02 else 0
            vs.append((-L / 2 + L * t, y + (y2 - y) * d, z + (z2 - z) * d))
    fs = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n) for j in range(m)]
    fs = [f for f in fs if max(vs[k][2] for k in f) > 0.03]
    o = ll.mesh("hedge", vs, fs, "leaf", "LL_Leaf", smooth=True)
    for x, flip in ((-L / 2, False), (L / 2, True)):
        cap = [(x, y, z) for y, z in K.ccw(dense)]
        c = ll.mesh("cap", cap, [tuple(i for _, i in t) if flip else tuple(i for _, i in t)[::-1] for t in K.fill([[(y, z) for _, y, z in cap]])], "leaf_dark", "LL_Leaf")
        o = ll.join("hedge", [o, c])
    top = lambda v: K.smooth01(v[2] / 0.92)
    o.data.update()
    normal = [v.normal.copy() for v in o.data.vertices]
    light = np.array([0.24 + 0.36 * float(top(v.co)) + 0.40 * max(0, normal[i].z) for i, v in enumerate(o.data.vertices)])
    speck = np.array([1 + 0.16 * noise.noise(v.co * 7.0) + 0.10 * noise.noise(v.co * 17.0) for v in o.data.vertices])
    sway = lambda v: 0.04 + 0.12 * float(top(v))
    leaf = K.sprays("tufts", o, light, GREEN, 74, length=(0.055, 0.095), width=0.44, sway=sway, seed=3, lift=0.36, droop=0.02, leaves=2, bright=1.12, pick=lambda p, n: abs(n.x) < 0.5 and p.z > 0.06 and abs(p.x) < L / 2 - 0.06, sink=0.002)
    K.set_vertex_colors(o, np.clip(K.ramp(GREEN, light) * speck[:, None], 0, 1), [sway(v.co) for v in o.data.vertices])
    return ll.join("SM_Hedge_2m", [o, leaf])


@K.asset("nature", "SM_Bougainvillea_Planter", views=[(28, 0.30, 1.15), (200, 0.9, 1.15)], ao_distance=0.5)
def bougainvillea():
    """The pink trough that hangs on every overhead bridge."""
    w, d, h = 1.60, 0.46, 0.44
    stone = ll.mix("concrete", "cream", 0.35)
    tub = K.stack("tub", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.06, 3), [(0.045, 0.0), (0.040, 0.03), (0.010, h - 0.09), (0.0, h - 0.08), (0.0, h - 0.012), (0.010, h), (0.045, h), (0.050, h - 0.06)], stone, colors=[K.dim(stone, 0.75), stone, stone, stone, stone, stone, stone], angle=35)
    ll.paint(tub, "bark_dark", where=lambda c, n: n.z > 0.9 and c.z < h - 0.03)
    blobs = [((-0.55 + 0.275 * i, -0.02 + 0.05 * math.sin(i * 2), h + 0.16 + 0.05 * math.sin(i * 1.7)), (0.24, 0.24, 0.21)) for i in range(5)]
    blobs += [((-0.60 + 0.30 * i, -0.27 - 0.03 * (i % 2), h - 0.02 - 0.07 * ((i * 3) % 4) / 3), (0.16, 0.12, 0.20)) for i in range(5)]
    mass = K.leaf_mass("mass", blobs, 330, voxel=0.05, lump=(0.09, 0.24), fine=(0.02, 0.1), seed=6)
    lit = K.daylight(mass, reach=0.7)
    sway = lambda v: min(1, 0.12 + 0.6 * max(0, abs(v[2] - h) + max(0, -v[1] - 0.2)))
    rose = [(0.0, "8E2A5B"), (0.4, "C43B78"), (0.75, "E45C97"), (1.0, "F79ABF")]
    bract = K.sprays("bracts", mass, lit, rose, 150, length=(0.055, 0.090), width=0.62, sway=sway, seed=2, lift=0.45, droop=0.02, leaves=3, bright=1.15, pick=lambda p, n: n.z > -0.5, spread=0.6, sink=0.0)
    leaf = K.sprays("tufts", mass, lit, GREEN, 60, length=(0.09, 0.16), width=0.36, sway=sway, seed=8, lift=0.3, droop=0.1, leaves=2, bright=1.1, pick=lambda p, n: n.z > -0.6, sink=0.01)
    K.set_vertex_colors(mass, np.where((np.array([noise.noise(v.co * 5.0) for v in mass.data.vertices]) > -0.05)[:, None], K.leaf_colors(mass, rose, lit, seed=6, lump=0.24), K.leaf_colors(mass, GREEN, lit, seed=6, lump=0.24)), [sway(v.co) for v in mass.data.vertices])
    trails = []
    vs, fs, cols, sw = [], [], [], []
    rng = random.Random(3)
    for i in range(7):
        x = -0.66 + i * 0.22 + rng.uniform(-0.04, 0.04)
        K.blade(vs, fs, cols, sw, (x, -0.24, h + 0.02), -math.pi / 2 + rng.uniform(-0.5, 0.5), rng.uniform(0.34, 0.5), 0.075, math.radians(20), math.radians(130), ("leaf", "magenta"), segs=4, wide_at=0.7)
    trails.append(K.leaf_object("trail", vs, fs, cols, sw, soften=0.3))
    return ll.join("SM_Bougainvillea_Planter", [tub, mass, bract, leaf] + trails)


@K.asset("nature", "SM_Heliconia", views=PLANT_VIEWS)
def heliconia():
    """Paddle leaves taller than a child, and zigzag lobster claws in red and gold."""
    rng = random.Random(5)
    vs, fs, cols, sway, stems = [], [], [], [], []
    for i in range(12):
        a, r = i * GOLDEN, 0.06 * math.sqrt(i)
        p = Vector((r * math.cos(a), r * math.sin(a), 0))
        h = rng.uniform(0.55, 0.95)
        lean = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.05, 0.16)
        top = p + lean + UP * h
        stems.append(ll.tube("stalk", [p - UP * 0.03, p + lean * 0.4 + UP * h * 0.5, top], [0.022, 0.018, 0.013], ll.mix("leaf", "leaf_yellow", 0.25), "LL_Leaf", sides=4, caps=False))
        K.blade(vs, fs, cols, sway, top, a + rng.uniform(-0.4, 0.4), rng.uniform(0.75, 1.10), 0.27, math.radians(rng.uniform(66, 84)), math.radians(rng.uniform(50, 85)), (ll.mix("leaf_dark", "leaf", 0.4), ll.mix("leaf", "leaf_light", rng.uniform(0.3, 0.7))), segs=4, fold=0.10, wide_at=0.42, tip=0.05)
    leaf = K.leaf_object("leaves", vs, fs, cols, [0.15 + 0.6 * s for s in sway], soften=0.35)
    stalk = ll.join("stalks", stems)
    ll.wind(stalk, lambda v: 0.15 * max(0, v.z))
    bv, bf, bc = [], [], []
    for i in range(5):
        a = i * math.tau / 5 + 0.5
        d, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        base = d * 0.30 + UP * rng.uniform(0.62, 0.90)
        p = base.copy()
        for k in range(6):
            side = s * (1 if k % 2 else -1)
            L = 0.27 * (1 - 0.10 * k)
            tip = p + side * L + UP * L * 0.42
            up = p + UP * 0.125
            j = len(bv)
            bv += [p, tip, up, p + d * 0.036, up + d * 0.030]
            bf += [(j, j + 1, j + 2), (j + 3, j + 2, j + 1)]
            bc += ["red", "loop_yellow", ll.mix("red", "orange", 0.3), "red", "orange"]
            p = p + UP * 0.098 + side * 0.018
        stems2 = ll.tube("stalk", [d * 0.12 - UP * 0.03, base, p], [0.015, 0.013, 0.009], ll.mix("leaf", "red", 0.4), "LL_Leaf", sides=4, caps=False)
        ll.wind(stems2, lambda v: 0.15 * max(0, v.z))
        stalk = ll.join("stalks", [stalk, stems2])
    claws = K.leaf_object("claws", bv, bf, bc, [0.2] * len(bv), soften=0.2)
    return ll.join("SM_Heliconia", [stalk, leaf, claws])


@K.asset("nature", "SM_FernClump", views=PLANT_VIEWS)
def fern_clump():
    rng = random.Random(7)
    out = ([], [], [], [], [])
    for i in range(15):
        t = i / 14
        frond(out, (0.03 * math.cos(i * GOLDEN), 0.03 * math.sin(i * GOLDEN), 0.0), i * GOLDEN + rng.uniform(-0.2, 0.2), math.radians(28 + 48 * t), rng.uniform(0.62, 0.82), math.radians(100 - 30 * t), 0.145, 8, (ll.mix("leaf_dark", "leaf", 0.5), ll.mix("leaf_light", "leaf_yellow", 0.3)), fall=0.30, sweep=0.35, segs=4, rib=0.008, stem=0.16)
    vs, fs, cols, sway, ribs = out
    leaf = K.leaf_object("fronds", vs, fs, [tuple(np.clip(c, 0, 1)) for c in cols], [s * 0.8 for s in sway], soften=0.4)
    stems = ll.join("ribs", [ll.tube("rib", pts[:3], rad[:3], ll.mix("leaf", "bark", 0.35), "LL_Leaf", sides=3, caps=False) for pts, rad in ribs])
    ll.wind(stems, lambda v: 0.5 * max(0, v.z))
    return ll.join("SM_FernClump", [leaf, stems])


@K.asset("nature", "SM_GrassTuft_A", views=PLANT_VIEWS)
def grass_a():
    rng = random.Random(2)
    vs, fs, cols, sway = [], [], [], []
    for i in range(26):
        a, r = i * GOLDEN, 0.022 * math.sqrt(i)
        K.blade(vs, fs, cols, sway, (r * math.cos(a), r * math.sin(a), -0.01), a + rng.uniform(-0.6, 0.6), rng.uniform(0.20, 0.36), 0.022, math.radians(rng.uniform(52, 84)), math.radians(rng.uniform(20, 75)), ("leaf", rng.choice(("leaf_light", "leaf_yellow", ll.mix("leaf", "leaf_light", 0.5)))), segs=2, wide_at=0.3, tip=0.05)
    return ll.join("SM_GrassTuft_A", [K.leaf_object("grass", vs, fs, cols, sway, soften=0.6)])


@K.asset("nature", "SM_GrassTuft_B", views=PLANT_VIEWS)
def grass_b():
    """Lalang: tall blades and silver plumes, the wild edge of every field."""
    rng = random.Random(4)
    vs, fs, cols, sway = [], [], [], []
    for i in range(22):
        a, r = i * GOLDEN, 0.030 * math.sqrt(i)
        K.blade(vs, fs, cols, sway, (r * math.cos(a), r * math.sin(a), -0.01), a + rng.uniform(-0.6, 0.6), rng.uniform(0.50, 0.85), 0.026, math.radians(rng.uniform(64, 86)), math.radians(rng.uniform(25, 80)), (ll.mix("leaf", "sage", 0.3), rng.choice(("leaf_yellow", "leaf_light", ll.mix("leaf_light", "timber", 0.25)))), segs=3, wide_at=0.3, tip=0.05)
    for i in range(6):
        a = i * GOLDEN + 1
        b = Vector((0.05 * math.cos(a), 0.05 * math.sin(a), 0))
        lean = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.08, 0.20)
        h = rng.uniform(0.80, 1.05)
        side = Vector((-math.sin(a), math.cos(a), 0))
        k = len(vs)
        p, q, t = b + lean * 0.7 + UP * h * 0.72, b + lean * 0.9 + UP * h * 0.86, b + lean * 1.25 + UP * h
        vs += [b - side * 0.004, b + side * 0.004, p + side * 0.004, p - side * 0.004, q - side * 0.028, q + side * 0.028, t]
        fs += [(k, k + 1, k + 2, k + 3), (k + 3, k + 2, k + 5, k + 4), (k + 4, k + 5, k + 6)]
        cols += [ll.mix("leaf", "timber", 0.4)] * 2 + [ll.mix("timber", "cream", 0.5)] * 2 + ["cream", "cream", "white"]
        sway += [0, 0, 0.6, 0.6, 0.85, 0.85, 1.0]
    return ll.join("SM_GrassTuft_B", [K.leaf_object("grass", vs, fs, cols, sway, soften=0.6)])


@K.asset("nature", "SM_WaterLily", views=PLANT_VIEWS, ground=False)
def water_lily():
    """Pads and two open flowers. The origin is on the water's surface."""
    rng = random.Random(3)
    vs, fs, cols = [], [], []
    for i in range(8):
        a = i * GOLDEN
        r = 0.27 * math.sqrt(i + 0.3)
        s = rng.uniform(0.15, 0.25)
        c, turn = Vector((r * math.cos(a), r * math.sin(a), 0.008 + 0.004 * (i % 3))), rng.random() * math.tau
        k, n = len(vs), 11
        green = K.vary(ll.mix("leaf", ("leaf_dark", "leaf_light", "sage")[i % 3], 0.45), 0.08, rng)
        vs.append(c)
        cols.append(K.dim(green, 1.18))
        for j in range(n + 1):
            t = turn + math.radians(16) + (math.tau - math.radians(32)) * j / n
            vs.append(c + Vector((s * math.cos(t), s * math.sin(t), 0.010 + 0.006 * math.sin(j * 2.1))))
            cols.append(ll.mix(green, "plum" if i % 3 == 0 else "leaf_dark", 0.18))
        fs += [(k, k + 1 + j, k + 2 + j) for j in range(n)]
    pads = K.leaf_object("pads", vs, fs, cols, [0.04] * len(vs), soften=0.7)
    pv, pf, pc = [], [], []
    for (x, y, s, tone) in ((0.04, 0.10, 1.55, "pink"), (-0.42, -0.24, 1.2, "white"), (0.38, -0.30, 0.8, "pink")):
        for ring, (n, L, rise, z) in enumerate(((8, 0.115, 24, 0.018), (7, 0.100, 50, 0.026), (5, 0.080, 72, 0.034))):
            for j in range(n):
                a = (j + 0.5 * ring) * math.tau / n
                h, sd = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
                b = Vector((x, y, z)) + h * 0.010
                d = h * math.cos(math.radians(rise)) + UP * math.sin(math.radians(rise))
                k = len(pv)
                pv += [b, b + (d * L * 0.5 - sd * L * 0.24) * s, b + d * L * s, b + (d * L * 0.5 + sd * L * 0.24) * s]
                pf.append((k, k + 1, k + 2, k + 3))
                c = ll.mix(tone, "white", 0.15 + 0.25 * ring)
                pc += [K.dim(c, 0.86), c, ll.mix(c, "magenta", 0.20 if tone == "pink" else 0.04), c]
        k = len(pv)
        pv += [Vector((x + 0.020 * s * math.cos(q * math.tau / 6), y + 0.020 * s * math.sin(q * math.tau / 6), 0.050 * s)) for q in range(6)] + [Vector((x, y, 0.066 * s))]
        pf += [(k + q, k + (q + 1) % 6, k + 6) for q in range(6)]
        pc += ["orange"] * 6 + ["loop_yellow"]
    return ll.join("SM_WaterLily", [pads, K.leaf_object("flowers", pv, pf, pc, [0.05] * len(pv), soften=0.5)])


def boulder(name, size, seed, tris=360, cuts=13, tone="warm_grey", moss=0.6):
    """A stone with split faces: a lumpy ball sliced by planes, then softened."""
    import bmesh
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        v.co *= 1 + 0.22 * noise.noise(v.co * 1.1 + Vector((seed, 0, 0))) + 0.06 * noise.noise(v.co * 3.0 + Vector((0, seed, 0)))
    for i in range(cuts):
        z = rng.uniform(-0.1, 0.95)
        a = rng.random() * math.tau
        q = math.sqrt(1 - z * z)
        n = Vector((q * math.cos(a), q * math.sin(a), z))
        k = rng.uniform(0.66, 0.86)
        for v in bm.verts:
            over = v.co.dot(n) - k
            if over > 0:
                v.co -= n * over * 0.94
    o = ll.from_bm(name, bm, tone)
    K.place(o, (0, 0, 0), (0, 0, 0), size)
    lo = min(v.co.z for v in o.data.vertices)
    for v in o.data.vertices:
        v.co.z = max(v.co.z - lo - 0.30 * size[2], -0.06)
    K.thin(o, tris)
    K.crisp(o, 17)
    ll.paint(o, tone)
    K.mottle(o, 0.16, 0.30 * size[0], seed, 0.06)
    K.tint(o, lambda p, n, c: c * (0.70 + 0.34 * np.clip(n[:, 2], -0.4, 1))[:, None])
    if moss:
        green = np.array(ll.rgb(ll.mix("sage", "leaf", 0.35)))

        def grow(p, n, c):
            w = np.array([noise.noise(Vector(q) * 2.4 + Vector((seed, 1, 2))) for q in p])
            m = np.clip(K.smooth01((n[:, 2] - 0.35) * 1.5 + w * 0.9) * moss, 0, 0.8)[:, None]
            return c * (1 - m) + green * m
        K.tint(o, grow)
    return o


@K.asset("nature", "SM_Rock_A", views=PLANT_VIEWS)
def rock_a():
    return ll.join("SM_Rock_A", [boulder("rock", (0.92, 0.74, 0.62), 5, 380)])


@K.asset("nature", "SM_Rock_B", views=PLANT_VIEWS)
def rock_b():
    a = boulder("rock", (0.78, 0.62, 0.40), 11, 240, tone=ll.mix("warm_grey", "terracotta", 0.12), moss=0.4)
    b = K.place(boulder("rock", (0.46, 0.40, 0.34), 17, 170, moss=0.7), (0.92, -0.22, 0), (0, 0, 40))
    c = K.place(boulder("rock", (0.27, 0.24, 0.18), 23, 110, tone=ll.mix("warm_grey", "white", 0.15), moss=0.3), (-0.60, -0.62, 0), (0, 0, 110))
    return ll.join("SM_Rock_B", [a, b, c])
