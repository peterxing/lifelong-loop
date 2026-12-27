"""Small flat pictures and wall-hung bits shared by the school props and the room sets. All made of coloured shapes, no words.

Everything here is modelled as if it hangs on a wall behind it: centred on x = 0, back at y = 0, facing -Y.
"""
import math
import random

import kit_util as K
import ll
from mathutils import Matrix, Vector

SKINS = ("F0C6A0", "D9A273", "B97A50", "8A5A3C", "E8B48C")


def star(r, points=5, inner=0.45, at=(0, 0), turn=0.0):
    return [(at[0] + r * (1 if k % 2 == 0 else inner) * math.sin(turn + k * math.pi / points), at[1] + r * (1 if k % 2 == 0 else inner) * math.cos(turn + k * math.pi / points)) for k in range(points * 2)]


def leaf(length, width, at=(0, 0), turn=0.0, n=5):
    """A pointed leaf outline growing along +z from `at`."""
    side = [(width / 2 * math.sin(math.pi * (i / n) ** 0.8), length * i / n) for i in range(n + 1)]
    pts = side + [(-x, z) for x, z in side[-2:0:-1]]
    c, s = math.cos(turn), math.sin(turn)
    return [(at[0] + x * c + z * s, at[1] - x * s + z * c) for x, z in pts]


def blob(points, step=4):
    return [(p[0], p[1]) for p in K.spline(points, step, closed=True)]


class Layers:
    """Stacks flat shapes a hair apart, so later ones sit on top."""

    def __init__(self, gap=0.0012):
        self.items, self.gap, self.y = [], gap, 0.0

    def add(self, outline, color, mat="LL_Paint", same=False):
        if not same:
            self.y -= self.gap
        self.items.append(K.decal("flat", outline, (0, self.y, 0), color, mat=mat))
        return self

    def line(self, points, width, color, closed=False, same=False):
        if not same:
            self.y -= self.gap
        self.items.append(K.ribbon("line", points, width, (0, self.y, 0), color, closed=closed))
        return self

    def join(self, name="picture"):
        return ll.join(name, self.items)


