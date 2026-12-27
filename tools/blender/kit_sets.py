"""Open-fronted room sets, like museum dioramas, where the story scenes of Lifelong Loop play.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_sets.py -- [names] [--look]

Every room is 7 x 5 m inside with 3.1 m walls, open to the front (-Y) and to the sky, on a 25 cm plinth. The top of the
plinth is the floor (floor_z = 0.25 in kit.json). The middle of the floor stays clear: the game adds furniture and people.
Doors, ceiling fans and screens are separate objects, with their origins on the hinge, the axle or the centre.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kit_art as A
import kit_skin as S
import kit_util as K
import ll
import numpy as np
from mathutils import Matrix, Vector

W, D, H, T, FZ = 7.0, 5.0, 3.1, 0.14, 0.25
CUT = "loop_cream"
PALE = ll.mix("white", "cream", 0.45)
ALU = ll.mix("steel", "white", 0.30)
SET_VIEWS = [(0, 0.42, 1.18), (-30, 0.55, 1.12), (26, 0, 1.75, (0.2, 0.6, 1.45), 1.75)]
LAMP = ll.mix("sun", "white", 0.62)
TURN = {"b": Matrix.Translation((0, D / 2, 0)), "l": Matrix.Translation((-W / 2, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z"), "r": Matrix.Translation((W / 2, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z")}


# ---------------------------------------------------------------- small builders

def open_back(o, bottom=True, top=False):
    """Remove the faces nobody can see on something fixed to a wall."""
    return S.drop(o, lambda c, n: n.y > 0.9 or (bottom and n.z < -0.9) or (top and n.z > 0.9))


def box(size, at, color, mat="LL_Paint", r=0.008, back=True, bottom=True, **kw):
    """A cabinet, shelf or panel against a wall: at is its middle back foot, and it comes out towards -Y."""
    o = K.slab("box", size, (at[0], at[1] - size[1] / 2, at[2]), color, mat, r=r, **kw)
    return open_back(o, bottom) if back else o


def board(size, at, color, mat="LL_Paint"):
    """A plain board with no bevel: eight or ten triangles."""
    return open_back(K.slab("board", size, (at[0], at[1] - size[1] / 2, at[2]), color, mat, r=0), bottom=False)


def case(w, h, d, cols, rows, color="timber", inside=None, z=0.0, x=0.0, edge=0.026, back=True, heights=None, base=0.0):
    """Open shelving with its back at y = 0. Returns (parts, cells) with cells as (x0, x1, z0, z1)."""
    inside = inside or K.dim(color, 0.82)
    p = [box((edge, d, h), (x + s * (w - edge) / 2, 0, z), color, r=0.006) for s in (-1, 1)]
    p.append(box((w, d + 0.006, edge), (x, 0, z + h - edge), color, r=0.006, bottom=False))
    p.append(box((w, d, edge + base), (x, 0, z), color, r=0.005))
    if back:
        p.append(K.decal("back", K.rrect(x - w / 2 + edge, z + base, x + w / 2 - edge, z + h, 0), (0, -0.004, 0), inside))
        p[-1].data.attributes.remove(p[-1].data.attributes["clean"])
    cw = (w - edge) / cols
    for i in range(1, cols):
        p.append(board((edge * 0.8, d - 0.008, h - edge), (x - w / 2 + edge / 2 + cw * i, 0, z), color))
    zs = heights or [(h - edge * 2 - base) / rows * i for i in range(rows)]
    zs = [z + edge + base + q for q in zs]
    for q in zs[1:]:
        p.append(board((w - edge, d - 0.012, edge * 0.8), (x, 0, q - edge * 0.8), color))
    zs.append(z + h - edge + edge * 0.8)
    cells = [[(x - w / 2 + edge + cw * i, x - w / 2 + edge * 0.4 + cw * (i + 1), zs[k], zs[k + 1] - edge * 0.8) for i in range(cols)] for k in range(rows)]
    return p, cells


def cupboard(w, h, d, doors, color, at=(0, 0, 0), handle="steel", plinth=0.08, top=None, top_h=0.035, pulls="v", split=None):
    """Fitted cupboards: a carcass, door fronts with a shadow gap and slim handles."""
    x, y, z = at
    p = [box((w, d, h - plinth), (x, y, z + plinth), K.dim(color, 0.62), r=0)]
    if plinth:
        p.append(box((w, d - 0.05, plinth), (x, y, z), "charcoal", r=0))
    dw = w / doors
    for i in range(doors):
        cx = x - w / 2 + dw * (i + 0.5)
        rows = split or [1.0]
        q = z + plinth
        for share in rows:
            dh = (h - plinth) * share
            p.append(box((dw - 0.010, 0.020, dh - 0.010), (cx, y - d + 0.002, q + 0.005), K.vary(color, 0.02), r=0.005))
            if pulls == "v":
                hx = cx + (dw / 2 - 0.045) * (1 if i % 2 == 0 else -1)
                p.append(ll.tube("pull", [(hx, y - d - 0.034, q + dh * 0.5 - 0.06), (hx, y - d - 0.034, q + dh * 0.5 + 0.06)], 0.006, handle, "LL_Metal", sides=5))
            elif pulls == "h":
                p.append(ll.tube("pull", [(cx - 0.06, y - d - 0.034, q + dh * 0.82), (cx + 0.06, y - d - 0.034, q + dh * 0.82)], 0.006, handle, "LL_Metal", sides=5))
            q += dh
    if top:
        p.append(box((w + 0.03, d + 0.03, top_h), (x, y, z + h), top, r=0.010))
    return p


def tap(at, h=0.24, reach=0.16, color="steel"):
    x, y, z = at
    return [K.pipe("tap", [(x, y, z), (x, y, z + h), (x, y - reach, z + h), (x, y - reach, z + h - 0.05)], 0.011, color, "LL_Metal", 7, bend=0.05, seg=3), K.lathe("base", [(0.022, 0), (0.022, 0.018), (0.012, 0.024)], (x, y, z), color, "LL_Metal", sides=8),
            K.slab("lever", (0.014, 0.06, 0.010), (x + 0.022, y - 0.02, z + 0.05), color, "LL_Metal", r=0.004)]


def basin(w, d, depth, at, color="steel", mat="LL_Metal"):
    """A sunken sink drawn as an inset tray sitting on the worktop."""
    x, y, z = at
    o = K.stack("sink", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.04, 2), [(0.0, 0.0), (0.0, 0.006), (0.016, 0.008), (0.024, 0.002), (0.030, -depth + 0.02)], color, mat, (x, y, z))
    return [o]


def lamp_dome(at, r=0.16, color="coral", cord=None):
    """A pendant lamp shade with a glowing disc under it."""
    x, y, z = at
    p = [K.lathe("shade", [(r, 0), (r * 0.94, r * 0.28), (r * 0.62, r * 0.70), (r * 0.16, r * 0.90), (r * 0.12, r * 1.15)], (x, y, z), color, "LL_Gloss", sides=14),
         K.lathe("glow", [(0, 0.012), (r * 0.94, 0.012)][::-1], (x, y, z), LAMP, "LL_Emit", sides=14)]
    p[1].data.flip_normals()
    if cord:
        p.append(ll.tube("cord", [(x, y, z + r * 1.1), cord], 0.006, "charcoal", sides=4, caps=False))
    return p


def socket(x, z, n=2):
    p = [box((0.088 * n, 0.009, 0.088), (x, 0, z), "white", "LL_Gloss", r=0.003)]
    for i in range(n):
        cx = x + (i - (n - 1) / 2) * 0.088
        for a, b, c, d in ((-0.006, 0.050, 0.006, 0.066), (-0.026, 0.024, -0.010, 0.032), (0.010, 0.024, 0.026, 0.032)):
            p.append(K.decal("pin", K.rrect(cx + a, z + b, cx + c, z + d, 0), (0, -0.0095, 0), "charcoal"))
    return p


# ---------------------------------------------------------------- the room

class Room:
    def __init__(self, name, inside=PALE, dado=None, dado_h=1.1, line=None, outside=None, accent="loop_yellow", walls="blr", plinth=None, skirt=None):
        self.name, self.inside, self.dado, self.dado_h, self.line = name, inside, dado, dado_h, line
        self.outside, self.accent, self.walls = outside or ll.mix(dado or inside, "cream", 0.35), accent, walls
        self.plinth, self.skirt = plinth or ll.mix("concrete", "cream", 0.45), skirt
        self.parts, self.glass, self.moving = [], [], []
        self.holes, self.doors = {w: [] for w in "blr"}, {w: [] for w in "blr"}
        self.painted = {w: [] for w in "blr"}
        self.rng = random.Random(name)

    # everything is put in place in room coordinates, floor at z = 0, and lifted onto the plinth at the end
    def add(self, *objs, wall=None, u=0.0, z=0.0, glass=False):
        m = (TURN[wall] @ Matrix.Translation((u, 0, z))) if wall else Matrix.Translation((u, 0, z))
        flat = []
        for o in objs:
            flat += list(o) if isinstance(o, (list, tuple)) else [o]
        for o in flat:
            o.data.transform(m @ o.matrix_basis)
            o.matrix_basis = Matrix.Identity(4)
            o.data.update()
            (self.glass if glass or o.data.materials[0].name == "LL_GlassClear" else self.parts).append(o)
        return flat

    def move(self, objs, name, point, wall=None, glass=()):
        """A moving part, or a screen: point is its hinge, axle or centre in the wall's coordinates."""
        m = TURN[wall] if wall else Matrix.Identity(4)
        for o in list(objs) + list(glass):
            o.data.transform(m @ o.matrix_basis)
            o.matrix_basis = Matrix.Identity(4)
        self.moving.append((ll.join(name, list(objs)), ll.join(name + "_glass", list(glass)) if glass else None, m @ Vector(point), name))

    # -------------------------------------------- floors
    def tiles(self, sx, sy, tone, z=0.0, joint=None, joint_w=0.006, shift=0.0):
        """Rectangular tiles; tone(i, j, rng) gives each colour. shift staggers rows, for boards."""
        vs, fs, cs = [], [], []
        ny = max(1, round(D / sy))
        sy = D / ny
        for j in range(ny):
            y0, y1 = -D / 2 + j * sy, -D / 2 + (j + 1) * sy
            x = -W / 2 - (self.rng.uniform(0, sx) if shift else 0)
            i = 0
            while x < W / 2 - 1e-6:
                L = sx if not shift else sx * self.rng.uniform(1 - shift, 1 + shift)
                x0, x1 = max(x, -W / 2), min(x + L, W / 2)
                if x1 - x0 > 1e-4:
                    k = len(vs)
                    vs += [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
                    fs.append((k, k + 1, k + 2, k + 3))
                    cs.append(tone(i, j, self.rng))
                x += L
                i += 1
        self.add(self.quads("floor", vs, fs, cs))
        if joint:
            n = round(W / sx)
            lines = [K.decal("joint", K.rrect(-W / 2 + k * W / n - joint_w / 2, -D / 2, -W / 2 + k * W / n + joint_w / 2, D / 2, 0), (0, 0, z + 0.0015), joint, (0, 0, 0)) for k in range(1, n)]
            lines += [K.decal("joint", K.rrect(-W / 2, -D / 2 + k * sy - joint_w / 2, W / 2, -D / 2 + k * sy + joint_w / 2, 0), (0, 0, z + 0.0018), joint, (0, 0, 0)) for k in range(1, ny)]
            self.add(lines)

    @staticmethod
    def quads(name, vs, fs, cs, mat="LL_Paint"):
        o = ll.mesh(name, vs, fs, "white", mat)
        at = o.data.color_attributes["Color"]
        for p, c in zip(o.data.polygons, cs):
            for li in p.loop_indices:
                at.data[li].color = (*ll.rgb(c), 1)
        return o

    def boards(self, color, width=0.14, length=1.25, amount=0.10):
        self.tiles(length, width, lambda i, j, r: K.vary(ll.mix(color, "bark", r.uniform(0, 0.16)), amount, r), shift=0.35)

    def parquet(self, color, square=0.4375, strips=4):
        """Basket-weave parquet, the floor of a thousand HDB flats."""
        nx, ny = round(W / square), round(D / square)
        sx, sy = W / nx, D / ny
        vs, fs, cs = [], [], []
        for i in range(nx):
            for j in range(ny):
                x0, y0 = -W / 2 + i * sx, -D / 2 + j * sy
                for s in range(strips):
                    a, b = s / strips, (s + 1) / strips
                    q = (x0 + a * sx, y0, x0 + b * sx, y0 + sy) if (i + j) % 2 else (x0, y0 + a * sy, x0 + sx, y0 + b * sy)
                    k = len(vs)
                    vs += [(q[0], q[1], 0), (q[2], q[1], 0), (q[2], q[3], 0), (q[0], q[3], 0)]
                    fs.append((k, k + 1, k + 2, k + 3))
                    cs.append(K.vary(ll.mix(color, "bark", self.rng.uniform(0, 0.22) + (0.05 if (i + j) % 2 else 0)), 0.07, self.rng))
        self.add(self.quads("parquet", vs, fs, cs))

    def terrazzo(self, base, chips=("terracotta", "charcoal", "white", "sage"), tile=1.0, count=520, joint="C9B27A", size=(0.011, 0.030), amount=0.02, soften=0.42):
        chips = [ll.mix(c, base, soften) for c in chips]
        self.tiles(tile, tile, lambda i, j, r: K.vary(base, amount, r), joint=joint, joint_w=0.010)
        self.add(chip_scatter(count, lambda r: (r.uniform(-W / 2, W / 2), r.uniform(-D / 2, D / 2)), chips, size, 0.003, self.rng))

    # -------------------------------------------- openings
    def window(self, wall, u, z, w, h, cols=2, rows=1, frame=ALU, sill=True, r=0.0, louvre=0, glass=None, outline=None, bar=0.045, transom=None):
        x0, x1, z1 = u - w / 2, u + w / 2, z + h
        hole = K.ccw(outline or K.rrect(x0, z, x1, z1, r, 5 if r > 0.35 else 3))
        self.holes[wall].append(hole)
        inner = K.offset_loop(hole, -0.050)
        self.add(S.trim(hole, 0.0, -0.050, 0.035, 0.105, frame), wall=wall)
        p = []
        for i in range(1, cols):
            x = x0 + w * i / cols
            p.append(K.slab("mullion", (bar, 0.05, h - 0.08), (x, 0.070, z + 0.04), frame, "LL_Gloss", r=0))
        for z_ in ([transom] if transom else [z + h * k / rows for k in range(1, rows)]):
            p.append(K.slab("transom", (w - 0.08, 0.05, bar), (u, 0.070, z_ - bar / 2), frame, "LL_Gloss", r=0))
        tint = glass or ll.mix("sky", "white", 0.45)
        if louvre:
            bays = [(x0 + w * i / cols + 0.035, x0 + w * (i + 1) / cols - 0.035) for i in range(cols)]
            top = transom or z1
            n = louvre
            for a, b in bays:
                for k in range(n):
                    zz = z + 0.06 + (top - z - 0.10) * (k + 0.5) / n
                    s = (top - z - 0.10) / n * 0.62
                    slat = ll.mesh("slat", [(a, 0.030, zz - s * 0.72), (b, 0.030, zz - s * 0.72), (b, 0.100, zz + s * 0.72), (a, 0.100, zz + s * 0.72)], [(0, 1, 2, 3)], tint, "LL_GlassClear")
                    p.append(K.double(slat))
                    p.append(ll.mesh("rim", [(a, 0.028, zz - s * 0.72 - 0.006), (b, 0.028, zz - s * 0.72 - 0.006), (b, 0.031, zz - s * 0.72 + 0.004), (a, 0.031, zz - s * 0.72 + 0.004)], [(0, 1, 2, 3)], ll.mix("teal", "white", 0.5), "LL_Gloss"))
            if transom:
                p.append(K.double(K.decal("pane", K.rrect(x0 + 0.045, top, x1 - 0.045, z1 - 0.045, 0), (0, 0.072, 0), tint, mat="LL_GlassClear")))
        else:
            p.append(K.double(K.decal("pane", inner, (0, 0.072, 0), tint, mat="LL_GlassClear")))
        self.add(p, wall=wall)
        if sill:
            self.add(box((w + 0.10, 0.10, 0.035), (u, 0.035, z - 0.035), PALE, r=0.010, bottom=False), wall=wall)

    def door(self, wall, u, w=0.92, h=2.10, color="teal", frame="white", vision="slot", hinge=-1, leaf=True, arch=False, step=True, panels=False, ajar=0):
        """A doorway notched into the wall, a frame and, unless leaf is False, a door that swings on its hinge."""
        x0, x1 = u - w / 2, u + w / 2
        if arch:
            r = w / 2
            path = [(x0, 0), (x0, h - r)] + [(u - r * math.cos(math.pi * k / 10), h - r + r * math.sin(math.pi * k / 10)) for k in range(1, 10)] + [(x1, h - r), (x1, 0)]
        else:
            path = [(x0, 0), (x0, h), (x1, h), (x1, 0)]
        self.doors[wall].append(path)
        # frame: a flat band round the opening, standing a little proud of the wall on both sides
        n = len(path)
        out = K.offset_loop(path[::-1], 0.055, False)[::-1]
        inn = K.offset_loop(path[::-1], -0.012, False)[::-1]
        ring = [(x, max(0, z)) for x, z in inn] + [(x, max(0, z)) for x, z in out[::-1]]
        self.add(K.plate("frame", ring, -T - 0.016, 0.016, frame, r=0.006, rot=(90, 0, 0)), wall=wall)
        if step:
            self.add(box((w, T, 0.012), (u, T, 0), ll.mix("steel", "timber", 0.4), r=0.004), wall=wall)
        if not leaf:
            return
        g = 0.016
        lw, lh = w - 2 * g, h - 0.024
        holes, extra, glass = [], [], []
        if vision == "slot":
            holes = [K.rrect(-0.055 + lw * 0.22, 1.05, 0.055 + lw * 0.22, 1.80, 0.02, 2)]
        elif vision == "round":
            holes = [K.circle(0.15, 16, (0, 1.50))]
        elif vision == "half":
            holes = [K.rrect(-lw / 2 + 0.12, 1.05, lw / 2 - 0.12, lh - 0.14, 0.03, 2)]
        if arch:
            r = lw / 2
            out_ = [(-lw / 2, 0), (lw / 2, 0), (lw / 2, lh - r)] + [(r * math.cos(math.pi * k / 10), lh - r + r * math.sin(math.pi * k / 10)) for k in range(1, 10)] + [(-lw / 2, lh - r)]
        else:
            out_ = K.rrect(-lw / 2, 0, lw / 2, lh, 0)
        body = K.plate("leaf", out_, -0.022, 0.022, color, "LL_Gloss", r=0.006, holes=holes, rot=(90, 0, 0))
        extra.append(body)
        for q in holes:
            glass.append(K.double(K.decal("vision", q, (0, 0, 0), ll.mix("sky", "white", 0.45), mat="LL_GlassClear")))
            extra.append(S.trim(q, 0.022, -0.004, -0.027, 0.027, K.dim(color, 0.75)))
        if panels:
            for z0, z1 in ((0.16, 0.92), (1.06, lh - 0.16)):
                for y, rot in ((-0.0235, 90), (0.0235, -90)):
                    q = K.rrect(-lw / 2 + 0.13, z0, lw / 2 - 0.13, z1, 0.02, 2)
                    extra.append(K.decal("panel", q if rot > 0 else [(x, -z) for x, z in q], (0, y, 0), K.dim(color, 0.84), (rot, 0, 0), "LL_Gloss"))
        side = -hinge
        for y in (-1, 1):
            hx = side * (lw / 2 - 0.075)
            extra.append(K.lathe("rose", [(0.026, 0), (0.024, 0.008), (0.010, 0.010), (0.010, 0.045)], (hx, y * 0.022, 1.0), "steel", "LL_Metal", sides=8, rot=(90 if y < 0 else -90, 0, 0)))
            extra.append(ll.tube("handle", [(hx, y * 0.062, 1.0), (hx - side * 0.11, y * 0.062, 1.0)], 0.010, "steel", "LL_Metal", sides=6))
        extra.append(K.decal("kick", K.rrect(-lw / 2 + 0.03, 0.03, lw / 2 - 0.03, 0.22, 0.01, 1), (0, -0.0232, 0), ll.mix("steel", color, 0.4), mat="LL_Gloss"))
        m = Matrix.Translation((u, T / 2, 0.014))
        for o in extra + glass:
            o.data.transform(m)
        self.move(extra, "door" if not any(q[3] == "door" for q in self.moving) else "door_2", (u + hinge * lw / 2, T / 2, 0.014), wall, glass)

    # -------------------------------------------- finishing
    def _wall(self, w):
        e = 0.03
        u0, u1 = {"b": (-W / 2 - T, W / 2 + T), "l": (-D / 2, D / 2), "r": (-D / 2, D / 2)}[w]
        lim = W / 2 if w == "b" else D / 2
        top = H - 0.03
        doors = sorted(self.doors[w], key=lambda q: q[0][0])
        path = [(u0, 0)] + [p for d in doors for p in d] + [(u1, 0), (u1, top), (u0, top)]
        inner = path if w != "b" else [(-lim, 0)] + path[1:-3] + [(lim, 0), (lim, top), (-lim, top)]
        paint = []
        if self.dado:
            paint.append(([(-lim, 0), (lim, 0), (lim, self.dado_h), (-lim, self.dado_h)], self.dado))
        if self.line:
            paint.append(([(-lim, self.dado_h), (lim, self.dado_h), (lim, self.dado_h + 0.03), (-lim, self.dado_h + 0.03)], self.line))
        paint += self.painted[w]
        zs = [0.12, 0.45, 1.9, 2.75] + ([] if self.dado else [1.0])
        parts = [S.FLAT.sheet("wall", inner, self.holes[w], paint, [-lim + 0.12, -lim + 0.7, lim - 0.7, lim - 0.12], zs, color=self.inside),
                 K.clean(S.FLAT.sheet("wall", path, self.holes[w], [], [], [0.5], depth=T, color=self.outside, flip=True))]
        for h in self.holes[w]:
            parts.append(S.FLAT.edge("wall", K.ccw(h), [(0.007, 0, 0), (0, 0.007, 45), (0, T, 90)], self.inside))
        for d in doors:
            parts.append(S.FLAT.edge("wall", d[::-1], [(0, 0, 90), (0, T, 90)], self.inside, closed=False))
        # the sectioned front edge of a side wall, and the outer corners of the back wall
        if w == "b":
            for x, s in ((u0, -1), (u1, 1)):
                q = [(x, 0, 0), (x, T, 0), (x, T, top), (x, 0, top)]
                parts.append(ll.mesh("wall", q, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], self.outside))
        else:
            x, s = (u0, -1) if w == "l" else (u1, 1)
            q = [(x, -0.012 + 0.012, 0), (x, T, 0), (x, T, 0.5), (x, 0, 0.5), (x, T, top), (x, 0, top)]
            fs = [(0, 1, 2, 3), (3, 2, 4, 5)]
            parts.append(ll.mesh("wall", q, fs if s > 0 else [f[::-1] for f in fs], CUT))
        self.add(ll.join("wall", parts), wall=w)
        if self.skirt:
            edges = [-lim]
            for d in doors:
                edges += [d[0][0] - 0.055, d[-1][0] + 0.055]
            edges.append(lim)
            for a, b in zip(edges[::2], edges[1::2]):
                a, b = max(a, -lim), min(b, lim)
                if b - a > 0.05:
                    self.add(box((b - a, 0.016, 0.10), ((a + b) / 2, 0, 0), self.skirt, r=0.005), wall=w)

    def finish(self, draft=False, ao=1.3, low=0.90, high=1.03):
        for w in self.walls:
            self._wall(w)
        xi, xo, yb = W / 2, W / 2 + T, D / 2
        if set(self.walls) == set("blr"):
            self.add(K.plate("cap", [(-xo, -yb), (-xi, -yb), (-xi, yb), (xi, yb), (xi, -yb), (xo, -yb), (xo, yb + T), (-xo, yb + T)], H - 0.03, H, CUT, r=0.008))
        elif "b" in self.walls:
            self.add(K.plate("cap", K.rrect(-xo if "l" not in self.walls else -xo, yb, xo, yb + T, 0), H - 0.03, H, CUT, r=0.008))
            for w, s in (("l", -1), ("r", 1)):
                if w in self.walls:
                    self.add(K.plate("cap", K.rrect(min(s * xi, s * xo), -yb, max(s * xi, s * xo), yb + 0.01, 0), H - 0.03, H, CUT, r=0.008))
        if "--parts" in sys.argv:
            K.report(self.parts + self.glass + [q[0] for q in self.moving], self.name)
        solid = ll.join("room", self.parts)
        solid.data.transform(Matrix.Translation((0, 0, FZ)))
        K.grade(solid, low, high, FZ, FZ + 1.4, sky=0.02)
        body = ll.join(self.name, plinth(self.plinth, self.accent) + [solid])
        clear = ll.join("clear", self.glass) if self.glass else None
        if clear:
            clear.data.transform(Matrix.Translation((0, 0, FZ)))
            clear.hide_render = True
        out = []
        for o, g, p, n in self.moving:
            for q in (o, g):
                if q:
                    q.data.transform(Matrix.Translation((0, 0, FZ)))
            if g:
                g.hide_render = True
            out.append((o, g, p + Vector((0, 0, FZ)), n))
        if "--draft" not in sys.argv:
            for o in [body] + [q[0] for q in out]:
                if o.data.materials[0].name != "LL_Screen":
                    K.ao(o, distance=ao, samples=40, floor=0.30)
        if clear:
            clear.hide_render = False
            body = ll.join(self.name, [body, clear])
        done = [body]
        for o, g, p, n in out:
            if g:
                g.hide_render = False
                o = ll.join(n, [o, g])
            done.append(K.pivot(o, p, n))
        return done


