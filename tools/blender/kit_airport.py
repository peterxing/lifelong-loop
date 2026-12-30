"""Changi Airport's own things: jet bridges, the vehicles round a parked plane, lights, luggage and the arrivals hall.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_airport.py -- [names] [--look]

With no names it builds everything into Art/airport. The hall is in kit_airport_hall.py, which also writes
web/src/arrivals.json. Fronts face -Y, towards the plane: the bridge's canopy, the belt's high end, the top of the stairs.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kit_art as A
import kit_cars as C
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from kit_cars import FRIT, GLASS, LAMP, RED, RUBBER, grow
from kit_fleet import roof
from kit_loopbus import stud
from mathutils import Vector

GREEN, CREAM, YELLOW, AMBER = "loop_green", "loop_cream", "loop_yellow", ll.mix("orange", "sun", 0.25)
DARK, STEEL, GRIP, WARM = ll.mix("charcoal", "asphalt", 0.35), ll.mix("steel", "white", 0.30), ll.mix("charcoal", "steel", 0.45), ll.mix("sun", "white", 0.55)
SIZE = (1000, 680)
CAR = [(32, 0.30, 1.2), (212, 0.42, 1.2)]
FLOOR = 4.3                                           # how high the jet bridges are: level with a plane's door


# ---------------------------------------------------------------- bodies

def ring(B, z0, z1):
    """A stripe right round a body."""
    return [(0, z0), (B.round, z0), (B.round, z1), (0, z1)]


def side(B, sgn, y0, y1, z0, z1, r=0.08, seg=2):
    """A rounded panel on one flank: sgn is 1 for the left (+X) and -1 for the right."""
    f = B.left if sgn > 0 else B.right
    a, b = sorted((f(y0), f(y1)))
    return K.rrect(a, z0, b, z1, r, seg)


def nose(B, half, z0, z1, r=0.10, at=0.0, seg=3):
    return K.rrect(B.sf + at - half, z0, B.sf + at + half, z1, r, seg)


def tail(B, half, z0, z1, r=0.08):
    """A panel across the back, where the drawing starts and ends: it's given twice, once at each end."""
    q = K.rrect(-half, z0, half, z1, r, 2)
    return [q, [(u + B.round, v) for u, v in q]]


def panes(*loops):
    """Dark glass with a printed border."""
    return [q for w in loops for q in ((grow(w, 0.035), FRIT, "LL_Gloss"), (K.ccw(w), GLASS, "LL_Glass"))]


def pod(B, regions=(), arches=(), rows=(), color=CREAM, corner=3, bow=2, crown=0.02, step=1.0):
    """A soft body from one wrapped sheet, closed by a domed top. arches are wheel openings: (y, axle height, radius).

    Returns its parts and the height of the top.
    """
    bends, cuts, lips, wells = B.stations(corner, bow), [], [], []
    for y, z, r in arches:
        for s in (B.left(y), B.right(y)):
            for q, out in ((r, cuts), (r + 0.05, lips)):
                a0 = math.asin((z - B.foot) / q)
                arc = [(s - q * math.cos(a), z + q * math.sin(a)) for a in (-a0 + (math.pi + 2 * a0) * i / 10 for i in range(11))]
                out.append([(arc[0][0], B.foot - 0.05), *arc, (arc[-1][0], B.foot - 0.05)])
            wells.append(B.edge("well", cuts[-1][-2:0:-1], [(0, 0, 90), (0, 0.27, 90)], DARK, closed=False))
    whole = [(0, B.foot), (B.round, B.foot), (B.round, B.top), (0, B.top)]
    rows = [*rows, B.wall, B.wall + B.rt * 0.55, B.wall + B.rt * 1.1]
    p = [B.sheet("shell", whole, cuts, [*regions, *((q, DARK, "LL_Paint") for q in lips)], bends, rows, color=color, mat="LL_Gloss")] + wells
    top, z = roof(B, sorted(set(bends)), color, crown, step)
    top.name = "shell_top"
    p.append(top)
    if arches:                                        # a dark block inside, so daylight doesn't show through the wheel openings
        y0, y1, z0, z1 = B.cyf - 0.15, B.cyb + 0.08, B.foot + 0.03, min(B.wall - 0.02, max(z + r for _, z, r in arches) + 0.05)
        p.append(K.slab("core", (2 * B.hw - 0.48, y1 - y0, z1 - z0), (0, (y0 + y1) / 2, z0), DARK, r=0))
    return p, z + crown


def done(name, parts, z1=1.6, low=0.86, high=1.03, reach=0.55, floor=0.30, soft=(0.15, 0.95), centre=False):
    """Join, grade and shade. Painted shells get a smooth shade of their own: a baked one would look blotchy."""
    flat = []
    for o in parts:
        flat += o if isinstance(o, (list, tuple)) else [o]
    for o in flat:
        if o.name.startswith("shell"):
            C.shell(o, *soft)
    o = ll.join(name, flat)
    if centre:
        q = [Vector(c) for c in o.bound_box]
        K.place(o, [-(min(p[i] for p in q) + max(p[i] for p in q)) / 2 for i in (0, 1)] + [0])
    return C.bake(K.grade(o, low, high, 0, z1, sky=0.03), distance=reach, samples=40, floor=floor)


# ---------------------------------------------------------------- fittings

def beam(a, b, w, h, color=STEEL, mat="LL_Paint", up=(0, 0, 1)):
    """A square bar from a to b: w wide and h deep, twelve triangles."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = d.cross(Vector(up)).normalized() * w / 2
    u = s.cross(d).normalized() * h / 2
    vs = [p + q for p in (a, b) for q in (-s - u, s - u, s + u, -s + u)]
    return ll.mesh("beam", vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], color, mat)


def wheel(r, w, x, y, rim=CREAM, sides=12, hub=GREEN):
    """A wheel that stays put, its painted face outwards."""
    R = r * 0.62
    prof = [(0, 0), (r * 0.86, 0), (r, w * 0.16), (r, w * 0.84), (r * 0.90, w), (R, w * 0.97), (R * 0.88, w * 0.80), (R * 0.40, w * 0.88), (0, w * 0.92)]
    o = K.lathe("wheel", prof, color=RUBBER, sides=sides, angle=45, colors=[RUBBER, RUBBER, K.dim(RUBBER, 0.85), RUBBER, RUBBER, K.dim(rim, 0.72), rim, hub])
    o.data.materials.append(ll.material("LL_Gloss"))
    for p in o.data.polygons:
        if math.hypot(p.center.x, p.center.y) < R * 0.98 and p.center.z > w * 0.4:
            p.material_index = 1
    K.place(o, (-w / 2, 0, 0), (0, 90, 0))
    if x < 0:
        K.place(o, (0, 0, 0), (0, 0, 180))
    return K.place(o, (x, y, r))


def wheels(r, w, x, ys, **kw):
    return [wheel(r, w, s * x, y, **kw) for y in ys for s in (1, -1)]


def beacon(at, r=0.075, sides=8):
    """The amber light on everything that moves near a plane."""
    x, y, z = at
    return [K.lathe("foot", [(r * 1.3, 0), (r * 1.3, 0.02), (r * 0.9, 0.035)], at, DARK, "LL_Gloss", sides=sides), K.lathe("beacon", [(r, 0), (r, r), (r * 0.70, r * 1.75), (0, r * 2.0)], (x, y, z + 0.03), AMBER, "LL_Emit", sides=sides)]


def eyes(B, u, v, r=0.10, rim=STEEL):
    """A pair of round headlamps, sitting square on the nose."""
    p = []
    for s in (1, -1):
        p += [stud(B, B.sf + s * u, v, [(r * 1.28, -0.01), (r * 1.28, 0.014), (r, 0.018)], rim, "LL_Gloss", 10), stud(B, B.sf + s * u, v, [(r, 0.016), (r * 0.62, 0.032), (0, 0.037)], LAMP, "LL_Emit", 10)]
    return p


def reds(B, u, z0, z1, half=0.12):
    """Tail lamps, printed on the back."""
    return [(K.rrect(a - half, z0, a + half, z1, 0.03, 1), RED, "LL_Emit") for a in (u, B.round - u)]


def mirrors(x, y, z, reach=0.20, color=GREEN):
    p = []
    for s in (1, -1):
        p += [ll.tube("arm", [(s * x, y, z + 0.28), (s * (x + reach), y - 0.10, z + 0.34)], 0.016, DARK, "LL_Gloss", sides=3, caps=False), K.slab("mirror", (0.17, 0.08, 0.32), (s * (x + reach), y - 0.10, z), color, "LL_Gloss", r=0, taper=(0.86, 0.8)),
              K.decal("mirror_glass", K.rrect(-0.062, 0.04, 0.062, 0.28, 0), (s * (x + reach), y - 0.058, z), ll.mix("sky", "white", 0.35), (90, 0, 180), "LL_Metal")]
    return p


def hazard(w, h, at, turn=0, n=5):
    """A yellow and dark warning board, facing -Y before it's turned."""
    step, p = w / n, [K.decal("hazard", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0), (0, 0, 0), YELLOW)]
    for i in range(n):
        x = -w / 2 + step * i
        p.append(K.decal("hazard", [(x, -h / 2), (x + step * 0.5, -h / 2), (x + step, h / 2), (x + step * 0.5, h / 2)], (0, -0.002, 0), FRIT))
    return K.place(ll.join("hazard", p), at, (0, 0, turn))


def handrail(points, r=0.022, bend=0.12, color=YELLOW, seg=2):
    return K.pipe("handrail", points, r, color, "LL_Gloss", 5, bend=bend, seg=seg, caps=False)


def bag(size, at, color, turn=0.0, band="loop_cream", soft=False):
    """A simple suitcase for piles and belts: about 60 triangles."""
    w, d, h = size
    p = [K.slab("bag", size, (0, 0, 0), color, "LL_Cloth" if soft else "LL_Gloss", r=min(size) * 0.17), K.slab("grip", (w * 0.36, 0.03, 0.035), (0, 0, h), DARK, r=0)]
    for s in (1, -1):
        q = K.decal("band", K.rrect(-w / 2 + 0.05, h * 0.44, w / 2 - 0.05, h * 0.54, 0), (0, -d / 2 - 0.002, 0), band)
        p.append(q if s > 0 else K.place(q, (0, 0, 0), (0, 0, 180)))
    return K.place(ll.join("bag", p), at, (0, 0, turn))


BAGS = ("coral", "sea", "loop_yellow", "plum", "terracotta", "teal", ll.mix("navy", "sea", 0.3), "lilac", "sage", "orange", "magenta", "bark")


# ---------------------------------------------------------------- jet bridges

# the wall that all three pieces share, from the floor up: (how far it stands out, height, colour, material of the strip above)
WALL = [(-0.035, 4.18, GREEN, "LL_Paint"), (-0.035, 4.36, GREEN, "LL_Paint"), (0.0, 4.40, GREEN, "LL_Paint"), (0.0, 4.48, GREEN, "LL_Paint"), (-0.035, 4.52, GREEN, "LL_Paint"), (-0.035, 4.64, GREEN, "LL_Paint"), (0.0, 4.68, GREEN, "LL_Paint"), (0.0, 4.76, GREEN, "LL_Paint"),
        (-0.035, 4.80, GREEN, "LL_Paint"), (-0.035, 4.92, YELLOW, "LL_Paint"), (-0.035, 5.01, CREAM, "LL_Paint"), (-0.035, 5.08, FRIT, "LL_Paint"), (-0.085, 5.12, GLASS, "LL_Glass"), (-0.085, 6.06, FRIT, "LL_Paint"), (-0.035, 6.10, CREAM, "LL_Paint"), (-0.035, 6.28, CREAM, "LL_Paint"),
        (0.0, 6.32, CREAM, "LL_Paint"), (0.0, 6.40, CREAM, "LL_Paint"), (-0.035, 6.44, CREAM, "LL_Paint")]
LINER = ll.mix(CREAM, "white", 0.4)


