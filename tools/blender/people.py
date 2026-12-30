"""Everyone in Lifelong Loop, plus Kaki the companion, built from code in headless Blender.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\people.py -- build ms_goh wei_jie_5

Commands (after the `--`):
    build NAME...     make Art/people/SK_<name>.glb and update Art/people/people.json
                      (`all` does everyone, Kaki and the walking stick, SM_WalkingStick.glb)
                      Each person is written outside Art, checked, and only then moved into place.
    lineup GROUP...   a contact sheet of the finished files, _ll-cache/previews/people_<group>.png
                      (nur_aisyah, wei_jie, priya, daniel, captains, adults, crowd, kaki)
    poses NAME...     every clip of one finished file at three moments, people_poses_<name>.png

Check the files afterwards with people_check.py, which needs no Blender.

A person is a dictionary in CAST: age, height, face, hair and a list of clothes. Everything else follows from
those: the body, the clothes that hang on it, the bones, the weights and the way they move.
"""
import json
import math
import os
import pathlib
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import ll
import people_check
import people_kit as kit
import people_moves as moves
from people_kit import V3, Loft, Part, Strands, block, bump, capsule, curve, disc, ellipsoid, grid, hit, mag, merge, noise, rot, sculpt, settle, smax, smin, step, strap, sweep, table, tube, unit

mix, rgb = ll.mix, ll.rgb


# ================================================================ proportions

GROW = [5, 10, 15, 20]  # the ages at which proportions are set; between them they blend

# height of each landmark as a share of the height of the chin
LEVELS = dict(shoulder=(.915, .922, .926, .928), neck=(.948, .955, .960, .962), spine_02=(.775, .785, .795, .80), spine_01=(.655, .675, .69, .70), pelvis=(.555, .585, .605, .615),
              hip=(.530, .562, .585, .595), crotch=(.470, .505, .535, .545), knee=(.275, .295, .315, .32), ankle=(.074, .068, .063, .061))
# widths and depths in metres: (5, 10, 15, 20) for women, then men
GIRTH = dict(shoulder_x=((.097, .119, .143, .148), (.097, .121, .154, .174)), chest_w=((.098, .115, .132, .136), (.098, .116, .143, .160)),
             chest_f=((.080, .087, .103, .108), (.080, .087, .099, .110)), chest_b=((.076, .083, .090, .093), (.076, .083, .094, .103)),
             waist_w=((.099, .108, .114, .118), (.099, .108, .124, .139)), waist_f=((.090, .087, .086, .090), (.090, .087, .092, .101)), waist_b=((.072, .076, .078, .080), (.072, .076, .083, .089)),
             hip_w=((.101, .121, .147, .154), (.101, .120, .141, .150)), hip_f=((.080, .086, .092, .096), (.080, .085, .092, .098)), hip_b=((.084, .094, .110, .115), (.084, .092, .102, .107)),
             hip_x=((.053, .062, .077, .081), (.053, .062, .076, .083)), foot_x=((.064, .072, .082, .086), (.064, .074, .088, .098)),
             arm=((.0335, .036, .040, .042), (.0335, .037, .044, .050)), elbow=((.0275, .030, .033, .034), (.0275, .031, .036, .041)), wrist=((.0215, .0235, .0255, .026), (.0215, .024, .028, .031)),
             thigh=((.055, .065, .080, .084), (.055, .065, .079, .085)), knee_r=((.041, .046, .052, .054), (.041, .047, .054, .058)), calf=((.042, .047, .053, .055), (.042, .048, .056, .060)), shin=((.030, .032, .034, .035), (.030, .033, .037, .040)),
             neck_r=((.034, .036, .037, .037), (.034, .037, .042, .046)))
ARMS = dict(upper=(.186, .183, .176, .173), fore=(.163, .162, .160, .158), hand=(.143, .134, .126, .124))

# the face, in units of head height, at 5, 10, 15, 20, 42 and 72
FACE_AGES = [5, 10, 15, 20, 42, 72]
FACE = dict(width=(1.13, 1.08, 1.03, 1.0, 1.0, 1.0), jaw=(1.04, 1.02, 1.0, 1.0, 1.03, 1.03), cheek=(1.10, 1.03, .93, .86, .88, .86), chin=(.80, .88, .96, 1.0, 1.04, 1.02),
            eye_x=(.172, .165, .160, .157, .156, .155), eye_z=(-.085, -.066, -.045, -.034, -.032, -.030), eye_w=(.0570, .0545, .0515, .0495, .0470, .0435), eye_h=(.0790, .0745, .0690, .0650, .0600, .0510),
            lid=(.0, .02, .05, .07, .13, .22), brow_z=(.118, .114, .110, .108, .106, .102), brow_l=(.112, .118, .127, .132, .134, .130), brow_t=(.0130, .0138, .0148, .0156, .0156, .0140), brow_arch=(.020, .020, .020, .020, .020, .018),
            nose_z=(-.168, -.160, -.152, -.146, -.148, -.152), nose_w=(.036, .038, .041, .043, .045, .048), nose_out=(.024, .027, .032, .035, .038, .041), bridge=(.0, .25, .6, .85, 1.0, 1.0),
            mouth_z=(-.288, -.288, -.284, -.280, -.282, -.284), mouth_w=(.078, .082, .086, .090, .092, .090), lip=(.022, .023, .025, .026, .025, .021), ear=(.96, .98, 1.0, 1.0, 1.03, 1.10), blush=(.42, .34, .24, .20, .17, .15))


class Body:
    """All the measurements of one person, their joints, and the fields of the bare body."""

    def __init__(self, who):
        self.who = who
        age, self.H, self.man = who["age"], who["height"], float(who.get("man", 0))
        self.age, self.heads = age, who.get("heads", float(table(age, GROW, (4.0, 5.0, 5.75, 6.25))))
        self.hh = self.H / self.heads
        chin = self.H - self.hh
        ref = float(table(age, GROW, (1.08, 1.38, 1.65, 1.66)))
        size, stout = (self.H / ref) ** .6, who.get("stout", 0.0)
        g = {k: float(table(age, GROW, np.array(f) + (np.array(m) - np.array(f)) * self.man)) * size for k, (f, m) in GIRTH.items()}
        for k in g:
            g[k] *= 1 + stout * {"waist_w": .20, "waist_f": .38, "chest_w": .10, "chest_f": .14, "hip_w": .10, "hip_f": .16, "neck_r": .08, "arm": .12, "thigh": .10}.get(k, 0)
        self.g = g
        z = {k: float(table(age, GROW, v)) * chin for k, v in LEVELS.items()}
        a = {k: float(table(age, GROW, v)) * chin for k, v in ARMS.items()}
        self.z, self.arm_l, self.chin = z, a, chin
        self.head_c = V3(0, -.012 * self.hh, self.H - .5 * self.hh)
        f = {k: float(table(age, FACE_AGES, v)) for k, v in FACE.items()}
        f.update(brow_tilt=0.0, eye_tilt=4.0, smile=.017, lip_up=1.0, nostril=1.0, ear_out=1.0, lash=1.0)
        if self.man and age > 12:
            m = min(1, (age - 12) / 6)
            f["jaw"] += .07 * m
            f["chin"] += .10 * m
            f["brow_t"] += .0035 * m
            f["brow_z"] -= .006 * m
            f["lash"] = .6
        for k, v in who.get("face", {}).items():
            f[k] = f[k] * v if k in ("eye_w", "eye_h", "nose_w", "nose_out", "lip", "brow_t", "brow_l", "mouth_w", "jaw", "cheek", "chin", "width", "ear", "blush", "lash", "nostril", "eye_x") else f[k] + v if k in ("eye_z", "brow_z", "brow_arch", "nose_z", "mouth_z", "lid", "bridge") else v
        self.F = f
        # joints, in metres, left side (+X). The person faces -Y.
        down = math.radians(who.get("arm_angle", 40))
        d = V3(math.sin(down), 0, -math.cos(down))
        sh = V3(g["shoulder_x"], .012, z["shoulder"])
        self.arm_dir = d
        self.J = dict(root=V3(0, 0, 0), pelvis=V3(0, .008, z["pelvis"]), spine_01=V3(0, .012, z["spine_01"]), spine_02=V3(0, .016, z["spine_02"]), neck=V3(0, .014, z["neck"]),
                      head=V3(0, .006, chin + .10 * self.hh), crown=V3(0, .006, self.H), clavicle=V3(.018, .004, z["shoulder"] + .006), shoulder=sh, elbow=sh + d * a["upper"], wrist=sh + d * (a["upper"] + a["fore"]),
                      tips=sh + d * (a["upper"] + a["fore"] + a["hand"]), hip=V3(g["hip_x"], .008, z["hip"]), knee=V3((g["hip_x"] + g["foot_x"]) / 2, -.002, z["knee"]), ankle=V3(g["foot_x"], .014, z["ankle"]))
        self.foot = .150 * self.H * float(table(age, GROW, (1.06, 1.04, 1.0, .985)))
        self.J["ball"] = self.J["ankle"] + V3(.01, -self.foot * .50, -z["ankle"] * .72)
        self.skin = rgb(who["skin"])
        self.hair = rgb(who.get("hair_color", "2B2220"))
        self._trunk()

    def _trunk(self):
        g, z = self.g, self.z
        chest, waist = z["spine_02"] + .30 * (z["shoulder"] - z["spine_02"]), z["spine_01"]
        self.rows = [(z["crotch"] - .02, g["hip_w"] * .80, g["hip_f"] * .72, g["hip_b"] * .80, .012, 2.2), (z["hip"], g["hip_w"], g["hip_f"] * .96, g["hip_b"], .012, 2.3), (z["pelvis"] + .25 * (waist - z["pelvis"]), g["hip_w"] * .97, g["hip_f"], g["hip_b"] * .92, .010, 2.3),
                     (waist, g["waist_w"], g["waist_f"], g["waist_b"], .008, 2.2), (chest, g["chest_w"], g["chest_f"], g["chest_b"], .010, 2.35), (z["shoulder"] - .012, g["chest_w"] * .93, g["chest_f"] * .74, g["chest_b"] * .92, .014, 2.3), (z["neck"] + .012, g["chest_w"] * .47, g["chest_f"] * .45, g["chest_b"] * .60, .018, 2.1)]
        self.trunk_loft = Loft(self.rows)

    def trunk(self, P):
        """Torso without arms, legs or neck."""
        J, g = self.J, self.g
        Q = np.abs(P) * (1, 0, 0) + P * (0, 1, 1)
        d = self.trunk_loft(P, .05)
        return smin(d, capsule(Q, V3(.02, .016, self.z["neck"] - .012), J["shoulder"] + V3(-.012, 0, .002), .044 * g["arm"] / .042, g["arm"] * 1.02), .05)

    def arm(self, P, grow=0.0):
        """Left arm down to the wrist."""
        J, g = self.J, self.g
        d = capsule(P, J["shoulder"], J["elbow"], g["arm"] * 1.02 + grow, g["elbow"] + grow)
        m = J["elbow"] + (J["wrist"] - J["elbow"]) * .25
        d = smin(d, capsule(P, J["elbow"], m, g["elbow"] + grow, g["elbow"] * 1.03 + grow), .02)
        return smin(d, capsule(P, m, J["wrist"], g["elbow"] * 1.03 + grow, g["wrist"] + grow), .03)

    def leg(self, P, grow=0.0):
        """Left leg down to the ankle and the top of the foot."""
        J, g = self.J, self.g
        d = capsule(P, J["hip"] + V3(.004, 0, -.02), J["knee"], g["thigh"] + grow, g["knee_r"] + grow)
        m = J["knee"] + (J["ankle"] - J["knee"]) * .30 + V3(0, .012, 0)
        d = smin(d, capsule(P, J["knee"], m, g["knee_r"] * .97 + grow, g["calf"] + grow), .03)
        d = smin(d, capsule(P, m, J["ankle"], g["calf"] + grow, g["shin"] + grow), .04)
        r = g["shin"]
        d = smin(d, ellipsoid(P, J["ankle"] + V3(0, -.010, -self.z["ankle"] * .30), (r * 1.06 + grow, r * 1.6 + grow, self.z["ankle"] * .55 + grow)), .03)
        return smax(d, .0015 - P[:, 0], .006)            # thighs may touch but never cross

    # -- the head

    def head_base(self, P):
        """Skull, cheeks, jaw and chin (no nose or ears): the surface that eyes, brows and mouth sit on."""
        F, q = self.F, (P - self.head_c) / self.hh
        W = F["width"]
        d = ellipsoid(q, (0, .035, .115), (.368 * W, .412, .385))
        d = smin(d, ellipsoid(q, (0, -.050, -.135), (.300 * W * F["jaw"], .318, .352)), .17)
        for s in (-1, 1):
            d = smin(d, ellipsoid(q, (s * .165 * W, -.205, -.185 + .16 * (1 - min(1, F["cheek"]))), V3(.150, .148, .150) * F["cheek"]), .13)
        d = smin(d, ellipsoid(q, (0, -.222, -.385), V3(.115 * F["jaw"], .108, .100) * F["chin"]), .13)
        a = q * (1, 1, 1)
        a[:, 0] = np.abs(a[:, 0])
        d = smax(d, -ellipsoid(a, (F["eye_x"] * 1.02, -.505, F["eye_z"] + .012), (.135, .150, .100)), .09)
        return d * self.hh

    def head_field(self, P):
        F, q = self.F, (P - self.head_c) / self.hh
        d = self.head_base(P) / self.hh
        z, y0 = F["nose_z"], self.nose_y
        n = ellipsoid(q, (0, y0 - F["nose_out"] * .55, z), (F["nose_w"], F["nose_out"] + .016, F["nose_w"] * .80))
        for s in (-1, 1):
            n = smin(n, ellipsoid(q, (s * F["nose_w"] * .72 * F["nostril"], y0 - F["nose_out"] * .18, z - .008), (F["nose_w"] * .46, .026, F["nose_w"] * .42)), .02)
        if F["bridge"] > .05:
            n = smin(n, capsule(q, V3(0, y0 + .040, F["eye_z"] + .035), V3(0, y0 - F["nose_out"] * .28, z + .02), .020 + .012 * F["bridge"], .026), .045)
        d = smin(d, n, .042)
        a = q * (1, 1, 1)
        a[:, 0] = np.abs(a[:, 0])
        R = rot("z", 24 * F["ear_out"]) @ rot("x", -10)
        c = V3(.362 * F["width"], .045, -.045)
        e = ellipsoid(a, c, V3(.030, .072, .108) * F["ear"], R)
        e = smax(e, -ellipsoid(a, c + R @ V3(.030, -.008, .012), V3(.026, .044, .070) * F["ear"], R), .022)
        e = smin(e, ellipsoid(a, c + R @ V3(-.004, -.038, -.026), V3(.018, .020, .026) * F["ear"], R), .02)
        d = smin(d, e, .026)
        return d * self.hh

    def neck(self, P):
        r = self.g["neck_r"]
        d = capsule(P, V3(0, .016, self.z["neck"] - .03), self.head_c + V3(0, .062, -.26) * self.hh, r * 1.08, r * .97)
        return smin(d, self.trunk(P) + .006, .036)

    @property
    def nose_y(self):
        if not hasattr(self, "_nose_y"):
            self._nose_y = (self.front([0], [self.F["nose_z"]])[0][1] - self.head_c[1]) / self.hh
        return self._nose_y

    def front(self, x, z, lift=0.0):
        """Points on the face at (x, z) in head units, raised by lift (head units) along the surface."""
        if not hasattr(self, "_map"):
            u, v = np.linspace(-.44, .44, 133), np.linspace(-.56, .46, 153)
            X, Z = np.meshgrid(u, v, indexing="ij")
            P = self.head_c + self.hh * np.stack([X, np.full_like(X, -.66), Z], -1).reshape(-1, 3)
            for _ in range(26):
                P[:, 1] += np.clip(self.head_base(P) * .9, 0, None)
            for _ in range(3):
                g = kit.gradient(self.head_base, P)
                P[:, 1] -= np.clip(self.head_base(P) / np.minimum(g[:, 1], -.15), -.01, .01)
            self._map = u, v, np.hstack([P[:, 1:2], unit(kit.gradient(self.head_base, P))]).reshape(*X.shape, 4)
        u, v, M = self._map
        x, z, lift = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float)), np.asarray(lift, float))
        a, c = np.clip((x - u[0]) / (u[1] - u[0]), 0, len(u) - 1.001), np.clip((z - v[0]) / (v[1] - v[0]), 0, len(v) - 1.001)
        i, j = a.astype(int), c.astype(int)
        s, t = (a - i)[..., None], (c - j)[..., None]
        m = (M[i, j] * (1 - s) + M[i + 1, j] * s) * (1 - t) + (M[i, j + 1] * (1 - s) + M[i + 1, j + 1] * s) * t
        P = np.stack([self.head_c[0] + x * self.hh, m[..., 0], self.head_c[2] + z * self.hh], -1)
        return P + unit(m[..., 1:]) * (lift * self.hh)[..., None]

    def skull(self, az, el, off=0.0):
        """A point on the head seen from its middle: azimuth 0 = front, 90 = the person's left; elevation 90 = crown. off in head units."""
        c = self.head_c + V3(0, .03, .06) * self.hh
        look = lambda a, e: np.stack([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)], -1)
        if not hasattr(self, "_radius"):
            u, v = np.radians(np.arange(-180, 181, 6.0)), np.radians(np.arange(-90, 91, 5.0))
            d = look(*np.meshgrid(u, v, indexing="ij")).reshape(-1, 3)
            t = np.full(len(d), self.hh * .9)
            for _ in range(45):
                t -= np.maximum(self.head_base(c + d * t[:, None]), 0) * .85
            self._radius = u, v, t.reshape(len(u), len(v))
        u, v, R = self._radius
        az, el, off = np.broadcast_arrays(np.asarray(az, float), np.asarray(el, float), np.asarray(off, float))
        a, e = np.radians((az + 180) % 360 - 180), np.radians(np.clip(el, -89, 90))
        x, y = np.clip((a - u[0]) / (u[1] - u[0]), 0, len(u) - 1.001), np.clip((e - v[0]) / (v[1] - v[0]), 0, len(v) - 1.001)
        i, j = x.astype(int), y.astype(int)
        s, t = x - i, y - j
        r = (R[i, j] * (1 - s) + R[i + 1, j] * s) * (1 - t) + (R[i, j + 1] * (1 - s) + R[i + 1, j + 1] * s) * t
        return c + look(a, e) * (r + off * self.hh)[..., None]

    def head_angles(self, P):
        d = unit(P - self.head_c - V3(0, .03, .06) * self.hh)
        return np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))

    # -- colour

    def skin_color(self, P, N=None):
        F, q = self.F, (P - self.head_c) / self.hh
        base = np.tile(self.skin, (len(P), 1))
        dark, warm = np.array(mix(self.skin, "7A3B2A", .42)), np.array(mix(self.skin, "E0604A", .55))
        head = step(-.62, -.45, q[:, 2])
        face = head * step(.0, -.12, q[:, 1])
        k = np.zeros(len(P))
        for s in (-1, 1):
            k += np.exp(-((q[:, 0] - s * .205) / .105) ** 2 - ((q[:, 2] - F["eye_z"] + .150) / .082) ** 2) * face * F["blush"]
            k += np.exp(-((q[:, 0] - s * .40) / .06) ** 2 - ((q[:, 2] + .05) / .12) ** 2) * head * .22
        k += np.exp(-(q[:, 0] / .05) ** 2 - ((q[:, 2] - F["nose_z"]) / .045) ** 2) * face * F["blush"] * .55
        c = base + (warm - base) * np.clip(k, 0, 1)[:, None]
        under = head * step(-.36, -.50, q[:, 2]) * .22 + step(-.45, -.62, q[:, 2]) * .12 * step(-1.4, -.7, q[:, 2]) + np.exp(-((q[:, 2] + .53) / .075) ** 2) * step(-.33, -.20, q[:, 1]) * .20       # a soft shadow under the jaw
        a = np.abs(q[:, 0])
        under += np.exp(-((a - F["eye_x"]) / .075) ** 2 - ((q[:, 2] - F["eye_z"] - .02) / .085) ** 2) * face * .10
        c = c + (dark - c) * np.clip(under, 0, 1)[:, None]
        if self.who.get("tired"):          # shadows under the eyes
            k = np.exp(-((a - F["eye_x"]) / .058) ** 2 - ((q[:, 2] - F["eye_z"] + F["eye_h"] + .020) / .022) ** 2) * face
            c = c + (np.array(mix(self.skin, "4A2F4A", .60)) - c) * (self.who["tired"] * k)[:, None]
        return c


# ================================================================ the face

def states(make, names, soft=180):
    """Build a Part from make(state) for the resting face, with one shape key per named expression."""
    p = make(None)
    size = kit.area(p.V, p.T)
    for k in names:
        q = make(k)
        d = q.V - p.V
        if np.abs(d).max() > 1e-5:
            p.K[k] = d
            size = np.maximum(size, kit.area(q.V, p.T))
    p.keep(size > 1e-12)
    return p.crease(soft)


KEYS = ["blink", "smile", "sad", "mouth_open", "brows_up", "brows_worried"]


def eyes(b):
    """Dark glossy ovals with a warm lower iris, two highlights, and a lid that closes."""
    F, out = b.F, []
    iris = rgb(b.who.get("eye_color", "6B4229"))
    dark, rim = rgb("1E1310"), rgb("2A1914")
    n = 16
    th = np.arange(n) * math.tau / n
    w, h = F["eye_w"], F["eye_h"]
    dome = .30 * w

    def lay(side, x, z, lift, state):
        """Eye coordinates (in half-widths and half-heights) -> the face."""
        if state == "smile":
            z = np.where(z < 0, z * .74, z * .97)
        if state == "sad":
            z = z * .93
        if state == "brows_up":
            z = z * 1.05
        if state == "blink":
            shut = -.72 * np.sqrt(np.clip(1 - x * x, 0, 1))
            z, lift = shut + (z - shut) * .07, lift * .35
        t = math.radians(F["eye_tilt"])
        X, Z = x * w, z * h
        X, Z = X * math.cos(t) - Z * math.sin(t), X * math.sin(t) + Z * math.cos(t)
        return b.front(side * (F["eye_x"] + X), F["eye_z"] + Z, lift)

    def bulge(x, z):
        return dome * np.sqrt(np.clip(1.06 - x * x - z * z, 0, 1))

    for side in (1, -1):
        def ball(state):
            rows, cols = [], []
            for r in (0.0, .42, .68, .90, 1.0, 1.07):
                x, z = r * np.cos(th), r * np.sin(th)
                rows.append(lay(side, x, z, bulge(x, z) if r < 1.03 else np.full(n, -.006), state))
                glow = step(.25, -.85, z) * step(.30, .62, r) * step(1.0, .82, r)
                c = np.array(dark) + (np.array(iris) - dark) * (glow * .95 + .10 * step(.4, .7, r))[:, None]
                cols.append(c if r < .95 else np.tile(rim, (n, 1)))
            p = grid(rows, wrap=True, mat="LL_Eye", C=cols, drop=False)
            return p.outward((0, 1, 0), -1)
        out.append(states(ball, KEYS))

        def spark(cx, cz, r):
            def make(state):
                t = np.arange(8) * math.tau / 8
                rows = []
                for k, l in ((0, .0035), (.7, .0032), (1.0, .0005)):
                    x, z = cx + r * k * np.cos(t), cz + r * k * np.sin(t) * w / h
                    rows.append(lay(side, x, z, bulge(x, z) + (l if state != "blink" else -.02), state))
                return grid(rows, wrap=True, mat="LL_Eye", drop=False).outward((0, 1, 0), -1).paint("FBF7F0")
            return states(make, KEYS)
        out += [spark(side * .27, .40, .30), spark(side * -.30, -.38, .13)]

        def lid(state):
            s = np.linspace(-1, 1, 11)
            arc = np.sqrt(np.clip(1 - s * s, 0, 1))
            cover = {"blink": .86, "smile": F["lid"] + .05, "sad": F["lid"] + .10, "brows_up": F["lid"] * .5, "brows_worried": F["lid"] + .03}.get(state, F["lid"])
            top, low = 1.13 * np.sqrt(np.clip(1 - (s * .90) ** 2, 0, 1)) - .12 + .10 * arc, arc * (1 - 2 * cover)
            low = low + (1 - arc) * .02
            X = s * 1.05
            lash = (.10 + .05 * step(-.2, 1, s)) * F["lash"] * arc ** .6
            rows, cols = [], []
            sk = lambda P, k: np.array([mix(c, "7A3B2A", k) for c in b.skin_color(P)])
            for t, up in ((0, -.004), (.20, .0020), (.60, .006), (1, .010)):
                z = top + (low - top) * t
                P = lay(side, X, z, np.maximum(bulge(X, z) * step(0, .3, t), 0) + np.where(arc > .02, up, -.003), None)
                rows.append(P)
                cols.append(sk(P, .10 + .16 * t))
            ink = np.tile(rgb("241713"), (len(s), 1))
            for dz, up in ((0, .0102), (.45, .0125), (1, .002)):
                z = low - lash * dz
                rows.append(lay(side, X, z, np.maximum(bulge(X, z), 0) + np.where(arc > .02, up, -.003), None))
                cols.append(ink)
            return grid(rows, mat="LL_Skin", C=cols, drop=False).outward((0, 1, 0), -1)
        out.append(states(lid, KEYS))
    return out


def brows(b):
    F, out = b.F, []
    col = rgb(b.who["brow_color"]) if "brow_color" in b.who else mix(b.hair, b.skin, b.who.get("brow_soft", .12))
    u = np.linspace(0, 1, 11)
    for side in (1, -1):
        def make(state):
            x0 = F["eye_x"] - F["brow_l"] * .52
            x = x0 + u * F["brow_l"]
            z = F["eye_z"] + F["brow_z"] + F["brow_arch"] * np.sin(np.pi * u ** .85) - .012 * u + F["brow_tilt"] * (u - .4)
            if state == "brows_up":
                z = z + .040 + .010 * np.sin(np.pi * u)
            if state == "brows_worried":
                z, x = z + .046 * (1 - u) ** 1.4 - .016 * u, x - .010 * (1 - u)
            if state == "sad":
                z = z + .030 * (1 - u) ** 1.4 - .014 * u
            if state == "smile":
                z = z + .008
            t = F["brow_t"] * (.62 + .38 * np.sin(np.pi * np.clip(u * 1.05, 0, 1))) * step(-.09, .10, u) * step(1.12, .55, u)
            rows = [b.front(side * x, z + t * k, l) for k, l in ((-1, -.003), (-.62, .0065), (.45, .0085), (1, -.003))]
            return grid(rows, mat="LL_Hair", drop=False).outward((0, 1, 0), -1).paint(col)
        out.append(states(make, KEYS))
    return out


def mouth(b):
    """Soft lips around a warm dark line; opens to a rounded D with a tongue."""
    F = b.F
    s = np.linspace(-1, 1, 15)
    s = np.sign(s) * (1 - (1 - np.abs(s)) ** 1.25)      # more points near the corners
    a = np.sqrt(np.clip(1 - s * s, 0, 1))
    lip = np.array(mix(b.skin, b.who.get("lip_color", "B8504A"), b.who.get("lip_tint", .34)))
    line, deep, tongue = np.array(mix("5A2620", b.skin, .10)), np.array(rgb("4A1A1C")), np.array(rgb("C9655E"))

    def make(state):
        w, z0, up = F["mouth_w"], F["mouth_z"], F["smile"]
        gu, gl, lift = .0042, .0042, F["lip"]
        if state == "smile":
            w, up, z0, gu, gl = w * 1.24, up + .034, z0 - .006, .0048, .0052
        if state == "sad":
            w, up, z0 = w * .86, up - .034, z0 + .004
        if state == "brows_worried":
            w, up = w * .95, up - .010
        if state == "mouth_open":
            w, gu, gl, z0, up = w * .92, .020, .076, z0 + .004, up * .5
        x = s * w
        mid = z0 + up * (np.abs(s) ** 1.9) - up * .35
        U, L = mid + gu * a ** .8, mid - gl * a ** (.8 if state != "mouth_open" else .62)
        tu = lift * .78 * F["lip_up"] * a ** .7 * (1 - .20 * np.exp(-(s / .16) ** 2)) + .001
        tl = lift * a ** .8 + .001
        rows, cols = [], []

        e = step(0, .42, a)                                # the corners sink into the cheek

        def row(z, l, c):
            P = b.front(x, z, l * e - .003 * (1 - e) if l > 0 else l)
            rows.append(P)
            cols.append(np.tile(c, (len(s), 1)) if not callable(c) else c(P))
        skin = b.skin_color
        half = lambda k: (lambda P: skin(P) + (lip - skin(P)) * (k * step(0, .45, a))[:, None])
        row(U + tu * 1.35, -.004, skin)
        row(U + tu * .95, .0022, half(.45))
        row(U + tu * .42, .0068, half(1))
        row(U + tu * .04, .0050, half(1))
        row(U, .0036, line)
        for t, c in ((.30, deep), (.62, deep * .45 + tongue * .55), (.86, tongue)):
            row(U + (L - U) * t, .0032, c if state == "mouth_open" else c)
        row(L, .0036, line)
        row(L - tl * .05, .0054, half(1))
        row(L - tl * .50, .0092, half(1))
        row(L - tl * 1.02, .0026, half(.40))
        row(L - tl * 1.45, -.004, skin)
        return grid(rows, mat="LL_Skin", C=cols, drop=False).outward((0, 1, 0), -1)
    p = states(make, KEYS)
    return [p]


def face_keys(b, part):
    """Let skin and beards follow the expressions: the jaw drops, cheeks lift."""
    F, q = b.F, (part.V - b.head_c) / b.hh
    front = step(.12, -.10, q[:, 1])
    jaw = step(F["mouth_z"] + .02, F["mouth_z"] - .10, q[:, 2]) * front * step(-.66, -.50, q[:, 2])
    part.K["mouth_open"] = jaw[:, None] * V3(0, .010, -.042) * b.hh
    c = sum(np.exp(-((q[:, 0] - s * .195) / .095) ** 2 - ((q[:, 2] - F["eye_z"] + .145) / .075) ** 2)[:, None] * V3(s * .010, -.012, .014) for s in (-1, 1)) * front[:, None]
    part.K["smile"] = c * b.hh
    return part


def head_skin(b, hide=None, collar=None, tris=1850):
    """Head, ears and neck in one piece of skin. collar(P) > 0 is cut away (under clothes); hide(P) > 0 is under hair."""
    c, s = b.head_c, b.hh
    f = lambda P: smin(b.head_field(P), b.neck(P), (.052 + .085 * step(-.02, .26, (P[:, 1] - c[1]) / s)) * s)          # a clear jaw in front, a soft nape behind
    lo, hi = V3(-.58 * s, c[1] - .52 * s, b.z["neck"] - .10), V3(.58 * s, c[1] + .52 * s, b.H + .012)

    def detail(P):
        q = (P - c) / s
        front = step(.02, -.22, q[:, 1]) * step(-.56, -.44, q[:, 2]) * step(.24, .12, q[:, 2])
        ear = bump(np.abs(q[:, 0]), .39, .06) * bump(q[:, 2], -.04, .12) * bump(q[:, 1], .04, .12)
        nose = bump(q[:, 0], 0, .07) * bump(q[:, 2], b.F["nose_z"], .06) * front
        return np.clip(.24 + .42 * front + .5 * ear + .45 * nose, 0, 1)
    p = sculpt(f, lo, hi, s * .017, tris, detail, .0010, "LL_Skin")
    p.keep(p.middle()[:, 2] > lo[2] + .012)
    if collar:
        p.keep(~p.cut(lambda P: -collar(P)))
    if hide:
        m = hide(p.V)
        p.keep(~(m[p.T] > 0).all(1))
    p.paint(b.skin_color)
    return face_keys(b, p)


