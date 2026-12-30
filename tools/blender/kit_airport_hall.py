"""The arrivals hall: one long room where the story lands, open to the front like a stage. Registered by kit_airport.py.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_airport.py -- ArrivalsHall [--look]

42 m wide, 15 m deep and 6 m high, with its floor at z = 0. From left to right: immigration, the luggage belt, the way out.
Building it also writes web/src/arrivals.json, which tells the game where people stand and what moves. --look takes
pictures through the cameras in that file, with stand-ins 1.6 m tall.
"""
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bpy
import kit_art as A
import kit_fit as F
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from kit_airport import CREAM, DARK, FRIT, GREEN, GRIP, RUBBER, STEEL, WARM, YELLOW, beam
from kit_trees import frond, nest_fern
from mathutils import Vector

W, D, H = 42.0, 15.0, 6.0
X, Y = W / 2, D / 2
TIMBER, TEAK = ll.mix("timber", "cream", 0.14), ll.mix("timber_dark", "terracotta", 0.18)
STONE, PLASTER = ll.mix("cream", "concrete", 0.42), ll.mix("cream", "white", 0.35)
CLEAR = ll.mix("sky", "white", 0.45)
ORCHID, PALE = ("magenta", ll.mix("magenta", "lilac", 0.45), ll.mix("magenta", "pink", 0.4)), ("white", ll.mix("white", "pink", 0.25), ll.mix("white", "leaf_yellow", 0.12))

# where things are, in the room: x to the viewer's right, y away from the viewer
ROW, TURN, PITCH = (-13.4, 1.1), -14.0, 1.35          # the middle of the row of lanes, how far it's turned, and lane to lane
BELT, BEND, STRAIGHT, BELT_Z = (0.0, 1.55), 1.6, 3.25, 0.43      # the belt's middle; its centre line is two straights and two half circles
WALL, DOOR, LEAF = 2.1, 14.4, 1.60                    # the partition's y, the middle of its doors and the width of each


def at(place, turn, x, y):
    """A point given in something's own space, in the room."""
    a = math.radians(turn)
    return place[0] + x * math.cos(a) - y * math.sin(a), place[1] + x * math.sin(a) + y * math.cos(a)


class Hall:
    """Collects the room's pieces: what's solid, what's clear, what moves, and the footprints that shade the floor."""

    def __init__(self):
        self.solid, self.clear, self.moving, self.feet, self.rng = [], [], [], [], random.Random(7)

    def add(self, *objs, place=(0, 0), turn=0.0, foot=None):
        flat = []
        for o in objs:
            flat += o if isinstance(o, (list, tuple)) else [o]
        for o in flat:
            K.place(o, (place[0], place[1], 0), (0, 0, turn))
            (self.clear if o.data.materials[0].name == "LL_GlassClear" else self.solid).append(o)
        if foot:
            self.feet.append([at(place, turn, *p) for p in K.ccw(foot)])

    def part(self, name, objs, pivot, place=(0, 0), turn=0.0):
        """Something that moves: pivot is its hinge or slide."""
        for o in objs:
            K.place(o, (place[0], place[1], 0), (0, 0, turn))
        self.moving.append(K.pivot(ll.join(name, objs), (*at(place, turn, *pivot[:2]), pivot[2]), name))

    def screen(self, name, w, h, spot, tilt=0.0, turn=0.0, place=(0, 0), color=ll.mix(GREEN, "charcoal", 0.6)):
        self.moving.append(K.screen(name, w, h, (*at(place, turn, *spot[:2]), spot[2]), (tilt, 0, turn), color))


def pane(outline, spot=(0, 0, 0), rot=(90, 0, 0)):
    """Clear glass, seen from both sides."""
    return K.double(K.decal("pane", outline, spot, CLEAR, rot, "LL_GlassClear"))


# ---------------------------------------------------------------- plants

def orchids(spots, tones, rng, size=0.074):
    """Sprays of orchids: strap leaves at the foot, an arching stem, and flowers that open along its last half."""
    vs, fs, cols, sway, stems = [], [], [], [], []
    for x, y, z, h in spots:
        a = rng.uniform(0, math.tau)
        for k in range(4):
            K.blade(vs, fs, cols, sway, (x, y, z), a + k * 1.7, h * rng.uniform(0.42, 0.55), 0.06, math.radians(rng.uniform(42, 66)), math.radians(75), ("leaf_dark", "leaf"), segs=3, wide_at=0.5)
        d, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        reach = h * rng.uniform(0.34, 0.52)
        path = [Vector((x, y, z)) + d * reach * t ** 2 + Vector((0, 0, h * (1.62 * t - 0.62 * t ** 2.6))) for t in (0, 0.3, 0.55, 0.78, 1.0)]
        stems.append(ll.tube("stem", path, [0.011, 0.010, 0.009, 0.007, 0.004], ll.mix("leaf", "leaf_yellow", 0.3), "LL_Leaf", sides=3, caps=False))
        tone = rng.choice(tones)
        for k in range(8):
            t = 0.40 + 0.60 * k / 7
            i = min(3, int(t * 4))
            c = path[i].lerp(path[i + 1], t * 4 - i) + side * (0.06 if k % 2 else -0.06) - Vector((0, 0, 0.012))
            n = (d * 0.45 + side * (0.8 if k % 2 else -0.8) + Vector((0, -0.7, 0.25))).normalized()   # they turn towards the viewer
            e1 = n.cross(Vector((0, 0, 1))).normalized()
            e2, r, b = e1.cross(n), size * (1.15 - 0.45 * t), len(vs)
            vs.append(c + n * r * 0.35)
            cols.append(ll.mix(tone, "loop_yellow", 0.55) if k % 3 else ll.mix(tone, "plum", 0.6))
            for j in range(10):
                u, f = math.pi / 2 + j * math.tau / 10, r * (1.25 if j % 2 == 0 else 0.62)
                vs.append(c + (e1 * math.cos(u) + e2 * math.sin(u)) * f)
                cols.append(K.dim(tone, 1.08 if j % 2 == 0 else 0.86))
            fs += [(b, b + 1 + j, b + 1 + (j + 1) % 10) for j in range(10)]
            sway += [0.5] * 11
    return [K.leaf_object("orchids", vs, fs, cols, sway, soften=0.45)] + stems


def ferns(spots, rng, size=0.55):
    return [F.tuft(p, 11, size * rng.uniform(0.85, 1.15), size * 0.17, ("leaf_dark", ll.mix("leaf", "leaf_light", rng.uniform(0.3, 0.8))), rng.randrange(999), (38, 78), (70, 120), 0.03, segs=3, wide_at=0.35, sway=0.5) for p in spots]


def palm(spot, tall, fronds=11, seed=1, reach=1.0):
    """A slender potted palm: several thin canes and arching feather leaves."""
    rng, out, canes = random.Random(seed), ([], [], [], [], []), []
    x, y, z = spot
    for i in range(3):
        a = i * 2.1 + seed
        foot, head = Vector((x + 0.07 * math.cos(a), y + 0.07 * math.sin(a), z)), Vector((x + 0.17 * math.cos(a), y + 0.17 * math.sin(a), z + tall * (0.50, 0.40, 0.30)[i]))
        canes.append(ll.tube("cane", [foot, foot.lerp(head, 0.5) + Vector((0.02, 0, 0)), head], [0.030, 0.026, 0.022], ll.mix("leaf", "leaf_yellow", 0.35), "LL_Gloss", sides=6, caps=False))
        n = (fronds + 2 - i) // 3
        for k in range(n):
            t = k / max(1, n - 1)
            frond(out, head, a + k * 2.4, math.radians(28 + 52 * t), reach * tall * rng.uniform(0.40, 0.50), math.radians(95 - 35 * t), 0.36 * reach, 9, ("leaf_dark", ll.mix("leaf", "leaf_light", 0.45)), fall=0.45, segs=4, rib=0.012)
    vs, fs, cols, sway, ribs = out
    return canes + [K.leaf_object("fronds", vs, fs, [tuple(np.clip(c, 0, 1)) for c in cols], [s * 0.5 for s in sway], soften=0.4)] + [ll.tube("rib", pts, rad, "leaf", "LL_Leaf", sides=3, caps=False) for pts, rad in ribs]