def child_art(kind, w=0.30, h=0.21, seed=0, tape=True, paper=None):
    """A child's painting on paper."""
    rng = random.Random(f"{kind}{seed}")
    p = Layers()
    p.add(K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.004, 1), paper or rng.choice(("white", ll.mix("sky", "white", 0.6), ll.mix("sun", "white", 0.65), ll.mix("mint", "white", 0.55), ll.mix("pink", "white", 0.6))))
    s = min(w, h) / 0.21
    q = lambda pts: [(x * s, z * s) for x, z in pts]
    if kind == "bus":
        p.add(q(K.rrect(-0.085, -0.048, 0.085, 0.036, 0.016, 2)), "loop_green").add(q(K.rrect(-0.085, -0.008, 0.085, 0.004, 0)), "loop_yellow")
        for i, a in enumerate((-0.072, -0.034, 0.004, 0.042)):
            p.add(q(K.rrect(a, 0.010, a + 0.027, 0.029, 0.003, 1)), "sky", same=i > 0)
        for i, a in enumerate((-0.05, 0.052)):
            p.add(q(K.circle(0.016, 9, (a, -0.052))), "charcoal", same=i > 0)
    elif kind == "house":
        p.add(q(K.rrect(-0.13 * w / 0.30, -0.105, 0.13 * w / 0.30, -0.060, 0.0)), "leaf_light").add(q(K.rrect(-0.050, -0.070, 0.036, 0.004, 0)), "cream").add(q([(-0.064, 0.002), (0.050, 0.002), (-0.007, 0.052)]), "terracotta")
        p.add(q(K.rrect(-0.020, -0.070, 0.000, -0.028, 0)), "sea").add(q(K.circle(0.022, 10, (0.082, 0.064))), "loop_yellow")
    elif kind == "friends":
        for i, (x, c) in enumerate(((-0.066, "coral"), (0.0, "sea"), (0.066, "loop_yellow"))):
            p.add(q([(x - 0.022, -0.066), (x + 0.022, -0.066), (x + 0.009, 0.006), (x - 0.009, 0.006)]), c, same=i > 0)
        for i, x in enumerate((-0.066, 0.0, 0.066)):
            p.add(q(K.circle(0.018, 9, (x, 0.024))), SKINS[(i * 2 + seed) % 5], same=i > 0)
        p.line(q([(-0.054, -0.020), (-0.033, -0.032), (-0.012, -0.020)]), 0.006 * s, SKINS[1]).line(q([(0.012, -0.020), (0.033, -0.032), (0.054, -0.020)]), 0.006 * s, SKINS[2], same=True)
    elif kind == "fish":
        p.add(q(K.rrect(-0.13 * w / 0.30, -0.100, 0.13 * w / 0.30, 0.085, 0.01, 1)), ll.mix("sea", "sky", 0.6))
        p.add(q(K.circle(0.052, 12, (-0.012, 0.0), 0.034)), "orange").add(q([(0.034, 0.0), (0.076, 0.030), (0.076, -0.030)]), "coral").add(q(K.circle(0.006, 7, (-0.040, 0.010))), "charcoal")
        for i, (x, z) in enumerate(((-0.085, 0.035), (-0.095, 0.058), (-0.080, 0.072))):
            p.add(q(K.circle(0.007, 7, (x, z))), "white", same=i > 0)
    elif kind == "flower":
        p.line(q([(0.0, -0.090), (0.004, -0.04), (0.0, 0.010)]), 0.008 * s, "leaf").add(q(leaf(0.05, 0.024, (0.002, -0.050), 1.0)), "leaf_light").add(q(leaf(0.05, 0.024, (0.002, -0.062), -1.0)), "leaf_light", same=True)
        for i in range(6):
            a = i * math.tau / 6
            p.add(q(K.circle(0.021, 8, (0.032 * math.cos(a), 0.034 + 0.032 * math.sin(a)))), ("magenta", "coral", "lilac")[seed % 3], same=i > 0)
        p.add(q(K.circle(0.019, 9, (0, 0.034))), "loop_yellow")
    elif kind == "rainbow":
        for i, c in enumerate(("red", "orange", "loop_yellow", "leaf_light", "sea", "lilac")):
            r = 0.092 - i * 0.012
            p.line(q([(r * math.cos(t), -0.050 + r * math.sin(t)) for t in (math.pi * k / 10 for k in range(11))]), 0.0124 * s, c, same=i > 0)
        for i, x in enumerate((-0.064, 0.064)):
            p.add(q(K.circle(0.030, 10, (x, -0.056), 0.018)), "white", same=i > 0)
    elif kind == "tree":
        p.add(q(K.rrect(-0.010, -0.090, 0.010, -0.010, 0)), "bark")
        for i, (x, z, r) in enumerate(((-0.040, 0.010, 0.034), (0.040, 0.012, 0.034), (0.0, 0.034, 0.042))):
            p.add(q(K.circle(r, 10, (x, z))), ("leaf", "leaf", "leaf_light")[i], same=i == 1)
        for i, (x, z) in enumerate(((-0.040, 0.012), (0.012, 0.046), (0.044, 0.008), (-0.010, 0.012))):
            p.add(q(K.circle(0.007, 6, (x, z))), "red", same=i > 0)
    elif kind == "cat":
        p.add(q(K.circle(0.044, 12, (0, -0.030), 0.038)), "orange").add(q(K.circle(0.034, 12, (0, 0.026))), ll.mix("orange", "sun", 0.35)).add(q([(-0.032, 0.036), (-0.010, 0.054), (-0.032, 0.074)]), "orange").add(q([(0.032, 0.036), (0.032, 0.074), (0.010, 0.054)]), "orange", same=True)
        p.add(q(K.circle(0.0045, 6, (-0.012, 0.030))), "charcoal").add(q(K.circle(0.0045, 6, (0.012, 0.030))), "charcoal", same=True).add(q([(-0.004, 0.020), (0.004, 0.020), (0, 0.015)]), "pink", same=True)
    elif kind == "rocket":
        p.add(q(K.rrect(-w * 0.42 / s, -h * 0.42 / s, w * 0.42 / s, h * 0.42 / s, 0.01, 1)), "navy").add(q([(-0.020, -0.045), (0.020, -0.045), (0.022, 0.010), (0.0, 0.062), (-0.022, 0.010)]), "white").add(q(K.circle(0.010, 9, (0, 0.012))), "sky")
        p.add(q([(-0.020, -0.045), (-0.038, -0.060), (-0.021, -0.015)]), "coral", same=True).add(q([(0.020, -0.045), (0.021, -0.015), (0.038, -0.060)]), "coral", same=True).add(q([(-0.012, -0.046), (0.0, -0.080), (0.012, -0.046)]), "loop_yellow", same=True)
        for i, (x, z) in enumerate(((-0.07, 0.05), (0.075, 0.03), (0.06, -0.05), (-0.08, -0.03))):
            p.add(q(star(0.009, 4, 0.4, (x, z))), "sun", same=i > 0)
    if tape:
        p.add([(-0.026, h / 2 - 0.012), (0.026, h / 2 - 0.014), (0.024, h / 2 + 0.012), (-0.024, h / 2 + 0.014)], ll.mix(rng.choice(("sun", "mint", "pink", "sky")), "white", 0.35))
    o = p.join("painting")
    return K.place(o, (0, 0, 0), (0, rng.uniform(-3, 3), 0))


