"""Bones, skin weights and motion for the people of Lifelong Loop (used by people.py).

Skeleton  the same 20 bones, names and hierarchy for everyone.
Weights   one smooth field over the rest pose decides how every layer follows the bones. Skin, shirt, strap and
          badge at the same place get the same weights, so nothing pokes through anything when they bend.
Clips     every clip is a function of time that returns simple controls (pelvis, spine, head, hands, feet).
          Hands and feet are then solved with two-bone IK, which is why feet don't slide and hands reach the chin,
          the desk or the book on every body, whatever its proportions.

Directions: the person faces -Y, their left is +X. Angles are in degrees.
"""
import math

import bpy
import numpy as np

import people_kit as kit
from people_kit import BI, BONES, V3, mag, step, unit

FPS = 30
PARENT = {"pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "neck": "spine_02", "head": "neck"}
for _s in "lr":
    PARENT.update({f"clavicle_{_s}": "spine_02", f"upperarm_{_s}": f"clavicle_{_s}", f"lowerarm_{_s}": f"upperarm_{_s}", f"hand_{_s}": f"lowerarm_{_s}",
                   f"thigh_{_s}": "pelvis", f"calf_{_s}": f"thigh_{_s}", f"foot_{_s}": f"calf_{_s}"})
FLIP = np.array((-1.0, 1, 1))
# The wheelchair, in metres: how far the footplate lifts the feet, the big wheel and its push rim, how far the axle is
# behind the hips and how far the rim is outside them. people.wheelchair() builds it to these numbers.
CHAIR = dict(lift=.062, wheel=.320, rim=.285, back=.035, side=.116)


# ================================================================ skeleton

class Rig:
    """Rest positions and axes of the bones."""

    def __init__(self, b):
        self.b = b
        J = {k: v.copy() for k, v in b.J.items()}
        # Hinges sit a little towards the outside of the bend, which keeps elbows and knees full when they fold.
        J["elbow"] = J["elbow"] + V3(0, b.g["elbow"] * .30, 0)
        J["knee"] = J["knee"] - V3(0, b.g["knee_r"] * .30, 0)
        self.J = J
        H = b.H
        ends = {"root": (J["root"], J["root"] + V3(0, 0, .10 * H)), "pelvis": (J["pelvis"], J["spine_01"]), "spine_01": (J["spine_01"], J["spine_02"]), "spine_02": (J["spine_02"], J["neck"]),
                "neck": (J["neck"], J["head"]), "head": (J["head"], J["crown"])}
        for s, m in (("l", 1), ("r", -1)):
            f = np.array((m, 1.0, 1.0))
            for bone, a, z in (("clavicle", "clavicle", "shoulder"), ("upperarm", "shoulder", "elbow"), ("lowerarm", "elbow", "wrist"), ("hand", "wrist", "tips"), ("thigh", "hip", "knee"), ("calf", "knee", "ankle"), ("foot", "ankle", "ball")):
                ends[f"{bone}_{s}"] = (J[a] * f, J[z] * f)
        self.head = {k: v[0] for k, v in ends.items()}
        self.tail = {k: v[1] for k, v in ends.items()}
        self.R0 = {}
        for k in BONES:
            y = unit(self.tail[k] - self.head[k])
            f = V3(0, -1, 0) if abs(y[1]) < .8 else V3(0, 0, 1)
            z = unit(f - y * (f @ y))
            self.R0[k] = np.stack([np.cross(y, z), y, z], 1)

    def build(self, name):
        """The armature object."""
        from mathutils import Matrix
        arm = bpy.data.armatures.new(name)
        o = bpy.data.objects.new(name, arm)
        bpy.context.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        for k in BONES:
            e = arm.edit_bones.new(k)
            e.head, e.tail = self.head[k], self.tail[k]
            m = Matrix.Identity(4)
            for i in range(3):
                for j in range(3):
                    m[i][j] = self.R0[k][i, j]
            length = (e.tail - e.head).length
            m.translation = e.head
            e.matrix = m
            e.length = length
            if k in PARENT:
                e.parent = arm.edit_bones[PARENT[k]]
                e.use_connect = False
        bpy.ops.object.mode_set(mode="OBJECT")
        for p in o.pose.bones:
            p.rotation_mode = "QUATERNION"
        return o


# ================================================================ weights

def weights(rig, P, how=None):
    """Bone weights for points of the rest pose. how: None for cloth, or skirt, head, neck, arm, leg, foot, plait, scarf,
    chest, bag, or root for a wheelchair."""
    b, J = rig.b, rig.J
    n, W = len(P), np.zeros((len(P), len(BONES)))
    k = b.H / 1.6
    if how in ("head", "root"):
        W[:, BI[how]] = 1
        return W
    if how in ("chest", "bag"):    # a backpack rides on the back, a satchel on the hip
        W[:, BI["spine_02" if how == "chest" else "pelvis"]] = 1
        return W
    side = np.where(P[:, 0] >= 0, 1.0, -1.0)
    L = P[:, 0] >= 0
    Q = P * np.stack([side, np.ones(n), np.ones(n)], 1)
    if how == "foot":
        W[L, BI["foot_l"]], W[~L, BI["foot_r"]] = 1, 1
        return W
    z = P[:, 2]

    # the trunk, from the bottom up
    a = .050 * k
    t1, t2 = step(J["spine_01"][2] - a, J["spine_01"][2] + a, z), step(J["spine_02"][2] - a, J["spine_02"][2] + a, z)
    t3 = step(J["neck"][2] - .012 * k, J["neck"][2] + .030 * k, z)
    t4 = step(J["head"][2] - .030 * k, J["head"][2] + .020 * k, z)
    if how == "neck":
        t4 = step(.050 * k, .004 * k, b.head_base(P))
        t3 = np.maximum(t3, t4)
    elif how not in ("plait", "scarf"):
        t4 = t4 * 0
        t3 = t3 * .55              # collars lean with the neck but stay on the shoulders
    if how == "scarf":             # close to the face it turns with the head; lower down it rests on the shoulders
        t4 = step(.080 * k, .020 * k, b.head_base(P))
        t3 = np.maximum(t3 * .5, t4)
    trunk = [1 - t1, t1 * (1 - t2), t2 * (1 - t3), t3 * (1 - t4), t4]

    # the shoulder: how much a point belongs to the arm
    ra = b.g["arm"] + .014 * k
    q = Q - J["shoulder"]
    d = b.arm_dir
    s = q @ d
    r = mag(q - s[:, None] * d)
    u = q @ unit(V3(1, 0, -.25))
    arm = step(-.034 * k, .046 * k, u) * step(2.5 * ra, 1.25 * ra, r)
    if how == "arm":
        arm = np.maximum(arm, step(.02 * k, .07 * k, s))
    if how in ("leg", "skirt", "plait"):
        arm = arm * 0
    if how == "neck":              # skin at the shoulders follows the shirt; the face does not
        arm = arm * (1 - t4)
    Le, Lw = b.arm_l["upper"], b.arm_l["upper"] + b.arm_l["fore"]
    he, hw = .038 * k, .020 * k
    e, w = step(Le - he, Le + he, s), step(Lw - hw, Lw + hw, s)
    if how != "arm":
        w = w * .35                # a cuff stays with the forearm
    clav = (1 - arm) * step(.030 * k, J["shoulder"][0], Q[:, 0]) * step(J["shoulder"][2] - .15 * k, J["shoulder"][2] - .01 * k, z) * step(J["shoulder"][2] + .085 * k, J["shoulder"][2] + .035 * k, z) * .80
    if how == "scarf":
        clav, arm = clav * (1 - t4), arm * (1 - t4) * .6
    if how in ("leg", "skirt"):
        clav = clav * 0
    if how == "neck":
        clav = clav * (1 - t4)

    # the hip: higher in front, lower behind, so the seat stays round when someone sits
    cz = b.z["crotch"]
    split = .070 * k if how in ("skirt", "tunic") else .036 * k if how == "top" else (.006 + .030 * step(cz - .035 * k, cz + .030 * k, z)) * k
    left = step(-split, split, P[:, 0])
    if how == "leg":
        left = np.full(n, float(P[:, 0].mean() > 0))
    # (clothes lie outside the body at different depths; past the body's own depth they all count the same, so layers don't slide)
    leg = step(-.045 * k, .055 * k, (J["hip"][2] - z) - .55 * np.clip(P[:, 1] - J["hip"][1], -b.g["hip_f"] * .88, b.g["hip_b"] * .80))
    h = (.075 if how in ("skirt", "tunic") else .046) * k
    knee = step(J["knee"][2] + h, J["knee"][2] - h, z)
    foot = step(J["ankle"][2] + .018 * k, J["ankle"][2] - .022 * k, z) if how == "leg" else 0 * z
    leg = leg * (1 - t1)

    rest = (1 - arm) * (1 - clav)
    for name, v in zip(("pelvis", "spine_01", "spine_02", "neck", "head"), trunk):
        W[:, BI[name]] = rest * v * ((1 - leg) if name == "pelvis" else 1)
    if how == "pelvis":
        leg = leg * 0
    for sd, m in (("l", left), ("r", 1 - left)):
        W[:, BI["thigh_" + sd]] = rest * leg * m * (1 - knee)
        W[:, BI["calf_" + sd]] = rest * leg * m * knee * (1 - foot)
        W[:, BI["foot_" + sd]] = rest * leg * m * knee * foot
    for sd, m in (("l", L), ("r", ~L)):
        W[m, BI["clavicle_" + sd]] = clav[m]
        W[m, BI["upperarm_" + sd]] = (arm * (1 - e))[m]
        W[m, BI["lowerarm_" + sd]] = (arm * e * (1 - w))[m]
        W[m, BI["hand_" + sd]] = (arm * e * w)[m]
    if how == "plait":             # hangs from the head, rests on the back
        t = step(b.J["neck"][2] - .04 * k, b.head_c[2] - .30 * b.hh, z)
        W *= 0
        W[:, BI["head"]], W[:, BI["spine_02"]] = t, 1 - t
    return limit(W)


def limit(W, most=4):
    """Keep the strongest few influences and make them add up to one."""
    if W.shape[1] > most:
        low = np.partition(W, -most, axis=1)[:, -most][:, None]
        W = np.where(W >= np.maximum(low, .008), W, 0)
        over = (W > 0).sum(1) > most
        if over.any():
            idx = np.argsort(-W[over], 1)[:, most:]
            sub = W[over]
            np.put_along_axis(sub, idx, 0, 1)
            W[over] = sub
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


# ================================================================ rotations over time: arrays of (frames, 3, 3)

def turn(axis, degrees, n=None):
    t = np.radians(np.atleast_1d(np.asarray(degrees, float)))
    if n and len(t) == 1:
        t = np.repeat(t, n)
    c, s, o, i = np.cos(t), np.sin(t), np.zeros_like(t), np.ones_like(t)
    m = {"x": [i, o, o, o, c, -s, o, s, c], "y": [c, o, s, o, i, o, -s, o, c], "z": [c, -s, o, s, c, o, o, o, i]}[axis]
    return np.stack(m, -1).reshape(-1, 3, 3)


def euler(p, n):
    """(pitch, roll, yaw): pitch > 0 leans forward, roll > 0 leans to the person's left, yaw > 0 turns to their left."""
    x, y, z = [np.broadcast_to(np.asarray(v, float), (n,)) for v in p]
    return turn("z", z) @ turn("y", y) @ turn("x", x)


def basis(a, h):
    """Frames whose first axis is a and whose second is h made square to it."""
    a = unit(a)
    h = unit(h - a * np.einsum("...i,...i->...", h, a)[..., None])
    return np.stack([a, h, np.cross(a, h)], -1)


def axis_turn(a, degrees):
    """Rotation by an angle about a different axis on every frame."""
    a = unit(np.atleast_2d(a))
    t = np.radians(np.broadcast_to(np.asarray(degrees, float), (len(a),)))
    K = np.zeros((len(a), 3, 3))
    K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -a[:, 2], a[:, 1], a[:, 2], -a[:, 0], -a[:, 1], a[:, 0]
    return np.eye(3) + np.sin(t)[:, None, None] * K + (1 - np.cos(t))[:, None, None] * K @ K


def quats(R):
    """Rotation matrices to quaternions (w, x, y, z) that never jump sign from frame to frame."""
    m = R
    t = np.stack([1 + m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2], 1 + m[:, 0, 0] - m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] + m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] - m[:, 1, 1] + m[:, 2, 2]], 1)
    i = t.argmax(1)
    q = np.empty((len(m), 4))
    a, b, c = m[:, 2, 1] - m[:, 1, 2], m[:, 0, 2] - m[:, 2, 0], m[:, 1, 0] - m[:, 0, 1]
    d, e, f = m[:, 0, 1] + m[:, 1, 0], m[:, 0, 2] + m[:, 2, 0], m[:, 1, 2] + m[:, 2, 1]
    for k, row in enumerate(((None, a, b, c), (a, None, d, e), (b, d, None, f), (c, e, f, None))):
        s = i == k
        if s.any():
            v = np.sqrt(np.maximum(t[s, k], 1e-9))
            for j in range(4):
                q[s, j] = v / 2 if row[j] is None else row[j][s] / (2 * v)
    for j in range(1, len(q)):
        if q[j] @ q[j - 1] < 0:
            q[j] = -q[j]
    return q