def pot(r, h, color, spot=(0, 0)):
    """A glazed pot, round like a water jar."""
    return K.lathe("pot", [(r * 0.62, 0), (r * 0.78, h * 0.10), (r, h * 0.52), (r * 0.94, h * 0.86), (r * 0.99, h * 0.93), (r * 0.99, h), (r * 0.86, h), (0, h * 0.93)], (*spot, 0), color, "LL_Gloss", sides=16, colors=[color] * 5 + [ll.mix(color, "white", 0.15), "bark_dark"])


def planter(hall, place, turn, w, seed, tones=ORCHID, d=0.62, h=0.46, tall=0.72, color=PLASTER):
    """A long trough of ferns and orchids."""
    rng = random.Random(seed)
    plan = K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.20, 3)
    tub = K.stack("tub", plan, [(0.045, 0), (0.045, 0.06), (0.0, 0.07), (0.0, h - 0.03), (0.025, h), (0.060, h), (0.065, h - 0.05)], color, angle=40, colors=[DARK, DARK, color, color, TIMBER, "bark_dark"])
    K.slice_at(tub, "x", [-w / 2 + 0.5 + k for k in range(int(w))])
    n = max(3, round(w / 0.42))
    row = [(-w / 2 + 0.25 + (w - 0.5) * k / (n - 1), rng.uniform(-0.10, 0.10), h - 0.05) for k in range(n)]
    hall.add(tub, ferns(row[::2], rng, 0.50), orchids([(*p, tall * rng.uniform(0.85, 1.15)) for p in row[1::2] + row[::3]], tones, rng), place=place, turn=turn, foot=plan)


def bench(hall, place, turn, w=2.0):
    """A timber bench without a back, so people can sit facing either way."""
    p = [K.slab("slat", (w, 0.105, 0.045), (0, -0.19 + 0.127 * k, 0.405), K.vary(TIMBER, 0.05, hall.rng), r=0.010) for k in range(4)]
    for x in (-w / 2 + 0.28, w / 2 - 0.28):
        p += [beam((x, -0.21, 0.385), (x, 0.21, 0.385), 0.06, 0.04, GREEN, "LL_Gloss"), beam((x, -0.17, 0.0), (x, -0.13, 0.37), 0.06, 0.05, GREEN, "LL_Gloss", (0, 1, 0)), beam((x, 0.17, 0.0), (x, 0.13, 0.37), 0.06, 0.05, GREEN, "LL_Gloss", (0, 1, 0))]
    hall.add(p, place=place, turn=turn, foot=K.rrect(-w / 2, -0.24, w / 2, 0.24, 0))


# ---------------------------------------------------------------- the room itself

class Level(S.Skin):
    """The floor, drawn as (x, y)."""

    def point(self, s, v):
        return Vector((s, v, 0))

    def frame(self, s, v, e=0):
        return Vector((s, v, 0)), Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))


def leaf_shape(x, y, way, length, width, bend, n=7):
    """A long leaf that curves as it grows. Returns its outline and one half of it."""
    p, a, mid = Vector((x, y)), way, []
    for i in range(n + 1):
        w = width / 2 * math.sin(math.pi * min(1, (i / n) ** 0.8)) if 0 < i < n else 0
        mid.append((p.copy(), Vector((-math.sin(a), math.cos(a))) * w))
        p = p + Vector((math.cos(a), math.sin(a))) * length / n
        a += bend / n
    left, right, spine = [tuple(c + s) for c, s in mid], [tuple(c - s) for c, s in mid], [tuple(c) for c, _ in mid]
    return K.ccw(right + left[-2:0:-1]), K.ccw(spine + left[-2:0:-1])


def band(path, w):
    return K.offset_loop(path, w / 2, False) + K.offset_loop(path, -w / 2, False)[::-1]


def vine(points, rng, size, gap, tones, stem, lean=0.72):
    """Leaves growing on both sides of a winding stem, as floor regions."""
    line, far, side = [Vector(p) for p in K.spline(points, 7)], 0.0, 1
    out = [(band(line, 0.07), stem)]
    for a, b in zip(line, line[1:]):
        far += (b - a).length
        if far > gap:
            far, side = 0.0, -side
            way = math.atan2((b - a).y, (b - a).x)
            L, tone = size * rng.uniform(0.80, 1.15), rng.choice(tones)
            whole, half = leaf_shape(a.x, a.y, way + side * lean, L, L * rng.uniform(0.34, 0.42), -side * rng.uniform(0.5, 0.95))
            out += [(whole, tone), (half, ll.mix(tone, "white", 0.13))]
    return out


def floor(hall):
    """A carpet of flowing leaves with a pale stone path winding through it, the way the story goes."""
    rng = random.Random(12)
    base, brass = ll.mix(GREEN, "sage", 0.66), ll.mix("timber", "sun", 0.25)
    deep, fresh, coral, pale = ll.mix(GREEN, "leaf_dark", 0.30), ll.mix("leaf_light", "sage", 0.45), ll.mix("coral", "cream", 0.12), ll.mix("cream", "sage", 0.12)
    greens, bright = (deep, fresh, deep, pale), (coral, deep, pale, fresh, coral)
    regions = vine([(-22, -6.3), (-17, -5.2), (-12, -6.0), (-7, -5.0), (-2, -5.7), (3, -4.9), (8, -5.9), (13, -5.2), (18, -6.1), (22, -5.4)], rng, 2.1, 1.02, bright, deep)
    regions += vine([(-22, -2.3), (-18.5, -1.8), (-15, -3.1), (-11.5, -2.4), (-8.6, -3.3)], rng, 1.7, 0.92, greens, deep)
    regions += vine([(6.5, -3.0), (9.5, -2.2), (12.0, -3.0), (15.5, -2.2), (18.5, -2.9), (22, -2.0)], rng, 1.7, 0.92, bright, deep)
    regions += vine([(-22, 6.9), (-15, 6.3), (-8, 6.8), (-2, 6.2), (4, 6.8), (9.4, 6.4)], rng, 1.4, 1.0, greens, deep)
    for x, y, a, L, tone in ((-19.6, -4.3, 0.5, 1.0, coral), (-17.2, -3.9, 2.6, 0.8, pale), (-8.2, -4.3, 0.9, 1.0, coral), (-6.9, -3.6, 2.4, 0.8, fresh), (-4.2, -4.3, 0.2, 0.9, pale), (1.2, -4.0, 2.9, 0.8, coral), (4.6, -3.6, 0.6, 1.0, fresh), (7.9, -4.3, 2.2, 0.8, pale), (-19.8, 2.4, 0.4, 0.9, pale), (-6.0, 4.6, 0.3, 1.0, coral), (-4.3, 5.5, 2.7, 0.8, pale), (2.6, 5.2, 0.4, 1.0, coral), (4.0, 4.6, 2.5, 0.8, fresh), (6.6, 5.6, 0.8, 0.8, pale), (16.6, -4.0, 0.7, 0.9, pale), (19.8, -4.1, 2.5, 1.0, fresh)):
        whole, half = leaf_shape(x, y, a, L, L * 0.38, 0.6)      # loose leaves where the vines don't reach
        regions += [(whole, tone), (half, ll.mix(tone, "white", 0.13))]
    way = K.spline([(-23, 5.0), (-16.5, 4.9), (-11.4, 4.3), (-7.9, 1.8), (-5.2, -1.2), (0, -2.0), (5.2, -1.2), (7.3, 2.0), (9.6, 4.6), (DOOR, 4.9), (23, 4.9)], 5)
    out = K.spline([(DOOR, 5.0), (DOOR, 1.5), (13.9, -1.6), (12.9, -4.6), (12.4, -8.4)], 5)
    lanes = [at(ROW, TURN, x, y) for x, y in K.rrect(-3.80, -1.75, 3.80, 1.95, 0.4, 3)]
    for wide, tone in ((0.07, brass), (0.0, STONE)):
        regions += [(band(way, 2.5 + 2 * wide), tone), (band(out, 3.3 + 2 * wide), tone), (K.offset_loop(lanes, wide), tone)]
    for path, w in ((way, 2.5), (out, 3.3)):          # each slab of stone is its own slightly different tone
        a, b = K.offset_loop(path, w / 2, False), K.offset_loop(path, -w / 2, False)
        regions += [([a[i], a[i + 1], b[i + 1], b[i]], K.vary(STONE, 0.035, rng)) for i in range(len(path) - 1)]
    regions.append(([at(ROW, TURN, *p) for p in ((-3.5, -2.12), (3.5, -2.12), (3.5, -2.02), (-3.5, -2.02))], YELLOW))
    for foot in hall.feet:                            # points close round everything that stands here keep its shade close to it
        regions += [(K.offset_loop(foot, 0.015), None), (K.offset_loop(foot, 0.22), None)]
    hall.add(Level().sheet("floor", [(-X, -Y), (X, -Y), (X, Y + 0.10), (-X, Y + 0.10)], (), regions, [-X + 1.5 * k for k in range(1, 28)], [-Y + 1.5 * k for k in range(1, 10)], color=base))


