"""How the kit grows trees: a fused trunk that forks into ribs, twigs to every leaf pad, one lumpy canopy, and palm fronds."""
import math
import random

import kit_util as K
import ll
import numpy as np
from mathutils import Matrix, Vector

GOLDEN = 2.399963
UP = Vector((0, 0, 1))
GREEN = [(0.0, "285230"), (0.22, "2F6033"), (0.50, "3F7833"), (0.75, ll.mix("leaf", "leaf_dark", 0.22)), (1.0, ll.mix("leaf", "leaf_yellow", 0.42))]
DEEP = [(0.0, "1F4A2C"), (0.25, "28592F"), (0.55, "356E33"), (0.80, "468A3B"), (1.0, "6FAE48")]
OLIVE = [(0.0, "35522B"), (0.25, "436430"), (0.55, "5B7E38"), (0.80, "7A9C45"), (1.0, "A3BB57")]


def bezier(a, b, c, n):
    a, b, c = Vector(a), Vector(b), Vector(c)
    return [a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t * t for t in (i / n for i in range(n + 1))]


def taper(r0, r1, n, power=0.8):
    return [r0 + (r1 - r0) * (i / n) ** power for i in range(n + 1)]


def nest_fern(at, size=0.8, leaves=10, seed=0):
    """Bird's-nest fern: a bright funnel of strap leaves, the usual lodger on a rain tree."""
    rng = random.Random(seed)
    vs, fs, cols, sway = [], [], [], []
    for i in range(leaves):
        a = i * math.tau / leaves + rng.uniform(-0.2, 0.2)
        inner = i % 2
        K.blade(vs, fs, cols, sway, Vector(at), a, size * rng.uniform(0.8, 1.1), size * 0.19, math.radians(68 if inner else 46), math.radians(70 if inner else 78),
                (ll.mix("leaf", "leaf_dark", 0.3), ll.mix("leaf_light", "leaf_yellow", 0.35)), segs=3, wide_at=0.55)
    return K.leaf_object("fern", vs, fs, cols, [s * 0.35 for s in sway], soften=0.45)