# ================================================================ timing curves

def keys(t, *rows, T=None):
    """A smooth curve through (time, value) rows. With T it repeats seamlessly every T seconds."""
    k = np.array([r[0] for r in rows], float)
    v = np.array([r[1] for r in rows], float)
    if T:
        t = np.mod(t, T)
        k, v = np.concatenate([k[-2:] - T, k, k[:2] + T]), np.concatenate([v[-2:], v, v[:2]])
    i = np.clip(np.searchsorted(k, t, side="right") - 1, 0, len(k) - 2)
    d = np.gradient(v, k, axis=0) if len(k) > 2 else np.repeat((v[1:] - v[:-1]) / (k[1] - k[0]), 2, 0)
    # flat at turning points and at the ends, so moves ease in and out
    s = np.diff(v, axis=0) / np.diff(k).reshape(-1, *[1] * (v.ndim - 1))
    flat = np.zeros_like(v, bool)
    flat[1:-1] = s[1:] * s[:-1] <= 0
    if not T:
        flat[0], flat[-1] = True, True
    d = np.where(flat, 0, d)
    h = k[i + 1] - k[i]
    x = np.clip((t - k[i]) / h, 0, 1)
    if v.ndim > 1:
        x, h = x[:, None], h[:, None]
    return (1 + 2 * x) * (1 - x) ** 2 * v[i] + x * (1 - x) ** 2 * h * d[i] + x * x * (3 - 2 * x) * v[i + 1] + x * x * (x - 1) * h * d[i + 1]


def wave_(t, T, n=1, lag=0.0):
    return np.sin(math.tau * (n * t / T - lag))


# ================================================================ solving a pose

class Pose:
    """Controls for a whole clip. Every value is one number, or one per frame."""

    def __init__(self, n):
        self.n = n
        self.shift = np.zeros((n, 3))                      # pelvis, metres
        self.pelvis = self.spine_01 = self.spine_02 = self.neck = self.head = (0, 0, 0)
        self.look = None                                   # world yaw, pitch and tilt the head should keep
        self.clavicle = {"l": (0, 0), "r": (0, 0)}         # raise, forward
        self.arm = {}                                      # side -> dict (see Solver.arm)
        self.foot = {}                                     # side -> dict(at=(n,3) ankle, pitch, yaw, knee=outward degrees)