def shell(hall):
    """Walls, ceiling and the wall of windows. The panes are left out: planes are parked just outside."""
    t, up, rng = 0.22, 0.36, hall.rng
    for s in (-1, 1):
        wall = K.slab("wall", (t, D + 0.24, H + up + 0.30), (s * (X + t / 2), 0.12, -0.30), PLASTER, r=0)
        K.slice_at(wall, "z", (0.02, 0.35, 1.2, 3.5, 5.6))
        K.slice_at(wall, "y", (-5, -2.5, 0, 2.5, 5, 7.2))
        ll.paint(wall, CREAM, where=lambda c, n: n.y < -0.9 or n.x * s > 0.9)
        battens = [K.slab("batten", (0.035, 0.20, 1.36), (s * (X - 0.018), -Y + D * (k + 0.5) / 42, 0.06), K.vary(TIMBER, 0.05, rng), r=0) for k in range(42)]      # up to shoulder height
        hall.add(wall, [S.drop(o, lambda c, m: abs(m.z) > 0.9 or m.x * s > 0.9) for o in battens], K.slab("rail", (0.06, D, 0.07), (s * (X - 0.03), 0, 1.42), TIMBER, r=0), K.slab("skirt", (0.05, D, 0.09), (s * (X - 0.025), 0, 0), TEAK, r=0))
    # the ceiling: three smooth bands with a line of light in each, and timber slats between them
    lid = K.slab("lid", (W + 2 * t, D + 0.24, up), (0, 0.12, H), PLASTER, r=0)
    K.slice_at(lid, "x", [-X + 3 * k for k in range(1, 14)])
    K.slice_at(lid, "y", (-5.35, -3.85, -0.75, 0.75, 3.85, 5.35))
    ll.paint(lid, CREAM, where=lambda c, n: n.y < -0.9)
    hall.add(lid, K.slab("edge", (W + 2 * t, 0.06, 0.05), (0, -Y - 0.03, H + 0.02), YELLOW, r=0))
    for y in (-4.6, 0.0, 4.6):
        hall.add([K.decal("light", K.rrect(-2.65, -0.13, 2.65, 0.13, 0.13, 2), (-X + 6 * (k + 0.5), y, H - 0.012), WARM, (180, 0, 0), "LL_Emit") for k in range(7)], [beam((-X, y + s * 0.75, H - 0.09), (X, y + s * 0.75, H - 0.09), 0.05, 0.18, TIMBER) for s in (1, -1)])
    vs, fs, cs, n = [], [], [], 84
    for k in range(n):
        x, tone, w, z = -X + W * (k + 0.5) / n, K.vary(TIMBER, 0.06, rng), 0.045, H - 0.17
        for y0, y1 in ((-Y, -5.35), (-3.85, -0.75), (0.75, 3.85), (5.35, Y)):
            b = len(vs)
            vs += [(x - w, y0, H), (x - w, y1, H), (x - w, y0, z), (x - w, y1, z), (x + w, y0, z), (x + w, y1, z), (x + w, y0, H), (x + w, y1, H)]
            fs += [(b, b + 1, b + 3, b + 2), (b + 2, b + 3, b + 5, b + 4), (b + 4, b + 5, b + 7, b + 6), (b, b + 2, b + 4, b + 6)]
            cs += [tone] * 4
    slats = ll.mesh("slats", vs, fs, "white")
    paint = slats.data.color_attributes["Color"]
    for p, c in zip(slats.data.polygons, cs):
        for li in p.loop_indices:
            paint.data[li].color = (*c, 1)
    hall.add(slats)
    # under the floor: a cut edge, like a museum model's
    hall.add(K.slab("base", (W + 2 * t, D + 0.24, 0.28), (0, 0.12, -0.30), STONE, r=0), K.slab("edge", (W + 2 * t, 0.05, 0.05), (0, -Y - 0.025, -0.12), YELLOW, r=0))
    # the wall of windows: slim timber posts that spread into arches, a low sill and a handrail
    hall.add(K.slab("sill", (W, 0.36, 0.30), (0, Y - 0.06, 0), STONE, r=0), K.slab("sill_top", (W, 0.42, 0.04), (0, Y - 0.08, 0.30), TIMBER, r=0.012), K.decal("grille", K.rrect(-X, 0.06, X, 0.20, 0), (0, Y - 0.242, 0), K.dim(STONE, 0.55)), beam((-X, Y, H - 0.10), (X, Y, H - 0.10), 0.20, 0.20, TIMBER))
    hall.add(ll.tube("handrail", [(-X, Y - 0.24, 1.0), (X, Y - 0.24, 1.0)], 0.032, TIMBER, "LL_Gloss", sides=8, caps=False))
    for i in range(15):
        x = -X + 3.0 * i
        hall.add(K.slab("post", (0.13, 0.24, H - 0.34), (max(-X + 0.065, min(X - 0.065, x)), Y, 0.34), TIMBER, r=0), beam((x, Y - 0.10, 0.94), (x, Y - 0.25, 0.97), 0.03, 0.05, TEAK))
        for s in (-1, 1):
            if abs(x + s) < X:
                curve = [(s * (0.05 + 1.45 * (1 - math.cos(a))), 4.15 + 1.75 * math.sin(a)) for a in (math.pi / 2 * k / 6 for k in range(7))]
                arch = K.plate("arch", curve + [(0, H - 0.1), (0, 4.15)], -0.05, 0.05, TIMBER, r=0, rot=(90, 0, 0))
                hall.add(S.drop(arch, lambda c, m: m.y > 0.9 or m.z > 0.9 or m.x * s < -0.9), place=(x, Y))
    # a few round columns that open at the top like palms
    prof = [(0.40, 0), (0.40, 0.10), (0.34, 0.12), (0.34, 1.10), (0.35, 1.12), (0.35, 1.18), (0.34, 1.20), (0.33, 3.9), (0.40, 4.7), (0.62, 5.35), (1.10, 5.82), (1.15, 5.9), (1.15, H)]
    for x, y in ((-20.0, 5.4), (-8.3, 5.3), (8.0, 5.3), (20.0, 5.5)):
        hall.add(K.lathe("column", [(min(r, 0.95) if abs(x) > 19 else r, z) for r, z in prof], color=PLASTER, sides=20, angle=35, colors=[TEAK, TEAK, ll.mix("terracotta", "cream", 0.18), TIMBER, TIMBER, TIMBER, PLASTER, PLASTER, PLASTER, PLASTER, TIMBER, TIMBER]), place=(x, y), foot=K.circle(0.40, 14))


# ---------------------------------------------------------------- 1. immigration

HINGE = 0.42                                          # how far through the lane the glass is


