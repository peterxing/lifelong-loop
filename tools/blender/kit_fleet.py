"""City bus and metro cars: bodies wrapped with kit_skin.Coach, simple interiors behind clear glass. Registered by kit_street.py.

Front is -Y, the left side (doors) is +X. The metro doors slide in two gangs per side, so the game opens a whole side by
moving two objects: doors_left_a towards the front, doors_left_b towards the back (and the same on the right).
"""
import math

import kit_skin as S
import kit_util as K
import ll
from kit_cars import FRIT, LAMP, RED, RUBBER, bake, shell
from kit_loopbus import densify, glazing, stud, TINT
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

YELLOW = "loop_yellow"


# ---------------------------------------------------------------- shared pieces

def roof(B, stations, color, crown=0.03, step=1.5):
    """Close the top of a coach body with a gently domed skin."""
    ring = [B.point(s, B.top) for s in stations]
    z = max(p.z for p in ring)
    hw = max(p.x for p in ring)

    def h(x, y):
        y0 = y
        for _ in range(6):
            y0 = y - B.shift(y0, z)
        return z - B.dip(y0, z) + crown * max(0, 1 - (x / hw) ** 2)
    outline = [(p.x, p.y) for p in ring]
    inner = K.offset_loop(K.ccw(outline), -0.15)
    n = int((B.back - B.front) / step)
    grid = [Vector((x * hw, B.front + 0.5 + (B.back - B.front - 1.0) * k / n)) for k in range(n + 1) for x in (-0.6, -0.2, 0.2, 0.6)]
    grid = [g for g in grid if K.inside(g, inner)]
    pts = [Vector(p) for p in outline] + grid
    vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, [(i, (i + 1) % len(outline)) for i in range(len(outline))], [], 0, 1e-6)
    fs = [f if (vs[f[1]] - vs[f[0]]).cross(vs[f[2]] - vs[f[0]]) > 0 else f[::-1] for f in fs if K.inside((vs[f[0]] + vs[f[1]] + vs[f[2]]) / 3, outline)]
    slope = lambda p: Vector((h(p.x - 0.01, p.y) - h(p.x + 0.01, p.y), h(p.x, p.y - 0.01) - h(p.x, p.y + 0.01), 0.02)).normalized()
    return S.finish("roof", [Vector((p.x, p.y, h(p.x, p.y))) if i >= len(outline) else ring[i] for i, p in enumerate(vs)], [tuple(f) for f in fs], [slope(p) for p in vs], [(color, "LL_Gloss")] * len(fs)), z


def leaf(B, s0, s1, z0, z1, pane, color, inside, us=(), d0=0.008, d1=0.050, r=0.05):
    """One glazed door leaf in the skin: (opaque part, glass)."""
    edge = K.rrect(s0, z0, s1, z1, r, 2)
    solid = [B.sheet("leaf", K.offset_loop(edge, -0.008), [pane], us=us, vs=[z0 + 0.7], depth=d0, color=color, mat="LL_Gloss"), B.sheet("leaf_in", edge, [pane], us=us, depth=d1, color=inside, mat="LL_Gloss", flip=True),
             B.edge("leaf_rim", edge, [(-0.008, d0, 0), (0, d0 + 0.008, 90), (0, d1, 90)], color, "LL_Gloss", hole=False), B.edge("pane_rim", pane, [(0.0, d0, 40), (0, d1, 90)], FRIT, "LL_Gloss"),
             B.edge("pane_frit", pane, [(0, d0 + 0.010, 0), (-0.020, d0 + 0.010, 0)], FRIT, "LL_Gloss")]
    return solid, B.sheet("pane", pane, us=us, depth=(d0 + d1) / 2, color=TINT, mat="LL_GlassClear")


def bench(width, color, shell, at, turn=0):
    """A light bus seat for one or more people (36 triangles), facing -Y, cushion at 0.45 m."""
    a = [(-0.24, 0.40), (-0.23, 0.46), (0.14, 0.44), (0.23, 0.98), (0.29, 0.98), (0.22, 0.38)]
    o = K.profile_x("seat", a, -width / 2, width / 2, color, "LL_Cloth", r=0)
    ll.paint(o, shell, where=lambda c, n: n.y > 0.4 or n.z < -0.5)
    f = K.slab("seat_foot", (0.06, 0.26, 0.40), (0, 0.02, 0), "charcoal", r=0)
    return K.place(ll.join("seat", [o, S.drop(f, lambda c, n: abs(n.z) > 0.5)]), at, (0, 0, turn))


def pole(x, y, z0, z1, r=0.0165):
    return ll.tube("pole", [(x, y, z0), (x, y, z1)], r, YELLOW, "LL_Gloss", sides=6, caps=False)


def disc_wheel(name, r, w, x, y, side, rim):
    """A plain steel bus wheel (320 triangles)."""
    R, sides = r * 0.62, 20
    prof = [(r * 0.90, 0.0), (r, w * 0.14), (r, w * 0.86), (r * 0.955, w), (R * 1.03, w * 0.965), (R * 0.95, w * 0.90), (R * 0.60, w * 0.72), (R * 0.40, w * 0.90), (0, w * 0.93)]
    tone = [RUBBER, K.dim(RUBBER, 0.86), RUBBER, RUBBER, rim, rim, rim, K.dim(rim, 0.8)]
    o = K.lathe("wheel", prof, color=RUBBER, sides=sides, angle=45, colors=tone)
    o.data.materials.append(ll.material("LL_Gloss"))
    at = o.data.color_attributes["Color"]
    for p in o.data.polygons:
        q = math.hypot(p.center.x, p.center.y)
        if q < R and p.center.z > w * 0.4:
            p.material_index = 1
            if R * 0.65 < q < R * 0.88 and int((math.atan2(p.center.y, p.center.x) % math.tau) / (math.tau / sides)) % 2:
                for li in p.loop_indices:
                    at.data[li].color = (*ll.rgb(K.dim(rim, 0.45)), 1)
    o.name = o.data.name = name
    K.place(o, (-w / 2, 0, 0), (0, 90, 0))
    if side < 0:
        K.place(o, (0, 0, 0), (0, 0, 180))
    o.location = (x, y, r)
    return o


# ---------------------------------------------------------------- the single-decker

BUS = [(32, 0.20, 1.2), (148, 0.24, 1.2), (222, 0.28, 1.2), (60, 0.05, 2.6, (1.2, -3.0, 1.4))]
CITY_SEATS = [[round(s * 0.72 + q, 2), y, z, 0] for y, z, sides in ((-2.0, 0.81, (1, -1)), (-1.2, 0.81, (-1,)), (1.35, 0.81, (1, -1)), (2.55, 1.11, (1, -1)), (3.35, 1.11, (1, -1)), (4.15, 1.11, (1, -1)), (4.95, 1.11, (1, -1))) for s in sides for q in (-0.22, 0.22)]