class Solver:
    def __init__(self, rig):
        self.rig, self.b = rig, rig.b
        J = rig.J
        self.lu, self.lf = mag(J["elbow"] - J["shoulder"]), mag(J["wrist"] - J["elbow"])
        self.lt, self.lc = mag(J["knee"] - J["hip"]), mag(J["ankle"] - J["knee"])
        d = self.b.arm_dir
        self.hang = kit.rot("y", math.degrees(math.atan2(d[0], -d[2])))        # turns the rest arm (left) to hang straight down
        if (self.hang @ d)[2] > -.99:
            self.hang = self.hang.T

    def solve(self, p):
        """Pose controls -> armature-space rotation and head position of every bone, for all frames."""
        rig, n, R, H = self.rig, p.n, {}, {}
        R["root"], H["root"] = np.tile(np.eye(3), (n, 1, 1)), np.zeros((n, 3))
        M = {"root": R["root"]}            # rotation away from the rest pose

        def place(k):
            par = PARENT[k]
            H[k] = H[par] + np.einsum("nij,j->ni", M[par], rig.head[k] - rig.head[par])
        place("pelvis")
        H["pelvis"] = H["pelvis"] + p.shift
        M["pelvis"] = euler(p.pelvis, n)
        for k in ("spine_01", "spine_02", "neck", "head"):
            place(k)
            M[k] = M[PARENT[k]] @ euler(getattr(p, k), n)
        if p.look is not None:             # the neck shares the work of aiming the head
            goal = euler(p.look, n)
            M["head"] = goal
            half = self.halfway(M["spine_02"] @ euler(p.neck, n), goal, .45)
            M["neck"] = half
            place("head")
        for s, m in (("l", 1), ("r", -1)):
            place("thigh_" + s)
            self.leg(p, s, m, M, H, place)
        for s, m in (("l", 1), ("r", -1)):
            k = "clavicle_" + s
            place(k)
            up, fw = [np.broadcast_to(np.asarray(v, float), (n,)) for v in p.clavicle[s]]
            M[k] = M["spine_02"] @ turn("z", -fw * m) @ turn("y", -up * m)
            place("upperarm_" + s)
            self.arm(p, s, m, M, H, place)
        for k in BONES:
            R[k] = M[k] @ rig.R0[k]
        return R, H, M

    @staticmethod
    def halfway(A, B, t):
        D = np.einsum("nji,njk->nik", A, B)
        ang = np.arccos(np.clip((np.trace(D, axis1=1, axis2=2) - 1) / 2, -1, 1))
        ax = np.stack([D[:, 2, 1] - D[:, 1, 2], D[:, 0, 2] - D[:, 2, 0], D[:, 1, 0] - D[:, 0, 1]], 1) + 1e-9
        return A @ axis_turn(ax, np.degrees(ang) * t)

    def arm(self, p, s, m, M, H, place):
        """FK: fwd, out, turn (inwards), bend, roll (palm down), wrist (towards the palm), tilt (towards the thumb).
        IK: at = wrist position, or touch = the point the palm rests on; elbow = where the elbow points; fingers and
        palm = directions of the hand. Any of these may be a function of (M, H), the bones solved so far."""
        n, a = p.n, {k: v(M, H) if callable(v) else v for k, v in p.arm.get(s, {}).items()}
        g = lambda k, d=0.0: np.broadcast_to(np.asarray(a.get(k, d), float), (n,))
        U, F, Hn = "upperarm_" + s, "lowerarm_" + s, "hand_" + s
        S = np.diag((m, 1.0, 1.0))
        C = S @ self.hang @ S              # rest -> hanging, for this side
        chest = M["clavicle_" + s]
        if "touch" in a:
            f, q = unit(np.broadcast_to(np.asarray(a["fingers"], float), (n, 3))), np.broadcast_to(np.asarray(a["palm"], float), (n, 3))
            q = unit(q - f * np.einsum("ni,ni->n", q, f)[:, None])
            hand_l = self.b.arm_l["hand"]
            a["at"] = np.broadcast_to(np.asarray(a["touch"], float), (n, 3)) - f * hand_l * a.get("reach", .58) - q * hand_l * a.get("lift", .13)
        if "at" in a:
            T = np.broadcast_to(np.asarray(a["at"], float), (n, 3))
            pole = unit(np.broadcast_to(np.asarray(a.get("elbow", (m * .6, .5, -.6)), float), (n, 3)))
            o = H[U]
            d = T - o
            L = np.maximum(mag(d), 1e-6)
            top = (self.lu + self.lf) * .998
            L2 = np.minimum(L, top)
            d = d / L[:, None]
            x = np.clip((self.lu ** 2 + L2 ** 2 - self.lf ** 2) / (2 * self.lu * L2), -1, 1)
            side = unit(pole - d * np.einsum("ni,ni->n", pole, d)[:, None])
            e = o + (d * x[:, None] + side * np.sqrt(1 - x * x)[:, None]) * self.lu
            w = o + d * L2[:, None]
            a1, f1 = unit(e - o), unit(w - e)
            h1 = np.cross(f1, a1)
            B0 = basis(V3(0, 0, -1), V3(1, 0, 0))
            up, fo = basis(a1, h1) @ B0.T, basis(f1, h1) @ B0.T
            fing = unit(np.broadcast_to(np.asarray(a.get("fingers", f1), float), (n, 3)))
            palm = np.broadcast_to(np.asarray(a.get("palm", (-m, 0, 0)), float), (n, 3))
            hand = basis(fing, palm) @ basis(V3(0, 0, -1), V3(-m, 0, 0)).T
            # share the twist between elbow and wrist
            D = np.einsum("nji,njk->nik", fo, hand)
            tw = np.degrees(np.arctan2(D[:, 1, 0] - D[:, 0, 1], D[:, 0, 0] + D[:, 1, 1]))
            tw = np.degrees(np.unwrap(np.radians(tw)))
            fo = fo @ turn("z", tw * .55)
        else:
            up = chest @ turn("x", -g("fwd")) @ turn("y", -g("out") * m) @ turn("z", -g("turn") * m)
            fo = up @ turn("x", -g("bend"))
            hand = fo @ turn("z", g("roll") * -m) @ turn("y", g("wrist") * m) @ turn("x", -g("tilt"))
            fo = fo @ turn("z", g("roll") * -m * .55)
        M[U] = up @ C
        place(F)
        M[F] = fo @ C
        place(Hn)
        M[Hn] = hand @ C

    def leg(self, p, s, m, M, H, place):
        n, a, J = p.n, p.foot.get(s, {}), self.rig.J
        T, K, F = "thigh_" + s, "calf_" + s, "foot_" + s
        rest = J["ankle"] * (m, 1, 1)
        at = np.broadcast_to(np.asarray(a.get("at", rest), float), (n, 3))
        yaw = np.broadcast_to(np.asarray(a.get("yaw", 0.0), float), (n,))
        out = np.broadcast_to(np.asarray(a.get("knee", 4.0), float), (n,)) + yaw
        o = H[T]
        d = at - o
        L = np.maximum(mag(d), 1e-6)
        d = d / L[:, None]
        L2 = np.minimum(L, (self.lt + self.lc) * .9985)
        x = np.clip((self.lt ** 2 + L2 ** 2 - self.lc ** 2) / (2 * self.lt * L2), -1, 1)
        pole = np.stack([np.sin(np.radians(out)) * m, -np.cos(np.radians(out)), np.zeros(n)], 1)
        if "pole" in a:
            pole = np.broadcast_to(np.asarray(a["pole"], float), (n, 3))
        side = unit(pole - d * np.einsum("ni,ni->n", pole, d)[:, None])
        k = o + (d * x[:, None] + side * np.sqrt(1 - x * x)[:, None]) * self.lt
        w = o + d * L2[:, None]
        a1, f1 = unit(k - o), unit(w - k)
        hinge = unit(np.cross(a1, side)) * -1
        hinge = np.where((np.einsum("ni,ni->n", hinge, np.stack([np.cos(np.radians(out)), np.sin(np.radians(out)) * m, np.zeros(n)], 1)) < 0)[:, None], -hinge, hinge)
        r1, r2 = unit((J["knee"] - J["hip"]) * (m, 1, 1)), unit((J["ankle"] - J["knee"]) * (m, 1, 1))
        X = V3(1, 0, 0)
        M[T] = basis(a1, hinge) @ basis(r1, X).T
        place(K)
        M[K] = basis(f1, hinge) @ basis(r2, X).T
        place(F)
        M[F] = euler((a.get("pitch", 0.0), a.get("roll", 0.0), yaw * m), n)

    def channels(self, p):
        """Local rotations for every bone and the pelvis movement, ready to be keyed."""
        R, H, M = self.solve(p)
        rig, q = self.rig, {}
        for k in BONES[1:]:
            par = PARENT[k]
            rest = rig.R0[par].T @ rig.R0[k]
            L = np.einsum("nji,njk->nik", R[par] @ rest, R[k])
            q[k] = quats(L)
        loc = (H["pelvis"] - rig.head["pelvis"]) @ rig.R0["pelvis"]
        return q, loc, R, H


def skin(rig, W, V, R, H, i, N=None):
    """Where the points V go on frame i (the same sum the game engine does). N: one normal per point, turned too."""
    out, nrm = np.zeros_like(V), np.zeros_like(V)
    for k in BONES:
        w = W[:, BI[k]]
        m = w > 0
        if m.any():
            A = R[k][i] @ rig.R0[k].T
            out[m] += w[m, None] * ((V[m] - rig.head[k]) @ A.T + H[k][i])
            if N is not None:
                nrm[m] += w[m, None] * (N[m] @ A.T)
    return out if N is None else (out, unit(nrm))


# ================================================================ how different people move

def manner(age, **extra):
    """Tempo (how slow), energy (how big) and posture for an age, with personal touches."""
    f = lambda *v: float(kit.table(age, [5, 10, 15, 21, 35, 50, 65, 74], v))
    m = dict(tempo=f(.84, .90, 1.02, 1.0, 1.03, 1.08, 1.22, 1.34), energy=f(1.40, 1.22, .86, .96, .88, .80, .66, .55), slouch=f(0, 0, 4.0, 1.5, 1.0, 2.0, 7.0, 13.0), bounce=f(1.7, 1.35, .85, 1.0, .9, .8, .55, .40),
             speed=f(.66, .90, 1.00, 1.05, 1.03, .96, .72, .54), run=f(1.75, 2.25, 2.60, 2.70, 2.50, 2.15, 1.55, 1.15), step=f(.70, .84, .98, 1.02, 1.03, 1.06, 1.10, 1.16), tilt=f(1.5, 1.2, .9, .9, .8, .8, .7, .7))
    for k, v in extra.items():
        m[k] = m[k] * v if k in ("tempo", "energy", "bounce", "speed", "run", "step", "tilt") else m.get(k, 0) + v
    return m