# ================================================================ hair

def around(table_rows):
    """A smooth function of |azimuth| from (degrees, value) rows."""
    xs, ys = zip(*table_rows)
    return lambda az: table(np.abs((np.asarray(az, float) + 180) % 360 - 180), xs, ys)


SHORT_LINE = [(0, 29), (28, 29), (46, 24), (60, 11), (67, -9), (77, -11), (83, 5), (104, 5), (113, -16), (140, -28), (180, -31)]
LONG_LINE = [(0, 30), (28, 30), (48, 24), (62, 8), (72, -14), (90, -22), (120, -40), (180, -46)]


def cap(b, line, thick, soft=8.0):
    """Hair lying close to the scalp. line(az) is the hairline; thick(az, el) is in head units."""
    def f(P):
        az, el = b.head_angles(P)
        c = (el - line(az)) / soft
        return b.head_base(P) - b.hh * (thick(az, el) * step(-.25, 1, c) - .035 * step(.25, -.7, c))
    return f


def fall(b, az, z, off=0.0):
    """A point on hair hanging from the widest part of the head: azimuth, height (head units from the middle), distance out."""
    az, z = np.broadcast_arrays(np.asarray(az, float), np.asarray(z, float))
    if not hasattr(b, "_wide"):
        a = np.arange(-180, 181, 10.0)
        P = b.skull(a[None], np.arange(-20, 60, 5.0)[:, None])
        b._wide = a, np.hypot(P[..., 0], P[..., 1] - b.head_c[1] - .03 * b.hh).max(0)
    r = np.interp((az + 180) % 360 - 180, *b._wide) + np.asarray(off) * b.hh
    t = np.radians(az)
    return np.stack([np.sin(t) * r, b.head_c[1] + .03 * b.hh - np.cos(t) * r, b.head_c[2] + z * b.hh], -1)


def lock(b, P, w, t):
    """Rows for kit.Strands from points and (tapering) half widths and thicknesses in head units."""
    n = len(P)
    f = lambda v: np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(v)), v) if hasattr(v, "__len__") else np.full(n, v)
    return np.column_stack([P, f(w) * b.hh, f(t) * b.hh])


def combed(b, line, count, off=.045, width=.062, thick=.030, start=78, past=4, swirl=0, seed=1, jitter=.35, range_=(-180, 180), whorl=(180, 78)):
    """Locks that run from the crown out to the hairline, like hair after a comb."""
    r = np.random.default_rng(seed)
    out = []
    for i in range(count):
        a1 = range_[0] + (range_[1] - range_[0]) * (i + .5 + r.uniform(-jitter, jitter)) / count
        e1 = float(line(a1)) - past * r.uniform(.5, 1.3)
        t = np.linspace(0, 1, 6)
        az = a1 - swirl * (1 - t)
        el = start + (e1 - start) * t ** .92
        o = off * (1.05 - .75 * t ** 1.6) * r.uniform(.88, 1.14)
        out.append(lock(b, b.skull(az, el, o), np.array((.35, .8, 1, 1.05, .9, .45)) * width * r.uniform(.85, 1.15), np.array((.8, 1, 1, .9, .6, .25)) * thick))
    return out


def fringe(b, locks, off=.050, width=.055, thick=.030, tip=.32):
    """Locks over the forehead: each is a list of (azimuth, elevation) with an optional lift. tip: how blunt they end."""
    out = []
    for k in locks:
        k = np.array([(*p, 0)[:3] for p in k], float)
        n = len(k)
        out.append(lock(b, b.skull(k[:, 0], k[:, 1], off * np.linspace(1.1, .72, n) + k[:, 2]), np.array((.6, 1, 1.05, tip)) * width, np.array((.8, 1, .9, max(.35, tip * .6))) * thick))
    return out


def hanging(b, azs, z_end, top=(74, 40, 12), off=.055, width=.075, thick=.032, curl=.03, seed=3, part_az=0, taper=.45, sway=0):
    """Long locks that lie over the crown and hang straight down to z_end (head units), tucking in at the tips."""
    r = np.random.default_rng(seed)
    out = []
    for az in azs:
        ze = (z_end(az) if callable(z_end) else z_end) + r.uniform(-.012, .012)
        up = [b.skull(part_az + (az - part_az) * k, e, off * .95) for k, e in zip((.55, .88, 1.0), top)]
        zz = np.linspace(.02, ze, 4)
        t = np.linspace(0, 1, 4)
        dn = [fall(b, az + sway * k, z, off - curl * k ** 2.2) for z, k in zip(zz, t)]
        P = np.vstack([np.reshape(q, (1, 3)) for q in up + dn])
        out.append(lock(b, P, np.array((.55, .9, 1, 1, 1, .95, taper)) * width * r.uniform(.92, 1.1), np.array((.7, 1, 1, 1, 1, .9, .45)) * thick))
    return out


def plait(b, path, r0, r1):
    """A real three-strand plait along a path of points: each strand weaves side to side and passes over, then under.
    Returns a field and the frame along the path."""
    length = mag(np.diff(curve(path, 60), axis=0)).sum()
    turns = max(2.0, length / (1.75 * (r0 + r1)))
    n = int(turns * 14) + 2
    c = curve(path, n)
    t = unit(np.gradient(c, axis=0))
    out = unit((c - V3(0, b.head_c[1] + .03 * b.hh, 0)) * (1, 1, 0))
    side = unit(np.cross(t, out))
    out = np.cross(side, t)
    u = np.linspace(0, 1, n)
    r = r0 + (r1 - r0) * u
    strands = []
    for k in range(3):
        a = math.tau * (turns * u + k / 3)
        p = c + side * (np.sin(a) * r * .60)[:, None] + out * (np.sin(2 * a) * r * .30)[:, None]
        strands.append((p, unit(np.gradient(p, axis=0)), r * .50, mag(np.diff(p, axis=0)).mean() / 2))

    def f(P):
        d = np.full(len(P), 1.0)
        for p, w, rad, half in strands:
            i = ((p * p).sum(1) - 2 * (P @ p.T)).argmin(1)
            q = P - p[i]
            l = np.einsum("ij,ij->i", q, w[i])
            q = q - w[i] * np.clip(l, -half, half)[:, None]
            d = smin(d, mag(q) - rad[i], r0 * .07)
        return d
    return f, (c, t, out, side)


def hair_color(b, sheen=None, body=None):
    """Hair that is lighter on the crown, darker low down and in the grooves between locks. body: field of the hair under the locks."""
    base = b.hair
    shine = np.array(rgb(sheen) if sheen else mix(base, "A8846C", .26))
    low = np.array(mix(base, "0E0A09", .35))

    def f(P, N):
        q = (P - b.head_c) / b.hh
        k = np.exp(-((q[:, 2] - .30 + .16 * np.abs(q[:, 0])) / .13) ** 2) * step(-.2, .7, N[:, 2]) * .85
        c = np.tile(base, (len(P), 1))
        c = c + (shine - c) * k[:, None]
        d = step(.05, -.45, q[:, 2]) * .55
        c = c + (low - c) * d[:, None]
        if body is not None:
            h = body(P) / b.hh
            c = c + (shine - c) * (step(.030, .062, h) * .30)[:, None]
            c = c * (1 - .42 * step(.030, .006, h))[:, None]
        g = b.who.get("grey", 0)
        if g:
            az, el = b.head_angles(P)
            m = np.exp(-((np.abs(az) - 72) / 26) ** 2) * step(34, 2, el) * g * step(-.55, -.38, q[:, 2])      # temples only, not a plait
            c = c + (np.array(rgb("9C948C")) - c) * np.clip(m, 0, 1)[:, None]
        return c
    return f


def hair_part(b, f, tris, cell=.0165, lo=(-.62, -.62, -.62), hi=(.62, .72, .84), detail=None, color=None):
    c, s = b.head_c, b.hh

    def front(P):
        """More triangles where locks end: over the forehead and round the ears."""
        az, el = b.head_angles(P)
        return .42 + .50 * step(95, 50, np.abs(az)) * step(62, 40, el)
    p = sculpt(f, c + V3(*lo) * s, c + V3(*hi) * s, s * cell, tris, detail or front, .0005, "LL_Hair", smooth=1)
    p.keep(~p.cut(lambda P: b.head_base(P) + .004 * s))          # a clean hairline where hair meets skin
    # drop what is buried in the head
    m = b.head_base(p.V) < -.012 * s
    p.keep(~m[p.T].all(1))
    return p.paint(color or hair_color(b))


def hair_bob(b, length=-.36, tris=2300, fringe_=True):
    """Chin-length bob with a side-swept fringe."""
    line = around([(0, 33), (30, 32), (48, 27), (62, 14), (74, 2), (100, -30), (180, -44)])
    k = cap(b, line, lambda az, el: .055 + .012 * step(20, 80, el))
    azs = [62, 78, 95, 113, 132, 151, 170, 189, 208, 227, 246, 264, 281, 298]
    locks = hanging(b, azs, lambda az: length + .05 * step(60, 100, min(az, 360 - az)) - .02, off=.058, width=.098, thick=.042, curl=.055, part_az=20, taper=.92)
    if fringe_:
        locks += fringe(b, [[(22, 72), (2, 52), (-22, 34), (-50, 18)], [(20, 66), (-6, 46), (-32, 27), (-60, 6)], [(24, 62), (8, 44), (-10, 30), (-36, 21)], [(14, 72), (-20, 57), (-50, 38), (-74, 10)], [(28, 68), (40, 48), (50, 30), (60, 8)], [(26, 60), (30, 44), (38, 31), (52, 19)]], width=.076, thick=.038)
    s = Strands(locks, b.head_c + V3(0, .03, .02) * b.hh, k=.006 * b.hh)
    f = lambda P: smin(k(P), s(P), .016 * b.hh)
    return [hair_part(b, f, tris, color=hair_color(b, body=k))], f


def hair_boy(b, tris=2200, messy=1.0, tuft=1.0, seed=4):
    """Short, thick, a little untidy, with a tuft that never lies down."""
    line = around(SHORT_LINE)
    k = cap(b, line, lambda az, el: .030 + .034 * step(5, 60, el))
    locks = combed(b, line, 19, off=.044, width=.078, thick=.032, swirl=24 * messy, seed=seed, past=1, range_=(62, 298))
    locks += fringe(b, [[(30, 74), (24, 54, .012), (18, 38, .014), (6, 23)], [(6, 74), (4, 54, .016), (-3, 37, .016), (-15, 21)], [(-18, 74), (-20, 54, .012), (-25, 38, .012), (-38, 22)], [(54, 70), (44, 50, .008), (38, 35, .010), (27, 22)], [(-48, 72), (-48, 50, .008), (-49, 34, .008), (-58, 17)], [(74, 66), (62, 44, .004), (56, 28, .004), (48, 15)]], off=.052, width=.080 , thick=.036)
    if tuft:
        c = b.skull(150, 74, .02).reshape(3)
        for dx, dy, h, w in ((.030, .070, .150, .046), (-.055, .045, .115, .042), (.090, .020, .100, .038)):
            tip = c + V3(dx, dy, h * tuft) * b.hh
            locks.append(lock(b, np.array([c + V3(dx * .1, 0, -.03) * b.hh, c + V3(dx * .45, dy * .15, h * .5 * tuft) * b.hh, tip]), (w * 1.3, w * 1.1, w * .30), (w, w * .8, w * .3)))
    s = Strands(locks, b.head_c + V3(0, .03, .02) * b.hh, k=.006 * b.hh)
    f = lambda P: smin(k(P), s(P), .015 * b.hh)
    return [hair_part(b, f, tris, color=hair_color(b, body=k))], f


def hair_curly(b, tris=2900, size=.075, line=None, thick=.055, seed=7, count=88, top=1.25):
    """A cloud of rounded curls."""
    line = around(line or SHORT_LINE)
    k = cap(b, line, lambda az, el: thick * (.7 + .5 * step(0, 70, el)))
    r = np.random.default_rng(seed)
    pts = []
    for i in range(count * 2):
        z = 1 - 2 * (i + .5) / (count * 2)
        el, az = math.degrees(math.asin(z)), (i * 137.508 + r.uniform(-9, 9)) % 360 - 180
        if el > line(az) + 5:
            pts.append((az, el, size * r.uniform(.80, 1.16) * (1 + (top - 1) * step(10, 70, el))))
    a = np.array(pts)
    C = b.skull(a[:, 0], a[:, 1], thick * .80 + (a[:, 2] - size) * .3)
    R = a[:, 2] * b.hh * .92

    def f(P):
        d = k(P)
        for c, rad in zip(C, R):
            m = mag(P - c) < rad + .02 * b.hh + .012
            if m.any():
                d[m] = smin(d[m], mag(P[m] - c) - rad, .014 * b.hh)
        return d
    return [hair_part(b, f, tris, cell=.018)], f


def hair_plait(b, tris=1900, length=1.0, tie="magenta", over=False, size=1.0):
    """Hair swept back from a centre parting into one long plait."""
    line = around(LONG_LINE)
    k = cap(b, line, lambda az, el: .044 + .012 * step(10, 70, el))
    locks = []
    for s in (1, -1):
        for a0, e0, pts in ((2, 35, [(26, 28), (54, 11), (88, -13), (138, -31), (172, -34)]), (2, 43, [(26, 35), (58, 19), (96, -5), (142, -26), (172, -31)]), (2, 52, [(28, 44), (64, 28), (104, 5), (146, -18), (172, -28)]),
                            (2, 62, [(32, 54), (72, 38), (114, 15), (152, -10), (173, -25)]), (2, 72, [(44, 63), (86, 47), (126, 24), (158, -2), (174, -22)]), (4, 82, [(70, 70), (112, 53), (144, 31), (166, 4), (176, -18)])):
            q = np.array([(s * a0, e0)] + [(s * p, e) for p, e in pts], float)
            locks.append(lock(b, b.skull(q[:, 0], q[:, 1], np.array((.030, .050, .058, .058, .054, .042))), np.array((.55, .9, 1, 1, .9, .7)) * .052, .026))
    c = b.head_c
    root = b.skull(180, -24, .040).reshape(3)
    back = b.g["chest_b"] + .046
    if over:
        path = [root + V3(.0, .01, .02) * b.hh, root + V3(-.10, .02, -.12) * b.hh, V3(-.34 * b.hh, c[1] + .26 * b.hh, b.z["neck"] + .012), V3(-.42 * b.hh, -.02, b.z["shoulder"] + .046), V3(-.37 * b.hh, -b.g["chest_f"] - .040, b.z["shoulder"] - .075), V3(-.33 * b.hh, -b.g["chest_f"] - .046, b.z["spine_02"] - .02 * length)]
    else:
        path = [root + V3(0, .0, .03) * b.hh, root + V3(0, .055, -.13) * b.hh, V3(0, back + .016, b.z["shoulder"] - .02), V3(0, back + .004, b.z["spine_02"]), V3(0, back - .006, b.z["spine_02"] - .10 * b.H * length)]
    r0, r1 = .112 * b.hh * size, .074 * b.hh * size
    fp, (cc, t, out, side) = plait(b, path, r0, r1)
    s = Strands(locks, c + V3(0, .03, .02) * b.hh, k=.005 * b.hh)
    e = np.linspace(22, 92, 9)
    part = np.column_stack([b.skull(0, e, .052), np.full(9, .017 * b.hh)])      # the parting, a groove from the hairline to the crown
    f = lambda P: smax(smin(k(P), s(P), .012 * b.hh), -sweep(P, part), .016 * b.hh)
    parts = [hair_part(b, f, tris, color=hair_color(b, body=k))]
    q = sculpt(fp, cc.min(0) - .05, cc.max(0) + .05, .0045, 1080, None, .0004, "LL_Hair", smooth=1).paint(hair_color(b))
    # the tie, and the brush of hair below it
    e, d, F = cc[-1], t[-1], np.stack([side[-1], out[-1]])
    r = r1
    tail = sculpt(lambda P: smin(ellipsoid(P, e + d * r * 1.5, (r * .66, r * .58, r * 1.4)), capsule(P, e, e + d * r * 2.4, r * .55, r * .26), .01), e - .07, e + .07, .004, 130, None, mat="LL_Hair").paint(hair_color(b))
    loop = grid([e + d * (r * (.18 + h)) + kit.ring(12, r * w, r * w * .92) @ F for h, w in ((-.32, .50), (-.24, .82), (.0, .92), (.24, .82), (.32, .50))], wrap=True).paint(tie)
    for p in (q, tail, loop):
        p.how = "plait"
    return parts + [q, tail, loop], f


def hair_side(b, tris=1900, part_az=32, volume=1.0, line=None, back=.0, seed=9):
    """A neat short cut with a side parting."""
    line = around(line or SHORT_LINE)
    k = cap(b, line, lambda az, el: (.024 + .036 * step(8, 62, el) + .030 * step(46, 80, el)) * volume)          # full at the crown, so no lock makes a peak there
    s = 1 if part_az > 0 else -1
    p = abs(part_az)
    locks = combed(b, line, 15, off=.032 * volume, width=.080, thick=.026, seed=seed, past=0, range_=(70, 290), swirl=10)
    for a, e in ((0, 44), (0, 54), (0, 64), (2, 74)):
        k2 = np.array([(p - a, e), (p - 26, e + 4), (p - 62, e - 2), (p - 96, e - 16 + back)], float)
        locks.append(lock(b, b.skull(s * k2[:, 0], k2[:, 1], np.array((.022, .062, .060, .040)) * volume), np.array((.6, 1, 1.05, .6)) * .075, .034))
    for a, e in ((6, 42), (8, 54), (14, 66)):
        k2 = np.array([(p + a - 4, e), (p + 14 + a, e - 6), (p + 30 + a, e - 22), (p + 42 + a, max(e - 42, 4))], float)
        locks.append(lock(b, b.skull(s * k2[:, 0], k2[:, 1], np.array((.020, .040, .038, .030)) * volume), np.array((.6, 1, 1, .5)) * .062, .028))
    st = Strands(locks, b.head_c + V3(0, .03, .02) * b.hh, k=.007 * b.hh)
    f = lambda P: smin(k(P), st(P), .016 * b.hh)
    return [hair_part(b, f, tris, color=hair_color(b, body=k))], f


# ================================================================ headwear

def gathered(b, line, target, azs, off=.046, width=.066, thick=.026, lift=3):
    """Locks combed from the hairline to one gathering point (azimuth, elevation), as for a ponytail."""
    look = lambda a, e: np.stack([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)], -1)
    z = look(*np.radians(target))
    out = []
    for az in azs:
        a = look(math.radians(az), math.radians(float(line(az)) + lift))
        w = math.acos(np.clip(a @ z, -1, 1))
        t = np.linspace(0, 1, 6)[:, None]
        d = (np.sin((1 - t) * w) * a + np.sin(t * w) * z) / max(math.sin(w), 1e-3)
        A, E = np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
        out.append(lock(b, b.skull(A, E, off * np.array((.10, .72, 1.05, 1.05, 1.0, .9))), np.array((.62, .95, 1.05, 1, .8, .45)) * width, np.array((.45, .85, 1, 1, .9, .8)) * thick))
    return out


def tail(b, path, radii, tris=420, grooves=5, tie=None):
    """A ponytail or pigtail: a soft tapering form with grooves, and the tie that holds it. path starts at the tie."""
    s = b.hh
    c = curve(np.column_stack([np.asarray(path, float), np.asarray(radii, float) * s]), 24)
    t = unit(np.gradient(c[:, :3], axis=0))
    u = unit(np.cross(t, V3(.3, .2, 1)))
    v = np.cross(t, u)

    def f(P):
        i = ((c[:, :3] ** 2).sum(1) - 2 * (P @ c[:, :3].T)).argmin(1)
        q = P - c[i, :3]
        a = np.arctan2(np.einsum("ij,ij->i", q, v[i]), np.einsum("ij,ij->i", q, u[i]))
        return mag(q) - c[i, 3] * (1 + .07 * np.sin(a * grooves + i * .10))
    lo, hi = c[:, :3].min(0) - c[:, 3].max() - .02, c[:, :3].max(0) + c[:, 3].max() + .02
    p = sculpt(f, lo, hi, s * .021, tris, None, .0005, "LL_Hair", smooth=1)
    low, deep = np.array(mix(b.hair, "A8846C", .20)), np.array(mix(b.hair, "0E0A09", .35))
    p.paint(lambda P, N: deep + (low - deep) * np.clip(N[:, 2:] * .5 + .5, 0, 1))
    parts = [p]
    if tie:
        F, r = np.stack([u[1], v[1]]), c[1, 3]
        w = r + .012 * s
        ringed = [c[1, :3] + t[1] * h * s + kit.ring(12, w * k, w * k) @ F for h, k in ((-.036, .70), (-.030, 1.12), (0, 1.40), (.030, 1.12), (.036, .70))]
        parts.append(grid(ringed, wrap=True).paint(tie))
    return parts


def straight_fringe(b, azs=(-46, -31, -16, 0, 16, 31, 46), low=19, width=.074):
    """A soft, straight fringe with a gently scalloped edge."""
    return fringe(b, [[(a * .62, 70), (a * .80, 52, .008), (a * .95, 36, .010), (a * 1.05, low + 1.5 * abs(a) / 42)] for a in azs], width=width, thick=.036, tip=.86)


TIED_LINE = [(0, 30), (28, 30), (48, 24), (60, 10), (68, -3), (76, -4), (84, 7), (102, 6), (114, -16), (140, -32), (180, -36)]


def tied(b, targets, azs, tris, bangs, line=TIED_LINE, thick=.036):
    """The hair on the head for every gathered style: returns the part and its field."""
    line = around(line)
    k = cap(b, line, lambda az, el: thick + .010 * step(10, 70, el))
    locks = [q for target, side in zip(targets, azs) for q in gathered(b, line, target, side)] + (bangs or [])
    s = Strands(locks, b.head_c + V3(0, .03, .02) * b.hh, k=.007 * b.hh)
    f = lambda P: smin(k(P), s(P), .016 * b.hh)
    return hair_part(b, f, tris, color=hair_color(b, body=k)), f


def hair_pony(b, tris=1650, length=.86, tie="teal", bangs=True, height=50, size=1.0):
    """A high ponytail that arches up before it falls, so it shows from the front, and a straight fringe."""
    p, f = tied(b, [(180, height)], [np.linspace(48, 312, 17)], tris, straight_fringe(b) if bangs else gathered(b, around(LONG_LINE), (180, height), np.linspace(-44, 44, 7)))
    a = b.skull(180, height, .045).reshape(3)
    d = unit(a - b.head_c - V3(0, .03, .06) * b.hh)
    s = b.hh
    path = [a - d * .03 * s, a + d * .05 * s, a + (d * .16 + V3(0, .02, .02)) * s, a + (d * .24 + V3(0, .07, -.10)) * s, a + (d * .17 + V3(0, .11, -.12 - .48 * length)) * s, a + (d * .08 + V3(0, .09, -.12 - length)) * s]
    return [p] + tail(b, path, np.array((.056, .058, .118, .148, .128, .026)) * size, 520, tie=tie), f


def hair_long(b, tris=2150, length=-.66, band_="teal"):
    """Straight hair to the shoulders with a full fringe, a hairband and a bow."""
    line = around([(0, 33), (30, 32), (48, 27), (62, 14), (74, 2), (100, -30), (180, -44)])
    k = cap(b, line, lambda az, el: .050 + .012 * step(20, 80, el))
    azs = [56, 70, 86, 104, 123, 142, 161, 180, 199, 218, 237, 256, 274, 290, 304]
    locks = hanging(b, azs, lambda az: length + .06 * step(65, 105, min(az, 360 - az)) - .06, off=.054, width=.092, thick=.040, curl=.030, taper=.80) + straight_fringe(b, low=18, width=.080)
    st = Strands(locks, b.head_c + V3(0, .03, .02) * b.hh, k=.006 * b.hh)
    f = lambda P: smin(k(P), st(P), .015 * b.hh)
    parts, s = [hair_part(b, f, tris, lo=(-.64, -.62, -.86), color=hair_color(b, body=k))], b.hh
    # the hairband runs from ear to ear, a little in front of the crown
    t = np.radians(np.linspace(-104, 104, 19))
    d = unit(np.stack([np.sin(t), -.34 * np.cos(t) + .05, np.cos(t)], 1))
    o = b.head_c + V3(0, .03, .06) * s
    P = hit(f, o + d * s * .95, -d, far=.8 * s, n=60)
    P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    parts.append(strap(P + d * .006 * s, d, .066 * s, .024 * s, 6, 3).paint(shade_cloth(b, band_, .15, 0)))
    # and a soft bow on her left
    i = 13
    x, y = unit(P[i + 1] - P[i - 1]), unit(np.cross(d[i], P[i + 1] - P[i - 1]))
    c = P[i] + d[i] * .040 * s
    for m in (1, -1):
        w = unit(y * m + x * .34 + d[i] * .10)
        R = np.stack([w, unit(np.cross(d[i], w)), np.cross(w, unit(np.cross(d[i], w)))], 1)
        parts.append(ellipsoid_part(c + w * .092 * s, V3(.088, .062, .030) * s, 12, 7, R=R).paint(shade_cloth(b, band_, .3, 0)))
    parts.append(ellipsoid_part(c + d[i] * .008 * s, V3(.030, .034, .030) * s, 10, 6).paint(shade_cloth(b, mix(band_, "FFFFFF", .15), .2, 0)))
    return parts, f


def hair_pigtails(b, tris=1700, length=.27, tie="orange", at=(104, 6), size=1.0):
    """Two short pigtails and a parting, with a slightly wild fringe."""
    bangs = fringe(b, [[(14, 74), (12, 54, .010), (8, 38, .012), (-2, 21)], [(-10, 74), (-12, 54, .012), (-16, 37, .012), (-27, 20)], [(34, 72), (30, 50, .008), (26, 35, .010), (15, 20)], [(-34, 72), (-36, 50, .008), (-39, 34, .008), (-49, 17)], [(54, 66), (48, 46, .006), (45, 31, .006), (37, 18)]], width=.074, thick=.034)
    p, f = tied(b, [at, (-at[0], at[1])], [np.linspace(50, 178, 9), -np.linspace(50, 178, 9)], tris, bangs)
    parts, s = [p], b.hh
    for m in (1, -1):
        a = b.skull(m * at[0], at[1], .040).reshape(3)
        o = V3(m, .10, -.15)
        path = [a - o * .03 * s, a + o * .04 * s, a + V3(m * .115, .02, -.030) * s, a + V3(m * .125, .03, -.55 * length) * s, a + V3(m * .085, .02, -length) * s]
        parts += tail(b, path, np.array((.044, .046, .080, .078, .018)) * size, 280, 4, tie)
    return parts, f


def hair_bun(b, tris=1700, at=(180, 4), size=.135, bangs=None, tie=None):
    """Swept back into a round bun. bangs: `side` for a swept fringe."""
    side = fringe(b, [[(24, 66), (4, 50), (-20, 34), (-52, 14)], [(26, 60), (12, 44), (-8, 31), (-40, 19)], [(28, 66), (40, 46), (52, 26), (62, 4)]], width=.070, thick=.030) if bangs == "side" else []
    p, f = tied(b, [at], [np.linspace(8, 352, 23) if not side else np.linspace(52, 308, 17)], tris, side, thick=.040)
    s = b.hh
    a = b.skull(at[0], at[1], .035).reshape(3)
    d = unit(a - b.head_c - V3(0, .03, .06) * s)
    c = a + d * size * .62 * s
    u, v = unit(np.cross(d, kit.UP)), kit.UP

    def g(P):
        q = P - c
        x, y, z = q @ u, q @ np.cross(d, u), q @ d
        r = np.hypot(x, y) / s
        return ellipsoid(P, c, (size * s,) * 3) - .008 * s * np.sin(np.arctan2(y, x) * 2 + r * 48) * step(.02, .06, r)
    q = sculpt(g, c - size * 1.3 * s, c + size * 1.3 * s, s * .018, 420, None, .0005, "LL_Hair", smooth=1).paint(hair_color(b))
    return [p, q], f


def marks(b, kind):
    """Small things that make a face its own: freckles, a beauty mark, ear studs."""
    F, out = b.F, []

    def dot(x, z, r, color):
        e = kit.ring(7, r, r)
        return grid([b.front(x + e[:, 0] * k, z + e[:, 1] * k, l) for k, l in ((0, .0034), (.8, .0028), (1.0, -.0010))], wrap=True, mat="LL_Skin").outward(FRONT).paint(color)
    if kind == "freckles":
        for s in (-1, 1):
            for x, z in ((.0, 0), (.034, .016), (.030, -.020), (-.030, .012)):
                out.append(dot(s * (F["eye_x"] * 1.02 + x), F["eye_z"] - .128 + z, .0075, mix(b.skin, "8A4A2C", .38)))
    if kind == "mole":
        out.append(dot(F["eye_x"] * 1.02, F["eye_z"] - .165, .0105, mix(b.skin, "3A1E16", .72)))
    if kind == "studs":
        for s in (-1, 1):
            c = b.head_c + V3(s * .392 * F["width"], .030, -.128) * b.hh
            P = settle(b.head_field, c, 5, .03)
            out.append(ellipsoid_part(P, V3(1, 1, 1) * .017 * b.hh, 6, 4, "LL_Metal").paint("E0B24A"))
    return out


# ================================================================ headwear: scarves and caps