def tube_of(name, half, y0, y1, inside=False):
    """Pull half a section, mirrored, along Y. half = [(x, z, colour, material), ...] from the bottom middle to the top middle."""
    both = list(half) + [(-x, z, *half[i][2:]) for i, (x, z, *_) in reversed(list(enumerate(half))[1:-1])]
    n = len(half) - 1
    tone = [half[i][2:4] for i in range(n)] + [half[i][2:4] for i in range(n - 1, -1, -1)]
    parts = []
    for mat in dict.fromkeys(t[1] for t in tone):
        vs, fs, cs = [], [], []
        for i, (c, m) in enumerate(tone):
            if m == mat:
                (x0, z0), (x1, z1), k = both[i][:2], both[(i + 1) % len(both)][:2], len(vs)
                vs += [(x0, y0, z0), (x0, y1, z0), (x1, y1, z1), (x1, y0, z1)]
                fs.append((k + 3, k + 2, k + 1, k) if inside else (k, k + 1, k + 2, k + 3))
                cs.append(c)
        o = ll.mesh(name, vs, fs, "white", mat)
        at = o.data.color_attributes["Color"]
        for p, c in zip(o.data.polygons, cs):
            for li in p.loop_indices:
                at.data[li].color = (*ll.rgb(c), 1)
        parts.append(o)
    return parts, [(x, z) for x, z, *_ in both]


def even(o):
    """The same shade all along, so pieces that overlap or stretch never show a join."""
    c = K.rgba(o)
    _, inv = np.unique(np.round(np.concatenate([K.corner_points(o)[:, [0, 2]], K.corner_normals(o)], axis=1), 2), axis=0, return_inverse=True)
    inv = inv.ravel()
    c[:, 3] = (np.bincount(inv, c[:, 3]) / np.bincount(inv))[inv]
    K.set_rgba(o, c)
    return o


@K.asset("airport", "SM_JetBridge_Tunnel", views=[(38, 0, 1.15, (0, 0, 4.9), 1.9), (205, 0.30, 1.15, (0, 0, 5.4))], size=SIZE, ao=False)
def bridge_tunnel():
    """10 m of walkway, the same all along: the game stretches it, and slides one length into the next."""
    half = [(0, 4.10, DARK, "LL_Paint"), (0.80, 4.10, STEEL, "LL_Paint"), (0.82, 4.04, STEEL, "LL_Paint"), (1.02, 4.04, STEEL, "LL_Paint"), (1.04, 4.10, DARK, "LL_Paint"), (1.36, 4.10, GREEN, "LL_Paint")] + [(1.45 + d, z, c, m) for d, z, c, m in WALL]
    half += [(1.415, 6.62, CREAM, "LL_Paint"), (1.38, 6.76, CREAM, "LL_Paint"), (1.27, 6.87, CREAM, "LL_Paint"), (1.08, 6.93, CREAM, "LL_Paint"), (0.62, 6.965, CREAM, "LL_Paint"), (0.60, 6.99, CREAM, "LL_Paint"), (0.44, 6.995, CREAM, "LL_Paint"), (0.42, 6.975, CREAM, "LL_Paint"), (0, 6.98, CREAM, "LL_Paint")]
    room = [(0, FLOOR, ll.mix(GREEN, "sage", 0.5), "LL_Paint"), (1.28, FLOOR, LINER, "LL_Paint"), (1.28, 5.08, GLASS, "LL_Glass"), (1.28, 6.08, LINER, "LL_Paint"), (1.28, 6.50, LINER, "LL_Paint"), (1.10, 6.68, "white", "LL_Paint"), (0.12, 6.72, WARM, "LL_Emit"), (0, 6.72, WARM, "LL_Emit")]
    p, outer = tube_of("shell", half, -5, 5)
    q, inner = tube_of("room", room, -5, 5, inside=True)
    for o in p + q:
        K.crisp(o, 50)
    ends = [K.decal("end", outer, (0, -5, 0), DARK, holes=[inner]), K.decal("end", [(-x, z) for x, z in outer], (0, 5, 0), DARK, (90, 0, 180), holes=[[(-x, z) for x, z in inner]])]
    for o in ends:
        o.data.attributes.remove(o.data.attributes["clean"])
    o = K.grade(ll.join("SM_JetBridge_Tunnel", p + q + ends), 0.90, 1.03, 4.0, 5.6, sky=0.03)
    return even(C.bake(C.shell(o, 3.9, 4.9), distance=0.6, samples=40, floor=0.45)) if C.DRAFT else even(K.ao(o, distance=0.6, samples=48, floor=0.45))


def underlight(x, y, z, r=0.16):
    """A round lamp set into a ceiling, facing down."""
    return K.decal("lamp", K.circle(r, 10), (x, y, z), WARM, (180, 0, 0), "LL_Emit")


@K.asset("airport", "SM_JetBridge_Hub", views=[(30, 0, 1.15, (0, 0, 3.6), 1.9), (205, 0.35, 1.15)], size=SIZE, ao=False)
def bridge_hub():
    """The round end that joins a terminal: a drum of windows on one stout column."""
    n, r = 30, 2.5
    prof = [(0, 4.02, DARK), (1.95, 4.02, DARK), (2.34, 4.06, DARK), (2.45, 4.12, GREEN)] + [(r + d, z, c) for d, z, c, _ in WALL] + [(2.465, 6.60, CREAM), (2.60, 6.63, CREAM), (2.67, 6.71, CREAM), (2.62, 6.81, CREAM), (2.38, 6.90, LINER), (1.30, 7.06, LINER), (0, 7.12, LINER)]
    drum = K.lathe("shell", [q[:2] for q in prof], color=CREAM, sides=n, angle=35, colors=[q[2] for q in prof])
    drum.data.materials.append(ll.material("LL_Glass"))
    for f in drum.data.polygons:
        if 5.13 < f.center.z < 6.05:
            f.material_index = 1
    p = [drum]
    for k in range(15):                               # one slim post on every other corner of the glass
        a = math.tau * k / 15
        p.append(K.slab("mullion", (0.07, 0.06, 0.96), (2.425 * math.cos(a), 2.425 * math.sin(a), 5.11), CREAM, r=0, rot=(0, 0, math.degrees(a) + 90)))
    for k in range(8):
        a = math.tau * (k + 0.5) / 8
        p.append(beam((1.2 * math.cos(a), 1.2 * math.sin(a), 3.96), (2.28 * math.cos(a), 2.28 * math.sin(a), 3.99), 0.09, 0.09, STEEL))
        if k % 2:
            p.append(underlight(1.75 * math.cos(a + 0.39), 1.75 * math.sin(a + 0.39), 4.012))
    band = [YELLOW, FRIT] * 2
    p.append(K.lathe("column", [(1.02, 0), (1.02, 0.09), (0.96, 0.14), (0.66, 0.15), (0.60, 0.20), (0.60, 0.42), (0.60, 0.64), (0.60, 0.86), (0.60, 1.08), (0.60, 3.10), (0.72, 3.45), (1.05, 3.76), (1.52, 3.90), (1.55, 4.0)], color=CREAM, sides=20, angle=35, colors=[STEEL, STEEL, STEEL, STEEL] + band + [CREAM, CREAM, CREAM, CREAM, DARK]))
    p += [K.slab("cabinet", (0.52, 0.34, 1.05), (0.95, 0.55, 0.09), GREEN, "LL_Gloss", r=0.03, rot=(0, 0, 60)), ll.tube("conduit", [(0.86, 0.50, 1.10), (0.66, 0.40, 1.5), (0.66, 0.40, 3.2), (1.2, 0.7, 3.86)], 0.035, STEEL, sides=5, caps=False)]
    p += [K.slab("unit", (1.25, 0.85, 0.36), (0.55, 0.35, 7.03), ll.mix(CREAM, "steel", 0.25), r=0.05, rot=(0, 0, 25)), K.place(K.decal("vent", K.rrect(-0.42, -0.26, 0.42, 0.26, 0.05, 1), (0, 0, 0.362), DARK, (0, 0, 0)), (0.55, 0.35, 7.03), (0, 0, 25))] + beacon((-1.0, -0.5, 7.08), 0.09)
    return done("SM_JetBridge_Hub", p, 7.0, 0.90, 1.03, reach=0.7, floor=0.35, soft=(3.6, 4.9))


def steps(n, y0, z0, y1, z1, w, x=0.0, tone=GRIP):
    """Open treads from (y0, z0) up to (y1, z1), each with a yellow edge: 14 triangles a step."""
    p = []
    for i in range(1, n):
        y, z, go = y0 + (y1 - y0) * i / n, z0 + (z1 - z0) * i / n, (y1 - y0) / n
        p += [K.slab("tread", (w, abs(go) * 1.15, 0.05), (x, y, z - 0.05), tone, r=0), K.decal("edge", K.rrect(-w / 2, 0, w / 2, 0.045, 0), (x, y - go * 0.58 - math.copysign(0.002, go), z - 0.047), YELLOW, (90, 0, 0) if go > 0 else (90, 0, 180))]
    return p