class Clips:
    """Every clip for one person. Each method fills a Pose and is listed in ALL with its length and whether it loops."""

    ALL = ["idle", "walk", "run", "talk", "listen", "wave", "cheer", "think", "worried", "sit_idle", "sit_write", "sit_type", "read", "phone", "point"]

    def __init__(self, rig, who=None, out=8.0):
        who = who or {}
        self.rig, self.b, self.who, self.S = rig, rig.b, who, Solver(rig)
        self.m = manner(self.b.age, **who.get("manner", {}))
        self.out = out                     # how far the arms must hang from the body to clear the clothes
        self.H, J = self.b.H, rig.J
        self.leg = self.S.lt + self.S.lc
        self.hand = self.b.arm_l["hand"]
        # a chair that fits: thighs level, feet flat; and a desk at elbow height
        self.lift = CHAIR["lift"] if who.get("rolls") else 0.0
        self.seat_y = .02 * self.H
        self.seat = J["knee"][2] + self.b.g["thigh"] * .10 + self.lift
        self.seat_height = self.seat - self.b.g["thigh"] * .98
        self.table = self.seat + (J["shoulder"][2] - J["hip"][2]) - self.b.arm_l["upper"] * 1.04
        self.speeds = {}

    # -- small helpers

    def start(self, T, loop=True):
        n = int(round(T * FPS))
        self.T, self.n = n / FPS, n + 1
        self.t = np.arange(n + 1) / FPS
        p = Pose(n + 1)
        self.stand(p)
        return p, self.t, self.T

    def stand(self, p, drop=.0):
        """Feet on the ground, knees soft, and the posture that comes with age."""
        s = self.m["slouch"]
        self.base = np.array((0.0, .0009 * s * self.H, -(.006 + .0011 * s + drop) * self.H))
        p.shift = np.tile(self.base, (p.n, 1))
        p.foot = {"l": dict(yaw=7.0, at=self.rig.J["ankle"]), "r": dict(yaw=7.0, at=self.rig.J["ankle"] * FLIP)}
        self.lean = (.30 * s, .45 * s, .30 * s)
        p.spine_01, p.spine_02, p.neck = (self.lean[0], 0, 0), (self.lean[1], 0, 0), (self.lean[2], 0, 0)
        p.look = (.12 * s, 0, 0)
        p.arm = {"l": self.hang_(), "r": self.hang_()}

    def hang_(self, fwd=3.0, bend=15.0, out=0.0, turn_=14.0, roll=12.0, wrist=7.0):
        s = self.m["slouch"]
        return dict(fwd=fwd + s * .9, out=self.out + out, turn=turn_, bend=bend + s * .8, roll=roll, wrist=wrist)

    def spine(self, p, a=(0, 0, 0), c=(0, 0, 0)):
        l = self.lean
        p.spine_01, p.spine_02, p.neck = (l[0] + a[0], a[1], a[2]), (l[1] + c[0], c[1], c[2]), (l[2], 0, 0)

    def on(self, bone, point):
        """A point that moves with a bone: point is given in the rest pose."""
        r = np.asarray(point, float) - self.rig.head[bone]
        return lambda M, H: H[bone] + np.einsum("nij,...j->ni", M[bone], r) if r.ndim == 1 else H[bone] + np.einsum("nij,nj->ni", M[bone], r)

    def fit(self, p, soft=.060, reach=.9965):
        """Carry the hips as high as the legs allow, frame by frame: up over the standing foot, down between steps."""
        J, room, n = self.rig.J, None, p.n - 1
        for s, m in (("l", 1), ("r", -1)):
            at = np.broadcast_to(p.foot[s]["at"], (p.n, 3))
            r = J["hip"] * (m, 1, 1) - self.rig.head["pelvis"]
            hip = self.rig.head["pelvis"] + p.shift + np.einsum("nij,j->ni", euler(p.pelvis, p.n), r)
            d = at - hip
            top = at[:, 2] + np.sqrt(np.maximum((self.leg * reach) ** 2 - d[:, 0] ** 2 - d[:, 1] ** 2, 0)) - hip[:, 2]
            room = top if room is None else np.minimum(room, top)
        room = np.minimum(room, 0)[:n]
        # the lowest value nearby, blurred over the same width: smooth, and never above what the legs allow
        w = max(1, int(round(soft * n)))
        near = np.stack([np.roll(room, i) for i in range(-w, w + 1)]).min(0)
        g = np.hanning(2 * w + 3)[1:-1]
        z = sum(np.roll(near, i) * c for i, c in zip(range(-w, w + 1), g / g.sum()))
        p.shift = p.shift + V3(0, 0, 1) * np.append(z, z[0])[:, None]

    # -- standing

    def idle(self):
        e = self.m["energy"]
        p, t, T = self.start(3.6 * self.m["tempo"] ** .7)
        a, b, br = wave_(t, T), wave_(t, T, 1, .12), wave_(t, T, 1, .30)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.011 * e * k * a, .003 * k * b, -.0015 * k * a * a * e], 1)
        p.pelvis = (.4 * br, -1.5 * e * a, 1.6 * e * b)
        self.spine(p, (.5 * br, 1.1 * e * a, -.8 * e * b), (-1.3 * br, .9 * e * b, -1.2 * e * b))
        y = keys(t, (0, 0), (.22 * T, 7 * e), (.40 * T, 6 * e), (.62 * T, -6 * e), (.80 * T, -5 * e), T=T)
        p.look = (.12 * self.m["slouch"] + keys(t, (0, 0), (.3 * T, -1.5), (.55 * T, 2.2), (.8 * T, .4), T=T), 2.0 * self.m["tilt"] * wave_(t, T, 1, .2), y)
        for s, m in (("l", 1), ("r", -1)):
            h = self.hang_()
            h.update(fwd=h["fwd"] + 1.6 * e * wave_(t, T, 1, .20) * m + .8 * br, out=h["out"] + .7 * br - .5 * e * a * m, bend=h["bend"] + 2.2 * e * wave_(t, T, 1, .32 + .1 * m), wrist=h["wrist"] + 2.5 * wave_(t, T, 1, .40))
            p.arm[s] = h
            p.clavicle[s] = (1.0 * br, 0)
        return p

    def gait(self, ph, v, T, stance, heel, toe, lift, side, off=.60, narrow=.86, ahead=.52):
        """Ankle path and foot pitch through one step cycle. ph: 0 at heel strike. The planted foot moves back at exactly v.
        ahead: how much of the step is taken in front of the hips."""
        J, m = self.rig.J, side
        A = J["ankle"] * (narrow, 1, 1)
        ball, back = V3(A[0], J["ball"][1], 0), V3(A[0], A[1] + self.b.foot * .17, 0)
        reach = v * T * stance
        y0 = -reach * ahead

        def plant(x):
            """Stance, for x in cycle fractions."""
            th = np.where(x < .16 * stance, -heel * (1 - step(0, .16 * stance, x)), toe * np.clip((x - off * stance) / ((1 - off) * stance), 0, None) ** 1.6)
            piv = np.where((th < 0)[:, None], back, ball)
            r = A - piv
            c, s = np.cos(np.radians(th)), np.sin(np.radians(th))
            q = np.stack([r[:, 0], c * r[:, 1] - s * r[:, 2], s * r[:, 1] + c * r[:, 2]], 1)
            return piv + q + np.stack([0 * x, y0 + v * T * x, 0 * x], 1), th
        x = np.mod(ph, 1.0)
        at, th = plant(np.minimum(x, stance))
        sw = x > stance
        if sw.any():
            u = (x[sw] - stance) / (1 - stance)
            d = 1e-3
            p0, p1 = plant(np.array([stance]))[0][0], plant(np.array([0.0]))[0][0]
            v0, v1 = (p0 - plant(np.array([stance - d]))[0][0]) / d * (1 - stance), (plant(np.array([d]))[0][0] - p1) / d * (1 - stance)
            v0, v1 = v0 * (1, .55, .8), v1 * (1, .50, .3)
            h = [2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2]
            q = h[0][:, None] * p0 + h[1][:, None] * v0 + h[2][:, None] * p1 + h[3][:, None] * v1
            q[:, 2] += lift * (np.sin(np.pi * u ** .72) ** 1.5)
            at[sw] = q
            th[sw] = keys(u, (0, toe), (.30, toe * .92), (.72, -heel * .7), (1, -heel))
        return at * (m, 1, 1), th

    def walk(self):
        m, e, k = self.m, self.m["energy"], self.leg / .80
        v = m["speed"] * (self.leg / self.b_leg()) ** .5
        p, t, T = self.start(.90 * m["step"] * (self.who.get("cadence", 1.0)))
        f = t / T
        old = step(60, 75, self.b.age)
        for s, sd, o in (("l", 1, 0.0), ("r", -1, .5)):
            at, th = self.gait(f + o, v, T, .60 + .06 * old, 17 - 9 * old - 5 * step(9, 5, self.b.age), 46 - 18 * old, (.034 - .014 * old) * k, sd)
            p.foot[s] = dict(at=at, pitch=th, yaw=6 + 3 * old, knee=3)
        c1, c2 = np.cos(math.tau * f), np.cos(2 * math.tau * f)       # left foot strikes at 0
        s1 = np.sin(math.tau * f)
        b = m["bounce"]
        p.shift = p.shift + np.stack([.016 * k * s1 * (1 + old), .006 * k * np.cos(2 * math.tau * (f - .1)), .004 * k + .006 * k * (b - 1) * -np.cos(2 * math.tau * (f - .035))], 1)
        yaw = -5.5 * c1 * (.6 + .4 * e)
        p.pelvis = (2.5 + 1.0 * c2, -2.6 * np.sin(math.tau * (f - .03)) * (.7 + .3 * e), yaw)
        self.spine(p, (1.2 + .8 * np.cos(2 * math.tau * (f - .08)), 1.8 * s1, -yaw * .9), (1.0 + 1.0 * np.cos(2 * math.tau * (f - .12)), 1.4 * np.sin(math.tau * (f - .06)), -yaw * 1.05))
        p.look = (1.0 + 1.3 * np.cos(2 * math.tau * (f - .16)) * b, 1.3 * np.sin(math.tau * (f - .10)) * m["tilt"], 1.2 * np.sin(math.tau * (f - .2)) * e)
        A = (23 + 5 * (e - .9) * 2) * (1 - .45 * old)
        for s, sd in (("l", 1), ("r", -1)):
            sw = -np.cos(math.tau * (f - .025)) * sd       # opposite to the same side's leg
            lag = -np.cos(math.tau * (f - .085)) * sd
            h = self.hang_()
            h.update(fwd=-2 + m["slouch"] * .9 + A * sw, out=h["out"] + 1.5 - 1.0 * sw, bend=h["bend"] + 14 * step(-.6, 1.1, lag) * (.6 + .4 * e), turn=16 + 6 * step(-.3, 1, sw), wrist=6 + 5 * -np.cos(math.tau * (f - .15)) * sd)
            p.arm[s] = h
            p.clavicle[s] = (.8 * c2, 3.0 * sw * (.6 + .4 * e))
        self.fit(p)
        self.speeds["walk"] = v
        return p

    def b_leg(self):
        """A typical leg for this age, so tall people walk a touch faster."""
        return float(kit.table(self.b.age, [5, 10, 15, 21, 74], [.385, .565, .745, .785, .70]))

    def run(self):
        m, e, k = self.m, self.m["energy"], self.leg / .80
        v = m["run"] * (self.leg / self.b_leg()) ** .5
        old = step(60, 75, self.b.age)
        p, t, T = self.start(.64 * m["step"] ** .55 * (1 + .12 * old))
        f = t / T
        st = .33 + .15 * old
        for s, sd, o in (("l", 1, 0.0), ("r", -1, .5)):
            at, th = self.gait(f + o, v, T, st, 6, 54 - 20 * old, (.225 - .11 * old) * k, sd, .48, .72, .40)
            p.foot[s] = dict(at=at, pitch=th, yaw=3, knee=2)
        s1 = np.sin(math.tau * f)
        up = -np.cos(2 * math.tau * (f - st * .5))                     # lowest in mid-stance
        p.shift = p.shift + np.stack([.010 * k * np.sin(math.tau * (f + .08)), -.012 * k + 0 * f, (-.002 + .030 * up * m["bounce"] ** .5) * k], 1)
        yaw = -8 * np.cos(math.tau * (f - .04))
        lean = 6.5 - 2.5 * old
        p.pelvis = (lean + 2 * up, -3 * np.sin(math.tau * (f + .06)), yaw)
        self.spine(p, (lean * .5 + 1.5 * -up, 2.0 * s1, -yaw * .9), (lean * .35 + 1.2 * -np.cos(2 * math.tau * (f - st * .5 - .05)), 1.5 * s1, -yaw * 1.3))
        p.look = (3 + 1.8 * -np.cos(2 * math.tau * (f - st * .5 - .09)), 1.5 * s1 * m["tilt"], 0)
        for s, sd in (("l", 1), ("r", -1)):
            sw, lag = -np.cos(math.tau * (f - .02)) * sd, -np.cos(math.tau * (f - .07)) * sd
            p.arm[s] = dict(fwd=2 + (38 - 14 * old) * sw, out=self.out + 6 - 3 * sw, turn=12 + 10 * step(-.5, 1, sw), bend=94 - 18 * old + 12 * lag, roll=8, wrist=10)
            p.clavicle[s] = (2 + 1.5 * -up, 5 * sw)
        self.fit(p)
        self.speeds["run"] = v
        return p

    def talk(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.6 * m["tempo"] ** .6)
        a, b = wave_(t, T), wave_(t, T, 2, .1)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.012 * k * e * a, .002 * k * b, 0 * t], 1)
        p.pelvis = (0, -1.6 * e * a, 2.5 * e * wave_(t, T, 1, .1))
        self.spine(p, (1 + .8 * b, 1.2 * e * a, -1.5 * e * a), (.6 + 1.0 * wave_(t, T, 2, .2), 1.0 * e * a, -2.5 * e * wave_(t, T, 1, .15)))
        nod = keys(t, (0, 0), (.08 * T, 5), (.16 * T, -1), (.30 * T, 1), (.38 * T, 6), (.47 * T, -1.5), (.60 * T, 0), (.68 * T, 4), (.78 * T, -1), (.92 * T, .5), T=T)
        p.look = (nod * (.6 + .4 * e) + .1 * m["slouch"], keys(t, (0, 2), (.3 * T, 5), (.62 * T, -4), (.85 * T, 0), T=T) * m["tilt"], keys(t, (0, 0), (.22 * T, 6), (.5 * T, -5), (.75 * T, 3), T=T) * e)
        beat = keys(t, (0, 0), (.10 * T, 1), (.20 * T, .35), (.36 * T, 1.15), (.52 * T, .15), (.66 * T, .8), (.84 * T, .1), T=T)
        late = keys(t, (.04 * T, 0), (.15 * T, 1), (.25 * T, .35), (.41 * T, 1.15), (.57 * T, .15), (.71 * T, .8), (.89 * T, .1), T=T)
        p.arm["r"] = dict(fwd=22 + 12 * beat * e, out=self.out + 5 + 7 * beat, turn=18 - 20 * beat, bend=78 + 12 * late, roll=30 - 62 * late, wrist=4 - 14 * late, tilt=6 * late)
        soft = keys(t, (0, .2), (.25 * T, 0), (.40 * T, .9), (.55 * T, .3), (.70 * T, 1.0), (.88 * T, .3), T=T)
        p.arm["l"] = dict(fwd=16 + 8 * soft * e, out=self.out + 3 + 4 * soft, turn=30 - 12 * soft, bend=70 + 12 * soft, roll=38 - 40 * soft, wrist=8 - 10 * soft)
        p.clavicle = {"r": (2 * beat, 2 * beat), "l": (1.5 * soft, soft)}
        return p

    def listen(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.4 * m["tempo"] ** .6)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.010 * k + .004 * k * a, -.004 * k + 0 * t, 0 * t], 1)
        p.pelvis = (0, -2.0 - .5 * a, -3 + .8 * a)
        self.spine(p, (2 + .4 * br, 1.6, 1), (1.5 - 1.0 * br, 1.2, 1.5))
        nod = keys(t, (0, 0), (.16 * T, 8), (.25 * T, 0), (.36 * T, 6.5), (.48 * T, 0), (.72 * T, 0), (.80 * T, 4), (.90 * T, 0), T=T)
        p.look = (1.5 + nod * (.7 + .3 * e) + .1 * m["slouch"], keys(t, (0, 5), (.3 * T, 6.5), (.65 * T, 3), T=T) * m["tilt"], keys(t, (0, -2), (.45 * T, 2.5), (.75 * T, 0), T=T))
        # hands folded in front
        c = V3(0, -self.front(.60) - .035 * k, self.at_height(.12))
        up = np.stack([0 * t, 0 * t, .003 * k * br], 1)
        p.arm["l"] = dict(touch=self.on_chest(c + V3(-.012 * k, -.006 * k, .012 * k) + up), fingers=(-.80, -.42, -.35), palm=(-.35, .88, -.10), elbow=(.75, .45, -.7), reach=.60)
        p.arm["r"] = dict(touch=self.on_chest(c + V3(.010 * k, -.026 * k, -.012 * k) + up), fingers=(.80, -.36, -.42), palm=(.30, .90, .05), elbow=(-.75, .45, -.7), reach=.60)
        return p

    def front(self, h):
        """How far the clothes come forward at a height between the hips (0) and the shoulders (1)."""
        z = self.rig.J["hip"][2] + h * (self.rig.J["shoulder"][2] - self.rig.J["hip"][2])
        return self.who.get("_front", lambda z: self.b.trunk_loft.at(z)[1] + .016)(z)

    def at_height(self, h):
        J = self.rig.J
        return J["spine_01"][2] + h * (J["shoulder"][2] - J["spine_01"][2])

    def on_chest(self, points):
        points = np.broadcast_to(np.asarray(points, float), (self.n, 3))
        r = points - self.rig.head["spine_02"]
        return lambda M, H: H["spine_02"] + np.einsum("nij,nj->ni", M["spine_02"], r)

    def on_head(self, points):
        points = np.broadcast_to(np.asarray(points, float), (self.n, 3))
        r = points - self.rig.head["head"]
        return lambda M, H: H["head"] + np.einsum("nij,nj->ni", M["head"], r)

    def wave(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(2.3 * m["tempo"] ** .5)
        up = keys(t, (0, 0), (.06 * T, -.06), (.28 * T, 1.04), (.34 * T, 1), (.74 * T, 1), (T, 0))
        late = keys(t, (.03 * T, 0), (.10 * T, -.05), (.32 * T, 1.05), (.38 * T, 1), (.76 * T, 1), (T, 0))
        on = step(.26 * T, .36 * T, t) * step(.82 * T, .70 * T, t)
        sw = np.sin(math.tau * 3.0 * (t - .28 * T) / (.50 * T)) * on
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.012 * k * up, 0 * t, .006 * k * e * up], 1)
        p.pelvis = (0, -1.5 * up, -2 * up)
        self.spine(p, (-1 * up, -2.0 * up, -1.5 * up), (-1.5 * up, -2.5 * up + .8 * sw, -3 * up))
        p.look = (-3 * up + .12 * m["slouch"], (6 * up + 1.5 * sw) * m["tilt"], -5 * up)
        h, old = self.hang_(), step(58, 74, self.b.age)
        mix = lambda a, z, w=up: a + (z - a) * w
        p.arm["r"] = dict(fwd=mix(h["fwd"], 22), out=mix(h["out"], 78 - 26 * old) + 3 * sw, turn=mix(h["turn"], -78 + 14 * old), bend=mix(h["bend"], 92 + 14 * old, late) - 17 * sw * (.7 + .3 * e), roll=mix(h["roll"], 8, late), wrist=mix(h["wrist"], -4, late) + 0 * t, tilt=-15 * np.sin(math.tau * 3.0 * (t - .33 * T) / (.50 * T)) * on)
        p.clavicle = {"r": (13 * up, 2 * up), "l": (0, 0)}
        l = self.hang_()
        l.update(fwd=l["fwd"] - 3 * up, out=l["out"] + 3 * up, bend=l["bend"] + 5 * late)
        p.arm["l"] = l
        return p

    def cheer(self):
        e, m = self.m["energy"], self.m
        old = step(55, 72, self.b.age)
        hop = np.clip((e - .74) * 1.5, 0, 1) * (1 - old)               # the young leave the ground
        p, t, T = self.start(2.1 * m["tempo"] ** .4)
        k = self.leg / .80
        dip = keys(t, (0, 0), (.15 * T, 1), (.27 * T, -.10), (.44 * T, .55), (.54 * T, 0), (.70 * T, .10), (T, 0))
        air = np.where((t > .245 * T) & (t < .415 * T), np.sin(np.pi * np.clip((t - .245 * T) / (.17 * T), 0, 1)), 0) * hop
        toes = keys(t, (.18 * T, 0), (.28 * T, 1), (.40 * T, .3), (.46 * T, 0), (.56 * T, .5), (.80 * T, 0)) * (1 - .8 * old)
        rise = .055 * k * toes * (1 - .5 * hop)
        p.shift = p.shift + np.stack([0 * t, -.020 * k * dip, -.085 * k * dip * (.55 + .45 * min(e, 1.2)) * (1 - .5 * old) + rise + .115 * k * air * (.6 + .4 * min(e, 1.4))], 1)
        lift = .115 * k * air * (.6 + .4 * min(e, 1.4))
        J = self.rig.J
        for s, sd in (("l", 1), ("r", -1)):
            pitch = 24 * toes * (1 - .5 * hop) + 34 * air
            piv = V3(J["ankle"][0], J["ball"][1], 0)
            r = J["ankle"] - piv
            c, q = np.cos(np.radians(pitch)), np.sin(np.radians(pitch))
            at = piv + np.stack([0 * t + r[0], c * r[1] - q * r[2], q * r[1] + c * r[2]], 1) + V3(0, 0, 1) * lift[:, None] + V3(0, .05 * k, .03 * k) * air[:, None]
            p.foot[s] = dict(at=at * (sd, 1, 1), pitch=pitch, yaw=7, knee=6)
        up = keys(t, (0, 0), (.15 * T, -.18), (.31 * T, 1.05), (.40 * T, .94), (.52 * T, 1.0), (.70 * T, .96), (T, 0))
        late = keys(t, (.02 * T, 0), (.18 * T, -.15), (.35 * T, 1.06), (.45 * T, .90), (.56 * T, 1.0), (.72 * T, .96), (T, 0))
        shake = np.sin(math.tau * 3 * (t - .46 * T) / (.30 * T)) * step(.44 * T, .50 * T, t) * step(.78 * T, .72 * T, t)
        p.pelvis = (9 * np.maximum(dip, 0), 0, 0)
        self.spine(p, (8 * np.maximum(dip, 0) - 4 * up, 1.2 * shake, 0), (6 * np.maximum(dip, 0) - 5 * up, 0, 1.5 * shake))
        p.look = (6 * np.maximum(dip, 0) - 11 * up + .12 * m["slouch"], 2 * shake * m["tilt"], 0)
        mix = lambda a, z, w: a + (z - a) * w
        for s, sd in (("l", 1), ("r", -1)):
            h = self.hang_()
            p.arm[s] = dict(fwd=mix(h["fwd"], 24 + 10 * old, up), out=mix(h["out"], 136 - 48 * old, np.maximum(up, 0)) + 5 * shake * sd, turn=mix(h["turn"], -30 - 40 * old, up), bend=mix(h["bend"], 26 + 60 * old, late) - 6 * shake, roll=mix(h["roll"], -10, late), wrist=mix(h["wrist"], -8, late), tilt=8 * shake * sd)
            p.clavicle[s] = (20 * np.clip(up, 0, 1.1) * (1 - .4 * old), 0)
        self.fit(p)
        return p

    def think(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(4.0 * m["tempo"] ** .5)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([-.014 * k + .005 * k * a, 0 * t, 0 * t], 1)
        p.pelvis = (0, 2.2 + .5 * a, 3)
        self.spine(p, (.5 + .4 * br, -1.6, -1), (1 - 1.0 * br, -1.2, -2))
        p.look = (keys(t, (0, -5), (.35 * T, -8), (.60 * T, 1), (.80 * T, -1), T=T), keys(t, (0, -6), (.4 * T, -8), (.7 * T, -4), T=T) * (.6 + .4 * m["tilt"]), keys(t, (0, 9), (.36 * T, 13), (.62 * T, -4), (.82 * T, 1), T=T))
        b = self.b
        # the right hand holds the chin; the left forearm carries the right elbow
        chin = b.head_c + V3(-.040, -.335, -.455) * b.hh
        tap = keys(t, (0, 0), (.44 * T, 0), (.50 * T, 1), (.56 * T, 0), (.62 * T, 1), (.68 * T, 0), T=T) * .004 * k
        p.arm["r"] = dict(touch=self.on_head(chin + np.stack([0 * t, -tap, -tap], 1)), fingers=lambda M, H: np.einsum("nij,j->ni", M["head"], unit(V3(.42, .10, .90))), palm=lambda M, H: np.einsum("nij,j->ni", M["head"], unit(V3(.35, .92, -.15))), elbow=(-.34, -.22, -1), reach=.86, lift=.12)
        z = self.at_height(.20)
        p.arm["l"] = dict(touch=self.on_chest(V3(-.050 * k, -self.front(.55) - .030 * k, z) + np.stack([0 * t, 0 * t, .003 * k * br], 1)), fingers=(-.97, -.16, .05), palm=(-.05, .95, .15), elbow=(.75, .30, -.75), reach=.5)
        p.clavicle = {"r": (2, 7), "l": (0, 5)}
        return p

    def worried(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.0 * m["tempo"] ** .4)
        a, q = wave_(t, T), wave_(t, T, 3)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.013 * k * a * (.6 + .4 * e), .004 * k + .002 * k * wave_(t, T, 2), -.012 * k + 0 * t], 1)
        p.pelvis = (-1, -1.8 * a, 2 * wave_(t, T, 1, .1))
        self.spine(p, (4 + .5 * q, 1.3 * a, -1.5 * a), (6 + .7 * wave_(t, T, 3, .1), .8 * a, -1 * a))
        p.look = (8 + keys(t, (0, 2), (.2 * T, -5), (.42 * T, 3), (.65 * T, -4), (.85 * T, 3), T=T), keys(t, (0, 3), (.5 * T, -3), T=T) * m["tilt"], keys(t, (0, 0), (.16 * T, 14), (.30 * T, 12), (.48 * T, -2), (.62 * T, -15), (.76 * T, -12), (.92 * T, 0), T=T))
        c = V3(0, -self.front(.85) - .050 * k, self.at_height(.48))
        w1, w2 = wave_(t, T, 3, 0), wave_(t, T, 3, .25)
        o = np.stack([.006 * k * w1, .004 * k * w2, .008 * k * w2], 1)
        p.arm["l"] = dict(touch=self.on_chest(c + V3(.004 * k, -.004 * k, .012 * k) + o), fingers=np.stack([-.80 + .08 * w1, -.40 + 0 * t, .38 + .12 * w2], 1), palm=np.stack([-.45 + 0 * t, .75 + .1 * w1, -.35 + 0 * t], 1), elbow=(.55, .30, -.85), reach=.55)
        p.arm["r"] = dict(touch=self.on_chest(c + V3(0, -.024 * k, -.006 * k) - o * .8), fingers=np.stack([.80 + .08 * w1, -.28 + 0 * t, .42 - .12 * w2], 1), palm=np.stack([.30 + 0 * t, .85 - .1 * w1, .15 + 0 * t], 1), elbow=(-.55, .30, -.85), reach=.55)
        p.clavicle = {s: (8 + 1.2 * wave_(t, T, 3, .15), 5) for s in "lr"}
        return p

    # -- sitting: the hips go down to a seat that fits, straight above the root

    def sit(self, p, lean=0.0, apart=1.0, forward=0.0):
        J = self.rig.J
        s = self.m["slouch"]
        apart = .15 if self.who.get("_skirted") else apart          # in a skirt, knees together
        p.shift = np.tile(V3(0, self.seat_y - forward, self.seat - J["hip"][2]), (p.n, 1))
        reach = self.S.lt
        for sd, m in (("l", 1), ("r", -1)):
            at = V3(J["hip"][0] * (1.10 + .25 * (apart - 1)), J["hip"][1] + self.seat_y - reach * .985, J["ankle"][2] + self.lift)
            p.foot[sd] = dict(at=at * (m, 1, 1), yaw=6, knee=5 * apart, pitch=0)
        p.pelvis = (-4 + lean * .3, 0, 0)
        self.lean = (3 + .2 * s + lean * .3, 2 + .45 * s + lean * .4, .3 * s)
        self.spine(p)

    def sit_idle(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.8 * m["tempo"] ** .6)
        self.sit(p)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        self.spine(p, (.4 * br, 1.0 * e * a, 0), (-1.2 * br, .6 * e * a, 1.0 * e * a))
        p.look = (keys(t, (0, 1), (.3 * T, -3), (.6 * T, 3), T=T), 3 * m["tilt"] * wave_(t, T, 1, .15), keys(t, (0, 0), (.2 * T, 10), (.42 * T, 8), (.62 * T, -9), (.82 * T, -7), T=T) * (.6 + .4 * e))
        J = self.rig.J
        for sd, sg in (("l", 1), ("r", -1)):
            top = J["hip"] + (J["knee"] - J["hip"]) * .70 + V3(-.012 * k, -self.b.g["knee_r"] * 1.10 - .012 * k, 0)
            r = top * (sg, 1, 1) - self.rig.head["thigh_" + sd]
            b = "thigh_" + sd
            p.arm[sd] = dict(touch=(lambda b, r: lambda M, H: H[b] + np.einsum("nij,j->ni", M[b], r) + V3(0, 0, .006 * k))(b, r), fingers=(-.26 * sg, -.96, -.10), palm=(0, 0, -1), elbow=(.62 * sg, .62, -.48), reach=.45, lift=.12)
        if self.b.age < 8:                 # small feet can't keep still
            for sd, lag in (("l", 0), ("r", .5)):
                tap = np.maximum(wave_(t, T, 2, lag), 0) ** 2
                f = p.foot[sd]
                f["pitch"] = -13 * tap
                f["at"] = f["at"] + np.stack([0 * t, 0 * t, .004 * tap], 1)
        return p

    def desk(self, p, look_down, lean):
        self.sit(p, lean=lean)
        J = self.rig.J
        self.desk_y = J["hip"][1] + self.seat_y - self.b.trunk_loft.at(J["spine_02"][2])[1] - .20 * self.H * .62
        p.look = (look_down, 0, 0)

    def sit_write(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.2 * m["tempo"] ** .5)
        self.desk(p, 24, 15)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        self.spine(p, (.4 * br, -2, 0), (-.9 * br, -2.5, 3 + 1.0 * a))
        p.look = (25 + keys(t, (0, 0), (.7 * T, 1.5), (.86 * T, -2), T=T), -5 * m["tilt"] - 1.2 * a, -5 + keys(t, (0, 4), (.78 * T, -4), (.90 * T, 3), T=T))
        # the pen moves along a line, then back to the margin
        u = keys(t, (0, 0), (.78 * T, 1), (.90 * T, .02), T=T)
        jig = wave_(t, T, 9) * step(0, .05, u) * step(.86 * T, .76 * T, t)
        w = np.stack([-.070 * k + .058 * k * u, self.desk_y - .020 * k + .0045 * k * jig, self.table + .016 * k + .012 * k * step(.76 * T, .82 * T, t) * step(.97 * T, .89 * T, t) + .002 * k * jig], 1)
        p.arm["r"] = dict(touch=w, fingers=(.50, -.74, -.38), palm=(.62, .20, -.72), elbow=(-.72, .45, -.55), reach=.66, lift=.12)
        p.arm["l"] = dict(touch=np.stack([.105 * k + 0 * t, self.desk_y + .012 * k + 0 * t, self.table + .008 * k + 0 * t], 1), fingers=(-.72, -.70, 0), palm=(0, 0, -1), elbow=(.75, .45, -.50), reach=.50, lift=.12)
        p.clavicle = {"r": (2, 6), "l": (1, 6)}
        return p

    def sit_type(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(2.8 * m["tempo"] ** .4)
        self.desk(p, 8, 7)
        br = wave_(t, T, 1, .3)
        k = self.H / 1.6
        self.spine(p, (.4 * br, 0, 0), (-1.0 * br, .5 * wave_(t, T), 0))
        p.look = (keys(t, (0, 8), (.45 * T, 7), (.62 * T, 17), (.78 * T, 16), (.92 * T, 8), T=T), 1.5 * m["tilt"] * wave_(t, T), keys(t, (0, 3), (.4 * T, -4), (.7 * T, 1), T=T))
        for sd, sg, seed in (("l", 1, 1), ("r", -1, 4)):
            r = np.random.default_rng(seed)
            hits = np.sort(r.uniform(0, T, 9))
            tap = sum(np.exp(-(((t - h + T / 2) % T - T / 2) / .045) ** 2) for h in hits)
            x = keys(t, *[(T * (i + .5) / 5, r.uniform(-1, 1)) for i in range(5)], T=T)
            p.arm[sd] = dict(touch=np.stack([sg * (.082 * k) + .014 * k * x, self.desk_y + .010 * k + .006 * k * x * sg, self.table + .034 * k - .013 * k * np.clip(tap, 0, 1)], 1), fingers=np.stack([-.16 * sg + .04 * x, -.95 + 0 * t, -.20 - .10 * np.clip(tap, 0, 1)], 1), palm=(-.10 * sg, -.10, -1), elbow=(.66 * sg, .55, -.52), reach=.62, lift=.10)
            p.clavicle[sd] = (1, 5)
        return p

    # -- things in hand

    def read(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(4.0 * m["tempo"] ** .4)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([.012 * k + .004 * k * a, 0 * t, 0 * t], 1)
        p.pelvis = (-1, -2 - .5 * a, 1)
        self.spine(p, (.5 * br, 1.5, 0), (1.5 - 1.1 * br, 1.2 + .4 * a, 0))
        scan = keys(t, (0, -4), (.36 * T, 4), (.44 * T, -4), (.86 * T, 4), (.96 * T, -3.6), T=T)
        p.look = (22 + 1.0 * wave_(t, T, 1, .1), 2.5 * m["tilt"], -scan)
        c = V3(0, -self.front(.9) - .165 * k, self.at_height(.60)) + np.stack([0 * t, 0 * t, .003 * k * br], 1)
        self.book = c
        for sd, sg in (("l", 1), ("r", -1)):
            p.arm[sd] = dict(touch=self.on_chest(c + V3(sg * .100 * k, .018 * k, -.028 * k)), fingers=(-.42 * sg, -.70, .56), palm=(-.60 * sg, -.10, .62), elbow=(.55 * sg, .25, -.90), reach=.55, lift=.12)
            p.clavicle[sd] = (1, 5)
        return p

    def phone(self):
        e, m = self.m["energy"], self.m
        p, t, T = self.start(3.6 * m["tempo"] ** .5)
        a, br = wave_(t, T), wave_(t, T, 1, .3)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([-.016 * k + .004 * k * a, 0 * t, 0 * t], 1)
        p.pelvis = (0, 2.6 + .5 * a, 4)
        self.spine(p, (1.5 + .4 * br, -1.8, -1), (4 - .9 * br, -1.6, -2))
        p.look = (24 + keys(t, (0, 0), (.4 * T, 2), (.7 * T, -2), T=T), -3 * m["tilt"], -7 + 1.5 * a)
        tilt = keys(t, (0, 0), (.30 * T, 1), (.42 * T, 0), (.66 * T, 1), (.78 * T, 0), T=T)
        c = V3(-.052 * k, -self.front(.9) - .185 * k, self.at_height(.72))
        p.arm["r"] = dict(touch=self.on_chest(c + np.stack([0 * t, 0 * t, .003 * k * br + .002 * k * tilt], 1)), fingers=np.stack([.30 + 0 * t, -.42 - .05 * tilt, .86 + 0 * t], 1), palm=np.stack([.34 + 0 * t, .80 + 0 * t, .42 + .06 * tilt], 1), elbow=(-.45, .20, -.95), reach=.60, lift=.12)
        p.arm["l"].update(bend=p.arm["l"]["bend"] + 6 + 2 * a, fwd=p.arm["l"]["fwd"] + 1.5 * a)
        p.clavicle["r"] = (2, 6)
        return p

    def point(self):
        """An open hand, which is the polite way to point here."""
        e, m = self.m["energy"], self.m
        p, t, T = self.start(2.2 * m["tempo"] ** .5)
        up = keys(t, (0, 0), (.09 * T, -.08), (.30 * T, 1.05), (.37 * T, 1), (.70 * T, 1.0), (T, 0))
        late = keys(t, (.03 * T, 0), (.14 * T, -.10), (.35 * T, 1.06), (.42 * T, 1), (.72 * T, 1.0), (T, 0))
        beat = np.exp(-((t - .52 * T) / (.05 * T)) ** 2)
        k = self.H / 1.6
        p.shift = p.shift + np.stack([-.012 * k * up, -.010 * k * up, 0 * t], 1)
        p.pelvis = (0, 1.2 * up, -6 * up)
        self.spine(p, (.5 * up, .5 * up, -4 * up), (1.5 * up, 0 * t, -7 * up))
        p.look = (keys(t, (0, 0), (.2 * T, -1), (.5 * T, 0), (.58 * T, 3), (T, 0)) + .12 * m["slouch"], 2 * up * m["tilt"], keys(t, (0, 0), (.22 * T, -30), (.52 * T, -30), (.66 * T, -4), (.8 * T, 0), (T, 0)))
        h = self.hang_()
        mix = lambda a, z, w=up: a + (z - a) * w
        p.arm["r"] = dict(fwd=mix(h["fwd"], 74) + 2 * beat, out=mix(h["out"], 24), turn=mix(h["turn"], 0), bend=mix(h["bend"], 13, late) - 3 * beat, roll=mix(h["roll"], -38, late), wrist=mix(h["wrist"], -6, late), tilt=5 * late)
        p.clavicle = {"r": (5 * up, 8 * up), "l": (0, 0)}
        l = self.hang_()
        l.update(fwd=l["fwd"] - 4 * up, bend=l["bend"] + 5 * late)
        p.arm["l"] = l
        return p

    def drive_idle(self):
        """At the wheel of a bus: a big flat wheel, small corrections, one look at the left mirror."""
        p, t, T = self.start(6.0)
        self.sit(p, lean=-1, apart=1.6)
        k = self.H / 1.6
        br = wave_(t, T, 2, .2)
        self.wheel = dict(at=V3(0, self.seat_y + self.rig.J["hip"][1] - .435 * k, self.seat + .215 * k), radius=.225 * k ** .5, tilt=24.0)
        look = keys(t, (.44 * T, 0), (.52 * T, 1), (.62 * T, 1), (.71 * T, 0))
        steer = keys(t, (0, 0), (.12 * T, 7), (.26 * T, -4), (.40 * T, 2), (.58 * T, 0), (.74 * T, -8), (.88 * T, 4), T=T)
        self.spine(p, (.4 * br, .10 * steer, 1.5 * look), (-1.0 * br, .12 * steer, 5 * look))
        p.look = (3 + 2 * look + .6 * br, 1.5 * wave_(t, T) - 2 * look, 44 * look + keys(t, (0, 0), (.14 * T, 4), (.30 * T, -5), (.44 * T, 0), (.74 * T, 0), (.84 * T, -5), T=T) * (1 - look))
        w = self.wheel
        R = kit.rot("x", w["tilt"])        # the far edge is higher
        for sd, sg, a0 in (("l", 1, 8), ("r", -1, 172)):
            a = np.radians(a0 + steer)
            rim = np.stack([np.cos(a), -np.sin(a), 0 * a], 1) * w["radius"]
            tan = np.stack([np.sin(a), np.cos(a), 0 * a], 1) * -sg
            fing = unit(-rim * .62 + tan * w["radius"] * .55 + V3(0, 0, -.10) * w["radius"])
            p.arm[sd] = dict(touch=w["at"] + (rim * 1.0 + V3(0, 0, .010 * k)) @ R.T, fingers=fing @ R.T, palm=np.tile(R @ V3(-.25 * sg, 0, -1), (self.n, 1)), elbow=(.55 * sg, .30, -.85), reach=.42, lift=.14)
            p.clavicle[sd] = (1, 7)
        J = self.rig.J
        p.foot["r"]["at"] = p.foot["r"]["at"] + V3(.03 * k, -.045 * k, .020 * k)
        p.foot["r"]["pitch"] = -12 + 3 * wave_(t, T, 1, .1)
        return p

    def make(self, names=None):
        """name -> (quaternions per bone, pelvis movement, frames)."""
        out = {}
        for k in names or self.ALL + self.who.get("extra_clips", []):
            p = getattr(self, k)()
            self.finish(p, k)
            q, loc, R, H = self.S.channels(p)
            out[k] = dict(q=q, loc=loc, R=R, H=H, n=p.n)
        return out

    def finish(self, p, name):
        """A last change to a pose before it is solved."""


class Rolling(Clips):
    """The same clips for someone who uses a wheelchair: seated throughout, and walk and run push the wheels."""

    def stand(self, p, drop=0.0):
        self.sit(p)
        self.still = p.shift.copy(), p.pelvis, {s: dict(f) for s, f in p.foot.items()}
        p.look = (.12 * self.m["slouch"], 0, 0)
        p.arm = {"l": self.hang_(), "r": self.hang_()}

    def hang_(self, **_):
        """The arm at rest: a hand on the thigh, as joint angles, so that every gesture can start and end there."""
        if not hasattr(self, "_lap"):
            q, J, k, out = Pose(1), self.rig.J, self.H / 1.6, 5.0
            self.sit(q)
            _, H, M = self.S.solve(q)
            S, C = H["upperarm_l"][0], M["clavicle_l"][0]
            goal = V3(J["knee"][0] + .012 * k, J["hip"][1] + self.seat_y - self.S.lt * .66 + self.hand * .45, self.seat + self.b.g["knee_r"] * 1.12 + .030 * k)

            def wrist(v):
                up = C @ turn("x", -v[0])[0] @ turn("y", -out)[0] @ turn("z", -v[1])[0]
                return S + up @ V3(0, 0, -self.S.lu) + up @ turn("x", -v[2])[0] @ V3(0, 0, -self.S.lf)
            v = np.array((10.0, 22.0, 60.0))
            for _ in range(20):
                D = np.stack([wrist(v + e) - wrist(v) for e in np.eye(3)], 1)
                v = np.clip(v + np.clip(np.linalg.lstsq(D, goal - wrist(v), rcond=None)[0], -12, 12), (-60, -10, 15), (70, 60, 130))
            self._lap = dict(fwd=v[0], out=out, turn=v[1], bend=v[2], roll=84.0, wrist=-(86 - v[0] - v[2]))
        return dict(self._lap)

    def finish(self, p, name):
        """Keep the hips on the cushion and the feet on the footplate, whatever the standing version of the clip does."""
        if name in ("idle", "walk", "run") or name.startswith("sit"):
            return
        shift, pelvis, p.foot = self.still
        p.shift = shift + (p.shift - shift) * (.30, .30, 0)
        p.pelvis = tuple(a + b * c for a, b, c in zip(pelvis, p.pelvis, (.30, .20, .30)))
        if name in ("wave", "point", "phone"):
            p.arm["l"] = self.hang_()

    def rim(self, sg, a, off=0.0):
        """A hand on the push rim, a degrees forward of the top. off: 0 on the rim, 1 swung clear of it."""
        c, J = CHAIR, self.rig.J
        a, off = np.broadcast_arrays(np.asarray(a, float), np.asarray(off, float))
        s, o = np.sin(np.radians(a)), np.cos(np.radians(a))
        r = c["rim"] + .010 - .045 * off
        at = np.stack([sg * (self.b.g["hip_w"] + c["side"] + .008 + .030 * off), J["hip"][1] + self.seat_y + c["back"] - r * s, c["wheel"] + r * o], 1)
        along, inward = np.stack([0 * a, -o, -s], 1), np.stack([0 * a, s, -o], 1)
        down = V3(0, .10, -1) * (.35 * step(10, -20, a) + 1.0 * off)[:, None]          # behind the top, and while swinging back, the wrist stays loose
        return dict(touch=at, fingers=along * .80 + inward * .56 + down + V3(-.06 * sg, 0, 0), palm=inward * .72 + V3(-.62 * sg, 0, 0), elbow=(.62 * sg, .75, -.20), reach=.48, lift=.12)

    def idle(self):
        e = self.m["energy"]
        p, t, T = self.start(3.6 * self.m["tempo"] ** .7)
        a, br = wave_(t, T), wave_(t, T, 1, .30)
        self.spine(p, (2 + .4 * br, 1.0 * e * a, 0), (1.5 - 1.2 * br, .7 * e * a, -1.0 * e * a))
        p.look = (keys(t, (0, 0), (.3 * T, -1.5), (.55 * T, 2.2), (.8 * T, .4), T=T), 2.0 * wave_(t, T, 1, .2), keys(t, (0, 0), (.22 * T, 8), (.40 * T, 7), (.62 * T, -7), (.80 * T, -5), T=T) * e)
        for s, m in (("l", 1), ("r", -1)):
            p.arm[s] = self.rim(m, 10 + 1.2 * a + 2 * m)
            p.clavicle[s] = (1.0 * br, 4)
        return p

    def push(self, name, v, T, hold, lean):
        """One push on both rims: the hands travel with the wheel, let go, and swing back underneath."""
        p, t, T = self.start(T)
        f = t / T
        x = np.mod(f, 1.0)
        rate = math.degrees(v / CHAIR["wheel"])                        # how fast the wheel turns, degrees a second
        a0, a1 = -20.0, -20.0 + rate * hold * T
        u, s = np.clip((x - hold) / (1 - hold), 0, 1), rate * (1 - hold) * T * .75
        back = (2 * u ** 3 - 3 * u ** 2 + 1) * a1 + (u ** 3 - 2 * u ** 2 + u) * s + (3 * u ** 2 - 2 * u ** 3) * a0 + (u ** 3 - u ** 2) * s
        a, off = np.where(x <= hold, a0 + rate * x * T, back), np.sin(np.pi * u) ** 1.3
        L = lean[0] + lean[1] * np.cos(math.tau * (f - hold - .03))    # the trunk follows the push
        p.pelvis = (-4 + .25 * L, 0, 0)
        self.spine(p, (.40 * L - 2, 0, 0), (.45 * L - 1, 0, 0))
        p.look = (2 + .22 * lean[1] * np.cos(math.tau * (f - hold - .12)), 0, 0)
        for sd, sg in (("l", 1), ("r", -1)):
            p.arm[sd] = self.rim(sg, a, off)
            p.clavicle[sd] = (2 + 3 * off, 7 + 6 * np.cos(math.tau * (f - hold)))
        self.speeds[name] = v
        return p

    def walk(self):
        return self.push("walk", .95, 1.10, .385, (9, 5))

    def run(self):
        return self.push("run", 1.90, .667, .32, (17, 7))


def clips_for(rig, who, out):
    return (Rolling if who.get("rolls") else Clips)(rig, who, out)