@K.asset("vehicles", "SM_CityBus", views=BUS, size=(1000, 620), ao=False, extra={"floor_z": 0.36, "driver": [-0.68, -4.44, 0.91, 0], "seats": CITY_SEATS})
def city_bus():
    """A 12 m low-floor single-decker in soft grey and slate: anybody's bus, nobody's livery."""
    B = S.Coach(front=-5.9, back=5.9, width=2.5, foot=0.28, wall=2.68, rt=0.30, rf=0.42, rr=0.34, bf=4.0, bb=8.0, tumble=(1.1, 0.012), lean=(0.9, 0.32, 1.6, 2.0), lean_from=1.4, tuck=0.03, back_lean=0.05, brow=0.06)
    F, END, T, axf, axr, W, A = B.sf, B.round, 0.06, -3.15, 2.70, 0.48, 0.575
    white, slate = ll.mix("white", "warm_grey", 0.30), ll.mix("navy", "steel", 0.42)
    lining, floor = ll.mix("cream", "white", 0.5), ll.mix("steel", "navy", 0.35)
    bends = B.stations(5, 4)
    behind = [k * 0.19 for k in range(-5, 6)]
    rows = [0.42, 1.10, 1.70, 2.30, B.wall] + [B.wall + B.rt * math.pi / 2 * k / 3 for k in (1, 2)]

    def R(y0, y1, z0, z1, r=0.09):
        return K.rrect(B.right(max(y0, y1)), z0, B.right(min(y0, y1)), z1, r, 2)

    def L(y0, y1, z0, z1, r=0.09):
        return K.rrect(B.left(min(y0, y1)), z0, B.left(max(y0, y1)), z1, r, 2)

    windscreen = densify(K.ccw(K.rrect(F - 1.16, 1.00, F + 1.16, 2.34, (0.30, 0.30, 0.14, 0.14), 4)), bends, rows)
    cab, right_, left1, left2 = R(-4.98, -4.02, 1.02, 2.30), R(-3.86, 5.20, 1.24, 2.30), L(-3.86, -0.86, 1.24, 2.30), L(0.86, 5.20, 1.24, 2.30)
    back = densify(K.rrect(-0.86, 1.42, 0.86, 2.24, 0.14, 3), bends + [b - END for b in bends])
    doors = {"door_front": (-5.10, -4.02), "door_rear": (-0.70, 0.70)}
    gaps = {k: L(a, b, 0.32, 2.36, 0.06) for k, (a, b) in doors.items()}

    def arch(s):
        a0 = math.asin((W - B.foot) / A)
        return [(s - A * math.cos(a), W + A * math.sin(a)) for a in (-a0 + (math.pi + 2 * a0) * i / 14 for i in range(15))][::-1]
    arches = [arch(B.right(axf)), arch(B.right(axr)), arch(B.left(axf)), arch(B.left(axr))]
    notches = [a + [(a[-1][0], B.foot - 0.05), (a[0][0], B.foot - 0.05)] for a in arches]
    holes = [windscreen, cab, right_, left1, left2, *gaps.values(), back, [(u + END, v) for u, v in back]] + notches
    # slate skirt, rising in one sweep at the back; dark band behind the glass
    rise = lambda y: 0.66 + 0.60 * K.smooth01((y - 1.2) / 3.6)
    ys = [-5.2, -2, 1.2, 1.8, 2.4, 3.0, 3.6, 4.2, 4.8, 5.4]
    top = [(0, 1.26)] + [(B.right(y), float(rise(y))) for y in ys[::-1]] + [(F - 1.05, 0.66), (F + 1.05, 0.66)] + [(B.left(y), float(rise(y))) for y in ys] + [(END, 1.26)]
    skirt = [(0, B.foot), (END, B.foot)] + top[::-1]
    band = [[(0, 1.17), (B.right(-3.99) - 0.0, 1.17), (B.right(-3.99), 2.37), (0, 2.37)], [(B.left(-3.95), 1.17), (END, 1.17), (END, 2.37), (B.left(-3.95), 2.37)]]
    capsule = densify(K.rrect(F - 0.98, 2.40, F + 0.98, 2.67, 0.07, 3), bends)
    grille = K.rrect(F - 0.62, 0.40, F + 0.62, 0.52, 0.05, 3)
    regions = [(skirt, slate), (band[0], FRIT), (band[1], FRIT), (capsule, FRIT), (grille, FRIT)]
    regions += [([(s - 0.005, 0.32), (s + 0.005, 0.32), (s + 0.005, 1.17), (s - 0.005, 1.17)], K.dim(slate, 0.55)) for s in [B.right(y) for y in (-2.2, -0.7, 0.8, 1.9, 3.5, 4.8)] + [B.left(y) for y in (-2.2, 1.9, 3.5, 4.8)]]
    whole = [(0, B.foot), (END, B.foot), (END, B.top), (0, B.top)]
    solid, glass = [B.sheet("shell", whole, holes, regions, bends, rows, color=white, mat="LL_Gloss")], []
    solid.append(B.sheet("lining", [(0, 0.34), (END, 0.34), (END, B.wall + 0.2), (0, B.wall + 0.2)], holes, (), B.stations(2, 2), [1.1, 2.4, B.wall], depth=T, color=lining, flip=True))
    solid.append(B.edge("sill", [(u, B.foot) for u in sorted(set([0, END] + bends))], [(0.0, 0, 60), (0.0, 0.10, 90)], K.dim(slate, 0.4), "LL_Gloss", hole=False, closed=False))
    for loop in (windscreen, cab, right_, left1, left2, back):
        solid.append(B.lip("rim", loop, RUBBER, "LL_Gloss", b=0.010, deep=T))
    pillars = {id(right_): [B.right(y) for y in (-2.35, -0.84, 0.67, 2.18, 3.69)], id(left1): [B.left(-2.36)], id(left2): [B.left(2.31), B.left(3.76)]}
    for loop in (windscreen, cab, right_, left1, left2, back):
        a, g = glazing(B, loop, bends + [b - END for b in bends], pillars.get(id(loop), ()), 1.24, 2.30, frit=0.03)
        solid += a
        glass.append(g)
    for loop in gaps.values():
        solid += [B.lip("frame", loop, RUBBER, "LL_Paint", b=0.010, deep=0.10), B.edge("seal", loop, [(0, 0.056, 0), (-0.035, 0.056, 0)], RUBBER), B.edge("seal_in", loop, [(0, 0.062, 180), (-0.035, 0.062, 180)], RUBBER, hole=False)]
    solid += [ll.tube("arch", B.trail(a, -0.002), 0.024, RUBBER, sides=5) for a in arches]
    top_, z = roof(B, sorted(set(bends)), white)
    solid.append(top_)
    solid.append(K.stack("cooler", K.rrect(-0.75, -2.6, 0.75, 0.2, 0.25, 4), [(0.03, 0), (0.0, 0.03), (0.0, 0.12), (0.05, 0.17), (0.14, 0.185)], white, "LL_Gloss", (0, 0, z + 0.0), angle=60))
    solid += [K.decal("vent", K.rrect(x - 0.24, -2.1 + k * 0.12, x + 0.24, -2.04 + k * 0.12, 0.02, 1), (0, 0, z + 0.1905), K.dim(white, 0.45), (0, 0, 0)) for x in (-0.34, 0.34) for k in range(4)]
    solid += [K.stack("hatch", K.rrect(-0.32, y - 0.30, 0.32, y + 0.30, 0.07, 2), [(0.0, 0), (0.0, 0.03), (0.03, 0.045)], ll.mix(white, "steel", 0.15), "LL_Gloss", (0, 0, z + 0.022), angle=60) for y in (1.6, 4.0)]

    # lamps, plates, mirrors, wiper
    heads, tails, ind = [], [], {1: [], -1: []}
    for sgn in (1, -1):
        solid.append(stud(B, F + sgn * 0.93, 0.80, [(0.150, -0.004), (0.154, 0.008), (0.140, 0.022), (0.122, 0.006)], ll.mix(white, "steel", 0.3), "LL_Gloss", 18))
        heads.append(stud(B, F + sgn * 0.93, 0.80, [(0.122, 0.006), (0.09, 0.024), (0, 0.032)], LAMP, "LL_Emit", 18))
        ind[sgn].append(stud(B, F + sgn * 1.17, 0.80, [(0.062, 0.004), (0.045, 0.018), (0, 0.022)], "orange", "LL_Emit", 12))
        b = -sgn * 0.93
        for v, tone, group in ((1.02, RED, tails), (0.84, "orange", ind[sgn])):
            solid.append(stud(B, b, v, [(0.088, -0.004), (0.090, 0.006), (0.074, 0.012)], FRIT, "LL_Gloss", 12))
            group.append(stud(B, b, v, [(0.074, 0.008), (0.055, 0.020), (0, 0.024)], tone, "LL_Emit", 12))
        root = B.at(F + sgn * 1.25, 2.52, 0.01)
        x, y = root.x + sgn * 0.18, root.y - 0.36
        solid += [K.pipe("mirror_arm", [root, (root.x + sgn * 0.02, y, 2.56), (x, y, 2.50), (x, y, 2.20)], 0.018, FRIT, "LL_Gloss", 6, bend=0.09, seg=2), K.slab("mirror", (0.20, 0.09, 0.36), (x, y, 1.86), FRIT, "LL_Gloss", r=0.035, seg=2, rot=(0, 0, sgn * -8)), K.decal("glass", K.rrect(-0.08, -0.145, 0.08, 0.145, 0.03, 2), (x + sgn * 0.007, y + 0.047, 2.04), ll.mix("sky", "white", 0.4), (90, 0, 180 + sgn * -8), "LL_Metal")]
    solid += [B.pad("plate_f", K.rrect(F - 0.24, 0.345, F + 0.24, 0.385 + 0.05, 0.012, 1), 0.012, "white", "LL_Gloss", us=bends), B.pad("plate_b", K.rrect(-0.24, 0.52, 0.24, 0.62, 0.012, 1), 0.010, "sun", "LL_Gloss", us=behind), B.pad("engine", K.rrect(-0.66, 0.72, 0.66, 1.18, 0.06, 2), 0.008, K.dim(slate, 0.9), "LL_Gloss", b=0.008, us=behind)]
    solid += [B.sheet("slot", K.rrect(-0.56, 0.79 + k * 0.09, 0.56, 0.83 + k * 0.09, 0.015, 1), depth=-0.0095, color=FRIT, us=behind) for k in range(4)]
    solid += [ll.tube("wiper", [B.at(F + a, 1.04, -0.018), B.at(F + b_, 1.75, -0.02)], 0.010, FRIT, sides=4) for a, b_ in ((0.55, 0.12), (-0.25, -0.68))]
    displays = [B.sheet("display_front", K.rrect(F - 0.86, 2.435, F + 0.86, 2.635, 0), us=bends, depth=-0.004, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True)]

    # inside: low floor, a raised back, seats, poles, the driver
    ring = B.ring(0.4, T + 0.004, 2)
    low = K.plate("floor", ring, 0.30, 0.36, floor, r=0)
    solid += [low, K.plate("ceiling", B.ring(2.70, 0.13, 2), 2.72, 2.74, "white", r=0)]
    solid += [K.slab("light", (0.10, 4.6, 0.02), (x, y, 2.702), ll.mix("sun", "white", 0.7), "LL_Emit", r=0) for x in (-0.45, 0.45) for y in (-1.6, 3.2)]
    solid.append(S.drop(K.slab("step", (2.30, 3.72, 0.30), (0, 3.88, 0.36), ll.mix(floor, "warm_grey", 0.15), r=0), lambda c, n: n.z < -0.5 or abs(n.x) > 0.5 or n.y > 0.5))
    solid.append(K.decal("nosing", K.rrect(-0.55, 2.03, 0.55, 2.08, 0), (0, 0, 0.663), YELLOW, (0, 0, 0)))
    for x in (-0.96, 0.96):
        solid.append(S.drop(K.slab("wheelbox", (0.46, 1.30, 0.62), (x, axf, 0.36), lining, r=0.02), lambda c, n, side=x: n.x * side > 0.5 or n.z < -0.5))
    cloth, back_c = ll.mix("teal", "navy", 0.35), ll.mix("warm_grey", "white", 0.3)
    for y in (2.55, 3.35, 4.15, 4.95):
        solid += [bench(0.88, cloth, back_c, (x, y, 0.66)) for x in (-0.72, 0.72)]
    solid += [bench(0.88, cloth, back_c, (-0.72, y, 0.36)) for y in (-2.0, -1.2, 1.35)] + [bench(0.88, cloth, back_c, (0.72, y, 0.36)) for y in (-2.0, 1.35)]
    solid += [pole(x, y, 0.36, 2.72) for x, y in ((0.40, -3.95), (0.42, -0.72), (0.42, 0.72), (-0.30, -0.4), (-0.30, 0.9), (0.30, -2.4), (0.28, 2.10), (-0.28, 2.10), (0.28, 3.72), (-0.28, 3.72))]
    solid += [ll.tube("rail", [(x, -3.6, 2.30), (x, 4.9, 2.30)], 0.013, YELLOW, "LL_Gloss", sides=5) for x in (-0.36, 0.36)]
    solid.append(K.slab("bay", (0.05, 1.5, 0.75), (-1.13, 0.2, 0.85), cloth, "LL_Cloth", r=0.02))
    cx = -0.68
    solid += [K.slab("cab_wall", (1.0, 0.05, 1.95), (cx, -3.92, 0.36), lining, "LL_Gloss", r=0), K.slab("cab_door", (0.04, 0.80, 0.80), (-0.19, -4.36, 0.36), slate, "LL_Gloss", r=0.01), bench(0.50, "charcoal", "charcoal", (cx, -4.40, 0.46)), K.profile_x("dash", [(-5.66, 0.4), (-5.62, 1.0), (-5.30, 1.02), (-5.16, 0.92), (-5.30, 0.4)], -1.08, 0.95, ll.mix("charcoal", "warm_grey", 0.25), r=0.015)]
    c = Vector((cx, -5.02, 1.06))
    solid.append(ll.tube("steer", [c + Vector((0.21 * math.cos(a), 0.17 * math.sin(a), 0.13 * math.sin(a))) for a in (k * math.tau / 14 for k in range(14))], 0.015, "charcoal", "LL_Gloss", sides=5, closed=True))
    solid.append(ll.tube("column", [c, (cx, -5.22, 0.85)], 0.03, "charcoal", sides=5, caps=False))
    solid += [K.slab("reader", (0.09, 0.14, 0.22), (0.44, -3.95, 1.30), "teal", "LL_Gloss", r=0.02)]

    dark = K.dim(RUBBER, 0.8)                              # wheel wells and belly
    for y in (axf, axr):
        for sgn in (-1, 1):
            arc = [(y - (A + 0.015) * math.cos(math.pi * k / 8), W + (A + 0.015) * math.sin(math.pi * k / 8)) for k in range(9)]
            arc = [(arc[0][0], 0.29)] + arc + [(arc[-1][0], 0.29)]
            vs = [(sgn * 1.21, a, b) for a, b in arc] + [(sgn * 0.70, a, b) for a, b in arc]
            m = len(arc)
            fs = [(k, k + 1, m + k + 1, m + k) if sgn < 0 else (k, m + k, m + k + 1, k + 1) for k in range(m - 1)] + [tuple(range(m, 2 * m)) if sgn < 0 else tuple(range(m, 2 * m))[::-1]]
            solid.append(ll.mesh("well", vs, fs, dark))
    solid += [K.slab("pan", (2 * x, b - a, 0.05), (0, (a + b) / 2, 0.285), dark, r=0) for a, b, x in ((-5.5, -3.78, 1.10), (-3.78, -2.52, 0.70), (-2.52, 2.07, 1.17), (2.07, 3.33, 0.70), (3.33, 5.6, 1.12))]

    moving, panes = [], []
    for name, (a, b) in doors.items():
        s0, s1 = B.left(a) + 0.012, B.left(b) - 0.012
        m = (s0 + s1) / 2
        parts, clear = [], []
        for u0, u1 in ((s0, m - 0.006), (m + 0.006, s1)):
            p, g = leaf(B, u0, u1, 0.335, 2.345, K.rrect(u0 + 0.06, 0.52, u1 - 0.06, 2.25, 0.06, 2), slate, lining)
            parts, clear = parts + p, clear + [g]
        for s in (m - 0.09, m + 0.09):
            parts.append(ll.tube("grip", [B.at(s, 0.95, 0.05), B.at(s, 0.99, 0.10), B.at(s, 1.60, 0.10), B.at(s, 1.64, 0.05)], 0.013, YELLOW, "LL_Gloss", sides=5, caps=False))
        moving.append((ll.join(name, parts), ll.join("panes", clear), B.at(s0, 0.335, 0.03), name))
    return finish_vehicle("SM_CityBus", solid, glass, moving, [disc_wheel(n, W, 0.28 if y < 0 else 0.46, sx * (1.23 - (0.14 if y < 0 else 0.23)), y, sx, ll.mix("steel", "white", 0.35)) for n, sx, y in (("wheel_fl", 1, axf), ("wheel_fr", -1, axf), ("wheel_rl", 1, axr), ("wheel_rr", -1, axr))],
                          [ll.join("lamp_head", heads), ll.join("lamp_tail", tails), ll.join("lamp_ind_l", ind[1]), ll.join("lamp_ind_r", ind[-1])] + displays, 0.28, 1.6)