def tudung(look, color, under=None, front=.30, back=.24, folds=1.0, cross=True, pin=None, tris=2300, side=1, trim=None):
    """A headscarf: close round the face, pinned under the chin, falling over the shoulders in soft folds.
    front, back: how far below the shoulders it reaches (share of the distance to the waist)."""
    b, F = look.b, look.b.F
    c, s, k = b.head_c, b.hh, b.H / 1.6
    z, g = b.z, b.g
    cloth = look.top or b.trunk
    chin = c + V3(0, -.24, -.47) * s
    drop = z["shoulder"] - z["spine_01"]
    zf, zb = z["shoulder"] - front * drop * 1.6, z["shoulder"] - back * drop * 1.6
    head = lambda P: smin(b.head_base(P) - (.030 + .030 * step(-.10, .30, (P[:, 1] - c[1]) / s)) * s, ellipsoid(P, c + V3(0, .16, .13) * s, V3(.40 * F["width"], .40, .37) * s), .10 * s)
    neck = lambda P: capsule(P, chin + V3(0, .235 * s, .06 * s), V3(0, .006, z["neck"] - .012 * k), .255 * s, .118 * k + .012)

    def f(P):
        over = cloth(P) - .013 * k
        over = smax(over, P[:, 2] - (z["neck"] + .05), .02)
        d = smin(smin(head(P), neck(P), .10 * s), over, .075 * k)
        q = P - chin
        # folds fan out from the pin under the chin, and gather round the neck
        a = np.arctan2(q[:, 0], -(q[:, 2] - .02))
        r = mag(q)
        fr = step(.03, -.05, P[:, 1])
        w = step(.03 * k, .14 * k, r) * step(chin[2] + .06 * s, chin[2] - .05 * s, P[:, 2])
        d = d - .0052 * k * folds * np.sin(a * 8.5 + 1.1 * np.sin(a * 2.0 + .6) + .5) * w * (.35 + .65 * fr)
        t = (P[:, 2] - z["neck"]) * 95 / k + 1.5 * np.sin(np.arctan2(P[:, 0], P[:, 1]) * 1.5)
        d = d - .0030 * k * folds * np.sin(t) * np.exp(-((P[:, 2] - z["neck"] - .010) / (.055 * k)) ** 2) * step(-.02, .06, P[:, 1])
        if cross:          # one end laid across the other
            u = side * q[:, 0] * .80 + (q[:, 2] + .012) * .60
            d = d - .0085 * k * step(.004, -.004, u) * fr * step(chin[2] - .0 * s, chin[2] - .10 * s, P[:, 2])
        return d
    lo = V3(-g["shoulder_x"] - .17 * k, -.36 * k, min(zf, zb) - .05)
    hi = V3(g["shoulder_x"] + .17 * k, .34 * k, b.H + .09 * s + .02)
    dense = lambda P: np.clip(.36 + .34 * step(.03, -.10, P[:, 1]) + .25 * step(chin[2] + .1 * s, chin[2] - .02, P[:, 2]), 0, 1)
    p = sculpt(f, lo, hi, .0052 * k, tris, dense, .0009, "LL_Cloth")

    def opening(P):
        """Negative inside the face opening."""
        q = (P - c) / s
        zz, half = q[:, 2] + .115, .322 * F["width"] * (1 - .20 * step(-.10, -.46, q[:, 2]))
        up, low = .365, .395
        e = ((np.abs(q[:, 0]) / half) ** 2.35 + (np.abs(zz) / np.where(zz > 0, up, low)) ** 2.35) ** (1 / 2.35) - 1
        return np.maximum(e * .33, q[:, 1] - .02) * s

    def edge(P):
        """Negative below the hem: a soft point in front, a curve behind, and clear of the arms at the sides."""
        a = np.clip(np.abs(P[:, 0]) / (g["shoulder_x"] * .92), 0, 1.6)
        fr = step(.05, -.05, P[:, 1])
        up = z["shoulder"] + .03 * k
        h = fr * (zf + (up - zf) * a ** 2.6) + (1 - fr) * (zb + (up - zb) * a ** 3.0)
        return (P[:, 2] - h) * .7
    p.keep(~p.cut(opening))
    p.keep(~p.cut(edge))
    p.largest()
    p.shade().paint(shade_cloth(b, color, .26, .05))
    if trim:
        p.paint(shade_cloth(b, trim, .2, 0), p.stripe(lambda P: edge(P) - .014, .005))
    p.hem(.0050, .014, roll=.75)
    p.how = "scarf"
    parts = [p]
    # the band of the cap worn underneath, just showing above the forehead
    g2 = lambda P: b.head_base(P) - .016 * s
    q = sculpt(g2, c + V3(-.42 * F["width"], -.50, .02) * s, c + V3(.42 * F["width"], -.05, .36) * s, s * .02, 260, None, .0006, "LL_Cloth")
    wide = lambda P: opening(P) + .030 * s * step(.02, .12, (P[:, 2] - c[2]) / s)
    q.keep(~q.cut(wide))
    q.keep(q.cut(lambda P: opening(P) - .03 * s))
    q.paint(shade_cloth(b, under or mix(color, "1E1A24", .45), .1, 0)).hem(.0025, .006, rings=2)
    q.how = "head"
    parts.append(q)
    if pin:
        at = settle(f, chin + V3(side * .030 * k, -.03, -.050 * k), 6, .05).reshape(3)
        n = unit(kit.gradient(f, at[None]))[0]
        r = disc(at + n * .002, n, .0085 * k, .004, 10, "LL_Metal").paint(pin)
        r.how = "scarf"
        parts.append(r)
    return parts, lambda P: np.maximum(f(P), .075 * s - opening(P))


def cap_captain(look, field_, color="loop_green", band_="loop_cream", badge=True):
    """A bus captain's peaked cap, with a small brass bell on the front."""
    b, F = look.b, look.b.F
    c, s = b.head_c, b.hh
    R = rot("x", -10)                    # higher in front, so the brows stay in view
    o = c + V3(0, .025, .215) * s
    n = 24
    t = np.arange(n) * math.tau / n
    d = np.stack([np.sin(t), -np.cos(t), 0 * t], 1) @ R.T
    up = R @ kit.UP
    fr = .5 + .5 * np.cos(t)
    rim = hit(lambda P: np.minimum(field_(P), b.head_base(P)), o + d * s * .9, -d, far=.9 * s, n=60)
    r = mag(rim - o)
    r = r + .012 * s                     # smooth the ring so locks of hair don't dent it
    r = np.maximum(r, sum(np.roll(r, i) for i in range(-2, 3)) / 5)
    P = lambda k, h, lift=0.0: o + d * (r * k)[:, None] + up * ((h + lift * fr) * s)[:, None]
    ones = np.ones(n)
    green, cream = shade_cloth(b, color, .16, 0), shade_cloth(b, band_, .1, 0)
    body = grid([P(.985 * ones, -.012 * ones), P(1.012 * ones, 0 * ones), P(1.018 * ones, .105 * ones, .01), P(1.06 * ones, .125 * ones, .015), P(1.185 * ones, .175 * ones, .035), P(1.205 * ones, .205 * ones, .05), P(1.12 * ones, .245 * ones, .06), P(.80 * ones, .262 * ones, .05), P(.40 * ones, .262 * ones, .03), P(.02 * ones, .260 * ones, .01)], wrap=True).crease(50).paint(green)
    top_ = tube(P(1.205 * ones, .200 * ones, .05)[np.r_[0:n, 0]], .009 * s, 5, ends=False).paint(cream)
    strip = grid([P(1.020 * ones, .012 * ones), P(1.040 * ones, .020 * ones), P(1.044 * ones, .080 * ones, .008), P(1.024 * ones, .092 * ones, .010)], wrap=True).crease(45).paint(shade_cloth(b, mix(color, "10201C", .42), .1, 0))
    # the peak: a stiff visor that slopes down enough to be seen from the front
    a = np.radians(np.linspace(-62, 62, 13))
    dd = np.stack([np.sin(a), -np.cos(a), 0 * a], 1) @ R.T
    rr = np.interp(a % math.tau, np.append(t, math.tau), np.append(r, r[0]))
    out = .23 * s * np.cos(a * 1.42) ** .7
    rows = []
    for k, dz in ((0, .004), (.5, -.050), (.93, -.125), (1.0, -.142), (.96, -.152), (.5, -.072), (0, -.016)):
        rows.append(o + dd * (rr * 1.0 + out * k)[:, None] + up * ((dz + .006) * s * (.35 + .65 * np.cos(a * 1.2)) - .02 * s * k)[:, None])
    peak = grid(rows, mat="LL_Paint").crease(50).paint("20302D")
    if (peak.N[:, 0, 2] > 0).mean() < .5:
        peak.outward((0, 0, 1))
    parts = [body, top_, strip, peak]
    look.add(parts, weights="head")
    look.cover(lambda Q: (Q - o) @ up - .010 * s, parts=len(parts))
    if badge:
        q = o + d[0] * r[0] * 1.045 + up * .056 * s
        look.add(bell(q, d[0], up, .052 * s, flat=.55), weights="head")
    return parts


def bell(c, n, up, size, flat=1.0, sides=8, color="C9962E"):
    """A little brass bell (Kaki's, and the captains' pin). c: its middle; n: which way it faces; size: half its height."""
    n, up = unit(n), unit(up)
    x = np.cross(up, n)
    rows, e = [], kit.ring(sides)
    for h, r in ((.98, .16), (.82, .44), (.30, .60), (-.30, .74), (-.70, .98), (-.86, 1.04), (-.92, .84)):
        rows.append(np.asarray(c) + up * h * size * .92 + (x * e[:, :1] + n * e[:, 1:] * flat) * r * size)
    p = grid(rows, wrap=True, mat="LL_Metal", ends=True).crease(42).paint(lambda P, N: np.array([mix(color, "FFE2A0", .45 * v) for v in np.clip(N @ up, 0, 1)]))
    ball = ellipsoid_part(np.asarray(c) - up * size * .98, V3(.24, .24, .24) * size, 6, 4, "LL_Metal").paint("8C6420")
    loop = ellipsoid_part(np.asarray(c) + up * size * 1.02, V3(.17, .17, .17) * size, 6, 4, "LL_Metal").paint(color)
    return merge([p, ball, loop])


# ================================================================ clothes: tools

FRONT = V3(0, -1, 0)


def hull(b, z):
    """Half width, front depth and back depth of the body and both legs together at height z."""
    J, g = b.J, b.g
    w, f, bk, cy, n = b.trunk_loft.at(np.maximum(z, b.z["hip"]))
    zs = [b.z["ankle"], J["knee"][2] + (J["ankle"][2] - J["knee"][2]) * .3, J["knee"][2], b.z["crotch"], b.z["hip"]]
    x = table(z, zs, [J["ankle"][0], J["ankle"][0], J["knee"][0], J["hip"][0], J["hip"][0]])
    r = table(z, zs, [g["shin"], g["calf"], g["knee_r"], g["thigh"], g["thigh"]])
    low = np.asarray(z) < b.z["hip"]
    return np.where(low, x + r, w), np.where(low, r + .004, f - cy), np.where(low, r + .010, bk + cy)


def drape(b, z0, z1, ease=.012, straight=.7, flare=0.0, n=11, bottom=None, square=2.35):
    """Cross-sections for cloth hanging on the body between z0 and z1: it touches the widest parts and falls straight between them."""
    z = np.linspace(z0, z1, n)
    out = []
    for d in hull(b, z):
        s = d.copy()
        for i in range(n):  # the taut line over the bumps
            for j in range(i + 2, n):
                t = np.arange(i + 1, j)
                s[t] = np.maximum(s[t], d[i] + (d[j] - d[i]) * (t - i) / (j - i))
        out.append(d + (s - d) * straight + ease + flare * step(.55, 0, np.linspace(0, 1, n)))
    w, f, k = out
    if bottom:
        t = step(.5, 0, np.linspace(0, 1, n))
        w, f, k = [v + (e - v) * t for v, e in zip((w, f, k), bottom)]
    return [(z[i], w[i], f[i], k[i], 0.0, square) for i in range(n)]


def ripple(P, c, along, length, reach, amp, phase=0.0, warp=.35, seed=0):
    """A few soft folds near c, running across `along`."""
    q = P - np.asarray(c, float)
    u = q @ unit(along) + noise(P, length * 3.2, seed) * length * warp
    r = np.asarray(reach, float)
    return amp * np.sin(u * math.tau / length + phase) * np.exp(-((q / r) ** 2).sum(1))


def fan(P, c, plane, count, reach, amp, phase=0.0):
    """Folds that spread out from a pinch point, such as an armpit. plane: two directions."""
    q = P - np.asarray(c, float)
    a = np.arctan2(q @ unit(plane[1]), q @ unit(plane[0]))
    r = mag(q)
    return amp * np.sin(a * count + phase) * step(0, .35 * reach, r) * np.exp(-(r / reach) ** 2)


def on(f, x, z, lift=0.0, side=-1):
    """Points on the front (or back) of a garment at given x and z."""
    x, z, lift = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float), np.asarray(lift, float))
    o = np.stack([x, np.full(x.shape, .42 * side), z], -1).reshape(-1, 3)
    P = hit(f, o, (0, -side, 0), far=.8, n=50)
    return (P + unit(kit.gradient(f, P)) * lift.reshape(-1, 1)).reshape(*x.shape, 3)


def above(f, P, gap):
    """Push points out so that they stay at least `gap` clear of a surface."""
    P = np.asarray(P, float)
    s = P.reshape(-1, 3)
    for _ in range(2):
        s = s + unit(kit.gradient(f, s)) * np.maximum(gap - f(s), 0)[:, None]
    return s.reshape(P.shape)


def patch(f, xs, zs, thick=.003, color=None, side=-1, shape=None, mat="LL_Cloth"):
    """A piece sewn on: a pocket, badge or placket. xs, zs are its grid lines; shape(u, v) may move them (u, v in 0..1)."""
    X, Z = np.meshgrid(np.asarray(xs, float), np.asarray(zs, float))
    if shape:
        U, W = np.meshgrid(np.linspace(0, 1, len(xs)), np.linspace(0, 1, len(zs)))
        X, Z = shape(X, Z, U, W)
    r, c = X.shape
    big = lambda A: np.pad(A, 1, mode="edge")
    L = np.full((r + 2, c + 2), thick)
    L[0], L[-1], L[:, 0], L[:, -1] = -.0015, -.0015, -.0015, -.0015
    P = on(f, big(X), big(Z), L, side)
    p = grid(P, mat=mat).outward((0, side, 0)).crease(38)
    return p.paint(color) if color is not None else p


def band(f, c, axis, h, thick, n=26, start=None, far=.34, flat=False, color=None, mat="LL_Cloth", rows=((-.5, -.2), (-.5, .75), (-.36, 1), (.36, 1), (.5, .75), (.5, -.2))):
    """A belt, cuff or rib that follows a garment round. c: middle of the loop; axis: the way through it."""
    a = unit(axis)
    u = unit(np.cross(a, V3(0, 1, 0) if start is None else start))
    v = np.cross(a, u)
    t = np.arange(n) * math.tau / n
    d = np.cos(t)[:, None] * u + np.sin(t)[:, None] * v
    out = []
    for k, l in rows:
        o = np.asarray(c) + a * h * k
        P = hit(f, o + d * far, -d, far=far, n=60)
        out.append(P + d * thick * l)
    p = grid(out, wrap=True, mat=mat).crease(50)
    return p.paint(color) if color is not None else p


def shade_cloth(b, color, deep=.22, z_mix=0.12, seed=2, light=None):
    """Colour for cloth: a little lighter where it faces up, darker inside folds and low down."""
    base = np.array(rgb(color))
    dark, pale = np.array(mix(color, "2A2036", .34)), np.array(mix(color, light or "FFF6E4", .22))

    def f(P, N):
        up = N[:, 2] * .5 + .5
        k = step(.55, .05, up) * deep + z_mix * step(b.H * .75, 0, P[:, 2]) + .05 * noise(P, .22, seed)
        c = base + (dark - base) * np.clip(k, 0, 1)[:, None]
        return c + (pale - c) * (step(.62, 1, up) * .45)[:, None]
    return f


def arm_s(b, P):
    """How far along the left arm (metres from the shoulder) and how far from its axis."""
    q = P - b.J["shoulder"]
    s = q @ b.arm_dir
    return s, mag(q - s[:, None] * b.arm_dir)


def both(P):
    return P * (1, 1, 1), P * (-1, 1, 1)


# ================================================================ clothes: garments

class Look:
    """One person being dressed: finished parts, and what covers what. Dress from the inside out."""

    def __init__(self, b):
        self.b, self.parts, self.covers = b, [], []
        self.top = self.bottom = None      # fields of the outermost top and bottom
        self.sleeve = 0.0                  # metres of arm hidden, from the shoulder
        self.trouser = b.z["crotch"]       # height of the lowest hem over the legs
        self.how = None                    # how the outermost garment follows the bones: pockets and buttons do the same
        self.hole = None                   # neck opening of the innermost top
        self.skirted = False               # tops over a skirt move the way the skirt does
        self.bumps = []                    # points of lapels and collars, which straps have to pass over
        self.instep = None                 # field of the bare foot that shows in a low shoe

    def add(self, *parts, weights=None, skin=False):
        for p in parts:
            if isinstance(p, (list, tuple)):
                self.add(*p, weights=weights, skin=skin)
            elif p is not None:
                p.how, p.order = weights or self.how, -1 if skin else len(self.parts)
                self.parts.append(p)
        return self

    def cover(self, f, parts=1, skin=False, legs=True):
        """The last `parts` pieces added hide everything put on before them wherever f is positive (or only bare skin).
        legs: False leaves bare legs whole, under a skirt."""
        self.covers.append((0 if skin else self.parts[-parts].order, f, legs))

    def finish(self):
        """Cut away what other layers hide, along a clean line, so nothing is left underneath to show through."""
        for p in self.parts:
            mine = [f for order, f, legs in self.covers if p.order < order and (legs or p.how != "leg")]
            if not mine:
                continue
            g = lambda P: np.max([f(P) for f in mine], 0)          # positive where hidden
            d = g(p.V)
            if (d > 0).any() and (d < 0).any() and len(p.T) > 60 and not p.K:
                p.cut(g, move=False)
                p.keep(g(p.middle()) < 0)
                p.crumbs()
            elif (d > 0).any():
                p.keep(~(d > 0)[p.T].all(1))
        self.parts = [p for p in self.parts if len(p.T)]
        return self.parts


def neck_hole(b, r=.007, front=.0, back=.0, v=0.0, width=1.0):
    """A neckline: positive inside the opening. front/back lower it; v cuts a V that many metres deep."""
    g, z = b.g, b.z
    rn = g["neck_r"] + r
    c = V3(0, .010, z["neck"] + .012)

    def f(P):
        q = P - c
        # a tilted ring, lower in front than behind and rounded like a U
        t = np.clip(-q[:, 1] / (rn * 1.15), -1, 1)
        top = -.004 - (.012 + np.where(q[:, 1] < 0, front, back)) * (.5 + .5 * t)
        n = np.where(q[:, 1] < 0, 2.9, 2.1)
        e = ((np.abs(q[:, 0]) / width) ** n + (np.abs(q[:, 1]) / 1.08) ** n) ** (1 / n) - rn - max(front, 0) * .45 * step(0, 1, t)
        d = np.maximum(e, (top - .055) - q[:, 2])
        if v:
            w = np.maximum(np.abs(q[:, 0]) * .93 - (q[:, 2] + v + .012) * (rn * width / (v + .012)) * .93, q[:, 1])
            d = np.minimum(d, w)
        return -d
    return f


def top_field(b, z0, ease=.012, straight=.75, flare=0.0, sleeve=.42, s_ease=.012, s_flare=.010, fold=1.0, puff=0.0, square=2.35, bottom=None, arms=True, under=(), gap=.0045):
    """Shirt-like cloth: body, shoulders and sleeves in one smooth piece. sleeve: length as a share of the arm.
    under: fields of what is worn beneath, which this cloth must clear by `gap`."""
    J, g, z = b.J, b.g, b.z
    s_ease, s_flare = s_ease * (b.H / 1.6) ** .7, s_flare * (b.H / 1.6) ** .9
    rows = drape(b, z0 - .02, z["shoulder"] - .030, ease, straight, flare, 11, bottom, square)
    w, f, k, cy, n = b.trunk_loft.at(z["neck"] + .012)
    rows.append((z["shoulder"] + .004, g["chest_w"] * .90 + ease * .7, g["chest_f"] * .60 + ease * .6, g["chest_b"] * .84 + ease * .8, .008, 2.3))
    rows.append((z["neck"] + .024, w * .92 + ease * .3, f + ease * .5, k + ease * .8, cy, 2.1))
    loft = Loft(rows)
    L = b.arm_l["upper"] + b.arm_l["fore"]
    end = L * sleeve
    r = lambda s: np.interp(s, [0, b.arm_l["upper"], L], [g["arm"] * 1.03, g["elbow"] * 1.04, g["wrist"] * 1.04]) + s_ease
    S = J["shoulder"]
    pts = [S + b.arm_dir * s for s in np.linspace(0, max(end + .03, .05), 5 if sleeve > .5 else 3)]
    rad = [float(r(s)) + s_flare * step(.2, 1, s / max(end, .01)) + puff * bump(s / max(end, .01), .52, .34) for s in np.linspace(0, max(end + .03, .05), len(pts))]
    top = S + V3(-.014, 0, .003)
    pit = V3(g["chest_w"] + ease * .3, .004, z["shoulder"] - g["arm"] * 2.0)
    H = b.H

    def tubes(Q):
        d = capsule(Q, pts[0], pts[1], rad[0], rad[1])
        for i in range(1, len(pts) - 1):
            d = smin(d, capsule(Q, pts[i], pts[i + 1], rad[i], rad[i + 1]), .02)
        return d

    def one(Q):
        d = capsule(Q, V3(.020, .016, z["neck"] - .010), top, .040 * g["arm"] / .042 + ease * .55, g["arm"] * 1.03 + ease * .8)
        if arms:
            d = smin(d, tubes(Q), .02)
        if fold:
            d = d - fan(Q, pit, (V3(-1, 0, .15), V3(0, 0, -1)), 7, .085 * H / 1.6, .0022 * fold * H / 1.6, .6)
            if arms and sleeve > .55:
                e = J["elbow"]
                d = d - ripple(Q, e, b.arm_dir, .034, (.05, .06, .06), .0026 * fold, .4, .3, 5) - ripple(Q, S + b.arm_dir * (end - .035), b.arm_dir, .026, (.05, .05, .045), .0020 * fold, 0, .25, 8)
        return d

    def f(P):
        A, B = both(P)
        t = np.maximum((A - S) @ b.arm_dir, (B - S) @ b.arm_dir)      # sleeves melt into the shoulder but part from the ribs
        d = smin(loft(P, .03), smin(one(A), one(B), .02), .010 + .040 * step(min(.72 * end, .13), .015, t))
        if fold:
            zz = b.z["spine_01"] - .01
            for s in (-1, 1):
                d = d - ripple(P, (s * g["waist_w"], -.02, zz), (s * .35, .1, 1), .052 * H / 1.6, (.07, .11, .085), .0030 * fold * H / 1.6, s * .8, .4, 11 + s)
            d = d - ripple(P, (.02, -.10, z0 + .06), (.9, 0, .45), .080 * H / 1.6, (.13, .12, .075), .0024 * fold * H / 1.6, .3, .5, 17)
        for u in under:
            d = smin(d, u(P) - gap, .010)
        return d
    def cuff(Q):
        """The sleeve near its end, with its folds and whatever it has to clear: what a cuff wraps round."""
        d = tubes(Q)
        if fold and sleeve > .55:
            d = d - ripple(Q, S + b.arm_dir * (end - .035), b.arm_dir, .026, (.05, .05, .045), .0020 * fold, 0, .25, 8)
        for u in under:
            if hasattr(u, "cuff"):
                d = smin(d, u.cuff(Q) - gap, .010)
        return d
    f.sleeve_end, f.z0, f.r, f.tubes, f.loft, f.cuff = end, z0, r, tubes, loft, cuff
    return f


def shell(b, f, lo, hi, tris, cell=None, detail=None, even=.0008):
    return sculpt(f, lo, hi, cell or .0036 * b.H, tris, detail, even)


def joint_detail(b, base=.45):
    """Keep more triangles where cloth has to bend."""
    J = b.J

    def f(P):
        A = P * (1, 1, 1)
        A[:, 0] = np.abs(A[:, 0])
        k = np.full(len(P), base)
        for j, r in (("elbow", .06), ("shoulder", .09), ("knee", .08), ("hip", .10)):
            k = np.maximum(k, base + (.95 - base) * np.exp(-(mag(A - J[j]) / (r * b.H / 1.6)) ** 2))
        return k
    return f


def top(look, color, z0=None, neck=None, sleeve=.42, hem=.0055, tris=1300, tuck=False, tint=None, stripes=None, open_front=None, arm_cut=None, how="top", **k):
    """A T-shirt, blouse, shirt, coat or vest body. Returns its field; collars and pockets are added afterwards.
    open_front: a field that is negative where the front is cut away. arm_cut: for sleeveless things, see armhole.
    how: `tunic` for anything reaching the thighs."""
    b = look.b
    z0 = b.z["hip"] - .02 * b.H if z0 is None else z0
    f = top_field(b, z0, sleeve=sleeve, under=[u for u in (look.top, look.bottom) if u], **k)
    x = b.J["shoulder"][0] + b.arm_dir[0] * (f.sleeve_end + .03) + .09
    p = shell(b, f, (-x, -.30, z0 - .035), (x, .30, b.z["neck"] + .10), tris, detail=joint_detail(b))
    hole = neck or neck_hole(b)
    hemline = lambda P: z0 + .010 * np.cos(np.clip(P[:, 0] / .2, -1, 1) * math.pi) * (0 if tuck else 1)
    p.keep(~p.cut(lambda P: P[:, 2] - hemline(P)))
    p.keep(p.cut(hole) | (p.middle()[:, 2] < b.z["shoulder"] - .24 * b.H))

    def cuff(P):
        """Negative beyond the end of either sleeve, but never on the trunk."""
        body, out = f.loft(P), None
        for Q in both(P):
            d = np.maximum(f.sleeve_end - arm_s(b, Q)[0], f.tubes(Q) - body)
            out = d if out is None else np.minimum(out, d)
        return out
    if sleeve > 0:
        p.keep(~p.cut(cuff))
    p.shade()
    p.paint(shade_cloth(b, color) if tint is None else tint)
    if stripes:
        arm_side = lambda P: np.minimum(*[f.tubes(Q) for Q in both(P)]) - f.loft(P)
        for h, w, c in stripes:
            p.stripe(lambda P: P[:, 2] - h, w / 2)
            p.cut(arm_side)
            p.paint(shade_cloth(b, c), p.side(lambda P: np.maximum(np.abs(P[:, 2] - h) - w / 2, -arm_side(P))))
    if open_front:
        p.cut(lambda P: P[:, 0] + 1e-4)          # points down the middle, so that a narrow gap is never missed
        p.keep(~p.cut(open_front))
    if arm_cut:
        arm_cut = armhole(b, look.top or f, arm_cut)
        p.keep(~p.cut(arm_cut))
        p.largest()
    p.hem(hem, .018)
    look.how, look.hole = "tunic" if look.skirted and how == "top" and not tuck else how, look.hole or hole
    look.add(p, weights=look.how)
    end = f.sleeve_end

    def cover(P):
        c = np.minimum(np.minimum(P[:, 2] - hemline(P) - .016, -f(P) - .002), np.minimum(-hole(P) - .022, sleeve_cover(b, P, end)))
        c = np.minimum(c, open_front(P) - .025) if open_front else c
        return np.minimum(c, arm_cut(P) - .011) if arm_cut else c
    look.cover(cover)
    look.top, look.sleeve = f, max(look.sleeve, end)
    return f, p


def sleeve_cover(b, P, end):
    """Positive where a sleeve ending at `end` safely hides the arm (and on the whole trunk)."""
    out = np.full(len(P), 1.0)
    for Q in both(P):
        s, r = arm_s(b, Q)
        m = (r < .11) & (s > 0)
        out[m] = np.minimum(out[m], end - .026 - s[m])
    return out


def cuffs(look, f, color, h=.018, thick=.003, n=18):
    """A band round the end of each sleeve."""
    b = look.b
    c = b.J["shoulder"] + b.arm_dir * (f.sleeve_end - h * .55)
    p = band(f.cuff, c, b.arm_dir, h, thick, n, start=V3(0, 1, 0), far=.11).paint(shade_cloth(b, color))
    look.add(p, p.mirror())


def neckline(b, f, hole, t):
    """Where the edge of a neck opening meets the cloth, for angles t (0 = front, positive to the person's left).
    Returns the points, the cloth's normals there, and the way outwards along the cloth."""
    c = V3(0, .010, b.z["neck"] + .02)
    d = np.stack([np.sin(t), -np.cos(t), 0 * t], 1)
    lo, hi = np.zeros(len(t)), np.full(len(t), .16)
    at = lambda r: hit(f, c + d * r[:, None] + V3(0, 0, .14), (0, 0, -1), far=.4, n=50)
    for _ in range(16):
        m = (lo + hi) / 2
        inside = hole(at(m)) > 0
        lo, hi = np.where(inside, m, lo), np.where(inside, hi, m)
    ring_ = abs(t[-1] - t[0]) > 5.9 and len(t) > 25 and abs((t[-1] - t[0]) + (t[1] - t[0]) - math.tau) < 1e-6
    around_ = (lambda v: (np.roll(v, 1, 0) + 2 * v + np.roll(v, -1, 0)) / 4) if ring_ else (lambda v: np.concatenate([v[:1], (v[:-2] + 2 * v[1:-1] + v[2:]) / 4, v[-1:]]))
    for _ in range(3):
        hi = around_(hi)
    P = at(hi)
    for _ in range(3):
        P = around_(P)
    P = settle(f, P, 3, .01)
    n = unit(kit.gradient(f, P))
    return P, n, unit(d - n * np.einsum("ij,ij->i", d, n)[:, None])


def rib(look, f, hole, color, w=.014, thick=.0022, n=26):
    """A knitted band round the neck opening of a T-shirt."""
    edge, _, away = neckline(look.b, f, hole, np.arange(n) * math.tau / n)
    rows = []
    for k, l in ((-.42, -.002), (-.30, thick * .9), (.05, thick * 1.35), (.72, thick * 1.1), (1.0, -.0012)):
        P = settle(f, edge + away * w * k, 3)
        rows.append(P + unit(kit.gradient(f, P)) * l)
    look.add(grid(rows, wrap=True).outward((0, 0, 1)).paint(shade_cloth(look.b, color)))


def trousers(look, color, hem=None, ease=.012, leg=None, z1=None, tris=1150, tint=None, cuff=None, fold=1.0, belt=None, thick=.0055):
    """Trousers or shorts. hem: height of the leg ends; leg: extra room at the hem."""
    b = look.b
    J, g, z, H = b.J, b.g, b.z, b.H
    hem = z["ankle"] * .62 if hem is None else hem
    z1 = z1 or z["spine_01"] - .02 * H
    long = hem < z["knee"]
    leg = (.022 if long else .016) if leg is None else leg
    low, rows = z["crotch"] - .004, []
    for zz, w, f_, k_, _, _ in drape(b, low, z1 + .03, ease, .55, 0, 9):          # the seat narrows into the legs, so no ridge shows where they meet
        t = step(z["crotch"] + .085 * H / 1.6, low, zz)
        rows.append((zz, w - .008 * t, f_ - .013 * t, k_ - .016 * t, 0, 2.3))
    loft = Loft(rows)
    A = J["hip"] + V3(-.002, 0, -.01)
    K = J["knee"]
    E = J["ankle"] + V3(0, -.004, 0)
    end = A + (K - A) * ((A[2] - hem) / (A[2] - K[2])) if not long else K + (E - K) * ((K[2] - hem) / (K[2] - E[2]))
    kr = g["knee_r"] + ease * 1.1 + (.0065 * H / 1.65 if long else 0)
    sole = b.foot * 1.10
    heel = V3(J["ankle"][0] - .011 * sole, J["ankle"][1] + .09 * sole, .17 * sole)
    er = (g["shin"] if long else g["thigh"] + (g["knee_r"] - g["thigh"]) * (A[2] - hem) / (A[2] - K[2])) + leg

    def one(Q):
        if long:
            m = K + (end - K) * .32 + V3(0, .008, 0)
            d = smin(capsule(Q, A, K, g["thigh"] + ease, kr), capsule(Q, K, m, kr, g["calf"] + ease * .9 + leg * .15), .03)
            d = smin(d, capsule(Q, m, end - V3(0, 0, .03), g["calf"] + ease * .9 + leg * .15, er), .03)
            d = smin(d, ellipsoid(Q, heel, (sole * .15, sole * .17 + .010, sole * .24)), .025)          # the cloth falls over the heel of the shoe
        else:
            d = capsule(Q, A, end - V3(0, 0, .03), g["thigh"] + ease, er)
        if fold:
            q = .0030 * fold * H / 1.6
            d = d - fan(Q, V3(.012, -.05, z["crotch"] + .02), (V3(1, 0, .2), V3(0, 0, 1)), 5, .070 * H / 1.6, q * .55, .3)
            if long:
                d = d - ripple(Q, end + V3(0, -.02, .045), (0, .35, 1), .034 * H / 1.6, (.06, .07, .050), q * .95, .5, .35, 3) - ripple(Q, K + V3(0, .04, .0), (0, .2, 1), .040 * H / 1.6, (.06, .05, .05), q * .8, .2, .3, 4)
        return smax(d, .0026 - Q[:, 0], .008)            # two legs, not a tube

    under = look.top

    def bare(P):
        """The trousers alone, without the room they leave for a shirt."""
        L, R = both(P)
        return smin(loft(P, .02), np.minimum(one(L), one(R)), .012 + .050 * step(z["crotch"] - .03, z["crotch"] + .035, P[:, 2]))

    def f(P):
        d = bare(P)
        return smin(d, under(P) - .0045, .010) if under else d
    x = float(max(rows[i][1] for i in range(len(rows)))) + .05
    p = shell(b, f, (-x, -.24, hem - .05), (x, .24, z1 + .045), tris, detail=joint_detail(b))
    p.keep(~p.cut(lambda P: P[:, 2] - hem - .006 * step(-.03, .05, P[:, 1])))
    p.keep(p.cut(lambda P: P[:, 2] - z1))
    p.shade().paint(shade_cloth(b, color) if tint is None else tint)
    p.hem(thick, .02)
    look.add(p, weights="cloth")
    look.cover(lambda P: np.minimum(np.minimum(P[:, 2] - hem - .030, z1 - .02 - P[:, 2]), np.where(np.abs(P[:, 0]) < x, -np.minimum(bare(P), np.where(np.abs(P[:, 0]) < loft.at(P[:, 2])[0] + .012, f(P), 1)) - .002, -1)))
    if cuff:
        c = end + V3(0, 0, .012 + cuff[1] / 2)
        q = band(one, c, (0, 0, 1), cuff[1], .0045, 18, start=V3(0, 1, 0), far=.13).paint(shade_cloth(b, cuff[0]))
        look.add(q, q.mirror(), weights="cloth")
    if belt:
        look.add(*belt_parts(b, f, z1 - .018 * H / 1.6, belt), weights="cloth")
    look.bottom, look.trouser = f, hem
    return f


