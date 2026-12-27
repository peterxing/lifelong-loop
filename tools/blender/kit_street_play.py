"""Places to play: the dragon, the modern playground, swings, exercise bars and a hoop. Registered by kit_street.py."""
import math
import random

import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from kit_street import STEEL, STEEL_DARK, STEEL_LIGHT, base_plate, post
from kit_street_road import CONCRETE, Ground
from mathutils import Matrix, Vector, noise

SAND = "E6CFA0"


def mosaic(o, tone, size=0.16, seed=0):
    """Recolour flat faces as small square tiles. tone(x, z, i, j, rng) is asked once per tile, at its middle."""
    at = o.data.color_attributes["Color"]
    done = {}
    for q in o.data.polygons:
        i, j = math.floor(q.center.x / size), math.floor(q.center.z / size)
        if (i, j) not in done:
            done[i, j] = tone((i + 0.5) * size, (j + 0.5) * size, i, j, random.Random(i * 7919 + j * 104729 + seed))
        c = done[i, j]
        if c is not None:
            for li in q.loop_indices:
                at.data[li].color = (*ll.rgb(c), 1)
    return o


def slide(name, path, w, floor, side, lip=0.16, thick=0.05, rail=None, chips=None):
    """A slide along path [(y, z), ...] running away in -Y, centred on x = 0: a smooth bed between two raised cheeks."""
    n = len(path)
    hw = w / 2
    p = []
    top = [[(-hw, y, z), (-hw * 0.5, y, z - 0.012), (0, y, z - 0.016), (hw * 0.5, y, z - 0.012), (hw, y, z)] for y, z in path]
    bed = K.loft("bed", top, floor, "LL_Gloss" if chips is None else "LL_Paint", closed=False, angle=70)
    if bed.data.polygons[0].normal.z < 0:
        bed.data.flip_normals()
    p.append(bed)
    under = K.loft("under", [[(-hw, y, z - thick - 0.02), (hw, y, z - thick - 0.02)] for y, z in path], K.dim(floor, 0.8), closed=False, angle=70)
    if under.data.polygons[0].normal.z > 0:
        under.data.flip_normals()
    p.append(under)
    for s in (-1, 1):
        ring = lambda y, z: [(s * hw, y, z - thick - 0.02), (s * (hw + 0.055), y, z - thick - 0.02), (s * (hw + 0.055), y, z + lip), (s * (hw + 0.028), y, z + lip + 0.022), (s * hw, y, z + lip)]
        rings = [ring(y, z) for y, z in path]
        cheek = K.loft("cheek", rings, side, "LL_Gloss", angle=45)
        p.append(cheek)
    return p