def finish_vehicle(name, solid, glass, moving, wheels, extras, z0, z1):
    """Join the body, bake shade with the glass out of the way, then attach glass and set the hinges."""
    for o in solid:
        if o.name.startswith("shell"):                     # painted panels get smooth shade, not a baked blotch
            shell(o, z0, z0 + 0.45)
    body, clear = K.grade(ll.join(name, solid), 0.88, 1.02, z0, z1, sky=0.03), ll.join("clear", glass)
    hide = [clear] + [m[1] for m in moving]
    for o in hide:
        o.hide_render = True
    for o in [body] + [m[0] for m in moving] + wheels:
        bake(o, distance=0.8, samples=36, floor=0.28)
    for o in hide:
        o.hide_render = False
    out = [ll.join(name, [body, clear])]
    out += [K.pivot(ll.join(n, [d, p]), at, n) for d, p, at, n in moving]
    return out + wheels + extras


# ---------------------------------------------------------------- the metro

DOORS = (-7.95, -2.65, 2.65, 7.95)
FLOOR = 1.10


def bogie(name, y):
    """A two-axle truck on its own pivot, so long cars can bend round curves."""
    steel, dark = ll.mix("charcoal", "steel", 0.35), K.dim(RUBBER, 0.8)
    p = [K.profile_x("beam", [(-1.45, 0.42), (-1.45, 0.56), (-0.55, 0.60), (-0.35, 0.46), (0.35, 0.46), (0.55, 0.60), (1.45, 0.56), (1.45, 0.42), (0.45, 0.28), (-0.45, 0.28)], s * 0.98 - 0.07, s * 0.98 + 0.07, steel, r=0.012) for s in (-1, 1)]
    p += [K.slab("bolster", (1.9, 0.42, 0.18), (0, 0, 0.50), steel, r=0.02), K.lathe("spring", [(0.18, 0), (0.24, 0.06), (0.24, 0.14), (0.18, 0.20)], (0.70, 0, 0.66), dark, sides=12), K.lathe("spring", [(0.18, 0), (0.24, 0.06), (0.24, 0.14), (0.18, 0.20)], (-0.70, 0, 0.66), dark, sides=12)]
    for a in (-1.05, 1.05):
        p.append(ll.tube("axle", [(-0.75, a, 0.42), (0.75, a, 0.42)], 0.07, steel, "LL_Metal", sides=6, caps=False))
        for s in (-1, 1):
            w = K.lathe("wheel", [(0.0, 0.0), (0.45, 0.0), (0.45, 0.03), (0.42, 0.04), (0.42, 0.13), (0.34, 0.13), (0.30, 0.10), (0.14, 0.10), (0.12, 0.13), (0, 0.13)], color="steel", mat="LL_Metal", sides=16, colors=[dark, "steel", "steel", "steel", "steel", steel, steel, steel, steel])
            p.append(K.place(w, (s * 0.70, a, 0.42), (0, 90 * s, 0)))
            p.append(K.slab("box", (0.12, 0.24, 0.24), (s * 1.08, a, 0.30), dark, r=0.02))
    o = ll.join(name, p)
    K.place(o, (0, y, 0))
    return o