KINDS = ("bus", "house", "friends", "fish", "flower", "rainbow", "tree", "cat", "rocket")


def notices(w, h, count, seed=1, sizes=((0.21, 0.297), (0.297, 0.21), (0.15, 0.21), (0.12, 0.12))):
    """Papers on a pinboard, laid out in loose columns so they never overlap. Returns one object centred on the board."""
    rng = random.Random(seed)
    p, done, tries = [], [], 0
    while len(done) < count and tries < 900:
        tries += 1
        a, b = rng.choice(sizes)
        x, z = rng.uniform(-w / 2 + a / 2 + 0.03, w / 2 - a / 2 - 0.03), rng.uniform(-h / 2 + b / 2 + 0.03, h / 2 - b / 2 - 0.03)
        if any(abs(x - q[0]) < (a + q[2]) / 2 + 0.018 and abs(z - q[1]) < (b + q[3]) / 2 + 0.018 for q in done):
            continue
        done.append((x, z, a, b))
        l = Layers()
        tone = rng.choice(("white", "white", ll.mix("sky", "white", 0.5), ll.mix("sun", "white", 0.45), ll.mix("mint", "white", 0.4), ll.mix("pink", "white", 0.5), ll.mix("lilac", "white", 0.5)))
        l.add(K.rrect(-a / 2, -b / 2, a / 2, b / 2, 0), tone)
        if b > 0.2:
            l.add(K.rrect(-a * 0.38, b * 0.26, a * 0.38, b * 0.40, 0), rng.choice(("teal", "coral", "sea", "loop_yellow", "plum")))
            for k in range(3):
                l.add(K.rrect(-a * 0.38, b * (0.14 - k * 0.12), a * rng.uniform(0.10, 0.38), b * (0.14 - k * 0.12) + 0.008, 0), ll.mix("steel", "white", 0.2), same=k > 0)
        l.add(K.circle(0.008, 6, (0, b * 0.45)), rng.choice(("red", "sea", "loop_yellow", "leaf")))
        p.append(K.place(l.join("note"), (x, 0, z), (0, rng.uniform(-3, 3), 0)))
    return ll.join("notices", p)


def pinboard(w, h, count, seed=1, cork=None, frame="timber", **kw):
    """A framed cork or felt board with papers, back at y = 0."""
    cork = cork or ll.mix("timber", "cream", 0.18)
    p = [K.plate("frame", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.012, 1), 0, 0.028, frame, r=0.006, holes=[K.rrect(-w / 2 + 0.035, -h / 2 + 0.035, w / 2 - 0.035, h / 2 - 0.035, 0)], rot=(90, 0, 0)),
         K.decal("cork", K.rrect(-w / 2 + 0.02, -h / 2 + 0.02, w / 2 - 0.02, h / 2 - 0.02, 0), (0, -0.012, 0), cork)]
    if count:
        p.append(K.place(notices(w - 0.09, h - 0.09, count, seed, **kw), (0, -0.0125, 0)))
    return ll.join("pinboard", p)