@K.asset("airport", "SM_JetBridge_Cab", views=[(35, 0, 1.15, (0.6, 0.3, 3.3), 1.9), (150, 0.30, 1.15, (0.6, 0.3, 3.4)), (12, 0, 2.6, (0, -2, 5.3), 5.0)], size=SIZE, ao=False)
def bridge_cab():
    """The end that meets the plane: a folding canopy, a leg on wheels that lifts it all, and a stair to the ground."""
    B = S.Coach(front=-1.55, back=1.75, width=3.6, foot=4.08, wall=6.84, rt=0.24, rf=0.60, rr=0.95, bf=14, bb=3.4, tumble=(9, 0), lean=(9, 0, 1, 1), tuck=0.05, back_lean=0)
    mouth = nose(B, 1.14, FLOOR, 6.60, 0.16)
    glass = [side(B, s, -0.92, 0.0, 5.12, 6.06, 0.10) for s in (1, -1)] + [side(B, -1, 0.14, 1.05, 5.12, 6.06, 0.10)]
    door = side(B, 1, 0.10, 0.90, FLOOR, 6.36, 0.05)
    regions = [(ring(B, 0, 4.92), GREEN), (ring(B, 4.92, 5.01), YELLOW), (grow(mouth, 0.13), DARK)] + panes(*glass) + [(grow(door, 0.05), DARK, "LL_Paint"), (door, ll.mix(GREEN, "white", 0.12)), *panes(side(B, 1, 0.30, 0.70, 5.35, 6.05, 0.06))]
    bends = B.stations(3, 2)
    shell = B.sheet("shell", [(0, B.foot), (B.round, B.foot), (B.round, B.top), (0, B.top)], [mouth], regions, bends, [4.3, B.wall, B.wall + 0.13, B.wall + 0.26], color=CREAM, mat="LL_Paint")
    top, z = roof(B, sorted(set(bends)), CREAM, 0.05, 1.0)
    top.name = "shell_top"
    p = [shell, top, K.plate("under", B.ring(4.08, 0.02, 3), 4.02, 4.10, DARK, r=0)]
    # inside: a warm little room, seen through the canopy when no plane is there
    x, y0, y1, h = 1.40, -1.50, 1.45, 6.62
    v = [(-x, y0, FLOOR), (x, y0, FLOOR), (x, y1, FLOOR), (-x, y1, FLOOR), (-x, y0, h), (x, y0, h), (x, y1, h), (-x, y1, h)]
    p += [ll.mesh("room", v, [(0, 3, 7, 4), (1, 5, 6, 2), (3, 2, 6, 7), (4, 7, 6, 5)], LINER), ll.mesh("room", v, [(0, 1, 2, 3)], ll.mix(GREEN, "sage", 0.5)), K.slab("light", (0.24, 2.2, 0.03), (0, 0, h - 0.035), WARM, "LL_Emit", r=0), K.decal("way", K.rrect(-0.95, FLOOR, 0.95, 6.35, 0.10, 2), (0, y1 - 0.004, 0), ll.mix("sage", "cream", 0.4))]
    p += [K.slab("console", (0.60, 0.42, 1.02), (-1.08, -0.95, FLOOR), DARK, r=0.03), K.decal("dials", K.rrect(-0.2, -0.1, 0.2, 0.1, 0.02, 1), (-1.08, -0.95, FLOOR + 1.024), "mint", (0, 0, 180), "LL_Emit")]
    # the canopy folds like an accordion and ends in a soft yellow lip
    def arch(d, y):
        q = K.round_poly([(1.20 + d, 4.28, 0), (1.20 + d, 6.66 + d, 0.42), (-1.20 - d, 6.66 + d, 0.42), (-1.20 - d, 4.28, 0)], 0.42, 3)
        return [(a, y, b) for a, b in q]
    rings = [arch(0.05 + 0.11 * (k % 2), -1.50 - 0.125 * k) for k in range(9)]
    cloth = ll.mix("charcoal", "teal", 0.22)
    p += [K.double(K.loft("canopy", rings, cloth, "LL_Cloth", closed=False, angle=25)), ll.tube("lip", arch(0.09, -2.54), 0.10, YELLOW, "LL_Cloth", sides=6)]
    p += [K.slab("sill", (2.34, 1.02, 0.14), (0, -2.02, FLOOR - 0.14), STEEL, r=0.02), ll.tube("bumper", [(-1.18, -2.56, FLOOR - 0.08), (1.18, -2.56, FLOOR - 0.08)], 0.085, RUBBER, sides=6), hazard(2.3, 0.13, (0, -2.535, FLOOR - 0.22), n=9)]
    # the lifting leg
    p += [beam((-1.62, 0.25, 3.92), (1.62, 0.25, 3.92), 0.36, 0.22, STEEL), beam((-1.42, 0.25, 0.60), (1.42, 0.25, 0.60), 0.42, 0.30, GREEN, "LL_Gloss"), hazard(1.5, 0.22, (0, 0.036, 0.60), n=7), hazard(1.5, 0.22, (0, 0.464, 0.60), 180, n=7)]
    for s in (1, -1):
        p += [K.slab("sleeve", (0.36, 0.36, 1.95), (s * 1.22, 0.25, 1.96), CREAM, "LL_Gloss", r=0.04), K.slab("ram", (0.24, 0.24, 1.4), (s * 1.22, 0.25, 0.70), STEEL, "LL_Metal", r=0.02), K.slab("collar", (0.42, 0.42, 0.10), (s * 1.22, 0.25, 1.92), YELLOW, "LL_Gloss", r=0.02)]
        p += [ll.tube("jack", [(s * 0.86, 0.25, 0.72), (s * 0.86, 0.25, 3.82)], 0.055, STEEL, "LL_Metal", sides=6, caps=False), ll.tube("axle", [(s * 0.80, 0.25, 0.42), (s * 1.70, 0.25, 0.42)], 0.07, DARK, sides=6, caps=False)]
        p += [wheel(0.42, 0.26, s * (1.22 + 0.36), 0.25, sides=10), K.place(wheel(0.42, 0.26, -s * 0.36, 0.25, sides=10), (s * 1.22, 0, 0))]
    p += beacon((0.0, 0.25, 0.75), 0.09) + beacon((1.0, -0.9, z + 0.02), 0.10) + [underlight(s * 0.7, -0.7, 4.012) for s in (1, -1)]
    # the stair to the apron
    sx, w = 2.24, 0.78
    p += [K.slab("landing", (0.92, 1.0, 0.07), (sx - 0.02, 0.48, FLOOR - 0.07), GRIP, r=0), beam((1.70, 0.50, FLOOR - 0.12), (2.68, 0.50, FLOOR - 0.12), 0.10, 0.10, STEEL), beam((1.72, 0.50, 4.02), (2.62, 0.50, FLOOR - 0.10), 0.07, 0.07, STEEL)]
    n, a0, a1 = 18, 4.25, 0.98
    p += steps(n, a0, 0.0, a1, FLOOR, w, sx)
    for s in (1, -1):
        e = sx + s * (w / 2 + 0.02)
        p += [beam((e, a0 + 0.02, 0.09), (e, a1 - 0.02, FLOOR - 0.10), 0.05, 0.20, GREEN, "LL_Gloss"), handrail([(e, a0 - 0.02, 0.15), (e, a0 - 0.05, 1.02), (e, a1, FLOOR + 1.0), (e, 0.0, FLOOR + 1.0)] + ([(e, 0.0, FLOOR - 0.03)] if s > 0 else []), 0.024)]
        p += [ll.tube("post", [(e, a0 + (a1 - a0) * t, FLOOR * t), (e, a0 + (a1 - a0) * t, FLOOR * t + 1.0)], 0.016, YELLOW, "LL_Gloss", sides=4, caps=False) for t in (0.33, 0.66, 1.0)]
    p.append(handrail([(sx - 0.41, 0.0, FLOOR + 1.0), (sx + 0.41, 0.0, FLOOR + 1.0)], 0.024))
    return done("SM_JetBridge_Cab", p, 7.0, 0.90, 1.03, reach=0.6, floor=0.32, soft=(3.6, 4.9))


# ---------------------------------------------------------------- vehicles round a parked plane

def cab(y0, length=1.75, width=2.30, foot=0.50, wall=2.00, axle=0.98, r=0.46):
    """A rounded lorry cab, green below the stripe and cream above. Returns its parts and the height of its roof."""
    B = S.Coach(front=y0, back=y0 + length, width=width, foot=foot, wall=wall, rt=0.22, rf=0.36, rr=0.18, bf=3.6, bb=40, tumble=(1.1, 0.035), lean=(1.15, 0.36, 1.2, 0.95), lean_from=1.0, tuck=0.05, back_lean=0, brow=0.04)
    y1, up = y0 + length, wall - 0.10
    glass = [nose(B, 0.95, 1.27, up, 0.13)] + [side(B, s, y0 + 0.50, y1 - 0.30, 1.27, up - 0.02, 0.10) for s in (1, -1)]
    regions = [(ring(B, 0, foot + 0.12), DARK, "LL_Paint"), (ring(B, foot + 0.12, 1.06), GREEN), (ring(B, 1.06, 1.13), YELLOW), (nose(B, 0.50, 0.76, 0.90, 0.05, seg=1), FRIT)] + panes(*glass)
    regions += [(side(B, s, y1 - 0.24, y1 - 0.23, foot + 0.12, up, 0), K.dim(GREEN, 0.5)) for s in (1, -1)] + [(side(B, s, y1 - 0.46, y1 - 0.32, 1.145, 1.175, 0.01, 1), FRIT) for s in (1, -1)]
    p, z = pod(B, regions, [(y0 + axle, r, r + 0.10)], [1.55])
    p += eyes(B, 0.80, 0.83, 0.105) + mirrors(width / 2 - 0.03, y0 + 0.42, 1.34) + beacon((0, y0 + 0.95, z - 0.01), 0.09)
    p += [K.slab("bumper", (width - 0.16, 0.16, 0.20), (0, y0 + 0.01, foot - 0.06), DARK, r=0.05), ll.tube("wiper", [B.at(B.sf + 0.35, 1.29, -0.02), B.at(B.sf - 0.12, 1.66, -0.02)], 0.011, FRIT, sides=3)]
    return p, z


def frame(y0, y1, z=0.78, r=0.46, axles=(), width=2.2, w=0.44):
    """The chassis behind a cab: two long beams, cross-members, wheels and a bumper."""
    p = [beam((s * 0.45, y0, z), (s * 0.45, y1, z), 0.12, 0.20, DARK) for s in (1, -1)] + [beam((-0.95, y, z), (0.95, y, z), 0.10, 0.12, DARK) for y in (y0 + 0.3, (y0 + y1) / 2, y1 - 0.2)]
    p += wheels(r, w, width / 2 - w / 2 - 0.02, axles)
    p += [K.slab("bumper", (width - 0.1, 0.12, 0.16), (0, y1, z - 0.26), DARK, r=0), hazard(0.75, 0.13, (-0.62, y1 + 0.063, z - 0.18), 180), hazard(0.75, 0.13, (0.62, y1 + 0.063, z - 0.18), 180)]
    p += [K.slab("lamp", (0.20, 0.03, 0.09), (s * (width / 2 - 0.20), y1 + 0.05, z - 0.05), RED, "LL_Emit", r=0) for s in (1, -1)]
    return p


@K.asset("airport", "SM_Tug", views=CAR, size=SIZE, ao=False)
def tug():
    """A low, wide pushback tractor, rounded like a bar of soap."""
    B = S.Coach(front=-2.72, back=2.72, width=2.70, foot=0.30, wall=0.98, rt=0.17, rf=0.46, rr=0.40, bf=4.5, bb=7.0, tumble=(0.6, 0.05), lean=(0.3, 0.16, 1.4, 0.8), lean_from=0.9, tuck=0.05, back_lean=0.03)
    regions = [(ring(B, 0, 0.42), DARK, "LL_Paint"), (ring(B, 0.42, 0.80), GREEN), (ring(B, 0.80, 0.87), YELLOW), (nose(B, 0.48, 0.60, 0.74, 0.05, seg=1), FRIT)] + [(side(B, s, -0.52, 0.40, 0.44, 0.72, 0.05, 1), DARK, "LL_Paint") for s in (1, -1)] + reds(B, 0.98, 0.60, 0.74)
    p, z = pod(B, regions, [(-1.62, 0.46, 0.55), (1.62, 0.46, 0.55)], [0.6])
    T = S.Coach(front=-1.95, back=0.10, width=2.06, foot=1.08, wall=1.74, rt=0.17, rf=0.34, rr=0.26, bf=3.2, bb=6.0, tumble=(1.2, 0.18), lean=(1.1, 0.36, 1.15, 0.65), lean_from=0.9, tuck=0.0, back_lean=0.10)
    glass = [nose(T, 0.80, 1.27, 1.76, 0.11)] + [side(T, s, -1.42, -0.20, 1.27, 1.76, 0.10) for s in (1, -1)] + tail(T, 0.72, 1.27, 1.74, 0.10)
    q, top = pod(T, panes(*glass), (), [1.5])
    p += q + wheels(0.46, 0.34, 1.16, (-1.62, 1.62)) + eyes(B, 0.86, 0.66, 0.10) + beacon((0, -0.75, top - 0.01), 0.10) + mirrors(0.98, -1.55, 1.24, 0.22)
    p += [K.slab("bumper", (1.9, 0.18, 0.26), (0, s * 2.76, 0.36), RUBBER, r=0.05) for s in (-1, 1)] + [hazard(1.5, 0.17, (0, -2.853, 0.49), n=7), hazard(1.5, 0.17, (0, 2.853, 0.49), 180, n=7)]
    p += [K.slab("step", (0.12, 0.62, 0.04), (s * 1.31, -0.06, 0.44), GRIP, r=0) for s in (1, -1)]
    # the back deck: engine louvres, a tool box and a grab rail, and a hitch at each end
    p += [K.decal("louvre", K.rrect(-0.55, y, 0.55, y + 0.07, 0.02, 1), (0, 0, z + 0.004), K.dim(CREAM, 0.35), (0, 0, 0)) for y in (0.62, 0.78, 0.94, 1.10, 1.26)]
    p += [K.slab("box", (1.5, 0.42, 0.22), (0, 1.95, z - 0.03), GREEN, "LL_Gloss", r=0.05), handrail([(-0.95, 2.28, z - 0.05), (-0.95, 2.28, z + 0.42), (0.95, 2.28, z + 0.42), (0.95, 2.28, z - 0.05)], 0.026)]
    for s in (-1, 1):
        p += [K.slab("jaw", (0.26, 0.26, 0.05), (0, s * 2.92, h), STEEL, "LL_Metal", r=0) for h in (0.42, 0.56)] + [ll.tube("pin", [(0, s * 2.96, 0.36), (0, s * 2.96, 0.68)], 0.028, YELLOW, "LL_Gloss", sides=6)]
    return done("SM_Tug", p, 1.4)