def belt_parts(b, f, z, color, h=.030, buckle=True):
    h *= b.H / 1.65
    p = band(f, V3(0, 0, z), (0, 0, 1), h, .0050, 34).paint(shade_cloth(b, color, .1, 0))
    out = [p]
    if buckle:
        out.append(patch(f, np.linspace(-.021, .021, 3) * b.H / 1.65, z + np.linspace(-.016, .016, 3) * b.H / 1.65, .0095, "C9A24B", mat="LL_Metal"))
    return out


def skirt(look, color, hem, z1=None, ease=.012, flare=.05, pleats=0, depth=.010, tris=1200, tint=None, thick=.0055, square=2.15, folds=1.0, n_folds=9):
    """A skirt from the waist to `hem`. pleats: how many knife pleats go round it."""
    b = look.b
    z1 = z1 or b.z["spine_01"] - .02 * b.H
    w, f_, k_ = [float(v[0]) for v in hull(b, np.array([b.z["hip"]]))]
    rows = drape(b, hem - .03, z1 + .02, ease, .95, 0, 12, None, square)
    out = []
    for i, (z, ww, ff, kk, cy, sq) in enumerate(rows):
        t = step(b.z["hip"] + .03, hem, z)
        ww, ff, kk = (max(ww, w + ease) if z < b.z["hip"] else ww), (max(ff, f_ + ease) if z < b.z["hip"] else ff), (max(kk, k_ * .97 + ease) if z < b.z["hip"] else kk)
        out.append((z, ww + flare * t, ff + flare * t, kk + flare * t * .9, cy, sq))
    loft = Loft(out)
    under = look.top

    def f(P):
        d = loft(P, .01)
        a = np.arctan2(P[:, 0], -P[:, 1])
        t = step(z1 - .02, hem, P[:, 2])
        if pleats:
            s = (a * pleats / math.tau) % 1.0
            d = d - depth * (step(0, .80, s) * step(1, .90, s) - .5) * (.12 + .88 * t)
        elif folds:
            d = d - folds * depth * np.sin(a * n_folds + .8 * np.sin(a * 2 + 1)) * t ** 1.5
        return smin(d, under(P) - .0045, .010) if under else d
    x = max(r[1] for r in out) + .04
    p = shell(b, f, (-x, -x, hem - .04), (x, x, z1 + .03), tris, even=.0010)
    p.keep(~p.cut(lambda P: P[:, 2] - hem))
    p.keep(p.cut(lambda P: P[:, 2] - z1))
    p.shade().paint(shade_cloth(b, color) if tint is None else tint)
    p.hem(thick, .016 if pleats or folds else .03)
    look.add(p, weights="skirt")
    short = hem > .24                    # above the ankles there are plain shorts underneath, whatever the pose or camera
    look.cover(lambda P: np.minimum(np.minimum(P[:, 2] - hem - .045, z1 - .02 - P[:, 2]), np.where(np.abs(P[:, 0]) < loft.at(P[:, 2])[0] + .012, -f(P) - .004, -1)), legs=not short)
    look.bottom, look.trouser, look.skirted = f, hem, True
    if short:
        h = b.J["knee"][2] + .090 * b.H
        g = lambda P: np.minimum(b.trunk(P), np.minimum(b.leg(P), b.leg(P * (-1, 1, 1)))) - .0065
        q = sculpt(g, V3(-.24, -.20, h - .04), V3(.24, .20, z1 - .010), .0065 * (b.H / 1.6) ** .5, 340, joint_detail(b), .0008)
        q.keep(~q.cut(lambda P: P[:, 2] - h))
        q.paint(shade_cloth(b, mix(color, "2A2036", .30), .2, 0)).hem(.004, .012, rings=2, where=lambda Q: Q[:, 2] < h + .02)
        look.add(q, weights="skirt")
        look.trouser = h
    f.hem = hem
    return f


def collar(look, f, hole, color="white", tall=.026, leaf=.040, tip=.062, gap=14, n=27):
    """A turned-down shirt collar: it stands up round the neck, folds over, and lies on the shirt with two points in front.
    leaf: its depth behind; tip: at the points; gap: degrees left open in front."""
    b = look.b
    k = (b.H / 1.65) ** .6
    u = np.linspace(-1, 1, n)
    t = math.pi + u * math.radians(180 - gap)
    edge, nrm, away = neckline(b, f, hole, t)
    d = np.stack([np.sin(t), -np.cos(t), 0 * t], 1)
    end = step(.72, 1, np.abs(u))                      # 1 at the two points
    long = (leaf + (tip - leaf) * end) * k
    high = tall * k * (1 - .42 * end)
    along = unit(np.gradient(edge, axis=0)) * (np.sign(u) * end ** 2 * -.020 * k)[:, None]
    up = lambda h, o: edge + kit.UP * h[:, None] + d * o
    fold = up(high, .0045)
    low = settle(f, edge + away * long[:, None] - along * -1.0, 4, .02)
    ln = unit(kit.gradient(f, low))
    mid = above(f, fold * .42 + (low + ln * .0085) * .58 + unit(ln + nrm) * .006 * k, .0085)          # high enough for a lanyard to pass underneath
    rows = [edge - nrm * .008 - away * .002, up(high * .70, -.0035), up(high, -.0015), up(high + .0015, .0020), fold + V3(0, 0, -.0005), mid, low + ln * .0084, low + ln * .0055 - away * .0015, low - away * .010 * k + ln * .0030]
    p = grid(rows).crease(48)
    out_ = p.middle() - V3(0, .012, b.z["neck"])
    if np.einsum("ij,ij->", p.N[:, 0], out_) < 0:
        p.T, p.C, p.N = p.T[:, ::-1].copy(), p.C[:, ::-1].copy(), -p.N[:, ::-1]
    look.add(p.paint(shade_cloth(b, color, .15, 0)))
    return p


def buttons(look, f, zs, color="F2EBDD", x=0.0, r=.0052, lift=.004):
    b = look.b
    r = r * (b.H / 1.65) ** .5
    P = on(f, np.full(len(zs), x), zs, lift)
    look.add([disc(p, (0, -1, .08), r, .0022, 8).paint(color) for p in P])


def placket(look, f, z0, z1, color, w=.030, thick=.0022, x=0.0, n=9):
    look.add(patch(f, x + np.array((-.5, 0, .5)) * w, np.linspace(z0, z1, n), thick).paint(shade_cloth(look.b, color, .12, 0)))


def pocket(look, f, x, z, w, h, color, thick=.0035, flap=False, point=.0, side=-1):
    def shape(X, Z, U, W):
        return X, Z - point * (1 - np.abs(U * 2 - 1)) * (1 - W)
    b = look.b
    look.add(patch(f, x + np.linspace(-w / 2, w / 2, 4), z + np.linspace(-h, 0, 4), thick, shape=shape, side=side).paint(shade_cloth(b, color, .15, 0)))
    if flap:
        look.add(patch(f, x + np.linspace(-w * .54, w * .54, 4), z + np.linspace(-h * .32, .006, 3), thick + .0035, side=side).paint(shade_cloth(b, mix(color, "2A2036", .08), .15, 0)))


# ================================================================ skin that shows, socks and shoes

def arms(look, tris=470):
    """Forearms and mitten hands. Everything above the sleeve is left out."""
    b = look.b
    J, L, d = b.J, b.arm_l["hand"], b.arm_dir
    y, n = V3(0, 1, 0), unit(np.cross(d, V3(0, 1, 0)))      # y: away from the thumb; n: out of the back of the hand
    n = n if n[0] > 0 else -n
    R = np.stack([y, n, d], 1)
    W = J["wrist"]
    bend = rot("y", 9)

    def hand(P):
        h = block(P, W + d * L * .33 - n * L * .01, (L * .225, L * .118, L * .29), L * .115, R)
        F = bend @ R if (bend @ d)[0] < d[0] else bend.T @ R
        fd = F[:, 2]
        h = smin(h, block(P, W + d * L * .52 + fd * L * .23 - n * L * .015, (L * .212, L * .092, L * .27), L * .090, F), L * .10)
        a = W + d * L * .14 - y * L * .11 - n * L * .02
        m = W + d * L * .36 - y * L * .30 - n * L * .07
        t = W + d * L * .58 - y * L * .345 - n * L * .10
        return smin(h, smin(capsule(P, a, m, L * .105, L * .088), capsule(P, m, t, L * .088, L * .074), .01), L * .085)

    f = lambda P: smin(b.arm(P), hand(P), L * .16)
    s0 = max(look.sleeve - .035, .0)
    A, B = J["shoulder"] + d * s0, J["tips"] + d * L * .12
    pad = L * .58
    p = sculpt(f, np.minimum(A, B) - pad, np.maximum(A, B) + pad, .0042 * (b.H / 1.6) ** .5, tris + int(700 * max(0, .30 - look.sleeve)), lambda P: np.clip(.35 + .5 * step(-.02, .03, (P - W) @ d) + .4 * np.exp(-(((P - J["elbow"]) @ d) / .05) ** 2), 0, 1), .0010, "LL_Skin")
    p.keep(~p.cut(lambda P: arm_s(b, P)[0] - s0))

    def tone(P, N):
        c = b.skin_color(P)
        warm = np.array(mix(b.skin, "D8604A", .40))
        s = (P - W) @ d
        k = step(L * .55, L * 1.02, s) * .32 + np.exp(-(((P - J["elbow"]) @ d) / .03) ** 2) * step(0, .8, -(N @ n) * 0 + N[:, 1]) * .18
        return c + (warm - c) * k[:, None]
    p.paint(tone)
    look.add(p, p.mirror(), skin=True, weights="arm")


def legs(look, down, tris=300):
    """Bare leg between the hem and the sock or shoe (`down` is the height where it goes out of sight)."""
    b = look.b
    J = b.J
    up = look.trouser + .040
    if up - down < .015:
        return
    f = (lambda P: b.leg(P)) if look.instep is None else (lambda P: smin(b.leg(P), look.instep(P), .014))
    p = sculpt(f, (J["ankle"][0] - .16, -.17 if look.instep is None else -.25, down - .05), (J["hip"][0] + .13, .17, up + .03), .0048, tris + (0 if look.instep is None else 90), joint_detail(b, .5), .0008, "LL_Skin")
    p.keep(~p.cut(lambda P: P[:, 2] - down))
    p.keep(p.cut(lambda P: P[:, 2] - up))
    warm = np.array(mix(b.skin, "D8604A", .38))

    def tone(P, N):
        c = b.skin_color(P)
        k = np.exp(-((P[:, 2] - J["knee"][2]) / .035) ** 2) * step(.2, .9, -N[:, 1]) * .35
        return c + (warm - c) * k[:, None]
    p.paint(tone)
    look.add(p, p.mirror(), skin=True, weights="leg")


def socks(look, color, height, down=None, stripe=None, tris=120):
    b = look.b
    J = b.J
    down = b.z["ankle"] * .55 if down is None else down
    f = lambda P: b.leg(P, .0035)
    p = sculpt(f, (J["ankle"][0] - .11, -.12, down - .03), (J["ankle"][0] + .11, .13, height + .03), .0048, tris, None, .0008)
    p.keep(~p.cut(lambda P: P[:, 2] - down))
    p.keep(p.cut(lambda P: P[:, 2] - height))
    p.paint(shade_cloth(b, color, .15, 0))
    if stripe:
        p.paint(shade_cloth(b, stripe, .1, 0), p.stripe(lambda P: P[:, 2] - height + .016, .005))
    p.hem(.004, .012, rings=2, where=lambda Q: Q[:, 2] > height - .01)
    look.add(p, p.mirror(), weights="leg")
    return height


SHOES = dict(sneaker=dict(high=.40, sole=.105, toe=1.0, lace=True), school=dict(high=.38, sole=.095, toe=1.0, lace=True), leather=dict(high=.34, sole=.075, toe=.92, lace=False), boot=dict(high=.62, sole=.120, toe=1.08, lace=True), flat=dict(high=.22, sole=.060, toe=.95, lace=False))


def shoes(look, kind="sneaker", color="white", sole="F4F1EA", accent=None, tris=240):
    """A pair of shoes with a separate sole, tongue, laces and a padded opening. Returns the height of the opening."""
    b, S = look.b, SHOES[kind]
    L = b.foot * (1.10 if kind != "flat" else 1.04)
    A = b.J["ankle"]
    o, R = V3(A[0], A[1], 0), rot("z", 7)
    ts = S["sole"] * L
    hi = S["high"] * L

    def loc(P):
        return (P - o) @ R

    def foot(q, grow=0.0):
        q = q * (1, 1, 0)
        return np.minimum(capsule(q, V3(.010 * L, -.47 * L, 0), V3(0, -.10 * L, 0), .185 * L * S["toe"] + grow, wide + grow), capsule(q, V3(0, -.10 * L, 0), V3(-.004 * L, .12 * L, 0), wide + grow, wide * .95 + grow))

    # the opening fits the ankle, so small children get rounder shoes
    ankle = max(.128 * L, b.g["shin"] + (.0075 if kind != "flat" else .003))
    wide = max(.150 * L, ankle * 1.10)

    def f(P):
        q = loc(P)
        d = ellipsoid(q, (.010 * L, -.42 * L, .10 * L), (.180 * L * S["toe"], .235 * L, .140 * L))
        d = smin(d, ellipsoid(q, (.004 * L, -.17 * L, .13 * L), (wide, .28 * L, .180 * L)), .10 * L)
        d = smin(d, ellipsoid(q, (0, .09 * L, .16 * L), (wide * .92, max(.17 * L, ankle * 1.25), .22 * L)), .10 * L)
        d = smin(d, capsule(q, V3(0, .030 * L, .20 * L), V3(0, .020 * L, hi + .12 * L), ankle * 1.02, ankle), .09 * L)
        return smax(d, foot(q, -.0035), .02 * L)
    p = sculpt(f, o + V3(-.32 * L, -.76 * L, ts * .3), o + V3(.32 * L, .40 * L, hi + .08 * L), .0044 * (b.foot / .245) ** .7, tris, None, .0007, "LL_Cloth" if kind in ("sneaker", "school") else "LL_Gloss")
    if kind == "flat":                     # closed over the toes, and the foot itself fills the opening
        look.instep = lambda P: f(P) + .0040
    toe = lambda y: .30 * L * step(-.23, -.33, y) if kind == "flat" else 0.0
    p.keep(p.cut(lambda P: loc(P)[:, 2] - hi - .10 * L * step(-.02, .16, loc(P)[:, 1] / L) + .05 * L * step(0, -.10, loc(P)[:, 1] / L) - toe(loc(P)[:, 1] / L)))
    p.keep(p.middle()[:, 2] > ts * .55)
    heel, strip = lambda P: .10 * L - loc(P)[:, 1], lambda P: loc(P)[:, 1] + .20 * L
    if accent:
        p.cut(heel)
        if kind == "sneaker":
            p.stripe(strip, .026 * L)
    p.shade().paint(shade_cloth(b, color, .18, 0))
    if accent:
        p.paint(shade_cloth(b, accent, .15, 0), p.side(heel))
        if kind == "sneaker":
            p.paint(shade_cloth(b, accent, .15, 0), p.side(lambda P: np.abs(strip(P)) - .026 * L))
    p.hem(.006, .016, rings=2, where=lambda Q: Q[:, 2] > hi - .09 * L)
    parts = [p]
    # the sole: the outline of the foot, with rounded edges
    t = np.arange(20) * math.tau / 20
    d = np.stack([np.sin(t), -np.cos(t), 0 * t], 1)
    rim = hit(foot, V3(0, -.17 * L, 0) + d * L, -d, far=1.2 * L)
    rows = [rim + d * g + V3(0, 0, z * ts) for g, z in ((-.007, 0), (.002, .22), (.0045, .80), (.001, 1.0), (-.014, 1.02))]
    s = grid([r @ R.T + o for r in rows], wrap=True, mat="LL_Gloss", ends=True).crease(52).paint(shade_cloth(b, sole, .10, 0))
    s.keep(s.middle()[:, 2] < ts * 1.015)
    parts.append(s)
    if S["lace"]:
        for i in range(3):
            y = (-.36 + .085 * i) * L
            xs = np.linspace(-.060, .060, 4) * L
            P0 = np.stack([xs, np.full(4, y), np.full(4, .5 * L)], 1) @ R.T + o
            H = hit(f, P0, (0, 0, -1), far=.6 * L, n=50) + V3(0, 0, .0016)
            if loc(H)[:, 2].max() > hi - .075 * L:      # nothing to lace here: that is the opening
                break
            parts.append(tube(H, .0036 * (b.foot / .245), 4, "LL_Cloth", ends=False).paint(accent if accent and kind == "sneaker" else mix(color, "FFFFFF" if sum(rgb(color)) < 1 else "8A8478", .35)))
    look.add([q for s in parts for q in (s, s.mirror())], weights="foot")
    return hi - .02 * L


# ================================================================ clothes: ready to wear

def tee(look, color, trim=None, sleeve=.34, emblem=None, **k):
    """A round-necked T-shirt with a knitted collar band."""
    b = look.b
    hole = neck_hole(b, .010, .012)
    f, p = top(look, color, neck=hole, sleeve=sleeve, **{"s_flare": .012, "straight": .85, "tris": 1100, **k})
    rib(look, f, hole, trim or mix(color, "2A2036", .16))
    if trim:
        cuffs(look, f, trim, .013, .0016)
    if emblem:
        emblem_on(look, f, emblem)
    return f


def pipe_on(look, f, points, color, r=.0021, lift=.0012, n=None, closed=False):
    """Piping: a thin round cord laid along a garment."""
    P = np.asarray(points, float)
    if n:
        P = curve(P, n)
    if lift:
        P = settle(f, P, 4, .02)
        P = P + unit(kit.gradient(f, P)) * lift
    if closed:
        P = np.vstack([P, P[:1]])
    look.add(tube(P, r * (look.b.H / 1.65) ** .5, 5, ends=not closed).paint(color))


def shirt(look, color, sleeve=.40, collar_color=None, tuck=False, pockets=1, piping=None, button="F2EBDD", long=.0, rolled=None, epaulettes=None, ease=.014, open_neck=True, tie=None, flap=True, polo=False, tint=None, collared=True, yoke=True, **k):
    """A collared shirt with a placket and buttons. sleeve: share of the arm covered; rolled: colour of a turned-up cuff; long: extra length below the hips.
    collared, yoke: leave these out when a scarf hides them."""
    b = look.b
    s = b.H / 1.65
    hole = neck_hole(b, .010, .010 if open_neck and not tie else .0)
    z0 = b.z["spine_01"] - .055 * b.H if tuck else b.z["hip"] - (.012 + long) * b.H
    f, p = top(look, color, z0=z0, neck=hole, sleeve=sleeve, tuck=tuck, ease=ease, s_flare=.010 if sleeve < .6 else .004, straight=.85, tint=tint, **k)
    zc = neckline(b, f, hole, np.linspace(-.10, .10, 3))[0][1, 2] - .002          # the bottom of the neck opening
    low = (b.z["spine_02"] + .02 * s) if polo else (b.z["spine_01"] + .012 if tuck else z0 + .012)
    placket(look, f, low, zc, collar_color if polo and collar_color else mix(color, "FFFFFF", .06), .030 * s, .0034, n=9)
    count = 2 if polo else 5
    if not tie:                       # a tie hides them
        buttons(look, f, np.linspace(zc - .026 * s, low + (.018 if polo else .05) * s, count), button, lift=.0045)
    if collared:
        collar(look, f, hole, collar_color or mix(color, "FFFFFF", .05), gap=7 if tie else 13, tip=.062 if not polo else .054, leaf=.040 if not polo else .036)
    cz = b.z["spine_02"] + .30 * (b.z["shoulder"] - b.z["spine_02"])
    w, h, x = .078 * s, .086 * s, .072 * s
    for i in range(pockets):
        pocket(look, f, x * (1 if i == 0 else -1), cz, w, h, mix(color, "2A2036", .05), .0030, flap=flap, point=.010 * s)
    if piping:
        c = rgb(piping)
        for i in range(pockets):
            sx = 1 if i == 0 else -1
            pipe_on(look, f, on(f, sx * x + np.linspace(-w * .50, w * .50, 5), cz - h * .30, .0068), c, lift=.0)
        pipe_on(look, f, on(f, np.full(7, .0168 * s), np.linspace(low, zc - .01, 7), .0020), c, .0017, lift=0)
        # a yoke line across the chest, from shoulder to shoulder
        zz = b.z["shoulder"] - .040 * s
        xs = np.linspace(.024 * s, b.g["chest_w"] * .98, 7)
        for sx in (-1, 1) if yoke else ():
            pipe_on(look, f, on(f, sx * xs, zz + .012 * s * (xs / xs[-1]) ** 2), c, .0020)
    if rolled:
        e = b.J["shoulder"] + b.arm_dir * (f.sleeve_end - .010 * s)
        q = band(f.cuff, e, b.arm_dir, .030 * s, .0055, 18, start=V3(0, 1, 0), far=.12).paint(shade_cloth(b, rolled))
        look.add(q, q.mirror())
    elif sleeve < .6 or piping:
        cuffs(look, f, piping or mix(color, "FFFFFF", .08), .011 if piping else .018, .0022)
    if epaulettes:
        for sx in (-1, 1):
            a, z = V3(sx * (b.g["neck_r"] + .030), .006, b.z["neck"] + .06), V3(sx * (b.g["shoulder_x"] - .022), .010, b.z["shoulder"] + .09)
            P = hit(f, np.linspace(a, z, 6), (0, 0, -1), far=.3, n=50)
            N = unit(kit.gradient(f, P))
            look.add(strap(P + N * .0022, N, .036 * s, .0045, 6, 4).paint(shade_cloth(b, epaulettes[0], .1, 0)))
            m = P[-2] * .5 + P[-3] * .5
            for j in range(epaulettes[2] if len(epaulettes) > 2 else 2):
                q = m + (P[-1] - P[-3]) * (.30 * j - .10)
                nn = unit(kit.gradient(f, q[None]))[0]
                look.add(strap(np.array([q + V3(0, -.017 * s, 0), q, q + V3(0, .017 * s, 0)]) + nn * .0050, nn, .0055 * s, .0022, 4, 3).paint(epaulettes[1]))
    return f


def inner_sleeves(look, color, share=.93, neck=True, tris=360):
    """Long, close sleeves worn under a short-sleeved top."""
    b = look.b
    f = lambda P: b.arm(P, .0048)
    L = b.arm_l["upper"] + b.arm_l["fore"]
    end, d, S = L * share, b.arm_dir, b.J["shoulder"]
    s0 = max(look.sleeve - .035, 0)
    A, B = S + d * s0, S + d * end
    p = sculpt(f, np.minimum(A, B) - .10, np.maximum(A, B) + .10, .0050, tris, lambda P: np.clip(.4 + .5 * np.exp(-(((P - b.J["elbow"]) @ d) / .05) ** 2), 0, 1), .0009)
    p.keep(~p.cut(lambda P: arm_s(b, P)[0] - s0))
    p.keep(p.cut(lambda P: arm_s(b, P)[0] - end))
    p.shade().paint(shade_cloth(b, color, .18, 0))
    p.hem(.004, .012, rings=2, where=lambda Q: arm_s(b, Q)[0] > end - .02)
    look.add(p, p.mirror(), weights="arm")
    look.sleeve = max(look.sleeve, end)
    look.cover(lambda P: np.maximum(*[np.where(arm_s(b, Q)[1] < .10, np.minimum(end - .024 - arm_s(b, Q)[0], arm_s(b, Q)[0] - s0), -1) for Q in both(P)]), skin=True)


def pin(look, x=.060, z=.52, size=.0135):
    """A small brass bell on the chest. z: 0 at the waist of the chest, 1 at the shoulders."""
    b, f = look.b, look.top
    z = b.z["spine_02"] + z * (b.z["shoulder"] - b.z["spine_02"])
    P = on(f, x, z, .0025).reshape(3)
    n = unit(kit.gradient(f, P[None]))[0]
    look.add(bell(P, n, kit.UP - n * n[2], size, flat=.55))


def lines(b, amount=1.0):
    """The gentle marks of age: beside the eyes and from nose to mouth."""
    F, out = b.F, []
    dark = np.array(mix(b.skin, "7A3B2A", .34 * min(amount, 1.3)))

    def crease(xy, w):
        c = curve(np.column_stack([xy, np.zeros(len(xy))]), 7)[:, :2]
        t = np.gradient(c, axis=0)
        nrm = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
        h = w * np.sin(np.pi * np.linspace(.04, .96, 7)) ** .8
        rows, cols = [], []
        for k, l in ((-1.6, -.0015), (0, .0022), (1.6, -.0015)):
            q = c + nrm * (h * k)[:, None]
            P = b.front(q[:, 0], q[:, 1], l)
            rows.append(P)
            cols.append(b.skin_color(P) if k else np.tile(dark, (7, 1)) * .6 + .4 * b.skin_color(P))
        return grid(rows, mat="LL_Skin", C=cols).outward(FRONT)
    for s in (-1, 1):
        ex, ez = F["eye_x"] + F["eye_w"] * 1.32, F["eye_z"]
        for a, z in ((14, .012), (-12, -.010)):
            d = np.array((math.cos(math.radians(a)), math.sin(math.radians(a))))
            p0 = np.array((ex, ez + z))
            out.append(crease(np.array([p0, p0 + d * .022 + (0, .001), p0 + d * .044]) * (s, 1), .0022 * amount))
        q = np.array([(F["nose_w"] * 1.55, F["nose_z"] - .006), (F["nose_w"] * 1.55 + .030, F["nose_z"] - .046), (F["mouth_w"] * 1.28, F["mouth_z"] + .030)])
        out.append(crease(q * (s, 1), .0030 * amount))
    return [face_keys(b, p) for p in out]


def emblem_on(look, f, kind, x=0.0, z=None, size=.036):
    """A simple printed shape on the chest: star, leaf, spanner, sun or wave."""
    b = look.b
    name, col = kind
    z = b.z["spine_02"] + .16 * (b.z["shoulder"] - b.z["spine_02"]) if z is None else z
    size *= (b.H / 1.08) ** .6
    n = 20
    a = np.arange(n) * math.tau / n
    if name == "star":
        r = np.where(np.arange(n) % 4 == 0, 1.0, np.where(np.arange(n) % 4 == 2, .50, .70))
        xy = np.stack([np.sin(a) * r, np.cos(a) * r], 1)
    elif name == "sun":
        r = np.where(np.arange(n) % 2 == 0, 1.0, .74)
        xy = np.stack([np.sin(a) * r, np.cos(a) * r], 1)
    elif name == "heart":
        xy = np.stack([.98 * np.sin(a) ** 3, .06 + (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)) / 17], 1)
    elif name == "leaf":
        u = np.linspace(0, 1, 11)
        w = .52 * np.sin(np.pi * u) ** .85 * (1.12 - .42 * u)
        xy = np.vstack([np.stack([w, 2 * u - 1], 1), np.stack([-w, 2 * u - 1], 1)[::-1][1:-1]]) @ rot("z", 32)[:2, :2].T
        v = np.stack([0 * u, np.linspace(-1.30, .62, 11)], 1) @ rot("z", 32)[:2, :2].T * size
        pipe_on(look, f, on(f, x + v[:, 0], z + v[:, 1], .0030), mix(col, "2F6B34", .45), .0013, lift=0)
    elif name == "bolt":
        xy = np.array([(.10, 1), (.62, 1), (.18, .22), (.60, .22), (-.42, -1), (-.10, -.12), (-.52, -.12)], float)
    else:  # a round badge
        xy = np.stack([np.sin(a), np.cos(a)], 1)
    n = len(xy)
    rows = []
    for k, l in ((0.0, .0022), (.55, .0022), (.96, .0020), (1.0, -.0006)):
        rows.append(on(f, x + xy[:, 0] * size * k, z + xy[:, 1] * size * k, l))
    look.add(grid(rows, wrap=True).outward(FRONT).paint(col))


def apron(look, color, trim="cream", top_w=.088, z_top=None, z_low=None, bits=True):
    """A teacher's apron: bib, skirt, big pocket with crayons, neck strap and a bow behind."""
    b = look.b
    H, z = b.H, b.z
    z_low = z_low or b.J["knee"][2] + .10 * H
    z_top = z_top or z["spine_02"] + .42 * (z["shoulder"] - z["spine_02"])
    under = look.top
    waist = z["spine_01"] - .005
    loft = Loft(drape(b, z_low - .03, z["shoulder"] - .03, .020, .96, .016, 11, None, 2.2))
    f = lambda P: np.minimum(loft(P, .02), under(P) - .0065)

    def edge(P):
        zz = P[:, 2]
        w = table(zz, [z_low, waist - .06, waist + .015, z_top - .05, z_top], [.172, .172, .165, top_w * 1.06, top_w]) * H / 1.6
        d = np.maximum(np.abs(P[:, 0]) - w, np.maximum(zz - z_top, z_low - zz))
        c = .045
        q = np.stack([np.abs(P[:, 0]) - (w - c), z_low + c - zz], 1)
        return np.maximum(np.maximum(d, np.where((q > 0).all(1), mag(np.maximum(q, 0)) - c, -1)), P[:, 1] + .015)
    p = shell(b, f, (-.27, -.30, z_low - .03), (.27, .05, z_top + .05), 620, .006, lambda P: .25 + .75 * step(.045, .012, np.abs(edge(P))))
    p.keep(p.cut(edge)).shade().paint(shade_cloth(b, color))
    p.hem(.004, .012, roll=.8, rings=2)
    look.add(p, weights="skirt")
    look.cover(lambda P: np.minimum(-edge(P) - .022, -f(P) - .003))
    shirt_how, look.how = look.how, "skirt"          # what is sewn on the apron swings with it
    # pocket with a coloured top edge, and three crayons
    pz, pw = waist - .055, .150 * H / 1.6
    pocket(look, f, 0, pz, pw, .100 * H / 1.6, mix(color, "FFFFFF", .10), .0045)
    look.add(patch(f, np.linspace(-pw / 2, pw / 2, 4), (pz - .013, pz + .001), .0066).paint(shade_cloth(b, trim, .1, 0)))
    if bits:
        for x, c, t in ((-.046, "coral", 8), (-.030, "sun", -5), (-.013, "sky", 6)):
            q = on(f, x, pz - .02, .0035).reshape(3)
            up = rot("y", t) @ V3(0, -.05, 1)
            look.add(kit.strap(np.array([q, q + up * .040, q + up * .044, q + up * .054]), FRONT, np.array((.011, .011, .009, .003)), np.array((.011, .011, .009, .003)), 6, 2, "LL_Paint").crease(45).paint(c))
    look.how = shirt_how
    # neck strap: from behind the bib's corners, over the shoulders, round the neck
    s = np.array((-1.0, 1, 1))
    pts = [V3(top_w * H / 1.6 - .014, -.2, z_top - .014), V3(b.g["neck_r"] + .034, -.06, z["shoulder"] + .03), V3(b.g["neck_r"] + .024, .02, z["neck"] + .03), V3(.030, .075, z["neck"] + .030)]
    path = settle(under, curve(pts + [q * s for q in pts[::-1]], 22), 6, .05)
    nrm = unit(kit.gradient(under, path))
    look.add(strap(path + nrm * .0018, nrm, .020, .0045, 6, 4).paint(shade_cloth(b, trim, .1, 0)))
    for sx in (-1, 1):
        q = on(f, sx * (top_w * H / 1.6 - .016), z_top - .016, .004).reshape(3)
        look.add(disc(q, (0, -1, .1), .0085, .003, 10).paint(trim))
    # waist tie and bow
    belt = band(under, V3(0, .012, waist - .002), (0, 0, 1), .020, .0045, 30).paint(shade_cloth(b, trim, .1, 0))
    belt.keep(~((belt.middle()[:, 1] < .0)))
    look.add(belt)
    k = on(under, 0, waist - .002, .008, side=1).reshape(3)
    for sx in (-1, 1):
        loop = curve([k, k + V3(sx * .030, .012, .020), k + V3(sx * .058, .008, .006), k + V3(sx * .034, .012, -.012), k], 9)
        look.add(strap(loop, (0, 1, .1), .016, .004, 4, 4).paint(shade_cloth(b, trim, .1, 0)))
        tail = curve([k, k + V3(sx * .016, .010, -.040), k + V3(sx * .026, .004, -.090)], 5)
        look.add(strap(tail, (0, 1, 0), np.array((.012, .016, .017, .018, .018)), .004, 4, 4).paint(shade_cloth(b, trim, .1, 0)))
    look.add(ellipsoid_part(k + V3(0, .004, 0), (.011, .009, .012)).paint(shade_cloth(b, trim, .1, 0)))