def gates(hall):
    """Five lanes in a row: put your passport on the light, look at the camera, and the glass swings open."""
    go, mint, half = {"place": ROW, "turn": TURN}, ll.mix("mint", "teal", 0.30), PITCH / 2
    plan = K.rrect(-0.155, -0.86, 0.155, 0.86, 0.15, 3)
    for k in range(6):
        s = (k - 2.5) * PITCH
        body = K.stack("pillar", plan, [(0.035, 0), (0.035, 0.09), (0.0, 0.11), (0.0, 0.34), (0.0, 0.92), (0.0, 0.97), (0.022, 1.0)], CREAM, "LL_Gloss", (s, 0, 0), colors=[DARK, DARK, GREEN, CREAM, FRIT, FRIT])
        line = K.offset_loop(K.ccw(plan), 0.003)
        arrow = [(s + x, z) for x, z in ((-0.018, 0.56), (0.018, 0.56), (0.018, 0.65), (0.050, 0.65), (0.0, 0.73), (-0.050, 0.65), (-0.018, 0.65))]
        hall.add(body, K.loft("glow", [[(s + x, y, z) for x, y in line] for z in (0.893, 0.917)], mint, "LL_Emit", caps=(False, False)), K.decal("arrow", arrow, (0, -0.864, 0), mint, mat="LL_Emit"), foot=[(s + x, y) for x, y in plan], **go)
    for k in range(5):
        s = (k - 2) * PITCH
        r = s + half                                  # the reader and the screen are on the pillar to your right
        hall.add(K.profile_x("reader", [(-0.66, 0.99), (-0.34, 0.99), (-0.34, 1.12), (-0.66, 1.03)], r - 0.105, r + 0.105, GREEN, "LL_Gloss", r=0.010), K.decal("slot", K.rrect(-0.078, -0.020, 0.078, 0.020, 0.018, 2), (r, -0.50, 1.0795), YELLOW, (15.7, 0, 0), "LL_Emit"),
                 K.slab("neck", (0.06, 0.04, 0.24), (r, -0.085, 0.99), DARK, "LL_Gloss", r=0), K.place(K.slab("case", (0.396, 0.045, 0.30), (0, 0.026, -0.15), DARK, "LL_Gloss", r=0.018), (r, -0.115, 1.33), (-15, 0, 0)), **go)
        hall.screen(f"lane_{k + 1}", 0.36, 0.25, (r, -0.115, 1.33), -15, TURN, ROW)
        eye = K.lathe("eye", [(0.062, 0), (0.062, 0.030), (0.040, 0.044), (0.036, 0.034), (0, 0.034)], (s, 0.055, 2.14), DARK, "LL_Gloss", sides=10, rot=(90, 0, 0), colors=[DARK, DARK, mint, ll.mix("glass", "sea", 0.3)])
        hall.add(K.pipe("arch", [(s - 0.56, 0.08, 0.99), (s - 0.56, 0.08, 2.14), (s + 0.56, 0.08, 2.14), (s + 0.56, 0.08, 0.99)], 0.034, TIMBER, "LL_Gloss", 6, bend=0.26, seg=3), eye, **go)
        for name, m in (("l", -1), ("r", 1)):
            h, tip = s + m * (half - 0.155 - 0.022), s + m * 0.012
            a, b = sorted((h - m * 0.022, tip))
            corner = (0.02, 0.02, 0.02, 0.14) if m > 0 else (0.02, 0.02, 0.14, 0.02)          # the free top corner is round
            leaf = [(x, HINGE, z) for x, z in ((tip, 0.28), (tip, 1.32), (h, 1.32))]
            hall.part(f"gate_{k + 1}_{name}", [pane(K.rrect(a, 0.28, b, 1.32, corner, 3), (0, HINGE, 0)), ll.tube("hinge", [(h, HINGE, 0.20), (h, HINGE, 1.34)], 0.022, STEEL, "LL_Metal", sides=8), K.pipe("edge", leaf, 0.009, mint, "LL_Gloss", 4, bend=0.14, seg=3), K.double(K.decal("mark", A.leaf(0.20, 0.095, ((a + b) / 2, 0.86), -m * 0.35), (0, HINGE, 0), CREAM))], (h, HINGE, 0), ROW, TURN)
    # the long sign, hung from the ceiling with a line of light under it
    hall.add(K.slab("case", (6.30, 0.15, 0.80), (0, -0.33, 2.47), GREEN, "LL_Gloss", r=0.05, seg=2), K.slab("cap", (6.36, 0.21, 0.05), (0, -0.33, 3.27), TIMBER, r=0.012), K.slab("light", (5.9, 0.06, 0.02), (0, -0.33, 2.455), WARM, "LL_Emit", r=0),
             [ll.tube("rod", [(x, -0.33, 3.3), (x, -0.33, H)], 0.022, TIMBER, "LL_Gloss", sides=6, caps=False) for x in (-2.5, 2.5)], **go)
    hall.screen("sign_gates", 6.0, 0.6, (0, -0.4075, 2.87), 0, TURN, ROW)
    # glass closes the row at both ends
    end = 2.5 * PITCH + 0.155
    for a, b in ((-end - 0.40, -end), (end, end + 0.75)):
        hall.add(pane(K.rrect(a, 0.10, b, 1.05, 0.02, 1), (0, 0, 0)), ll.tube("rail", [(a, 0, 1.06), (b, 0, 1.06)], 0.022, TIMBER, "LL_Gloss", sides=6), **go)


def counter(hall):
    """One staffed counter beside the lanes, with a bowl of sweets and a plant that's doing well."""
    go, w, d, clay = {"place": at(ROW, TURN, -5.28, 0.16), "turn": TURN}, 2.3, 0.66, ll.mix("terracotta", "cream", 0.20)
    p = [K.slab("desk", (w, d, 1.02), (0, 0, 0), clay, r=0.03, cuts=(0.08, 0.5)), K.slab("top", (w + 0.18, d + 0.18, 0.055), (0, -0.02, 1.02), TIMBER, r=0.016), K.slab("light", (w - 0.1, 0.02, 0.022), (0, -d / 2 - 0.02, 0.992), WARM, "LL_Emit", r=0)]
    p += [S.drop(K.slab("batten", (0.085, 0.035, 0.82), (-w / 2 + 0.14 + (w - 0.28) * k / 12, -d / 2 - 0.014, 0.12), K.vary(TIMBER, 0.05, hall.rng), r=0), lambda c, n: n.y > 0.9 or abs(n.z) > 0.9) for k in range(13)]
    p += [K.slab("monitor", (0.50, 0.035, 0.31), (-0.25, 0.12, 1.17), DARK, "LL_Gloss", r=0.012), K.slab("stand", (0.07, 0.05, 0.14), (-0.25, 0.14, 1.07), DARK, r=0), K.slab("stand", (0.24, 0.16, 0.014), (-0.25, 0.14, 1.075), DARK, r=0)]
    p += [K.lathe("bowl", [(0.055, 0), (0.115, 0.055), (0.120, 0.065), (0.105, 0.060), (0, 0.045)], (0.35, -0.17, 1.075), "teal", "LL_Gloss", sides=12)]
    p += [ll.sphere("sweet", 0.026, (0.35 + 0.055 * math.cos(k * 2.4), -0.17 + 0.055 * math.sin(k * 2.4), 1.135 + 0.008 * (k % 3)), ("coral", "loop_yellow", "mint", "pink", "orange", "white")[k], "LL_Gloss", detail=1) for k in range(6)]
    p += [A.pot_plant((-0.86, 0.02, 1.075), 0.66, "terracotta", "broad", 4), A.pot_plant((-1.62, -0.05, 0), 1.25, ll.mix("teal", "white", 0.15), "broad", 9)]
    p += [K.lathe("stool", [(0.22, 0), (0.22, 0.02), (0.04, 0.04), (0.04, 0.60), (0.20, 0.62), (0.21, 0.70), (0, 0.71)], (-0.25, 0.90, 0), DARK, "LL_Cloth", sides=12)]
    hall.add(p, foot=K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0), **go)