def grow(name, rng, spots, R, H, fork, girth, aim, seed, limbs=6, stretch=1.0, crown=(0, 0, 0), hull=2300, leaves=230, wood_tris=850, stops=GREEN, far=(0.50, 0.66), split=(0.42, 0.72), climb=(0.66, 0.80), reach=4.5,
         tones=None, moss=0.35, roots=5, tilt=0.30, voxel=0.22, lump=(0.62, 1.50), fine=(0.12, 0.62), spray=(0.42, 0.78), droop=0.12, hang=0.0, blossom=None, ferns=0, twig_r=0.115,          crease=0.60, wood_voxel=0.13, spray_width=0.30):
    """Grow one tree. spots are the leaf pads [(centre, radius, thickness), ...]; aim(r) is the height ribs reach at distance r."""
    crown = Vector(crown)
    top = Vector((crown.x * 0.25, crown.y * 0.25, fork))
    light, dark = tones or (ll.mix("bark", "warm_grey", 0.22), "bark_dark")
    big = [([Vector((0, 0, -0.35)), Vector((0, 0, 0.25)), top * 0.22, top * 0.6, top + Vector((0, 0, 0.3))], [girth * 1.75, girth * 1.42, girth * 1.08, girth * 0.96, girth * 0.90])]
    for i in range(roots):
        a = i * math.tau / roots + seed
        big.append(([Vector((math.cos(a) * girth * 2.15, math.sin(a) * girth * 2.15, -0.25)), Vector((math.cos(a) * girth * 1.1, math.sin(a) * girth * 1.1, 0.28)), Vector((math.cos(a) * girth * 0.45, math.sin(a) * girth * 0.45, 1.25))],
                    [girth * 0.24, girth * 0.36, girth * 0.42]))
    ribs = []
    for i in range(limbs):
        a = i * math.tau / limbs + seed * 0.7 + rng.uniform(-0.22, 0.22)
        d = R * rng.uniform(*far)
        end = Vector((d * math.cos(a) * stretch, d * math.sin(a) / stretch, aim(d))) + crown
        start = top + Vector((math.cos(a), math.sin(a), 0)) * girth * 0.35 + Vector((0, 0, rng.uniform(-0.75, 0.25)))
        bend = Vector((start.x + (end.x - start.x) * 0.36, start.y + (end.y - start.y) * 0.36, start.z + (end.z - start.z) * rng.uniform(*climb)))
        pts = bezier(start, bend, end, 7)
        for k in range(2, 7):
            pts[k] += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 0.5))) * 0.22 * min(1, R / 9)
        rad = taper(girth * rng.uniform(0.50, 0.62), 0.13 * min(1, girth / 0.6), 7, 0.75)
        ribs.append((pts, rad))
        big.append((pts, rad))
        k = rng.choice((2, 3))                                       # each rib splits part-way up, so the fan doubles
        b = a + rng.choice((-1, 1)) * math.pi / limbs * rng.uniform(0.75, 1.1)
        d2 = R * rng.uniform(*split)
        end2 = Vector((d2 * math.cos(b) * stretch, d2 * math.sin(b) / stretch, aim(d2) + 0.10)) + crown
        q = pts[k]
        bend2 = q + (pts[k + 1] - pts[k - 1]).normalized() * (end2 - q).length * 0.45
        pts2 = bezier(q, bend2, end2, 5)
        rad2 = taper(rad[k] * 0.74, 0.10 * min(1, girth / 0.6), 5, 0.75)
        ribs.append((pts2, rad2))
        big.append((pts2, rad2))
    trunk = K.wood("trunk", big, wood_tris, voxel=wood_voxel, seed=seed)
    K.bark(trunk, light=light, dark=dark, moss=ll.mix("sage", "bark", 0.25) if moss else None, moss_top=moss, seed=seed, moss_z=3.6)

    twigs = []                                                       # thinner branches reach from the ribs to every pad
    for p, _, _ in spots:
        best = None
        for pts, rad in ribs:
            for k in range(2, len(pts)):
                q = pts[k]
                cost = (p - q).length + (3 if q.z > p.z - 0.2 else 0) + (2.5 if (q - crown).to_2d().length > (p - crown).to_2d().length + 0.8 else 0) + (1.2 if (p - q).to_2d().length < 0.8 else 0)
                if best is None or cost < best[0]:
                    best = (cost, q, rad[k])
        _, q, r = best
        bend = Vector((q.x + (p.x - q.x) * 0.42, q.y + (p.y - q.y) * 0.42, q.z + (p.z - q.z) * 0.72))
        n = 3 if (p - q).length > 3.2 else 2
        twigs.append(ll.tube("twig", bezier(q, bend, p + Vector((0, 0, 0.1)), n), taper(min(r * 0.62, twig_r), twig_r * 0.3, n), dark, sides=3, caps=False))
    twig = ll.join("twigs", twigs)
    K.bark(twig, light=light, dark=dark, seed=seed)

    blobs = []
    for p, r, h in spots:
        out = (p - crown).to_2d()
        tip = min(0.42, tilt * (out.length / R) ** 2)
        axis = Vector((-out.y, out.x, 0)).normalized() if out.length > 0.1 else Vector((1, 0, 0))
        turn = Matrix.Rotation(tip, 3, axis) @ Matrix.Rotation(rng.random() * 3, 3, "Z")
        blobs.append((p, (r * rng.uniform(0.9, 1.2), r * rng.uniform(0.85, 1.05), h), turn))
    mass = K.leaf_mass("crown", blobs, hull, voxel=voxel, lump=lump, fine=fine, seed=seed)
    lit = K.daylight(mass, reach=reach)

    def sway(v):
        d = (Vector(v) - crown).to_2d().length / R
        return min(1.0, 0.18 + 0.62 * d + 0.20 * max(0, (v[2] - fork) / H))

    # leaf sprays only where the crown turns away from the sky, so its outline breaks up and its top stays calm
    parts = [trunk, twig, mass]
    if leaves:
        parts.append(K.sprays("tufts", mass, lit, stops, leaves, length=spray, width=spray_width, sway=sway, seed=seed, lift=0.20, droop=droop, hang=hang, leaves=3, bright=1.05, pick=lambda p, n: -0.75 < n.z < 0.55, vary_by=0.08))
    for b in blossom or ():
        parts.append(K.sprays("blossom", mass, lit, b["stops"], b["count"], length=b.get("length", (0.4, 0.7)), width=b.get("width", 0.42), sway=sway, seed=seed + 5, lift=b.get("lift", 0.6), droop=0.02, leaves=b.get("leaves", 4), bright=1.2, pick=b.get("pick", lambda p, n: n.z > 0.25), vary_by=0.08, spread=b.get("spread", 0.75)))
    K.set_vertex_colors(mass, K.leaf_colors(mass, stops, lit, seed=seed, lump=lump[1], hue=0.17, crease=crease, patch=(0.13, 4.0)), [sway(v.co) for v in mass.data.vertices])
    if ferns:                                                        # lodgers in the forks
        parts.append(nest_fern(top + Vector((math.cos(seed) * girth * 0.5, math.sin(seed) * girth * 0.5, 0.55)), 1.35, 11, seed))
        for i, (pts, rad) in enumerate(ribs[:ferns - 1]):
            k = min(2 + i % 3, len(pts) - 2)
            q = pts[k] + Vector((0, 0, rad[k] * 0.7))
            parts += [nest_fern(q, rng.uniform(0.85, 1.20), 8, seed + i), ll.sphere("nest", 0.17, q + Vector((0, 0, -0.02)), "bark_dark", scale=(1, 1, 0.8), detail=1)]
    return ll.join(name, parts)