@K.asset("airport", "SM_BeltLoader", views=[(42, 0.25, 1.15), (212, 0.35, 1.15)], size=SIZE, ao=False)
def belt_loader():
    """Carries cases up to a plane's hold: a small truck under a long belt, raised to 3 m at the front."""
    B = S.Coach(front=-2.2, back=2.3, width=2.0, foot=0.28, wall=0.72, rt=0.13, rf=0.36, rr=0.28, bf=4.0, bb=7.0, tumble=(0.6, 0.02), lean=(0.3, 0.10, 1.4, 0.5), lean_from=0.7, tuck=0.04, back_lean=0.02)
    p, z = pod(B, [(ring(B, 0, 0.36), DARK, "LL_Paint"), (ring(B, 0.36, 0.60), GREEN), (ring(B, 0.60, 0.66), YELLOW)] + reds(B, 0.74, 0.44, 0.55), [(-1.42, 0.34, 0.42), (1.42, 0.34, 0.42)])
    p += wheels(0.34, 0.24, 0.86, (-1.42, 1.42)) + eyes(B, 0.62, 0.50, 0.08)
    # the belt is built flat, then tipped
    L, tip, cx, cy, cz = 7.5, 17.6, 0.44, -0.25, 1.86
    c, s = math.cos(math.radians(tip)), math.sin(math.radians(tip))
    on = lambda t, h, x=0.0: Vector((cx + x, cy + t * c + h * s, cz - t * s + h * c))
    q = [K.profile_x("belt", K.round_poly([(-L / 2, -0.17), (L / 2, -0.17), (L / 2, 0), (-L / 2, 0)], 0.084, 3), -0.38, 0.38, K.dim(DARK, 0.8), r=0)]
    q += [K.decal("cleat", K.rrect(-0.37, y, 0.37, y + 0.035, 0), (0, 0, 0.004), GRIP, (0, 0, 0)) for y in (-3.45 + 0.46 * k for k in range(16))]
    for m in (1, -1):
        q += [K.slab("shell_rail", (0.07, L - 0.30, 0.27), (m * 0.425, 0, -0.22), GREEN, "LL_Gloss", r=0.02), K.decal("line", K.rrect(-L / 2 + 0.25, -0.05, L / 2 - 0.25, -0.005, 0), (m * 0.462, 0, 0), YELLOW, (90, 0, 90 * m))]
    q += [ll.tube("nose", [(-0.46, -L / 2 - 0.02, -0.09), (0.46, -L / 2 - 0.02, -0.09)], 0.10, YELLOW, "LL_Gloss", sides=8), handrail([(-0.47, -L / 2 + 0.7, 0), (-0.47, -L / 2 + 0.7, 0.85), (-0.47, L / 2 - 0.5, 0.85), (-0.47, L / 2 - 0.5, 0)], 0.024)]
    q += [ll.tube("post", [(-0.47, y, 0), (-0.47, y, 0.85)], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False) for y in (-1.6, 0.1, 1.8)]
    q += [bag((0.46, 0.68, 0.25), (0.02, -2.35, 0.005), "coral", 4), bag((0.44, 0.62, 0.28), (-0.03, -0.35, 0.005), "sea", -8), bag((0.48, 0.74, 0.30), (0.03, 1.75, 0.005), "loop_yellow", 5, "terracotta")]
    boom = ll.join("shell_boom", q)
    p.append(K.place(boom, (cx, cy, cz), (-tip, 0, 0)))
    boom.name = "boom"
    for x in (-0.26, 0.26):                           # rams at the front, a hinge at the back
        a, b = Vector((cx + x, -0.10, z - 0.04)), on(-1.75, -0.2, x)
        p += [ll.tube("jack", [a, a.lerp(b, 0.55)], 0.065, CREAM, "LL_Gloss", sides=7), ll.tube("ram", [a.lerp(b, 0.5), b], 0.036, STEEL, "LL_Metal", sides=6, caps=False), beam((cx + x, 1.75, z - 0.06), on(1.95, -0.18, x), 0.10, 0.14, STEEL)]
    # the driver's corner, under a little roof
    x0, x1 = -0.90, -0.16
    p += [ll.tube("post", [(x, y, z - 0.04), (x, y, 2.02)], 0.026, DARK, "LL_Gloss", sides=5, caps=False) for x in (x0, x1) for y in (-1.15, 0.42)]
    p += [K.slab("shell_roof", (0.98, 1.80, 0.08), (-0.53, -0.36, 2.0), CREAM, "LL_Gloss", r=0.035), K.slab("seat", (0.50, 0.46, 0.14), (-0.53, 0.02, z + 0.10), DARK, "LL_Cloth", r=0.04), K.slab("seat_back", (0.48, 0.12, 0.50), (-0.53, 0.29, z + 0.16), DARK, "LL_Cloth", r=0.04, rot=(-8, 0, 0)), K.slab("dash", (0.72, 0.24, 0.42), (-0.53, -0.98, z - 0.02), GREEN, "LL_Gloss", r=0.05)]
    p += [ll.tube("steer", [(-0.53 + 0.17 * math.cos(a), -0.72 + 0.06 * math.sin(a), z + 0.46 + 0.16 * math.sin(a)) for a in (k * math.tau / 9 for k in range(9))], 0.016, FRIT, "LL_Gloss", sides=3, closed=True), ll.tube("column", [(-0.53, -0.72, z + 0.46), (-0.53, -0.92, z + 0.30)], 0.02, FRIT, sides=4, caps=False)]
    p += beacon((-0.53, 0.10, 2.075), 0.085) + [K.slab("bumper", (1.6, 0.14, 0.16), (0, -2.22, 0.30), RUBBER, r=0.04)]
    return done("SM_BeltLoader", p, 1.6, centre=True)


@K.asset("airport", "SM_CateringTruck", views=[(38, 0.10, 1.15), (212, 0.30, 1.15)], size=SIZE, ao=False)
def catering_truck():
    """Brings the meals: its box rides up on scissors to 4 m, level with the plane's galley door."""
    p, _ = cab(-3.75)
    p += frame(-2.1, 3.75, axles=(2.35,), width=2.3) + wheels(0.46, 0.30, 0.97, (-2.77,))
    p.append(K.slab("deck", (2.20, 5.55, 0.10), (0, 0.98, 0.92), STEEL, r=0))
    for s in (1, -1):                                 # side skirts between the axles, and feet that steady the truck
        p += [K.slab("shell_skirt", (0.06, 2.9, 0.42), (s * 1.10, 0.0, 0.48), GREEN, "LL_Gloss", r=0), K.slab("line", (0.012, 2.8, 0.05), (s * 1.135, 0.0, 0.83), YELLOW, r=0)]
        p += [ll.tube("foot", [(s * 1.0, y, 0.02), (s * 1.0, y, 0.92)], 0.05, STEEL, "LL_Metal", sides=6, caps=False) for y in (-1.75, 3.45)] + [K.slab("shoe", (0.30, 0.30, 0.04), (s * 1.0, y, 0), DARK, r=0) for y in (-1.75, 3.45)]
    # the scissors: two crosses a side, pinned in the middle and at the ends
    ya, yb, zs = -0.75, 2.75, (1.05, 2.48, 3.90)
    for x in (0.82, -0.82):
        for a, b in zip(zs, zs[1:]):
            p += [beam((x, ya, a), (x, yb, b), 0.09, 0.17, YELLOW, "LL_Gloss"), beam((x * 0.88, yb, a), (x * 0.88, ya, b), 0.09, 0.17, YELLOW, "LL_Gloss")]
    p += [ll.tube("pin", [(-0.84, y, z), (0.84, y, z)], 0.055, STEEL, "LL_Metal", sides=5, caps=False) for y, z in [(y, z) for y in (ya, yb) for z in zs] + [((ya + yb) / 2, (a + b) / 2) for a, b in zip(zs, zs[1:])]]
    p += [ll.tube("ram", [(0, 0.2, 1.08), (0, 1.0, 2.55)], 0.08, STEEL, "LL_Metal", sides=7, caps=False)]
    # the box, with a covered dish on each side and roller doors at both ends
    D = S.Coach(front=-1.75, back=3.75, width=2.42, foot=4.0, wall=6.02, rt=0.16, rf=0.18, rr=0.18, bf=60, bb=60, tumble=(9, 0), lean=(9, 0, 1, 1), tuck=0.02, back_lean=0)
    regions = [(ring(D, 0, 4.60), GREEN), (ring(D, 4.60, 4.69), YELLOW)]
    for q in [nose(D, 0.92, 4.08, 5.92, 0.05, seg=1)] + tail(D, 0.92, 4.08, 5.92, 0.05):
        m = (min(a for a, _ in q) + max(a for a, _ in q)) / 2
        regions += [(grow(q, 0.05), DARK), (q, STEEL)] + [([(m - 0.92, z), (m + 0.92, z), (m + 0.92, z + 0.03), (m - 0.92, z + 0.03)], K.dim(STEEL, 0.6)) for z in (4.70, 5.30)]
    for u in (D.left(1.0), D.right(1.0)):
        z = 5.10
        dome = [(u + 0.40 * math.cos(a), z + 0.40 * math.sin(a)) for a in (math.pi * k / 8 for k in range(9))]
        regions += [(K.circle(0.64, 16, (u, 5.32)), GREEN), (dome, CREAM), (K.rrect(u - 0.48, z - 0.09, u + 0.48, z - 0.02, 0), CREAM), (K.circle(0.055, 6, (u, z + 0.45)), YELLOW)]
    q, top = pod(D, regions, (), (), corner=2, bow=1)
    p += q + [K.slab("under", (2.34, 5.4, 0.10), (0, 1.0, 3.93), DARK, r=0)] + beacon((0.85, 3.4, top), 0.09)
    # the bridge over the cab
    p += [K.slab("bridge", (2.2, 1.85, 0.10), (0, -2.60, 3.90), GRIP, r=0), ll.tube("bumper", [(-1.1, -3.54, 3.95), (1.1, -3.54, 3.95)], 0.09, RUBBER, sides=6), hazard(2.0, 0.12, (0, -3.53, 3.80), n=8)]
    for s in (1, -1):
        p += [handrail([(s * 1.06, -1.70, 5.0), (s * 1.06, -3.42, 5.0), (s * 1.06, -3.42, 4.0)], 0.028), ll.tube("mid", [(s * 1.06, -1.70, 4.5), (s * 1.06, -3.42, 4.5)], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False), ll.tube("post", [(s * 1.06, -2.5, 4.0), (s * 1.06, -2.5, 5.0)], 0.02, YELLOW, "LL_Gloss", sides=4, caps=False), beam((s * 0.8, -1.70, 3.86), (s * 0.8, -3.40, 3.86), 0.10, 0.10, STEEL)]
    return done("SM_CateringTruck", p, 5.0, 0.88, 1.03, centre=True)


class Barrel(S.Skin):
    """The side of a tank lying along Y, drawn as (y, distance round it). 0 is its left-hand side; it goes up and over the top."""

    def __init__(self, rx, rz, z):
        self.rx, self.rz, self.z, self.k = rx, rz, z, (rx + rz) / 2

    def point(self, s, v):
        a = v / self.k
        return Vector((self.rx * math.cos(a), s, self.z + self.rz * math.sin(a)))