# ---------------------------------------------------------------- 2. the luggage belt

RUN, CHUTE = 4 * STRAIGHT + math.tau * BEND, -2.35    # once round the belt, and where along the back the cases come out


def track(s, out=0.0):
    """A point s metres round the belt, out metres outside its centre line. It runs left along the back and right along the front."""
    s, long, bend, r = s % RUN, 2 * STRAIGHT, math.pi * BEND, BEND + out
    if s < long:
        x, y = STRAIGHT - s, r
    elif s < long + bend:
        a = math.pi / 2 + (s - long) / BEND
        x, y = -STRAIGHT + r * math.cos(a), r * math.sin(a)
    elif s < 2 * long + bend:
        x, y = -STRAIGHT + s - long - bend, -r
    else:
        a = (s - 2 * long - bend) / BEND - math.pi / 2
        x, y = STRAIGHT + r * math.cos(a), r * math.sin(a)
    return BELT[0] + x, BELT[1] + y


def belt(hall):
    """An oval of dark overlapping plates round an island of plants."""
    rng, z = hall.rng, BELT_Z
    long, bend = 2 * STRAIGHT, math.pi * BEND
    stops = [long * k / 6 for k in range(6)] + [long + bend * k / 12 for k in range(12)] + [long + bend + long * k / 6 for k in range(6)] + [2 * long + bend + bend * k / 12 for k in range(12)]
    ring = lambda out, h: [(*track(s, out), h) for s in stops]
    outer = K.loft("surround", [ring(o, h) for o, h in ((0.64, 0.0), (0.64, 0.09), (0.69, 0.11), (0.70, 0.35), (0.665, 0.435), (0.575, 0.475), (0.485, 0.470), (0.46, 0.38))], CREAM, "LL_Gloss", caps=(False, False), angle=50)
    ll.paint(outer, DARK, where=lambda c, n: c.z < 0.105)
    ll.paint(outer, GREEN, where=lambda c, n: 0.105 < c.z < 0.30)
    hall.add(outer, K.loft("line", [ring(0.704, h) for h in (0.300, 0.335)], YELLOW, "LL_Gloss", caps=(False, False)), foot=[track(s, 0.66) for s in stops])
    inner = K.loft("island", [ring(-o, h) for o, h in ((0.46, 0.38), (0.485, 0.470), (0.56, 0.475), (0.60, 0.60), (0.64, 0.625), (0.76, 0.625), (0.78, 0.55))], CREAM, "LL_Gloss", caps=(False, False), angle=50)
    ll.paint(inner, TIMBER, where=lambda c, n: c.z > 0.61)
    hall.add(inner, K.decal("soil", [track(s, -0.77) for s in stops], (0, 0, 0.555), ll.mix("leaf_dark", "bark_dark", 0.45), (0, 0, 0)))
    n, vs, fs, cs, rubber = 56, [], [], [], ll.mix("charcoal", "steel", 0.10)
    for i in range(n):
        s0, s1, b, tone = RUN * i / n, RUN * (i + 1.10) / n, len(vs), K.vary(rubber, 0.10, rng)
        rows = [[(*track(s + bow, o), h) for o, bow in ((0.462, 0.0), (0.0, 0.085), (-0.462, 0.0))] for s, h in ((s0, z - 0.004), (s1, z + 0.010), (s1, z - 0.006))]
        vs += [q for row in rows for q in row]
        fs += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2), (b + 6, b + 7, b + 4, b + 3), (b + 7, b + 8, b + 5, b + 4)]
        cs += [tone, tone, K.dim(tone, 1.5), K.dim(tone, 1.5)]
    plates = ll.mesh("plates", vs, fs, "white", "LL_Gloss")
    paint = plates.data.color_attributes["Color"]
    for p, c in zip(plates.data.polygons, cs):
        for li in p.loop_indices:
            paint.data[li].color = (*c, 1)
    hall.add(plates)
    # the chute: a little house at the back with a rubber curtain, and a slide down to the belt
    go = {"place": (CHUTE, BELT[1] + BEND + 0.70)}
    slide = K.profile_x("slide", [(-0.30, 0.485), (-0.26, 0.460), (1.0, 0.98), (1.0, 1.06), (0.70, 0.93)], -0.56, 0.56, ll.mix(DARK, "steel", 0.25), "LL_Gloss", r=0)
    cheeks = [K.profile_x("cheek", [(-0.30, 0.47), (0.02, 0.47), (0.02, 0.0), (0.60, 0.0), (0.60, 1.05), (0.42, 1.02), (-0.30, 0.68)][::-1], x - 0.045, x + 0.045, CREAM, "LL_Gloss", r=0.012) for x in (-0.62, 0.62)]
    house = K.slab("house", (1.90, 1.05, 1.52), (0, 1.02, 0), PLASTER, r=0.05, cuts=(0.06, 0.4))
    mouth = [K.decal("mouth", K.rrect(-0.57, 0.62, 0.57, 1.36, 0.06, 2), (0, 0.494, 0), "1A1D22"), K.ribbon("rim", K.rrect(-0.60, 0.59, 0.60, 1.39, 0.08, 2), 0.06, (0, 0.492, 0), YELLOW, closed=True)]
    strips = [K.slab("strip", (0.150, 0.014, 0.52 + 0.02 * (k % 2)), (-0.475 + 0.158 * k, 0.475, 0.83 - 0.02 * (k % 2)), K.vary(RUBBER, 0.15, rng), r=0) for k in range(7)]
    lamp = [K.lathe("foot", [(0.09, 0), (0.09, 0.02), (0.06, 0.03)], (0.70, 0.85, 1.58), DARK, sides=8), K.lathe("beacon", [(0.065, 0), (0.065, 0.07), (0.04, 0.12), (0, 0.13)], (0.70, 0.85, 1.605), "orange", "LL_Emit", sides=8)]
    hall.add(slide, cheeks, house, K.slab("lid", (1.98, 1.13, 0.06), (0, 1.02, 1.52), TIMBER, r=0.015), mouth, strips, lamp, foot=K.rrect(-0.95, 0.50, 0.95, 1.55, 0), **go)
    # the island: ferns and orchids kept low where the cases come out, palms at the far end
    bed, cx, cy = 0.55, *BELT
    low = [(cx - 3.5 + 0.62 * k, cy + 0.34 * math.sin(k * 2.1), bed) for k in range(12)]
    hall.add(ferns(low, rng, 0.50), orchids([(cx + x, cy + y, bed, h) for x, y, h in ((-3.55, -0.30, 0.80), (-3.05, 0.35, 0.90), (-2.75, -0.40, 0.62), (-0.55, -0.35, 0.72), (0.05, 0.30, 0.90), (0.55, -0.30, 0.80), (1.75, -0.45, 0.78), (2.45, -0.38, 0.86), (3.45, -0.25, 0.92))], (*ORCHID, *PALE[:2]), rng))
    hall.add([nest_fern((cx + x, cy + y, bed), s, 10, k) for k, (x, y, s) in enumerate(((-1.55, 0.05, 0.52), (1.20, 0.15, 0.66), (3.05, 0.35, 0.62)))], palm((cx + 2.35, cy + 0.30, bed), 1.75, 9, 3, 0.85))
    # the flight board and the belt's number hang from one timber beam
    y, top = BELT[1] + 1.75, 4.04
    hall.add(beam((-2.35, y, top), (3.95, y, top), 0.10, 0.14, TIMBER), [ll.tube("rod", [(x, y, top), (x, y, H)], 0.022, TIMBER, "LL_Gloss", sides=6, caps=False) for x in (-1.95, 0.0, 3.4)])
    for name, w, h, x, zc, tilt in (("board", 4.6, 2.0, 1.45, 2.78, 8.0), ("belt_no", 1.0, 0.8, -1.72, 3.32, 8.0)):
        hall.add(K.place(K.slab("case", (w + 0.24, 0.12, h + 0.24), (0, 0.066, -h / 2 - 0.12), DARK if name == "board" else GREEN, "LL_Gloss", r=0.04, seg=2), (x, y - 0.05, zc), (tilt, 0, 0)), K.place(K.ribbon("trim", K.rrect(-w / 2 - 0.05, -h / 2 - 0.05, w / 2 + 0.05, h / 2 + 0.05, 0.03, 1), 0.030, (0, 0.003, 0), YELLOW if name != "board" else TIMBER, closed=True), (x, y - 0.05, zc), (tilt, 0, 0)))
        hall.screen(name, w, h, (x, y - 0.05, zc), tilt)