def ellipsoid_part(c, r, n=10, m=7, mat="LL_Cloth", R=None):
    a, e = np.arange(n) * math.tau / n, np.linspace(-math.pi / 2, math.pi / 2, m)
    P = np.stack([np.outer(np.cos(e), np.cos(a)), np.outer(np.cos(e), np.sin(a)), np.outer(np.sin(e), np.ones(n))], -1) * np.asarray(r, float)
    P = P @ (np.eye(3) if R is None else R).T + np.asarray(c, float)
    return grid(P, wrap=True, mat=mat).crease(180)


def armhole(b, under, inset):
    """Negative where a sleeveless garment is cut away: an armhole above the pit, and below it anything lying on the sleeve
    rather than on the ribs. under: field of the shirt beneath; inset: where the shoulder edge sits, as a share of the
    shoulder's width."""
    pit = b.z["shoulder"] - b.g["arm"] * 2.2
    edge = b.g["shoulder_x"] * inset

    def cut(P):
        t = step(pit - .015, pit + .050, P[:, 2])
        ribs = np.minimum(*[under.tubes(Q) for Q in both(P)]) - under.loft(P) - .004
        return (ribs * (1 - t) + (edge - np.abs(P[:, 0])) * t) * .8
    return cut


def gap(b, button, v=.050, low=-.02, mid=-.02):
    """Negative inside the opening down the front of a coat: a V from the neck to the button, then `low` wide at the hem."""
    z = b.z
    zs, ws = [z["ankle"], button - .02, button + .005, z["neck"] + .01, z["neck"] + .08], [low, mid, mid if mid > 0 else 0.0, v, v * 1.3]
    f = lambda P: np.maximum((np.abs(P[:, 0]) - table(P[:, 2], zs, ws)) * .9, P[:, 1])
    f.half = lambda h: table(h, zs, ws)
    return f


def lapels(look, f, hole, front, button, color, width=.050, notch=True, stand=.010, n=17, shawl=False):
    """The turned-back edge of a jacket: a collar behind the neck that becomes a lapel and ends at the button."""
    b = look.b
    k = (b.H / 1.65) ** .8
    for s in (-1, 1):
        t = math.pi - s * np.linspace(0, math.radians(142), 9)
        A, _, away = neckline(b, f, hole, t)
        zt = min(A[-1, 2], b.z["neck"] - .012 * k)
        zz = np.linspace(zt - .012, button + .004, 8)
        B = on(f, s * np.maximum(front.half(zz), .001), zz)
        P = curve(np.vstack([A, B[1:]]), n)
        P = settle(f, P, 3, .01)
        N = unit(kit.gradient(f, P))
        T = unit(np.gradient(P, axis=0))
        out = unit(np.cross(T, N))
        out = out * np.sign(np.einsum("ij,ij->i", out, np.vstack([away, np.tile(V3(s, 0, 0), (n - 9, 1))])))[:, None]
        u = np.linspace(0, 1, n)
        w = width * k * table(u, [0, .30, .50, .55, .62, .80, 1], [.72, .78, .90, .52 if notch else .95, 1.12, .80, .06] if not shawl else [.7, .8, .9, .95, .95, .75, .10])
        up = kit.UP * (stand * k * step(.42, .18, u))[:, None]
        edge = settle(f, P + out * w[:, None], 4, .02)
        en = unit(kit.gradient(f, edge))
        rows = [P - N * .006, P + N * .0030 + up, P + out * (w * .30)[:, None] + N * .0082 + up * .7, edge + en * .0062, edge + en * .0034 + out * .0008, edge - out * .006 + en * .0008]
        rows[2] = above(f, rows[2], .0070)
        p = grid(rows).crease(50)
        if np.einsum("ij,ij->", p.N[:, 0], np.repeat(N[:-1], 2 * (len(rows) - 1), 0)[:len(p.N)]) < 0 or p.N[:, 0, 1].mean() > .2:
            p.outward((0, -1, .35))
        look.bumps.append(p.V)
        look.add(p.paint(shade_cloth(b, color, .15, 0)))


def ride(look, f, P, reach=.020):
    """How much higher a strap must run at each point of its path to pass over lapels."""
    out = np.zeros(len(P))
    for V in look.bumps:
        h = f(V)
        for i, q in enumerate(P):
            m = ((V - q) ** 2).sum(1) < reach ** 2
            out[i] = max(out[i], h[m].max() + .001) if m.any() else out[i]
    o = np.pad(out, 1, mode="edge")
    o = np.pad(np.maximum.reduce([o[:-2], o[1:-1], o[2:]]), 1, mode="edge")
    return (o[:-2] + 2 * o[1:-1] + o[2:]) / 4


def collar_over(look, color="F6E6C8", **k):
    """A blouse collar worn outside the cardigan."""
    collar(look, look.top, look.hole, color, **k)


def coat(look, color, length=.03, button=.10, v=.050, low=-.02, mid=-.02, lapel="notch", lapel_color=None, sleeve=.97, ease=.020, pockets=("hip",), knobs=1, knob="2B2B31", cuff=None, trim=None, sleeves_up=None, tris=1500, width=.050, gap_=.0065, back=None):
    """An open or buttoned layer: blazer, cardigan, lab coat, denim jacket.
    length: how far below the hips (share of height); button: height of the lowest V point above the waist (metres); low, mid: half the gap at the hem and the button."""
    b = look.b
    s = b.H / 1.65
    z0, zb = b.z["hip"] - length * b.H, b.z["spine_01"] + button * s
    hole, front = neck_hole(b, .013, .004, width=1.06), gap(b, zb, v * s, low * s, mid * s)
    f, p = top(look, color, z0=z0, neck=hole, sleeve=sleeve, open_front=front, ease=ease, s_ease=ease * .85, s_flare=.006, straight=.88, flare=.012 + (.030 if length > .08 else 0), gap=gap_, tris=tris, how="tunic" if length > .06 else "top")
    if lapel:
        lapels(look, f, hole, front, zb, lapel_color or mix(color, "FFFFFF", .07), width, lapel == "notch", shawl=lapel == "shawl")
    if mid <= 0:                      # the closed part: an overlapping edge
        zs = np.linspace(z0 + .012, zb, 8)
        pipe_on(look, f, on(f, np.full(8, .004 * s), zs, .0004), mix(color, "2A2036", .30), .0016, lift=0)
    for i in range(knobs):
        zz = zb - .012 * s - i * .085 * s
        side = (.006 if mid <= 0 else mid + .012) * s
        look.add(disc(on(f, side, zz, .0030).reshape(3), (0, -1, .05), .0075 * s, .0030, 8).paint(knob))
    dark = mix(color, "2A2036", .08)
    if "hip" in pockets:
        for x in (-1, 1):
            pocket(look, f, x * .088 * s, b.z["pelvis"] + (.030 if length < .08 else .020) * s, .088 * s, (.030 if length < .08 else .105) * s, dark, .0036)
    if "chest" in pockets:
        pocket(look, f, .078 * s, b.z["spine_02"] + .045 * s, .066 * s, .070 * s, dark, .0030)
    if "flaps" in pockets:
        for x in (-1, 1):
            pocket(look, f, x * .074 * s, b.z["spine_02"] + .055 * s, .072 * s, .075 * s, dark, .0030, flap=True, point=.008)
    if sleeves_up:
        e = b.J["shoulder"] + b.arm_dir * (f.sleeve_end - .012 * s)
        q = band(f.cuff, e, b.arm_dir, .036 * s, .0060, 18, start=V3(0, 1, 0), far=.13).paint(shade_cloth(b, sleeves_up))
        look.add(q, q.mirror())
    else:
        cuffs(look, f, cuff or mix(color, "FFFFFF", .06), .016, .0024)
    if trim:                          # a knitted band at the hem
        q = band(f, V3(0, 0, z0 + .022 * s), (0, 0, 1), .032 * s, .0032, 34).paint(shade_cloth(b, trim, .1, 0))
        q.keep(q.side(lambda P: -front(P)))
        look.add(q)
    return f


def vest(look, color, trim=None, hem=.0, button=None, v=.045, bands=None, zip_="9AA6AE", ease=.020, pockets=True):
    """A sleeveless layer over a shirt: a delivery rider's vest or a padded one."""
    b = look.b
    s = b.H / 1.65
    z0 = b.z["hip"] - hem * b.H
    hole = neck_hole(b, .016, .012, v=v * s)
    f, p = top(look, color, z0=z0, neck=hole, sleeve=0, arms=False, arm_cut=.92, ease=ease, straight=.9, gap=.006, stripes=bands)
    zs = np.linspace(z0 + .012, neckline(b, f, hole, np.linspace(-.10, .10, 3))[0][1, 2] - .003, 9)
    if zip_:
        pipe_on(look, f, on(f, np.zeros(9), zs, .0012), zip_, .0024, lift=0)
    if pockets:
        for x in (-1, 1):
            pocket(look, f, x * .078 * s, b.z["spine_01"] + .012 * s, .080 * s, .085 * s, trim or mix(color, "2A2036", .10), .0040, flap=True)
    return f


def pinafore(look, color, hem=None, pleats=12, belt=True, v=.030):
    """A school pinafore over a white blouse: a sleeveless bodice, a belt and a pleated skirt."""
    b = look.b
    s = b.H / 1.38
    waist = b.z["spine_01"] - .012 * b.H
    first = len(look.parts)
    look_waist = lambda P: np.where(np.abs(P[:, 0]) < b.g["hip_w"] + .02, np.minimum(P[:, 2] - waist + .06, waist + .010 - P[:, 2]), -1)
    skirt(look, color, hem or b.J["knee"][2] - .050 * b.H, z1=waist + .006, ease=.013, flare=.046 * s, pleats=pleats, depth=.010 * s, tris=1250)
    f, p = top(look, color, z0=waist - .020 * s, neck=neck_hole(b, .020, .030, v=v * s, width=1.10), sleeve=0, arms=False, arm_cut=.80, tuck=True, ease=.012, straight=.8, tris=800, gap=.0080)
    look.covers.append((look.parts[first].order, look_waist, False))          # no blouse left under the belt
    if belt:
        look.add(belt_parts(b, f, waist - .004, mix(color, "2A2036", .12), .026, buckle=True))
    return f


def kurung(look, color, lower, trim=None, flowers_=None, hem=None, length=.0):
    """A baju kurung: a long loose top over a long skirt."""
    b = look.b
    s = b.H / 1.6
    skirt(look, lower, hem or b.z["ankle"] * 1.25, ease=.014, flare=.040 * s, depth=.0085, n_folds=8)
    hole = neck_hole(b, .010, .010, v=.030 * s)
    f, p = top(look, color, z0=b.J["knee"][2] + (.085 - length) * b.H, neck=hole, sleeve=.97, ease=.020, s_ease=.016, s_flare=.012, straight=.95, flare=.046 * s, gap=.007, how="tunic", tris=1500)
    cuffs(look, f, trim or color, .014, .0020)
    if trim:
        q = band(f, V3(0, 0, f.z0 + .020 * s), (0, 0, 1), .020 * s, .0022, 36).paint(shade_cloth(b, trim, .1, 0))
        look.add(q, weights="tunic")
    if flowers_:
        scatter(look, f, flowers_, f.z0 + .05 * s, b.z["shoulder"] - .10 * s, 16)
    return f


def scatter(look, f, colors, z0, z1, count=14, size=.0155, seed=3, width=.80):
    """Printed five-petalled flowers, spread evenly over the front and back of a garment."""
    b = look.b
    r = np.random.default_rng(seed)
    k = (b.H / 1.6) ** .7
    a, h = np.arange(15) * math.tau / 15, np.arange(6) * math.tau / 6
    shape = np.where(np.arange(15) % 3 == 0, .50, 1.0)          # five broad petals
    rows_ = max(2, int(round(count / 4)))
    for side in (-1, 1):
        for i in range(rows_):
            zc = z0 + (z1 - z0) * (i + .5) / rows_
            w = float(f.loft.at(np.array([zc]))[0][0]) * width
            for j in range(2):
                x = w * ((j - .5) * 1.05 + (.24 if i % 2 else -.24) + r.uniform(-.08, .08))
                zz, q, t = zc + r.uniform(-.012, .012) * k, size * k * r.uniform(.85, 1.15), r.uniform(0, 1.2)
                for u, reach, rows, c in ((a + t, shape * q, ((0, .0018), (.95, .0016), (1.0, -.0008)), colors[(i + j) % (len(colors) - 1)]), (h, q * .34, ((0, .0032), (1.0, .0014)), colors[-1])):
                    g = [on(f, x + np.sin(u) * reach * m, zz + np.cos(u) * reach * m, l, side) for m, l in rows]
                    look.add(grid(g, wrap=True).outward((0, side, 0)).paint(c))


# ================================================================ things people carry and wear on top

def around_neck(look, points, width, thick, color, lift=.0016, n=22):
    """A strap round the neck: points for one side, from the front to the back; the other side mirrors them."""
    f = look.top
    s = np.array((-1.0, 1, 1))
    path = settle(f, curve([V3(*p) for p in points] + [V3(*p) * s for p in points[::-1]], n), 6, .05)
    N = unit(kit.gradient(f, path))
    look.add(strap(path + N * lift, N, width, thick, 4, 3).paint(shade_cloth(look.b, color, .1, 0)))


def lanyard(look, color, card="F4F1EA", drop=.0):
    """A pass on a ribbon."""
    b, f = look.b, look.top
    s, z = b.H / 1.65, b.z
    tip = z["spine_02"] + (.005 - drop) * s
    around_neck(look, [(.004 * s, -.3, tip + .046 * s), (.040 * s, -.2, z["spine_02"] + .105 * s), (b.g["neck_r"] + .030, -.05, z["shoulder"] + .02), (b.g["neck_r"] + .022, .02, z["neck"] + .04), (.030, .08, z["neck"] + .03)], .0115 * s, .0022, color, .0030)
    look.add(patch(f, np.linspace(-.008, .008, 3) * s, tip + np.linspace(.040, .056, 3) * s, .0070, "9AA6AE", mat="LL_Metal"))
    look.add(patch(f, np.linspace(-.029, .029, 4) * s, tip + np.linspace(-.042, .040, 4) * s, .0062, card, mat="LL_Gloss"))
    look.add(patch(f, np.linspace(-.020, .000, 3) * s, tip + np.linspace(-.010, .024, 3) * s, .0074, "C99A78", mat="LL_Gloss"))
    look.add(patch(f, np.linspace(-.029, .029, 4) * s, tip + np.linspace(-.042, -.026, 3) * s, .0073, color, mat="LL_Gloss"))


def backpack(look, color, trim="F4F1EA", size=1.0):
    """A soft school bag: body, front pocket, handle and padded straps."""
    b, f = look.b, look.top
    s, z = (b.H / 1.65) ** .8 * size, b.z
    zc = z["spine_02"] - .010 * s
    yb = float(on(f, 0, zc, side=1).reshape(3)[1])
    c = V3(0, yb + .058 * s, zc)
    g = lambda P: smin(smax(block(P, c, (.128 * s, .062 * s, .185 * s), .052 * s), -(f(P) - .004), .01), block(P, c + V3(0, .058 * s, -.055 * s), (.096 * s, .034 * s, .086 * s), .030 * s), .010)
    p = sculpt(g, c - V3(.16, .10, .22) * s, c + V3(.16, .13, .22) * s, .0065 * s, 620, None, .0006, "LL_Cloth", smooth=2)
    pocket_ = lambda P: np.maximum(np.maximum(np.abs(P[:, 0]) - .094 * s, np.abs(P[:, 2] - c[2] + .055 * s) - .084 * s), c[1] + .070 * s - P[:, 1])
    p.paint(lambda P, N: shade_cloth(b, color, .25, 0)(P, N))
    look.add(p, weights="chest")
    dark = mix(color, "2A2036", .35)
    x = np.linspace(-.080, .080, 7) * s
    look.add(pipe_free(on(g, x, c[2] + .024 * s, .0012, side=1), .0026 * s, trim), pipe_free(on(g, x * 1.25, c[2] + .110 * s, .0012, side=1), .0026 * s, trim), weights="chest")
    a = c + V3(0, -.030, .180) * s
    look.add(tube(curve([a + V3(-.030, 0, -.004) * s, a + V3(-.018, 0, .026) * s, a + V3(.018, 0, .026) * s, a + V3(.030, 0, -.004) * s], 8), .0055 * s, 5, ends=False).paint(dark), weights="chest")
    w = b.g["chest_w"]
    for sx in (-1, 1):
        pts = [(sx * .058 * s, yb + .012, z["shoulder"] - .040 * s), (sx * w * .60, .02, z["shoulder"] + .05), (sx * w * .66, -.10, z["shoulder"] - .045 * s), (sx * w * .72, -.16, z["spine_02"] + .030 * s), (sx * w * .98, -.035, z["spine_02"] - .055 * s), (sx * w * .80, yb - .005, z["spine_02"] - .110 * s)]
        path = settle(f, curve(np.array(pts), 17), 7, .04)
        N = unit(kit.gradient(f, path))
        wide = table(np.linspace(0, 1, 17), [0, .2, .62, .72, 1], [.044, .046, .044, .020, .018]) * s
        look.add(strap(path + N * .0050, N, wide, .0095 * s, 6, 4).paint(shade_cloth(b, dark, .1, 0)))


def pipe_free(P, r, color, sides=5):
    return tube(np.asarray(P, float), r, sides, ends=False).paint(color)


def satchel(look, color, trim="C9962E", paper=None, side=1, wide=.27, tall=.20):
    """A slim document case on a shoulder strap, resting behind the hip. paper: colour of the sheets peeking out."""
    b, f = look.b, look.top
    s, z = b.H / 1.6, b.z
    q = on(f, side * b.g["hip_w"] * .62, z["pelvis"], .0, side=1).reshape(3)
    n = unit(unit(kit.gradient(f, q[None]))[0] * (1, 1, 0))          # flat against the hip, facing out
    R = np.stack([np.cross(n, kit.UP), n, kit.UP], 1)
    half = V3(wide / 2, .0125, tall / 2) * s
    c = q + n * half[1] - kit.UP * .035 * s
    back = np.array([c + R @ (half * (x, -1, h)) for x in (-1, -.5, 0, .5, 1) for h in (-1, 0, 1)])
    c = c + n * max(0.0, .008 - float(f(back).min()))
    look.add(sculpt(lambda P: block(P, c, half, .011 * s, R), c - .19 * s, c + .19 * s, .0070 * s, 240, None, .0004, "LL_Cloth", smooth=1).paint(shade_cloth(b, color, .2, 0)), weights="bag")
    if paper:
        look.add(sculpt(lambda P: block(P, c + V3(0, 0, .018 * s), half * (.90, .45, .98), .004 * s, R), c - .19 * s, c + .19 * s, .0068 * s, 90, None, .0004, "LL_Cloth", smooth=0).paint(paper), weights="bag")
    look.add(disc(c + R @ V3(0, .0135 * s, -.018 * s), R @ V3(0, 1, 0), .010 * s, .004, 8, "LL_Metal").paint(trim), weights="bag")
    w = b.g["chest_w"]
    top_, m = c + R @ V3(-side * .10 * s, 0, tall * .46 * s), c + R @ V3(side * .10 * s, 0, tall * .46 * s)
    pts = [top_, V3(-side * .02, .16, z["spine_02"] - .01), V3(-side * w * .62, .05, z["shoulder"] + .02), V3(-side * w * .62, -.05, z["shoulder"] + .02), V3(-side * .03, -.18, z["spine_02"] + .01), V3(side * w * .90, -.10, z["spine_01"] - .02), m]
    P, i = curve(np.array(pts), 30), np.arange(30)
    hug = (step(0, 4, i) * step(29, 25, i))[:, None]          # free where it meets the bag, close to the body elsewhere
    P = above(f, P + (settle(f, P, 7, .04) - P) * hug, .0015)
    N = unit(kit.gradient(f, P))
    look.add(strap(P + N * (.0040 + ride(look, f, P))[:, None], N, .017 * s, .0042, 4, 3).paint(shade_cloth(b, mix(color, "2A2036", .25), .1, 0)))


def tie(look, color, stripe=None):
    """A neat tie, ending at the belt."""
    b, f = look.b, look.top
    s, z = b.H / 1.65, b.z
    z1, z0 = z["neck"] - .034 * s, z["spine_01"] + .010 * s
    zs = np.linspace(z0, z1, 9)
    w = table(zs, [z0, z0 + .040 * s, z1 - .03 * s, z1], [.003, .029, .017, .013]) * (s if s < 1 else 1)
    p = patch(f, np.linspace(-1, 1, 5), zs, .0062, shape=lambda X, Z, U, W: (X * np.interp(Z, zs, w), Z)).paint(shade_cloth(b, color, .12, 0))
    if stripe:
        for i in range(5):
            m = p.stripe(lambda P: P[:, 2] + P[:, 0] * .8 - (z0 + .055 * s + i * .052 * s), .0042 * s)
            p.paint(shade_cloth(b, stripe, .1, 0), m)
    look.add(p)
    k = on(f, 0, z1 + .004, .0052).reshape(3)
    look.add(ellipsoid_part(k, V3(.0155, .0085, .0165) * s, 8, 6).paint(shade_cloth(b, color, .15, 0)))


def hoodie(look, color, cord="F4F1EA", inner=None, emblem=None, pocket_=True):
    """A soft hooded top with a kangaroo pocket."""
    b = look.b
    s, z, g = b.H / 1.65, b.z, b.g
    hole = neck_hole(b, .020, .022)
    f, p = top(look, color, z0=z["hip"] - .030 * b.H, neck=hole, sleeve=.98, ease=.024, s_ease=.018, s_flare=-.004, straight=.92, fold=1.35, gap=.0060, tris=1300)
    dark = mix(color, "2A2036", .16)
    cuffs(look, f, dark, .034 * s, .0030)
    look.add(band(f, V3(0, 0, f.z0 + .024 * s), (0, 0, 1), .038 * s, .0030, 34).paint(shade_cloth(b, dark, .1, 0)))
    # the hood, down: a roll that follows the neckline in front and swells into a bag behind
    t = np.arange(28) * math.tau / 28
    back = .5 - .5 * np.cos(t)
    rim, up, _ = neckline(b, f, hole, t)
    r = g["neck_r"] + (.018 + .026 * back) * s
    round_ = np.stack([np.sin(t) * r * 1.10, .012 - np.cos(t) * r * 1.05 + .012 * back, z["neck"] + (-.040 + .052 * back ** .8) * s], 1)
    w = step(.12, .50, back)[:, None]
    path = np.column_stack([(rim + up * .003) * (1 - w) + round_ * w, (.0085 + .0195 * back) * s])
    path = np.vstack([path, path[:1]])
    bag = V3(0, g["chest_b"] * .92 + .026, z["shoulder"] + .002 * s)
    hood = lambda P: smax(smin(kit.sweep(P, path, .012), ellipsoid(P, bag, V3(.100, .046, .078) * s, rot("x", -14)), .045 * s), -(capsule(P, V3(0, .012, z["neck"] - .1), V3(0, .020, z["neck"] + .16), g["neck_r"] + .005)), .012)
    q = sculpt(hood, V3(-.17, -.16, z["shoulder"] - .13), V3(.17, .22, z["neck"] + .09), .0066 * s, 760, None, .0007)
    q.keep(~(f(q.V) < -.006)[q.T].all(1))
    q.paint(shade_cloth(b, color, .30, 0))
    if inner:
        q.paint(shade_cloth(b, inner, .2, 0), q.side(lambda P: np.hypot(P[:, 0] / 1.08, P[:, 1] - .016) - g["neck_r"] - .020 * s))
    look.add(q, weights="collar")
    for sx in (-1, 1):
        zs = np.linspace(rim[0, 2] - .003, rim[0, 2] - (.112 if sx > 0 else .092) * s, 6)
        P = on(f, sx * np.linspace(.024, .030, 6) * s, zs, .0045)
        look.add(tube(P, .0030 * s, 5).paint(cord), ellipsoid_part(P[-1] + V3(0, -.001, -.004), V3(.0042, .0042, .0075) * s, 6, 5).paint(mix(cord, "9AA6AE", .4)))
    if pocket_:
        zt, zb, w = z["spine_01"] - .010 * s, z["pelvis"] - .012 * s, .125 * s
        look.add(patch(f, np.linspace(-w, w, 7), np.linspace(zb, zt, 4), .0046, shape=lambda X, Z, U, W: (X * (1 - .36 * step(.25, 1, W)), Z)).paint(shade_cloth(b, mix(color, "2A2036", .06), .12, 0)))
    if emblem:
        emblem_on(look, f, emblem, z=z["spine_02"] + .055 * s, size=.030)
    return f


def tied_sleeves(look, color, z=None):
    """The top half of a workshop coverall, rolled down and knotted at the waist by its sleeves."""
    b = look.b
    s = b.H / 1.65
    z = z or b.z["spine_01"] - .035 * s
    f = lambda P: np.minimum(look.top(P), look.bottom(P))
    look.add(band(f, V3(0, 0, z), (0, .06, 1), .056 * s, .015, 30, rows=((-.52, -.2), (-.55, .55), (-.30, .95), (-.04, .72), (.16, .98), (.42, .80), (.54, .35), (.50, -.2))).paint(shade_cloth(b, color, .28, 0)))
    # knotted over the left hip, so that both sleeves hang together down the side of the thigh
    c = mix(color, "FFFFFF", .10)
    x0 = .072 * s
    k = on(f, x0, z - .004, .022).reshape(3)
    for dx, l, y in ((np.array((-.006, -.016, -.024, -.029, -.032, -.034, -.035)), .200, .004), (np.array((.006, .018, .028, .036, .042, .046, .048)), .285, 0)):
        zs = np.linspace(k[2] - .010, k[2] - l * s, 7)
        P = on(f, x0 + dx * s, zs, np.array((.016, .018, .015, .013, .012, .012, .012)) + y)
        N = unit(kit.gradient(f, P) * (1, 1, .2))
        look.add(strap(P, N, np.array((.028, .040, .052, .058, .060, .058, .056)) * s, np.array((.018, .020, .020, .019, .018, .017, .016)) * s, 8, 2.6).paint(shade_cloth(b, c, .22, .2)), weights="skirt")
        look.add(strap(P[-2:] + V3(0, 0, -.006), N[-2:], .064 * s, .021 * s, 8, 2.6).paint(shade_cloth(b, "D9E0E6", .15, 0)), weights="skirt")
        m = P[3] + (P[4] - P[3]) * np.array((.15, .85))[:, None]
        look.add(strap(m, N[3:5], .0635 * s, .0215 * s, 8, 2.6).paint(shade_cloth(b, "FFC53D", .15, 0)), weights="skirt")
    look.add(ellipsoid_part(k + V3(0, -.004, -.004), V3(.026, .017, .021) * s, 10, 7).paint(shade_cloth(b, c, .3, 0)))


def watch(look, strap_="3A2A22", face="F4F1EA"):
    b = look.b
    s = b.H / 1.65
    d, c = b.arm_dir, b.J["wrist"] - b.arm_dir * .022 * s
    look.add(band(b.arm, c, d, .015 * s, .0026, 14, start=V3(0, 1, 0), far=.08).paint(strap_))
    n = unit(np.cross(d, V3(0, 1, 0)))
    n = n if n[0] > 0 else -n
    P = hit(b.arm, c + n * .07, -n, far=.07)[0]
    look.add(disc(P + n * .0018, n, .0125 * s, .0050, 10, "LL_Metal").paint("9AA6AE"), disc(P + n * .0066, n, .0100 * s, .0008, 10, "LL_Gloss").paint(face))


def glasses(b, color="2B2B31", wide=.094, tall=.074, square=2.7, thick=.0072, mat="LL_Gloss", up=None, lens=None):
    """Spectacles. up: field of the hair, to wear them pushed up on the head."""
    F, s = b.F, b.hh
    n, out = 14, []
    e = kit.ring(n, 1, 1, square)
    for m in (1, -1):
        cx, cz = F["eye_x"] * 1.05, F["eye_z"] - .006
        x, z = cx + e[:, 0] * wide, cz + e[:, 1] * tall
        if up is None:
            P = b.front(m * x, z, 0)
            P[:, 1] = P[:, 1].min() - .016 * s + np.maximum(np.abs(x) - cx, 0) * .34 * s
        else:
            a, el = m * (18 + e[:, 0] * 17), 47 + e[:, 1] * 10
            d = unit(b.skull(a, el) - b.head_c)
            P = hit(up, b.head_c + d * s * .95, -d, far=.8 * s, n=60) + d * .020 * s
            P = P + (P.mean(0) - P) * .02
        out.append(tube(np.vstack([P, P[:1]]), thick * s, 5, mat, ends=False).paint(color))
        if lens:
            c = P.mean(0)
            out.append(grid([c + (P - c) * k for k in (0, .55, .96)], wrap=True, mat="LL_Gloss").outward(unit(c - b.head_c)).paint(lens))
        i = int(np.argmax(m * P[:, 0]))
        if up is None:
            hinge = P[int(np.argmax(m * P[:, 0] + P[:, 2] * .35))]
            tip = b.head_c + V3(m * .385 * F["width"], .050, .045) * s
            mid = np.array([hinge, hinge + V3(m * .020, .050, .006) * s, b.head_c + V3(m * .400 * F["width"], -.120, .040) * s, tip, tip + V3(-m * .004, .040, -.050) * s])
            out.append(tube(curve(mid, 8), thick * .85 * s, 4, mat, ends=False).paint(color))
        inner_ = P[int(np.argmin(m * P[:, 0] - P[:, 2] * .30))]
        if m == 1:
            first = inner_
        else:
            mid = (first + inner_) / 2 + V3(0, -.006, .012) * s
            out.append(tube(curve([first, mid, inner_], 5), thick * .9 * s, 4, mat, ends=False).paint(color))
        if up is not None:
            q = P[i]
            az = np.linspace(38, 176, 8) * m
            el = np.linspace(44, 14, 8)
            d = unit(b.skull(az, el) - b.head_c)
            B = hit(up, b.head_c + d * s * .95, -d, far=.8 * s, n=60) + d * .008 * s
            out.append(tube(np.vstack([q, B]), .011 * s, 4, "LL_Cloth", ends=False).paint(mix(color, "2A2036", .3)))
    return out