def clock(r=0.16, rim="charcoal", hands=(10, 10)):
    """A wall clock with ticks, no numerals."""
    p = [K.lathe("rim", [(r, 0), (r, 0.022), (r * 0.93, 0.034), (r * 0.88, 0.030), (r * 0.87, 0.018), (0, 0.018)], color=rim, mat="LL_Gloss", sides=20, rot=(90, 0, 0), colors=[rim, rim, rim, rim, "white"])]
    for i in range(12):
        a = i * math.tau / 12
        b = r * (0.66 if i % 3 == 0 else 0.72)
        t = 0.008 if i % 3 == 0 else 0.005
        c, s = math.cos(a), math.sin(a)
        p.append(K.decal("tick", [(b * s - t * c, b * c + t * s), (b * s + t * c, b * c - t * s), (r * 0.8 * s + t * c, r * 0.8 * c - t * s), (r * 0.8 * s - t * c, r * 0.8 * c + t * s)], (0, -0.0195, 0), "charcoal"))
    for turn, L, t in (((hands[0] + hands[1] / 60) / 12, 0.45, 0.009), (hands[1] / 60, 0.68, 0.006)):
        a = turn * math.tau
        c, s = math.cos(a), math.sin(a)
        p.append(K.decal("hand", [(-t * c - 0.12 * r * s, t * s - 0.12 * r * c), (t * c - 0.12 * r * s, -t * s - 0.12 * r * c), (t * 0.6 * c + L * r * s, -t * 0.6 * s + L * r * c), (-t * 0.6 * c + L * r * s, t * 0.6 * s + L * r * c)], (0, -0.021 - t * 0.2, 0), "charcoal"))
    p.append(K.decal("cap", K.circle(r * 0.07, 8), (0, -0.0245, 0), "coral"))
    return ll.join("clock", p)