@K.asset("airport", "SM_FuelTruck", views=CAR, size=SIZE, ao=False)
def fuel_truck():
    """A tanker with a leaf on its side: some of what it carries is made from used cooking oil."""
    p, _ = cab(-4.4)
    p += frame(-2.75, 4.35, axles=(2.55,), width=2.3, w=0.50) + wheels(0.46, 0.30, 0.97, (-3.42,))
    T, y0, y1 = Barrel(1.16, 0.92, 1.92), -2.35, 4.05
    turn = lambda deg: math.radians(deg) * T.k
    strip = lambda a, b: [(y0, turn(a)), (y1, turn(a)), (y1, turn(b)), (y0, turn(b))]
    hoop = lambda y: [(y, turn(-181)), (y + 0.14, turn(-181)), (y + 0.14, turn(181)), (y, turn(181))]
    regions = [(strip(-181, -12), GREEN), (strip(168, 181), GREEN), (strip(-12, -6), YELLOW), (strip(168, 174), YELLOW), (strip(-181, -168), GREEN), (strip(78, 102), GRIP), (hoop(y0), GREEN), (hoop(y1 - 0.14), GREEN)]
    for mid, up in ((turn(27), 1), (turn(153), -1)):  # over the top the drawing is upside down
        f = lambda pts: K.ccw([(0.85 + x, mid + up * z) for x, z in pts])
        drop = [(0.60 * math.sin(a) * math.sin(a / 2) ** 1.3, 0.52 * math.cos(a)) for a in (math.tau * k / 16 for k in range(16))]
        regions += [(f(drop), GREEN), (f(A.leaf(0.60, 0.34, (-0.16, -0.40), 0.55, 4)), "leaf_light"), (f([(-0.17, -0.41), (-0.13, -0.42), (0.06, -0.06), (0.03, -0.05)]), CREAM)]
    p.append(T.sheet("shell", strip(-180, 180), (), regions, [0.0, 2.0], [turn(d) for d in range(-162, 180, 18)], color=CREAM, mat="LL_Gloss"))
    for y, s in ((y0, -1), (y1, 1)):                  # domed ends
        oval = lambda k, d: [(T.rx * k * math.cos(a), y + s * d, T.z + T.rz * k * math.sin(a)) for a in (s * -math.tau * i / 18 for i in range(18))]
        p.append(K.loft("shell_end", [oval(1, 0), oval(0.92, 0.10), oval(0.60, 0.21)], CREAM, "LL_Gloss", caps=(False, True)))
    p += [K.lathe("hatch", [(0.27, 0), (0.25, 0.09), (0, 0.12)], (0, y, 2.82), STEEL, "LL_Metal", sides=7) for y in (-0.9, 2.3)]
    p += [handrail([(-0.42, -2.1, 2.75), (-0.42, -2.1, 3.35), (-0.42, 3.8, 3.35), (-0.42, 3.8, 2.75)], 0.024)] + [ll.tube("post", [(-0.42, y, 2.78), (-0.42, y, 3.35)], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False) for y in (-0.2, 1.8)]
    p += [K.slab("saddle", (1.5, 0.22, 0.35), (0, y, 0.84), DARK, r=0) for y in (-1.9, 0.6, 3.5)]
    # lockers, a hose reel on one side and gauges on the other
    p += [K.slab("shell_locker", (0.44, 2.6, 0.62), (s * 0.92, -0.35, 0.36), GREEN, "LL_Gloss", r=0.05) for s in (1, -1)]
    p += [K.lathe("reel", [(0.31, 0), (0.31, 0.03), (0.24, 0.035), (0.24, 0.14), (0.31, 0.145), (0.31, 0.175), (0, 0.18)], (1.13, -0.95, 0.67), YELLOW, "LL_Gloss", sides=9, rot=(0, 90, 0), colors=[YELLOW, YELLOW, RUBBER, YELLOW, YELLOW, YELLOW])]
    p += [K.pipe("hose", [(1.24, -0.72, 0.62), (1.27, -0.2, 0.42), (1.27, 0.3, 0.62), (1.18, 0.6, 0.80)], 0.035, RUBBER, "LL_Paint", 4, bend=0.2, seg=2, caps=False), K.decal("panel", K.rrect(-0.55, 0.50, 0.55, 0.88, 0.04, 1), (-1.143, -0.35, 0), CREAM, (90, 0, -90))]
    p += [K.decal("gauge", K.circle(0.09, 9, (x, 0.69)), (-1.147, -0.35, 0), c, (90, 0, -90), "LL_Emit") for x, c in ((-0.32, "mint"), (0.0, "mint"), (0.32, WARM))]
    # a ladder up the back
    p += [ll.tube("ladder", [(x, y1 + 0.33, 0.7), (x, y1 + 0.33, 2.55), (x, y1 - 0.1, 2.95)], 0.022, STEEL, "LL_Metal", sides=4, caps=False) for x in (-0.52, -0.18)] + [ll.tube("rung", [(-0.52, y1 + 0.33, z), (-0.18, y1 + 0.33, z)], 0.016, STEEL, "LL_Metal", sides=4, caps=False) for z in (0.95, 1.30, 1.65, 2.00, 2.35)]
    return done("SM_FuelTruck", p, 2.4, centre=True)


@K.asset("airport", "SM_StairTruck", views=[(38, 0.20, 1.15), (150, 0.35, 1.15)], size=SIZE, ao=False)
def stair_truck():
    """Stairs on wheels, for when there's no jet bridge. The top reaches forward over the cab to the plane's door."""
    p, _ = cab(-3.35, wall=1.92)
    p += frame(-1.75, 3.55, axles=(2.0,), width=2.2, z=0.72) + wheels(0.46, 0.30, 0.97, (-2.37,))
    p.append(K.slab("deck", (1.9, 4.9, 0.08), (0, 0.95, 0.84), STEEL, r=0.02))
    n, y0, z0, y1, z1, w = 18, 3.55, 0.42, -2.05, 4.20, 1.30
    rise, go = (z1 - z0) / n, (y1 - y0) / (n - 1)
    pts = [(y0, z0)]
    for k in range(n):
        pts += [(y0 + go * k, z0 + rise * (k + 1)), (y0 + go * (k + 1 if k < n - 1 else k), z0 + rise * (k + 1))]
    pts = list(dict.fromkeys(pts))
    flight = K.profile_x("flight", pts + [(y1, z1 - 0.42), (y0 - 0.55, z0 - 0.02)], -w / 2, w / 2, STEEL, r=0, angle=25)
    ll.paint(flight, GRIP, where=lambda c, m: m.z > 0.9)
    p += [flight] + [K.decal("edge", K.rrect(-w / 2, z0 + rise * (k + 1) - 0.045, w / 2, z0 + rise * (k + 1), 0), (0, y0 + go * k + 0.003, 0), YELLOW, (90, 0, 180)) for k in range(n)]
    slope = lambda t, h=0.0: (y0 + (y1 - y0) * t, z0 + (z1 - z0) * t + h)
    for s in (1, -1):
        x = s * (w / 2 + 0.05)
        a, b = slope(0, -0.10), slope(1, -0.40)
        p.append(K.profile_x("shell_side", [a, slope(0, 0.42), slope(1, 0.36), b], x - 0.035, x + 0.035, GREEN, "LL_Gloss", r=0.012))
        p.append(K.decal("line", [(-q if s < 0 else q, z) for q, z in (slope(0.01, 0.28), slope(0.99, 0.22), slope(0.99, 0.28), slope(0.01, 0.34))], (x + s * 0.037, 0, 0), YELLOW, (90, 0, 90 * s)))
        q0, q1 = slope(0, 1.22), slope(1, 1.05)
        p += [handrail([(x, y0 + 0.02, z0 + 0.3), (x, *q0), (x, *q1), (x, -3.62, z1 + 1.05), (x, -3.62, z1)], 0.030, 0.10)]
        p += [ll.tube("post", [(x, *slope(t, 0.3)), (x, *slope(t, 1.20 - 0.17 * t))], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False) for t in (0.2, 0.4, 0.6, 0.8, 1.0)] + [ll.tube("mid", [(x, y1, z1 + 0.55), (x, -3.62, z1 + 0.55)], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False), ll.tube("post", [(x, -2.85, z1), (x, -2.85, z1 + 1.05)], 0.018, YELLOW, "LL_Gloss", sides=4, caps=False)]
        # what holds it up: a mast that slides out, and a brace
        p += [K.slab("mast", (0.20, 0.20, 1.5), (s * 0.45, -1.30, 0.86), CREAM, "LL_Gloss", r=0.02), K.slab("mast_top", (0.13, 0.13, 1.35), (s * 0.45, -1.30, 2.30), STEEL, "LL_Metal", r=0), beam((s * 0.45, 0.9, 0.9), (s * 0.45, -0.75, 2.85), 0.08, 0.10, STEEL)]
        p += [K.slab("shell_skirt", (0.06, 2.7, 0.40), (s * 1.02, 0.1, 0.46), GREEN, "LL_Gloss", r=0.02), K.slab("line", (0.012, 2.6, 0.05), (s * 1.055, 0.1, 0.78), YELLOW, r=0)]
    p += [K.slab("landing", (w + 0.16, 1.62, 0.10), (0, -2.85, z1 - 0.10), GRIP, r=0.02), beam((-0.4, -2.0, z1 - 0.16), (-0.4, -3.6, z1 - 0.16), 0.10, 0.12, STEEL), beam((0.4, -2.0, z1 - 0.16), (0.4, -3.6, z1 - 0.16), 0.10, 0.12, STEEL)]
    p += [ll.tube("bumper", [(-w / 2 - 0.08, -3.70, z1 - 0.05), (w / 2 + 0.08, -3.70, z1 - 0.05)], 0.09, RUBBER, sides=6), hazard(1.3, 0.12, (0, -3.68, z1 - 0.21), n=6)]
    return done("SM_StairTruck", p, 3.0, 0.86, 1.03, centre=True)


def castor(r, w, x, y, z=None, sides=8):
    """A plain little wheel: 48 triangles."""
    o = K.lathe("castor", [(0, 0), (r, 0), (r, w), (r * 0.55, w * 1.02), (0, w * 1.08)], color=RUBBER, sides=sides, angle=45, colors=[RUBBER, RUBBER, RUBBER, STEEL])
    K.place(o, (-w / 2, 0, 0), (0, 90, 0))
    if x < 0:
        K.place(o, (0, 0, 0), (0, 0, 180))
    return K.place(o, (x, y, r if z is None else z))