def moustache(b, color, wide=.138, thick=.034, droop=.034, lift=.024):
    F = b.F
    u = np.linspace(-1, 1, 15)
    z = F["mouth_z"] + F["lip"] + .034 - droop * np.abs(u) ** 1.7
    t = thick * (1 - np.abs(u) ** 2.6) * (1 - .30 * np.exp(-(u / .10) ** 2)) + .0008
    rows = [b.front(u * wide, z + t * k, l) for k, l in ((-1.0, -.004), (-.72, lift * .62), (0, lift), (.60, lift * .66), (1.0, -.004))]
    p = grid(rows, mat="LL_Hair").outward(FRONT)
    p.paint(lambda P, N: np.array([mix(color, "A8846C", .16 * v) for v in np.clip(N[:, 2], 0, 1)]))
    return face_keys(b, p)


def beard(b, color, style="short", tris=620):
    """short: close and neat along the jaw. full: long and soft, as a Sikh gentleman wears it."""
    F, s = b.F, b.hh
    mz, nz, full = F["mouth_z"], F["nose_z"], style == "full"
    top_ = lambda x: table(x, [0, .060, .110, .150, .230, .310, .400], [mz - F["lip"] - .030, mz - F["lip"] - .024, mz - .004, mz + .030, mz + .062, nz + .075, .030])

    def line(P):
        """Below zero where hair grows: under a curve across the cheeks, in front of the ears, further back along the jaw."""
        q = (P - b.head_c) / s
        back = table(q[:, 2], [-.27, -.11], [.090 if full else .055, -.034])
        return np.maximum(np.maximum((q[:, 2] - top_(np.abs(q[:, 0]))) * .8, q[:, 1] - back), (-.545 if not full else -.80) - q[:, 2]) * s

    def f(P):
        q = (P - b.head_c) / s
        c = step(0, -.095 if full else -.050, line(P) / s)
        thick = .018 + .036 * step(-.10, -.34, q[:, 2]) if full else .021          # full only from the jaw down
        d = b.head_base(P) / s
        if full:
            d = smin(d + .004, ellipsoid(q, (0, -.175, -.470), (.215 * F["jaw"], .160, .185)), .11 * 1)
            d = d - .010 * np.sin(q[:, 0] * 46 + 1.6 * np.sin(q[:, 2] * 13)) * step(-.28, -.50, q[:, 2])
        return (d - (thick + .010) * c + .010 + .0016 * noise(P, .05 * s, 5) * c) * s
    lo, hi = b.head_c + V3(-.46, -.48, -.84 if full else -.60) * s, b.head_c + V3(.46, .12, .10) * s
    p = sculpt(f, lo, hi, s * .017, tris + (260 if full else 0), lambda P: .35 + .60 * np.exp(-(line(P) / (.030 * s)) ** 2), .0008, "LL_Hair", smooth=2)
    p.keep(p.cut(line))
    p.keep(~(b.head_base(p.V) < -.014 * s)[p.T].all(1))
    lite = lambda P, N: np.array([mix(mix(color, b.skin, .0 if full else .16), "A8846C", .20 * v) for v in np.clip(N[:, 2] * .5 + .3, 0, 1)])
    return face_keys(b, p.paint(lite))


def turban(look, color="navy", inner="F59A3E", layers=6):
    """A Sikh dastar: long cloth wound round the head in overlapping layers that meet in a point above the brow."""
    b, F = look.b, look.b.F
    c, s = b.head_c, b.hh
    W, o = F["width"], c + V3(0, .03, .16) * s
    # the lower edge, as an elevation: over the brow in front, over the tops of the ears, down at the back
    rise = lambda az: np.interp(np.abs(az), [0, 30, 60, 95, 135, 180], [19, 8, -7, -20, -31, -37])
    tone, parts = shade_cloth(b, color, .30, 0), []

    def base(P):
        """The head under the cloth, with the hair tied up on it; never inside the skull."""
        q = (P - c) / s
        return np.minimum(smin(ellipsoid(q, (0, .040, .215), (.436 * W, .452, .340)), ellipsoid(q, (0, -.105, .330), (.290 * W, .290, .222)), .12) * s, b.head_base(P) - .012 * s)

    def out(az, el, lift, f=base):
        a, e = np.radians(az), np.radians(el)
        d = np.stack([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)], -1).reshape(-1, 3)
        P = hit(f, o + d * s * .95, -d, far=.95 * s, n=50) + d * (np.broadcast_to(lift, az.shape).reshape(-1, 1) * s)
        return P.reshape(*az.shape, 3)
    az, v = np.meshgrid(np.linspace(-180, 180, 27)[:-1], np.linspace(0, 1, 9))
    el = rise(az) + 3 + (86.5 - rise(az)) * v
    parts.append(grid(out(az, el, .020 * step(58, 80, el)), wrap=True).outward((0, 0, 1)).paint(tone))
    # across a layer, from its lower lip up: share of its width, thickness, how deep in shadow
    rows = np.array([(0, 0, 1), (.05, .023, .30), (.17, .031, 0), (.50, .028, .05), (.72, .020, .55), (1.0, .006, .9)])
    u = np.linspace(0, 1, 15)
    a = -14 + 208 * u                     # each side runs past the middle, so the two overlap in front and behind
    for i in range(layers):
        climb = np.interp(a, [0, 95, 180], [9.5, 13.5, 16.0])
        for m in (1, -1):
            ends = step(0, .07, u) * step(1, .93, u)
            A, E = np.tile(a * m, (len(rows), 1)), rise(a) + i * climb + (1.0 if m > 0 else 0) + rows[:, :1] * climb * 1.5
            P, K = out(A, E, rows[:, 1:2] * ends + (.003 if m > 0 else 0)), np.tile(rows[:, 2:], (1, len(u)))
            if i == 0:                    # the lowest lip closes against the head
                P, K = np.concatenate([out(A[:1], E[:1] - 1.5, .004, b.head_base), P]), np.vstack([K[:1], K])
            p = grid(P).outward((m, 0, .35)).paint(tone)
            p.C = p.C * (1 - .52 * K.ravel()[p.T])[..., None]
            parts.append(p)
    p = merge(parts)
    p.how = "head"

    def edge(P):
        """Height above the lower edge, in metres."""
        q = P - o
        el = np.degrees(np.arcsin(np.clip(q[:, 2] / np.maximum(mag(q), 1e-9), -1, 1)))
        return np.radians(el - rise(np.degrees(np.arctan2(q[:, 0], -q[:, 1])))) * .45 * s
    g = lambda P: b.head_base(P) - .020 * s
    r = sculpt(g, c + V3(-.20, -.50, .02) * s, c + V3(.20, -.10, .42) * s, s * .02, 160, None, .0005, "LL_Cloth")
    r.keep(~r.cut(lambda P: edge(P) + (.048 - .46 * np.abs((P[:, 0] - c[0]) / s)) * s))
    r.paint(shade_cloth(b, inner, .12, 0)).hem(.0025, .006)
    r.how = "head"
    return [p, r], lambda P: np.maximum(base(P), .045 * s - edge(P))


def flowers(look, colors, count=16, size=.0155):
    """Print flowers on the top that is already on."""
    b = look.b
    scatter(look, look.top, colors, look.top.z0 + .035, b.z["shoulder"] - .075 * b.H / 1.6, count, size)


def brooch(look, color="E0B24A"):
    """A small gold leaf on the left lapel."""
    b, f = look.b, look.top
    s = b.H / 1.6
    P = on(f, .072 * s, b.z["spine_02"] + .105 * s, .0100).reshape(3)
    n = unit(kit.gradient(f, P[None]))[0]
    u = np.arange(8) * math.tau / 8
    side_, up = unit(np.cross(kit.UP, n)), unit(kit.UP - n * n[2])
    xy = np.stack([.0065 * np.sin(u), .0135 * np.cos(u)], 1) @ rot("z", 28)[:2, :2].T * s
    look.add(grid([P + (side_ * xy[:, :1] + up * xy[:, 1:]) * k + n * h for k, h in ((0, .0034), (.6, .0028), (1.0, -.0012))], wrap=True, mat="LL_Metal").outward(n).paint(color))


def wheelchair(look, frame="2F6F9F", cloth="2E3138"):
    """A light active wheelchair, fitted to its owner. Everything on it that turns is a plain disc, so it looks right
    rolling without needing bones of its own. It is fixed to the root bone."""
    b, H, c = look.b, look.b.H, moves.CHAIR
    lift, R = c["lift"], c["wheel"]
    top_ = b.J["knee"][2] + b.g["thigh"] * .10 + lift - b.g["thigh"] * .98          # where the thighs rest
    hy, w = b.J["hip"][1] + .02 * H, b.g["hip_w"] + .030
    rx, ay = b.g["hip_w"] + c["side"] - .040, hy + c["back"]                        # the big wheels: middle of the tyre, and the axle
    parts = []

    def wheel(x, y, z, prof, sides, mat, rings):
        """A disc from its profile (radius, offset). rings: colours by radius, crisp from one to the next."""
        a = np.arange(sides) * math.tau / sides
        p = grid([np.stack([np.full(sides, x + o), y + r * np.cos(a), z + r * np.sin(a)], 1) for r, o in prof], wrap=True, mat=mat, ends=True).crease(40)
        c = p.middle()
        far = np.hypot(c[:, 1] - y, c[:, 2] - z)
        for r, color in rings:
            p.paint(color, far > r)
        return p

    def bar(pts, r=.0125, color=frame, sides=6, n=None):
        P = curve(np.array(pts, float), n or (3 * len(pts) if len(pts) > 2 else 2))
        return tube(P, r, sides, "LL_Gloss").paint(color)
    for m in (1, -1):
        prof = [(.015, .020), (.055, .019), (.105, .017), (R - .042, .010), (R - .036, .018), (R - .010, .017), (R, .006), (R, -.006), (R - .010, -.017), (R - .036, -.018), (.015, -.010)]
        parts.append(wheel(m * rx, ay, R, [(r, o * m) for r, o in prof], 28, "LL_Gloss", [(0, "F4F1EA"), (.045, "FFC53D"), (.095, mix(frame, "FFFFFF", .22)), (R - .043, "2B2B31")]))
        a = np.arange(29) * math.tau / 28
        parts.append(tube(np.stack([np.full(29, m * (rx + .040)), ay + c["rim"] * np.cos(a), R + c["rim"] * np.sin(a)], 1), .0085, 4, "LL_Metal", ends=False).paint("B9C2C8"))
        cy = hy - .345
        parts.append(wheel(m * (w - .004), cy, .058, [(.006, .014 * m), (.043, .013 * m), (.058, .009 * m), (.058, -.009 * m), (.043, -.013 * m), (.006, -.014 * m)], 12, "LL_Gloss", [(0, "9AA6AE"), (.044, "2B2B31")]))
        parts.append(bar([(m * (w - .004), cy + .004, .058), (m * (w - .004), cy + .026, .140), (m * w, cy + .030, top_ - .046)], .0100))
        parts.append(bar([(m * w, hy + .165, top_ - .045), (m * w, hy - .300, top_ - .040), (m * (w - .002), hy - .405, top_ - .080), (m * (w - .008), hy - .455, lift + .120), (m * (w - .014), hy - .480, lift - .004)], .0125))
        parts.append(bar([(m * w, hy + .150, top_ - .050), (m * w, hy + .168, top_ + .150), (m * w, hy + .205, top_ + .330), (m * w, hy + .262, top_ + .345)], .0120))
        parts.append(bar([(m * w, hy + .262, top_ + .345), (m * w, hy + .322, top_ + .345)], .0155, "2B2B31"))
        parts.append(bar([(m * (w + .002), ay, R), (m * w, ay, top_ - .044)], .0140))
    parts.append(bar([(-w, ay, top_ - .070), (w, ay, top_ - .070)], .0125))
    soft = lambda c, half, r, tris: sculpt(lambda P: block(P, c, half, r), np.asarray(c) - np.asarray(half) - .035, np.asarray(c) + np.asarray(half) + .035, .0105, tris, None, .0004, "LL_Cloth", smooth=1).paint(shade_cloth(b, cloth, .2, 0))
    parts.append(soft((0, hy - .080, top_ - .024), (w - .012, .235, .030), .022, 120))
    parts.append(soft((0, hy + .172, top_ + .165), (w - .010, .020, .150), .016, 120))
    fy = b.J["hip"][1] + .02 * H - mag(b.J["knee"] - b.J["hip"]) * .985 - .050         # under the middle of the feet
    parts.append(sculpt(lambda P: block(P, (0, fy, lift - .012), (w - .016, .085, .009), .007), (-w - .02, fy - .12, lift - .055), (w + .02, fy + .12, lift + .03), .0085, 90, None, .0004, "LL_Gloss", smooth=0).paint(frame))
    look.add(parts, weights="root")


def plaster(look, side=1):
    """A sticking plaster on the knee."""
    b = look.b
    f, c = lambda P: b.leg(P * (side, 1, 1)), b.J["knee"]
    x = np.linspace(-.021, .021, 5) * .9
    q = patch(f, side * c[0] + x, c[2] + .004 + np.linspace(-.008, .008, 3), .0022, mat="LL_Cloth").paint("FFD66B")
    look.add(q, patch(f, side * c[0] + x[1:4] * .55, c[2] + .004 + np.linspace(-.006, .006, 3), .0030, mat="LL_Cloth").paint("F2785C"), weights="leg")


# ================================================================ the cast

GOH = dict(name="ms_goh", display="Ms Goh", age=28, height=1.60, man=0, skin="E9B48C", hair_color="2B2320", hair=("bob", {}), face={},
           wear=[("trousers", dict(color="4E6A8C", hem=.205, leg=.020, cuff=("6F8BAB", .030))), ("tee", dict(color="F3C24E", trim="FBE7B0", sleeve=.36)), ("apron", dict(color="coral", trim="FBF1D8")), ("shoes", dict(kind="sneaker", color="F4F1EA", accent="F2A08A")), ("socks", dict(color="FBF1D8", height=.125))])
CAP_A = dict(name="captain_a", display="Captain", group="captains", age=45, height=1.60, man=0, stout=.18, skin="C68A5B", hair_color="2A2220", extra_clips=["drive_idle"],
             face=dict(eye_w=1.02, cheek=1.12, jaw=1.03, smile=.021, brow_arch=.004, lip=1.08, nose_w=1.08, blush=1.35), lip_color="A8433E", lines=.7, head=("tudung", dict(color="loop_green", under="0A5546", trim="loop_cream", pin="C9962E", front=.20, back=.20)),
             wear=[("trousers", dict(color="2F3644")), ("shirt", dict(color="loop_green", sleeve=.40, piping="loop_cream", epaulettes=("0B5A4A", "loop_cream", 2), long=.030, collared=False, yoke=False)), ("inner_sleeves", dict(color="loop_cream")), ("pin", dict(x=.074, z=.30)), ("shoes", dict(kind="leather", color="2B2B31", sole="1F1F24"))])
CAP_B = dict(name="captain_b", display="Captain", group="captains", age=50, height=1.70, man=1, stout=.62, skin="E0AA80", hair_color="2E2826", grey=.95, extra_clips=["drive_idle"],
             face=dict(eye_w=.98, eye_h=.90, eye_tilt=1.0, cheek=1.22, jaw=1.10, width=1.03, smile=.022, brow_t=1.12, brow_arch=.006, nose_w=1.16, ear=1.06, blush=1.5), lip_tint=.24, lines=1.0, hair=("side", dict(volume=.80, part_az=34)), head=("cap_captain", {}),
             wear=[("shirt", dict(color="loop_green", sleeve=.42, piping="loop_cream", epaulettes=("0B5A4A", "loop_cream", 2), tuck=True, pockets=2)), ("trousers", dict(color="2F3644", belt="3A2A22")), ("pin", dict(x=.074)), ("shoes", dict(kind="leather", color="2B2B31", sole="1F1F24"))])


def friend(base, age, height, wear, hair=None, face=None, **k):
    """One friend at one age: their own face stays, everything else follows the years."""
    d = {**base, "age": age, "height": height, "wear": wear, "name": f"{base['group']}_{age}", "face": {**base["face"], **(face or {})}, **k}
    if hair:
        d["hair"] = hair
    return d


AISYAH = dict(group="nur_aisyah", display="Nur Aisyah", man=0, skin="C08A5E", hair_color="2A1E1B", eye_color="5A3520", lip_color="A8433E", marks=["mole"], face=dict(eye_tilt=6.0, brow_arch=.005, lip=1.10, nose_w=1.05, smile=.018))
WEI = dict(group="wei_jie", display="Wei Jie", man=1, skin="E9B48C", hair_color="2A2220", marks=[], face=dict(ear=1.10, ear_out=1.15, brow_t=1.18, brow_arch=-.006, smile=.019))
PRIYA = dict(group="priya", display="Priya", man=0, skin="8F5B3B", hair_color="1F1817", eye_color="4A2A1A", lip_color="8E3340", marks=["studs"], face=dict(eye_w=1.10, eye_h=1.08, brow_t=1.30, lash=1.25, width=.97, chin=.95, smile=.018))
DANIEL = dict(group="daniel", display="Daniel", man=1, skin="DDA67C", hair_color="5A3722", eye_color="6E6A35", marks=["freckles"], face=dict(brow_t=1.12, nose_out=1.10, smile=.022, eye_tilt=2.0, width=.985))


def play(tee_, shorts, accent, extra=(), height=.125):
    """What a five-year-old wears to preschool: a cheerful plain T-shirt, shorts, socks and trainers."""
    return [("trousers", dict(color=shorts, hem=.262)), ("tee", tee_), ("shoes", dict(kind="sneaker", color="F4F1EA", accent=accent)), ("socks", dict(color="F4F1EA", height=height, stripe=accent)), *extra]


BLOUSE, PRIMARY, SECONDARY = "F4F1EA", "2F5F9E", "2F6B4F"      # school white, a primary school's blue, a secondary school's green


def primary(girl, bag):
    """Primary school: a white shirt with blue shorts, or a white blouse under a blue pinafore. The bag carries the signature colour."""
    top_ = ("shirt", dict(color=BLOUSE, sleeve=.40, pockets=0 if girl else 1, flap=False, button="D9D3C4", tuck=True))
    low = ("pinafore", dict(color=PRIMARY)) if girl else ("trousers", dict(color=PRIMARY, hem=.395, belt="2B2B31"))
    return [top_, low, ("shoes", dict(kind="school", color="F1EFEA")), ("socks", dict(color="F4F1EA", height=.155)), ("backpack", dict(color=bag, trim="F4F1EA"))]


def secondary(kind, bag, tudung_=False):
    """Secondary school: white above, green below."""
    top_ = ("shirt", dict(color=BLOUSE, sleeve=.95 if tudung_ else .40, pockets=1, flap=False, button="D9D3C4", tuck=not tudung_, collared=not tudung_, yoke=False))
    low = {"trousers": ("trousers", dict(color=SECONDARY, belt="2B2B31")), "skirt": ("skirt", dict(color=SECONDARY, hem=.345, pleats=14, flare=.046)), "long": ("skirt", dict(color=SECONDARY, hem=.115, flare=.045, depth=.008))}[kind]
    first = [low, top_] if tudung_ else [top_, low]
    return first + [("shoes", dict(kind="school", color="F1EFEA")), ("socks", dict(color="F4F1EA", height=.165)), ("backpack", dict(color=bag, trim="F4F1EA"))]


SNEAKERS = lambda accent: ("shoes", dict(kind="sneaker", color="F4F1EA", accent=accent))
LEATHER = lambda c="4A3226": ("shoes", dict(kind="leather", color=c, sole="2B2320"))
FLATS = lambda c: ("shoes", dict(kind="flat", color=c, sole="4A4038"))