# ---------------------------------------------------------------- 3. the way out

SIDE, HEAD, TOP = 9.6, 2.42, 3.42                     # where the partition starts, the height of its doors, and of the whole


def partition(hall):
    """Glass and timber between the belt and the meeting place, with two wide doors that slide apart."""
    p, a, b = [], DOOR - LEAF, DOOR + LEAF
    p += [K.slab("header", (X - SIDE + 0.13, 0.26, TOP - HEAD - 0.05), ((X + SIDE) / 2 - 0.03, WALL, HEAD), PLASTER, r=0.012, cuts=(0.5,)), K.slab("cap", (X - SIDE + 0.17, 0.34, 0.05), ((X + SIDE) / 2 - 0.03, WALL, TOP - 0.05), TIMBER, r=0.012), K.slab("header", (0.26, Y - WALL, TOP - HEAD - 0.05), (SIDE, (Y + WALL) / 2, HEAD), PLASTER, r=0.012), K.slab("cap", (0.34, Y - WALL, 0.05), (SIDE, (Y + WALL) / 2, TOP - 0.05), TIMBER, r=0.012)]
    p += [K.slab("lip", (X - SIDE, 0.05, 0.035), ((X + SIDE) / 2, WALL - 0.13, HEAD - 0.03), YELLOW, r=0), K.slab("light", (2 * LEAF - 0.2, 0.07, 0.02), (DOOR, WALL, HEAD - 0.015), WARM, "LL_Emit", r=0), K.slab("light", (0.02, 2.7, 0.05), (SIDE - 0.135, 4.8, HEAD + 0.14), ll.mix("mint", "teal", 0.25), "LL_Emit", r=0)]
    xs = [SIDE + 0.07, 11.2, a - 0.06, b + 0.06, 17.6, 19.3, X - 0.06]
    p += [K.slab("post", (0.12, 0.16, HEAD), (x, WALL, 0), TIMBER, r=0, cuts=(0.06, 0.3)) for x in xs] + [K.slab("post", (0.16, 0.12, HEAD), (SIDE, y, 0), TIMBER, r=0, cuts=(0.06, 0.3)) for y in (3.25, 6.35)]
    for x0, x1 in ((xs[0], xs[1]), (xs[1], xs[2]), (xs[3], xs[4]), (xs[4], xs[5]), (xs[5], xs[6])):
        p += [K.slab("rail", (x1 - x0 - 0.12, 0.12, 0.14), ((x0 + x1) / 2, WALL, 0), TEAK, r=0), pane(K.rrect(x0 + 0.06, 0.14, x1 - 0.06, HEAD, 0), (0, WALL, 0))]
    for y0, y1 in ((WALL + 0.08, 3.19), (6.41, Y - 0.24)):
        p += [K.slab("rail", (0.12, y1 - y0, 0.14), (SIDE, (y0 + y1) / 2, 0), TEAK, r=0), pane(K.rrect(-y1, 0.14, -y0, HEAD, 0), (SIDE, 0, 0), (90, 0, -90))]
    p += [S.drop(K.slab("batten", (0.075, 0.03, TOP - HEAD - 0.17), (x, WALL - 0.142, HEAD + 0.06), K.vary(TIMBER, 0.05, hall.rng), r=0), lambda c, n: n.y > 0.9) for x in [SIDE + 0.10 + 0.165 * k for k in range(12)] + [17.22 + 0.165 * k for k in range(23)]]
    p.append(K.decal("sill", K.rrect(a, WALL - 0.07, b, WALL + 0.15, 0), (0, 0, 0.004), K.dim(STEEL, 0.75), (0, 0, 0)))
    hall.add(p, foot=[(SIDE - 0.08, WALL - 0.08), (a - 0.12, WALL - 0.08), (a - 0.12, WALL + 0.08), (SIDE - 0.08, WALL + 0.08)])
    hall.feet.append(K.rrect(b, WALL - 0.08, X, WALL + 0.08, 0))
    y = WALL + 0.15
    for name, x0, x1, m in (("door_l", a, DOOR - 0.006, 1), ("door_r", DOOR + 0.006, b, -1)):
        q = [K.slab("stile", (0.065, 0.045, HEAD - 0.03), (x, y, 0.012), GREEN, "LL_Gloss", r=0) for x in (x0 + 0.0325, x1 - 0.0325)] + [K.slab("rail", (x1 - x0 - 0.13, 0.045, t), ((x0 + x1) / 2, y, z), GREEN, "LL_Gloss", r=0) for z, t in ((0.012, 0.13), (HEAD - 0.108, 0.09))]
        q += [pane(K.rrect(x0 + 0.065, 0.142, x1 - 0.065, HEAD - 0.108, 0), (0, y, 0)), ll.tube("pull", [((x1 if m > 0 else x0) - m * 0.14, y - 0.045, 0.85), ((x1 if m > 0 else x0) - m * 0.14, y - 0.045, 1.35)], 0.016, YELLOW, "LL_Gloss", sides=6)]
        q += [K.double(K.decal("mark", A.leaf(0.17, 0.085, (x0 + 0.22 + 0.232 * k, 1.44), 0.5 if k % 2 else -0.5, 4), (0, y, 0), CREAM)) for k in range(6)]        # so nobody walks into the glass
        hall.part(name, q, ((x0 + x1) / 2, y, 0))
    hall.add(K.slab("case", (5.22, 0.09, 0.88), (DOOR, WALL - 0.165, 2.48), GREEN, "LL_Gloss", r=0.035, seg=2))
    hall.screen("sign_out", 5.0, 0.7, (DOOR, WALL - 0.2135, 2.92))