def framed(w, h, kind="sea", frame="timber", mount=0.05, seed=1):
    """A framed picture: sea, hills, family, couple, grad, moon, leaf."""
    p = [K.plate("frame", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.004, 1), 0, 0.022, frame, r=0.005, holes=[K.rrect(-w / 2 + 0.018, -h / 2 + 0.018, w / 2 - 0.018, h / 2 - 0.018, 0)], rot=(90, 0, 0))]
    l = Layers(0.0010)
    l.y = -0.008
    l.add(K.rrect(-w / 2 + 0.01, -h / 2 + 0.01, w / 2 - 0.01, h / 2 - 0.01, 0), "white")
    a, b = w / 2 - 0.018 - mount * min(w, h), h / 2 - 0.018 - mount * min(w, h)
    box = K.rrect(-a, -b, a, b, 0)
    if kind == "sea":
        l.add(box, ll.mix("sky", "white", 0.35)).add([(-a, -b), (a, -b), (a, -b * 0.05), (a * 0.3, b * 0.02), (-a * 0.4, -b * 0.08), (-a, b * 0.02)], "sea").add([(-a, -b), (a, -b), (a, -b * 0.60), (0, -b * 0.45), (-a, -b * 0.62)], "sun").add(K.circle(min(a, b) * 0.20, 10, (a * 0.45, b * 0.52)), "coral")
    elif kind == "hills":
        l.add(box, ll.mix("sun", "white", 0.5)).add([(-a, -b), (a, -b), (a, b * 0.25), (a * 0.45, b * 0.42), (-a * 0.1, b * 0.05), (-a * 0.6, b * 0.30), (-a, b * 0.10)], ll.mix("sage", "white", 0.25)).add([(-a, -b), (a, -b), (a, -b * 0.30), (a * 0.2, -b * 0.02), (-a * 0.5, -b * 0.35), (-a, -b * 0.15)], "sage")
    elif kind == "moon":
        l.add(box, "navy").add(K.circle(min(a, b) * 0.40, 14, (a * 0.15, b * 0.25)), ll.mix("sun", "white", 0.4)).add([(-a, -b), (a, -b), (a, -b * 0.45), (0, -b * 0.20), (-a, -b * 0.55)], "plum")
    elif kind == "leaf":
        l.add(box, ll.mix("cream", "white", 0.4)).add(leaf(b * 1.5, a * 0.75, (0, -b * 0.75), 0.12), "loop_green").line([(0, -b * 0.8), (b * 0.10, b * 0.45)], min(a, b) * 0.05, ll.mix("mint", "white", 0.2))
    else:
        l.add(box, {"family": ll.mix("sky", "white", 0.4), "couple": ll.mix("pink", "white", 0.4), "grad": ll.mix("mint", "white", 0.3)}.get(kind, "sky"))
        rng = random.Random(seed)
        n = {"family": 4, "couple": 2, "grad": 1}[kind]
        for i in range(n):
            x = (i - (n - 1) / 2) * a * (1.55 / n if n > 1 else 0)
            tall = b * ((0.62, 0.70, 0.36, 0.44)[i] if n == 4 else 0.62)
            skin = SKINS[(seed + i) % 5]
            r = min(a * (0.62 / n + 0.12), b * 0.30) * (0.8 if n == 4 and i > 1 else 1)
            c = ("sea", "coral", "loop_yellow", "teal")[(i + seed) % 4] if kind != "grad" else "navy"
            l.add(K.round_poly([(x - r * 1.25, -b), (x + r * 1.25, -b), (x + r * 1.1, tall - b - r * 0.2), (x - r * 1.1, tall - b - r * 0.2)], r * 0.6, 2), c)
            l.add(K.circle(r * 0.86, 10, (x, tall - b + r * 0.62)), skin)
            l.add([(x + r * 0.92 * math.cos(t), tall - b + r * 0.70 + r * 0.92 * math.sin(t)) for t in (math.radians(d) for d in (10, 45, 90, 135, 170))], ("charcoal", "bark_dark", "charcoal", "steel")[(i + seed) % 4])
            if kind == "grad":
                l.add([(x - r * 1.5, tall - b + r * 1.45), (x, tall - b + r * 1.05), (x + r * 1.5, tall - b + r * 1.45), (x, tall - b + r * 1.85)], "charcoal")
    p.append(l.join())
    return ll.join("framed", p)


def sticky(x, z, color, size=0.075, turn=0.0, lines=2):
    """A sticky note with its foot curling off the wall."""
    s = size / 2
    o = ll.mesh("sticky", [(-s, -0.0015, s), (s, -0.0015, s), (s, -0.004, 0), (-s, -0.004, 0), (s * 0.98, -0.014, -s), (-s * 0.98, -0.014, -s)], [(3, 2, 1, 0), (5, 4, 2, 3)], color)
    K.clean(o)
    p = [o]
    for k in range(lines):
        a = s * (0.7 if k % 2 == 0 else 0.35)
        p.append(K.decal("mark", K.rrect(-s * 0.7, s * (0.42 - 0.38 * k), a, s * (0.42 - 0.38 * k) + size * 0.05, 0), (0, -0.0042, 0), K.dim(color, 0.55)))
    return K.place(ll.join("sticky", p), (x, 0, z), (0, turn, 0))


def bunting(x0, x1, z, sag=0.12, count=9, size=0.14, tones=("coral", "loop_yellow", "teal", "pink", "sky")):
    """Little flags on a string."""
    p, f = [], lambda t: z - sag * 4 * t * (1 - t)
    p.append(K.ribbon("string", [(x0 + (x1 - x0) * k / 8, f(k / 8)) for k in range(9)], 0.006, (0, -0.010, 0), "white"))
    for i in range(count):
        t = (i + 0.5) / count
        x, y = x0 + (x1 - x0) * t, f(t)
        p.append(K.decal("flag", [(x - size / 2, y), (x, y - size), (x + size / 2, y)], (0, -0.012, 0), tones[i % len(tones)]))
    return ll.join("bunting", p)


