"""Two footbridges: the Helix at Marina Bay and Henderson Waves in the Southern Ridges."""
import math

import numpy as np
from mathutils import Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, mix, tone
from lm_model import Model


def _measure(path):
    """Distance along a 2D path, the way it runs, and the direction to its left."""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return s, t, np.stack([-t[:, 1], t[:, 0]], 1)


# ================================================================ 21. The Helix
def helix_bridge(deck_z=4.8):
    """deck_z: height of the walkway over the middle of the river, in metres above the promenade."""
    L = "helix_bridge"
    g, clear = Geo(211), Geo(212)
    rng = g.rng
    way = [(53.2, 68.0), (54.5, 64.1), (59.9, 48.6), (64.9, 33.3), (66.2, 28.3), (72.0, -.8), (75.4, -21.8), (76.1, -37.5), (76.9, -54.8), (76.4, -72), (75.6, -87.5), (72.5, -102.4), (69.5, -117.3), (68.5, -120.6), (62.6, -140.5), (60.0, -148.4), (53.1, -163.9), (45.5, -181.4), (36.0, -197.9)]
    N = 286
    P = k.spline(way, N)
    s, T, W = _measure(P)                                          # W points left of the way south: east, towards the road bridge
    total = s[-1]
    walk = lambda d: .35 + (deck_z - .35) * (1 - abs(1 - 2 * d / total) ** 4)
    lift, steel = 2.25, "B9C0C4"                                   # the walkway runs below the middle of the spiral

    def at(d, r, a):
        """A point r metres from the spiral's axis, at angle a (0 = left, 90 degrees = up), d metres along."""
        i = float(np.interp(d, s, np.arange(N)))
        i0 = min(N - 2, int(i))
        p, w = lerp(tuple(P[i0]), tuple(P[i0 + 1]), i - i0), lerp(tuple(W[i0]), tuple(W[i0 + 1]), i - i0)
        return Vector((p[0] + w[0] * r * math.cos(a), p[1] + w[1] * r * math.cos(a), walk(d) + lift + r * math.sin(a)))
    outer, inner = (6, 5.4, -36.0), (5, 4.7, 36.0)                 # tubes, radius, pitch: the two spirals turn opposite ways
    turn = lambda set_, q, d: TAU * q / set_[0] + TAU * d / set_[2]
    ds = np.linspace(0, total, N)
    for set_, r in ((outer, .15), (inner, .14)):
        for q in range(set_[0]):
            g.tube([at(d, set_[1], turn(set_, q, d)) for d in ds], r, steel, "LL_Metal", sides=7)
    d = 1.4
    while d < total - 1:                                           # slim rods tie one spiral to the other
        for q in range(6):
            a = turn(outer, q, d)
            near = sorted(range(5), key=lambda c: abs((turn(inner, c, d) - a + math.pi) % TAU - math.pi))[:2]
            for c in near:
                e = min(total, max(0, d + (1.3 if c == near[0] else -1.3)))
                g.tube([at(d, 5.4, a), at(e, 4.7, turn(inner, c, e))], .045, "AEB6BA", "LL_Metal", sides=3, caps=False)
        d += 2.8
    for d in np.arange(4.2, total - 3, 5.6):                       # and thin hoops keep each spiral round
        g.tube([at(d, 5.4, turn(outer, q, d)) for q in range(6)], .035, "AEB6BA", "LL_Metal", sides=3, closed=True, smooth=False)
    # canopies of tinted glass and steel mesh between the inner tubes, high on the sunny side
    m = 0
    for d in np.arange(6, total - 7, 1.4):
        kind = int(d // 16) % 3
        for q in range(5):
            a0, a1 = turn(inner, q, d), turn(inner, q, d + 1.4)
            mid = (a0 + TAU / 10) % TAU
            if not math.radians(38) < mid < math.radians(142) or kind == 2:
                continue
            for h in range(4):
                b0, b1 = a0 + TAU / 5 * h / 4, a0 + TAU / 5 * (h + 1) / 4
                c0, c1 = a1 + TAU / 5 * h / 4, a1 + TAU / 5 * (h + 1) / 4
                quad = [at(d, 4.62, b0), at(d + 1.4, 4.62, c0), at(d + 1.4, 4.62, c1), at(d, 4.62, b1)]
                if kind == 0:
                    clear.add(quad, [(0, 1, 2, 3)], clear.vary("6FB4C4", .08), "LL_GlassClear")
                    clear.add(quad, [(3, 2, 1, 0)], clear.vary("6FB4C4", .08), "LL_GlassClear")
                elif (h + m) % 2 == 0:
                    g.add(quad, [(0, 1, 2, 3)], "C3CACD", "LL_Cloth")
        m += 1
    # the walkway
    deck = lambda i, x, dz=0: (P[i][0] + W[i][0] * x, P[i][1] + W[i][1] * x, walk(s[i]) + dz)
    g.grid([[deck(i, x) for x in (3.1, 2.6, 0, -2.6, -3.1)] for i in range(N)], None, "LL_Paint", False, flip=True, cell=lambda i, j: g.vary("6E6B68" if j in (0, 3) else "A09A90", .04))
    g.grid([[deck(i, x, dz) for x, dz in ((-3.1, 0), (-3.1, -.35), (-1.2, -.7), (1.2, -.7), (3.1, -.35), (3.1, 0))] for i in range(N)], "8C9296", "LL_Paint", False, flip=True)
    for x in (-3.02, 3.02):
        g.tube([deck(i, x, 1.2) for i in range(0, N, 2)], .045, steel, "LL_Metal", sides=5)
        for i in range(0, N, 3):
            g.beam(deck(i, x), deck(i, x, 1.2), .05, .05, steel, "LL_Metal", caps=False)
        clear.grid([[deck(i, x, .08), deck(i, x, 1.08)] for i in range(0, N, 3)], "BBD5D8", "LL_GlassClear", False)
        clear.grid([[deck(i, x, .08), deck(i, x, 1.08)] for i in range(0, N, 3)], "BBD5D8", "LL_GlassClear", False, flip=True)
    # four round lookouts on the bay side
    for c in ((57.2, 25.0), (67.2, -37.8), (63.9, -101.0), (45.2, -161.3)):
        i = int(np.argmin(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1])))
        z, r = walk(s[i]), 4.6
        circle = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in (TAU * q / 36 for q in range(36))]
        g.prism(circle, z - .45, z - .01, "A9B0B3", top="A09A90", bottom=True)
        rail = [q for q in circle if math.dist(q, P[i]) > 4.2]
        far = max(range(len(rail)), key=lambda q: math.dist(rail[q - 1], rail[q]))
        rail = rail[far:] + rail[:far]
        g.tube([(*q, z + 1.2) for q in rail], .05, steel, "LL_Metal", sides=5)
        for q in rail:
            g.beam((*q, z), (*q, z + 1.2), .05, .05, steel, "LL_Metal", caps=False)
        clear.grid([[(*q, z + .08), (*q, z + 1.08)] for q in rail], "BBD5D8", "LL_GlassClear", False)
        clear.grid([[(*q, z + .08), (*q, z + 1.08)] for q in rail], "BBD5D8", "LL_GlassClear", False, flip=True)
        out = Vector((c[0] - P[i][0], c[1] - P[i][1], 0)).normalized()
        for q in (-2.4, 0, 2.4):
            v = Vector((*T[i], 0)) * q
            g.beam(Vector((*P[i], z - .8)) + v, Vector((*c, z - .55)) + v * 1.1 + out * 2.6, .3, .5, "8C9296", w2=.2, h2=.2)
    # upturned tripods on four oval piles
    for f in (45, 110, 175, 240):
        d = f / 285 * total
        i = int(np.argmin(abs(s - d)))
        c, t, w = Vector((*P[i], 0)), Vector((*T[i], 0)), Vector((*W[i], 0))
        oval = [tuple((c + w * 5.4 * math.cos(q) + t * 2.6 * math.sin(q)).xy) for q in (TAU * j / 28 for j in range(28))]
        g.prism(oval, -3.4, -1.7, "BDB8AC", top="C9C4B8", bottom=True)
        for x in (-2.4, 2.4):
            for e, y in ((-5.2, x * .62), (5.2, x * .62), (0, x * 1.75)):
                foot, head = c + w * x + Vector((0, 0, -1.8)), c + t * e + w * y + Vector((0, 0, walk(d) + lift - math.sqrt(max(0, 5.25 ** 2 - y * y))))
                g.tube([foot, head], [.2, .27], steel, "LL_Metal", sides=8)
    line = [tuple(P[i]) for i in range(0, N, 5)]
    ids = ["r18007977"] + ["w" + i for i in ("164881537", "164881553", "164881554", "164881555", "395120469", "687965211", "687965212", "687965213")]
    return Model(L, "The Helix", g, clear=clear, height=round(deck_z + lift + 5.55, 1), replaces=ids, outlines=[k.poly(L, "r18007977"), line], plan=(150, 40, (62, -66)), ao=5, extra={"deck_z": deck_z},
                 about="Two steel spirals wind round this 280 m footbridge. The shape was inspired by DNA, the code inside every living thing.",
                 source="https://www.coxarchitecture.com.au/project/the-helix-bridge/",
                 shots=[("bay", (-62, -8, 9), (66, -62, 4), 40, (260, 40)), ("walk", (*P[36], walk(s[36]) + 1.7), (*P[90], walk(s[90]) + 2.6), 20, (230, 45)), ("air", (-60, 40, 62), (66, -56, 2), 38, (240, 48)), ("close", (30, -16, 3), (72, -44, 5.5), 34, (250, 40))])