def meeting(hall):
    """Where people wait for people: a rail to lean on, a bench, palms, somewhere to charge a phone, and maps to take."""
    rng = hall.rng
    line = K.spline([(11.75, 1.75), (11.72, 0.2), (11.35, -0.95), (10.35, -1.60)], 4)
    hall.add(ll.tube("rail", [(x, y, 1.03) for x, y in line], 0.036, TIMBER, "LL_Gloss", sides=8), [ll.tube("rail", [(x, y, z) for x, y in line], 0.014, STEEL, "LL_Metal", sides=5) for z in (0.35, 0.68)])
    for x, y in line[::3]:
        hall.add(ll.tube("post", [(x, y, 0.0), (x, y, 1.01)], 0.022, GREEN, "LL_Gloss", sides=6, caps=False), K.lathe("foot", [(0.075, 0), (0.075, 0.012), (0.03, 0.02)], (x, y, 0), GREEN, sides=10))
    bench(hall, (18.35, 0.35), -14, 1.9)
    for x, y, r, h, tone, tall, n, seed, wide in ((19.75, 0.95, 0.42, 0.74, "loop_green", 2.9, 13, 2, 1.0), (10.35, 1.05, 0.36, 0.62, ll.mix("terracotta", "coral", 0.3), 2.1, 11, 6, 1.0)):
        leaves = palm((x, y, h - 0.05), tall, n, seed, wide)
        for v in (v for o in leaves for v in o.data.vertices):      # leaves press against the walls, not through them
            v.co.x, v.co.y = min(v.co.x, X - 0.06), min(v.co.y, WALL - 0.17)
        hall.add(pot(r, h, tone, (x, y)), leaves, foot=K.circle(r, 14, (x, y)))
    # the charging table: a tall oval top, sockets on a post, and phones having a drink
    go, plan = {"place": (17.05, 0.85), "turn": -8.0}, K.rrect(-0.62, -0.30, 0.62, 0.30, 0.29, 5)
    t = [K.stack("top", plan, [(0.02, 0.985), (0.0, 1.0), (0.0, 1.03), (0.015, 1.045)], TIMBER, angle=40), K.lathe("leg", [(0.30, 0), (0.30, 0.025), (0.07, 0.05), (0.055, 0.985)], (0, 0, 0), GREEN, "LL_Gloss", sides=14), K.slab("post", (0.34, 0.07, 0.20), (0, 0, 1.04), DARK, "LL_Gloss", r=0.02), K.slab("lamp", (0.36, 0.09, 0.03), (0, 0, 1.24), WARM, "LL_Emit", r=0.010)]
    for x, y, turn, tone in ((-0.38, -0.12, 14, "coral"), (0.36, -0.10, -20, "loop_yellow"), (0.12, 0.17, 160, "mint")):
        t += [K.slab("phone", (0.075, 0.15, 0.010), (x, y, 1.0455), DARK, "LL_Gloss", r=0, rot=(0, 0, turn)), K.place(K.decal("glass", K.rrect(-0.031, -0.066, 0.031, 0.066, 0), (0, 0, 0), ll.mix(tone, "white", 0.45), (0, 0, 0), "LL_Emit"), (x, y, 1.0565), (0, 0, turn)), ll.tube("lead", [(x * 0.42, 0.036 * (1 if y > 0 else -1), 1.10), (x * 0.55, y * 0.7, 1.055), (x * 0.86, y * 0.55, 1.050), (x, y * 0.55, 1.050)], 0.006, tone, sides=3, caps=False)]
    hall.add(t, foot=K.circle(0.30, 12), **go)
    # a rack of maps, free to take
    go = {"place": (11.0, 1.62), "turn": 6.0}
    t = [K.slab("back", (0.92, 0.05, 1.55), (0, 0.06, 0), GREEN, r=0.015), K.slab("foot", (0.92, 0.40, 0.05), (0, -0.08, 0), GREEN, r=0.012), K.decal("pin", [(0.085 * math.cos(a), 1.40 + 0.085 * math.sin(a)) for a in (math.radians(-30 + 24 * k) for k in range(11))] + [(0, 1.235)], (0, 0.034, 0), YELLOW), K.decal("dot", K.circle(0.034, 9, (0, 1.40)), (0, 0.032, 0), GREEN)]
    tones, items = ("coral", "loop_yellow", "sky", "mint", "cream", "pink", "orange", "teal"), []
    for row in range(4):
        z, y = 0.20 + 0.255 * row, -0.13 + 0.045 * row
        t.append(K.slab("shelf", (0.88, 0.07, 0.07), (0, y + 0.01, z - 0.02), TIMBER, r=0))
        for k in range(5):
            x, c, up = -0.352 + 0.176 * k, tones[(row * 3 + k * 5) % 8], rng.uniform(0.19, 0.215)
            q = lambda x0, z0, x1, z1, d=0.0: ((x + x0, y - 0.012 + z0 * 0.18 - d, z + z0), (x + x1, y - 0.012 + z0 * 0.18 - d, z + z0), (x + x1, y - 0.012 + z1 * 0.18 - d, z + z1), (x + x0, y - 0.012 + z1 * 0.18 - d, z + z1))
            items += [(q(-0.075, 0.0, 0.075, up), c), (q(-0.055, up - 0.075, 0.055, up - 0.02, 0.002), "white"), (q(-0.055, up - 0.105, 0.02, up - 0.092, 0.002), K.dim(c, 0.6))]
    hall.add(t, F.quads("maps", items), foot=K.rrect(-0.46, -0.28, 0.46, 0.10, 0), **go)


def dressing(hall):
    """Everything that makes it kind: planters between the places, benches by the windows, pictures on the walls."""
    planter(hall, (-9.12, -2.05), 86, 3.4, 3, ORCHID)
    planter(hall, (9.30, -0.05), 94, 3.4, 5, PALE)
    planter(hall, (-16.0, 6.72), 0, 2.8, 8, PALE)
    planter(hall, (-11.9, 6.72), 0, 2.2, 11, ORCHID)
    planter(hall, (1.1, 6.72), 0, 2.8, 14, ORCHID)
    planter(hall, (DOOR, 6.72), 0, 2.8, 17, ORCHID)
    bench(hall, (-5.9, 6.05), 0)
    bench(hall, (5.6, 6.05), 0)
    for s, kinds in ((-1, ("hills", "leaf", "sea")), (1, ("sea", "leaf", "moon"))):
        for k, kind in enumerate(kinds):
            o = A.framed(1.9, 1.35, kind, frame=TIMBER, mount=0.10, seed=k)
            hall.add(K.place(K.place(o, (0, 0, 0), (0, 0, 90 if s < 0 else -90)), (s * X, -5.4 + 2.5 * k, 2.55)))


# ---------------------------------------------------------------- numbers for the game

def game(x, y, z):
    """The game's axes: x to the viewer's right, y up, z towards the viewer."""
    return [round(x, 3), round(z, 3), round(-y, 3)]


def flat(x, y, *more):
    return [round(x, 3), round(-y, 3), *more]


def view(eye, look):
    return {"at": game(*eye), "look": game(*look)}


def numbers():
    """web/src/arrivals.json. A yaw of 0 looks at the viewer; it turns towards +x."""
    front = [flat(*at(ROW, TURN, x, y), yaw) for x, y, yaw in ((-1.35, -4.60, 56), (-0.35, -4.20, 26), (0.70, -4.20, -10), (1.70, -4.60, -42))]
    lanes = [{"at": game(*at(ROW, TURN, (k - 2) * PITCH, 0), 0), "through": flat(*at(ROW, TURN, (k - 2) * PITCH, 2.5)), "paddles": {"l": {"axis": [0, 1, 0], "open": 90}, "r": {"axis": [0, 1, 0], "open": -90}}} for k in range(5)]
    start, shut = STRAIGHT + BELT[0] - CHUTE, LEAF / 2
    path = [game(*track(start + RUN * k / 40), BELT_Z + 0.01) for k in range(40)]
    desk = at(ROW, TURN, -5.28, 0.16)
    return {
        "size": [int(W), int(H), int(D)],
        "gates": {"stand": front, "lanes": lanes, "camera": view((-12.3, -11.35, 1.95), (-13.35, -3.5, 1.44))},
        "belt": {"path": path, "stand": [flat(-2.40, -1.55, 62), flat(-1.45, -1.40, 28), flat(1.45, -1.40, -28), flat(2.40, -1.55, -62)], "camera": view((-0.60, -10.0, 1.80), (0.05, -1.45, 1.54)), "pick": flat(0.0, -1.18)},
        "out": {"stand": [flat(13.90, -2.55, -58), flat(14.75, -2.15, -44), flat(15.60, -2.25, -52), flat(16.40, -2.75, -64), flat(11.65, -2.75, 62), flat(12.45, -2.25, 46)],
                "doors": {"door_l": [round(DOOR - LEAF + shut - 0.003 - 1.50, 3)], "door_r": [round(DOOR + LEAF - shut + 0.003 + 1.50, 3)]}, "camera": view((13.3, -11.0, 1.85), (14.0, -2.4, 1.40))},
        "lamps": [[*game(*p), r] for *p, r in ((-14.8, -5.6, 4.3, 12), (0.0, -5.0, 4.3, 12), (14.0, -5.6, 4.3, 12), (-17.5, 1.5, 4.4, 11), (-10.0, 2.5, 4.4, 11), (-3.0, 3.0, 4.2, 11), (6.0, 2.0, 4.4, 11), (15.5, 0.5, 4.4, 11))],
        "extras": [flat(*at(desk, TURN, 0.50, 0.80), TURN, "idle", 0), flat(-6.35, 6.05, 0, "sit_idle", 0.45), flat(-1.1, 6.70, 176, "idle", 0), flat(-6.5, 0.95, 84, "idle", 0), flat(6.45, 1.75, -80, "idle", 0), flat(5.9, 6.05, 180, "sit_idle", 0.45), flat(18.95, 0.20, -14, "sit_idle", 0.45), flat(17.15, 1.55, -4, "idle", 0)],
    }


