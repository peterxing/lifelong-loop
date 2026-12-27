"""The Lifelong Loop double-decker, the hero of the game. Built by kit_street.py.

12 m long, 2.55 m wide, 4.4 m tall, British and Singapore layout: the driver sits on the right, the doors are on the
left. One yellow stripe runs all the way round: level between the decks, then dipping under the windscreen like a smile.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bpy
import kit_skin as S
import kit_util as K
import ll
from mathutils import Matrix, Vector

GREEN, CREAM, YELLOW = "loop_green", "loop_cream", "loop_yellow"
RUBBER = ll.mix("charcoal", "asphalt", 0.25)
FRIT = "25282E"
TINT = ll.mix("glass", "sky", 0.50)
LINING = ll.mix("cream", "white", 0.45)
FLOOR = ll.mix("steel", "navy", 0.35)
AXLE_F, AXLE_R, WHEEL, ARCH = -3.25, 2.85, 0.49, 0.605
LOW, UP = 0.36, 2.55                              # the two floors


def densify(loop, us, vs=()):
    """Add points where a loop crosses cut lines, so its rim follows the curve of the body."""
    for axis, cuts in ((0, us), (1, vs)):
        out = []
        for i, a in enumerate(loop):
            b = loop[(i + 1) % len(loop)]
            out.append(tuple(a))
            lo, hi = min(a[axis], b[axis]) + 1e-3, max(a[axis], b[axis]) - 1e-3
            for c in sorted((c for c in cuts if lo < c < hi), reverse=b[axis] < a[axis]):
                t = (c - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        loop = out
    return loop


def bowl(cx, cy, a, b, n, steps):
    """The lower half of a soft-cornered oval, left to right."""
    out = []
    for i in range(steps + 1):
        t = math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        out.append((cx - a * math.copysign(abs(c) ** (2 / n), c), cy - b * abs(s) ** (2 / n)))
    return out


def stud(skin, s, v, profile, color, mat="LL_Gloss", sides=18, colors=None, depth=0.0):
    """A round fitting (lamp, cap, reflector) sitting square on the body."""
    p, n, _, _ = skin.frame(s, v)
    o = K.lathe("stud", profile, color=color, mat=mat, sides=sides, colors=colors)
    m = Matrix.Translation(p - n * depth) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
    o.data.transform(m)
    o.data.update()
    return o


def glazing(skin, loop, us, pillars=(), v0=0, v1=1, frit=0.035, depth=0.012):
    """Clear glass with a dark printed border and slim dark pillars. Returns (opaque parts, glass)."""
    solid = [skin.edge("frit", loop, [(0, depth - 0.003, 0), (-frit, depth - 0.002, 0)], FRIT, "LL_Gloss"),
             skin.edge("frit_in", loop, [(0, depth + 0.004, 180), (-frit, depth + 0.003, 180)], FRIT, "LL_Gloss", hole=False)]
    for s in pillars:
        box = [(s - 0.042, v0), (s + 0.042, v0), (s + 0.042, v1), (s - 0.042, v1)]
        solid.append(skin.sheet("pillar", box, us=us, depth=depth - 0.004, color=FRIT, mat="LL_Gloss"))
        solid.append(skin.sheet("pillar_in", box, us=us, depth=depth + 0.030, color=FRIT, mat="LL_Gloss", flip=True))
    return solid, skin.sheet("glass", loop, us=us, depth=depth, color=TINT, mat="LL_GlassClear")


def seat(fabric, shell=None):
    """One bus seat facing -Y, cushion top at 0.46 m."""
    shell = shell or ll.mix(CREAM, "warm_grey", 0.12)
    parts = [K.slab("cushion", (0.425, 0.42, 0.085), (0, 0, 0.375), fabric, "LL_Cloth", r=0.026),
             K.slab("back", (0.425, 0.065, 0.62), (0, 0.205, 0.41), shell, "LL_Gloss", r=0.026, rot=(-8, 0, 0), taper=(0.90, 1)),
             K.slab("pad", (0.375, 0.030, 0.50), (0, 0.165, 0.46), fabric, "LL_Cloth", r=0.012, rot=(-8, 0, 0), taper=(0.90, 1)),
             ll.tube("grab", [(-0.13, 0.285, 1.005), (-0.10, 0.292, 1.065), (0.10, 0.292, 1.065), (0.13, 0.285, 1.005)], 0.011, YELLOW, "LL_Gloss", sides=4, caps=False),
             K.slab("foot", (0.05, 0.26, 0.375), (0, 0.04, 0), "charcoal", r=0)]
    return ll.join("seat", parts)


def make_wheel(name, r, w, x, y, side, rim=CREAM, hub=GREEN, sides=22, nuts=8, rr=0.62, mat="LL_Gloss", dish=0.055):
    """A wheel with its origin on the axle and its face towards +X (side = 1) or -X (side = -1)."""
    R = r * rr
    prof = [(R * 0.9, 0.02), (r * 0.86, 0.0), (r * 0.955, w * 0.08), (r, w * 0.22), (r, w * 0.78), (r * 0.955, w * 0.92), (r * 0.86, w), (R * 1.05, w * 0.975),
            (R, w * 0.96), (R * 0.955, w * 0.96 - dish), (R * 0.60, w * 0.93 - dish * 1.25), (R * 0.50, w * 0.95 - dish * 0.5), (R * 0.34, w * 0.97 - dish * 0.3), (R * 0.30, w * 0.98 + 0.004), (0, w * 0.98 + 0.012)]
    tyre, tread = RUBBER, K.dim(RUBBER, 0.86)
    tones = [tyre, tyre, tyre, tread, tyre, tyre, tyre, YELLOW, rim, K.dim(rim, 0.80), rim, rim, hub, hub]
    o = K.lathe("wheel", prof, color=tyre, mat="LL_Paint", sides=sides, colors=tones, angle=50)
    glossy = [p.index for p in o.data.polygons if math.hypot(p.center.x, p.center.y) < R * 1.0 and p.center.z > w * 0.4]
    o.data.materials.append(ll.material(mat))
    for i in glossy:
        o.data.polygons[i].material_index = 1
    parts = [o]
    for i in range(nuts):
        a = math.tau * i / nuts
        parts.append(ll.cylinder("nut", R * 0.052, 0.022, (math.cos(a) * R * 0.42, math.sin(a) * R * 0.42, w * 0.96 - dish * 0.42), "steel", "LL_Metal", sides=5))
    o = ll.join(name, parts)
    K.place(o, (-w / 2 * 1, 0, 0), (0, 90, 0))
    if side < 0:
        K.place(o, (0, 0, 0), (0, 0, 180))
    o.location = (x, y, r)
    return o


def bell(at, size=0.075):
    """A small brass bell on a bracket: rung once at every new chapter."""
    brass, dark = ll.mix("orange", "sun", 0.40), ll.mix("orange", "bark", 0.45)
    r = size
    parts = [K.lathe("bell", [(r * 0.86, 0.002), (r, 0.0), (r * 1.02, r * 0.10), (r * 0.86, r * 0.34), (r * 0.66, r * 0.80), (r * 0.58, r * 1.20), (r * 0.40, r * 1.48), (0, r * 1.60)], (at[0], at[1], at[2] + r * 0.9), brass, "LL_Metal", sides=14),
             ll.sphere("clapper", r * 0.20, (at[0], at[1], at[2] + r * 0.88), dark, "LL_Metal", detail=1),
             ll.tube("yoke", [(at[0] - r * 1.35, at[1], at[2]), (at[0] - r * 1.35, at[1], at[2] + r * 2.2), (at[0] - r * 0.9, at[1], at[2] + r * 2.75), (at[0] + r * 0.9, at[1], at[2] + r * 2.75), (at[0] + r * 1.35, at[1], at[2] + r * 2.2), (at[0] + r * 1.35, at[1], at[2])], r * 0.12, dark, "LL_Metal", sides=6),
             ll.tube("pin", [(at[0], at[1], at[2] + r * 2.4), (at[0], at[1], at[2] + r * 2.75)], r * 0.12, dark, "LL_Metal", sides=6),
             ll.tube("cord", [(at[0], at[1], at[2] + r * 0.8), (at[0], at[1] + 0.01, at[2] + r * 0.2)], r * 0.07, "coral", sides=5)]
    return parts


def build():
    B = S.Coach(front=-6.0, back=6.0, width=2.55, foot=0.26, wall=3.92, rt=0.34, rr=0.46, lean=(1.0, 0.52, 1.8, 3.3), lean_from=1.7, brow=0.10)
    F, END = B.sf, B.round
    bends = B.stations(6, 6)
    behind = [k * 0.17 for k in range(-5, 6)]      # cut lines that keep panels on the back following its bow
    T = 0.06                                       # wall thickness
    solid, glass, extra = [], [], []

    def R(y0, y1, z0, z1, r=0.09, seg=3):          # a window on the right side
        return K.rrect(B.right(max(y0, y1)), z0, B.right(min(y0, y1)), z1, r, seg)

    def L(y0, y1, z0, z1, r=0.09, seg=3):          # and on the left
        return K.rrect(B.left(min(y0, y1)), z0, B.left(max(y0, y1)), z1, r, seg)

    # ------------------------------------------------ outlines on the unrolled body
    screen_low = bowl(F, 1.97, 1.25, 0.82, 3.0, 22)
    windscreen = screen_low + K.round_poly([(F + 1.25, 1.99), (F + 1.25, 2.44, 0.16), (F, 2.455, 0), (F - 1.25, 2.44, 0.16), (F - 1.25, 1.99)], 0, 3)[1:-1]
    rows = [0.32, 0.42, 0.75, 1.12, 1.30, 1.8, 2.25, 2.68, 3.3, 3.85, B.wall] + [B.wall + B.rt * math.pi / 2 * k / 5 for k in range(1, 5)]
    windscreen = densify(K.ccw(windscreen), bends, rows)
    band_v = (2.86, 3.72)
    band = densify(K.rrect(B.right(4.92), band_v[0], B.left(4.92), band_v[1], 0.24, 5), bends)
    win_l1, win_l2 = L(-3.94, -1.58, 1.30, 2.25, 0.12), L(0.10, 4.74, 1.30, 2.25, 0.12)
    win_cab, win_r = R(-5.06, -4.10, 1.12, 2.25, 0.12), R(-3.94, 4.74, 1.30, 2.25, 0.12)
    win_back = densify(K.rrect(-0.76, 2.93, 0.76, 3.66, 0.16, 4), bends + [b - END for b in bends])
    door_f, door_r = L(-5.27, -4.13, 0.30, 2.28, 0.07), L(-1.42, -0.10, 0.30, 2.28, 0.07)

    def arch(s, r=ARCH):
        a0 = math.asin((WHEEL - B.foot) / r)
        return [(s - r * math.cos(a), WHEEL + r * math.sin(a)) for a in (-a0 + (math.pi + 2 * a0) * i / 16 for i in range(17))][::-1]

    arches = [arch(B.right(AXLE_F)), arch(B.right(AXLE_R)), arch(B.left(AXLE_F)), arch(B.left(AXLE_R))]
    notches = [a + [(a[-1][0], B.foot - 0.05), (a[0][0], B.foot - 0.05)] for a in arches]
    openings = [windscreen, band, win_l1, win_l2, win_cab, win_r, door_f, door_r]
    # the back window crosses the seam where the drawing starts and ends, so it is cut from both edges
    back_a, back_b = win_back, [(u + END, v) for u, v in win_back]
    holes = openings + [back_a, back_b] + notches

    # the stripe: level round the back and sides, sweeping down the front corners and under the windscreen
    half = [(F + 1.41 * math.cos(math.radians(a)) ** (2 / 3.1), 1.98 - 0.985 * math.sin(math.radians(a)) ** (2 / 3.1)) for a in (90, 84, 77, 69, 60, 51, 42, 33, 24, 15, 7, 0)]
    half += [(F + 1.83 - 0.42 * math.cos(math.radians(a)), 2.05 + 0.42 * math.sin(math.radians(a))) for a in (0, 15, 30, 45, 60, 75, 90)]
    stripe = [(0.0, 2.47)] + [(2 * F - u, v) for u, v in half[::-1]] + half[1:] + [(END, 2.47)]
    hi, lo = K.offset_loop(stripe, -0.066, False), K.offset_loop(stripe, 0.066, False)
    hi[0], hi[-1], lo[0], lo[-1] = (0, 2.536), (END, 2.536), (0, 2.404), (END, 2.404)
    below = [(0, B.foot), (END, B.foot)] + lo[::-1]
    skirt = [(0, B.foot), (END, B.foot), (END, 0.375), (0, 0.375)]
    capsule = densify(K.rrect(F - 0.93, 2.555, F + 0.93, 2.815, 0.13, 4), bends)
    mouth_hi = [(F + u, 0.592 + 0.085 * (u / 0.66) ** 2) for u in (-0.66, -0.45, -0.22, 0, 0.22, 0.45, 0.66)]
    mouth_lo = [(F + u, 0.490 + 0.120 * (u / 0.60) ** 2) for u in (0.62, 0.42, 0.21, 0, -0.21, -0.42, -0.62)]
    mouth = K.round_poly(K.ccw(mouth_hi + mouth_lo), 0.03, 2)

    def seam(s, z0, z1, w=0.010):
        return [(s - w / 2, z0), (s + w / 2, z0), (s + w / 2, z1), (s - w / 2, z1)], K.dim(GREEN, 0.50)

    seams = [seam(B.right(y), 0.30, 1.22) for y in (-4.05, -2.45, -0.9, 0.65, 2.05, 3.65, 4.95)] + [seam(B.left(y), 0.30, 1.22) for y in (-2.45, 0.20, 1.20, 2.05, 3.65, 4.95)]
    seams += [(K.rrect(B.right(y1), z0, B.right(y0), z1, 0.02, 1), c) for y0, y1, z0, z1, c in ((-2.30, -1.05, 0.62, 0.632, K.dim(GREEN, 0.5)), (-0.75, 0.50, 0.62, 0.632, K.dim(GREEN, 0.5)))]
    regions = [(below, GREEN), (hi + lo[::-1], YELLOW), (skirt, K.dim(GREEN, 0.55)), (capsule, FRIT), (mouth, FRIT)] + seams

    along = [B.right(y) for y in (-4.6, -2.0, -0.5, 1.2, 1.9, 4.1)] + [B.left(y) for y in (-4.6, -2.0, 0.0, 1.2, 1.9, 4.1)]
    whole = [(0, B.foot), (END, B.foot), (END, B.top), (0, B.top)]
    shell = B.sheet("shell", whole, holes, regions, bends + along, rows, color=CREAM, mat="LL_Gloss")
    lining = B.sheet("lining", [(0, 0.34), (END, 0.34), (END, B.wall + 0.24), (0, B.wall + 0.24)], holes, [([(0, 0.34), (END, 0.34), (END, 1.0), (0, 1.0)], ll.mix(LINING, "teal", 0.25))], B.stations(3, 3), [1.0, 1.8, 2.42, 2.6, 3.3, B.wall, B.wall + 0.12], depth=T, color=LINING, flip=True)
    solid += [shell, lining]
    solid.append(B.edge("sill", [(u, B.foot) for u in sorted(set([0, END] + bends))], [(0.0, 0, 60), (0.0, 0.10, 90)], K.dim(GREEN, 0.4), "LL_Gloss", hole=False, closed=False))

    # ------------------------------------------------ rims, glass, pillars
    side_pillars = [(-2.76, "l"), (1.62, "l"), (3.18, "l"), (-2.52, "r"), (-1.08, "r"), (0.36, "r"), (1.80, "r"), (3.24, "r")]
    for loop in (windscreen, band, win_l1, win_l2, win_cab, win_r, back_a):
        solid.append(B.lip("rim", loop, RUBBER, "LL_Gloss", b=0.012, deep=T))
    pil = {id(win_l1): [B.left(y) for y, k in side_pillars if k == "l" and y < 0], id(win_l2): [B.left(y) for y, k in side_pillars if k == "l" and y > 0], id(win_r): [B.right(y) for y, k in side_pillars if k == "r"]}
    for loop in (win_l1, win_l2, win_cab, win_r):
        a, g = glazing(B, loop, bends, pil.get(id(loop), ()), 1.30, 2.25)
        solid += a
        glass.append(g)
    ys = (3.48, 2.04, 0.60, -0.84, -2.28, -3.72, -5.0)
    a, g = glazing(B, band, bends, [B.right(y) for y in ys] + [B.left(y) for y in ys] + [F - 1.06, F + 1.06], *band_v)
    solid += a
    glass.append(g)
    a, g = glazing(B, windscreen, bends, frit=0.05)
    solid += a
    glass.append(g)
    a, g = glazing(B, back_a, bends + [b - END for b in bends])
    solid += a
    glass.append(g)
    for loop in (door_f, door_r):
        solid.append(B.lip("frame", loop, RUBBER, "LL_Paint", b=0.012, deep=0.10))
        # a rubber seal behind the leaf, so no daylight shows round a closed door
        solid.append(B.edge("seal", loop, [(0, 0.056, 0), (-0.040, 0.056, 0)], RUBBER))
        solid.append(B.edge("seal_in", loop, [(0, 0.062, 180), (-0.040, 0.062, 180)], RUBBER, hole=False))
    for a in arches:
        solid.append(ll.tube("arch", B.trail(a, -0.002), 0.026, RUBBER, sides=6))

    # ------------------------------------------------ roof
    ring = [B.point(s, B.top) for s in sorted(set(bends + along))]
    z = max(p.z for p in ring)

    def roof(x, y):
        y0 = y
        for _ in range(6):
            y0 = y - B.shift(y0, z)
        return z - B.dip(y0, z) + 0.030 * max(0, 1 - (x / 0.98) ** 2)

    from mathutils.geometry import delaunay_2d_cdt
    grid = [Vector((x, y * 0.42)) for y in range(-14, 14) if y < -8 or y % 2 == 0 for x in (-0.62, -0.31, 0, 0.31, 0.62)]
    outline = [(p.x, p.y) for p in ring]
    grid = [g for g in grid if K.inside(g, K.offset_loop(K.ccw(outline), -0.12))]
    pts = [Vector(p) for p in outline] + grid
    vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, [(i, (i + 1) % len(outline)) for i in range(len(outline))], [], 0, 1e-6)
    fs = [f if (vs[f[1]] - vs[f[0]]).cross(vs[f[2]] - vs[f[0]]) > 0 else f[::-1] for f in fs if K.inside((vs[f[0]] + vs[f[1]] + vs[f[2]]) / 3, outline)]
    slope = lambda p: Vector((roof(p.x - 0.01, p.y) - roof(p.x + 0.01, p.y), roof(p.x, p.y - 0.01) - roof(p.x, p.y + 0.01), 0.02)).normalized()
    solid.append(S.finish("roof", [Vector((p.x, p.y, roof(p.x, p.y))) if i >= len(outline) else ring[i] for i, p in enumerate(vs)], [tuple(f) for f in fs], [slope(p) for p in vs], [(CREAM, "LL_Gloss")] * len(fs)))
    solid.append(K.stack("cooler", K.rrect(-0.80, 1.55, 0.80, 4.30, 0.30, 5), [(0.03, 0), (0.0, 0.03), (0.0, 0.055), (0.03, 0.095), (0.09, 0.118), (0.16, 0.122)], GREEN, "LL_Gloss", (0, 0, z + 0.004), angle=60))
    for x in (-0.36, 0.36):
        for k in range(5):
            solid.append(K.decal("vent", K.rrect(x - 0.24, 2.12 + k * 0.10, x + 0.24, 2.17 + k * 0.10, 0.02, 1), (0, 0, z + 0.1275), K.dim(GREEN, 0.42), (0, 0, 0)))
        solid.append(K.lathe("fan", [(0.215, 0), (0.215, 0.012), (0.19, 0.020), (0.18, 0.006), (0.05, 0.006), (0.05, 0.016), (0, 0.018)], (x, 3.45, z + 0.125), K.dim(GREEN, 0.75), "LL_Gloss", sides=16, colors=[GREEN, GREEN, GREEN, K.dim(GREEN, 0.35), GREEN, GREEN]))
    for y in (-2.9, -0.2):
        solid.append(K.stack("hatch", K.rrect(-0.34, y - 0.30, 0.34, y + 0.30, 0.08, 3), [(0.0, 0), (0.0, 0.022), (0.02, 0.036), (0.06, 0.040)], ll.mix(CREAM, "white", 0.4), "LL_Gloss", (0, 0, z + 0.022), angle=60))

    # ------------------------------------------------ the face
    solid.append(ll.tube("lipline", [B.at(u, v - 0.014, -0.004) for u, v in mouth_lo[::-1]], [0.004] + [0.014] * (len(mouth_lo) - 2) + [0.004], CREAM, "LL_Gloss", sides=6))
    for v in (0.535, 0.565):
        solid.append(ll.tube("bar", [B.at(F + u, v + 0.10 * (u / 0.62) ** 2, -0.001) for u in (-0.52, -0.26, 0, 0.26, 0.52)], 0.006, ll.mix("charcoal", "steel", 0.45), "LL_Gloss", sides=4))
    solid.append(stud(B, F, 0.800, [(0.108, -0.004), (0.112, 0.008), (0.100, 0.024), (0.080, 0.024), (0.070, 0.008), (0, 0.008)], YELLOW, "LL_Gloss", 22, [YELLOW, YELLOW, YELLOW, YELLOW, CREAM]))
    solid.append(B.pad("plate_f", K.rrect(F - 0.25, 0.352, F + 0.25, 0.455, 0.015, 2), 0.012, "white", "LL_Paint", us=bends))
    solid.append(B.pad("plate_b", K.rrect(-0.25, 0.60, 0.25, 0.705, 0.015, 2), 0.012, "sun", "LL_Paint", us=behind))
    lens, ring_p = [(0.128, 0.006), (0.112, 0.024), (0.070, 0.036), (0, 0.040)], [(0.166, -0.004), (0.172, 0.010), (0.160, 0.030), (0.142, 0.030), (0.130, 0.008)]
    heads, tails, ind_l, ind_r = [], [], [], []
    for sgn, ind in ((1, ind_l), (-1, ind_r)):
        u = F + sgn * 0.955
        solid.append(stud(B, u, 0.815, ring_p, CREAM, "LL_Gloss", 22))
        heads.append(stud(B, u, 0.815, lens, ll.mix("sun", "white", 0.72), "LL_Emit", 22))
        solid.append(stud(B, F + sgn * 1.235, 0.815, [(0.076, -0.004), (0.080, 0.006), (0.072, 0.018), (0.060, 0.012)], CREAM, "LL_Gloss", 14))
        ind.append(stud(B, F + sgn * 1.235, 0.815, [(0.060, 0.008), (0.046, 0.020), (0, 0.026)], "orange", "LL_Emit", 14))
        side = (B.left if sgn > 0 else B.right)
        ind.append(stud(B, side(-3.98), 1.08, [(0.036, 0), (0.030, 0.014), (0, 0.018)], "orange", "LL_Emit", 10))
        b = sgn * -0.955                                   # behind, s runs the other way
        for v, r, tone, mat, group in ((1.340, 0.092, K.dim("red", 0.55), "LL_Emit", tails), (1.130, 0.072, "orange", "LL_Emit", ind), (0.950, 0.060, "white", "LL_Gloss", solid)):
            solid.append(stud(B, b, v, [(r + 0.020, -0.004), (r + 0.023, 0.006), (r + 0.014, 0.018), (r + 0.002, 0.012)], CREAM, "LL_Gloss", 14))
            group.append(stud(B, b, v, [(r, 0.008), (r * 0.78, 0.020), (0, 0.027)], tone, mat, 14))

    # wipers, mirrors
    for u0, u1 in ((0.10, 0.86), (-0.78, 0.0)):
        foot = B.at(F + u1, 1.235 if abs(u1) < 0.5 else 1.33, -0.020)
        tip = B.at(F + u0, 1.86, -0.018)
        a, b = B.at(F + u0 + 0.13, 1.45, -0.022), B.at(F + u0 - 0.06, 2.16, -0.022)
        solid += [ll.tube("arm", [foot, (foot + tip) / 2 + Vector((0, -0.012, 0)), tip], 0.009, FRIT, sides=4), ll.tube("blade", [a, tip, b], 0.008, FRIT, sides=4)]
    for sgn in (1, -1):
        root = B.at(F + sgn * 1.30, 2.62, 0.01)
        x, y = root.x + sgn * 0.20, root.y - 0.42
        solid.append(K.pipe("mirror_arm", [root, (root.x + sgn * 0.02, y - 0.02, 2.66), (x, y, 2.60), (x, y, 2.36)], 0.020, FRIT, "LL_Gloss", 7, bend=0.10, seg=3))
        solid.append(K.slab("mirror", (0.225, 0.105, 0.42), (x, y, 1.955), GREEN, "LL_Gloss", r=0.042, seg=2, rot=(0, 0, sgn * -8)))
        solid.append(K.decal("glass", K.rrect(-0.092, -0.17, 0.092, 0.17, 0.035, 2), (x + sgn * 0.008, y + 0.0545, 2.165), ll.mix("sky", "white", 0.4), (90, 0, 180 + sgn * -8), "LL_Metal"))

    # behind: engine louvres and a rounded number panel
    louvre = K.rrect(-0.68, 0.80, 0.68, 1.60, 0.10, 3)
    solid.append(B.pad("engine", louvre, 0.010, K.dim(GREEN, 0.92), "LL_Gloss", b=0.010, us=behind))
    for k in range(7):
        v = 0.885 + k * 0.092
        solid.append(B.sheet("slot", K.rrect(-0.56, v, 0.56, v + 0.050, 0.02, 1), depth=-0.0125, color=FRIT, us=behind))
        solid.append(ll.tube("slat", [B.at(u, v + 0.046, -0.016) for u in (-0.555, -0.28, 0, 0.28, 0.555)], 0.013, GREEN, "LL_Gloss", sides=5))
    solid.append(B.pad("number", K.rrect(-0.66, 1.76, 0.66, 2.28, 0.14, 4), 0.008, FRIT, "LL_Gloss", b=0.008, us=behind))
    displays = [B.sheet("display_front", K.rrect(F - 0.80, 2.580, F + 0.80, 2.790, 0), us=bends, depth=-0.004, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True),
                B.sheet("display_rear", K.rrect(-0.46, 1.90, 0.46, 2.14, 0), us=behind, depth=-0.013, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True),
                B.sheet("display_side", K.rrect(B.left(-3.80), 2.035, B.left(-2.90), 2.195, 0), depth=-0.012, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True)]
    solid.append(B.pad("side_box", K.rrect(B.left(-3.86), 1.990, B.left(-2.84), 2.240, 0.04, 2), 0.007, FRIT, "LL_Gloss", b=0.006))
    solid.append(B.pad("fuel", K.rrect(B.right(1.62), 0.66, B.right(1.26), 0.96, 0.05, 2), 0.006, K.dim(GREEN, 0.95), "LL_Gloss"))

    # ------------------------------------------------ doors: one leaf pair each, sliding out and back along the body
    def door(name, y0, y1):
        g = 0.012
        s0, s1 = B.left(y0) + g, B.left(y1) - g
        leaf = K.rrect(s0, 0.312, s1, 2.268, 0.06, 3)
        mid = (s0 + s1) / 2
        panes = [K.rrect(s0 + 0.065, 0.47, mid - 0.040, 2.18, 0.07, 3), K.rrect(mid + 0.040, 0.47, s1 - 0.065, 2.18, 0.07, 3)]
        tone = K.dim(GREEN, 0.92)
        parts = [B.sheet("leaf", K.offset_loop(leaf, -0.010), panes, [([(mid - 0.014, 0), (mid + 0.014, 0), (mid + 0.014, 3), (mid - 0.014, 3)], RUBBER)], depth=0.008, color=tone, mat="LL_Gloss", vs=[0.8, 1.3, 1.8]),
                 B.sheet("leaf_in", leaf, panes, depth=0.050, color=LINING, mat="LL_Gloss", flip=True, vs=[1.3]),
                 B.edge("leaf_rim", leaf, [(-0.010, 0.008, 0), (-0.003, 0.011, 45), (0, 0.018, 90), (0, 0.050, 90)], tone, "LL_Gloss", hole=False)]
        for q in panes:
            parts.append(B.edge("pane_rim", q, [(0.008, 0.008, 0), (0.002, 0.011, 45), (0, 0.018, 90), (0, 0.050, 90)], FRIT, "LL_Gloss"))
            parts.append(B.edge("pane_frit", q, [(0, 0.016, 0), (-0.022, 0.016, 0)], FRIT, "LL_Gloss"))
        for s, d in ((mid - 0.10, 1), (mid + 0.10, -1)):
            parts.append(ll.tube("grip", [B.at(s, v, 0.085) for v in (0.95, 1.65)], 0.014, YELLOW, "LL_Gloss", sides=6))
            parts += [ll.tube("lug", [B.at(s, v, 0.085), B.at(s + d * 0.075, v, 0.045)], 0.009, YELLOW, "LL_Gloss", sides=4, caps=False) for v in (1.0, 1.60)]
        body = ll.join(name, parts)
        panes = ll.join("panes", [B.sheet("pane", q, depth=0.022, color=TINT, mat="LL_GlassClear") for q in panes])
        return body, panes, B.at(s0, 0.312, 0.03)

    doors = [door("door_front", -5.27, -4.13), door("door_rear", -1.42, -0.10)]

    # ------------------------------------------------ inside
    solid += interior(B, T)

    # ------------------------------------------------ underneath
    dark = K.dim(RUBBER, 0.8)
    for y in (AXLE_F, AXLE_R):
        for sgn in (-1, 1):
            n = 10
            arc = [(y - (ARCH + 0.015) * math.cos(math.pi * k / n), WHEEL + (ARCH + 0.015) * math.sin(math.pi * k / n)) for k in range(n + 1)]
            arc = [(arc[0][0], 0.27)] + arc + [(arc[-1][0], 0.27)]
            x0, x1 = sgn * 1.235, sgn * 0.70
            vs = [(x0, a, b) for a, b in arc] + [(x1, a, b) for a, b in arc]
            m = len(arc)
            fs = [(k, k + 1, m + k + 1, m + k) if sgn < 0 else (k, m + k, m + k + 1, k + 1) for k in range(m - 1)]
            fs.append(tuple(range(m, 2 * m)) if sgn < 0 else tuple(range(m, 2 * m))[::-1])
            solid.append(ll.mesh("well", vs, fs, dark))
    for a, b, x in ((-5.62, -3.92, 1.16), (-3.92, -2.58, 0.70), (-2.58, 2.18, 1.20), (2.18, 3.52, 0.70), (3.52, 5.66, 1.14)):
        solid.append(K.slab("pan", (2 * x, b - a, 0.05), (0, (a + b) / 2, 0.265), dark, r=0))

    # ------------------------------------------------ put it together
    body = ll.join("SM_LoopBus", solid)
    clear = ll.join("clear", glass)
    wheels = [make_wheel("wheel_fl", WHEEL, 0.29, 1.255 - 0.145, AXLE_F, 1), make_wheel("wheel_fr", WHEEL, 0.29, -1.255 + 0.145, AXLE_F, -1),
              make_wheel("wheel_rl", WHEEL, 0.50, 1.255 - 0.25, AXLE_R, 1), make_wheel("wheel_rr", WHEEL, 0.50, -1.255 + 0.25, AXLE_R, -1)]
    lamps = [ll.join(n, g) for n, g in (("lamp_head", heads), ("lamp_tail", tails), ("lamp_ind_l", ind_l), ("lamp_ind_r", ind_r))]
    K.grade(body, 0.86, 1.02, 0.25, 2.2, sky=0.03)

    if "--draft" not in sys.argv:
        clear.hide_render = True
        for _, p, _ in doors:
            p.hide_render = True
        for o in [body] + [d for d, _, _ in doors] + wheels:
            K.ao(o, distance=0.85, samples=40, floor=0.25)
        clear.hide_render = False
        for _, p, _ in doors:
            p.hide_render = False
    body = ll.join("SM_LoopBus", [body, clear])
    out = [body]
    for d, p, hinge in doors:
        n = d.name
        out.append(K.pivot(ll.join(n, [d, p]), hinge, n))
    return out + wheels + lamps + displays


def interior(B, T):
    """Both decks, the stairs, the cab: simple shapes, warm colours, seen through the glass."""
    rng = random.Random(5)
    out = []
    ys = lambda a, b, n: [a + (b - a) * i / n for i in range(1, n)]

    # floors and ceilings follow the body's plan; the lower ones step in around the wheels
    def notched(points, wells):
        done = []
        for i, a in enumerate(points):
            b = points[(i + 1) % len(points)]
            done.append(a)
            if abs(a[0] - b[0]) < 0.02 and abs(a[1] - b[1]) > 2:
                side, down = math.copysign(1, a[0]), b[1] < a[1]
                for y in sorted((y for y in wells if min(a[1], b[1]) < y < max(a[1], b[1])), reverse=down):
                    e = -0.64 if down else 0.64
                    done += [(a[0], y - e), (side * 0.70, y - e), (side * 0.70, y + e), (a[0], y + e)]
        return done

    low = K.plate("floor", notched(B.ring(0.35, T + 0.004, 3), (AXLE_F, AXLE_R)), 0.30, LOW, FLOOR, r=0)
    K.slice_at(low, "y", ys(-5.6, 5.6, 9))
    out.append(low)
    hole = K.rrect(-1.16, -2.28, -0.55, -0.34, 0.04, 2)
    mid = K.plate("deck", B.ring(UP, T + 0.004, 3), 2.40, UP, FLOOR, r=0, holes=[hole])
    ll.paint(mid, "white", where=lambda c, n: n.z < -0.5)
    ll.paint(mid, CREAM, where=lambda c, n: abs(n.z) < 0.5)
    K.slice_at(mid, "y", ys(-5.6, 5.6, 9))
    out.append(mid)
    lid = K.plate("ceiling", B.ring(4.05, 0.165, 3), 4.060, 4.080, "white", r=0)
    K.slice_at(lid, "y", [-5.0, -4.5, -3.9] + ys(-3.6, 5.6, 6))
    for v in lid.data.vertices:
        v.co.z -= B.dip(v.co.y - 0.45, 4.06)
    lid.data.update()
    out.append(lid)
    for x in (-0.42, 0.42):
        for y0, y1 in ((-4.0, -1.8), (-1.5, 1.7), (2.0, 5.2)):
            if x > 0 or y0 > -2:
                out.append(K.slab("light", (0.09, y1 - y0, 0.022), (x, (y0 + y1) / 2, 2.380), ll.mix("sun", "white", 0.70), "LL_Emit", r=0.008))
            out.append(K.slab("light", (0.09, y1 - y0, 0.026), (x, (y0 + y1) / 2, 4.036), ll.mix("sun", "white", 0.70), "LL_Emit", r=0.008))
    # yellow edges at the doors and steps
    for y0, y1 in ((-5.22, -4.18), (-1.37, -0.15)):
        out.append(K.decal("nosing", K.rrect(1.04, y0, 1.20, y1, 0.02, 1), (0, 0, LOW + 0.003), YELLOW, (0, 0, 0)))
    step = K.plate("step", notched([(1.18, 1.745), (1.18, 5.495), (-1.18, 5.495), (-1.18, 1.745)], (AXLE_R,)), LOW, LOW + 0.22, ll.mix(FLOOR, "warm_grey", 0.15), r=0)
    out.append(K.slice_at(step, "y", (4.3, 4.9)))
    out.append(K.decal("nosing", K.rrect(-0.52, 1.752, 0.52, 1.80, 0.01, 1), (0, 0, LOW + 0.2225), YELLOW, (0, 0, 0)))
    out.append(K.slab("bench_box", (2.30, 0.62, 0.36), (0, 5.33, LOW + 0.22), LINING, r=0.012))

    # boxes over the wheels carry school bags
    for x in (-0.965, 0.965):
        for y in (AXLE_F, AXLE_R):
            box = K.slab("wheelbox", (0.51, 1.30, 0.80 if y < 0 else 0.60), (x, y, LOW if y < 0 else LOW + 0.21), LINING, r=0.03)
            out.append(S.drop(box, lambda c, n, side=x: n.x * side > 0.5 or n.z < -0.5))
            out.append(ll.tube("rail", [(x * 0.76, y - 0.60, 1.30), (x * 0.76, y + 0.60, 1.30)], 0.013, YELLOW, "LL_Gloss", sides=5))
            out += [ll.tube("stub", [(x * 0.76, y + d, 1.15), (x * 0.76, y + d, 1.30)], 0.011, YELLOW, "LL_Gloss", sides=4, caps=False) for d in (-0.58, 0.58)]
    for x, y, c, t in ((0.98, -3.55, "coral", 10), (0.95, -3.10, "sea", -14), (-0.98, 2.55, "loop_yellow", 6), (0.97, 3.05, "lilac", 18), (-0.96, 3.10, "teal", -8)):
        out.append(K.slab("bag", (0.30, 0.20, 0.36), (x, y, 1.165), c, "LL_Cloth", r=0.055, rot=(0, 0, t), taper=(0.86, 0.80)))
        out.append(K.slab("pocket", (0.22, 0.05, 0.17), (x + 0.11 * math.sin(math.radians(t)), y - 0.11 * math.cos(math.radians(t)), 1.185), K.dim(c, 0.82), "LL_Cloth", r=0.02, rot=(0, 0, t)))

    # seats
    teal, sea, coral = ll.mix("teal", "white", 0.06), "sea", "coral"
    models = {c: seat(c) for c in ("teal", "sea", "coral")}

    def pair(side, y, z, c):
        for x in (0.985, 0.545):
            out.append(ll.copy(models[c], (side * x, y, z)))

    for y in (0.52, 1.30):
        pair(1, y, LOW, "coral" if y < 1 else "teal")
    pair(1, -2.02, LOW, "coral")
    pair(-1, 1.30, LOW, "teal")
    for y in (4.02, 4.76):
        pair(1, y, LOW + 0.22, "teal")
        pair(-1, y, LOW + 0.22, "teal")
    for k in range(5):
        out.append(ll.copy(models["sea"], ((k - 2) * 0.445, 5.42, LOW + 0.21)))
    rows = [-4.98 + 0.785 * k for k in range(13)]
    for i, y in enumerate(rows):
        c = "sea" if i % 3 == 2 else "teal"
        pair(1, y, UP, c)
        if not -2.95 < y < -0.05:
            pair(-1, y, UP, c)
    for k in range(5):
        out.append(ll.copy(models["sea"], ((k - 2) * 0.445, 5.24, UP)))
    for m in models.values():
        bpy.data.objects.remove(m, do_unlink=True)

    # wheelchair and pram bay, on the right by the middle door
    out.append(K.slab("bay_pad", (0.46, 0.07, 0.80), (-0.90, 0.88, LOW + 0.42), "sea", "LL_Cloth", r=0.03))
    out.append(K.slab("bay_post", (0.10, 0.06, 1.25), (-0.90, 0.94, LOW), "charcoal", r=0.01))
    out.append(ll.tube("bay_rail", [(-1.15, -0.20, 1.16), (-1.15, 0.80, 1.16)], 0.015, YELLOW, "LL_Gloss", sides=6))

    # poles, rails and hanging loops
    for x, y in ((0.33, -2.28), (0.33, 0.28), (0.33, 1.56), (-0.33, 0.96), (-0.33, 1.56), (0.62, -1.50), (0.62, -0.02), (0.30, -4.02), (0.33, 3.70), (-0.33, 3.70)):
        out.append(ll.tube("pole", [(x, y, LOW), (x, y, 1.3), (x, y, 2.40)], 0.0165, YELLOW, "LL_Gloss", sides=6, caps=False))
        out.append(K.slab("push", (0.05, 0.05, 0.09), (x, y, 1.52), "red", "LL_Gloss", r=0.012))
    for x in (-0.36, 0.36):
        y0 = -3.9 if x > 0 else -0.2
        out.append(ll.tube("rail", [(x, y0, 2.22), (x, 1.70, 2.22)], 0.014, YELLOW, "LL_Gloss", sides=6))
        for y in [y0 + 0.3 + 0.62 * k for k in range(9 if x > 0 else 3)]:
            out.append(K.slab("strap", (0.012, 0.030, 0.13), (x, y, 2.085), "charcoal", r=0))
            out.append(ll.tube("loop", [(x, y + 0.050 * math.cos(a), 2.040 + 0.050 * math.sin(a)) for a in (k * math.tau / 8 for k in range(8))], 0.0085, YELLOW, "LL_Gloss", sides=4, closed=True))
    for y in [-4.0 + 1.57 * k for k in range(6)]:
        for x in (-0.33, 0.33):
            if x > 0 or not -2.95 < y < 0:
                out.append(ll.tube("pole", [(x, y, UP), (x, y, 4.062)], 0.0155, YELLOW, "LL_Gloss", sides=6, caps=False))

    # stairs climb towards the back on the right-hand side
    n, y0, y1 = 10, -2.46, -0.34
    rise, run = (UP - LOW) / n, (y1 - y0) / (n - 1)
    for i in range(n - 1):
        y, z = y0 + run * (i + 0.5), LOW + rise * (i + 1)
        out.append(K.slab("tread", (0.60, run + 0.02, 0.035), (-0.855, y, z - 0.035), FLOOR, r=0))
        out.append(K.slab("riser", (0.60, 0.012, rise), (-0.855, y - run / 2, z - rise), LINING, r=0))
        out.append(K.decal("nosing", K.rrect(-1.15, y - run / 2 - 0.008, -0.56, y - run / 2 + 0.035, 0), (0, 0, z + 0.002), YELLOW, (0, 0, 0)))
    slope = [(y0 - 0.06, LOW), (y0 - 0.06, LOW + 0.34), (y1 - 0.02, UP + 0.02), (y1 + 0.03, UP + 0.02), (y1 + 0.03, UP - 0.32), (y0 + 0.42, LOW)]
    out.append(K.profile_x("stringer", slope, -0.565, -0.535, "teal", "LL_Gloss", r=0.006))
    out.append(K.pipe("handrail", [(-0.55, y0 - 0.06, LOW), (-0.55, y0 - 0.06, LOW + 1.05), (-0.55, y1 - 0.10, UP + 0.92), (-0.55, y1 + 0.03, UP + 0.92), (-0.55, y1 + 0.03, UP)], 0.016, YELLOW, "LL_Gloss", 6, bend=0.10, seg=2))
    out.append(K.slab("guard", (0.03, 1.90, 0.74), (-0.535, -1.33, UP), "teal", "LL_Gloss", r=0.008))
    out.append(K.slab("guard", (0.62, 0.03, 0.74), (-0.86, -2.31, UP), "teal", "LL_Gloss", r=0.008))
    out.append(K.pipe("guard_rail", [(-1.15, -2.31, UP + 0.86), (-0.535, -2.31, UP + 0.86), (-0.535, -0.40, UP + 0.86)], 0.015, YELLOW, "LL_Gloss", 6, bend=0.06, seg=2))

    # driver's cab
    cx = -0.70
    out.append(K.slab("cab_floor", (0.98, 1.36, 0.16), (cx, -4.76, LOW), ll.mix(FLOOR, "charcoal", 0.4), r=0.01))
    out.append(K.slab("cab_back", (1.00, 0.04, 1.10), (cx, -4.04, LOW), "teal", "LL_Gloss", r=0.01))
    out.append(K.slab("cab_screen", (1.00, 0.02, 0.86), (cx, -4.04, LOW + 1.10), ll.mix("teal", "glass", 0.5), "LL_Gloss", r=0.004))
    out.append(K.slab("cab_door", (0.035, 0.82, 0.86), (-0.205, -4.48, LOW), "teal", "LL_Gloss", r=0.012))
    out.append(K.pipe("cab_rail", [(-0.205, -4.10, 1.36), (-0.205, -4.86, 1.36), (-0.205, -4.86, LOW)], 0.016, YELLOW, "LL_Gloss", 6, bend=0.08, seg=2))
    s = [K.slab("cushion", (0.50, 0.50, 0.12), (0, 0, 0.36), "charcoal", "LL_Cloth", r=0.04), K.slab("back", (0.48, 0.12, 0.66), (0, 0.27, 0.44), "charcoal", "LL_Cloth", r=0.045, rot=(-9, 0, 0), taper=(0.84, 0.8)),
         K.slab("head", (0.26, 0.09, 0.18), (0, 0.375, 1.10), "charcoal", "LL_Cloth", r=0.035, rot=(-6, 0, 0)), K.lathe("base", [(0.19, 0), (0.17, 0.03), (0.07, 0.06), (0.07, 0.37)], color="steel", mat="LL_Metal", sides=10)]
    out.append(K.place(ll.join("driver_seat", s), (cx, -4.55, LOW + 0.16)))
    dash = [(-5.72, 0.52), (-5.72, 1.095), (-5.50, 1.125), (-5.36, 1.085), (-5.30, 0.98), (-5.38, 0.80), (-5.46, 0.52)]
    out.append(K.profile_x("dash", dash, -1.10, -0.12, ll.mix("charcoal", "warm_grey", 0.22), r=0.02, angle=45, cuts=(-0.8, -0.45)))
    shelf = [(-5.80, 0.36), (-5.80, 1.050), (-5.62, 1.065), (-5.56, 1.03), (-5.58, 0.36)]
    out.append(K.profile_x("shelf", shelf, -0.12, 0.98, LINING, r=0.015, angle=45))
    out.append(K.slab("binnacle", (0.42, 0.13, 0.12), (cx, -5.42, 1.075), "charcoal", "LL_Gloss", r=0.03, rot=(-20, 0, 0)))
    for x, r, c in ((-0.10, 0.045, "mint"), (0.0, 0.034, "sun"), (0.10, 0.045, "mint")):
        out.append(K.decal("dial", K.circle(r, 10), (cx + x, -5.372, 1.150), c, (90 - 20, 0, 180), "LL_Emit"))
    out.append(K.slab("tablet", (0.20, 0.02, 0.13), (-0.27, -5.38, 1.12), "charcoal", "LL_Gloss", r=0.008, rot=(-20, 0, 25)))
    centre, tilt = Vector((cx, -5.16, 1.13)), Matrix.Rotation(math.radians(38), 3, "X")
    ringp = [centre + tilt @ Vector((0.225 * math.cos(a), 0.225 * math.sin(a), 0)) for a in (k * math.tau / 18 for k in range(18))]
    out.append(ll.tube("wheel", ringp, 0.0155, "charcoal", "LL_Gloss", sides=6, closed=True))
    for a in (math.radians(d) for d in (90, 210, 330)):
        out.append(ll.tube("spoke", [centre + tilt @ Vector((0, 0, -0.03)), centre + tilt @ Vector((0.222 * math.cos(a), 0.222 * math.sin(a), 0))], 0.012, "steel", "LL_Metal", sides=5))
    hub = K.lathe("hub", [(0.052, -0.05), (0.052, -0.022), (0.036, -0.012), (0, -0.010)], color=YELLOW, mat="LL_Gloss", sides=10)
    hub.data.transform(Matrix.Translation(centre) @ tilt.to_4x4())
    out.append(hub)
    out.append(ll.tube("column", [centre + tilt @ Vector((0, 0, -0.04)), (cx, -5.36, 0.80)], 0.028, "charcoal", sides=7))
    out += bell((0.06, -5.68, 1.062), 0.078)

    # card readers by the doors
    for x, y in ((0.36, -4.62), (0.58, -0.08)):
        out.append(ll.tube("reader_pole", [(x, y, LOW), (x, y, 2.40)], 0.0175, YELLOW, "LL_Gloss", sides=6, caps=False))
        out.append(K.slab("reader", (0.09, 0.15, 0.24), (x + 0.04, y, 1.32), "teal", "LL_Gloss", r=0.022))
        out.append(K.decal("reader_light", K.rrect(-0.045, -0.03, 0.045, 0.03, 0.01, 1), (x + 0.0865, y, 1.49), "mint", (90, 0, 90), "LL_Emit"))
    return out