# ================================================================ 22. Henderson Waves
def henderson_waves(deck_z=36.0):
    """deck_z: height of the walkway above Henderson Road, in metres."""
    L = "henderson_waves"
    g = Geo(221)
    rng = g.rng
    # the mapped bridge, carried on along the mapped paths at either end to its full 274 m
    way = [(-99.3, 80.6), (-81.7, 61.3), (-78.6, 57.9), (-48.1, 27.6), (-29.0, 9.7), (-1.3, -10.3), (39.9, -29.2), (117.0, -55.7), (125.2, -59.1), (129.0, -61.0)]
    N = 275
    P = k.spline(way, N)
    s, T, W = _measure(P)
    total = s[-1]
    at = lambda d, x, z: Vector((*(np.array([np.interp(d, s, P[:, c]) for c in (0, 1)]) + np.array([np.interp(d, s, W[:, c]) for c in (0, 1)]) * x), z))
    road = float(s[int(np.argmin(np.hypot(P[:, 0] - 16, P[:, 1] + 18)))])  # the tall wave stands over the two carriageways
    spans, e = [], road - 57 / 2 - 72
    for length, h in ((24, -3.5), (24, 3.5), (24, -3.5), (57, 6.0), (24, -3.5), (24, 3.5), (24, -3.5)):
        spans.append((e, e + length, h))
        e += length
    half, steel, timber = 4.0, "DAD3B4", "7A5A3E"

    def wave(d):
        for a, b, h in spans:
            if a <= d <= b:
                return h * math.sin(math.pi * (d - a) / (b - a)) ** .9
        return 0.0

    def rib(d, u):
        """The curved shell in cross-section: over the walkway where the wave is up, under it where it is down."""
        h = wave(d)
        if h >= 0:
            p0, p1, p2 = (half, -.25), (half + .3 + .24 * h, .66 * h), (half - .74 * h, h)
        else:
            q = -h
            p0, p1, p2 = (half, -.25), (half - .12 * q, -.25 - 1.5 * q), (half - 2.05 * q, -.25 - .1 * q)
        x, z = (sum(c * p[i] for c, p in zip(((1 - u) ** 2, 2 * u * (1 - u), u * u), (p0, p1, p2))) for i in (0, 1))
        return at(d, x, deck_z + z)
    slats = [v for q in range(15) for v in (q / 15, (q + .74) / 15)]
    for a, b, h in spans:
        n = round((b - a) / 1.2)
        ds = [a + (b - a) * i / n for i in range(n + 1)]
        S = [[tuple(rib(d, u)) for u in slats] for d in ds]
        up = h > 0
        for flip in (False, True):                                 # cream steel outside, warm timber low down on the inside
            inside = flip != up
            g.grid(S, None, "LL_Paint", True, flip=flip, cell=lambda i, j: None if j % 2 else g.vary(timber if inside and up and j < 12 else steel, .035))
        for d in ds[1:-1:2]:
            g.tube([rib(d, u) for u in np.linspace(0, 1, 11)], .1, tone(steel, .92), sides=5, caps=False)
        g.tube([rib(d, 1) for d in ds], .3, steel, sides=8)
    ds = np.linspace(0, total, N)
    g.tube([at(d, half, deck_z - .25) for d in ds[::2]], .32, steel, sides=8)
    # the timber deck on its steel box
    boards = np.linspace(0, total, round(total / .55))
    edge = [(at(d, half - .15, deck_z), at(d, -half, deck_z)) for d in boards]
    tones = [rng.choice(("6F6257", "7B6D60", "665A50", "84766A")) for _ in boards]
    g.grid([[tuple(a), tuple(b)] for a, b in edge], None, "LL_Paint", False, flip=True, cell=lambda i, j: tones[i])
    g.grid([[tuple(at(d, x, deck_z + z)) for x, z in ((-half, 0), (-half, -.45), (-1.7, -1.5), (1.7, -1.5), (half - .15, -.45), (half - .15, 0))] for d in ds[::2]], tone(steel, .9), "LL_Paint", False, flip=True)
    # a curved timber bench wall along the wave's side wherever there is no hood, and an open rail along the other
    low = [d for d in ds if wave(d) <= .05]
    run = [low[0]]
    for d in low[1:] + [1e9]:
        if d - run[-1] > 1.6:
            if len(run) > 2:
                prof = [(half - .75, .02), (half - .62, .42), (half - .2, .5), (half + .02, .85), (half + .1, 1.25), (half + .28, 1.25), (half + .2, .4), (half + .1, -.2)]
                g.grid([[tuple(at(d2, x, deck_z + z)) for x, z in prof] for d2 in run], None, "LL_Paint", False, cell=lambda i, j: g.vary(timber if j < 4 else steel, .05))
            run = []
        run.append(d)
    for z in (.25, .5, .75, 1.0, 1.25):
        g.tube([at(d, -half + .05, deck_z + z) for d in ds[::2]], .055 if z > 1.2 else .022, "C4C6C2", "LL_Metal", sides=5 if z > 1.2 else 3)
    for d in np.arange(0, total + .1, 2.0):
        g.beam(at(d, -half + .05, deck_z - .1), at(d, -half + .05, deck_z + 1.27), .07, .1, "C4C6C2", "LL_Metal", caps=False)
    # pairs of concrete piers under every point where the wave crosses the deck
    for d in [spans[0][0]] + [b for _, b, _ in spans]:
        for off in (-2.1, 2.1):
            c = at(d + off, .2, 0)
            i = int(np.argmin(abs(s - d)))
            rot = math.atan2(W[i][1], W[i][0])
            for q in range(6):
                z0, z1 = q * (deck_z - 1.5) / 6, (q + 1) * (deck_z - 1.5) / 6
                w = 4.6 - .9 * (q + .5) / 6
                g.box((c.x, c.y, z0), (w, 1.5, z1 - z0 - .06), g.vary("B7B2A7", .035), rot=rot)
    line = [(-78.6, 57.9), (-48.1, 27.6), (-29.0, 9.7), (-1.3, -10.3), (39.9, -29.2), (117.0, -55.7)]
    return Model(L, "Henderson Waves", g, height=deck_z + 6.3, replaces=["w41665003"], outlines=[line], plan=(125, deck_z + 12, (14, 6)), ao=6, extra={"deck_z": deck_z},
                 about="Singapore's highest footbridge rolls like a wave, 36 m above Henderson Road. Its curved wooden ribs give shade and glow at night.",
                 source="https://en.wikipedia.org/wiki/Henderson_Waves",
                 shots=[("side", (-70, -128, 34), (14, -10, 33), 38, (215, 42)), ("deck", (*at(road - 52, -1.6, 0).xy, deck_z + 1.7), (*at(road + 12, .6, 0).xy, deck_z + 2.6), 22, (200, 48)), ("north", (92, 86, 44), (6, -8, 34), 38, (20, 42)), ("under", (44, -86, 12), (8, -14, 34), 30, (200, 40))])
