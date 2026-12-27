"""Places of learning: The Hive, NTU's art school, UTown and LASALLE."""
import math

import numpy as np
from mathutils import Matrix, Vector

import lm_kit as k
from lm_kit import Geo, TAU, lerp, mix, tone
from lm_model import Model


# ================================================================ 8. The Hive
def the_hive():
    L = "the_hive"
    g = Geo(81)
    rng = g.rng
    o = k.poly(L, "w389084380")
    # the mapped outline is cut at its sixteen inner corners: twelve towers of rooms and four stair and lift shafts
    cuts = [(-18.2, -10.1), (-15.6, -13.2), (-15.6, -23.8), (-2.9, -14.5), (4.4, -16.0), (8.5, -9.8), (12.9, -6.5), (16.5, -3.4), (17.0, 1.5), (16.8, 7.1), (21.5, 15.8), (10.6, 17.9), (3.7, 21.0), (-3.0, 12.6), (-15.0, 3.5), (-18.9, -4.0)]
    pods = [0, 0, 8, 6, 7, 6, 0, 7, 0, 6, 8, 6, 7, 7, 6, 7]
    idx = [min(range(len(o)), key=lambda i: math.dist(o[i], c)) for c in cuts]
    fh, n = 4.05, 26
    clay = ("CBA17C", "BF9370", "D6B08C", "B58865", "C79C78", "D0A985")
    lobes = []
    for i in range(16):
        a, b = idx[i], idx[(i + 1) % 16]
        run = [o[(a + j) % len(o)] for j in range((b - a) % len(o) + 1)]
        lobes.append(k.spline(run, n + 1))

    def ring_of(P):
        """The lobe closed with a glass wall that bows out towards the atrium."""
        p, q = P[-1], P[0]
        d = q - p
        inward = np.array((-d[1], d[0])) * -1
        inward /= max(np.linalg.norm(inward), 1e-6)
        bow = min(2.8, np.linalg.norm(d) * .42)
        return [p + d * u + inward * bow * math.sin(math.pi * u) for u in (j / 8 for j in range(9))]

    def runs(amp):
        out = []
        while len(out) <= n:
            out += [rng.uniform(0, amp)] * rng.randint(3, 7)
        return out[:n + 1]
    tops = {}
    for i, P0 in enumerate(lobes):
        mid = (P0[0] + P0[-1]) / 2
        if not pods[i]:                                            # shafts: bronze metal, ribbed from ground to roof
            P = P0
            loop = [tuple(p) for p in P] + [tuple(p) for p in ring_of(P)[1:-1]]
            h = 31.2 if i != 1 else 34.0
            for f in range(8):
                g.walls(loop, f * h / 8 + .12, (f + 1) * h / 8 - .12, g.vary("6E5848", .05), "LL_Paint")
                g.band(loop, -.05, .12, (f + 1) * h / 8 - .12, (f + 1) * h / 8 + .12, "54443A")
            g.cap(loop, h + .1, "7C6A5C")
            t = np.gradient(P, axis=0)
            t /= np.linalg.norm(t, axis=1)[:, None]
            for j in range(1, n, 1):
                nx, ny = t[j][1], -t[j][0]
                g.beam((P[j][0] + nx * .16, P[j][1] + ny * .16, .1), (P[j][0] + nx * .16, P[j][1] + ny * .16, h + .6), .1, .34, "4F4038", up=(nx, ny, 0), caps=False)
            continue
        for f in range(pods[i]):
            z0 = .12 + f * fh
            s = .83 + .17 * min(1, (f + .5) / 6.2) ** .8            # towers taper in towards the ground
            P = mid + (P0 - mid) * s
            t = np.gradient(P, axis=0)
            t /= np.linalg.norm(t, axis=1)[:, None]
            N = np.stack([t[:, 1], -t[:, 0]], 1)
            q = lambda j, d, z: (P[j][0] + N[j][0] * d, P[j][1] + N[j][1] * d, z)
            back = ring_of(P)
            if f == 0 and i in (4, 9, 11, 14):                     # some towers stand on columns over an open ground floor
                for j in range(3, n, 5):
                    g.tube([q(j, -1.1, 0), q(j, -1.0, fh + .1)], .36, "CFC3B6", sides=10, caps=False)
                g.grid([[q(j, -2.0, 0), q(j, -2.0, fh)] for j in range(n + 1)], None, "LL_Glass", True, cell=lambda j, c: g.vary("4C5C5E", .1))
                g.cap([q(j, 0, 0)[:2] for j in range(n + 1)] + [tuple(p) for p in back[1:-1]], z0 + fh, "CFC3B6", up=False)
                continue
            g.grid([[q(j, -.42, z0), q(j, -.42, z0 + .52)] for j in range(n + 1)], None, "LL_Glass", True, cell=lambda j, c: g.vary("3D4343", .12))
            zb, h, C = z0 + .52, fh - .52, 8
            prof = lambda v: .34 * math.sin(math.pi * min(1, .10 + v * .86)) ** .8 + .22 * v - .16
            prev = [-.42] * (n + 1)
            for c in range(C):                                     # eight hand-pressed courses of clay-coloured concrete
                off, base = runs(.085), rng.choice(clay)
                shade = [tone(base, rng.uniform(.90, 1.07))] * 2
                while len(shade) < n + 7:
                    shade += [tone(rng.choice((base, rng.choice(clay))), rng.uniform(.88, 1.07))] * rng.randint(2, 6)
                lo = [prof(c / C) + .055 + off[j] for j in range(n + 1)]
                hi = [prof((c + 1) / C) + off[j] for j in range(n + 1)]
                za, zc = zb + h * c / C, zb + h * (c + 1) / C
                g.grid([[q(j, prev[j], za), q(j, lo[j], za)] for j in range(n + 1)], tone("A98A72", .9), "LL_Paint", False)
                g.grid([[q(j, lo[j], za), q(j, hi[j], zc)] for j in range(n + 1)], None, "LL_Paint", True, cell=lambda j, w: shade[j])
                prev = hi
            g.grid([[q(j, prev[j], zb + h), q(j, -.42, zb + h)] for j in range(n + 1)], "D8C6B4", "LL_Paint", False)
            g.grid([[(*p, z0 + .3), (*p, z0 + fh - .35)] for p in back], None, "LL_Glass", False, cell=lambda j, c: g.vary(("5C7376", "6E878A", "7A8F8C")[(j + f) % 3], .1))
            for p in back[1:-1]:
                g.beam((*p, z0 + .3), (*p, z0 + fh - .35), .09, .12, "4A4440", caps=False)
        P = mid + (P0 - mid) * (.83 + .17 * min(1, (pods[i] - .5) / 6.2) ** .8)
        loop = k.ccw([tuple(p) for p in P] + [tuple(p) for p in ring_of(P)[1:-1]])
        tops[i] = (loop, .12 + pods[i] * fh)

    # roof gardens on every tower; the two tallest wear a shading ring
    for i, (loop, z) in tops.items():
        rim = k.offset(loop, .16)
        g.band(rim, -.42, .08, z - .05, z + .75, "DCC2A9", inner=True)
        g.cap(k.offset(loop, -.2), z + .35, "6B5140")
        cx, cy = k.centroid(loop)
        R = math.sqrt(k.area(loop) / math.pi)
        for _ in range(round(R * 9)):
            a, r = rng.uniform(0, TAU), R * math.sqrt(rng.uniform(.02, 1)) * 1.1
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if k.inside(p, k.offset(loop, -.3)):
                g.tuft((*p, z + .35), (0, 0, 1), rng.uniform(.9, 1.9), rng.choice(("leaf", "leaf_dark", "leaf_light", "sage", "4F8F3C")), 8, droop=.12)
        for _ in range(3):
            a, r = rng.uniform(0, TAU), R * rng.uniform(.1, .55)
            if k.inside((cx + r * math.cos(a), cy + r * math.sin(a)), loop):
                g.tree((cx + r * math.cos(a), cy + r * math.sin(a), z + .3), rng.uniform(2.8, 4.6) if pods[i] < 8 else 2.6, blobs=3)
        for j in range(0, len(loop), 3):                            # creepers spilling over the rim
            if rng.random() < .55:
                x, y = rim[j]
                g.tuft((x, y, z + .7), ((x - cx), (y - cy), .4), rng.uniform(.7, 1.3), rng.choice(("leaf", "leaf_light", "leaf_dark")), 7, droop=.8)
        if pods[i] == 8:
            hat = [tuple(np.array((cx, cy)) + (np.array(p) - (cx, cy)) * .93) for p in loop]
            for j in range(0, len(hat), 7):
                g.tube([(*lerp((cx, cy), hat[j], .82), z + .3), (*lerp((cx, cy), hat[j], .82), z + 3.6)], .22, "CFC3B6", sides=8, caps=False)
            g.band(hat, -1.5, .2, z + 3.5, z + 4.15, "DCC2A9", inner=True)

    # the floors: balconies that scallop round the open atrium, with planting and rails
    c0 = np.array((.6, .3))
    dirs = sorted(math.atan2(*((l.mean(0) - c0)[::-1])) for l, p in zip(lobes, pods) if p)

    def court(wob):
        out = []
        for j in range(96):
            a = -math.pi + TAU * j / 96
            m = min(range(12), key=lambda q: abs((a - dirs[q] + math.pi) % TAU - math.pi))
            d = (a - dirs[m] + math.pi) % TAU - math.pi
            nb = dirs[(m + (1 if d > 0 else -1)) % 12]
            half = abs((nb - dirs[m] + math.pi) % TAU - math.pi) / 2
            r = 11.0 - (2.3 + wob[m]) * math.sqrt(max(0, 1 - (d / half) ** 2))
            out.append((c0[0] + r * math.cos(a), c0[1] + r * math.sin(a)))
        return out
    corners = [np.array(o[i]) for i in idx]
    plate = [tuple(p + (p - c0) / np.linalg.norm(p - c0) * .7) for p in corners]
    g.cap(plate, .1, "BDB2A6")
    for f in range(1, 8):
        z = .12 + f * fh + .2
        hole = court([rng.uniform(-.5, .8) for _ in range(12)])
        pl = [p for i, p in enumerate(plate)]
        g.cap(pl, z, "C4B8AB", holes=[hole], step=3.2)
        g.cap(pl, z - .42, "B9AEA2", up=False, holes=[hole], step=3.2)
        g.walls(pl, z - .42, z, "CDBFB0")
        g.walls(hole, z - .5, z + .12, "D6C8B8", inward=True)
        g.band(hole, 0, .16, z - .5, z + .12, "D6C8B8", inner=False)
        rail = k.offset(hole, .12)
        g.tube([(*p, z + 1.08) for p in rail], .05, "4A3F38", sides=5, closed=True)
        for j in range(0, 96, 1):
            g.beam((*rail[j], z + .1), (*rail[j], z + 1.06), .035, .035, "4A3F38", caps=False)
        for j in range(96):
            if (j // 8 + f) % 3 == 0 and j % 2 == 0:               # ferns trailing from the balconies
                x, y = rail[j]
                g.tuft((x, y, z + .15), (c0[0] - x, c0[1] - y, 3), rng.uniform(.5, .9), rng.choice(("leaf", "leaf_light", "leaf_dark")), 6, droop=.6)
        for p in corners:                                          # and from the gaps between the towers outside
            out = (p - c0) / np.linalg.norm(p - c0)
            e = p + out * .55
            for _ in range(3):
                q = e + rng.uniform(-.6, .6) * np.array((-out[1], out[0]))
                g.tuft((*q, z + .1), (*out, .9), rng.uniform(.7, 1.25), rng.choice(("leaf", "leaf_dark", "leaf_light", "sage")), 7, droop=.7)
    for j in range(18):                                            # leaning, rippled columns
        a = TAU * j / 18
        g.tube([(c0[0] + 12.1 * math.cos(a), c0[1] + 12.1 * math.sin(a), 0), (c0[0] + 12.9 * math.cos(a + .07), c0[1] + 12.9 * math.sin(a + .07), 7.9 * fh)], .4, "CFC3B6", sides=9, caps=False)
    for i in range(16):                                            # low planters hugging the foot of the building
        P = lobes[i]
        if pods[i]:
            c = P[n // 2]
            m = (P[0] + P[-1]) / 2
            c = m + (c - m) * .84
            out = (c - c0) / np.linalg.norm(c - c0)
            for q in np.linspace(-1, 1, 7):
                p = c + out * 1.4 + np.array((-out[1], out[0])) * q * 3 - out * abs(q) * 1.6
                g.tuft((*p, .05), (0, 0, 1), rng.uniform(.7, 1.1), rng.choice(("leaf", "leaf_dark", "leaf_light")), 8, droop=.15)
    return Model(L, "The Hive, NTU", g, height=36.7, replaces=["w389084380"], outlines=[o], plan=(40, 42, (1, 0)),
                 about="Twelve towers hold 56 rounded rooms round one airy court. The rooms have no corners, so there is no front of the class.",
                 source="https://curin.io/projects/learning-hub-the-hive",
                 shots=[("south", (-34, -92, 6), (-1, -6, 17), 32, (225, 42)), ("air", (62, -70, 78), (0, -1, 13), 42, (150, 48)), ("east", (95, 10, 8), (4, 0, 17), 34, (120, 40)), ("court", (6.5, -4.5, 1.7), (-3, 4, 14), 16, (200, 62))])


# ================================================================ 9. NTU School of Art, Design and Media
def _turf(g, outer, inner, height, M=64, V=7, tilt=.12, lip=.9, over=.9, floor=4.0, stairs=("inner",), wall=("outer", "inner")):
    """A building under a grass roof: a ribbon between two plan curves that climbs out of the ground along its length."""
    A, B = k.spline(outer, M + 1), k.spline(inner, M + 1)
    rng = g.rng
    lift = lambda i, v: height(i / M) * (1 - tilt + tilt * v) + .22 * math.sin(math.pi * v) + .12
    top = [[(*lerp(tuple(A[i]), tuple(B[i]), v / V), lift(i, v / V)) for v in range(V + 1)] for i in range(M + 1)]
    m = M // 2
    e1, e2 = Vector(top[m + 1][3]) - Vector(top[m][3]), Vector(top[m][4]) - Vector(top[m][3])
    flip = e1.cross(e2).z < 0
    g.grid(top, None, "LL_Leaf", True, flip=flip, cell=lambda i, j: g.vary(tone("7C9F49", 1.05 if (i // 2) % 2 else .93), .05), alpha=0.0)
    for name, edge, other, sgn in (("outer", A, B, flip), ("inner", B, A, not flip)):
        v = 0 if name == "outer" else 1
        d = other - edge
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        z = [lift(i, v) for i in range(M + 1)]
        P = [tuple(p) for p in edge]
        Q = [tuple(p + q * min(over, 1e9)) for p, q in zip(edge, d)]
        kerb = [tuple(p + q * .55) for p, q in zip(edge, d)]
        # kerb, fascia and soffit
        g.grid([[(*P[i], max(.0, z[i] - lip)), (*P[i], z[i] + .28), (*kerb[i], z[i] + .28), (*kerb[i], z[i])] for i in range(M + 1)], "D9D4C8", "LL_Paint", False, flip=not sgn)
        g.grid([[(*Q[i], max(0, z[i] - lip)), (*P[i], max(0, z[i] - lip))] for i in range(M + 1)], "B4AEA2", "LL_Paint", False, flip=not sgn)
        if name in wall:                                           # curved glass walls, one tall pane per storey
            lev = 6
            W = [[(*Q[i], min(floor * f, max(0, z[i] - lip))) for f in range(lev + 1)] for i in range(M + 1)]
            keep = lambda i, f: None if W[i][f + 1][2] - W[i][f][2] + W[i + 1][f + 1][2] - W[i + 1][f][2] < .05 else g.vary(("4A6B74", "557780", "43626B")[(i + f) % 3], .07)
            g.grid(W, None, "LL_Glass", False, flip=not sgn, cell=keep)
            for f in range(1, lev):
                seg = []
                for i in range(M + 1):
                    if floor * f < z[i] - lip - .1:
                        seg.append((*(np.array(Q[i]) - d[i] * .06), floor * f))
                    if (floor * f >= z[i] - lip - .1 or i == M) and len(seg) > 1:
                        g.tube(seg, .11, "A9B4B6", sides=4, caps=False)
                        seg = []
                    elif floor * f >= z[i] - lip - .1:
                        seg = []
            for i in range(0, M + 1, 2):
                if z[i] - lip > 1.2:
                    x, y = np.array(Q[i]) - d[i] * .07
                    g.beam((x, y, 0), (x, y, z[i] - lip), .1, .16, "A9B4B6", up=(*d[i], 0), caps=False)
        if name in stairs:                                         # steps up the edge of the lawn, with a handrail
            S = M * 4
            at = lambda s, w: (np.array([np.interp(s, range(M + 1), edge[:, c]) for c in (0, 1)]) + np.array([np.interp(s, range(M + 1), d[:, c]) for c in (0, 1)]) * w)
            zz = lambda s: float(np.interp(s, range(M + 1), z))
            rows = [[(*at(q / 4, .6), zz(q / 4) + .1), (*at(q / 4, 2.3), zz(q / 4) + .1)] for q in range(S + 1)]
            g.grid(rows, None, "LL_Paint", False, flip=flip if name == "outer" else not flip, cell=lambda i, j: tone("CFC8BA", 1.0 if i % 2 else .8))
            rail = [(*at(q, .45), zz(q) + 1.25) for q in range(M + 1)]
            g.tube(rail, .05, "C9CED0", "LL_Metal", sides=5)
            for q in range(M + 1):
                g.beam((*rail[q][:2], rail[q][2] - 1.05), rail[q], .05, .05, "C9CED0", "LL_Metal", caps=False)
    for i in (0, M):                                               # close the ends
        z = lift(i, 0), lift(i, 1)
        if max(z) > .5:
            a, b = A[i], B[i]
            q = [(*a, 0), (*b, 0), (*b, z[1]), (*a, z[0])]
            g.add(q, [(0, 1, 2, 3), (3, 2, 1, 0)], "D9D4C8")
    return A, B


def adm_ntu():
    L = "adm_ntu"
    g = Geo(91)
    rng = g.rng
    rise = lambda pts: (lambda s: float(np.interp(s, [p[0] for p in pts], [p[1] for p in pts])))
    soft = lambda pts: (lambda s, t=k.spline(pts, 60): float(np.interp(s, t[:, 0], t[:, 1])))
    A_out = [(92.1, 22.7), (88.6, 27.8), (84.9, 32.9), (78, 39.2), (71.2, 44.2), (62.4, 48.1), (52.7, 50.8), (43.2, 51.8), (32.3, 51.1), (23.6, 48.9), (10.1, 43.6), (1.6, 39), (-8.3, 32.4), (-13.3, 28.3), (-20.3, 22.2), (-26, 15.5), (-30, 8)]
    A_in = [(67.8, 7.1), (63.3, 12.4), (56.5, 17.5), (50.7, 21.6), (44.2, 24), (36, 26), (27.9, 25.9), (19.4, 24.6), (11.8, 22.2), (4.4, 19.1), (-2.1, 15.3), (-8.4, 10.3), (-13.6, 5.1), (-18.8, -.5), (-21.5, -4.5)]
    B_out = [(50, 6.3), (46.9, -2.7), (39.7, -13.5), (35.4, -18.6), (28.9, -24.6), (21.9, -29.5), (14.4, -33.2), (5.8, -36.1), (-2, -37.6), (-12, -38), (-23.1, -36.4), (-31.5, -32), (-38.5, -25), (-42.5, -15), (-43.2, -6), (-41.9, 1.3), (-41.3, 9.4), (-39.9, 14.4), (-37.1, 21.3), (-34.7, 25.3), (-31.7, 29.2), (-26.4, 34.7), (-21.8, 38.1), (-16.9, 41.2), (-12.7, 43.1), (-8.6, 44.4), (-2.1, 45.8), (.2, 46)]
    B_in = [(37.9, 10.7), (35.1, 4.2), (33.3, 1.1), (28.2, -6.1), (22.5, -10.9), (15.6, -14.8), (7.4, -17.9), (-1.3, -19.2), (-9, -18.5), (-15.5, -16.6), (-19.4, -13), (-20.6, -7), (-20.5, 0), (-21, 8), (-21.6, 15), (-20.3, 22.2), (-18.8, 26.2), (-14.8, 32.1), (-9.4, 37.1), (-2.7, 41.6), (1.1, 43.6)]
    C_out = [(-69.4, 4.7), (-68.5, 0), (-66.4, -5.9), (-61.6, -13.5), (-54.6, -20.9), (-48.5, -26), (-49.1, -30.8), (-50.7, -36.8), (-51.7, -42.9), (-52.8, -55.6), (-52.2, -68.3), (-51.4, -75.6)]
    C_in = [(-46.8, 19.4), (-46.8, 15.1), (-45.9, 9.7), (-43.3, 3.4), (-40, -3), (-36, -10), (-32, -19), (-30.4, -28), (-30.5, -35), (-31.4, -42), (-31.5, -48.5), (-30.8, -53.2), (-29.7, -59.2), (-28.5, -64.4), (-27.7, -67.5)]
    _turf(g, A_out, A_in, soft([(0, 0), (.08, 2.2), (.25, 9.2), (.45, 15.4), (.65, 18.8), (.85, 19.2), (1, 17.0)]), M=72)
    _turf(g, B_out, B_in, soft([(0, 0), (.07, 2.4), (.2, 10.0), (.36, 17.2), (.52, 21.2), (.66, 19.0), (.8, 12.0), (.92, 5.6), (1, 2.6)]), M=88)
    _turf(g, C_out, C_in, soft([(0, 0), (.08, 2.2), (.22, 7.6), (.42, 12.4), (.6, 12.2), (.8, 7.0), (.93, 2.0), (1, 0)]), M=60, stairs=("inner",))
    _turf(g, [(-24, -36.5), (-16.6, -41.5), (-9.7, -45.4), (-5.8, -46.9), (3.4, -49.5), (11.5, -49.7)], [(-14, -36), (-8, -37), (-2, -38), (4, -40.6), (9, -42.8), (12.8, -44.3)], soft([(0, 5.6), (.4, 3.8), (.8, .8), (1, 0)]), M=24, stairs=())
    # the courtyard between them, stepping down to a pool
    yard = [(63, 9), (57, 14.6), (50.7, 19), (44, 21.5), (36, 23.4), (28, 23.3), (19.6, 22), (12.4, 19.7), (5.6, 16.8), (-.7, 13), (-6.8, 8.3), (-11.8, 3.3), (-17, -2.6), (-18, -7), (-16.6, -12.6), (-14, -14.9), (-8.6, -16), (-1.2, -16.7), (6.8, -15.4), (14.6, -12.4), (21, -8.8), (26, -4.4), (31, 2.6), (35.5, 11.5)]
    yard = k.ccw(k.fillet(k.ccw(yard), 4, 3))
    for q, (d, z, c) in enumerate(((0, .75, "CFC6B6"), (-1.6, .55, "C7BDAC"), (-3.2, .35, "BFB4A2"), (-4.8, .14, "B9AC97"))):
        ring = k.offset(yard, d)
        inner = k.offset(yard, d - 1.6)
        if q < 3:
            g.cap(ring, z, c, holes=[inner])
            g.walls(inner, z - .22, z, tone(c, .85), inward=True)
        else:
            g.cap(ring, z, c)
    g.walls(yard, 0, .75, "BFB4A2")
    pool = [(16 + 13 * math.cos(t) * (1 + .12 * math.sin(3 * t)), 4.5 + 7.4 * math.sin(t) * (1 + .12 * math.cos(2 * t))) for t in (TAU * j / 40 for j in range(40))]
    g.band(pool, -.05, .7, .1, .42, "E0D9CB", inner=True)
    g.cap(pool, .3, lambda p: (*mix("teal", "sea", rng.uniform(.2, .7)), 1.0), "LL_Water", step=2.2)
    stage = [(-3.5 + 4.6 * math.cos(t), -5 + 4.6 * math.sin(t)) for t in (TAU * j / 32 for j in range(32))]
    g.prism(stage, .1, .6, "D9CDB8", top="C9A97E")
    g.prism([(13 + 3 * math.cos(t), 4.5 + 3 * math.sin(t)) for t in (TAU * j / 24 for j in range(24))], .1, .5, "D9D4C8", top="CFC8BA")
    for i in range(5):
        g.box((5.6 + 1.9 * i - 3.4, 1.4 + 0.8 * i - 1.6, .12), (1.3, 1.3, .34), "D9D4C8", rot=.4)
    for x, y, h in ((-7, 1.5, 9), (-1, 7.5, 10), (8, -9, 9.5), (24, -3, 9), (33, 14, 10), (42, 16, 8.5)):
        g.revolve([(1.7, .1), (1.75, .6), (1.4, .6), (1.4, .45)], (x, y, 0), "D9D4C8", sides=20, smooth=False)
        g.cap([(x + 1.4 * math.cos(t), y + 1.4 * math.sin(t)) for t in (TAU * j / 12 for j in range(12))], .46, "6B5140")
        g.palm((x, y, .4), h, rng.choice(("leaf", "leaf_dark")), fronds=12, r=3.6)
        for _ in range(7):
            a = rng.uniform(0, TAU)
            g.tuft((x + math.cos(a), y + math.sin(a), .46), (0, 0, 1), .7, rng.choice(("leaf", "leaf_light")), 7, droop=.2)
    o = k.poly(L, "w49968559")
    return Model(L, "NTU School of Art, Design and Media", g, height=21.5, replaces=["w49968559"], outlines=[o], plan=(95, 40, (8, -10)),
                 about="Three sweeping curves with lawns for roofs make this art school. In places the grass rises from the ground, so you can walk up onto it.",
                 source="https://livinspaces.net/design-stories/featured-projects/educational/school-of-art-design-and-media-for-singapores-nanyang-technological-univeristy-by-cpg-consultants/",
                 shots=[("air", (150, -150, 120), (2, -6, 5), 42, (150, 48)), ("yard", (44, 9, 3.2), (-10, 0, 9), 22, (130, 50)), ("path", (92, 0, 7), (46, 28, 7), 30, (170, 42)), ("west", (-120, -40, 34), (-28, -6, 6), 36, (230, 42))])


# ================================================================ 10. NUS University Town
def _hall_block(g, outline, floors, fh, r=5.0, brim=1.3, glass=("5F7F88", "6B8B93"), wall="F1EEE6", roof="C9C4B8", z0=0.0, fin=0.0):
    """Low university building: ribbon windows between deep white brims with rounded corners."""
    o = k.ccw(k.fillet(k.ccw(outline), r, 4))
    back = k.offset(o, -brim)
    z1 = z0 + floors * fh
    g.facade(back, z0, floors, fh, glass, bay=2.8, band=0, vary=.07, top_band=False, roof=None, fin=fin, fin_w=.14, fin_color=wall)
    for f in range(1, floors + 1):
        z = z0 + f * fh
        g.band(o, -brim - .05, 0, z - .55, z + .35 if f < floors else z + .9, g.vary(wall, .01), top="DAD5CA")
    g.band(o, -brim - .4, -brim, z1, z1 + .9, wall, inner=True, bottom=False)
    g.cap(back, z1 + .05, roof)
    return o


def _college_tower(g, outline, floors, fh, hole=None, wall="E3D8C4", rib="F2EBDD", low=2):
    """A residential college tower: warm walls, a window for every room, sky gardens and a deep dark eave."""
    o = k.ccw(outline)
    rng = g.rng
    H = floors * fh
    g.facade(o, 0, low, fh * 1.1, ("5F7F88", "54737C"), bay=3, band=.5, depth=.5, band_color=rib, vary=.06, top_band=False, roof=None)
    z = low * fh * 1.1
    n = floors - low
    fh2 = (H - z) / n
    gardens = {n // 3, 2 * n // 3}
    f = 0
    while f < n:
        run = 1
        if f in gardens:
            g.facade(k.offset(o, -2.0), z + f * fh2, 1, fh2, ("4C5F62",), bay=4, band=0, top_band=False, roof=None)
            g.cap(o, z + f * fh2 + .02, "B9B2A7", holes=[k.ccw(hole)] if hole else ())
            g.cap(o, z + (f + 1) * fh2 - .02, "CFC6B6", up=False, holes=[k.ccw(hole)] if hole else ())
            for x, y in k.resample(k.offset(o, -.7), 5.5, True):
                g.box((x, y, z + f * fh2), (.7, .7, fh2), rib)
            for x, y in k.resample(k.offset(o, -.9), 2.4, True):
                g.tuft((x, y, z + f * fh2 + .5), (0, 0, 1), 1.2, rng.choice(("leaf", "leaf_dark", "leaf_light")), 7, droop=.3)
            g.band(o, -.15, .1, z + f * fh2 - .2, z + f * fh2 + .9, rib)
        else:
            while f + run < n and f + run not in gardens:
                run += 1
            g.pierced(o, z + f * fh2, run, fh2, 3.3, wall, ("4A626B", "546D75", "3F565E"), .9, .5, .38, sun=.45)
            for i in range(len(o)):                                 # pale ribs at the corners and along the long sides
                a, b = o[i], o[(i + 1) % len(o)]
                d = math.dist(a, b)
                m = max(1, round(d / 9.9))
                nx, ny = (b[1] - a[1]) / max(d, 1e-6), (a[0] - b[0]) / max(d, 1e-6)
                for j in range(m if d > 6 else 1):
                    x, y = lerp(a, b, j / m)
                    g.beam((x + nx * .25, y + ny * .25, z + f * fh2), (x + nx * .25, y + ny * .25, z + (f + run) * fh2), .55, .5, rib, up=(nx, ny, 0), caps=False)
        f += run
    if hole:
        h = k.ccw(hole)
        g.walls(h, 0, H, None, "LL_Paint", floors, inward=True, cell=lambda i, j: g.vary("D8CCB8" if j % 2 else "BCAF9C", .03))
    top = k.offset(o, 1.7)
    g.band(o, -.1, 1.7, H + .4, H + 1.1, "6B6A68", top="8A8883", inner=False)
    g.band(o, -.5, 0, H, H + 1.1, "8A8883", inner=True)
    g.cap(k.offset(o, -.3), H + .3, "B9B2A7", holes=[k.offset(k.ccw(hole), .3)] if hole else ())
    c = k.centroid(o)
    if not hole:
        g.box((*c, H + .3), (9, 7, 3.6), "D8CFBE", rot=math.atan2(o[1][1] - o[0][1], o[1][0] - o[0][0]))
    return H + 1.1


def utown():
    L = "utown"
    g = Geo(101)
    rng = g.rng
    # Stephen Riady Centre: long white brims, a roof garden, and a pool on the edge that looks out over the Town Green
    src = k.poly(L, "w125774787")
    _hall_block(g, src, 4, 4.6, 5.5, 1.6)
    z = 4 * 4.6 + .05
    garden = k.poly(L, "w480620974")
    g.lawn(k.offset(garden, -1.2), z + .1, "leaf")
    for x, y in k.resample(k.offset(garden, -4), 13, True):
        g.tree((x, y, z), rng.uniform(4, 5.5), blobs=3)
    pool = k.poly(L, "w841782289")
    g.prism(k.offset(pool, 1.5), z - 1.3, z + .5, "F1EEE6", top="C9A97E", bottom=True)
    g.band(pool, -.35, .2, z + .5, z + .75, "E8E4DA", inner=True)
    g.cap(k.offset(pool, -.3), z + .66, lambda p: (*mix("teal", "sky", rng.uniform(.3, .6)), 1.0), "LL_Water", step=3)
    g.prism([(-84, -6), (-72.4, -6), (-73.6, 14.6), (-84, 14)], z, z + .5, "D9CDB8", top="C9A97E")
    drum = [(-84 + 11.5 * math.cos(t), -72 + 11.5 * math.sin(t)) for t in (TAU * j / 36 for j in range(36))]
    for q, r in enumerate((0, -2.2, -4.4)):
        ring = k.offset(drum, r)
        g.facade(k.offset(ring, -1.2), z + q * 3.6, 1, 3.6, ("5F7F88", "6B8B93"), bay=2, band=0, top_band=False, roof=None)
        g.band(ring, -1.3, 0, z + (q + 1) * 3.6 - .5, z + (q + 1) * 3.6 + .3, "F1EEE6")
        g.cap(ring, z + (q + 1) * 3.6 + .28, "DAD5CA")
    # Education Resource Centre: glass under spreading leaf-shaped roofs, built round old trees
    erc = k.poly(L, "w124549217")
    o = _hall_block(g, erc, 3, 5.0, 8, 2.2, ("6F9499", "7EA2A5"), fin=.25)
    g.cap(k.offset(o, -3), 15.1, "9DB08A")
    for _ in range(26):
        p = (rng.uniform(-38, 28), rng.uniform(40, 145))
        if k.inside(p, k.offset(o, -7)):
            g.tree((*p, 15), rng.uniform(5, 9), blobs=4)
    _hall_block(g, k.poly(L, "w124550688"), 3, 5.0, 4, .8, ("6B8B93",), "D8C9B0")
    # CREATE Tower: a 16-storey glass slab with solid ends and an open crown, over a curved podium
    pod = k.poly(L, "w125842215")
    _hall_block(g, pod, 4, 4.6, 2.5, 1.0)
    ax, ay = Vector((.916, .402)), Vector((-.402, .916))
    c = Vector((65, -146))
    rect = lambda u0, u1, v0, v1: k.ccw([tuple(c + ax * u + ay * v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])
    body = rect(-22, 22, -10, 10)
    z0, fh, n = 18.4, 4.3, 12
    g.facade(body, z0, n, fh, ("7AA0A6", "86ABAF", "6F959C"), bay=1.8, band=.9, depth=.35, band_color="DFE3DF", fin=.35, fin_w=.12, fin_color="E9ECE8", vary=.06)
    zt = z0 + n * fh
    for u in (-1, 1):
        for v0, v1, h in ((-10.6, -3.2, 5.5), (3.2, 10.6, 2.0)):
            a = rect(*sorted((u * 21.6, u * 23.4)), v0, v1)
            g.prism(a, 0, zt + h, "D9D2C2", top="CFC7B6", steps=12)
    crown = rect(-21.5, 21.5, -9.6, 9.6)
    for x, y in k.resample(crown, 4.3, True):
        g.beam((x, y, zt), (x, y, zt + 7), .45, .45, "EDE9DF", caps=False)
    for h in (3.2, 6.8):
        g.band(crown, -.4, .3, zt + h - .25, zt + h + .25, "EDE9DF", inner=True)
    for t in np.linspace(-20, 20, 10):
        g.beam((*(c + ax * t - ay * 9.6), zt + 6.8), (*(c + ax * t + ay * 9.6), zt + 6.8), .3, .5, "EDE9DF")
    # the residential towers round the green
    tall = [_college_tower(g, k.poly(L, "r7765113"), 25, 3.2, k.MORE[L]["polys"]["r7765113"]["holes"][0]), _college_tower(g, k.poly(L, "r7765114"), 24, 3.2, k.MORE[L]["polys"]["r7765114"]["holes"][0]),
            _college_tower(g, k.poly(L, "w124230878"), 20, 3.3, wall="DDCDB4"), _college_tower(g, k.poly(L, "w124542228"), 20, 3.3, wall="E0D3BE"), _college_tower(g, k.poly(L, "w124543527"), 18, 3.3, wall="E3D8C4")]
    _hall_block(g, k.poly(L, "w124236990"), 3, 4.6, 2, 1.2)
    # the Town Plaza roof: a thin white wing that curves round between the buildings
    plaza = k.poly(L, "r15314907")
    zf = lambda x, y: 11.6 + 1.5 * math.sin((x - 56) * .06) + .9 * math.cos(y * .09)
    g.cap(plaza, zf, "EFECE4", step=4)
    g.cap(plaza, lambda x, y: zf(x, y) - .7, "D8C3A2", up=False, step=4)
    g.walls(plaza, lambda x, y: zf(x, y) - .7, zf, "F4F1EA")
    for i, (x, y) in enumerate(k.resample(k.offset(plaza, -1.8), 8.5, True)):
        if k.inside((x, y), plaza):
            g.cyl((x, y, 0), .32, zf(x, y) - .6, "EFECE4", sides=10, cap=False)
    round_ = k.ccw(k.fillet(k.poly(L, "w438349842"), 6))            # a round-cornered canopy on the roof beside the pool
    g.prism(round_, z + 3.6, z + 4.2, "F1EEE6", top="DAD5CA", bottom=True)
    for x, y in k.resample(k.offset(round_, -2), 7, True):
        g.cyl((x, y, z), .22, 3.7, "EFECE4", sides=8, cap=False)
    # the Town Green: a broad lawn that swells gently towards the middle, ringed by a path and shade trees
    green = k.poly(L, "w125775139")
    rim = k.resample(green, 2.0, True)
    swell = lambda x, y: .16 + 1.5 * k.smoothstep(0, 24, min(math.dist((x, y), q) for q in rim))
    g.lawn(green, swell, "leaf", .07)
    g.band(green, -.05, 2.4, 0, .18, "CFC6B4")
    for x, y in k.resample(k.offset(green, -3.2), 15, True):
        if rng.random() < .7:
            g.tree((x, y, swell(x, y)), rng.uniform(7, 10.5), blobs=4)
    ids = ["w125774787", "w124549217", "w124550688", "w125842215", "r7765113", "r7765114", "w124230878", "w124542228", "w124543527", "w124236990", "r15314907", "w438349842", "w125775139", "w841782289", "w841781456", "w480620974"]
    return Model(L, "NUS University Town", g, height=max(tall), replaces=ids, outlines=[k.poly(L, i) for i in ids if i != "w841781456"], plan=(245, 110, (0, 45)),
                 about="Once a golf course, this is now a campus where students live and learn together. Roads run round the edge, so people can stroll.",
                 source="https://www.dpa.com.sg/projects/nus-university-town/",
                 shots=[("air", (-330, -330, 250), (10, 20, 20), 45, (220, 48)), ("green", (-34, 40, 9), (62, -84, 24), 22, (290, 44)), ("create", (-70, -260, 30), (62, -140, 34), 40, (215, 42)), ("north", (300, 330, 190), (10, 40, 20), 42, (60, 45))])


# ================================================================ 11. LASALLE College of the Arts
def lasalle():
    L = "lasalle"
    g = Geo(111)
    rng = g.rng
    t, n = Vector((.646, .763)), Vector((.763, -.646))
    P = lambda a, b: tuple(t * a + n * b)
    H = 29.0
    # six blocks in the college's own grid (along the canyon, across it). O = street corner, I = a corner of the glass canyon
    blocks = [[("O", -50.3, -7.3), ("O", -49.2, -47.5), ("O", -24.2, -47.6), ("I", -22.6, -34), ("I", -26.4, -23), ("I", -23.6, -14), ("I", -36, -9.6)],
              [("O", -13.7, -47.7), ("O", 12.3, -48), ("I", 13.8, -36), ("I", 10.2, -27), ("I", 12.6, -19), ("I", 0, -11.6), ("I", -13, -17), ("I", -11, -31)],
              [("O", 24.3, -48), ("O", 46.3, -48.2), ("O", 48.1, -17.6), ("I", 36, -21.4), ("I", 24.6, -16.6), ("I", 27, -32)],
              [("O", -23.4, 47.3), ("O", -48, 47.3), ("O", -50.9, 10.1), ("I", -37, 16.4), ("I", -24, 11.4), ("I", -21, 27), ("I", -24, 38)],
              [("O", 18.4, 47.2), ("O", -11.1, 47.2), ("I", -12.8, 34), ("I", -9.2, 23), ("I", -11.4, 13), ("I", 4, 8.8), ("I", 18.6, 15.2), ("I", 16, 31)],
              [("O", 52.1, 47.2), ("O", 31, 47.1), ("I", 29.2, 33), ("I", 33.4, 23), ("I", 30.6, 14.6), ("O", 50.1, 13.2)]]
    zz = [0, 5.2, 10.6, 16.2, 21.8, 27.2]
    stone = ("41444C", "393C44", "4A4D55", "34373F")
    for b in blocks:
        if k.area([P(a, c) for _, a, c in b]) < 0:
            b = b[::-1]
        m = len(b)
        top = lambda a, c: H + 2.2 * max(abs(a) / 50, abs(c) / 48) ** 3
        paths = []
        for kind, a, c in b:
            if kind == "O":
                paths.append([P(a, c)] * 6)
            else:                                                  # glass corners lean in and out from floor to floor
                paths.append([P(a + (rng.uniform(-1.9, 1.9) if q else 0), c + (rng.uniform(-1.9, 1.9) if q else 0)) for q in range(6)])
        for i in range(m):
            j = (i + 1) % m
            if b[i][0] == "O" and b[j][0] == "O":                  # street side: dark stone courses with scattered slots
                p0, p1 = Vector(P(*b[i][1:])), Vector(P(*b[j][1:]))
                ln = (p1 - p0).length
                d = (p1 - p0) / ln
                nr = Vector((d.y, -d.x))
                cols, rows = max(1, round(ln / 1.9)), 34
                h0, h1 = top(*b[i][1:]), top(*b[j][1:])
                G = [[(*(p0 + d * ln * q / cols), (h0 + (h1 - h0) * q / cols) * r / rows) for r in range(rows + 1)] for q in range(cols + 1)]
                g.grid(G, None, "LL_Paint", False, cell=lambda q, r: tone(rng.choice(stone), rng.uniform(.88, 1.12)))
                for _ in range(round(ln * 1.35)):
                    w, r = rng.choice((1.6, 2.4, 3.4, 4.4)), rng.randrange(4, rows - 2)
                    s, zc = rng.uniform(1.5, ln - w - 1.5), (h0 + h1) / 2 * r / rows
                    q = lambda u, z, o: (*(p0 + d * u + nr * o), z)
                    g.quad(q(s, zc, .03), q(s + w, zc, .03), q(s + w, zc + .78, .03), q(s, zc + .78, .03), g.vary("8FA3A8", .15), "LL_Glass")
                    g.quad(q(s - .06, zc - .13, .045), q(s + w + .06, zc - .13, .045), q(s + w + .06, zc + .02, .045), q(s - .06, zc + .02, .045), "8B8E94")
                # the stone skin ends as a thin blade standing past the glass
                for e, s in ((p0, -1), (p1, 1)):
                    if b[(i - 1) % m][0] == "I" and s < 0 or b[(j + 1) % m][0] == "I" and s > 0:
                        c = e + d * s * .55 - nr * .45
                        g.box((*c, 0), (1.1, .9, (h0 if s < 0 else h1) + .4), "3C3F47", rot=math.atan2(d.y, d.x))
                continue
            for q in range(5):                                     # canyon side: facets of glass in dark frames
                a0, b0, a1, b1 = (Vector((*paths[i][q], zz[q])), Vector((*paths[j][q], zz[q])), Vector((*paths[i][q + 1], zz[q + 1])), Vector((*paths[j][q + 1], zz[q + 1])))
                cols = max(2, round((b0 - a0).length / 2.9))
                G = [[lerp(tuple(lerp(a0, b0, c / cols)), tuple(lerp(a1, b1, c / cols)), r / 2) for r in range(3)] for c in range(cols + 1)]
                base = rng.choice(("7F9FA0", "8DADAC", "6F9092", "9AB6B2"))
                g.grid(G, None, "LL_Glass", False, cell=lambda c, r: g.vary(base, .07))
                nr = (b0 - a0).cross(a1 - a0).normalized()
                for c in range(cols + 1):
                    w = .3 if c in (0, cols) else .13
                    g.beam(Vector(G[c][0]) + nr * .05, Vector(G[c][2]) + nr * .05, w, .2, "2F3238", up=nr, caps=False)
                g.beam(a1 + nr * .06, b1 + nr * .06, .34, .3, "2F3238", up=(0, 0, 1), caps=False)
                g.beam((a0 + a1) / 2 + nr * .05, (b0 + b1) / 2 + nr * .05, .12, .16, "2F3238", up=(0, 0, 1), caps=False)
        ring = [(*paths[i][5], top(*b[i][1:]) if b[i][0] == "O" else zz[5]) for i in range(m)]
        flat = [q[:2] for q in ring]
        g.lid([(x, y, zz[5] - .02) for x, y, _ in ring], "5B5E66")
        for i in range(m):                                         # parapet behind the stone
            j = (i + 1) % m
            if ring[i][2] > zz[5] + .1 or ring[j][2] > zz[5] + .1:
                g.quad((*ring[j][:2], zz[5]), (*ring[i][:2], zz[5]), ring[i], ring[j], "4A4D55")
        c = k.centroid(k.ccw(flat))
        g.box((*c, zz[5]), (9, 6, 2.6), "7B7E86", rot=math.atan2(t.y, t.x))

    # the fabric canopy over the canyon, and smaller sails over the side alleys
    def sail(a0, a1, left, right, z, bow, A=22, V=10, lines=True):
        rows = []
        for i in range(A + 1):
            a = a0 + (a1 - a0) * i / A
            l, r = left(a), right(a)
            rows.append([(*P(a, l + (r - l) * v / V), z + bow * math.sin(math.pi * v / V) ** .9 * (1 + .12 * math.cos(math.pi * (2 * i / A - 1)))) for v in range(V + 1)])
        g.grid(rows, None, "LL_Cloth", True, cell=lambda i, j: g.vary("F3EAD6", .012))
        if lines:
            for i in range(0, A + 1, 2):
                g.tube([(x, y, q + .06) for x, y, q in rows[i]], .09 if 0 < i < A else .32, "D9D2C2" if 0 < i < A else "EFECE4", sides=4, caps=False)
            for v in range(0, V + 1, 2):
                g.tube([(r[v][0], r[v][1], r[v][2] + .06) for r in rows], .07, "D9D2C2", sides=4, caps=False)
    prof = lambda pts: (lambda a: float(np.interp(a, [p[0] for p in pts], [p[1] for p in pts])))
    sail(-50, 49, prof([(-50, -9), (-36, -12), (-24, -16), (-13, -19), (0, -14), (12, -21), (24, -19), (36, -23), (49, -20)]), prof([(-50, 12), (-37, 18), (-24, 14), (-11, 15), (4, 11), (18, 17), (31, 17), (49, 15)]), 27.6, 7.2)
    for a, w, s in ((-19, 6.6, -1), (18.4, 7.2, -1), (-17, 7.4, 1), (24.6, 7.6, 1)):
        rows = []
        for i in range(9):
            c = s * (17 + 28 * i / 8)
            rows.append([(*P(a - w + 2 * w * v / 8, c), 27.6 + 3.6 * math.sin(math.pi * v / 8)) for v in range(9)])
        g.grid(rows, None, "LL_Cloth", True, cell=lambda i, j: g.vary("F3EAD6", .012))
        for r in rows[::2]:
            g.tube(r, .1, "D9D2C2", sides=4, caps=False)
    # black steel bridges across the canyon
    for a0, b0, a1, b1, z in ((-31, -11.5, -30, 13.5, 10.6), (-6, -14.5, -4, 11, 16.2), (4, -14, 11, 11.5, 10.6), (30, -19, 33, 16.5, 16.2), (-26, -16, -18, 14, 21.8), (14, -19, 9, 11.5, 21.8)):
        p, q = Vector((*P(a0, b0), z)), Vector((*P(a1, b1), z))
        d = (q - p).normalized()
        s = Vector((-d.y, d.x, 0))
        g.beam(p, q, 2.3, .3, "3A3D44", caps=True)
        for e in (-1, 1):
            g.beam(p + s * e * 1.15 + Vector((0, 0, 1.15)), q + s * e * 1.15 + Vector((0, 0, 1.15)), .12, .12, "2F3238")
            g.beam(p + s * e * 1.0 - Vector((0, 0, 1.1)), q + s * e * 1.0 - Vector((0, 0, 1.1)), .2, .25, "2F3238")
            m = 9
            for i in range(m):
                u0, u1 = p + (q - p) * i / m, p + (q - p) * (i + 1) / m
                g.beam(u0 + s * e * 1.0 - Vector((0, 0, 1.1 if i % 2 else 0)), u1 + s * e * 1.0 - Vector((0, 0, 0 if i % 2 else 1.1)), .12, .12, "2F3238", caps=False)
                g.beam(u0 + s * e * 1.15, u0 + s * e * 1.15 + Vector((0, 0, 1.15)), .07, .07, "2F3238", caps=False)
    # the canyon floor: a lawn and broad steps where people sit
    floor = [P(a, b) for a, b in ((-49, -7), (-36, -9), (-24, -13), (-13, -16), (0, -11), (12, -18), (24, -16), (36, -20), (47, -17), (49, 12), (31, 14), (18, 14.5), (4, 8), (-11, 12), (-24, 10.5), (-37, 15.5), (-49, 9.5))]
    g.cap(floor, .12, "C9BCA6", step=4)
    green = [P(20 + 12 * math.cos(q), -2 + 9 * math.sin(q)) for q in (TAU * j / 32 for j in range(32))]
    g.prism(green, .1, .5, "D9CDB8", top="8DAA7B")
    g.lawn(k.offset(k.ccw(green), -.5), .56, "leaf")
    for q in range(4):
        g.prism([P(-22 - 1.3 * q, -9), P(-22 - 1.3 * q, 8), P(-36, 8), P(-36, -9)], .1 + .42 * q, .52 + .42 * q, "D3C6B0")
    for a, b in ((14, -5), (24, 3), (26, -7)):
        g.tree((*P(a, b), .5), rng.uniform(6, 8), blobs=4)
    o = k.poly(L, "w48035415")
    return Model(L, "LASALLE College of the Arts", g, height=35.0, replaces=["w48035415"], outlines=[o], plan=(72, 40, (0, 0)),
                 about="Dark stone outside, bright glass inside: six seven-storey art school buildings shaped like a canyon cut by a river of lava.",
                 source="https://www.lasalle.edu.sg/study/mcnally-campus/",
                 shots=[("street", (-112, -34, 6), (-38, -10, 14), 30, (250, 40)), ("air", (95, 95, 100), (0, 0, 10), 42, (60, 48)), ("mouth", (58, 74, 5), (10, 14, 14), 26, (30, 45)), ("canyon", (*P(44, -3), 2), (*P(0, 0), 13), 18, (100, 62))])