class Carriage(S.Coach):
    """A rail car. Where it meets the next car its end is flat, so there only the sides roll over into the roof."""

    def __init__(self, flat_front=False, **shape):
        super().__init__(**shape)
        self.flat_front = flat_front

    def flat(self, y):
        return y > 0 or self.flat_front

    def point(self, s, v):
        x, y, _, _ = self.plan(s)
        if not self.flat(y):
            return super().point(s, v)
        z, d = self.profile(v)
        return Vector((x * (self.hw - d) / self.hw, y + self.shift(y, z), z - self.dip(y, z)))

    def ring(self, z, inset, corner=4, extra=()):
        out = []
        for s in self.stations(corner) + list(extra):
            x, y, nx, ny = self.plan(s)
            x, y = (x * (self.hw - inset) / self.hw, y - ny * min(inset, 0.08)) if self.flat(y) else (x - nx * inset, y - ny * inset)
            out.append((s % self.round, (x, y + self.shift(y, z))))
        return [p for _, p in sorted(out)]


def coupler(y, sgn):
    """The coupler head at y, its drawbar, and the bracket that hangs it from the underframe."""
    c = ll.mix("charcoal", "steel", 0.4)
    return [K.slab("coupler", (0.28, 0.32, 0.23), (0, y, 0.62), c, "LL_Metal", r=0.035), K.slab("drawbar", (0.13, 1.00, 0.12), (0, y - sgn * 0.60, 0.675), c, "LL_Metal", r=0.015), K.slab("draw_bracket", (0.46, 0.26, 0.30), (0, y - sgn * 1.05, 0.63), c, "LL_Metal", r=0.02)]