def plinth(color, accent):
    """The model-maker's base: soft corners, a shadow gap at the foot and one yellow line running all the way round."""
    x, y0, y1 = W / 2 + T + 0.26, -D / 2 - 0.34, D / 2 + T + 0.26
    out = K.rrect(-x, y0, x, y1, 0.34, 6)
    base = K.stack("plinth", out, [(0.05, 0.0), (0.05, 0.028), (0.0, 0.030), (0.0, 0.092), (0.0, 0.116), (0.0, FZ - 0.045), (0.006, FZ - 0.022), (0.022, FZ - 0.011), (0.045, FZ - 0.006)], color, angle=35, colors=[K.dim(color, 0.45), K.dim(color, 0.45), color, accent, color, color, color, color])
    return [base]


def chip_scatter(count, where, tones, size, z, rng, keep=None):
    """Terrazzo chips: loose four-sided flecks lying just above the floor."""
    vs, fs, cs = [], [], []
    for _ in range(count):
        x, y = where(rng)
        if keep and not keep(x, y):
            continue
        r, a = rng.uniform(*size), rng.uniform(0, math.tau)
        k = len(vs)
        for i in range(4):
            q = r * rng.uniform(0.6, 1.15)
            t = a + i * math.pi / 2 + rng.uniform(-0.35, 0.35)
            vs.append((x + q * math.cos(t), y + q * math.sin(t), z))
        fs.append((k, k + 1, k + 2, k + 3))
        cs.append(K.vary(rng.choice(tones), 0.08, rng))
    return K.clean(Room.quads("chips", vs, fs, cs))