def umbrella(name, height, width, seed, pads=62, lower=7, rim=0.60, stretch=1.0, lean=(0.0, 0.0), **kw):
    """Rain tree: a short massive trunk, limbs that fan out like an umbrella's ribs, a thin wide canopy of flat leaf pads."""
    rng = random.Random(seed)
    R, H = width / 2, height
    crown = Vector((lean[0], lean[1], 0))
    dome = lambda r: H - 0.75 - (H - 0.75 - H * rim) * min(1.15, r / R) ** 2.3
    spots = []
    for i in range(pads):                                            # a sunflower spiral, nudged so it never looks planted
        r = R * 0.90 * math.sqrt((i + 0.4) / pads)
        a = i * GOLDEN + seed
        r *= rng.uniform(0.93, 1.03)
        x, y = r * math.cos(a) * stretch, r * math.sin(a) / stretch
        spots.append((Vector((x, y, dome(r) + rng.uniform(-0.75, 0.45))) + crown, rng.uniform(1.30, 1.95) * (R / 11), rng.uniform(0.46, 0.66)))
    for i in range(lower):
        a = i * math.tau / lower + seed * 1.3 + rng.uniform(-0.3, 0.3)
        r = R * rng.uniform(0.55, 0.80)
        spots.append((Vector((r * math.cos(a) * stretch, r * math.sin(a) / stretch, dome(r) - rng.uniform(1.3, 2.1))) + crown, rng.uniform(0.95, 1.4) * (R / 11), 0.36))
    return grow(name, rng, spots, R, H, kw.pop("fork", 3.3), kw.pop("girth", 0.68), lambda r: dome(r) - 1.05, seed, stretch=stretch, crown=crown, ferns=6, **kw)


def rounded(name, height, width, seed, base, pads=34, squash=1.0, low=-0.45, skirt=0, pad=(0.27, 0.36), thick=(0.62, 0.80), inner=0.70, **kw):
    """A tree with a full, rounded crown. base is the height of the crown's underside; skirt adds pads that hang at its edge."""
    rng = random.Random(seed)
    R, H = width / 2, height
    mid, half = (base + H) / 2, (H - base) / 2
    spots = []
    for i in range(pads):
        z = low + (0.97 - low) * (i + 0.5) / pads
        ring = math.sqrt(1 - z * z)
        a = i * GOLDEN + seed
        r = R * rng.uniform(*pad)
        k = inner * rng.uniform(0.92, 1.08)
        spots.append((Vector((math.cos(a) * ring * R * k, math.sin(a) * ring * R * k * squash, mid + z * half * k)), r, r * rng.uniform(*thick)))
    for i in range(skirt):
        a = i * math.tau / skirt + seed + rng.uniform(-0.2, 0.2)
        r = R * rng.uniform(0.17, 0.23)
        spots.append((Vector((math.cos(a) * R * 0.80, math.sin(a) * R * 0.80 * squash, base + half * rng.uniform(0.02, 0.35))), r, r * rng.uniform(1.0, 1.35)))
    aim = kw.pop("aim", None) or (lambda r: mid + half * 0.42 * (1 - (r / R) ** 2) - half * 0.05)
    return grow(name, rng, spots, R, H, kw.pop("fork", base * 0.62), kw.pop("girth", 0.5), aim, seed, **kw)