def train(name, cab):
    """One 23 m car. cab = True gives the leading car its face; both kinds have open gangways where cars meet."""
    front, back = -11.42, 11.42
    if cab:
        B = Carriage(front=front - 0.05, back=back, width=3.2, foot=0.92, wall=3.14, rt=0.50, rf=0.62, rr=0.10, bf=3.4, bb=60, tumble=(1.9, 0.030), lean=(1.75, 1.05, 1.75, 1.75), lean_from=2.3, tuck=0.05, back_lean=0.0, brow=0.16)
    else:
        B = Carriage(flat_front=True, front=front, back=back, width=3.2, foot=0.92, wall=3.14, rt=0.50, rf=0.10, rr=0.10, bf=60, bb=60, tumble=(1.9, 0.030), lean=(1.0, 0.0, 1.0, 1.0), tuck=0.05, back_lean=0.0)
    F, END, T = B.sf, B.round, 0.07
    white, green, door_c = ll.mix("white", "steel", 0.16), "loop_green", ll.mix("teal", "white", 0.12)
    lining, floor = ll.mix("cream", "white", 0.6), ll.mix("steel", "navy", 0.30)
    bends = B.stations(5 if cab else 2, 6 if cab else 1)
    rows = [1.35, 1.80, 2.45, B.wall] + [B.wall + B.rt * math.pi / 2 * k / 4 for k in (1, 2, 3)]

    def box(side, y0, y1, z0, z1, r=0.12, seg=2):
        f = B.left if side > 0 else B.right
        a, b = sorted((f(y0), f(y1)))
        return K.rrect(a, z0, b, z1, r, seg)
    bays = [(a + 0.725 + 0.42, b - 0.725 - 0.42) for a, b in zip(DOORS, DOORS[1:])] + [(DOORS[-1] + 1.10, back - 0.62)]
    if not cab:
        bays.append((front + 0.62, DOORS[0] - 1.10))
    windows = [box(s, *q, 1.92, 2.92) for s in (1, -1) for q in bays]
    gaps = {(s, k): box(s, y - 0.725, y + 0.725, FLOOR, 3.03, 0.07) for s in (1, -1) for k, y in enumerate(DOORS)}
    way = K.rrect(-0.68, FLOOR + 0.02, 0.68, 3.06, 0.14, 2)                      # the open gangway at the back
    holes = windows + list(gaps.values()) + [way, [(u + END, v) for u, v in way]]
    regions = [([(0, 0.92), (END, 0.92), (END, 1.04), (0, 1.04)], ll.mix("charcoal", "steel", 0.35))]
    regions += [([(0, 1.30), (END, 1.30), (END, 1.58), (0, 1.58)], green), ([(0, 1.58), (END, 1.58), (END, 1.63), (0, 1.63)], YELLOW)]
    regions += [(box(s, a - 0.10, b + 0.10, 1.82, 3.02, 0.16), FRIT) for s in (1, -1) for a, b in bays]
    solid, glass, extras = [], [], []
    if cab:
        shield = densify(K.ccw(K.rrect(F - 1.36, 1.86, F + 1.36, 3.10, (0.42, 0.42, 0.30, 0.30), 4)), bends, rows)
        side_l, side_r = (box(s, -10.05, -9.25, 1.92, 2.86) for s in (1, -1))
        holes += [shield, side_l, side_r]
        chin = [(F - 1.75, 0.92), (F + 1.75, 0.92), (F + 1.75, 1.30), (F + 1.30, 1.72), (F - 1.30, 1.72), (F - 1.75, 1.30)]
        mask = densify(K.ccw(K.rrect(F - 1.50, 1.74, F + 1.50, 3.50, (0.46, 0.46, 0.40, 0.40), 5)), bends, rows)
        regions += [(K.round_poly(chin, 0.15, 3), green), (mask, FRIT), (densify(K.rrect(F - 0.60, 1.05, F + 0.60, 1.17, 0.05, 2), bends), FRIT), (box(1, -10.15, -9.15, 1.82, 2.96), FRIT), (box(-1, -10.15, -9.15, 1.82, 2.96), FRIT)]
        extras.append(B.sheet("display_front", K.rrect(F - 0.55, 3.19, F + 0.55, 3.37, 0), us=bends, depth=-0.004, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True))
        heads, tails = [], []
        for s in (1, -1):
            q = densify(K.rrect(F + s * 1.08 - 0.24, 1.44, F + s * 1.08 + 0.24, 1.56, 0.055, 3), bends)
            solid.append(B.edge("lamp_rim", q, [(0.03, -0.001, 0), (0.02, -0.012, 20), (0, -0.006, 50)], FRIT, "LL_Gloss"))
            heads.append(B.sheet("lamp_head", q, us=bends, depth=-0.006, color=LAMP, mat="LL_Emit"))
            q = densify(K.rrect(F + s * 1.08 - 0.20, 1.30, F + s * 1.08 + 0.20, 1.37, 0.03, 2), bends)
            tails.append(B.sheet("lamp_tail", q, us=bends, depth=-0.005, color=RED, mat="LL_Emit"))
        extras += [ll.join("lamp_head", heads), ll.join("lamp_tail", tails)]
        solid.append(ll.tube("wiper", [B.at(F + 0.1, 1.90, -0.02), B.at(F - 0.35, 2.62, -0.02)], 0.012, FRIT, sides=4))
        solid.append(B.lip("rim", shield, RUBBER, "LL_Gloss", b=0.012, deep=T))
        for q in (shield, side_l, side_r):
            a, g = glazing(B, q, bends, frit=0.04)
            solid += a
            glass.append(g)
    else:
        ahead = K.rrect(F - 0.68, FLOOR + 0.02, F + 0.68, 3.06, 0.14, 2)
        holes.append(ahead)
    along = [B.right(y) for y in (-6, -1, 4, 9)] + [B.left(y) for y in (-6, -1, 4, 9)]
    whole = [(0, B.foot), (END, B.foot), (END, B.top), (0, B.top)]
    solid.append(B.sheet("shell", whole, holes, regions, bends + along, rows, color=white, mat="LL_Gloss"))
    solid.append(B.sheet("lining", [(0, FLOOR - 0.02), (END, FLOOR - 0.02), (END, B.wall + 0.25), (0, B.wall + 0.25)], holes, (), B.stations(2, 2 if cab else 1) + along, [1.9, B.wall], depth=T, color=lining, flip=True))
    solid.append(B.edge("sill", [(u, B.foot) for u in sorted(set([0, END] + bends))], [(0.0, 0, 60), (0.0, 0.16, 90)], K.dim(RUBBER, 0.8), hole=False, closed=False))
    for q in windows:
        solid.append(B.lip("rim", q, RUBBER, "LL_Gloss", b=0.010, deep=T))
        m = (min(p[0] for p in q) + max(p[0] for p in q)) / 2
        a, g = glazing(B, q, (), [m] if max(p[0] for p in q) - min(p[0] for p in q) > 2.2 else (), 1.92, 2.92, frit=0.03)
        solid += a
        glass.append(g)
    for q in gaps.values():
        solid += [B.lip("frame", q, ll.mix(RUBBER, "steel", 0.3), "LL_Gloss", b=0.010, deep=0.13)]
    # bellows where the cars join
    for y, sgn in ([(back, 1)] if cab else [(back, 1), (front, -1)]):
        for k in range(2):
            ring = K.plate("bellows", K.rrect(-0.80, 0.98, 0.80, 3.18, 0.16, 2), 0, 0.045, K.dim(RUBBER, 0.9 + 0.2 * k), r=0.012, holes=[K.rrect(-0.66, FLOOR + 0.03, 0.66, 3.04, 0.13, 2)])
            solid.append(K.place(ring, (0, y + sgn * 0.045 * k + (0.045 if sgn > 0 else 0), 0), (90, 0, 0)))
        solid += coupler(y - sgn * 0.02, sgn)
    if cab:
        solid += coupler(front - 0.10, -1)
    top_, z = roof(B, sorted(set(bends + along)), ll.mix(white, "warm_grey", 0.3), crown=0.05, step=2.4)
    solid.append(top_)
    for y in (-5.3, 5.3):
        solid.append(K.stack("cooler", K.rrect(-0.78, y - 1.5, 0.78, y + 1.5, 0.15, 3), [(0.0, 0.0), (0.0, 0.07), (0.05, 0.12), (0.12, 0.13)], ll.mix(white, "steel", 0.35), "LL_Gloss", (0, 0, z + 0.0), angle=60))
        solid += [K.decal("vent", K.rrect(-0.5, y - 1.15 + k * 0.42, 0.5, y - 0.95 + k * 0.42, 0.03, 1), (0, 0, z + 0.133), K.dim("steel", 0.5), (0, 0, 0)) for k in range(6)]

    # inside: long benches facing each other, screens and poles by the doors, loops overhead
    flat = [(p[0], p[1]) for p in B.ring(1.2, T + 0.004, 2)]
    lid = [(p[0], p[1]) for p in B.ring(3.30, 0.30, 2)]
    solid += [K.slice_at(K.plate("floor", flat, FLOOR - 0.06, FLOOR, floor, r=0), "y", (-8, -4, 0, 4, 8)), K.plate("ceiling", lid, 3.30, 3.33, "white", r=0)]
    solid += [K.slab("light", (0.14, 19.0, 0.025), (x, 0.9 if cab else 0, 3.278), ll.mix("sun", "white", 0.72), "LL_Emit", r=0) for x in (-0.62, 0.62)]
    for a, b in bays:
        L_, m = b - a + 0.30, (a + b) / 2
        n = max(2, round(L_ / 0.5))                        # places to sit; the end ones are coral, for whoever needs them most
        for s in (1, -1):
            o = K.profile_x("bench", [(-0.26, 0.36), (-0.26, 0.45), (0.10, 0.43), (0.17, 0.92), (0.23, 0.92), (0.23, 0.36)], -L_ / 2, L_ / 2, "teal", "LL_Gloss", r=0)
            K.slice_at(o, "x", [-L_ / 2 + L_ * i / n for i in range(1, n)])
            ll.paint(o, "coral", where=lambda c, _, L=L_, n=n: int((c.x + L / 2) / L * n) in (0, n - 1))
            ll.paint(o, ll.mix("warm_grey", "white", 0.4), where=lambda c, nn: nn.z < -0.5 or (nn.y < -0.9 and c.z < 0.44))
            solid.append(K.place(o, (s * 1.26, m, FLOOR), (0, 0, -90 * s)))
            for y in (m - L_ / 2 - 0.03, m + L_ / 2 + 0.03):
                solid += [K.slab("screen", (0.50, 0.03, 0.80), (s * 1.25, y, FLOOR + 0.50), ll.mix("mint", "white", 0.4), "LL_Gloss", r=0), pole(s * 0.98, y, FLOOR, 3.30)]
            solid.append(ll.tube("rail", [(s * 0.62, m - L_ / 2, FLOOR + 1.88), (s * 0.62, m + L_ / 2, FLOOR + 1.88)], 0.014, "steel", "LL_Metal", sides=5, caps=False))
            for k in range(int(L_ / 0.62)):
                y = m - L_ / 2 + 0.3 + 0.62 * k
                solid += [K.slab("strap", (0.010, 0.028, 0.16), (s * 0.62, y, FLOOR + 1.72), "charcoal", r=0), ll.tube("loop", [(s * 0.62, y + 0.05 * math.cos(q), FLOOR + 1.68 + 0.05 * math.sin(q)) for q in (i * math.tau / 6 for i in range(6))], 0.009, YELLOW, "LL_Gloss", sides=3, closed=True)]
    solid += [pole(0, y, FLOOR, 3.30, 0.018) for y in DOORS]
    for y in DOORS:
        solid.append(K.decal("mat", K.rrect(-1.46, y - 0.70, 1.46, y + 0.70, 0.04, 1), (0, 0, FLOOR + 0.003), ll.mix(floor, "sun", 0.35), (0, 0, 0)))
    if cab:
        solid += [K.slab("bulkhead", (2.96, 0.06, 2.15), (0, -9.05, FLOOR), lining, "LL_Gloss", r=0), K.slab("bulk_door", (0.70, 0.02, 1.90), (0, -9.01, FLOOR + 0.02), ll.mix("teal", "white", 0.3), "LL_Gloss", r=0.006),
                  K.profile_x("desk", [(-10.70, 1.10), (-10.70, 1.82), (-10.15, 1.86), (-10.02, 1.74), (-10.25, 1.10)], -1.15, 1.15, ll.mix("charcoal", "warm_grey", 0.25), r=0.02), bench(0.52, "charcoal", "charcoal", (0, -9.50, FLOOR + 0.05)), K.decal("dials", K.rrect(-0.42, 0, 0.42, 0.13, 0.02, 1), (0, -10.10, 1.80), "mint", (30, 0, 180), "LL_Emit")]
    # below the floor
    dark = ll.mix("charcoal", "steel", 0.22)
    solid.append(K.slab("belly", (2.7, 22.0, 0.10), (0, 0, 0.90), K.dim(RUBBER, 0.8), r=0))
    for x, y, w, l, h in ((-0.75, -3.6, 1.0, 1.8, 0.50), (0.75, -3.2, 1.0, 2.4, 0.44), (-0.75, -1.0, 1.0, 2.0, 0.42), (0.70, 0.4, 1.1, 1.5, 0.52), (-0.70, 2.4, 1.1, 2.2, 0.48), (0.75, 3.2, 1.0, 1.9, 0.42)):
        solid.append(K.slab("gear", (w, l, h), (x, y, 0.92 - h), dark, r=0.03))

    # doors: two gangs a side, each leaf half a doorway wide
    moving = []
    for s, side in ((1, "left"), (-1, "right")):
        gang = {"a": ([], []), "b": ([], [])}
        for k, y in enumerate(DOORS):
            q = gaps[s, k]
            u0, u1 = min(p[0] for p in q) + 0.012, max(p[0] for p in q) - 0.012
            m = (u0 + u1) / 2
            for a, b in ((u0, m - 0.004), (m + 0.004, u1)):
                p, g = leaf(B, a, b, FLOOR + 0.012, 3.018, K.rrect(a + 0.10, 1.95, b - 0.10, 2.86, 0.10, 2), door_c, lining, d0=0.030, d1=0.066)
                forward = ((a + b) / 2 < m) == (s > 0)          # on the left side s grows towards the back
                gang["a" if forward else "b"][0].extend(p)
                gang["a" if forward else "b"][1].append(g)
        for tag, (p, g) in gang.items():
            n = f"doors_{side}_{tag}"
            moving.append((ll.join(n, p), ll.join("panes", g), (s * 1.55, 0, FLOOR), n))
    return finish_vehicle(name, solid, glass, moving, [K.pivot(bogie(n, y), (0, y, 0), n) for n, y in (("bogie_f", -7.9), ("bogie_r", 7.9))], extras, 0.9, 2.0)