@K.asset("airport", "SM_BaggageTrain", views=[(42, 0.32, 1.4), (212, 0.35, 1.4)], size=(1200, 620), ao=False)
def baggage_train():
    """A small tractor and three covered carts of cases, going no faster than a bicycle."""
    rng = random.Random(7)
    B = S.Coach(front=-5.75, back=-3.30, width=1.50, foot=0.24, wall=0.72, rt=0.16, rf=0.34, rr=0.22, bf=3.0, bb=8.0, tumble=(0.6, 0.03), lean=(0.25, 0.14, 1.4, 0.6), lean_from=0.7, tuck=0.04, back_lean=0)
    p, z = pod(B, [(ring(B, 0, 0.33), DARK, "LL_Paint"), (ring(B, 0.33, 0.61), GREEN), (ring(B, 0.61, 0.67), YELLOW), (nose(B, 0.24, 0.42, 0.53, 0.03, seg=1), FRIT)] + reds(B, 0.54, 0.42, 0.52, 0.08), [(-4.98, 0.29, 0.36), (-3.86, 0.29, 0.36)], corner=2, step=0.8)
    p += wheels(0.29, 0.19, 0.645, (-4.98, -3.86), sides=10) + eyes(B, 0.46, 0.47, 0.075) + [K.slab("bumper", (1.2, 0.12, 0.13), (0, -5.77, 0.24), RUBBER, r=0.03)]
    p += [ll.tube("post", [(x, y, z - 0.05), (x, y, 1.92)], 0.024, DARK, "LL_Gloss", sides=5, caps=False) for x in (-0.60, 0.60) for y in (-4.78, -3.45)] + [K.slab("shell_roof", (1.42, 1.62, 0.08), (0, -4.12, 1.90), CREAM, "LL_Gloss", r=0.035)]
    p += [K.slab("seat", (0.95, 0.44, 0.16), (0, -3.80, z - 0.01), DARK, "LL_Cloth", r=0.04), K.slab("seat_back", (0.93, 0.12, 0.46), (0, -3.54, z + 0.04), DARK, "LL_Cloth", r=0.04, rot=(-8, 0, 0)), K.slab("dash", (1.15, 0.24, 0.40), (0, -4.74, z - 0.03), GREEN, "LL_Gloss", r=0.05)]
    p += [ll.tube("steer", [(-0.26 + 0.16 * math.cos(a), -4.50 + 0.06 * math.sin(a), z + 0.42 + 0.15 * math.sin(a)) for a in (k * math.tau / 9 for k in range(9))], 0.016, FRIT, "LL_Gloss", sides=3, closed=True), ll.tube("column", [(-0.26, -4.50, z + 0.42), (-0.26, -4.70, z + 0.25)], 0.02, FRIT, sides=4, caps=False)] + beacon((0, -3.75, 1.975), 0.085)
    tones = list(BAGS)
    for k in range(3):
        y = -1.62 + 2.96 * k
        deck = K.slab("deck", (1.52, 2.50, 0.12), (0, y, 0.42), GREEN, "LL_Gloss", r=0.03)
        ll.paint(deck, GRIP, where=lambda c, n: n.z > 0.9)
        p += [deck, beam((0, y - 1.22, 0.42), (0, y - 1.74, 0.38), 0.08, 0.07, YELLOW, "LL_Gloss"), K.slab("under", (0.9, 2.1, 0.12), (0, y, 0.31), DARK, r=0)]
        p += [castor(0.19, 0.12, s * 0.60, y + d) for s in (1, -1) for d in (-0.82, 0.82)]
        for s in (1, -1):
            end = K.plate("shell_end", K.rrect(-0.73, 0.52, 0.73, 1.80, (0, 0, 0.16, 0.16), 2), -0.025, 0.025, CREAM, "LL_Gloss", r=0, rot=(90, 0, 0), at=(0, y + s * 1.20, 0))
            p += [end, K.decal("band", K.rrect(-0.73, -0.05, 0.73, 0.05, 0), (0, y + s * 1.228, 0.95), YELLOW, (90, 0, 0 if s < 0 else 180)), ll.tube("curtain", [(s * 0.72, y - 1.16, 1.74), (s * 0.72, y + 1.16, 1.74)], 0.055, GREEN, "LL_Cloth", sides=6, caps=False)]
        arc = [(-0.80 + 1.60 * i / 6, 1.80 + 0.15 * (1 - (i / 3 - 1) ** 2)) for i in range(7)]
        lid = K.plate("shell_lid", [(x, h + 0.05) for x, h in arc] + arc[::-1], -y - 1.32, -y + 1.32, CREAM, "LL_Gloss", r=0, rot=(90, 0, 0))
        ll.paint(lid, YELLOW, where=lambda c, n: abs(n.y) > 0.9 or abs(n.x) > 0.9)
        p.append(K.crisp(lid, 25))
        rng.shuffle(tones)
        for s in (1, -1):                             # cases stand along both sides, with a few lying on top
            u, i = y - 1.10, 0
            for w in ((0.74, 0.62, 0.72), (0.60, 0.78, 0.68))[(k + (s > 0)) % 2]:
                h = rng.uniform(0.52, 0.78)
                p.append(bag((w, 0.29, h), (s * 0.44, u + w / 2, 0.545), tones[(i + (3 if s > 0 else 0)) % 12], 90 * s + rng.uniform(-4, 4), ("loop_cream", "charcoal", "mint")[(i + k) % 3], i == 1))
                u, i = u + w + 0.025, i + 1
        p.append(bag((0.62, 0.42, 0.26), (0, y + 0.3 * (k - 1), 0.96), tones[8], 90 + 12 * (k - 1), "coral"))
    return done("SM_BaggageTrain", p, 1.4, centre=True)


@K.asset("airport", "SM_AirportBus", views=[(34, 0.16, 1.3), (148, 0.35, 1.3)], size=(1200, 640), ao=False)
def airport_bus():
    """The long, low bus that crosses the apron: mostly standing room, with three wide doors on each side."""
    B = S.Coach(front=-6.6, back=6.6, width=3.0, foot=0.24, wall=2.58, rt=0.36, rf=0.62, rr=0.55, bf=5.5, bb=9.0, tumble=(1.1, 0.014), lean=(1.0, 0.42, 1.6, 1.9), lean_from=1.6, tuck=0.05, back_lean=0.06, brow=0.08)
    F, END, ys = B.sf, B.round, [6.0, 5.4, 4.8, 4.2, 3.6, 3.0, 2.4]
    rise = lambda y: 0.90 + 1.05 * float(K.smooth01((y - 2.4) / 3.6))
    sweep = [(0, rise(6.0))] + [(B.right(y), rise(y)) for y in ys] + [(B.left(y), rise(y)) for y in ys[::-1]] + [(END, rise(6.0))]
    band = lambda d: [(u, v + d) for u, v in sweep]
    regions = [([(0, 0), (END, 0)] + band(0)[::-1], GREEN), (band(0) + band(0.075)[::-1], YELLOW), (ring(B, 0, 0.38), DARK, "LL_Paint")]
    regions += panes(nose(B, 1.30, 1.02, 2.50, 0.30, seg=4), *(side(B, s, -5.02, 5.55, 1.20, 2.40, 0.16) for s in (1, -1)), *tail(B, 1.02, 1.45, 2.36, 0.16))
    leaf = ll.mix(GREEN, "white", 0.14)
    for s in (1, -1):
        for y in (-2.62, -0.20, 2.22):
            regions += [(side(B, s, y - 0.86, y + 0.86, 0.30, 2.50, 0.07, 1), FRIT), (side(B, s, y - 0.80, y - 0.015, 0.36, 2.44, 0.03, 1), leaf), (side(B, s, y + 0.015, y + 0.80, 0.36, 2.44, 0.03, 1), leaf)]
            regions += [(side(B, s, a, b, 0.62, 2.32, 0.06, 1), GLASS, "LL_Glass") for a, b in ((y - 0.70, y - 0.12), (y + 0.12, y + 0.70))]
        regions += [(side(B, s, y - 0.03, y + 0.03, 1.20, 2.40, 0), FRIT) for y in (-3.85, 3.45, 4.5)]
    regions += reds(B, 1.10, 0.98, 1.14, 0.15) + [(q, FRIT) for q in tail(B, 0.7, 0.62, 0.92, 0.06)]
    p, z = pod(B, regions, [(-4.55, 0.47, 0.58), (3.98, 0.47, 0.58)], [0.55, 1.6], corner=4, bow=4, crown=0.05, step=2.2)
    p += wheels(0.47, 0.36, 1.28, (-4.55, 3.98), sides=14) + eyes(B, 1.02, 0.66, 0.12) + mirrors(1.40, -6.05, 1.72, 0.24)
    p += [K.stack("shell_cooler", K.rrect(-0.92, -1.9, 0.92, 1.7, 0.30, 3), [(0.03, 0), (0.0, 0.04), (0.0, 0.14), (0.06, 0.20), (0.18, 0.215)], CREAM, "LL_Gloss", (0, 0, z - 0.03), angle=60)]
    p += [K.decal("vent", K.rrect(-0.55, y, 0.55, y + 0.13, 0.03, 1), (0, 0, z + 0.188), K.dim(CREAM, 0.4), (0, 0, 0)) for y in (-1.25, -0.95, -0.65, 0.45, 0.75, 1.05)]
    p += beacon((0.95, -5.1, z - 0.05), 0.09) + beacon((-0.95, 5.7, z - 0.05), 0.09)
    p += [K.slab("bumper", (2.3, 0.14, 0.20), (0, -6.62, 0.28), DARK, r=0.05), K.slab("bumper", (2.4, 0.14, 0.20), (0, 6.58, 0.28), DARK, r=0.05)]
    p += [ll.tube("wiper", [B.at(F + a, 1.06, -0.02), B.at(F + b, 1.72, -0.02)], 0.012, FRIT, sides=3) for a, b in ((0.85, 0.30), (-0.15, -0.70))]
    return done("SM_AirportBus", p, 1.8, 0.88, 1.03, reach=0.7)


# ---------------------------------------------------------------- lights and signs on the apron

STONE = ll.mix("concrete", "cream", 0.35)


@K.asset("airport", "SM_FloodMast", views=[(28, 0, 1.0, None, 1.7), (24, 0, 7.0, (0, 0, 26.9), 21.0)], size=(640, 1000), ao=False)
def flood_mast():
    """A slim mast 28 m tall, with a crown of lamps that lights the ground round a plane."""
    p = [K.slab("footing", (1.5, 1.5, 0.42), (0, 0, 0), STONE, r=0.05)]
    p.append(K.lathe("mast", [(0.52, 0.42), (0.52, 0.50), (0.35, 0.54), (0.35, 0.95), (0.345, 1.36), (0.34, 1.77), (0.335, 2.18), (0.29, 9.0), (0.22, 18.0), (0.15, 26.8)], color=CREAM, sides=12, angle=35, colors=[STEEL, STEEL, STEEL, YELLOW, FRIT, YELLOW, FRIT, CREAM, CREAM, CREAM][1:]))
    p += [K.slab("hatch", (0.26, 0.05, 0.62), (0, -0.33, 2.45), GREEN, r=0.01)]
    R, z = 1.42, 27.0
    p += [ll.tube("hoop", [(R * math.cos(a), R * math.sin(a), z) for a in (math.tau * k / 16 for k in range(16))], 0.055, STEEL, "LL_Metal", sides=5, closed=True), K.lathe("hub", [(0.15, -0.35), (0.30, -0.12), (0.30, 0.14), (0.20, 0.30), (0.05, 0.36), (0.035, 1.0), (0, 1.02)], (0, 0, z), GREEN, "LL_Gloss", sides=10)]
    p += [beam((0.2 * math.cos(a), 0.2 * math.sin(a), z), (R * math.cos(a), R * math.sin(a), z), 0.07, 0.09, STEEL) for a in (math.tau * (k + 0.5) / 5 for k in range(5))]
    for k in range(10):
        a = math.tau * k / 10
        head = ll.join("lamp", [K.slab("lamp", (0.66, 0.17, 0.48), (0, 0, -0.24), DARK, "LL_Gloss", r=0.035), K.decal("glow", K.rrect(-0.28, -0.19, 0.28, 0.19, 0.04, 1), (0, -0.088, 0), LAMP, mat="LL_Emit")])
        p.append(K.place(head, ((R + 0.06) * math.cos(a), (R + 0.06) * math.sin(a), z - 0.18), (38, 0, math.degrees(a) + 90)))
    p.append(ll.sphere("warning", 0.09, (0, 0, z + 1.06), RED, "LL_Emit", detail=1))
    return done("SM_FloodMast", p, 4.0, 0.92, 1.02, reach=0.6)


@K.asset("airport", "SM_Windsock", views=[(60, 0, 1.0, None, 1.7), (118, 0, 2.6, (0, 1.4, 5.5), 4.5)], size=(800, 860), ao=False)
def windsock():
    """Shows pilots the wind. The sock is a part of its own: it points along +Y until the game turns it."""
    p = [K.lathe("footing", [(0.42, 0), (0.42, 0.16), (0.38, 0.20), (0.10, 0.20)], color=STONE, sides=16), K.lathe("pole", [(0.075, 0.2), (0.072, 0.75), (0.070, 1.3), (0.068, 1.85), (0.045, 5.9), (0.045, 5.94), (0, 6.0)], color=CREAM, sides=10, angle=35, colors=["orange", CREAM, "orange", CREAM, CREAM, YELLOW])]
    n, L, z = 12, 2.7, 5.50
    ring_ = lambda t: [((0.40 - 0.20 * t) * math.cos(a), 0.22 + L * t, (0.40 - 0.20 * t) * math.sin(a) * (1 - 0.10 * t) - 0.34 * t ** 1.8 + 0.035 * math.sin(t * 9)) for a in (-math.tau * k / n for k in range(n))]
    white = ll.mix("white", CREAM, 0.3)
    sock = K.loft("sock", [ring_(i / 10) for i in range(11)], "orange", "LL_Cloth", caps=(False, False), angle=80)
    ll.paint(sock, lambda q: "orange")
    ll.paint(sock, white, where=lambda c, _: int((c.y - 0.22) / L * 5 + 1e-4) % 2 == 1)
    q = [K.double(sock), ll.tube("mouth", ring_(0), 0.022, STEEL, "LL_Metal", sides=4, closed=True)] + [ll.tube("arm", [(0, 0.04, h), (0, 0.22, h * 1.0)], 0.02, STEEL, "LL_Metal", sides=4, caps=False) for h in (0.40, -0.40)] + [ll.tube("swivel", [(0, 0, -0.44), (0, 0, 0.44)], 0.062, STEEL, "LL_Metal", sides=8)]
    sock = K.place(ll.join("sock", q), (0, 0, z))
    pole = done("SM_Windsock", p, 1.5, 0.90, 1.03)
    return [pole, K.pivot(C.bake(sock, distance=0.35, samples=32, floor=0.55), (0, 0, z), "sock")]