def forest(name, height, width, seed, base, stops, pads=15, hull=720, leaves=60, wood=220, **kw):
    """A tall rainforest tree, made to be seen from above: few triangles, strong lumps, a trunk that disappears into shade."""
    return rounded(name, height, width, seed, base=base, pads=pads, hull=hull, leaves=leaves, wood_tris=wood, stops=stops, voxel=0.42, wood_voxel=0.24, lump=(1.25, 2.7), fine=(0.0, 1), reach=8.0, limbs=kw.pop("limbs", 4), spray=(0.8, 1.4), moss=0.25, roots=kw.pop("roots", 5), tilt=0.25, twig_r=0.16,
                   tones=(ll.mix("warm_grey", "bark", 0.35), ll.mix("bark", "charcoal", 0.25)), crease=0.75, far=(0.35, 0.55), split=(0.30, 0.55), **kw)


# ---------------------------------------------------------------- palms

def frond(out, base, heading, rise, length, bend, width, n, tones, fall=0.35, sweep=0.55, segs=6, rib=0.035, stem=0.10, lift=0.10, sway0=0.15):
    """One feather leaf: an arching midrib with leaflets swept towards the tip and hanging a little. Appends to `out`."""
    vs, fs, cols, sway, ribs = out
    h = Vector((math.cos(heading), math.sin(heading), 0))
    side = Vector((-h.y, h.x, 0))
    pts, tan, p, a = [], [], Vector(base), rise
    for i in range(segs + 1):
        d = h * math.cos(a) + UP * math.sin(a)
        pts.append(p.copy())
        tan.append(d)
        p = p + d * (length / segs)
        a -= bend / segs * (0.45 + 1.1 * i / segs)
    ribs.append((pts, [rib * (1 - 0.85 * i / segs) for i in range(segs + 1)]))
    for k in range(n):
        t = stem + (1 - stem) * (k + 0.5) / n
        q = t * segs
        i = min(segs - 1, int(q))
        c, d = pts[i].lerp(pts[i + 1], q - i), tan[i].lerp(tan[min(segs, i + 1)], q - i).normalized()
        nrm = side.cross(d).normalized()
        if nrm.z < 0:
            nrm = -nrm
        L = width * (math.sin(math.pi * min(1, 0.16 + 0.80 * t)) ** 0.7)
        w = length * (1 - stem) / n * 0.85
        for s in (-1, 1):
            o = (side * s * (1 - sweep * (0.35 + 0.65 * t)) + d * sweep * (0.35 + 0.65 * t) + nrm * lift).normalized()
            m = c + o * L * 0.42 - UP * fall * L * 0.10
            e = c + o * L * 0.92 - UP * fall * L * 0.75
            j = len(vs)
            vs += [c, m - d * w * 0.5, e, m + d * w * 0.5]
            fs += [(j, j + 1, j + 2, j + 3)] if s > 0 else [(j, j + 3, j + 2, j + 1)]
            tone = np.array(ll.mix(tones[0], tones[1], min(1, 0.25 + 0.75 * t))) * (1.0 if s > 0 else 0.93) * (0.94 + 0.12 * ((k * 7) % 5) / 4)
            cols += [tone * 0.78, tone, tone * 1.16, tone * 1.04]
            f = min(1, sway0 + (1 - sway0) * t ** 1.5)
            sway += [f * 0.8, f * 0.9, f, f * 0.9]


def palm(name, trunk, fronds, extras, rib_tone):
    """Join a trunk with its fronds; the midribs sway more the further they are from the crown, like the leaflets."""
    vs, fs, cols, sway, ribs = fronds
    leaf = K.leaf_object("fronds", vs, fs, [tuple(np.clip(c, 0, 1)) for c in cols], sway, soften=0.35)
    tubes = ll.join("ribs", [ll.tube("rib", pts, rad, rib_tone, "LL_Leaf", sides=3, caps=False) for pts, rad in ribs])
    c0 = sum((pts[0] for pts, _ in ribs), Vector()) / len(ribs)
    far = max((pts[-1] - c0).length for pts, _ in ribs)
    ll.wind(tubes, lambda v: min(1, 0.12 + 0.85 * ((v - c0).length / far) ** 1.5))
    return ll.join(name, [trunk, leaf, tubes] + extras)