def book_run(x0, x1, z, depth, rng, h=(0.17, 0.27), w=(0.022, 0.050), tones=None, gap=0.0, front=0.0, room=None):
    """A row of books standing on a shelf at height z, spines facing -Y at y = -depth..., about six triangles a book.

    Returns one light mesh: spines, tops and the bits of cover that show beside a shorter neighbour.
    """
    tones = tones or ("sea", "coral", "loop_yellow", "sage", "teal", "terracotta", "navy", "cream", "plum", "mint", "orange", "brick", "lilac", "loop_green")
    vs, fs, cs = [], [], []
    x, books = x0, []
    limit = room or 9
    while x < x1 - w[0]:
        b = min(rng.uniform(*w), x1 - x)
        t = min(rng.uniform(*h), limit)
        books.append((x, x + b, t, K.vary(rng.choice(tones), 0.10, rng), rng.uniform(0, 0.02)))
        x += b
        if gap and rng.random() < gap:
            x += rng.uniform(0.04, 0.12)
            books.append(None)

    def quad(a, b, c, d, col):
        k = len(vs)
        vs.extend((a, b, c, d))
        fs.append((k, k + 1, k + 2, k + 3))
        cs.append(col)

    real = [(i, b) for i, b in enumerate(books) if b]
    for i, (a, b, t, col, back) in real:
        y0, y1 = -front - back, -depth
        y0 = -(depth) + back                         # spine line, slightly uneven
        y1 = -(front)
        quad((a, y0, z), (b, y0, z), (b, y0, z + t), (a, y0, z + t), col)
        quad((a, y0, z + t), (b, y0, z + t), (b, y1, z + t), (a, y1, z + t), ll.mix("cream", "white", 0.3))
        left = books[i - 1] if i and books[i - 1] else None
        right = books[i + 1] if i + 1 < len(books) and books[i + 1] else None
        lo = left[2] if left else 0
        if lo < t - 0.004:
            quad((a, y1, z + lo), (a, y0, z + lo), (a, y0, z + t), (a, y1, z + t), K.dim(col, 0.8))
        lo = right[2] if right else 0
        if lo < t - 0.004:
            quad((b, y0, z + lo), (b, y1, z + lo), (b, y1, z + t), (b, y0, z + t), K.dim(col, 0.8))
        if t > 0.2 and b - a > 0.030 and rng.random() < 0.6:
            quad((a, y0 - 0.0008, z + t * 0.72), (b, y0 - 0.0008, z + t * 0.72), (b, y0 - 0.0008, z + t * 0.80), (a, y0 - 0.0008, z + t * 0.80), ll.mix(col, "loop_cream", 0.7))
    o = ll.mesh("books", vs, fs, "white")
    at = o.data.color_attributes["Color"]
    for p, c in zip(o.data.polygons, cs):
        for li in p.loop_indices:
            at.data[li].color = (*ll.rgb(c), 1)
    return o


def files(x0, x1, z, depth, rng, tones=("navy", "charcoal", "teal", "coral", "sage"), h=0.315, w=0.072, front=0.0):
    """Lever-arch files with blank labels."""
    parts, x = [], x0
    vs, fs, cs = [], [], []

    def quad(a, b, c, d, col):
        k = len(vs)
        vs.extend((a, b, c, d))
        fs.append((k, k + 1, k + 2, k + 3))
        cs.append(col)

    col = K.vary(rng.choice(tones), 0.05, rng)
    first = True
    while x + w <= x1 + 1e-6:
        if rng.random() < 0.28:
            col = K.vary(rng.choice(tones), 0.05, rng)
        b = x + w - 0.004
        y0, y1 = -depth, -front
        quad((x, y0, z), (b, y0, z), (b, y0, z + h), (x, y0, z + h), col)
        quad((x, y0, z + h), (b, y0, z + h), (b, y1, z + h), (x, y1, z + h), K.dim(col, 0.85))
        quad((x + 0.010, y0 - 0.001, z + h * 0.48), (b - 0.010, y0 - 0.001, z + h * 0.48), (b - 0.010, y0 - 0.001, z + h * 0.86), (x + 0.010, y0 - 0.001, z + h * 0.86), "white")
        quad((x + w / 2 - 0.013, y0 - 0.001, z + h * 0.13), (x + w / 2 + 0.009, y0 - 0.001, z + h * 0.13), (x + w / 2 + 0.009, y0 - 0.001, z + h * 0.20), (x + w / 2 - 0.013, y0 - 0.001, z + h * 0.20), "steel")
        if first:
            quad((x, y1, z), (x, y0, z), (x, y0, z + h), (x, y1, z + h), K.dim(col, 0.8))
            first = False
        x += w
    quad((x - 0.004, y0, z), (x - 0.004, y1, z), (x - 0.004, y1, z + h), (x - 0.004, y0, z + h), K.dim(col, 0.8))
    o = ll.mesh("files", vs, fs, "white")
    at = o.data.color_attributes["Color"]
    for p, c in zip(o.data.polygons, cs):
        for li in p.loop_indices:
            at.data[li].color = (*ll.rgb(c), 1)
    return o