@K.asset("airport", "SM_StandSign", views=[(28, 0.10, 0.88), (208, 0.20, 0.88)], size=(760, 860), ao=False)
def stand_sign():
    """Tells a pilot which stand this is. The game writes the number on the part named sign."""
    p = [K.slab("footing", (0.72, 0.72, 0.30), (0, 0, 0), STONE, r=0.05), K.lathe("post", [(0.16, 0.30), (0.16, 0.34), (0.085, 0.37), (0.085, 0.80), (0.085, 1.23), (0.085, 1.66), (0.080, 2.95)], color=CREAM, sides=10, angle=35, colors=[STEEL, STEEL, YELLOW, FRIT, YELLOW, CREAM])]
    w, h, z = 1.6, 0.9, 3.42
    p += [K.slab("case", (w + 0.20, 0.16, h + 0.20), (0, 0, z - h / 2 - 0.10), GREEN, "LL_Gloss", r=0.06, seg=2), K.ribbon("trim", K.rrect(-w / 2 - 0.035, z - h / 2 - 0.035, w / 2 + 0.035, z + h / 2 + 0.035, 0.03, 2), 0.035, (0, -0.0815, 0), YELLOW, closed=True)]
    p += [K.slab("spine", (0.14, 0.08, h + 0.1), (0, 0.10, z - h / 2 - 0.05), STEEL, r=0.01)]
    for x in (-0.45, 0.45):                           # two small lamps lean out over the board
        p += [K.pipe("arm", [(x, 0, z + h / 2 + 0.08), (x, 0, z + h / 2 + 0.24), (x, -0.36, z + h / 2 + 0.24)], 0.018, DARK, "LL_Gloss", 5, bend=0.08, seg=2), K.place(ll.join("lamp", [K.slab("lamp", (0.34, 0.12, 0.05), (0, 0, 0), DARK, "LL_Gloss", r=0.015), K.decal("glow", K.rrect(-0.14, -0.04, 0.14, 0.04, 0), (0, 0, -0.002), WARM, (180, 0, 0), "LL_Emit")]), (x, -0.40, z + h / 2 + 0.21), (-24, 0, 0))]
    return [done("SM_StandSign", p, 1.6, 0.90, 1.03, reach=0.4), K.screen("sign", w, h, (0, -0.0835, z), color=ll.mix(GREEN, "charcoal", 0.6))]


# ---------------------------------------------------------------- luggage

LUGGAGE = {"views": [(28, 0.35, 0.92), (208, 0.35, 0.92)], "size": (760, 760), "ao": False}


def ridge(x0, z0, x1, z1, y, color, lift=0.008, slope=0.010):
    """A raised rib on the front (y < 0) or the back of a case: ten triangles."""
    s = 1 if y > 0 else -1
    vs = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)] + [(x0 + slope, y + s * lift, z0 + slope), (x1 - slope, y + s * lift, z0 + slope), (x1 - slope, y + s * lift, z1 - slope), (x0 + slope, y + s * lift, z1 - slope)]
    fs = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return ll.mesh("rib", vs, fs if s < 0 else [f[::-1] for f in fs], color, "LL_Gloss")


def seam(loop, y, color, wide=0.010, out=0.003):
    """A line right round a case, where it opens."""
    q = K.offset_loop(K.ccw(loop), out)
    return K.loft("seam", [[(a, y + wide, b) for a, b in q], [(a, y - wide, b) for a, b in q]], color, "LL_Gloss", caps=(False, False))


def spinner(x, y, r=0.030, w=0.026, top=0.075, tone=DARK):
    """A suitcase wheel in its fork."""
    return [K.slab("fork", (0.046, 0.050, top - r * 1.2), (x, y, r * 1.2), tone, r=0), K.lathe("roller", [(0, 0), (r, 0), (r, w), (0, w)], (x - w / 2, y, r), RUBBER, sides=8, rot=(0, 90, 0))]


def grip(half, y, h, r=0.011, up=0.034, color=DARK, mat="LL_Gloss"):
    return K.pipe("handle", [(-half, y, h - 0.004), (-half * 0.86, y, h + up), (half * 0.86, y, h + up), (half, y, h - 0.004)], r, color, mat, 5, caps=False)


def hard_case(w, d, h, color, bars, trim=DARK, r=0.07, z=0.07):
    """A moulded case on four wheels, its long handle pushed down. bars are the ribs on each face: (x0, z0, x1, z1)."""
    loop = K.rrect(-w / 2, z, w / 2, h, r, 3)
    p = [K.plate("case", loop, -d / 2, d / 2, color, "LL_Gloss", r=0.045, seg=2, rot=(90, 0, 0)), seam(loop, 0, trim)]
    p += [ridge(*b, s * d / 2, ll.mix(color, "white", 0.14)) for b in bars for s in (-1, 1)]
    p += [q for x in (-1, 1) for y in (-1, 1) for q in spinner(x * (w / 2 - 0.065), y * (d / 2 - 0.055), top=z + 0.02)]
    p += [grip(0.095, -0.01, h), K.slab("pull", (0.17, 0.030, 0.016), (0, d / 2 - 0.05, h - 0.004), trim, r=0)]
    return p


def bow(at, color="red"):
    """A ribbon tied in a bow, its tails falling forward."""
    def strip(path, wide):                            # a flat band standing on edge, seen from both sides
        vs = [(x, y, z + e * w) for (x, y, z), w in zip(path, wide) for e in (-1, 1)]
        return K.double(ll.mesh("ribbon", vs, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(path) - 1)], color, "LL_Cloth", smooth=True))
    p = [K.slab("knot", (0.030, 0.030, 0.034), (0, 0, -0.017), K.dim(color, 0.85), "LL_Cloth", r=0)]
    for s in (1, -1):
        p.append(strip([(0, -0.008, 0), (s * 0.05, -0.034, 0.004), (s * 0.098, -0.024, 0.008), (s * 0.108, 0.0, 0.008), (s * 0.098, 0.022, 0.008), (s * 0.05, 0.022, 0.004), (0, 0.008, 0)], (0.010, 0.026, 0.036, 0.037, 0.036, 0.026, 0.010)))
        tail_ = [(0.0, -0.012, -0.004), (s * 0.018, -0.07, -0.026), (s * 0.030, -0.146, -0.040), (s * 0.042, -0.152, -0.105), (s * 0.058, -0.152, -0.165)]
        vs = [(x + e * 0.017, y, z + (0.016 if e > 0 and i == 4 else 0)) for i, (x, y, z) in enumerate(tail_) for e in (-1, 1)]
        p.append(K.double(ll.mesh("ribbon", vs, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(4)], color, "LL_Cloth", smooth=True)))
    return [K.place(ll.join("bow", p), at)]


def packed(name, parts, h):
    return done(name, parts, h, 0.84, 1.04, reach=0.14, floor=0.42)


@K.asset("airport", "SM_Suitcase_A", **LUGGAGE)
def suitcase_a():
    """Linh's: big, yellow and hard to lose, with a red ribbon so she knows it from the other yellow ones."""
    w, d, h = 0.51, 0.30, 0.76
    bars = [(x - 0.019, 0.145, x + 0.019, h - 0.075) for x in (-0.17, -0.085, 0.0, 0.085, 0.17)]
    return packed("SM_Suitcase_A", hard_case(w, d, h, YELLOW, bars) + bow((0, -0.024, h + 0.040)), h)


@K.asset("airport", "SM_Suitcase_B", **LUGGAGE)
def suitcase_b():
    """Bima's: soft and dark blue, held shut by a strap in brown and cream batik."""
    from kit_fit import quads
    w, d, h, blue = 0.47, 0.27, 0.70, ll.mix("navy", "charcoal", 0.18)
    plan, brown = K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.055, 3), ll.mix("bark_dark", "terracotta", 0.06)
    p = [K.stack("case", plan, [(0.014, 0.066), (0.0, 0.085), (0.0, h - 0.07), (0.010, h - 0.022), (0.040, h)], blue, "LL_Cloth", angle=55)]
    p += [K.slab("pocket", (0.39, 0.050, 0.235), (0, -d / 2 - 0.012, 0.105), K.dim(blue, 1.12), "LL_Cloth", r=0.018), K.slab("pocket", (0.39, 0.040, 0.155), (0, -d / 2 - 0.008, 0.495), K.dim(blue, 1.12), "LL_Cloth", r=0.016)]
    p += [K.decal("zip", K.rrect(-0.165, z, 0.165, z + 0.007, 0), (0, y, 0), STEEL) for z, y in ((0.300, -d / 2 - 0.0385), (0.610, -d / 2 - 0.0295))]
    z0, z1, belt = 0.375, 0.465, K.offset_loop(K.ccw(plan), 0.007)
    p += [K.loft("strap", [[(x, y, a) for x, y in belt], [(x, y, b) for x, y in belt]], c, "LL_Cloth", caps=(False, False), angle=80) for a, b, c in ((z0, z0 + 0.011, CREAM), (z0 + 0.011, z1 - 0.011, brown), (z1 - 0.011, z1, CREAM))]
    items, m, e = [], (z0 + z1) / 2, 0.0085
    faces = [(lambda u, v: (u, -d / 2 - e, v), 5), (lambda u, v: (-u, d / 2 + e, v), 5), (lambda u, v: (w / 2 + e, u, v), 2), (lambda u, v: (-w / 2 - e, -u, v), 2)]
    for q, n in faces:                                # four petals meeting at a point, again and again
        for i in range(n):
            u = (i - (n - 1) / 2) * 0.076
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                at = lambda r, t: q(u + r * math.cos(a + t), m + r * math.sin(a + t))
                items.append(((at(0.006, 0), at(0.024, -0.38), at(0.040, 0), at(0.024, 0.38)), ll.mix(CREAM, "timber", 0.18)))
            if i:
                c = u - 0.038
                items.append(((q(c, m - 0.006), q(c + 0.006, m), q(c, m + 0.006), q(c - 0.006, m)), "timber"))
    p += [K.clean(quads("batik", items)), K.slab("buckle", (0.060, 0.016, 0.100), (0.115, -d / 2 - 0.012, z0 - 0.005), DARK, "LL_Gloss", r=0)]
    p += [q for x in (-1, 1) for q in spinner(x * (w / 2 - 0.05), d / 2 - 0.045, 0.036, 0.030, 0.085)] + [K.slab("foot", (0.05, 0.035, 0.07), (x * (w / 2 - 0.07), -d / 2 + 0.05, 0), DARK, r=0) for x in (-1, 1)]
    p += [grip(0.085, 0.0, h, 0.012, 0.030), K.slab("pull", (0.17, 0.030, 0.016), (0, d / 2 - 0.05, h - 0.004), DARK, r=0)]
    return packed("SM_Suitcase_B", p, h)


@K.asset("airport", "SM_Suitcase_C", **LUGGAGE)
def suitcase_c():
    """A small coral case that fits over your seat."""
    w, d, h = 0.37, 0.22, 0.54
    bars = [(-0.125, z, 0.125, z + 0.036) for z in (0.140, 0.205, 0.270, 0.335, 0.400)]
    p = hard_case(w, d, h, "coral", bars, ll.mix("coral", "charcoal", 0.55), 0.06, 0.062)
    tag = K.double(K.decal("tag", K.round_poly([(-0.022, -0.085), (0.022, -0.085), (0.022, -0.020), (0.0, 0.0), (-0.022, -0.020)], 0.006, 1), (0, 0, 0), CREAM))
    p += [K.place(tag, (0.045, -d / 2 - 0.010, h + 0.012), (0, 14, 0)), ll.tube("loop", [(0.045, -d / 2 - 0.009, h + 0.010), (0.035, -0.045, h + 0.024), (0.035, -0.01, h + 0.032)], 0.004, "loop_green", sides=3, caps=False)]
    return packed("SM_Suitcase_C", p, h)