FRIENDS = [
    # ---- Nur Aisyah: teal
    friend(AISYAH, 5, 1.07, play(dict(color="teal", trim="E4F3EC", sleeve=.40, emblem=("leaf", "F6EBD3")), "3F5B73", "teal"), hair=("long", {})),
    friend(AISYAH, 10, 1.37, primary(True, "teal"), hair=("pony", dict(tie="teal"))),
    friend(AISYAH, 15, 1.62, secondary("long", "teal", True), head=("tudung", dict(color="F1EEE6", under="D8D4CA", front=.24, back=.22, pin="2BA6A0"))),
    friend(AISYAH, 18, 1.62, [("trousers", dict(color="4A5F86", leg=.030)), ("shirt", dict(color="F3E7CF", sleeve=.95, long=.055, pockets=0, collared=False, yoke=False, how="tunic")), ("lanyard", dict(color="0F7C66", drop=.05)), SNEAKERS("teal"), ("backpack", dict(color="2F8F8A", trim="F6EBD3"))],
           head=("tudung", dict(color="teal", front=.20, back=.20, pin="F6EBD3"))),
    friend(AISYAH, 21, 1.63, [("skirt", dict(color="E8D9BE", hem=.115, flare=.050, depth=.009)), ("tee", dict(color="F4F1EA", sleeve=.90)), ("coat", dict(color="5C82A8", length=-.005, button=-.02, low=.045, mid=.045, v=.055, lapel="shawl", knobs=0, pockets=("flaps",), width=.040)), SNEAKERS("teal"), ("satchel", dict(color="C39662", side=1))],
           head=("tudung", dict(color="3FA39C", front=.17, back=.20, side=-1))),
    friend(AISYAH, 30, 1.63, [("skirt", dict(color="34495E", hem=.115, flare=.045, depth=.009)), ("shirt", dict(color="teal", sleeve=.40, polo=True, pockets=0, long=.030, collared=False)), ("inner_sleeves", dict(color="F4F1EA")), ("lanyard", dict(color="FFC53D", drop=.05)), FLATS("34495E")],
           head=("tudung", dict(color="1F7F7C", front=.18, back=.20, pin="FFC53D"))),
    friend(AISYAH, 42, 1.63, [("trousers", dict(color="3A4258", leg=.026)), ("shirt", dict(color="F3E9D6", sleeve=.95, long=.075, pockets=0, collared=False, yoke=False, how="tunic")), ("coat", dict(color="2A918C", length=.045, button=-.03, low=.055, mid=.050, v=.055, lapel="shawl", knobs=0, width=.036)), FLATS("6B4A38"), ("satchel", dict(color="8B5E3C", side=1))],
           head=("tudung", dict(color="CFE6DF", under="2A918C", front=.18, back=.20, pin="C9962E")), lines=.45, stout=.12),
    # ---- Wei Jie: orange
    friend(WEI, 5, 1.08, play(dict(color="orange", trim="FBE3BE", sleeve=.40, emblem=("star", "FBF1D8")), "3C5A86", "orange", [("plaster", dict(side=1))]), hair=("boy", {})),
    friend(WEI, 10, 1.38, primary(False, "orange") + [("plaster", dict(side=-1))], hair=("boy", dict(messy=1.2, seed=6))),
    friend(WEI, 15, 1.68, secondary("trousers", "orange"), hair=("boy", dict(messy=1.3, tuft=.9, seed=8))),
    friend(WEI, 18, 1.72, [("tee", dict(color="orange", sleeve=.38, tuck=True)), ("trousers", dict(color="3B4B66", leg=.030)), ("tied_sleeves", dict(color="3B4B66")), ("shoes", dict(kind="boot", color="5B4636", sole="2B2724")), ("watch", dict(strap_="2B2B31"))],
           hair=("boy", dict(messy=1.3, tuft=.8, seed=5)), extras=[("goggles", {})]),
    friend(WEI, 21, 1.73, [("trousers", dict(color="44597D", leg=.018, cuff=("6A80A5", .030))), ("tee", dict(color="F4F1EA", sleeve=.36)), ("coat", dict(color="E58A35", length=.012, button=-.02, low=.055, mid=.055, v=.060, lapel="shawl", knobs=0, pockets=("chest",), sleeve=.60, sleeves_up="F2AE6B", width=.042)), SNEAKERS("orange"), ("satchel", dict(color="4A4C52", side=-1))],
           hair=("boy", dict(messy=1.4, tuft=.8, seed=11))),
    friend(WEI, 30, 1.73, [("shirt", dict(color="orange", sleeve=.40, polo=True, pockets=1, flap=False, tuck=True, collar_color="34425C")), ("trousers", dict(color="3A4256", belt="3A2A22")), ("lanyard", dict(color="34425C", drop=.02)), ("shoes", dict(kind="boot", color="6B4B34", sole="2B2724")), ("watch", dict(strap_="2B2B31"))],
           hair=("boy", dict(messy=1.0, tuft=.6, seed=5))),
    friend(WEI, 42, 1.73, [("shirt", dict(color="D9803A", sleeve=.52, rolled="E9A66C", pockets=1, flap=False, tuck=True)), ("trousers", dict(color="B79E78", belt="5B3B28")), LEATHER("6B4630"), ("watch", dict(strap_="5B3B28"))],
           hair=("boy", dict(messy=.8, tuft=.55, seed=5)), grey=.62, lines=.6, stout=.22),
    # ---- Priya: magenta
    friend(PRIYA, 5, 1.06, play(dict(color="magenta", trim="FBD9E4", sleeve=.40, emblem=("sun", "FFD66B")), "5E4A78", "magenta"), hair=("plait", dict(tie="FFD66B", length=.62, size=.92))),
    friend(PRIYA, 10, 1.39, primary(True, "magenta"), hair=("plait", dict(tie="magenta", length=.80, over=True, size=.95))),
    friend(PRIYA, 15, 1.62, secondary("skirt", "magenta"), hair=("plait", dict(tie="magenta", over=True, length=1.0))),
    friend(PRIYA, 18, 1.64, [("trousers", dict(color="3F527A", leg=.014)), ("shirt", dict(color="magenta", sleeve=.38, long=.005, pockets=0, button="FBD9E4", collar_color="E56C9B")), ("lanyard", dict(color="5E4A78")), SNEAKERS("magenta"), ("backpack", dict(color="5E4A78", trim="F3A6B4"))],
           hair=("plait", dict(tie="FFD66B", over=True, length=1.0))),
    friend(PRIYA, 21, 1.64, [("trousers", dict(color="384869", leg=.012)), ("tee", dict(color="F6EBD3", sleeve=.36)), ("coat", dict(color="magenta", length=.018, button=.00, low=.030, mid=.034, v=.060, lapel="shawl", knobs=2, knob="FBD9E4", width=.030, pockets=())), SNEAKERS("magenta"), ("satchel", dict(color="6D3F6E", side=1))],
           hair=("plait", dict(tie="magenta", over=True, length=1.1))),
    friend(PRIYA, 30, 1.64, [("trousers", dict(color="343C52", leg=.014)), ("tee", dict(color="magenta", sleeve=.36)), ("lanyard", dict(color="5E4A78", drop=.03)), ("coat", dict(color="F1EFEA", length=.165, button=.03, low=.055, mid=.030, v=.062, knobs=2, knob="C9C4B8", pockets=("hip", "chest"), cuff="E4E0D6", gap_=.0095)), FLATS("343C52")],
           hair=("plait", dict(tie="magenta", length=1.0))),
    friend(PRIYA, 42, 1.64, [("trousers", dict(color="3B3448", leg=.014)), ("tee", dict(color="F6EBD3", sleeve=.36)), ("coat", dict(color="B8386C", length=.022, button=.05, v=.052, knobs=1, knob="E0B24A", tris=1300)), FLATS("3B2A34"), ("watch", dict(strap_="C9962E"))],
           hair=("plait", dict(tie="E0B24A", over=True, length=.95)), extras=[("glasses", dict(color="6D3F4E", wide=.092, tall=.080, square=2.2))], grey=.45, lines=.45, stout=.10),
    # ---- Daniel: sky blue
    friend(DANIEL, 5, 1.11, play(dict(color="sky", trim="F4F1EA", sleeve=.40, stripes=[(.545, .024, "F4F1EA"), (.625, .024, "F4F1EA")]), "2F4A6E", "sky"), hair=("curly", {})),
    friend(DANIEL, 10, 1.41, primary(False, "sky"), hair=("curly", dict(seed=9))),
    friend(DANIEL, 15, 1.70, secondary("trousers", "sky"), hair=("curly", dict(seed=4, top=1.35))),
    friend(DANIEL, 18, 1.77, [("trousers", dict(color="4A5568", hem=.47, leg=.024)), ("tee", dict(color="sky", sleeve=.38, trim="F4F1EA", emblem=("bolt", "F4F1EA"))), ("lanyard", dict(color="24406B")), SNEAKERS("sky"), ("socks", dict(color="F4F1EA", height=.150, stripe="sky")), ("backpack", dict(color="24406B", trim="sky"))],
           hair=("curly", dict(seed=5, top=1.45, size=.070))),
    friend(DANIEL, 21, 1.78, [("trousers", dict(color="5A5F6B", leg=.016, cuff=("4A4F5A", .034))), ("hoodie", dict(color="sky", inner="F4F1EA")), SNEAKERS("24406B")], hair=("curly", dict(seed=6, top=1.4, size=.072))),
    friend(DANIEL, 30, 1.78, [("shirt", dict(color="sky", sleeve=.55, rolled="B9DDF2", pockets=1, flap=False, tuck=True)), ("trousers", dict(color="36435A", belt="5B3B28")), LEATHER("5B3B28"), ("watch", dict(strap_="24406B"))], hair=("curly", dict(seed=7, size=.062, thick=.044, top=1.25, count=112))),
    friend(DANIEL, 42, 1.78, [("trousers", dict(color="A99474", belt=None)), ("shirt", dict(color="A9D3EC", sleeve=.95, pockets=0, tuck=False)), ("vest", dict(color="2D4A73", trim="24406B", v=.100, hem=-.004)), LEATHER("6B4630")],
           hair=("curly", dict(seed=8, size=.058, thick=.038, top=1.15, count=120, tris=2450)), beard=("short", {}), grey=.55, lines=.55, stout=.14),
]
ADULTS = [
    dict(name="mr_rahman", display="Mr Rahman", age=38, height=1.72, man=1, stout=.10, skin="B98055", hair_color="241C1A", eye_color="4A2A1A", face=dict(smile=.022, brow_t=1.10, nose_w=1.08), hair=("side", dict(part_az=-30, volume=.95)), beard=("short", {}),
         wear=[("shirt", dict(color="D5E4F0", sleeve=.95, tuck=True, tie=True, pockets=1, flap=False)), ("trousers", dict(color="3C4658", belt="2B2320")), ("tie", dict(color="2F6B4F", stripe="E3B341")), LEATHER("2B2320"), ("watch", {})]),
    dict(name="ms_lee", display="Ms Lee", age=45, height=1.61, man=0, stout=.08, skin="E6B48F", hair_color="2A2321", face=dict(cheek=1.05, brow_arch=.004), lines=.45, hair=("bun", dict(bangs="side", size=.120)), extras=[("glasses", dict(color="7A2F3F", wide=.094, tall=.076, square=2.6))],
         wear=[("skirt", dict(color="3A4258", hem=.350, flare=.020, folds=.5)), ("shirt", dict(color="F6E6C8", sleeve=.95, pockets=0, collared=False)), ("coat", dict(color="7A4B7C", length=.0, button=-.02, low=.045, mid=.045, v=.052, lapel=None, knobs=0, pockets=("hip",))), ("collar_over", {}), FLATS("3A4258")]),
    dict(name="mr_suresh", display="Mr Suresh", age=50, height=1.73, man=1, stout=.40, skin="7E4F33", hair_color="1E1817", eye_color="3E2416", grey=.60, face=dict(brow_t=1.20, nose_w=1.14, cheek=1.10, smile=.020), lines=.8, hair=("side", dict(part_az=36, volume=.90)), moustache={},
         wear=[("shirt", dict(color="D9A441", sleeve=.55, rolled="EBCB85", pockets=1, flap=False, tuck=True)), ("trousers", dict(color="4A4440", belt="2B2320")), ("lanyard", dict(color="2C8FA8", drop=.02)), LEATHER("4A3226")]),
    dict(name="mdm_chua", display="Mdm Chua", age=52, height=1.58, man=0, stout=.22, skin="E2B08A", hair_color="2E2725", grey=.55, face=dict(jaw=1.05, brow_arch=-.002, smile=.019), lines=.8, hair=("bob", dict(length=-.17)),
         wear=[("trousers", dict(color="3E444E", leg=.026)), ("tee", dict(color="F4F1EA", sleeve=.36)), ("shirt", dict(color="4F7086", sleeve=.93, pockets=2, flap=True, ease=.021, button="C9A24B", long=.010)), ("shoes", dict(kind="boot", color="5B4636", sole="2B2724"))]),
    dict(name="prof_ong", display="Prof Ong", age=60, height=1.59, man=0, stout=.14, skin="E8BC98", hair_color="AFA9A2", brow_color="786E66", face=dict(smile=.022, brow_t=.90), lines=1.05, hair=("bob", dict(length=-.25)),
         wear=[("trousers", dict(color="8A8580", leg=.020)), ("tee", dict(color="E88A72", sleeve=.36)), ("coat", dict(color="4C5D7A", length=.020, button=.045, v=.052, knobs=1, knob="C9A24B")), ("brooch", {}), FLATS("4A3B34")]),
    dict(name="mr_singh", display="Mr Singh", age=40, height=1.76, man=1, stout=.12, skin="A8704A", hair_color="1F1A19", eye_color="4A2A1A", face=dict(brow_t=1.15, smile=.024, eye_h=.96), lines=.4, head=("turban", dict(color="navy", inner="orange")), beard=("full", {}),
         wear=[("shirt", dict(color="E9EFF3", sleeve=.95, pockets=0, tuck=True)), ("trousers", dict(color="4A4F5C")), ("vest", dict(color="8DAA7B", zip_=None, pockets=False, v=.125, hem=-.030)), LEATHER("4A3226"), ("watch", dict(strap_="9AA6AE"))]),
    dict(name="mdm_siti", display="Mdm Siti", age=36, height=1.59, man=0, stout=.10, skin="C08A5E", hair_color="2A1E1B", eye_color="5A3520", lip_color="A8433E", face={**AISYAH["face"], "smile": .023, "cheek": 1.05}, lines=.3, head=("tudung", dict(color="EFC4A0", under="B5654A", front=.24, back=.24, pin="C9962E")),
         wear=[("kurung", dict(color="CF7F62", lower="A9583F", trim="F3D9B0", flowers_=("F6EBD3", "F3A6B4", "FFC53D"))), FLATS("7A4636")]),
    dict(name="mr_tan", display="Mr Tan", age=40, height=1.71, man=1, stout=.12, skin="DDA67C", hair_color="2A2220", face={**WEI["face"], "smile": .017}, lines=.55, hair=("boy", dict(messy=.7, tuft=.45, seed=13)),
         wear=[("trousers", dict(color="444A56")), ("tee", dict(color="5B6470", sleeve=.40)), ("vest", dict(color="F2B233", trim="D9962A", v=.040, bands=[(.965, .034, "E6EBED"), (1.085, .034, "E6EBED")])), SNEAKERS("4A4C52"), ("watch", dict(strap_="2B2B31"))]),
    dict(name="ah_ma", display="Ah Ma", age=72, height=1.52, man=0, stout=.30, skin="DDB08A", hair_color="C6C1BA", brow_color="8A7D72", face=dict(smile=.026, cheek=1.12, brow_t=.85, blush=1.4), lines=1.35, hair=("curly", dict(line=[(0, 34), (30, 32), (50, 24), (66, 6), (82, 2), (104, 2), (120, -20), (180, -36)], size=.064, thick=.046, count=110, top=1.12, seed=3)),
         wear=[("trousers", dict(color="5E5068", leg=.022, hem=.105)), ("shirt", dict(color="F1C9BF", sleeve=.56, pockets=0, long=.012, button="C8583A")), ("flowers", dict(colors=("D8437E", "C8583A", "FFC53D"))), FLATS("6B4A38")]),
    # ---- added for the story
    dict(name="mr_yeo", display="Mr Yeo", age=34, height=1.74, man=1, skin="E3AF87", hair_color="2A2321", face=dict(jaw=1.04, brow_t=1.05, smile=.019), hair=("side", dict(part_az=-34, volume=1.12, seed=5)),
         wear=[("shirt", dict(color="9CCBB2", sleeve=.55, rolled="C6E4D5", pockets=1, flap=False, tuck=True)), ("trousers", dict(color="4B5062", belt="3A2A22")), ("lanyard", dict(color="C8583A", drop=.01)), LEATHER("5B3B28"), ("watch", {})]),
    dict(name="dr_farid", display="Dr Farid", age=41, height=1.75, man=1, stout=.10, skin="B27A50", hair_color="231B19", eye_color="4A2A1A", grey=.30, face=dict(brow_t=1.10, nose_w=1.08, smile=.019), lines=.45, hair=("side", dict(part_az=32, volume=1.0, seed=12)), beard=("short", {}), extras=[("glasses", dict(color="2B2B31", wide=.098, tall=.078, square=3.0))],
         wear=[("trousers", dict(color="39435A")), ("tee", dict(color="F1EDE3", sleeve=.36)), ("coat", dict(color="6B7A5E", length=.020, button=.015, v=.056, knobs=2, knob="4A3226")), LEATHER("5B3B28")]),
    dict(name="hui_min", display="Hui Min", age=24, height=1.61, man=0, skin="EBBB97", hair_color="2F2521", face=dict(eye_w=1.04, brow_arch=.003, smile=.018), hair=("bob", dict(length=-.52)),
         wear=[("trousers", dict(color="36435A", leg=.016)), ("shirt", dict(color="F2B09A", sleeve=.95, pockets=0, long=-.006, button="FBE7DD")), FLATS("36435A"), ("satchel", dict(color="2C8FA8", paper="F4F1EA", side=1))]),
    dict(name="arjun", display="Arjun", age=24, height=1.75, man=1, skin="8A5638", hair_color="1F1817", eye_color="3E2416", tired=.75, face=dict(lid=.13, brow_t=1.25, brow_z=-.004, smile=.013), hair=("boy", dict(messy=1.8, tuft=.8, seed=21)),
         wear=[("trousers", dict(color="3A4150", leg=.018)), ("hoodie", dict(color="7D74A8", inner="D9D3E6", cord="D9D3E6")), SNEAKERS("7D74A8")]),
    {**WEI, "name": "xin_yi_5", "display": "Xin Yi", "group": "adults", "age": 5, "height": 1.06, "man": 0, "hair": ("pigtails", dict(tie="orange")),
     "wear": play(dict(color="FFC53D", trim="FBF1D8", sleeve=.40, emblem=("heart", "coral")), "4C8F9A", "orange")},
]
CROWD = [
    dict(name="crowd_haziq", display="Haziq", group="crowd", age=27, height=1.72, man=1, rolls=True, skin="BE885C", hair_color="261D1A", eye_color="4A2A1A", face=dict(smile=.022, brow_t=1.12), hair=("side", dict(part_az=-32, volume=1.10, seed=17)),
         wear=[("trousers", dict(color="46597C", leg=.018)), ("tee", dict(color="E4694F", sleeve=.40, trim="FBF1D8", tris=960)), SNEAKERS("E4694F"), ("wheelchair", {})]),
]
# The ones who fly in, the person who looks after them, and Wei Jie in his airport clothes. Only the browser game has them.
OVERSEAS = [
    dict(name="linh", display="Linh", group="overseas", age=19, height=1.58, man=0, skin="EDC09B", hair_color="231D1C", eye_color="3A241A", lip_color="B0545A", marks=["studs"], face=dict(eye_w=1.03, eye_tilt=4.0, brow_arch=.003, cheek=1.04, smile=.017), hair=("pony", dict(tie="E0B24A", length=1.0, height=34, bangs=True)),
         wear=[("trousers", dict(color="3D4A63", leg=.018)), ("tee", dict(color="F6EBD3", sleeve=.36)), ("coat", dict(color="4F9F88", length=.030, button=.00, low=.030, mid=.034, v=.060, lapel="shawl", knobs=2, knob="F6EBD3", width=.030, pockets=("hip",))), SNEAKERS("E0B24A"), ("backpack", dict(color="E0A63C", trim="F6EBD3"))]),
    dict(name="bima", display="Bima", group="overseas", age=19, height=1.71, man=1, skin="A9764C", hair_color="1E1817", eye_color="3E2416", face=dict(brow_t=1.14, nose_w=1.10, smile=.024, ear=1.06), hair=("boy", dict(messy=1.45, tuft=.9, seed=31)),
         wear=[("trousers", dict(color="4B4238", leg=.018)), ("tee", dict(color="F4EFE4", sleeve=.36)), ("shirt", dict(color="6B3F2B", sleeve=.52, pockets=0, long=.010, button="E8CF9B")), ("flowers", dict(colors=("E8CF9B", "D09A4C", "F1E3C2"), count=22, size=.0165)), SNEAKERS("6B3F2B"), ("backpack", dict(color="39506B", trim="E8CF9B"))]),
    dict(name="ms_pereira", display="Ms Pereira", group="overseas", age=49, height=1.63, man=0, stout=.16, skin="CF9A71", hair_color="4A352B", eye_color="5A4326", grey=.35, face=dict(smile=.024, cheek=1.06, brow_arch=.004), lines=.6, hair=("curly", dict(line=[(0, 34), (30, 32), (50, 24), (66, 4), (82, -4), (104, -6), (120, -24), (180, -40)], size=.066, thick=.050, count=112, top=1.16, seed=14)), extras=[("glasses", dict(color="2C8FA8", wide=.096, tall=.080, square=2.3))],
         wear=[("trousers", dict(color="F1E7D3", leg=.026)), ("tee", dict(color="F6EBD3", sleeve=.36)), ("coat", dict(color="D9694F", length=.030, button=.03, low=.045, mid=.045, v=.056, lapel=None, knobs=1, knob="F6EBD3", pockets=("hip",))), ("lanyard", dict(color="2C8FA8", drop=.02)), FLATS("7A4636"), ("watch", dict(strap_="7A4636"))]),
    {**WEI, "name": "wei_jie_crew", "display": "Wei Jie", "group": "overseas", "age": 21, "height": 1.73, "man": 1, "hair": ("boy", dict(messy=.8, tuft=.5, seed=13)),
     "wear": [("trousers", dict(color="39435A", leg=.020)), ("tee", dict(color="E9EDEE", sleeve=.40)), ("vest", dict(color="F28A2E", trim="D8742A", v=.040, bands=[(.965, .034, "E6EBED"), (1.085, .034, "E6EBED")])), ("lanyard", dict(color="24406B", drop=.01)), ("shoes", dict(kind="boot", color="3A3430", sole="1E1B1A"))]},
]
CAST = [GOH, CAP_A, CAP_B, *FRIENDS, *ADULTS, *CROWD, *OVERSEAS]
WARDROBE = dict(tee=tee, trousers=trousers, apron=apron, shoes=shoes, socks=socks, plaster=plaster, skirt=skirt, shirt=shirt, inner_sleeves=inner_sleeves, pin=pin, coat=coat, vest=vest, pinafore=pinafore, kurung=kurung,
                lanyard=lanyard, backpack=backpack, satchel=satchel, tie=tie, hoodie=hoodie, tied_sleeves=tied_sleeves, watch=watch, flowers=flowers, brooch=brooch, wheelchair=wheelchair, collar_over=collar_over)
HAIR = dict(bob=hair_bob, boy=hair_boy, curly=hair_curly, plait=hair_plait, side=hair_side, pony=hair_pony, pigtails=hair_pigtails, bun=hair_bun, long=hair_long)
HEADWEAR = dict(tudung=tudung, cap_captain=cap_captain, turban=turban)


def dress(who):
    """Build every part of one person, still as separate pieces."""
    b = Body(who)
    look = Look(b)
    if who.get("head", ("",))[0] == "tudung":
        b.F["ear"] *= .35                           # tucked away under the scarf
    down = 0.0
    for name, k in who["wear"]:
        r = WARDROBE[name](look, **k)
        if name in ("shoes", "socks"):
            down = max(down, r - .018)
    down = down or b.z["ankle"] * 1.1
    hidden = None                                   # field of whatever covers the scalp
    if "hair" in who:
        hair, hidden = HAIR[who["hair"][0]](b, **who["hair"][1])
        for p in hair:
            look.add(p, weights=getattr(p, "how", None) or "head")
    if "head" in who:
        name, k = who["head"]
        if name in ("tudung", "turban"):
            parts, hidden = HEADWEAR[name](look, **k)
            for p in parts:
                look.add(p, weights=p.how)
        else:
            HEADWEAR[name](look, hidden, **k)
    below = lambda P: np.minimum(-look.hole(P) - .013, b.z["neck"] + .03 - P[:, 2])          # chest and shoulders no opening ever shows
    look.add(head_skin(b, hide=lambda P: -hidden(P) - .007, collar=below), skin=True, weights="neck")
    for name, k in who.get("extras", []):
        look.add(glasses(b, up=hidden, color="E8A33C", wide=.1, lens="CFE3E8", **k) if name == "goggles" else glasses(b, **k), weights="head")
    ink = mix(b.hair, "9A948E", .8 * who.get("grey", 0))
    if "beard" in who:
        look.add(beard(b, ink, who["beard"][0], **who["beard"][1]), weights="head")
    if "moustache" in who:
        look.add(moustache(b, mix(b.hair, "9A948E", .35 * who.get("grey", 0)), **who["moustache"]), weights="head")
    features = eyes(b) + brows(b) + mouth(b) + (lines(b, who["lines"]) if "lines" in who else []) + [q for m in who.get("marks", []) for q in marks(b, m)]
    for p in features:
        p.tag[:] = FEATURE
    look.add(features, weights="head")
    arms(look)
    legs(look, down)
    look.finish()
    return look


class Person:
    """A finished person: one skinned mesh, bones and clips."""

    BUDGET = 11900                         # triangles

    def __init__(self, who):
        self.who = who = dict(who)
        for _ in range(4):
            look = dress(who)
            n = sum(p.tris() for p in look.parts)
            if n <= self.BUDGET:
                break
            kit.THRIFT *= 1 - 1.3 * (n - self.BUDGET + 60) / n
        kit.THRIFT = 1.0
        self.b, self.parts = look.b, look.parts
        self.rig = moves.Rig(self.b)
        for p in self.parts:
            p.W = moves.weights(self.rig, p.V, getattr(p, "how", None))
        self.mesh = merge(self.parts)
        who["_front"], who["_skirted"] = self.outline(), look.skirted
        self.clips = moves.clips_for(self.rig, who, self.clearance())

    def outline(self):
        """How far the clothes reach forward at each height, measured on the finished parts."""
        V = np.vstack([p.V for p in self.parts if getattr(p, "how", None) not in ("arm", "head", "foot", "chest", "bag", "root")])
        V = V[np.abs(V[:, 0]) < .09 * self.b.H / 1.6]
        z = np.linspace(self.b.z["crotch"], self.b.z["neck"], 16)
        f = np.array([max([-v for v in V[np.abs(V[:, 2] - a) < .035, 1]] or [0.1]) for a in z])
        return lambda h: float(np.interp(h, z, f))

    def clearance(self):
        """The angle at which a hanging arm just misses the clothes."""
        b = self.b
        V = np.vstack([p.V for p in self.parts if getattr(p, "how", None) not in ("arm", "head", "foot", "plait", "chest", "bag", "root")])
        V = V * np.where(V[:, :1] < 0, (-1.0, 1, 1), (1.0, 1, 1))
        s_, r_ = arm_s(b, V)
        sleeve = (r_ < .095 * b.H / 1.6) & (s_ > .30 * b.arm_l["upper"])                 # cloth on the arm itself, which moves with it
        body = ~sleeve & ((V[:, 2] <= b.z["shoulder"] - .22 * b.H) | (V[:, 0] < b.g["chest_w"] + .03))
        x, B, best = V[body, 0], V[body], 5.0
        L = b.arm_l["upper"] + b.arm_l["fore"] + b.arm_l["hand"]
        for s in np.linspace(.56 * L, .97 * L, 8):         # from the elbow down: a sleeve may rest against the ribs
            r = np.interp(s, [0, b.arm_l["upper"], b.arm_l["upper"] + b.arm_l["fore"], L], [b.g["arm"] + .010, b.g["elbow"] + .006, b.g["wrist"] + .006, b.g["wrist"]])
            here = sleeve & (np.abs(s_ - s) < .02)
            r = max(r, float(np.percentile(r_[here], 80))) if here.any() else r
            z = b.J["shoulder"][2] - s * .985
            near = (np.abs(B[:, 2] - z) < .035) & (np.abs(B[:, 1] + .01) < .075)
            if near.any():
                best = max(best, math.degrees(math.asin(np.clip((x[near].max() + r + .006 - b.J["shoulder"][0]) / s, 0, .5))))
        return min(best, 22.0)

    def posed(self, clip, i, V=None, name="pose"):
        """A plain mesh object frozen at frame i of a clip, for pictures."""
        c, m = clip, self.mesh
        o = kit.merge([m])
        V = m.V if V is None else V
        idx = m.T.ravel()
        P, N = moves.skin(self.rig, m.W[idx], V[idx], c["R"], c["H"], i, m.N.reshape(-1, 3))
        o.V, o.T = P, np.arange(len(P)).reshape(-1, 3)
        o.N = N.reshape(-1, 3, 3)
        return kit.to_object(o, name)

    def pokes(self, per_clip=5, deep=.004):
        """Look for skin coming through what covers it, in every clip. Returns the worst cases as text."""
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        skin = [p for p in self.parts if getattr(p, "order", 0) < 0]
        cloth = [p for p in self.parts if getattr(p, "order", 0) >= 0 and getattr(p, "how", None) not in ("head", "foot", "root") and len(p.T) > 150]
        if not skin or not cloth:
            return []
        S, C = merge(skin), merge(cloth)
        a = np.cross(C.V[C.T[:, 1]] - C.V[C.T[:, 0]], C.V[C.T[:, 2]] - C.V[C.T[:, 0]])
        T = np.where((np.einsum("ij,ij->i", a, C.N[:, 0]) < 0)[:, None], C.T[:, ::-1], C.T).tolist()
        # skin that slides out of a neck or sleeve opening isn't a fault: leave out cloth close to an edge
        e = np.sort(np.concatenate([C.T[:, [0, 1]], C.T[:, [1, 2]], C.T[:, [2, 0]]]), 1)
        e, times = np.unique(e, axis=0, return_counts=True)
        rim = C.V[np.unique(e[times == 1])]
        near = np.array([((rim - v) ** 2).sum(1).min() < .032 ** 2 for v in C.V])[C.T].any(1) if len(rim) else np.zeros(len(T), bool)

        def outside(V, W):
            tree, out = BVHTree.FromPolygons(W.tolist(), T), np.full(len(V), np.nan)
            for i, v in enumerate(V):
                at, n, j, _ = tree.find_nearest(Vector(v), .05)
                if at is not None and not near[j]:
                    out[i] = (Vector(v) - at).dot(n)
            return out
        covered = np.nonzero(outside(S.V, C.V) < -.0005)[0]
        worst = []
        for name, c in self.clips.make().items():
            for i in np.unique(np.linspace(0, c["n"] - 1, per_clip + 1).astype(int)[:-1]):
                d = outside(moves.skin(self.rig, S.W[covered], S.V[covered], c["R"], c["H"], i), moves.skin(self.rig, C.W, C.V, c["R"], c["H"], i))
                bad = np.nonzero(d > deep)[0]
                if len(bad):
                    j = bad[np.argmax(d[bad])]
                    at = S.V[covered[j]]
                    worst.append((len(bad), f"{name}:{i} {len(bad)} points, worst {d[j] * 1000:.0f} mm, at rest ({at[0]:.2f}, {at[1]:.2f}, {at[2]:.2f})"))
        return [t for _, t in sorted(worst, reverse=True)]

    def facts(self, path):
        """What people.json says about this file."""
        c, w = self.clips, self.who
        d = dict(file=path.name, name=w["name"], display=w["display"], age=w["age"], height=round(self.b.H, 3), group=w.get("group", "adults"), triangles=self.mesh.tris(), kilobytes=round(path.stat().st_size / 1024),
                 walk_speed=round(float(c.speeds["walk"]), 3), run_speed=round(float(c.speeds["run"]), 3), seat_height=round(float(c.seat_height), 3), table_height=round(float(c.table), 3), ball=round(float(moves.mag(self.rig.J["ball"] - self.rig.J["ankle"])), 3),
                 clips={k: round((v["n"] - 1) / moves.FPS, 3) for k, v in self.done.items()}, once=[k for k in ("wave", "cheer", "point") if k in self.done])
        if hasattr(c, "wheel"):
            d["steering_wheel"] = dict(centre=[round(float(v), 3) for v in c.wheel["at"]], radius=round(float(c.wheel["radius"]), 3), tilt=c.wheel["tilt"])
        if w.get("rolls"):
            d["wheelchair"] = True
        return d

    def shadows(self, o):
        """Bake ambient occlusion. Someone in a wheelchair is baked sitting in it, not standing through it."""
        far = .32 * self.b.H / 1.6
        if not self.who.get("rolls"):
            ll.bake_ao(o, distance=far, samples=32)
        else:
            q = self.posed(self.done["idle"], 0, name="bake")
            ll.bake_ao(q, distance=far, samples=32)
            a, c = [np.empty(len(x.data.loops) * 4, np.float32) for x in (q, o)]
            q.data.color_attributes["Color"].data.foreach_get("color", a)
            o.data.color_attributes["Color"].data.foreach_get("color", c)
            c[3::4] = a[3::4]
            o.data.color_attributes["Color"].data.foreach_set("color", c)
            bpy.data.objects.remove(q, do_unlink=True)
        settle_ao(o, self.mesh)

    def export(self):
        """Bake, rig, key and write Art/people/SK_<name>.glb."""
        name = "SK_" + self.who["name"]
        self.done = self.clips.make()
        o = kit.to_object(self.mesh, name)
        self.shadows(o)
        arm = self.rig.build(name + "_rig")
        attach(o, arm, self.mesh, KEYS, kit.BONES)
        for k, c in self.done.items():
            add_action(arm, k, {b: q for b, q in c["q"].items()}, {"pelvis": c["loc"]}, 1 if k in FAST else 2)
        path = write_glb(o, arm, name)
        print("EXPORT", path.name, self.mesh.tris(), "triangles", round(path.stat().st_size / 1024), "KB", flush=True)
        return o, arm, path


# ================================================================ Kaki