TRAIN = [(28, 0.14, 1.35), (152, 0.18, 1.35), (0, 0.10, 4.2, (0, -11, 2.0)), (62, 0.06, 3.4, (1.6, -5.2, 2.2))]
SLIDE = {"doors_left_a": -0.70, "doors_left_b": 0.70, "doors_right_a": -0.70, "doors_right_b": 0.70}
# the benches between the doors, [x, y, z, yaw] of every place; must match `bays` in train()
BAYS = [(-6.805, -3.795), (-1.505, 1.505), (3.795, 6.805), (9.05, 10.80)]
TRAIN_SEATS = [[s * 1.18, round((a + b) / 2 - L / 2 + L * (i + 0.5) / n, 3), 1.54, -90 * s] for a, b in BAYS for L in [b - a + 0.30] for n in [max(2, round(L / 0.5))] for i in range(n) for s in (1, -1)]


@K.asset("vehicles", "SM_TrainCar_Front", views=TRAIN, size=(1100, 560), ao=False, extra={"rail_z": 0.0, "floor_z": FLOOR, "slide": SLIDE, "spacing_y": 23.0, "driver": [0.0, -9.54, 1.60, 0], "seats": TRAIN_SEATS})
def train_front():
    return train("SM_TrainCar_Front", True)


@K.asset("vehicles", "SM_TrainCar_Mid", views=TRAIN, size=(1100, 560), ao=False, extra={"rail_z": 0.0, "floor_z": FLOOR, "slide": SLIDE, "spacing_y": 23.0, "seats": TRAIN_SEATS + [[x, -y, z, yaw] for x, y, z, yaw in TRAIN_SEATS if y > 9]})
def train_mid():
    return train("SM_TrainCar_Mid", False)