def room_asset(name, **opt):
    return K.asset("sets", name, ao=False, size=(1100, 760), views=opt.pop("views", SET_VIEWS), **opt)


# ---------------------------------------------------------------- 1. preschool

@room_asset("SM_Set_Preschool")
def preschool():
    r = Room("SM_Set_Preschool", inside=ll.mix("cream", "white", 0.35), outside=ll.mix("sun", "cream", 0.55), skirt=ll.mix("timber", "cream", 0.35))
    rng = r.rng
    pale = ll.mix("timber", "cream", 0.55)
    r.boards(pale, 0.20, 1.4, 0.05)
    # a painted ring of sit-spots: where story time happens
    r.add(K.decal("sun", K.circle(1.62, 40), (0, -0.25, 0.002), ll.mix("mint", "white", 0.25), (0, 0, 0)), K.decal("sun", K.circle(1.40, 40), (0, -0.25, 0.0035), ll.mix("sun", "cream", 0.45), (0, 0, 0)))
    for i in range(10):
        a = math.tau * (i + 0.5) / 10
        r.add(K.decal("spot", K.circle(0.17, 14), (1.13 * math.cos(a), -0.25 + 1.13 * math.sin(a), 0.005), ("coral", "sea", "loop_yellow", "leaf_light", "lilac")[i % 5], (0, 0, 0)))
    # rolling hills along every wall
    def hills(u0, u1, seed, tone, low, amp):
        n = 22
        top = [(u0 + (u1 - u0) * k / n, low + amp * (math.sin(k / n * math.pi * 3 + seed) * 0.6 + math.sin(k / n * math.pi * 5 + seed * 2) * 0.4)) for k in range(n + 1)]
        return [(u0, 0.10), (u1, 0.10)] + top[::-1]
    for w, L in (("b", W / 2), ("l", D / 2), ("r", D / 2)):
        doors = {"r": (0.10, 1.12)}.get(w)
        spans = [(-L, L)] if not doors else [(-L, doors[0] - 0.055), (doors[1] + 0.055, L)]
        for a, b in spans:
            far, near = hills(a, b, 1.2 + ord(w), 0, 1.02, 0.16), hills(a, b, 3.1 + ord(w), 0, 0.72, 0.12)
            if w == "b":                              # keep the paint off the window
                far = [(x, z) for x, z in far if not (0.70 < x < 2.80 and z > 0.5)]
                k = next(i for i, p in enumerate(far) if i > 1 and p[0] < 0.70)
                far[k:k] = [(2.805, 1.0), (2.805, 0.68), (0.695, 0.68), (0.695, 1.0)]
                near = [(x, min(z, 0.665) if 0.62 < x < 2.88 else z) for x, z in near]
            r.add(K.decal("hill", far, (0, -0.0015, 0), ll.mix("mint", "white", 0.30)), K.decal("hill", near, (0, -0.003, 0), ll.mix("mint", "sage", 0.25)), wall=w)
    # window low enough for small people, with a rounded head
    r.window("b", 1.75, 0.72, 2.1, 1.25, cols=2, r=0.30, frame="white")
    r.window("l", -0.75, 1.02, 0.80, 0.80, cols=1, r=0.40, frame="loop_yellow", sill=False)
    r.window("l", 0.35, 1.32, 0.56, 0.56, cols=1, r=0.28, frame="coral", sill=False)
    r.door("r", 0.61, 1.02, 2.12, color="coral", frame="white", vision="round", arch=True)
    # low cubbies with bags, and pegs above
    p, cells = case(2.80, 0.86, 0.36, 5, 2, "timber", ll.mix("timber", "cream", 0.6), x=-1.90)
    tones = ("coral", "sea", "loop_yellow", "sage", "lilac", "teal", "pink", "orange", "sky", "terracotta")
    for i, (x0, x1, z0, z1) in enumerate(cells[0] + cells[1]):
        cx, c = (x0 + x1) / 2, tones[i]
        if i % 5 in (1, 4) and i < 5 or i == 7:
            p.append(box((x1 - x0 - 0.05, 0.27, z1 - z0 - 0.10), (cx, -0.035, z0), c, "LL_Gloss", r=0.02))
            p.append(K.decal("grip", K.rrect(cx - 0.05, z0 + 0.19, cx + 0.05, z0 + 0.215, 0.012, 2), (0, -0.3065, 0), K.dim(c, 0.55)))
        elif i % 3 == 0:
            p.append(K.slab("bag", (0.26, 0.15, 0.29), (cx, -0.20, z0), c, "LL_Cloth", r=0.05, taper=(0.85, 0.8)))
            p.append(K.slab("flap", (0.20, 0.03, 0.13), (cx, -0.285, z0 + 0.03), K.dim(c, 0.80), "LL_Cloth", r=0.014))
        else:
            p.append(A.book_run(x0 + 0.03, x1 - 0.12, z0, 0.26, rng, h=(0.16, 0.25), w=(0.02, 0.035)))
        p.append(K.decal("tag", K.circle(0.030, 10, (x0 + 0.075, z1 + 0.012)), (0, -0.3635, 0), c))
    p.append(box((2.80, 0.018, 0.09), (-1.90, 0, 1.24), "white", r=0.005))
    for i in range(10):
        x = -3.17 + i * 0.282
        p.append(ll.tube("peg", [(x, -0.016, 1.285), (x, -0.066, 1.300)], [0.011, 0.015], tones[i], "LL_Gloss", sides=6))
    for i, c in ((1, "sky"), (4, "loop_yellow"), (6, "coral"), (8, "sage")):
        x = -3.17 + i * 0.282
        if i % 2:
            p.append(K.lathe("hat", [(0.125, 0), (0.118, 0.010), (0.076, 0.016), (0.070, 0.06), (0.040, 0.088), (0, 0.094)], (x, -0.035, 1.235), c, "LL_Cloth", sides=12, rot=(90, 0, 0)))
        else:
            p.append(K.slab("bag", (0.20, 0.09, 0.24), (x, -0.075, 1.02), c, "LL_Cloth", r=0.035, taper=(0.8, 0.8)))
            p.append(ll.tube("strap", [(x - 0.05, -0.07, 1.25), (x, -0.055, 1.31), (x + 0.05, -0.07, 1.25)], 0.007, K.dim(c, 0.7), "LL_Cloth", sides=4, caps=False))
    r.add(p, wall="b")
    # a line of paintings held up with pegs
    line = [(-3.32 + 2.84 * k / 10, 2.02 - 0.05 * math.sin(math.pi * k / 10)) for k in range(11)]
    q = [ll.tube("string", [(x, -0.022, z) for x, z in line], 0.004, "timber", sides=4, caps=False)]
    for i, kind in enumerate(("house", "fish", "bus", "flower", "rainbow", "cat", "friends")):
        k = (i + 0.5) / 7
        x, z = -3.32 + 2.84 * k, 2.02 - 0.05 * math.sin(math.pi * k)
        tall = i in (3, 5)
        w, h = (0.25, 0.33) if tall else (0.34, 0.25)
        q.append(K.place(A.child_art(kind, w, h, i, tape=False), (x, -0.024, z - h / 2 + 0.01)))
        for d in (-0.35, 0.35):
            q.append(K.slab("clip", (0.013, 0.02, 0.045), (x + d * w, -0.030, z - 0.022), tones[(i + (d > 0)) % 10], "LL_Gloss", r=0))
    r.add(q, wall="b")
    # giraffe height chart
    g = A.Layers()
    spots = [(-0.02, 0.98), (0.035, 1.12), (-0.02, 1.27), (0.03, 1.40), (-0.13, 0.62), (0.02, 0.60), (0.13, 0.66), (-0.05, 0.75), (0.10, 0.78)]
    body = A.blob([(-0.24, 0.52), (-0.10, 0.46), (0.14, 0.46), (0.22, 0.60), (0.17, 0.80), (0.095, 0.98), (0.085, 1.45), (-0.045, 1.45), (-0.060, 1.00), (-0.18, 0.82)])
    for i, x in enumerate((-0.19, -0.07, 0.09, 0.18)):
        g.add(K.rrect(x - 0.032, 0.05, x + 0.032, 0.58, 0.02, 1), ll.mix("loop_yellow", "orange", 0.25), same=i > 0)
        g.add(K.rrect(x - 0.034, 0.05, x + 0.034, 0.10, 0.01, 1), "bark", same=i > 0)
    g.add(body, "loop_yellow")
    g.add(A.blob([(-0.07, 1.40), (0.07, 1.38), (0.20, 1.45), (0.235, 1.53), (0.17, 1.59), (0.05, 1.62), (-0.05, 1.56)]), "loop_yellow")
    g.add(A.blob([(0.15, 1.45), (0.215, 1.47), (0.235, 1.53), (0.19, 1.57), (0.14, 1.53)], 3), ll.mix("loop_yellow", "white", 0.5))
    g.line([(0.0, 1.60), (-0.01, 1.70)], 0.018, "orange").line([(0.05, 1.61), (0.055, 1.70)], 0.018, "orange", same=True)
    g.add(K.circle(0.020, 8, (-0.01, 1.71)), "bark").add(K.circle(0.020, 8, (0.055, 1.71)), "bark", same=True).add(A.leaf(0.12, 0.06, (-0.04, 1.57), -1.2), ll.mix("loop_yellow", "orange", 0.4), same=True)
    for i, (x, z) in enumerate(spots):
        g.add(K.round_poly([(x - 0.036, z - 0.028), (x + 0.032, z - 0.034), (x + 0.040, z + 0.026), (x - 0.024, z + 0.036)], 0.012, 1), "terracotta", same=i > 0)
    g.add(K.circle(0.013, 8, (0.085, 1.545)), "charcoal")
    g.add(K.rrect(0.28, 0.35, 0.36, 1.75, 0.012, 2), "white")
    for i in range(14):
        z = 0.42 + i * 0.096
        g.add(K.rrect(0.28, z, 0.28 + (0.075 if i % 5 == 0 else 0.042), z + 0.009, 0), ("coral", "sea", "leaf", "loop_yellow", "lilac")[i % 5] if i % 5 == 0 else "charcoal", same=i > 0)
    r.add(g.join("giraffe"), wall="l", u=1.55, z=0.0)
    # leaves that light up
    for x, z, s, turn in ((-2.75, 2.45, 0.50, 0.30), (-1.95, 2.58, 0.44, -0.25), (-1.10, 2.48, 0.50, 0.15)):
        o = K.plate("leaf", A.leaf(s, s * 0.52, (0, -s / 2), 0, 7), 0, 0.022, "leaf_light", "LL_Gloss", r=0.006, rot=(90, 0, 0))
        glow = [K.decal("glow", A.leaf(s * 0.80, s * 0.34, (0, -s * 0.40), 0, 7), (0, -0.0235, 0), ll.mix("leaf_yellow", "white", 0.45), mat="LL_Emit"), K.ribbon("vein", [(0, -s * 0.42), (0, s * 0.36)], 0.012, (0, -0.0250, 0), "leaf")]
        for k in (-0.2, 0.0, 0.2):
            for side in (-1, 1):
                glow.append(K.ribbon("vein", [(0, s * k), (side * s * 0.12, s * (k + 0.10))], 0.007, (0, -0.0252, 0), "leaf"))
        r.add(K.place(ll.join("leaflight", [o] + glow), (x, -0.02, z), (0, math.degrees(turn), 0)), wall="b")
    # a big leaf canopy to sit beneath, in the back right corner
    stem = [(3.36, 2.30, 0), (3.34, 2.28, 1.4), (3.15, 2.05, 2.35), (2.70, 1.55, 2.62)]
    r.add(ll.tube("stem", K.spline(stem, 3), [0.040] * 4 + [0.034] * 3 + [0.022] * 3, "leaf", "LL_Gloss", sides=7))
    vs, n, m = [], 9, 4
    L, wd = 1.75, 1.05
    for i in range(n + 1):
        t = i / n
        half = wd / 2 * math.sin(math.pi * min(1, t ** 0.75 * 0.985 + 0.012))
        for j in range(-m // 2, m // 2 + 1):
            s = j / (m / 2)
            vs.append(Vector((s * half, -L * t, 0.16 * math.sin(math.pi * t) - 0.20 * t * t - 0.16 * abs(s) ** 1.6 * half * 2)))
    fs = [(i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(n) for j in range(m)]
    turn = Matrix.Translation((2.90, 1.80, 2.60)) @ Matrix.Rotation(math.radians(-42), 4, "Z")
    for flip, dz, c in ((False, 0.012, "leaf_light"), (True, 0.0, ll.mix("leaf_light", "sun", 0.35))):
        o = ll.mesh("canopy", [v + Vector((0, 0, dz)) for v in vs], [f if flip else f[::-1] for f in fs], c, "LL_Gloss", smooth=True)
        if not flip:
            ll.paint(o, lambda p: ll.mix("leaf", "leaf_light", min(1, abs(p.x) * 3)))
        o.data.transform(turn)
        r.add(o)
    # soft bench below it
    seat = K.plate("bench", K.round_poly([(3.5, 2.5), (1.95, 2.5), (1.95, 2.08), (2.35, 2.04), (3.02, 1.42), (3.06, 0.95), (3.5, 0.95)], 0.12, 2)[::-1], 0, 0.24, "timber", r=0.012)
    r.add(seat, K.stack("cushion", K.round_poly([(3.48, 2.48), (2.00, 2.48), (2.00, 2.12), (2.38, 2.08), (3.06, 1.46), (3.10, 1.00), (3.48, 1.00)], 0.10, 2), [(0.02, 0.24), (0.0, 0.262), (0.0, 0.300), (0.03, 0.326)], ll.mix("teal", "mint", 0.45), "LL_Cloth", angle=60))
    for x, y, c, t in ((2.55, 2.30, "loop_yellow", 8), (3.28, 1.35, "coral", 80)):
        r.add(K.place(K.stack("pillow", K.rrect(-0.17, -0.17, 0.17, 0.17, 0.05, 3), [(0.05, -0.05), (0.0, 0.0), (0.05, 0.05)], c, "LL_Cloth", angle=70), (0, 0, 0), (66, 0, 0)))
        K.place(r.parts[-1], (0, 0, 0), (0, 0, -t))
        K.place(r.parts[-1], (x, y, 0.49))
    r.add(A.bunting(-2.35, 2.35, 2.88, 0.14, 11, 0.15), wall="r", u=0.0)
    return r.finish()


# ---------------------------------------------------------------- 2. classroom

def ceiling_fan(r, x, y0=2.42, reach=1.15, z=2.78, n=1):
    """A fan on a slim post and arm (the room has no ceiling); the blades turn as a separate object."""
    y = y0 - reach
    c = ll.mix("white", "steel", 0.25)
    r.add(K.pipe("fan_post", [(x, y0, 0), (x, y0, z + 0.30), (x, y, z + 0.30), (x, y, z + 0.05)], 0.024, c, "LL_Gloss", 6, bend=0.16, seg=3), K.lathe("foot", [(0.075, 0), (0.075, 0.012), (0.030, 0.026)], (x, y0, 0), c, "LL_Gloss", sides=10))
    p = [K.lathe("motor", [(0, -0.075), (0.070, -0.066), (0.112, -0.030), (0.112, 0.020), (0.040, 0.050), (0, 0.052)], (x, y, z), "white", "LL_Gloss", sides=12)]
    for i in range(3):
        b = K.plate("blade", K.round_poly([(0.09, -0.032), (0.24, -0.066), (0.62, -0.060), (0.62, 0.050), (0.24, 0.040), (0.09, 0.032)], 0.03, 1), -0.004, 0.004, ll.mix("white", "cream", 0.4), "LL_Gloss", r=0, rot=(9, 0, 0))
        p.append(K.place(b, (x, y, z - 0.01), (0, 0, 120 * i + 20 * n)))
    r.move(p, f"fan_{n}", (x, y, z))


@room_asset("SM_Set_Classroom")
def classroom():
    r = Room("SM_Set_Classroom", inside=ll.mix("cream", "white", 0.45), dado=ll.mix("sky", "white", 0.18), dado_h=1.12, line="sea", outside=ll.mix("sky", "cream", 0.40), skirt=ll.mix("sea", "charcoal", 0.35))
    r.terrazzo(ll.mix("cream", "concrete", 0.40), ("terracotta", "steel", "white", "sage", "bark"), tile=1.0)
    # whiteboard, with a tray, pens and a duster
    p = [K.plate("wb", K.rrect(-1.86, 0.86, 1.86, 2.14, 0.03, 2), 0, 0.030, ALU, "LL_Metal", r=0.007, rot=(90, 0, 0), holes=[K.rrect(-1.81, 0.91, 1.81, 2.09, 0)])]
    p.append(box((3.40, 0.085, 0.022), (0, -0.010, 0.846), ALU, "LL_Metal", r=0.006, bottom=False))
    for i, c in enumerate(("sea", "red", "charcoal", "leaf")):
        p.append(ll.tube("pen", [(0.72 + i * 0.15, -0.058, 0.877), (0.80 + i * 0.15, -0.058, 0.877), (0.835 + i * 0.15, -0.058, 0.877)], [0.009, 0.009, 0.007], c, "LL_Gloss", sides=6))
    p.append(K.slab("duster", (0.14, 0.05, 0.03), (0.30, -0.055, 0.868), "navy", r=0.006))
    for x, z, c in ((-1.68, 1.98, "coral"), (-1.58, 1.98, "loop_yellow"), (-1.48, 1.98, "teal")):
        p.append(K.lathe("magnet", [(0.017, 0), (0.015, 0.010), (0, 0.011)], (x, -0.027, z), c, "LL_Gloss", sides=10, rot=(90, 0, 0)))
    p.append(K.place(A.child_art("bus", 0.26, 0.19, 3, tape=False), (-1.60, -0.028, 1.86)))
    r.add(p, wall="b")
    r.move([K.screen("screen", 3.62, 1.18, (0, -0.022, 1.50), color=ll.mix("white", "sky", 0.08))], "screen", (0, -0.022, 1.50), "b")
    r.add(K.place(A.clock(0.165), (2.62, 0, 2.42)), wall="b")
    # louvred windows run along the right-hand wall
    for u in (-1.45, 0.15):
        r.window("r", u, 1.00, 1.42, 1.62, cols=2, louvre=9, transom=2.24, frame=ll.mix("white", "steel", 0.15))
    r.door("r", 1.72, 0.94, 2.10, color=ll.mix("sea", "navy", 0.25), frame="white", vision="slot")
    # pinboard and book shelf on the left
    r.add(A.pinboard(2.70, 1.10, 15, 4, frame="timber"), wall="l", u=0.15, z=1.86)
    r.add(A.bunting(-1.25, 1.55, 2.86, 0.10, 11, 0.13), wall="l")
    p, cells = case(2.70, 0.82, 0.32, 4, 2, "timber", x=0.15)
    for k, row in enumerate(cells):
        for i, (x0, x1, z0, z1) in enumerate(row):
            if (i + k) % 4 == 3:
                p.append(box((x1 - x0 - 0.05, 0.25, 0.22), ((x0 + x1) / 2, -0.03, z0), ("coral", "teal")[k], "LL_Gloss", r=0.02))
            else:
                p.append(A.book_run(x0 + 0.01, x1 - r.rng.uniform(0.02, 0.16), z0, 0.22, r.rng, h=(0.18, 0.29), w=(0.02, 0.042), gap=0.05))
    p.append(A.pot_plant((1.25, -0.16, 0.82), 0.42, "terracotta", "strap", 3))
    p.append(K.lathe("globe", [(0.07, 0), (0.07, 0.012), (0.014, 0.022), (0.012, 0.075)], (-0.80, -0.16, 0.82), "bark", "LL_Gloss", sides=12))
    p.append(ll.sphere("earth", 0.115, (-0.80, -0.16, 1.00), "sea", "LL_Gloss", detail=2))
    ll.paint(p[-1], "leaf", where=lambda c, n: math.sin(n.x * 5 + 1) + math.sin(n.y * 6 + 2) + math.sin(n.z * 5) > 0.75)
    p.append(ll.tube("arc", [(-0.80 + 0.13 * math.cos(a), -0.16, 1.00 + 0.13 * math.sin(a)) for a in (math.radians(d) for d in range(-110, 71, 30))], 0.006, "loop_yellow", "LL_Metal", sides=4))
    r.add(p, wall="l")
    r.add(socket(-1.60, 0.35), wall="l")
    ceiling_fan(r, -1.95, n=1)
    ceiling_fan(r, 1.95, n=2)
    return r.finish()


if __name__ == "__main__":
    import kit_sets_home  # noqa: F401  (home, bedroom)
    import kit_sets_modern  # noqa: F401  (office, clinic, makerspace)
    import kit_sets_study  # noqa: F401  (lab, lecture hall, library)
    import kit_sets_town  # noqa: F401  (canteen, garden, void deck)
    import kit_sets_work  # noqa: F401  (staff room, workshop)
    K.run()