class Kaki:
    """The companion: a small floating robot in the shape of a smooth-coated otter. A toy, not a drone and not an animal."""

    KEYS = ["blink", "happy", "curious", "worried"]
    PARENT = {"body": "root", "head": "body", "ear_l": "head", "ear_r": "head", "paw_l": "body", "paw_r": "body", "tail_01": "body", "tail_02": "tail_01"}
    BONES = ["root", "body", "head", "ear_l", "ear_r", "paw_l", "paw_r", "tail_01", "tail_02"]
    HEAD, NECK = V3(0, -.100, .292), V3(0, -.050, .226)
    TAIL = np.array([(0, .070, .128, .062, .056), (0, .112, .106, .046, .038), (0, .158, .090, .043, .025), (0, .205, .086, .049, .019), (0, .243, .093, .044, .015), (0, .268, .102, .026, .010)])

    def __init__(self):
        self.ends = {"root": (V3(0, 0, 0), V3(0, 0, .06)), "body": (V3(0, .022, .165), V3(0, -.045, .222)), "head": (self.NECK, V3(0, -.075, .360)), "tail_01": (V3(0, .098, .112), V3(0, .180, .088)), "tail_02": (V3(0, .180, .088), V3(0, .278, .108))}
        for s, m in (("l", 1), ("r", -1)):
            self.ends["ear_" + s] = (V3(m * .068, -.078, .334), V3(m * .088, -.076, .354))
            self.ends["paw_" + s] = (V3(m * .050, -.064, .206), V3(m * .040, -.118, .172))
        self.head_ = {k: self.ends[k][0] for k in self.BONES}
        self.R0 = {}
        for k in self.BONES:
            y = unit(self.ends[k][1] - self.ends[k][0])
            f = V3(0, -1, 0) if abs(y[1]) < .8 else V3(0, 0, 1)
            z = unit(f - y * (f @ y))
            self.R0[k] = np.stack([np.cross(y, z), y, z], 1)
        self.parts = []
        self.model()
        self.mesh = merge(self.parts)

    # -- the look

    def head_f(self, P):
        q = P - self.HEAD
        d = ellipsoid(q, (0, .004, .004), (.094, .080, .074))
        d = smin(d, ellipsoid(q, (0, -.006, -.020), (.090, .072, .054)), .03)          # full cheeks
        return d

    def muzzle(self, P):
        q = P - self.HEAD
        q = q * (1, 1, 1)
        q[:, 0] = np.abs(q[:, 0])
        return smin(ellipsoid(q, (.017, -.076, -.036), (.026, .020, .018)), ellipsoid(q, (0, -.070, -.046), (.026, .018, .016)), .012)

    def body_f(self, P):
        d = capsule(P, V3(0, -.038, .208), V3(0, .058, .140), .066, .073)
        d = smin(d, ellipsoid(P, (0, -.012, .166), (.074, .080, .066)), .04)
        t = curve(self.TAIL, 60)
        c = t[:, :3]
        d2 = (P * P).sum(1)[:, None] - 2 * (P @ c.T) + (c * c).sum(1)
        w = np.exp((d2.min(1)[:, None] - d2) / (2 * .012 ** 2))         # a soft choice of the nearest point keeps the back smooth
        w /= w.sum(1)[:, None]
        q, r = P - w @ c, w @ t[:, 3:]
        T = unit(w @ unit(np.gradient(c, axis=0)))
        U = np.cross(T, V3(1, 0, 0))
        a, z, l = q[:, 0], np.einsum("ij,ij->i", q, U), np.einsum("ij,ij->i", q, T)
        k0 = np.sqrt((a / r[:, 0]) ** 2 + (z / r[:, 1]) ** 2 + (l / r[:, 1]) ** 2) + 1e-6
        k1 = np.sqrt((a / r[:, 0] ** 2) ** 2 + (z / r[:, 1] ** 2) ** 2 + (l / r[:, 1] ** 2) ** 2) + 1e-6
        return smin(d, k0 * (k0 - 1) / k1, .050)

    def on_face(self, x, z, lift, f=None):
        x, z, lift = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float), np.asarray(lift, float))
        o = self.HEAD + np.stack([x, np.full(x.shape, -.16), z], -1).reshape(-1, 3)
        f = f or self.head_f
        P = hit(f, o, (0, 1, 0), far=.3, n=60)
        return (P + unit(kit.gradient(f, P)) * lift.reshape(-1, 1)).reshape(*x.shape, 3)

    def add(self, p, bone=None, W=None):
        p.W = np.zeros((len(p.V), len(self.BONES)))
        if W is None:
            p.W[:, self.BONES.index(bone)] = 1
        else:
            for k, v in W.items():
                p.W[:, self.BONES.index(k)] = v
        self.parts.append(p)
        return p

    def shell(self, p, g, groove=.0016, width=.0011):
        """Two tones with a fine moulded seam between them: cream where g < 0, green elsewhere."""
        cream, green = "loop_cream", "loop_green"
        p.cut(g)
        for w in (width, -width):
            p.cut(lambda P: g(P) - w)
        n = unit(kit.gradient(p.f, p.V))
        d = np.abs(g(p.V)) < width * .4

        def tone(P, N):
            up = np.clip(N[:, 2] * .5 + .5, 0, 1)[:, None]
            a = np.where((g(P) < 0)[:, None], np.array(rgb(cream)), np.array(rgb(green)))
            lo, hi = np.where((g(P) < 0)[:, None], np.array(mix(cream, "C99A6A", .35)), np.array(mix(green, "04241F", .45))), np.where((g(P) < 0)[:, None], np.array(mix(cream, "FFFFFF", .3)), np.array(mix(green, "7FD8BF", .28)))
            return a + (lo - a) * (1 - up) ** 2 * .7 + (hi - a) * up ** 3 * .6
        p.shade()
        mid = p.middle()
        p.C[:] = tone(np.repeat(mid, 3, 0), p.N.reshape(-1, 3)).reshape(-1, 3, 3)
        seam = np.abs(g(mid)) < width
        p.C[seam] = rgb(mix(green, "04241F", .72))
        p.V[d] -= n[d] * (groove * step(.215, .150, p.V[d][:, 1]))[:, None]          # no groove along the thin edge of the tail
        p.f = None
        return p

    def model(self):
        gloss = "LL_Gloss"
        # the head: cream face, green hood
        def hood(P):
            q = P - self.HEAD
            return .62 * (mag(np.stack([q[:, 0] * .72, (q[:, 1] + .100) * .86, (q[:, 2] + .040) * 1.0], 1)) - .0925)
        lo, hi = self.HEAD - .115, self.HEAD + .115
        near = lambda g: lambda P: .30 + .60 * np.exp(-(g(P) / .008) ** 2)
        p = sculpt(self.head_f, lo, hi, .0040, 1250, near(hood), .0008, gloss)
        self.add(self.shell(p, hood), "head")
        m = sculpt(self.muzzle, self.HEAD + V3(-.05, -.105, -.068), self.HEAD + V3(.05, -.040, -.010), .0028, 420, None, .0004, gloss)
        m.keep(~(self.head_f(m.V) < -.004)[m.T].all(1))
        self.add(m.paint(lambda P, N: np.array([mix("loop_cream", "FFFFFF", .25 * v) for v in np.clip(N[:, 2] * .5 + .5, 0, 1)])), "head")
        both_ = lambda P: np.minimum(self.head_f(P), self.muzzle(P))
        # nose, and the little line under it
        self.add(ellipsoid_part(self.HEAD + V3(0, -.0935, -.0255), (.0115, .0075, .0078), 12, 7, gloss).paint("2A2422"), "head")
        line = self.on_face([0, 0, 0], [-.036, -.042, -.047], .0004, both_)
        self.add(tube(line, .0011, 5, gloss).paint("5B4A40"), "head")
        for s in (-1, 1):
            sm = self.on_face(s * np.array([0, .008, .017, .024]), np.array([-.047, -.0525, -.0515, -.0455]), .0004, both_)
            self.add(tube(sm, .0011, 5, gloss).paint("5B4A40"), "head")
            for x, z in ((.024, -.034), (.031, -.040), (.024, -.043)):
                q = self.on_face([s * x], [z], .0002, both_)[0]
                self.add(disc(q, unit(kit.gradient(both_, q[None]))[0], .0014, .0006, 6, gloss).paint("8A7460"), "head")
        # the face screen
        n, r2 = 32, kit.ring(32, 1, 1, 2.9)
        rows, cols = [], []
        scr, rim = np.array(rgb("16262B")), np.array(rgb("0B5A4A"))
        for k, l, c in ((0, .0030, scr), (.35, .0030, scr), (.70, .0030, scr), (.90, .0028, scr), (.945, .0024, scr), (.945, .0026, rim), (.99, .0032, rim), (1.03, .0022, rim), (1.055, -.0010, rim)):
            rows.append(self.on_face(r2[:, 0] * .066 * k, .012 + r2[:, 1] * .0345 * k, l))
            glow = c + (np.array(rgb("2F6470")) - c) * (step(-.2, 1, r2[:, 1]) * k * .5)[:, None] if c is scr else np.tile(c, (n, 1))
            cols.append(glow)
        self.add(grid(rows, wrap=True, mat=gloss, C=cols).outward(FRONT).crease(50), "head")
        self.eyes()
        # ears
        for s, k in ((1, "ear_l"), (-1, "ear_r")):
            a, z = self.ends[k]
            c, d = a * .42 + z * .58, unit(z - a)
            R = np.stack([np.cross(d, V3(0, -1, 0)), unit(V3(0, -1, 0) - d * (d @ V3(0, -1, 0))), d], 1)
            f = lambda P: smax(ellipsoid(P, c, (.0185, .0105, .0185), R), -ellipsoid(P, c + R @ V3(0, .0110, .001), (.0115, .0062, .0115), R), .003)
            e = sculpt(f, c - .030, c + .030, .0024, 230, None, .0004, gloss)
            e.cut(lambda P: mag((P - c) @ R * (1, 0, 1)) - .0112)
            inner = e.side(lambda P: mag((P - c) @ R * (1, 0, 1)) - .0112) & ((e.middle() - c) @ R[:, 1] > .002)
            e.shade().paint("loop_green").paint("F3C9A8", inner)
            self.add(e, k)
        # body and tail: green back, cream front
        def back(P):
            b = P[:, 2] - .152 + .62 * (P[:, 1] + .02)
            t = P[:, 2] - np.interp(P[:, 1], [.07, .115, .165, .215, .255, .29], [.122, .097, .083, .083, .095, .106])
            return -(.72 * (b + (t - b) * step(.06, .125, P[:, 1])))
        p = sculpt(self.body_f, V3(-.095, -.125, .045), V3(.095, .300, .290), .0042, 1700, near(back), .0008, gloss, smooth=5)
        p.keep(~(self.head_f(p.V) < -.010)[p.T].all(1))
        self.shell(p, lambda P: -back(P))
        y = p.V[:, 1]
        t1, t2 = step(.070, .130, y), step(.150, .212, y)
        self.add(p, W=dict(body=1 - t1, tail_01=t1 * (1 - t2), tail_02=t2))
        # paws, tucked in front, and small feet
        for s, k in ((1, "paw_l"), (-1, "paw_r")):
            a, z = self.ends[k]
            f = lambda P: smin(capsule(P, a, z, .0165, .0150), ellipsoid(P, z + V3(0, -.003, -.002), (.0170, .0175, .0135)), .01)
            p = sculpt(f, np.minimum(a, z) - .032, np.maximum(a, z) + .032, .0030, 300, None, .0004, gloss)
            wrist = lambda P: (P - (a + (z - a) * .50)) @ unit(z - a)
            self.add(self.shell(p, lambda P: -wrist(P), .0008, .0008), k)
            f = lambda P: smin(ellipsoid(P, (s * .044, .046, .078), (.0205, .0270, .0140)), capsule(P, V3(s * .044, .050, .110), V3(s * .044, .048, .084), .018, .014), .012)
            p = sculpt(f, V3(s * .044 - .035, .005, .050), V3(s * .044 + .035, .088, .135), .0032, 190, None, .0004, gloss)
            self.add(p.paint(lambda P, N: np.array([mix("loop_green", "7FD8BF", .22 * v) for v in np.clip(N[:, 2], 0, 1)])), "body")
        # the cord and the bell
        t = np.arange(24) * math.tau / 24
        ax = unit(V3(0, -.42, .90))
        u, v = V3(1, 0, 0), np.cross(ax, V3(1, 0, 0))
        c = V3(0, -.050, .232)
        d = np.cos(t)[:, None] * u + np.sin(t)[:, None] * v
        near = hit(lambda P: np.minimum(self.body_f(P), self.head_f(P)), c + d * .14, -d, far=.13, n=60)
        r = mag(near - c)
        r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1) + r) / 3) + .0022
        ringp = c + d * r[:, None]
        self.add(tube(np.vstack([ringp, ringp[:1]]), .0034, 6, "LL_Cloth", ends=False).paint("A8482F"), "body")
        i = int(np.argmin(ringp[:, 1] + ringp[:, 2] * .8))
        b = ringp[i] + V3(0, -.010, -.020)
        self.add(bell(b, V3(0, -1, .1), V3(0, .10, 1), .0175, sides=14), "body")
        # a soft light underneath, where it floats
        o = hit(self.body_f, np.array([[0, .006, .02]]), (0, 0, 1), far=.2)[0]
        g = unit(kit.gradient(self.body_f, o[None]))[0]
        a, w = unit(np.cross(g, V3(1, 0, 0))), V3(1, 0, 0)
        e = kit.ring(18)
        rows = [hit(self.body_f, o + g * .03 + (e[:, :1] * w + e[:, 1:] * a) * r, -g, far=.06) + g * l for r, l in ((.0, .0016), (.011, .0016), (.0135, -.0008))]
        self.add(grid(rows, wrap=True, mat="LL_Emit").outward(g).paint("BFF3DC"), "body")

    def eyes(self):
        t = np.arange(20) * math.tau / 20
        for s in (1, -1):
            def make(state):
                rows, cols = [], []
                for k in (0, .45, .82, 1.0):
                    u, v = k * np.cos(t), k * np.sin(t)
                    x, z = .0118 * u, .0172 * v
                    if state == "blink":
                        x, z = .0135 * u, .0016 * v - .003
                    if state == "happy":
                        x, z = .0150 * u, .0150 * (1 - (u * .98) ** 2) - .0085 + .0030 * v
                    if state == "curious":
                        big = 1.22 if s > 0 else .98
                        x, z = .0122 * u * big, .0172 * v * big + (.0050 if s > 0 else -.0005)
                    if state == "worried":         # smaller, with the inner corners raised
                        x, z = .0112 * u, .0125 * v * (1 - .30 * step(-.2, 1, v)) - s * u * .0040 * step(-1, 1, v) - .0035
                    rows.append(self.on_face(s * .0265 + x, .0125 + z, .0036 if k < 1 else .0030))
                    cols.append(np.tile(np.array(rgb("C9FBE6")) * (1 - .45 * k ** 3) + np.array(rgb("5FDDB8")) * .45 * k ** 3, (20, 1)))
                return grid(rows, wrap=True, mat="LL_Emit", C=cols, drop=False).outward(FRONT)
            self.add(states(make, self.KEYS), "head")

    # -- the bones and the moves

    def rig(self):
        from mathutils import Matrix
        arm = bpy.data.armatures.new("SK_kaki_rig")
        o = bpy.data.objects.new("SK_kaki_rig", arm)
        bpy.context.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        for k in self.BONES:
            e = arm.edit_bones.new(k)
            a, z = self.ends[k]
            e.head, e.tail = a, z
            m = Matrix.Identity(4)
            for i in range(3):
                for j in range(3):
                    m[i][j] = self.R0[k][i, j]
            m.translation = a
            e.matrix = m
            e.length = float(mag(z - a))
            if k in self.PARENT:
                e.parent = arm.edit_bones[self.PARENT[k]]
        bpy.ops.object.mode_set(mode="OBJECT")
        for p in o.pose.bones:
            p.rotation_mode = "QUATERNION"
        return o

    def clip(self, name):
        """Rotations (pitch forward, roll left, yaw left) and the body's movement, as functions of time."""
        W, tau = moves.wave_, math.tau
        T = dict(hover=3.2, happy=1.6, think=4.0, talk=2.4, alert=1.4, sleep=5.0)[name]
        n = int(round(T * moves.FPS))
        T = n / moves.FPS
        t = np.arange(n + 1) / moves.FPS
        a = lambda k=1, lag=0.0: W(t, T, k, lag)
        o = 0 * t
        K = lambda *r: moves.keys(t, *[(x * T, v) for x, v in r], T=T)
        r = {k: (o, o, o) for k in self.BONES[1:]}
        at = np.stack([o, o, o], 1)
        paddle = lambda s, amt, k=1, lag=0.0: (amt * a(k, lag + (.0 if s > 0 else .5)), o, o)
        if name == "hover":
            at = np.stack([.006 * a(1, .1), .004 * a(1, .3), .014 * a()], 1)
            r["body"] = (2.5 * a(1, .22), 2.0 * a(1, .10), 2.5 * a(1, .35))
            r["head"] = (-2.5 * a(1, .30), K((0, 0), (.3, 5), (.6, -4)), K((0, 0), (.25, 9), (.45, 7), (.70, -9), (.88, -5)))
            for s, k in ((1, "l"), (-1, "r")):
                r["paw_" + k] = (7 * a(1, .15 + .06 * s), o, 3 * a(1, .2) * s)
                r["ear_" + k] = (o, K((0, 0), (.50, 0), (.54, -16 * s), (.60, 3 * s), (.66, 0)), o)
            r["tail_01"], r["tail_02"] = (8 * a(1, .32), o, 6 * a(1, .15)), (13 * a(1, .47), o, 10 * a(1, .28))
        if name == "happy":
            hop = np.abs(np.sin(tau * t / T))
            at = np.stack([.018 * a(1, .02), o, .046 * hop - .004], 1)
            r["body"] = (-9 + 5 * a(2, .1), 15 * a(1, .02), 9 * a(1, .2))
            r["head"] = (-7 + 6 * a(2, .28), -13 * a(1, .10), -7 * a(1, .22))
            for s, k in ((1, "l"), (-1, "r")):
                r["paw_" + k] = (-62 + 26 * a(2, .12 + .1 * s), 14 * s + 0 * t, -16 * s + 0 * t)
                r["ear_" + k] = (o, 13 * a(2, .22) * s, o)
            r["tail_01"], r["tail_02"] = (-6 + 6 * a(2, .2), o, 22 * a(2, .05)), (-6 + 8 * a(2, .35), o, 32 * a(2, .17))
        if name == "think":
            at = np.stack([.005 * a(1, .2), o, .008 * a()], 1)
            r["body"] = (-7 + 1.5 * a(1, .2), -4 + 1.5 * a(), 5 + 0 * t)
            r["head"] = (K((0, -8), (.35, -13), (.6, 1), (.8, -4)), K((0, -13), (.4, -16), (.7, -8)), K((0, 10), (.35, 15), (.62, -7), (.82, 4)))
            tap = K((0, 0), (.44, 0), (.50, 1), (.56, 0), (.62, 1), (.68, 0))
            r["paw_r"] = (-66 - 9 * tap, o, 20 + 0 * t)
            r["paw_l"] = (-16 + 3 * a(1, .2), o, 14 + 0 * t)
            r["ear_l"], r["ear_r"] = (o, 5 * a(1, .3), o), (o, 14 + 4 * a(1, .2), o)
            r["tail_01"], r["tail_02"] = (-10 + 3 * a(1, .3), o, 9 * a(1, .1)), (-22 + 6 * a(1, .45), o, 20 * a(1, .25))
        if name == "talk":
            nod = K((0, 0), (.10, 9), (.20, -3), (.34, 7), (.46, -2), (.62, 8), (.74, -4), (.88, 2))
            at = np.stack([.006 * a(1, .1), -.004 * nod / 9, .009 * a(2, .1)], 1)
            r["body"] = (-5 + 2 * a(2, .1), 3.5 * a(), 5 * a(1, .15))
            r["head"] = (nod - 2, K((0, 5), (.3, -5), (.65, 6)), 7 * a(1, .3))
            r["paw_l"], r["paw_r"] = (-30 + 20 * a(2, .1), o, -10 * a(1, .1)), (-26 - 22 * a(1, .3), o, 12 * a(2, .2))
            r["ear_l"], r["ear_r"] = (o, 6 * a(2, .1), o), (o, -6 * a(2, .1), o)
            r["tail_01"], r["tail_02"] = (5 * a(2, .3), o, 9 * a(1, .1)), (8 * a(2, .45), o, 15 * a(1, .25))
        if name == "alert":
            at = np.stack([o, -.014 + .004 * a(2, .1), .020 + .011 * np.abs(a(1, .0))], 1)
            r["body"] = (-19 + 3 * a(2, .1), 2 * a(), 3 * a(1, .1))
            r["head"] = (15 + 3 * a(2, .22), 2 * a(1, .2), K((0, 0), (.22, 8), (.5, 0), (.72, -8)))
            for s, k in ((1, "l"), (-1, "r")):
                r["ear_" + k] = (-12 + 0 * t, -10 * s + 7 * a(4) * s, o)
            r["paw_r"] = (-88 + 12 * a(4, .1), o, 6 + 0 * t)
            r["paw_l"] = (-20 + 6 * a(2), o, o)
            r["tail_01"], r["tail_02"] = (-24 + 3 * a(2, .2), o, 7 * a(2)), (-20 + 5 * a(2, .35), o, 11 * a(2, .15))
        if name == "sleep":            # otters sleep floating on their backs
            br = a(1, .0)
            at = np.stack([.008 * a(1, .25), .010 + .003 * br, .012 + .010 * br], 1)
            r["body"] = (-98 + 2.5 * br, 4 * a(1, .2), 5 * a(1, .1))
            r["head"] = (50 - 2.0 * a(1, .12), 9 + 2 * a(1, .3), 5 + 0 * t)
            for s, k in ((1, "l"), (-1, "r")):
                r["paw_" + k] = (16 + 5 * a(1, .08), 4 * s + 0 * t, -22 * s + 0 * t)
                r["ear_" + k] = (10 + 0 * t, 12 * s + K((0, 0), (.70, 0), (.73, 9 * s), (.77, 0)), o)
            r["tail_01"], r["tail_02"] = (-10 + 4 * a(1, .2), o, 5 * a(1, .2)), (-16 + 6 * a(1, .35), o, 9 * a(1, .3))
        q = {}
        for k in self.BONES[1:]:
            L = self.R0[k].T @ moves.euler(r[k], n + 1) @ self.R0[k]
            q[k] = moves.quats(L)
        return q, at @ self.R0["body"]

    def posed(self, name, i, keys=None):
        """A plain mesh frozen at frame i, for pictures."""
        from mathutils import Matrix, Quaternion
        q, loc = self.clip(name)
        M = {"root": Matrix.Identity(4)}
        rest = {k: Matrix.Translation(self.head_[k]) @ Matrix(self.R0[k].tolist()).to_4x4() for k in self.BONES}
        for k in self.BONES[1:]:
            L = Quaternion(q[k][i]).to_matrix().to_4x4()
            if k == "body":
                L = Matrix.Translation(loc[i]) @ L
            p = self.PARENT[k]
            M[k] = (M[p] @ rest[p] if p == "root" else M[p]) @ rest[p].inverted() @ rest[k] @ L if p != "root" else rest[k] @ L
        A = {k: np.array(M[k] @ rest[k].inverted()) for k in self.BONES[1:]}
        A["root"] = np.eye(4)
        m = kit.merge([self.mesh])
        V = m.V + sum(m.K[k] * v for k, v in (keys or {}).items())
        P = sum(m.W[:, j:j + 1] * (V @ A[k][:3, :3].T + A[k][:3, 3]) for j, k in enumerate(self.BONES))
        N = sum(m.W[m.T.ravel(), j:j + 1] * (m.N.reshape(-1, 3) @ A[k][:3, :3].T) for j, k in enumerate(self.BONES))
        m.V, m.N = P, unit(N).reshape(-1, 3, 3)
        return kit.to_object(m, f"kaki_{name}_{i}")

    def export(self):
        o = kit.to_object(self.mesh, "SK_kaki")
        ll.bake_ao(o, distance=.10, samples=48, ground=False)
        self.mesh.tag[np.isin(self.mesh.mat, [kit.MATS.index("LL_Emit")])] = FEATURE
        settle_ao(o, self.mesh, .45, 7)
        arm = self.rig()
        attach(o, arm, self.mesh, self.KEYS, self.BONES)
        self.done = {}
        for k in ("hover", "happy", "think", "talk", "alert", "sleep"):
            q, loc = self.clip(k)
            add_action(arm, k, q, {"body": loc}, 1 if k in ("happy", "alert") else 2)
            self.done[k] = round((len(loc) - 1) / moves.FPS, 3)
        path = write_glb(o, arm, "SK_kaki")
        print("EXPORT", path.name, self.mesh.tris(), "triangles", round(path.stat().st_size / 1024), "KB", flush=True)
        return o, arm, path

    def facts(self, path):
        V = self.mesh.V
        return dict(file=path.name, name="kaki", display="Kaki", age=None, height=round(float(V[:, 2].max() - V[:, 2].min()), 3), length=round(float(np.ptp(V[:, 1])), 3), group="companion", triangles=self.mesh.tris(), kilobytes=round(path.stat().st_size / 1024),
                    lowest_point=round(float(V[:, 2].min()), 3), clips=self.done, once=[], expressions=self.KEYS, note="Floats: lift the whole actor to the height you want. The game adds expressions on top of any clip (blink with sleep, happy with happy).")


# ================================================================ things people hold

def walking_stick(length=.735):
    """Ah Ma's walking stick, a file of its own. Its origin is the middle of the grip, where the palm rests, and the
    tip is `length` below. The crook lies front to back, like a hand hanging by the side."""
    ll.reset()
    r, a = .040, np.radians(np.linspace(0, 205, 13))
    hook = np.stack([0 * a, -r + r * np.cos(a), -r + r * np.sin(a)], 1) + V3(0, r, 0)             # over the top, then down in front
    shaft = np.stack([np.zeros(5), np.full(5, r), np.linspace(-length + .012, -r - .02, 5)], 1)
    path = np.vstack([shaft, hook])
    rad = np.concatenate([np.linspace(.0078, .0098, 5), np.linspace(.0100, .0112, 10), (.0112, .0108, .0085)])
    wood = lambda P, N: np.array([mix("7A4A2C", "C08A58", .20 + .45 * u + .16 * math.sin(z * 90)) for u, z in zip(np.clip(N[:, 2] * .4 + .4, 0, 1), P[:, 2])])
    parts = [tube(path, rad, 8, "LL_Gloss", up=V3(1, 0, 0)).crease(60).paint(wood)]
    for z in (-r - .030, -r - .044):
        parts.append(grid([V3(0, r, z + h) + kit.ring(10, w, w) @ np.eye(3)[:2] for h, w in ((-.004, .0098), (-.0032, .0116), (.0032, .0116), (.004, .0098))], wrap=True, mat="LL_Metal").crease(40).paint("C9962E"))
    parts.append(grid([V3(0, r, -length + h) + kit.ring(10, w, w) @ np.eye(3)[:2] for h, w in ((0, .0095), (.002, .0125), (.012, .0120), (.024, .0100), (.028, .0080))], wrap=True, mat="LL_Cloth", ends=True).crease(50).paint("3A3634"))
    o = kit.to_object(merge(parts), "SM_WalkingStick")
    ll.bake_ao(o, distance=.05, ground=False)
    path = ll.export(o, "people", "SM_WalkingStick")
    note(dict(file=path.name, name="walking_stick", display="Walking stick", used_by="ah_ma", bone="hand_r", length=length, triangles=ll.tris(o), kilobytes=round(path.stat().st_size / 1024),
              note="Origin in the middle of the grip; the shaft points down from it. Keep it upright (world down) rather than turning it with the hand."), "accessories")
    return o


# ================================================================ into a file

FEATURE = 9                                 # tag of eyes, brows and lips: they keep full light
FAST = ("walk", "run", "cheer", "wave", "sit_type")      # clips keyed on every frame; the calm ones on every other


def settle_ao(o, mesh, floor=.34, passes=2):
    """Even out the baked shadows: one value per point, blurred along the surface, never black."""
    at = o.data.color_attributes["Color"]
    c = np.empty(len(at.data) * 4, np.float32)
    at.data.foreach_get("color", c)
    c = c.reshape(-1, 4)
    T, n = mesh.T, len(mesh.V)
    idx = T.ravel()
    v = np.bincount(idx, c[:, 3], n) / np.maximum(np.bincount(idx, minlength=n), 1)
    e = np.unique(np.sort(T[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0)
    for _ in range(passes):
        s = np.bincount(e[:, 0], v[e[:, 1]], n) + np.bincount(e[:, 1], v[e[:, 0]], n)
        k = np.bincount(e[:, 0], minlength=n) + np.bincount(e[:, 1], minlength=n)
        v = .5 * v + .5 * s / np.maximum(k, 1)
    a = floor + (1 - floor) * np.clip(v, 0, 1) ** .85
    a = a[idx]
    a[np.repeat(mesh.tag == FEATURE, 3)] = 1.0
    c[:, 3] = a
    at.data.foreach_set("color", c.ravel())


def attach(o, arm, mesh, keys, names):
    """Bone weights, the armature and the shape keys."""
    for i, k in enumerate(names):
        g = o.vertex_groups.new(name=k)
        w = mesh.W[:, i]
        for v in np.nonzero(w > 1e-4)[0]:
            g.add([int(v)], float(w[v]), "REPLACE")
    o.shape_key_add(name="Basis")
    for k in keys:
        b = o.shape_key_add(name=k, from_mix=False)
        b.points.foreach_set("co", (mesh.V + mesh.K.get(k, 0)).astype(np.float32).ravel())
        b.value = 0
    o.parent = arm
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = arm


def add_action(arm, name, turns, moves_, every=1):
    """One action holding rotations (and, for some bones, movement), keyed on every nth frame."""
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type="OBJECT", name=arm.name)
    bag = a.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    n = len(next(iter(turns.values())))
    f = np.unique(np.append(np.arange(0, n, every), n - 1))
    for path, table_ in (("rotation_quaternion", turns), ("location", moves_)):
        for bone, v in table_.items():
            for i in range(v.shape[1]):
                fc = bag.fcurves.new(f'pose.bones["{bone}"].{path}', index=i, group_name=bone)
                fc.keyframe_points.add(len(f))
                fc.keyframe_points.foreach_set("co", np.stack([f, v[f, i]], 1).astype(np.float32).ravel())
                fc.keyframe_points.foreach_set("interpolation", np.ones(len(f), np.int32))      # linear
                fc.update()
    if arm.animation_data is None:
        arm.animation_data_create()
    return a, slot


NEW = ll.PREVIEWS.parent / "people" / "new"      # files are written here, on the same drive as Art, and moved over when complete


def move(new, path, patience=180):
    """Put a finished file in place in one step: whoever reads `path` gets the old file or the new one, never half of one."""
    for left in range(patience, -1, -1):
        try:
            os.replace(new, path)
            return
        except PermissionError:                  # someone is reading the old file
            if not left:
                raise
            time.sleep(1)


def publish(new, facts):
    """Check a new file and, if it passes, move it into Art/people and list it in people.json. If it fails, the old one stays."""
    if not people_check.check(new, facts):
        print("KEPT the old", new.name, flush=True)
        return False
    move(new, ll.ART / "people" / new.name)
    note(facts)
    return True


def write_glb(o, arm, name):
    """Write NEW/<name>.glb; publish() moves it into Art/people."""
    for m in o.data.materials:
        if m.name not in ll.MATERIALS:
            raise ValueError(f"{name} uses {m.name}, which isn't an allowed material")
    path = NEW / f"{name}.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_normals=True, export_tangents=False, export_texcoords=False, export_materials="EXPORT",
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_skins=True, export_influence_nb=4, export_morph=True, export_morph_normal=False, export_morph_animation=False, export_try_sparse_sk=True,
                              export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=False, export_optimize_animation_size=False, export_armature_object_remove=True, export_cameras=False, export_lights=False)
    return path


def note(facts, kind="people"):
    """Add or replace one file's entry in Art/people/people.json."""
    path = ll.ART / "people" / "people.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    listed = {p["file"]: p for p in data.get(kind, [])}
    listed[facts["file"]] = facts
    order = {c["name"]: i for i, c in enumerate(CAST)}
    data[kind] = sorted(listed.values(), key=lambda p: order.get(p["name"], 999))
    NEW.mkdir(parents=True, exist_ok=True)
    (NEW / path.name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    move(NEW / path.name, path)


# ================================================================ pictures of the finished files

def load(name, clip="idle", frame=0, face=None):
    """Import a finished GLB, as the game would, and return it frozen in a pose as a plain mesh."""
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ll.ART / "people" / f"SK_{name}.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    body = next(o for o in new if o.type == "MESH" and o.find_armature())
    for i, m in enumerate(body.data.materials):
        body.data.materials[i] = ll.material(m.name.split(".")[0])
    body.data.attributes[body.data.color_attributes[0].name].name = "Color"
    for t in arm.animation_data.nla_tracks:
        t.mute = True
    act = next(a for a in bpy.data.actions if a.name.split(".")[0] == clip)
    arm.animation_data.action, arm.animation_data.action_slot = act, act.slots[0]
    for k in body.data.shape_keys.key_blocks[1:]:
        k.value = (face or {}).get(k.name, 0)
    last = act.frame_range[1]
    bpy.context.scene.frame_set(int(round(frame if frame > 1 else frame * last)))
    me = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o = bpy.data.objects.new("shot_" + name, me)
    bpy.context.collection.objects.link(o)
    for q in new:
        bpy.data.objects.remove(q, do_unlink=True)
    return o


def turned(o, angle, x=0.0, z=0.0, scale=1.0, about=(0, 0, 0)):
    from mathutils import Matrix
    o.matrix_world = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.radians(-angle), 4, "Z") @ Matrix.Scale(scale, 4) @ Matrix.Translation([-v for v in about])
    return o


def stack(paths, out):
    """Put pictures of the same width under each other."""
    rows = []
    for p in paths:
        im = bpy.data.images.load(str(p), check_existing=False)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        rows.append(a.reshape(im.size[1], im.size[0], 4))
    a = np.vstack(rows[::-1])
    im = bpy.data.images.new("sheet", a.shape[1], a.shape[0])
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw, im.file_format = str(out), "PNG"
    im.save()
    print("SHEET", out, flush=True)


def kaki_sheet(wide=1800):
    """people_kaki.png: all the way round, every clip, every expression."""
    ll.reset()
    objs, gap = [], .50
    middle = (0, .06, .20)
    for i, a in enumerate((15, 50, 95, 140, 185, 320)):
        objs.append(turned(load("kaki", "hover", 0), a, i * gap, 0, 1.0, middle))
    for i, (k, f, face) in enumerate((("hover", .3, {}), ("happy", .30, {"happy": 1}), ("think", .36, {"curious": 1}), ("talk", .12, {}), ("alert", .25, {"worried": 1}), ("sleep", .4, {"blink": 1}))):
        objs.append(turned(load("kaki", k, f, face), 38 if k != "sleep" else 60, i * gap, -gap, 1.0, middle))
    for i, k in enumerate((None, "blink", "happy", "curious", "worried", None)):
        o = load("kaki", "hover", 0, {k: 1} if k else {"happy": .5})
        objs.append(turned(o, 8 if i < 5 else 30, i * gap, -2 * gap - .03, 1.45, (0, -.10, .235)))
    kit.view("people_kaki", objs, (wide, int(wide * 3.12 * gap / (6 * gap))), at=(2.5 * gap, 0, -gap - .01), span=3.12 * gap, floor=False, lens=130, height=.05)


def lineup(group, names=None, wide=1800, per_row=8):
    """people_<group>.png: faces above, whole people below, from the finished files."""
    if group == "kaki":
        return kaki_sheet(wide)
    names = names or [c["name"] for c in CAST if c.get("group", "adults") == group]
    names = [n for n in names if (ll.ART / "people" / f"SK_{n}.glb").exists()]
    shots, tmp = [], []
    for r in range(0, len(names), per_row):
        row = names[r:r + per_row]
        ll.reset()
        heads, bodies, x, tall = [], [], 0.0, 0.0
        for i, n in enumerate(row):
            b = Body(next(c for c in CAST if c["name"] == n))
            h = load(n, "idle", 0, {"smile": .35})
            V = np.array([v.co for v in h.data.vertices])
            low = V3(0, 0, 0)                  # someone sitting has their head lower and further back
            if b.who.get("rolls"):
                top_ = V[:, 2].max()
                low = V3(0, V[V[:, 2] > top_ - .5 * b.hh, 1].mean() - b.head_c[1] - .02 * b.hh, top_ - b.H - .02 * b.hh)
            me = h.data
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < b.H + low[2] - 1.42 * b.hh], context="VERTS")
            bm.to_mesh(me)
            bm.free()
            k = .26 / b.hh
            heads.append(turned(h, 16, i * .37, 0, k, (0, b.head_c[1] + low[1], b.head_c[2] + low[2])))
            o = load(n, "idle", 0)
            t = math.radians(18)
            X = V[:, 0] * math.cos(t) + V[:, 1] * math.sin(t)
            bodies.append(turned(o, 18, x - X.min()))
            x += float(np.ptp(X)) + .10
            tall = max(tall, float(V[:, 2].max()))
        n = max(len(row), 4)
        for o in bodies:
            o.hide_render = True
        kit.view(f"_{group}_{r}_faces", heads, (wide, int(wide * .40 / (n * .37))), at=((len(row) - 1) * .185, 0, -.012), span=.40, floor=False, lens=110)
        for o in heads:
            o.hide_render = True
        for o in bodies:
            o.hide_render = False
        w = max(x + .02, 2.4)
        kit.view(f"_{group}_{r}_bodies", bodies, (wide, int(wide * (tall + .16) / w)), at=((x - .10) / 2, 0, tall / 2 + .03), span=tall + .16, lens=130)
        tmp += [ll.PREVIEWS / f"_{group}_{r}_faces.png", ll.PREVIEWS / f"_{group}_{r}_bodies.png"]
    if tmp:
        stack(tmp, ll.PREVIEWS / f"people_{group}.png")
        for p in tmp:
            p.unlink()


def poses(name, wide=1800, frames=3, per_row=5):
    """people_poses_<name>.png: every clip of one finished file, at three moments."""
    ll.reset()
    who = next(c for c in CAST if c["name"] == name)
    clips = moves.Clips.ALL + who.get("extra_clips", [])
    H = who["height"]
    gap, high, objs = .60 * H ** .6 * (1.35 if who.get("rolls") else 1), H * 1.30, []
    for i, c in enumerate(clips):
        r, q = divmod(i, per_row)
        for j in range(frames):
            objs.append(turned(load(name, c, (j + .5) / frames), 30, (q * (frames + .35) + j) * gap, -r * high))
    rows, W = -(-len(clips) // per_row), (per_row * (frames + .35) - .35) * gap
    kit.view(f"people_poses_{name}", objs, (wide, int(wide * rows * high / W)), at=(W / 2 - gap / 2, 0, H / 2 - (rows - 1) * high / 2), span=rows * high, floor=False, lens=140, height=.04)


def main(args):
    if len(args) < 2 or args[0] not in ("build", "lineup", "poses"):
        raise SystemExit(__doc__)
    if args[0] != "build":
        for g in args[1:]:
            (lineup if args[0] == "lineup" else poses)(g)
        return
    names = ["kaki"] + [c["name"] for c in CAST] + ["walking_stick"] if args[1:] == ["all"] else args[1:]
    for n in names:
        if n == "walking_stick":
            walking_stick()
            continue
        ll.reset()
        p = Kaki() if n == "kaki" else Person(next(c for c in CAST if c["name"] == n))
        new = p.export()[2]
        publish(new, p.facts(new))
        if n != "kaki":
            for line in p.pokes()[:4]:
                print("   POKE", line, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