def write(doc):
    """One line for each thing, so a change is easy to see."""
    def text(v, pad):
        if isinstance(v, dict) and pad < 3:
            return "{\n" + ",\n".join(" " * pad + f"{json.dumps(k)}: {text(q, pad + 1)}" for k, q in v.items()) + "\n" + " " * (pad - 1) + "}"
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return "[\n" + ",\n".join(" " * pad + json.dumps(q) for q in v) + "\n" + " " * (pad - 1) + "]"
        return json.dumps(v)
    path = ll.ROOT / "web" / "src" / "arrivals.json"
    path.write_text(text(doc, 1) + "\n", encoding="utf-8")
    print("WROTE", path)


# ---------------------------------------------------------------- pictures

def person(x, z, yaw, color, seat=None, tall=1.6):
    """A stand-in: a body, a head and a nose, at a place given in the game's axes."""
    lift = 0 if seat is None else seat - 0.52
    p = [K.lathe("body", [(0.10, 0), (0.13, 0.05), (0.15, 0.55), (0.20, 0.86), (0.19, 1.16), (0.07, 1.32), (0.06, 1.38)], color=color, sides=14), ll.sphere("head", 0.125, (0, 0, tall - 0.125), "D9A273", detail=2), ll.sphere("nose", 0.03, (0, -0.125, tall - 0.14), "C98A60", detail=1)]
    return K.place(ll.join("_person", p), (x, -z, lift), (0, 0, yaw))


def pictures(objs, doc, only=()):
    """Look at the room through the cameras in the file, at dusk, and once from above with the ceiling out of the way."""
    sc = bpy.context.scene
    folk = [person(*p, c) for group, tones in (("gates", ("loop_yellow", "navy", "coral", "teal")), ("belt", ("loop_yellow", "navy", "coral", "teal")), ("out", ("loop_yellow", "navy", "coral", "teal", "plum", "loop_green"))) for p, c in zip(doc[group]["stand"], tones)]
    folk += [person(x, z, yaw, "warm_grey", s if how == "sit_idle" else None) for x, z, yaw, how, s in doc["extras"]]
    # dusk outside: a glowing sky, the apron, and something like a plane
    sky = ll.mesh("_sky", [(-160, 90, z) for z in (-3, 5, 14, 30, 70)] + [(160, 90, z) for z in (-3, 5, 14, 30, 70)], [(k, k + 5, k + 6, k + 1) for k in range(4)], "white", "LL_Emit")
    glow = K.ramp([(0, "F2A56B"), (0.12, "F3B98C"), (0.26, "D9A9B4"), (0.5, "8C93C4"), (1, "46589A")], (K.corner_points(sky)[:, 2] + 3) / 73)
    K.set_rgba(sky, np.concatenate([glow * 0.30, np.ones((len(glow), 1))], axis=1))
    out = [sky, ll.mesh("_apron", [(-160, 7.8, -0.4), (160, 7.8, -0.4), (160, 90, -0.4), (-160, 90, -0.4)], [(0, 1, 2, 3)], K.dim("asphalt", 1.5))]
    for cx, cy in ((-20, 30), (16, 27)):
        q = [ll.sphere("p", 1, (0, 0, 4.4), "white", "LL_Gloss", (16, 1.9, 1.9)), K.plate("fin", [(10.5, 5), (15, 5), (16.5, 10.5), (14, 10.5)], -0.2, 0.2, "coral", rot=(90, 0, 0)), K.plate("wing", [(-3, 0), (3, 0), (7, -13), (5, -13)], 3.2, 3.6, "white"), K.lathe("engine", [(0, 0), (1.0, 0), (1.1, 1.5), (0.7, 3.2), (0, 3.2)], (-1.5, -5, 2.4), "loop_green", "LL_Gloss", rot=(0, 90, 0))]
        q.append(K.decal("line", K.rrect(-12, 4.6, 12, 4.95, 0.1), (0, -1.88, 0), "glass"))
        out.append(K.place(ll.join("_plane", q), (cx, cy, 0), (0, 0, 12)))
    made = []

    def light(kind, spot, power, color, turn=(0, 0, 0), size=0.5):
        o = bpy.data.objects.new("_light", bpy.data.lights.new("_light", kind))
        o.data.energy, o.data.color, o.location, o.rotation_euler = power, color, spot, [math.radians(a) for a in turn]
        if kind == "POINT":
            o.data.shadow_soft_size, o.data.use_shadow = size, False
        bpy.context.collection.objects.link(o)
        made.append(o)
    light("SUN", (0, 0, 20), 1.3, (1.0, 0.66, 0.42), (-78, 0, 25))
    for x, h, z, r in doc["lamps"]:
        light("POINT", (x, -z, h), 330, (1.0, 0.82, 0.62))
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    back = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
    back.inputs["Color"].default_value, back.inputs["Strength"].default_value = (0.86, 0.80, 0.80, 1), 0.42
    sc.render.engine, sc.view_settings.view_transform, sc.view_settings.look = "BLENDER_EEVEE", "AgX", "AgX - Medium High Contrast"
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    bpy.context.collection.objects.link(cam)
    sc.camera, cam.data.sensor_fit, cam.data.clip_end = cam, "HORIZONTAL", 400
    eye = lambda v: Vector((v[0], -v[2], v[1]))
    shots = {k: (eye(doc[k]["camera"]["at"]), eye(doc[k]["camera"]["look"]), 40, (1280, 720)) for k in ("gates", "belt", "out")}
    shots["wide"] = (Vector((0, -33, 6.5)), Vector((0, 0, 2.6)), 66, (1800, 620))
    shots["tall"] = (eye(doc["gates"]["camera"]["at"]), eye(doc["gates"]["camera"]["look"]), 34, (600, 1100))
    shots["above"] = (Vector((0, 0, 40)), Vector((0, 0, 0)), 0, (1800, 700))
    for name, (a, b, lens, size) in shots.items():
        if only and name not in only:
            continue
        cam.location, cam.rotation_euler = a, (b - a).to_track_quat("-Z", "Y").to_euler() if name != "above" else (0, 0, 0)
        cam.data.type = "ORTHO" if name == "above" else "PERSP"
        cam.data.ortho_scale, cam.data.clip_start = 44, 34.6 if name == "above" else 0.1
        if lens:
            cam.data.angle = math.radians(lens)
        sc.render.resolution_x, sc.render.resolution_y = size
        (ll.PREVIEWS / "kit").mkdir(parents=True, exist_ok=True)
        sc.render.filepath = str(ll.PREVIEWS / "kit" / f"SM_ArrivalsHall_{name}.png")
        bpy.ops.render.render(write_still=True)
    for o in folk + out + made + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- putting it together

def bake(o):
    """Soft shade in the corners, and none of the dirt: it never goes far below the colour itself."""
    K.ao(o, distance=1.1, samples=96, ground=False, floor=0.50)
    return o


@K.asset("airport", "SM_ArrivalsHall", ao=False, views=())
def arrivals_hall():
    hall = Hall()
    gates(hall)
    counter(hall)
    belt(hall)
    partition(hall)
    meeting(hall)
    dressing(hall)
    shell(hall)
    floor(hall)
    if "--parts" in sys.argv:
        K.report(hall.solid + hall.clear + hall.moving, "hall", 60)
    body = K.grade(ll.join("room", hall.solid), 0.95, 1.02, 0, 1.2, sky=0.02)
    clear = ll.join("clear", hall.clear)
    if "--draft" not in sys.argv:
        for o in [clear] + hall.moving:
            o.hide_render = True
        bake(body)
        for o in [clear] + hall.moving:
            o.hide_render = False
    done = [ll.join("SM_ArrivalsHall", [body, clear])] + hall.moving
    doc = numbers()
    write(doc)
    if "--look" in sys.argv:
        pictures(done, doc)
    return done