def sand_pit(w, d, seed=1, z=0.11):
    """A raised kerb with a tiled cap, and raked sand inside."""
    p, rng = [], random.Random(seed)
    hw, hd, t, h = w / 2, d / 2, 0.30, 0.24
    p.append(K.plate("kerb", K.rrect(-hw, -hd, hw, hd, 0.35, 4), 0, h, CONCRETE, r=0.015, holes=[K.rrect(-hw + t, -hd + t, hw - t, hd - t, 0.16, 3)]))
    items = []
    tones = ("terracotta", ll.mix("cream", "terracotta", 0.25), "terracotta", ll.mix("teal", "cream", 0.25))
    L = 0.30
    for s in (-1, 1):
        for k in range(int((w - 1.1) / L)):
            x = -w / 2 + 0.55 + k * L
            items.append((((x + 0.008, s * (hd - t / 2) - 0.125, h + 0.002), (x + L - 0.008, s * (hd - t / 2) - 0.125, h + 0.002), (x + L - 0.008, s * (hd - t / 2) + 0.125, h + 0.002), (x + 0.008, s * (hd - t / 2) + 0.125, h + 0.002)), K.vary(tones[k % 4], 0.06, rng)))
        for k in range(int((d - 1.1) / L)):
            y = -d / 2 + 0.55 + k * L
            items.append((((s * (hw - t / 2) - 0.125, y + 0.008, h + 0.002), (s * (hw - t / 2) + 0.125, y + 0.008, h + 0.002), (s * (hw - t / 2) + 0.125, y + L - 0.008, h + 0.002), (s * (hw - t / 2) - 0.125, y + L - 0.008, h + 0.002)), K.vary(tones[k % 4], 0.06, rng)))
    p.append(F.quads("tiles", items))
    n, m = 16, max(8, int(16 * d / w))
    vs = []
    for i in range(n + 1):
        for j in range(m + 1):
            x, y = (-hw + t - 0.02) + (w - 2 * t + 0.04) * i / n, (-hd + t - 0.02) + (d - 2 * t + 0.04) * j / m
            vs.append((x, y, z + 0.055 * noise.noise(Vector((x * 0.55 + seed, y * 0.55, 0))) + 0.025 * noise.noise(Vector((x * 1.7, y * 1.7 + seed, 3)))))
    sand = ll.mesh("sand", vs, [(i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(n) for j in range(m)], SAND, smooth=True)
    K.mottle(sand, 0.05, 0.9, seed, 0.03)
    p.append(sand)
    return p


def sandcastle(at):
    p = [K.lathe("tower", [(0.105, 0), (0.085, 0.15), (0.092, 0.152), (0.092, 0.185), (0, 0.185)], (0, 0, 0), K.dim(SAND, 0.90), sides=9)]
    p += [K.lathe("tower", [(0.070, 0), (0.055, 0.10), (0.060, 0.102), (0.060, 0.125), (0, 0.125)], (x, y, 0), K.dim(SAND, 0.86), sides=8) for x, y in ((0.17, 0.05), (-0.13, 0.13), (0.03, -0.17))]
    p += [ll.tube("stick", [(0, 0, 0.18), (0, 0, 0.32)], 0.005, "timber", sides=4), K.double(ll.mesh("pennant", [(0, 0, 0.32), (0, 0, 0.25), (0.09, 0, 0.285)], [(0, 1, 2)], "coral", "LL_Cloth"))]
    b = [K.lathe("bucket", [(0.060, 0), (0.082, 0.13), (0.088, 0.132), (0.088, 0.145), (0.076, 0.140), (0.058, 0.02), (0, 0.02)], (0.40, -0.10, 0.01), "loop_yellow", "LL_Gloss", sides=12), ll.tube("hoop", [(0.40 + 0.086 * math.cos(a), -0.10, 0.15 + 0.075 * math.sin(a)) for a in (math.pi * k / 6 for k in range(7))], 0.006, "coral", "LL_Gloss", sides=4)]
    s = [ll.tube("handle", [(0.22, -0.34, 0.03), (0.33, -0.36, 0.045)], 0.013, "teal", "LL_Gloss", sides=6), K.slab("blade", (0.10, 0.075, 0.010), (0.385, -0.368, 0.035), "teal", "LL_Gloss", r=0.003, rot=(0, -8, -10))]
    return K.place(ll.join("castle", p + b + s), at)


# ---------------------------------------------------------------- the dragon

@K.asset("street", "SM_DragonPlayground", views=[(8, 0.18, 1.2), (-38, 0.30, 1.15), (150, 0.35, 1.15), (10, 1.3, 1.1)], size=(1100, 700), ao_distance=1.4)
def dragon():
    """In the spirit of the 1979 HDB dragon: a tiled head you climb inside, slides from either cheek, a spine of steel rings, sand."""
    p, rng = sand_pit(11.4, 8.2, 3), random.Random(4)
    tile = 0.19
    ox = -2.55                                             # where the head stands
    head = [(-0.62, 0.0), (-0.70, 0.55), (-0.92, 0.98), (-1.40, 1.02), (-1.86, 1.06), (-2.06, 1.24), (-1.98, 1.44), (-1.55, 1.50), (-1.05, 1.54), (-0.84, 1.70), (-1.02, 1.88), (-1.55, 1.92), (-2.02, 1.96), (-2.32, 2.12), (-2.42, 2.42), (-2.26, 2.68), (-1.98, 2.70), (-1.84, 2.54), (-1.62, 2.52),
            (-1.36, 2.72), (-1.16, 3.02), (-0.92, 3.14), (-0.84, 3.52), (-0.52, 3.86), (-0.40, 3.52), (-0.50, 3.18), (-0.14, 3.20), (0.16, 3.46), (0.44, 3.42), (0.46, 3.10), (0.24, 2.84), (0.62, 2.78), (0.84, 2.52), (0.70, 2.26), (0.44, 2.16), (0.70, 1.70), (0.86, 0.95), (0.96, 0.0)]
    outline = K.ccw(K.round_poly([(x, z) for x, z in head], 0.13, 2))
    door = K.round_poly([(-0.44, 1.46), (0.36, 1.46), (0.36, 2.06), (0.20, 2.40), (-0.28, 2.40), (-0.44, 2.06)], 0.14, 3)
    low = K.round_poly([(-0.30, 0.02), (0.44, 0.02), (0.40, 0.86), (0.07, 1.04), (-0.24, 0.86)], 0.10, 3)
    ex, ez = -1.02, 2.42
    ink, white, gold = ll.mix("navy", "charcoal", 0.5), ll.mix("loop_cream", "white", 0.3), "loop_yellow"
    inner = K.offset_loop(outline, -0.17)
    fire, coral, jade = ll.mix("orange", "terracotta", 0.35), "coral", ll.mix("teal", "loop_green", 0.4)

    def tone(x, z, i, j, g):
        if not K.inside((x, z), inner):                    # a border of jade tiles
            return K.vary(ll.mix(jade, "loop_cream", 0.0 if g.random() < 0.75 else 0.35), 0.07, g)
        k = g.random()
        if z > 2.95 or (x > 0.1 and z > 2.2):              # horns, crest and mane in gold
            return K.vary(gold if k < 0.7 else fire, 0.06, g)
        if -2.4 < x < -0.86 and 0.9 < z < 1.6:             # lower jaw
            return K.vary(coral if k < 0.7 else ll.mix(coral, white, 0.45), 0.06, g)
        return K.vary(fire if k < 0.58 else coral if k < 0.80 else gold if k < 0.92 else white, 0.06, g)

    T, HW = 0.22, 0.88                                     # cheek thickness, and half the head's width
    us, vs = [tile * k for k in range(-13, 6)], [tile * k for k in range(1, 21)]
    eye = [(K.circle(0.33, 20, (ex, ez)), jade), (K.circle(0.27, 20, (ex, ez)), white), (K.circle(0.175, 16, (ex, ez)), "sea"), (K.circle(0.10, 14, (ex - 0.02, ez)), ink), (K.circle(0.035, 8, (ex - 0.06, ez + 0.05)), "white")]
    crown = [(-2.36, 2.52), (-2.14, 2.62), (-1.92, 2.52), (-1.62, 2.44), (-1.38, 2.62), (-1.14, 2.94), (-0.86, 3.04), (-0.45, 3.06), (-0.10, 3.08), (0.20, 2.76), (0.56, 2.68)]
    sea = ll.mix("sea", "sky", 0.35)
    above = lambda x, z: z > float(np.interp(x, [q[0] for q in crown], [q[1] for q in crown])) - 0.06
    parts = []
    for s in (-1, 1):
        outer = mosaic(S.FLAT.sheet("cheek", outline, [door, low, eye[0][0]], (), us, vs, color=fire, mat="LL_Gloss"), tone, tile, 11)
        look = S.FLAT.sheet("eye", eye[0][0], (), eye[1:], color=jade, mat="LL_Gloss")
        inside_ = mosaic(S.FLAT.sheet("cheek_in", outline, [door, low], [], us, [q for q in vs if q > 2.4] + [1.4], depth=T, color=sea, mat="LL_Gloss", flip=True), lambda x, z, i, j, g: tone(x, z, i, j, g) if above(x, z) else sea, tile, 11)
        rim = S.FLAT.edge("rim", outline, [(-0.02, 0.0, 0), (0, 0.02, 60), (0, T, 90)], jade, "LL_Gloss", hole=False)
        holes = [S.FLAT.edge("door", K.ccw(q), [(0.05, -0.004, 0), (0.0, -0.004, 0), (0, T, 90)], gold, "LL_Gloss") for q in (door, low)]
        o = ll.join("side", [outer, look, inside_, rim] + holes)
        if s > 0:                                          # the far cheek is the same drawing seen from behind
            o.data.transform(Matrix.Diagonal((1, -1, 1, 1)))
            o.data.flip_normals()
        o.data.transform(Matrix.Translation((ox, s * HW, 0)))
        o.data.update()
        parts.append(o)
    p += parts
    # between the cheeks: a tiled roof from snout to mane, a blue throat, a platform and steps up from behind
    def bridge(path, color, name="strip", mat="LL_Gloss", up=True):
        w = HW - T + 0.02
        vs_ = [(ox + x, s * w, z) for x, z in path for s in (-1, 1)]
        fs = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(path) - 1)]
        o = ll.mesh(name, vs_, fs if up else [f[::-1] for f in fs], color, mat)
        return K.crisp(o, 30)
    p += [bridge(crown[::-1], gold), bridge([(x, z - 0.10) for x, z in crown], sea, up=True)]
    p += [bridge([(-1.98, 1.36), (-1.55, 1.42), (-1.05, 1.47)][::-1], "coral"), bridge([(-1.98, 1.14), (-1.42, 1.10), (-0.92, 1.06)], coral), bridge([(-2.28, 2.20), (-2.0, 2.04), (-1.55, 2.0), (-1.02, 1.96)], "coral")]
    p.append(bridge([(-2.34, 2.52), (-2.36, 2.34), (-2.28, 2.20)], fire))
    p.append(K.slab("platform", (1.86, 2 * HW - 2 * T + 0.02, 0.10), (ox - 0.10, 0, 1.36), ll.mix("terracotta", "cream", 0.35), r=0.01))
    for k in range(6):                                     # rungs inside, from the sand to the platform
        p.append(ll.tube("rung", [(ox + 0.70, -0.62, 0.32 + 0.20 * k), (ox + 0.70, 0.62, 0.32 + 0.20 * k)], 0.020, "loop_yellow", "LL_Gloss", sides=6, caps=False))
    # curled nostril and whiskers on each cheek, two small fangs
    for s in (-1, 1):
        y = s * (HW + 0.03)
        curl = [(ox - 2.20 + 0.13 * (1 - k / 14) * math.cos(k * 0.62 + 0.4), y, 2.42 + 0.13 * (1 - k / 14) * math.sin(k * 0.62 + 0.4)) for k in range(13)]
        p.append(ll.tube("nostril", curl, [0.030 - 0.0012 * k for k in range(13)], white, "LL_Gloss", sides=6))
        wh = K.spline([(ox - 2.18, y, 2.10), (ox - 2.52, y + s * 0.10, 1.98), (ox - 2.72, y + s * 0.16, 2.22), (ox - 2.62, y + s * 0.18, 2.44)], 4)
        p.append(ll.tube("whisker", wh, [0.034 - 0.0018 * k for k in range(len(wh))], gold, "LL_Gloss", sides=6))
        for x, z, h in ((-1.86, 1.95, -0.17), (-1.60, 1.92, -0.13), (-1.72, 1.46, 0.15)):
            p.append(K.lathe("fang", [(0.052, 0), (0.030, abs(h) * 0.6), (0, abs(h))], (ox + x, s * (HW - 0.10), z), white, "LL_Gloss", sides=8, rot=(180 if h < 0 else 0, 0, 0)))
    # a slide from each side
    path = [(-HW + 0.10, 1.46), (-HW - 0.12, 1.45), (-HW - 0.42, 1.30), (-HW - 1.00, 0.86), (-HW - 1.58, 0.44), (-HW - 1.92, 0.29), (-HW - 2.22, 0.255), (-HW - 2.42, 0.25)]
    for s in (0, 180):
        sl = slide("slide", path, 0.66, ll.mix("concrete", "cream", 0.45), jade if s == 0 else fire, lip=0.17)
        for o in sl:
            K.place(o, (0, 0, 0), (0, 0, s))
            K.place(o, (ox - 0.04, 0, 0))
        p += sl
        q = K.slab("prop", (0.60, 0.14, 0.62), (0, -HW - 0.85, 0.10), ll.mix("concrete", "cream", 0.3), r=0.02)
        p.append(K.place(K.place(q, (0, 0, 0), (0, 0, s)), (ox - 0.04, 0, 0)))

    # the spine: rings of every colour along an S, tied by rails to climb on
    spine = K.spline([(ox + 0.55, 0.0, 1.42), (ox + 1.55, 0.35, 1.52), (ox + 2.75, 1.25, 1.12), (ox + 4.05, 0.85, 1.32), (ox + 5.05, -0.55, 1.08), (ox + 6.15, -1.15, 0.86), (ox + 7.05, -0.55, 0.62)], 4)
    n = len(spine)
    radius = lambda t: 0.84 - 0.50 * t ** 1.25
    frames = []
    for i in range(n):
        a, b = Vector(spine[max(0, i - 1)]), Vector(spine[min(n - 1, i + 1)])
        d = (b - a).normalized()
        d = Vector((d.x, d.y, d.z * 0.35)).normalized()
        side = d.cross(Vector((0, 0, 1))).normalized()
        frames.append((Vector(spine[i]), side, side.cross(d).normalized(), radius(i / (n - 1))))
    rail = lambda ang, r_: [c + side * math.cos(ang) * r * r_ + up * math.sin(ang) * r * r_ for c, side, up, r in frames]
    for deg, c, rr in ((-68, "sea", 0.024), (-112, "sea", 0.024), (0, "loop_yellow", 0.022), (180, "loop_yellow", 0.022), (90, "coral", 0.026)):
        p.append(ll.tube("rail", rail(math.radians(deg), 0.985), rr, c, "LL_Gloss", sides=4))
    hues = ("red", "orange", "loop_yellow", "leaf_light", "teal", "sea", "lilac")
    for k, i in enumerate(range(1, n, 2)):
        c, side, up, r = frames[i]
        m = 16 if r > 0.55 else 13
        p.append(ll.tube("ring", [c + side * math.cos(a) * r + up * math.sin(a) * r for a in (q * math.tau / m for q in range(m))], 0.036, hues[k % 7], "LL_Gloss", sides=5, closed=True))
        if k % 2 == 0:                                     # feet down into the sand
            for s in (-1, 1):
                a = math.radians(-90 + s * 34)
                q = c + side * math.cos(a) * r + up * math.sin(a) * r
                if q.z > 0.14:
                    p.append(ll.tube("leg", [q, (q.x, q.y, 0.05)], 0.030, hues[k % 7], "LL_Gloss", sides=6, caps=False))
    # treads along the belly so small feet can run up the dragon's back
    for i in range(0, n - 1):
        c, side, up, r = frames[i]
        a, b = (c + side * math.cos(math.radians(t)) * r * 0.97 + up * math.sin(math.radians(t)) * r * 0.97 for t in (-112, -68))
        p.append(ll.tube("tread", [a, b], 0.022, "loop_yellow", "LL_Gloss", sides=4, caps=False))
    # and a flame of a tail
    c, side, up, r = frames[-1]
    d = (Vector(spine[-1]) - Vector(spine[-3])).normalized()
    flame = K.round_poly([(-0.18, -0.26), (0.30, -0.22), (0.82, -0.02), (1.02, 0.42), (1.00, 0.95), (0.80, 0.62), (0.66, 0.56), (0.68, 1.02), (0.44, 0.66), (0.30, 0.46), (0.22, 0.72), (0.02, 0.34), (-0.18, 0.24)], 0.06, 2)
    fl = S.FLAT.sheet("tail", K.ccw(flame), (), (), [tile * k for k in range(-1, 7)], [tile * k for k in range(-1, 7)], color=fire, mat="LL_Gloss")
    mosaic(fl, lambda x, z, i, j, g: K.vary(gold if z > 0.45 else fire if g.random() < 0.6 else coral, 0.07, g), tile, 5)
    bk = S.FLAT.sheet("tail", K.ccw(flame), (), (), [tile * k for k in range(-1, 7)], [tile * k for k in range(-1, 7)], depth=0.16, color=fire, mat="LL_Gloss", flip=True)
    mosaic(bk, lambda x, z, i, j, g: K.vary(gold if z > 0.45 else fire if g.random() < 0.6 else coral, 0.07, g), tile, 5)
    tail = ll.join("tail", [fl, bk, S.FLAT.edge("tail_rim", K.ccw(flame), [(-0.02, 0, 0), (0, 0.02, 60), (0, 0.14, 90), (-0.02, 0.16, 120)], jade, "LL_Gloss", hole=False)])
    tail.data.transform(Matrix.Translation(c) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z") @ Matrix.Translation((0, -0.08, 0)))
    tail.data.update()
    p.append(tail)
    p.append(ll.tube("tail_post", [(c.x + d.x * 0.35, c.y + d.y * 0.35, 0.05), (c.x + d.x * 0.35, c.y + d.y * 0.35, c.z - 0.12)], 0.05, jade, "LL_Gloss", sides=8))
    p.append(sandcastle((2.2, -2.75, 0.13)))
    body = ll.join("SM_DragonPlayground", p)
    body.data.transform(Matrix.Translation((0.0, 0, 0)))
    return K.grade(body, 0.90, 1.03, 0, 2.2)


# ---------------------------------------------------------------- the modern one

@K.asset("street", "SM_Playground_Modern", views=[(26, 0.28, 1.15), (-40, 0.35, 1.15), (10, 1.3, 1.1)], size=(1100, 700), ao_distance=1.1)
def modern():
    """The playground downstairs today: soft floor, two towers, a bridge, a wavy slide and a wall of holds."""
    p, rng = [], random.Random(6)
    blob = K.spline([(-4.6, -1.4), (-3.0, -3.3), (0.2, -3.0), (2.8, -3.5), (4.8, -1.6), (4.5, 1.6), (2.2, 3.1), (-0.8, 2.6), (-3.4, 3.2), (-4.9, 1.2)], 5, closed=True)
    pool = K.spline([(-4.0, -1.2), (-2.4, -2.6), (-0.6, -2.2), (0.2, -1.0), (-1.2, 0.4), (-3.2, 0.6)], 4, closed=True)
    isle = K.spline([(1.6, -2.7), (3.6, -2.6), (4.2, -1.2), (3.2, -0.2), (1.8, -0.9)], 4, closed=True)
    floor = Ground(0.05).sheet("floor", K.ccw(blob), (), [(K.ccw(pool), ll.mix("sea", "sky", 0.30)), (K.ccw(isle), "loop_yellow"), (K.circle(0.42, 14, (-2.9, -1.0)), "loop_cream"), (K.circle(0.30, 12, (-1.7, -1.5)), "loop_cream"), (K.circle(0.24, 12, (2.9, -1.6)), "coral")], [-3, -1.5, 0, 1.5, 3], [-2, -0.6, 0.8, 2], color=ll.mix("coral", "terracotta", 0.35))
    K.mottle(floor, 0.03, 0.8, 2)
    p += [floor, S.Skin.edge(Ground(0.05), "floor_edge", K.ccw(blob), [(0, 0, 0), (0.03, 0.02, 60), (0.03, 0.05, 90)], ll.mix("coral", "terracotta", 0.55), hole=False)]
    teal, yellow, post_c = ll.mix("teal", "loop_green", 0.3), "loop_yellow", "loop_green"

    def tower(cx, cy, s, h, top, roof=None):
        q = []
        for x in (-s, s):
            for y in (-s, s):
                q += [K.lathe("post", [(0.062, 0.04), (0.062, 0.35), (0.060, top - 0.02), (0.045, top + 0.02), (0, top + 0.035)], (cx + x, cy + y, 0), post_c, "LL_Gloss", sides=10, angle=40), K.lathe("collar", [(0.078, 0), (0.078, 0.06)], (cx + x, cy + y, h - 0.03), yellow, "LL_Gloss", sides=10)]
        q += [K.slab("deck", (2 * s + 0.02, 2 * s + 0.02, 0.07), (cx, cy, h - 0.07), ll.mix("charcoal", "steel", 0.35), r=0.012)]
        if roof:
            z = top - 0.16
            q.append(K.lathe("roof", [(s * 1.75, z), (s * 1.78, z + 0.05), (s * 0.95, z + 0.42), (0, z + 0.86)], (0, 0, 0), roof, "LL_Gloss", sides=4, rot=(0, 0, 0), angle=30))
            K.place(q[-1], (0, 0, 0), (0, 0, 45))
            K.place(q[-1], (cx, cy, 0))
            q.append(ll.sphere("finial", 0.09, (cx, cy, z + 0.90), yellow, "LL_Gloss", detail=2))
        return q

    def panel(x0, y0, x1, y1, z0, z1, c, holes=()):
        """A rounded plastic panel standing between two posts."""
        L = math.hypot(x1 - x0, y1 - y0)
        o = K.plate("panel", K.rrect(-L / 2, z0, L / 2, z1, 0.10, 3), -0.014, 0.014, c, "LL_Gloss", r=0.006, holes=holes, rot=(90, 0, 0))
        K.place(o, (0, 0, 0), (0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0))))
        return K.place(o, ((x0 + x1) / 2, (y0 + y1) / 2, 0))

    ax, ay, s = -1.35, 0.55, 0.62
    bx, by, t = 1.85, 0.75, 0.52
    H1, H2 = 1.45, 1.05
    p += tower(ax, ay, s, H1, 3.05, "coral") + tower(bx, by, t, H2, 2.05)
    # big tower: a back panel with a porthole, a sun wheel to spin
    p += [panel(ax - s, ay + s, ax + s, ay + s, H1 + 0.10, H1 + 0.95, teal, [K.circle(0.20, 16, (0.0, H1 + 0.55))]), panel(ax - s, ay - s, ax - s, ay + s, H1 + 0.10, H1 + 0.80, yellow, [K.circle(0.10, 12, (-0.24, H1 + 0.48)), K.circle(0.14, 14, (0.16, H1 + 0.46))])]
    p.append(panel(bx - t, by + t, bx + t, by + t, H2 + 0.10, H2 + 0.75, "coral", [A.star(0.17, 5, 0.5, (0, H2 + 0.44))]))
    # wavy slide from the big tower towards the front
    path = K.spline([(-s + 0.02, H1), (-s - 0.28, H1 - 0.05), (-s - 0.95, H1 - 0.58), (-s - 1.35, H1 - 0.70), (-s - 2.00, H1 - 1.18), (-s - 2.35, 0.27), (-s - 2.80, 0.23)], 2)
    sl = slide("slide", path, 0.50, yellow, yellow, lip=0.20, thick=0.02)
    for o in sl:
        K.place(o, (ax, ay, 0))
    p += sl + [K.pipe("hood", [(ax - 0.30, ay - s - 0.10, H1 + 0.02), (ax - 0.30, ay - s - 0.10, H1 + 0.82), (ax + 0.30, ay - s - 0.10, H1 + 0.82), (ax + 0.30, ay - s - 0.10, H1 + 0.02)], 0.026, "coral", "LL_Gloss", 7, bend=0.18, seg=3)]
    # climbing wall leaning on its left side, with holds
    o = K.plate("wall", K.rrect(-0.60, 0.0, 0.60, 1.62, 0.10, 3), -0.03, 0.03, ll.mix("sea", "sky", 0.25), "LL_Gloss", r=0.010, rot=(90, 0, 0))
    holds = [o]
    for k in range(13):
        x, z = -0.42 + 0.28 * (k % 4) + rng.uniform(-0.05, 0.05), 0.24 + 0.34 * (k // 4) + rng.uniform(-0.05, 0.05)
        holds.append(K.lathe("hold", [(0.062, 0), (0.055, 0.03), (0.030, 0.050), (0, 0.052)], (x, -0.03, z), ("coral", yellow, "leaf_light", "loop_cream")[k % 4], "LL_Gloss", sides=7, rot=(90, 0, 0)))
    w = ll.join("wall", holds)
    K.place(w, (0, 0, 0), (-24, 0, 0))
    K.place(w, (0, 0, 0), (0, 0, -90))
    p.append(K.place(w, (ax - s - 0.70, ay, 0.03)))
    # net bridge to the small tower
    x0, x1, n = ax + s, bx - t, 9
    line = [(x0 + (x1 - x0) * k / n, H1 + (H2 - H1) * k / n - 0.16 * math.sin(math.pi * k / n)) for k in range(n + 1)]
    p += [K.slab("plank", ((x1 - x0) / n * 0.78, 0.62, 0.045), ((line[k][0] + line[k + 1][0]) / 2, ay + 0.08, (line[k][1] + line[k + 1][1]) / 2 - 0.05), (yellow, "coral")[k % 2], "LL_Gloss", r=0.010) for k in range(n)]
    for sd in (-1, 1):
        y = ay + 0.08 + sd * 0.36
        p += [ll.tube("rope", [(x, y, z) for x, z in line], 0.016, "charcoal", sides=5), ll.tube("rope", [(x, y, z + 0.62) for x, z in line], 0.020, "charcoal", sides=5)]
        p += [ll.tube("mesh", [(line[k][0], y, line[k][1]), (line[k + 1][0], y, line[k + 1][1] + 0.62)], 0.009, "charcoal", sides=4, caps=False) for k in range(n)] + [ll.tube("mesh", [(line[k + 1][0], y, line[k + 1][1]), (line[k][0], y, line[k][1] + 0.62)], 0.009, "charcoal", sides=4, caps=False) for k in range(n)]
    # steps up the small tower and an arch of monkey bars on the right
    for k in range(3):
        p.append(K.slab("step", (0.70, 0.30, 0.06), (bx, by - t - 0.75 + 0.27 * k, 0.24 + 0.27 * k), ll.mix("charcoal", "steel", 0.35), r=0.014))
    for sd in (-1, 1):
        p.append(K.profile_x("string", K.round_poly([(by - t - 0.98, 0.04), (by - t - 0.72, 0.04), (by - t + 0.02, H2 - 0.20), (by - t + 0.02, H2 + 0.02), (by - t - 0.18, H2 + 0.02), (by - t - 0.98, 0.30)], 0.05, 2), bx + sd * 0.38 - 0.02, bx + sd * 0.38 + 0.02, teal, "LL_Gloss", r=0.006))
        p.append(K.pipe("handrail", [(bx + sd * 0.38, by - t - 0.86, 0.12), (bx + sd * 0.38, by - t - 0.86, 0.95), (bx + sd * 0.38, by - t, H2 + 0.78), (bx + sd * 0.38, by - t, H2)], 0.021, yellow, "LL_Gloss", 7, bend=0.12, seg=2))
    arc = [(bx + t + 0.06 + 2.05 * k / 10, 1.62 + 0.52 * math.sin(math.pi * k / 10) - 0.10 * k / 10) for k in range(11)]
    for sd in (-1, 1):
        y = by + sd * 0.34
        p.append(ll.tube("arch", [(x, y, z) for x, z in arc] + [(arc[-1][0] + 0.10, y, 1.0), (arc[-1][0] + 0.10, y, 0.04)], 0.032, "coral", "LL_Gloss", sides=7))
    p += [ll.tube("bar", [(x, by - 0.34, z), (x, by + 0.34, z)], 0.020, yellow, "LL_Gloss", sides=6, caps=False) for x, z in arc[1:]] + [ll.tube("bar", [(arc[-1][0] + 0.10, by - 0.34, z), (arc[-1][0] + 0.10, by + 0.34, z)], 0.020, yellow, "LL_Gloss", sides=6, caps=False) for z in (0.40, 0.72, 1.04)]
    # a springy duck
    dx, dy = 3.0, -1.6
    coil = [(dx + 0.075 * math.cos(k * 0.9), dy + 0.075 * math.sin(k * 0.9), 0.06 + 0.011 * k) for k in range(28)]
    p.append(ll.tube("spring", coil, 0.016, "steel", "LL_Metal", sides=5))
    duck = A.blob([(-0.30, 0.52), (-0.42, 0.72), (-0.30, 0.66), (-0.05, 0.62), (0.10, 0.74), (0.06, 0.92), (0.20, 1.06), (0.36, 0.98), (0.38, 0.84), (0.30, 0.70), (0.34, 0.54), (0.20, 0.38), (-0.12, 0.36)], 3)
    for y in (-0.10, 0.10):
        o = K.plate("duck", duck, -0.013, 0.013, yellow, "LL_Gloss", r=0.006, rot=(90, 0, 0), at=(dx, dy + y, 0))
        p.append(o)
        p.append(K.decal("eye", K.circle(0.028, 9, (0.24, 0.92)), (dx, dy + y - 0.0142, 0), "charcoal"))
    p += [K.slab("saddle", (0.30, 0.20, 0.05), (dx - 0.06, dy, 0.60), "coral", "LL_Gloss", r=0.018), ll.tube("grip", [(dx + 0.15, dy - 0.21, 0.82), (dx + 0.15, dy + 0.21, 0.82)], 0.018, "coral", "LL_Gloss", sides=7), ll.tube("pegs", [(dx + 0.10, dy - 0.21, 0.46), (dx + 0.10, dy + 0.21, 0.46)], 0.018, "coral", "LL_Gloss", sides=7), K.slab("beak", (0.13, 0.17, 0.05), (dx + 0.41, dy, 0.87), "orange", "LL_Gloss", r=0.016)]
    return K.grade(ll.join("SM_Playground_Modern", p), 0.88, 1.03, 0, 1.8)


# ---------------------------------------------------------------- swings, bars and hoop

@K.asset("street", "SM_SwingSet", views=[(28, 0.25, 1.1), (205, 0.35, 1.1)], ao_distance=0.8, extra={"swings": "swing_1 and swing_2 turn about X at their origins on the top bar"})
def swings():
    """Two swings on an A-frame: one flat seat, one with a back for small riders."""
    p, z = [], 2.35
    c = "coral"
    p.append(ll.tube("beam", [(-1.75, 0, z), (1.75, 0, z)], 0.052, "loop_yellow", "LL_Gloss", sides=10))
    for s in (-1, 1):
        for y in (-0.85, 0.85):
            p += [ll.tube("leg", [(s * 1.62, 0, z), (s * 1.86, y, 0.02)], 0.042, c, "LL_Gloss", sides=8), K.lathe("foot", [(0.085, 0), (0.085, 0.012), (0.045, 0.025)], (s * 1.86, y, 0), STEEL_DARK, sides=10)]
        p += [ll.tube("tie", [(s * 1.775, -0.55, 0.85), (s * 1.775, 0.55, 0.85)], 0.030, c, "LL_Gloss", sides=7, caps=False), ll.sphere("joint", 0.075, (s * 1.62, 0, z), "loop_yellow", "LL_Gloss", detail=1)]
    p += [K.decal("mat", K.rrect(x - 0.45, -1.15, x + 0.45, 1.15, 0.22, 4), (0, 0, 0.012), ll.mix("sea", "sky", 0.25), (0, 0, 0)) for x in (-0.78, 0.78)]
    frame = K.grade(ll.join("SM_SwingSet", p), 0.90, 1.03)
    out = [frame]
    for i, x in enumerate((-0.78, 0.78)):
        q = []
        for s in (-1, 1):
            hx = x + s * 0.24
            q += [K.slab("hanger", (0.045, 0.045, 0.10), (hx, 0, z - 0.135), "steel", "LL_Metal", r=0.006)]
            q += [ll.tube("chain", [(hx, 0, z - 0.12), (x + s * 0.245, 0, 1.35), (x + s * 0.25, 0, 0.60)], 0.011, "steel", "LL_Metal", sides=4, caps=False), ll.tube("grip", [(x + s * 0.2465, 0, 1.18), (x + s * 0.248, 0, 0.86)], 0.017, "loop_yellow", "LL_Gloss", sides=6)]
        if i == 0:
            q.append(K.slab("seat", (0.50, 0.20, 0.045), (x, 0, 0.555), "charcoal", "LL_Gloss", r=0.018, seg=2))
        else:
            q += [K.stack("seat", K.rrect(-0.25, -0.17, 0.25, 0.17, 0.08, 3), [(0.03, 0), (0.0, 0.02), (0.0, 0.045), (0.03, 0.055), (0.08, 0.040)], "loop_green", "LL_Gloss", (x, 0, 0.55), angle=60), K.plate("back", K.rrect(-0.23, 0.0, 0.23, 0.30, 0.10, 3), -0.014, 0.014, "loop_green", "LL_Gloss", r=0.006, rot=(82, 0, 0), at=(x, 0.17, 0.60)), ll.tube("bar", [(x - 0.25, -0.13, 0.80), (x + 0.25, -0.13, 0.80)], 0.016, "loop_yellow", "LL_Gloss", sides=6)]
            q += [ll.tube("side", [(x + s * 0.25, -0.13, 0.80), (x + s * 0.25, 0.17, 0.80)], 0.013, "loop_yellow", "LL_Gloss", sides=5) for s in (-1, 1)]
        out.append(K.pivot(ll.join(f"swing_{i + 1}", q), (x, 0, z), f"swing_{i + 1}"))
    return out


@K.asset("street", "SM_FitnessBar", views=[(28, 0.22, 1.1)], ao_distance=0.8)
def fitness():
    """Pull-up bars at three heights, so everyone has one, with a step and a pair of dip rails."""
    p, c = [], "loop_green"
    xs, hs = (-1.75, -0.62, 0.45, 1.45), (2.35, 2.05, 1.65)
    for i, x in enumerate(xs):
        h = max(hs[max(0, i - 1)], hs[min(2, i)])
        p += [K.lathe("post", [(0.055, 0.0), (0.055, 0.4), (0.053, h + 0.10), (0.036, h + 0.135), (0, h + 0.145)], (x, 0, 0), c, "LL_Gloss", sides=10, angle=40)] + base_plate(x, 0, 0.11)
    for i, h in enumerate(hs):
        p += [ll.tube("bar", [(xs[i], 0, h), (xs[i + 1], 0, h)], 0.020, "steel", "LL_Metal", sides=8, caps=False)] + [K.lathe("clamp", [(0.070, 0), (0.070, 0.09)], (x, 0, h - 0.045), "loop_yellow", "LL_Gloss", sides=10) for x in (xs[i], xs[i + 1])]
    for y0 in (0,):
        for s in (-1, 1):                                  # dip rails at the low end
            x = xs[3] + 0.0 + s * 0.27
            p.append(K.pipe("dip", [(x, -0.05, 0.0), (x, -0.05, 1.16), (x, -0.85, 1.16), (x, -0.85, 0.0)], 0.024, "loop_yellow", "LL_Gloss", 8, bend=0.12, seg=3))
            p += [K.lathe("foot", [(0.055, 0), (0.055, 0.012), (0.026, 0.02)], (x, y, 0), STEEL_DARK, sides=8) for y in (-0.05, -0.85)]
    p += [K.slab("step", (0.62, 0.32, 0.05), (-1.18, -0.05, 0.33), ll.mix("charcoal", "steel", 0.3), r=0.016), ll.tube("stem", [(-1.18, -0.05, 0.0), (-1.18, -0.05, 0.34)], 0.045, c, "LL_Gloss", sides=8)]
    p.append(K.plate("pad", K.rrect(-2.05, -1.10, 2.05, 0.55, 0.30, 5), 0.0, 0.028, ll.mix("coral", "terracotta", 0.35), r=0.010))
    # a picture of what to do, no words
    l = A.Layers()
    l.add(K.rrect(-0.15, -0.20, 0.15, 0.20, 0.03, 2), "loop_cream").add(K.rrect(-0.10, 0.125, 0.10, 0.140, 0), "loop_green").add(K.circle(0.026, 10, (0, 0.070)), "coral").line([(-0.055, 0.130), (-0.045, 0.045), (0, 0.030), (0.045, 0.045), (0.055, 0.130)], 0.018, "coral").line([(0, 0.035), (0, -0.045), (-0.022, -0.14)], 0.026, "coral").line([(0, -0.045), (0.022, -0.14)], 0.022, "coral", same=True)
    p.append(ll.join("guide", [K.place(l.join("guide"), (xs[0], -0.062, 1.45)), K.slab("card", (0.31, 0.010, 0.41), (xs[0], -0.0565, 1.245), "loop_green", r=0.003)]))
    return K.grade(ll.join("SM_FitnessBar", p), 0.88, 1.04)


@K.asset("street", "SM_BasketballHoop", views=[(28, 0, 1.0, None, 1.6), (-32, 0.2, 2.6, (0, -0.95, 3.0))], ao_distance=0.8, extra={"rim": {"centre": [0, -1.36, 3.05], "radius": 0.225}})
def hoop():
    """The estate hoop: rim at 3.05 m, a padded post, a net that has seen some games."""
    p, c = [], ll.mix("loop_green", "charcoal", 0.2)
    p.append(K.pipe("post", [(0, 0, 0.0), (0, 0, 2.75), (0, -0.78, 3.28)], 0.075, c, "LL_Gloss", 10, bend=0.30, seg=4))
    p += base_plate(0, 0, 0.20, bolts=6, sides=12) + [K.lathe("pad", [(0.105, 0), (0.135, 0.02), (0.135, 1.55), (0.105, 1.58)], (0, 0, 0.18), "loop_yellow", "LL_Cloth", sides=12)]
    K.slice_at(p[-1], "z", (0.55, 1.1))
    p.append(ll.tube("strut", [(0, -0.02, 2.30), (0, -0.80, 3.05)], 0.036, c, "LL_Gloss", sides=8))
    y, z0, z1 = -0.92, 2.90, 3.95
    p.append(K.plate("board", K.rrect(-0.90, z0, 0.90, z1, 0.06, 3), 0.90, 0.94, ll.mix("white", "sky", 0.08), "LL_Gloss", r=0.008, rot=(90, 0, 0)))
    p += [K.ribbon("edge", K.rrect(-0.865, z0 + 0.035, 0.865, z1 - 0.035, 0.04, 3), 0.050, (0, -0.9415, 0), "coral", closed=True), K.ribbon("aim", K.rrect(-0.295, 3.10, 0.295, 3.55, 0.01, 1), 0.048, (0, -0.9415, 0), "coral", closed=True)]
    p += [K.slab("brace", (0.07, 0.10, 0.85), (x, -0.86, 3.0), c, "LL_Gloss", r=0.010) for x in (-0.35, 0.35)] + [K.slab("brace", (0.80, 0.09, 0.08), (0, -0.85, z), c, "LL_Gloss", r=0.010) for z in (3.10, 3.60)]
    cy, r = -1.36, 0.225
    p.append(ll.tube("rim", [(r * math.cos(a), cy + r * math.sin(a), 3.05) for a in (k * math.tau / 20 for k in range(20))], 0.0125, "orange", "LL_Gloss", sides=6, closed=True))
    p += [K.slab("mount", (0.16, 0.20, 0.022), (0, -1.04, 3.036), "orange", "LL_Gloss", r=0.004), K.slab("mount", (0.16, 0.022, 0.13), (0, -0.955, 2.95), "orange", "LL_Gloss", r=0.004)]
    vs, fs, m, rows = [], [], 12, ((r * 0.98, 3.045), (0.185, 2.90), (0.150, 2.77), (0.140, 2.62))
    net = []
    for k in range(m):
        for a, b in ((0, 1), (0, -1)):
            pts = [(q * math.cos((k + 0.5 * b * i) * math.tau / m), cy + q * math.sin((k + 0.5 * b * i) * math.tau / m), z) for i, (q, z) in enumerate(rows)]
            net.append(ll.tube("cord", pts, 0.0055, "white", sides=3, caps=False))
    p.append(ll.join("net", net))
    return K.grade(ll.join("SM_BasketballHoop", p), 0.90, 1.03, 0, 1.5)