@K.asset("airport", "SM_Suitcase_D", **LUGGAGE)
def suitcase_d():
    """Somebody's grandfather's: brown leather, two straps, and a sticker from everywhere it's been."""
    w, d, h, hide, strap, brass = 0.64, 0.21, 0.47, ll.mix("bark", "terracotta", 0.10), ll.mix("bark_dark", "charcoal", 0.15), ll.mix("orange", "sun", 0.45)
    loop = K.rrect(-w / 2, 0.066, w / 2, h, 0.040, 2)
    p = [K.plate("case", loop, -d / 2, d / 2, hide, r=0.028, seg=2, rot=(90, 0, 0)), seam(loop, -0.02, strap, 0.006, 0.002)]
    for s in (-1, 1):
        for x in (-1, 1):
            for z, up in ((0.066 + 0.020, 1), (h - 0.020, -1)):
                q = [(x * (w / 2 - 0.020 - a), z + up * b) for a, b in ((0.0, 0.012), (0.012, 0.0), (0.085, 0.0), (0.066, 0.045), (0.045, 0.066), (0.0, 0.085))]
                p.append(K.place(K.decal("corner", q, (0, -d / 2 - 0.0015, 0), strap), (0, 0, 0), (0, 0, 0 if s < 0 else 180)))
    for x in (-0.175, 0.175):
        path = [(-d / 2 - 0.005, 0.070), (-d / 2 - 0.005, h - 0.030), (-d / 2 + 0.003, h - 0.003), (-d / 2 + 0.030, h + 0.005), (d / 2 - 0.030, h + 0.005), (d / 2 - 0.003, h - 0.003), (d / 2 + 0.005, h - 0.030), (d / 2 + 0.005, 0.070)]
        vs = [(x + e * 0.021, y, z) for y, z in path for e in (-1, 1)]
        p += [ll.mesh("strap", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(7)], strap), K.ribbon("buckle", K.rrect(x - 0.030, 0.375, x + 0.030, 0.415, 0), 0.009, (0, -d / 2 - 0.0085, 0), brass, closed=True, mat="LL_Metal")]
    l = A.Layers(0.0008)
    put = lambda pts, x, z, t=0.0: [(x + a * math.cos(t) - b * math.sin(t), z + a * math.sin(t) + b * math.cos(t)) for a, b in pts]
    l.add(K.circle(0.052, 12, (-0.075, 0.300)), "sky").add(K.circle(0.024, 9, (-0.068, 0.306)), "loop_yellow").add(put([(-0.050, -0.012), (-0.040, -0.034), (0.0, -0.051), (0.040, -0.034), (0.050, -0.012), (0.012, -0.022)], -0.075, 0.300), "sea")
    l.add(put(K.rrect(-0.050, -0.040, 0.050, 0.040, 0.008, 1), 0.070, 0.335, 0.16), CREAM).add(put([(-0.042, -0.030), (0.042, -0.030), (0.010, 0.026)], 0.070, 0.335, 0.16), "teal").add(put([(-0.002, 0.005), (0.021, 0.005), (0.010, 0.026)], 0.070, 0.335, 0.16), "white")
    l.add(put([(0, -0.040), (0.040, 0.004), (0.036, 0.028), (0.018, 0.034), (0, 0.018), (-0.018, 0.034), (-0.036, 0.028), (-0.040, 0.004)], 0.258, 0.205, -0.2), "magenta")
    l.add(A.star(0.046, 5, 0.48, (-0.255, 0.330), 0.2), "loop_yellow", same=True)
    l.add(put(K.rrect(-0.055, -0.036, 0.055, 0.036, 0.006, 1), 0.010, 0.180, -0.12), "loop_green").add(put([(-0.034, -0.014), (0.034, -0.014), (0.022, -0.026), (-0.022, -0.026)], 0.010, 0.180, -0.12), CREAM).add(put([(-0.004, -0.010), (0.028, -0.010), (-0.004, 0.028)], 0.010, 0.180, -0.12), "coral", same=True)
    l.add(K.circle(0.042, 11, (-0.255, 0.175)), CREAM).add(A.leaf(0.066, 0.034, (-0.272, 0.146), 0.55, 4), "leaf")
    p.append(K.place(l.join("stickers"), (0, -d / 2 - 0.0012, 0)))
    b = A.Layers(0.0008)
    b.add(K.circle(0.050, 12, (0.02, 0.27)), "coral").add(A.star(0.034, 5, 0.48, (0.02, 0.27)), CREAM).add(put(K.rrect(-0.05, -0.032, 0.05, 0.032, 0.006, 1), -0.255, 0.31, 0.2), "sea", same=True)
    p.append(K.place(b.join("stickers"), (0, d / 2 + 0.0012, 0), (0, 0, 180)))
    p += [q for x in (-1, 1) for q in spinner(x * (w / 2 - 0.07), d / 2 - 0.045, 0.032, 0.026, 0.075)] + [K.slab("foot", (0.045, 0.035, 0.07), (x * (w / 2 - 0.07), -d / 2 + 0.04, 0), strap, r=0) for x in (-1, 1)]
    p += [grip(0.080, 0.0, h, 0.014, 0.040, strap, "LL_Paint")] + [K.slab("ring", (0.024, 0.040, 0.014), (x * 0.080, 0, h - 0.002), brass, "LL_Metal", r=0) for x in (-1, 1)]
    return packed("SM_Suitcase_D", p, h)


@K.asset("airport", "SM_Trolley", **LUGGAGE)
def trolley():
    """A luggage trolley. Whoever pushes it stands at the back (+Y)."""
    metal = ll.mix("steel", "white", 0.2)
    p = [K.pipe("rail", [(s * 0.27, 0.54, 0.97), (s * 0.27, 0.38, 0.17), (s * 0.19, -0.50, 0.17)], 0.015, metal, "LL_Metal", 6, bend=0.10, seg=2) for s in (1, -1)]
    p += [K.slab("bed", (0.44, 0.84, 0.016), (0, -0.05, 0.172), GRIP, r=0), K.pipe("lip", [(-0.19, -0.49, 0.17), (-0.18, -0.52, 0.27), (0.18, -0.52, 0.27), (0.19, -0.49, 0.17)], 0.013, YELLOW, "LL_Gloss", 5, caps=False)]
    p += [K.decal("slat", K.rrect(-0.20, y, 0.20, y + 0.035, 0), (0, 0, 0.1895), metal, (0, 0, 0)) for y in (-0.38, -0.24, -0.10, 0.04, 0.18)]
    p += [ll.tube("push", [(-0.31, 0.55, 0.99), (0.31, 0.55, 0.99)], 0.021, GREEN, "LL_Gloss", sides=7), ll.tube("brake", [(-0.24, 0.57, 0.945), (0.24, 0.57, 0.945)], 0.009, "coral", "LL_Gloss", sides=4)]
    # a board across the back with a leaf on it, and a basket for small things
    board = [K.slab("board", (0.47, 0.022, 0.38), (0, 0, 0), CREAM, "LL_Gloss", r=0.008)]
    for turn in (0, 180):
        l = A.Layers(0.001)
        l.add(K.rrect(-0.225, 0.02, 0.225, 0.095, 0), GREEN).add(A.leaf(0.21, 0.105, (-0.055, 0.125), 0.62, 5), "leaf").add(A.leaf(0.17, 0.085, (0.015, 0.125), 1.15, 5), "leaf_light", same=True)
        board.append(K.place(l.join("print"), (0, -0.011 if not turn else 0.011, 0), (0, 0, turn)))
    p.append(K.place(ll.join("board", board), (0, 0.415, 0.30), (-11, 0, 0)))
    p.append(K.place(K.stack("basket", K.rrect(-0.22, -0.085, 0.22, 0.085, 0.025, 1), [(0.025, 0), (0.0, 0.012), (0.0, 0.125), (0.010, 0.125), (0.022, 0.02)], GREEN, "LL_Gloss", angle=35), (0, 0.395, 0.76)))
    for s in (1, -1):
        p += [K.slab("fork", (0.03, 0.05, 0.12), (s * 0.225, 0.33, 0.06), metal, r=0), castor(0.085, 0.038, s * 0.262, 0.33, sides=9), K.slab("fork", (0.03, 0.04, 0.10), (s * 0.115, -0.42, 0.07), metal, r=0), castor(0.060, 0.032, s * 0.150, -0.42, sides=8)]
    return done("SM_Trolley", p, 1.0, 0.86, 1.04, reach=0.25, floor=0.38)


@K.asset("airport", "SM_RiceCookerBox", **LUGGAGE)
def rice_cooker_box():
    """The most important thing anyone brings to a new hostel room, tied with string so it can be carried."""
    w, d, h, card = 0.38, 0.35, 0.33, ll.mix("timber", "cream", 0.38)
    p = [K.slab("box", (w, d, h), (0, 0, 0), card, r=0.006), K.decal("tape", K.rrect(-w / 2 + 0.01, -0.026, w / 2 - 0.01, 0.026, 0), (0, 0, h + 0.0008), ll.mix(card, "white", 0.45), (0, 0, 0))]
    for turn, y in ((0, -d / 2), (90, -w / 2)):       # the picture, on the front and on one side
        l = A.Layers(0.0010)
        l.add(K.rrect(-0.145, 0.030, 0.145, h - 0.030, 0.020, 2), GREEN).add(K.round_poly([(-0.085, 0.070), (0.085, 0.070), (0.098, 0.165), (-0.098, 0.165)], 0.024, 2), CREAM)
        for s in (1, -1):                             # its two handles
            l.add([(s * 0.092, 0.118), (s * 0.122, 0.126), (s * 0.122, 0.142), (s * 0.094, 0.146)], DARK, same=s < 0)
        l.add([(0.100 * math.cos(a), 0.160 + 0.056 * math.sin(a)) for a in (math.pi * k / 7 for k in range(8))], "coral").add(K.rrect(-0.020, 0.214, 0.020, 0.232, 0.007, 1), CREAM, same=True)
        l.add(K.rrect(-0.030, 0.090, 0.030, 0.118, 0.010, 1), DARK).add(K.circle(0.008, 6, (0, 0.104)), AMBER)
        for x in (-0.050, 0.0, 0.050):
            l.line([(x, 0.246), (x + 0.010, 0.258), (x, 0.270), (x + 0.008, 0.284)], 0.008, "mint", same=x > -0.05)
        p.append(K.place(K.place(l.join("picture"), (0, y - 0.0005, 0)), (0, 0, 0), (0, 0, turn)))
    twine, e = ll.mix("cream", "timber", 0.25), 0.004
    for turn, half in ((0, d / 2), (90, w / 2)):
        ring_ = [(0, -half - e, -0.001), (0, -half - e, h - 0.004), (0, -half + 0.006, h + e), (0, half - 0.006, h + e), (0, half + e, h - 0.004), (0, half + e, -0.001)]
        p.append(K.place(ll.tube("string", ring_, 0.0045, twine, sides=4, caps=False), (0, 0, 0), (0, 0, turn)))
    for s in (1, -1):                                 # a bow on top
        p.append(ll.tube("string", [(0, 0, h + 0.008), (s * 0.035, -0.022, h + 0.030), (s * 0.070, -0.018, h + 0.026), (s * 0.062, 0.010, h + 0.014), (0, 0, h + 0.008)], 0.0045, twine, sides=3, caps=False))
        p.append(ll.tube("string", [(0, 0, h + 0.008), (s * 0.030, -0.040, h + 0.010), (s * 0.052, -0.075, h + 0.006)], 0.0045, twine, sides=3))
    return packed("SM_RiceCookerBox", p, h)


if __name__ == "__main__":
    import kit_airport_hall  # noqa: F401  (the arrivals hall, and web/src/arrivals.json)
    K.run("airport")