# ---------------------------------------------------------------- the light rail

LRT_DOORS = (-3.0, 3.0)


def lrt(name):
    """A 12 m light-rail car on rubber tyres. Nobody drives it, so there's no cab: passengers get the big front window. The back is flat, where a second car couples up."""
    front, back = -5.88, 5.85
    B = Carriage(front=front, back=back, width=2.76, foot=0.72, wall=2.90, rt=0.44, rf=0.52, rr=0.10, bf=2.9, bb=60, tumble=(1.8, 0.026), lean=(1.35, 0.52, 1.7, 1.9), lean_from=1.7, tuck=0.05, back_lean=0.0, brow=0.10)
    F, END, T, D = B.sf, B.round, 0.06, 0.70
    white, green, door_c = ll.mix("white", "steel", 0.10), "loop_green", ll.mix("teal", "white", 0.12)
    lining, floor = ll.mix("cream", "white", 0.6), ll.mix("steel", "navy", 0.30)
    bends = B.stations(5, 6)
    rows = [1.30, 1.75, 2.30, B.wall] + [B.wall + B.rt * math.pi / 2 * k / 4 for k in (1, 2, 3)]

    def box(side, y0, y1, z0, z1, r=0.12, seg=2):
        f = B.left if side > 0 else B.right
        a, b = sorted((f(y0), f(y1)))
        return K.rrect(a, z0, b, z1, r, seg)
    bays = [(-3.0 + D + 0.36, 3.0 - D - 0.36), (3.0 + D + 0.36, back - 0.50), (-4.72, -3.0 - D - 0.32)]
    windows = [box(s, *q, 1.80, 2.74) for s in (1, -1) for q in bays]
    gaps = {(s, k): box(s, y - D, y + D, FLOOR, 2.88, 0.07) for s in (1, -1) for k, y in enumerate(LRT_DOORS)}
    rear = K.rrect(-0.86, 1.80, 0.86, 2.74, 0.12, 2)
    holes = windows + list(gaps.values()) + [rear, [(u + END, v) for u, v in rear]]
    regions = [([(0, 0.72), (END, 0.72), (END, 0.98), (0, 0.98)], ll.mix("charcoal", "steel", 0.35))]
    regions += [([(0, 1.20), (END, 1.20), (END, 1.46), (0, 1.46)], green), ([(0, 1.46), (END, 1.46), (END, 1.51), (0, 1.51)], YELLOW)]
    regions += [(box(s, a - 0.09, b + 0.09, 1.71, 2.83, 0.15), FRIT) for s in (1, -1) for a, b in bays]
    solid, glass, extras = [], [], []
    shield = densify(K.ccw(K.rrect(F - 1.10, 1.52, F + 1.10, 2.82, (0.30, 0.30, 0.26, 0.26), 4)), bends, rows)
    mask = densify(K.ccw(K.rrect(F - 1.22, 1.42, F + 1.22, 3.20, (0.34, 0.34, 0.34, 0.34), 5)), bends, rows)
    holes.append(shield)
    regions += [(mask, FRIT), (densify(K.rrect(F - 1.30, 0.98, F + 1.30, 1.30, 0.12, 3), bends), green)]
    extras.append(B.sheet("display_front", K.rrect(F - 0.55, 2.90, F + 0.55, 3.08, 0), us=bends, depth=-0.004, color=ll.mix("orange", "sun", 0.5), mat="LL_Screen", uv=True))
    heads, tails = [], []
    for s in (1, -1):
        q = densify(K.rrect(F + s * 0.92 - 0.20, 1.20, F + s * 0.92 + 0.20, 1.31, 0.05, 3), bends)
        solid.append(B.edge("lamp_rim", q, [(0.03, -0.001, 0), (0.02, -0.012, 20), (0, -0.006, 50)], FRIT, "LL_Gloss"))
        heads.append(B.sheet("lamp_head", q, us=bends, depth=-0.006, color=LAMP, mat="LL_Emit"))
        q = densify(K.rrect(F + s * 0.92 - 0.17, 1.09, F + s * 0.92 + 0.17, 1.15, 0.025, 2), bends)
        tails.append(B.sheet("lamp_tail", q, us=bends, depth=-0.005, color=RED, mat="LL_Emit"))
    extras += [ll.join("lamp_head", heads), ll.join("lamp_tail", tails)]
    solid.append(ll.tube("wiper", [B.at(F + 0.1, 1.56, -0.02), B.at(F - 0.40, 2.25, -0.02)], 0.011, FRIT, sides=4))
    solid.append(B.lip("rim", shield, RUBBER, "LL_Gloss", b=0.012, deep=T))
    a, g = glazing(B, shield, bends, frit=0.035)
    solid += a
    glass.append(g)
    along = [B.right(y) for y in (-3, 0, 3)] + [B.left(y) for y in (-3, 0, 3)]
    whole = [(0, B.foot), (END, B.foot), (END, B.top), (0, B.top)]
    solid.append(B.sheet("shell", whole, holes, regions, bends + along, rows, color=white, mat="LL_Gloss"))
    solid.append(B.sheet("lining", [(0, FLOOR - 0.02), (END, FLOOR - 0.02), (END, B.wall + 0.22), (0, B.wall + 0.22)], holes, (), B.stations(2, 2) + along, [1.8, B.wall], depth=T, color=lining, flip=True))
    solid.append(B.edge("sill", [(u, B.foot) for u in sorted(set([0, END] + bends))], [(0.0, 0, 60), (0.0, 0.16, 90)], K.dim(RUBBER, 0.8), hole=False, closed=False))
    for q in windows + [rear]:
        solid.append(B.lip("rim", q, RUBBER, "LL_Gloss", b=0.010, deep=T))
        m = (min(p[0] for p in q) + max(p[0] for p in q)) / 2
        a, g = glazing(B, q, (), [m] if max(p[0] for p in q) - min(p[0] for p in q) > 2.4 else (), 1.80, 2.74, frit=0.03)
        solid += a
        glass.append(g)
    for q in gaps.values():
        solid.append(B.lip("frame", q, ll.mix(RUBBER, "steel", 0.3), "LL_Gloss", b=0.010, deep=0.12))
    solid += coupler(back - 0.02, 1)
    top_, z = roof(B, sorted(set(bends + along)), ll.mix(white, "warm_grey", 0.3), crown=0.05, step=2.0)
    solid.append(top_)
    solid.append(K.stack("cooler", K.rrect(-0.72, -1.6, 0.72, 1.6, 0.15, 3), [(0.0, 0.0), (0.0, 0.08), (0.05, 0.14), (0.12, 0.15)], ll.mix(white, "steel", 0.35), "LL_Gloss", (0, 0, z), angle=60))
    solid += [K.decal("vent", K.rrect(-0.46, -1.2 + k * 0.42, 0.46, -1.0 + k * 0.42, 0.03, 1), (0, 0, z + 0.153), K.dim("steel", 0.5), (0, 0, 0)) for k in range(6)]

    # inside: a long bench down each side between the doors, and standing room at both ends
    flat, lid = [(p[0], p[1]) for p in B.ring(1.2, T + 0.004, 2)], [(p[0], p[1]) for p in B.ring(3.08, 0.26, 2)]
    solid += [K.slice_at(K.plate("floor", flat, FLOOR - 0.06, FLOOR, floor, r=0), "y", (-3, 0, 3)), K.plate("ceiling", lid, 3.08, 3.11, "white", r=0)]
    solid += [K.slab("light", (0.12, 9.0, 0.025), (x, 0.3, 3.058), ll.mix("sun", "white", 0.72), "LL_Emit", r=0) for x in (-0.50, 0.50)]
    L_, n = 4.0, 7
    for s in (1, -1):
        o = K.profile_x("bench", [(-0.26, 0.36), (-0.26, 0.45), (0.10, 0.43), (0.17, 0.92), (0.23, 0.92), (0.23, 0.36)], -L_ / 2, L_ / 2, "teal", "LL_Gloss", r=0)
        K.slice_at(o, "x", [-L_ / 2 + L_ * i / n for i in range(1, n)])
        ll.paint(o, "coral", where=lambda c, _, L=L_, n=n: int((c.x + L / 2) / L * n) in (0, n - 1))
        ll.paint(o, ll.mix("warm_grey", "white", 0.4), where=lambda c, nn: nn.z < -0.5 or (nn.y < -0.9 and c.z < 0.44))
        solid.append(K.place(o, (s * 1.06, 0, FLOOR), (0, 0, -90 * s)))
        for y in (-L_ / 2 - 0.03, L_ / 2 + 0.03):
            solid += [K.slab("screen", (0.48, 0.03, 0.80), (s * 1.05, y, FLOOR + 0.50), ll.mix("mint", "white", 0.4), "LL_Gloss", r=0), pole(s * 0.80, y, FLOOR, 3.08)]
        solid.append(ll.tube("rail", [(s * 0.54, -4.6, FLOOR + 1.80), (s * 0.54, 4.9, FLOOR + 1.80)], 0.014, "steel", "LL_Metal", sides=5, caps=False))
        for k in range(12):
            y = -4.2 + 0.76 * k
            solid += [K.slab("strap", (0.010, 0.028, 0.14), (s * 0.54, y, FLOOR + 1.66), "charcoal", r=0), ll.tube("loop", [(s * 0.54, y + 0.05 * math.cos(q), FLOOR + 1.62 + 0.05 * math.sin(q)) for q in (i * math.tau / 6 for i in range(6))], 0.009, YELLOW, "LL_Gloss", sides=3, closed=True)]
        solid.append(ll.tube("grab", [B.at(F + s * 0.05, 1.42, 0.10), B.at(F + s * 0.55, 1.42, 0.10), B.at(F + s * 1.05, 1.42, 0.10)], 0.016, YELLOW, "LL_Gloss", sides=6, caps=False))
    solid += [pole(0, y, FLOOR, 3.08, 0.018) for y in LRT_DOORS]
    solid += [K.decal("mat", K.rrect(-1.28, y - 0.66, 1.28, y + 0.66, 0.04, 1), (0, 0, FLOOR + 0.003), ll.mix(floor, "sun", 0.35), (0, 0, 0)) for y in LRT_DOORS]
    dark = ll.mix("charcoal", "steel", 0.22)
    solid.append(K.slab("belly", (2.3, 11.2, 0.10), (0, 0, 0.88), K.dim(RUBBER, 0.8), r=0))
    solid += [K.slab("gear", (w, l, h), (x, y, 0.90 - h), dark, r=0.03) for x, y, w, l, h in ((-0.55, -0.8, 0.9, 1.6, 0.40), (0.60, -0.4, 0.9, 1.9, 0.36), (-0.55, 1.1, 0.9, 1.4, 0.42), (0.60, 1.6, 0.9, 1.2, 0.38))]

    moving = []
    for s, side in ((1, "left"), (-1, "right")):
        gang = {"a": ([], []), "b": ([], [])}
        for k, y in enumerate(LRT_DOORS):
            q = gaps[s, k]
            u0, u1 = min(p[0] for p in q) + 0.012, max(p[0] for p in q) - 0.012
            m = (u0 + u1) / 2
            for a, b in ((u0, m - 0.004), (m + 0.004, u1)):
                p, g = leaf(B, a, b, FLOOR + 0.012, 2.868, K.rrect(a + 0.09, 1.60, b - 0.09, 2.72, 0.10, 2), door_c, lining, d0=0.028, d1=0.058)
                forward = ((a + b) / 2 < m) == (s > 0)
                gang["a" if forward else "b"][0].extend(p)
                gang["a" if forward else "b"][1].append(g)
        for tag, (p, g) in gang.items():
            nm = f"doors_{side}_{tag}"
            moving.append((ll.join(nm, p), ll.join("panes", g), (s * 1.34, 0, FLOOR), nm))
    trucks = []
    for nm, y in (("bogie_f", -3.6), ("bogie_r", 3.6)):
        p = [disc_wheel("tyre", 0.44, 0.30, s * 0.95, a, s, ll.mix("steel", "white", 0.2)) for s in (1, -1) for a in (-0.62, 0.62)]
        p += [K.slab("frame", (1.5, 2.1, 0.16), (0, 0, 0.44), dark, r=0.02), K.slab("guide", (0.30, 1.8, 0.10), (0, 0, 0.20), "steel", "LL_Metal", r=0.02)]
        o = ll.join(nm, p)
        K.place(o, (0, y, 0))
        trucks.append(K.pivot(o, (0, y, 0), nm))
    return finish_vehicle(name, solid, glass, moving, trucks, extras, 0.8, 1.9)


@K.asset("vehicles", "SM_LrtCar", views=[(28, 0.14, 1.25), (152, 0.18, 1.25), (0, 0.10, 3.0, (0, -5.6, 1.9)), (62, 0.06, 2.4, (1.4, -3.0, 2.0))], size=(1100, 620), ao=False, extra={"rail_z": 0.0, "floor_z": FLOOR, "slide": SLIDE, "spacing_y": 12.6})
def lrt_car():
    return lrt("SM_LrtCar")