def pot_plant(at, size=0.5, pot="terracotta", kind="broad", seed=1, pot_h=None):
    """A potted plant: broad (rubber-plant leaves), strap (snake plant), fern, trailing."""
    rng = random.Random(seed)
    ph = pot_h or size * 0.34
    pr = ph * 0.52
    p = [K.lathe("pot", [(pr * 0.72, 0), (pr * 0.97, ph * 0.86), (pr * 1.06, ph * 0.88), (pr * 1.06, ph), (pr * 0.92, ph), (0, ph * 0.90)], color=pot, sides=10, colors=[pot, pot, pot, pot, "bark_dark"])]
    vs, fs, cols, sway = [], [], [], []
    base = Vector((0, 0, ph * 0.86))
    if kind == "strap":
        for i in range(11):
            a = i * 2.4
            K.blade(vs, fs, cols, sway, base + Vector((math.cos(a), math.sin(a), 0)) * pr * 0.35, a, (size - ph) * rng.uniform(0.7, 1.08), size * 0.085, math.radians(rng.uniform(74, 86)), math.radians(rng.uniform(4, 16)), ("leaf_dark", ll.mix("leaf", "leaf_yellow", 0.35)), segs=2, wide_at=0.4, tip=0.05)
    elif kind == "fern":
        for i in range(16):
            K.blade(vs, fs, cols, sway, base, i * 2.4, (size - ph * 0.6) * rng.uniform(0.7, 1.05), size * 0.13, math.radians(rng.uniform(45, 78)), math.radians(rng.uniform(80, 125)), ("leaf_dark", "leaf_light"), segs=4, wide_at=0.35)
    elif kind == "trailing":
        for i in range(14):
            K.blade(vs, fs, cols, sway, base, i * 2.4, size * rng.uniform(0.6, 1.2), size * 0.10, math.radians(rng.uniform(20, 50)), math.radians(rng.uniform(100, 140)), ("leaf", ll.mix("leaf_light", "cream", 0.25)), segs=4, wide_at=0.5)
    else:
        n = 15
        for i in range(n):
            a, t = i * 2.4, i / n
            z = base + Vector((0, 0, (size - ph) * (0.15 + 0.65 * t)))
            L = size * rng.uniform(0.30, 0.38) * (1.1 - 0.35 * t)
            K.blade(vs, fs, cols, sway, z, a, L, L * 0.52, math.radians(20 + 50 * t), math.radians(55), ("leaf_dark", ll.mix("leaf", "leaf_light", 0.3 + 0.5 * t)), segs=3, wide_at=0.5)
        p.append(ll.tube("stem", [base - Vector((0, 0, 0.02)), base + Vector((0.01, 0, (size - ph) * 0.45)), base + Vector((0, 0.01, (size - ph) * 0.85))], [size * 0.016, size * 0.012, size * 0.006], "leaf_dark", sides=5, caps=False))
    p.append(K.leaf_object("leaves", vs, fs, cols, [s * 0.25 for s in sway], soften=0.35))
    return K.place(ll.join("plant", p), at)
