"""The Loop bike and what its riders need: gripping hands, a helmet, a child's seat, and the sign where you park. Registered by kit_street.py.

The bike is seen from half a metre away, over its own handlebars, so the front end has the detail. Everything that moves is
its own part with its origin on its hinge: steer (fork, bars and basket), wheel_f, wheel_r, crank, pedal_l, pedal_r, saddle,
bell, stand. web/src/cycle.js puts it together; the numbers in RIDE are the ones it uses.
"""
import math

import kit_util as K
import ll
import numpy as np
import people_kit as P
from kit_cars import DRAFT, LAMP, RED, RUBBER
from kit_rides import SIZE
from mathutils import Matrix, Vector

R = 0.335                                       # the wheels
FRONT, REAR = -0.560, 0.500                     # their axles
BB = Vector((0, 0.070, 0.285))                  # the crank axle
CRANK = 0.165
LEAN = math.radians(20)                         # how far back the steering axis leans
AXIS = Vector((0, math.sin(LEAN), math.cos(LEAN)))
FOOT = Vector((0, FRONT, R)) + 0.050 * Vector((0, math.cos(LEAN), -math.sin(LEAN)))      # the point of the axis nearest the front axle
SEAT = Vector((0, 0.232, 0.735))                # the top of the seat tube
SADDLE = 0.165                                  # how far the saddle's top is above it, for someone 1.6 m tall
GRIP = Vector((0.262, -0.118, 1.040))           # the middle of the left grip
SWEEP = math.radians(33)                        # how far back the grips point
RIDE = dict(r=R, front=FRONT, rear=REAR, bb=tuple(BB), crank=CRANK, lean=LEAN, grip=tuple(GRIP), sweep=SWEEP, seat=tuple(SEAT), saddle=SADDLE)
GREEN, CREAM, TAN = "loop_green", "loop_cream", ll.mix("terracotta", "timber", 0.55)


def on_axis(z):
    return FOOT + AXIS * ((z - FOOT.z) / AXIS.z)


def tube(name, pts, r, color="steel", mat="LL_Metal", sides=8, caps=True, step=0):
    """A pipe through points. With step it's a smooth curve with that many pieces between points, and its thickness changes as smoothly."""
    n = len(pts)
    if step:
        pts = K.spline(pts, step)
        if hasattr(r, "__len__"):
            r = np.interp(np.linspace(0, n - 1, len(pts)), range(n), r).tolist()
    return ll.tube(name, pts, r, color, mat, sides=sides, caps=caps)


def wheel(name, y, hub_w, sides=36):
    """Spokes that cross, a rim with a cream stripe and a tyre with a pale wall."""
    r, t = R, 0.0205
    ring = lambda rad, a, x=0.0: (x, rad * math.cos(a), rad * math.sin(a))
    turn = [k * math.tau / sides for k in range(sides)]
    prof = [(r - 0.034, -0.0125, "steel", "LL_Metal"), (r - 0.026, -0.0165, CREAM, "LL_Paint"), (r - 0.014, -t, RUBBER, "LL_Paint"), (r - 0.003, -0.012, RUBBER, "LL_Paint"), (r, 0, RUBBER, "LL_Paint")]
    prof = prof + [(a, -b, c, m) for a, b, c, m in prof[-2::-1]] + [(r - 0.042, 0, "steel", "LL_Metal")]
    parts, n = [], len(prof)
    for k in range(n):
        (r0, x0, c, m), (r1, x1, c1, m1) = prof[k], prof[(k + 1) % n]
        col, mat = (c, m) if k < n / 2 - 1 else (c1, m1)
        vs = [ring(q, a, x) for a in turn for q, x in ((r0, x0), (r1, x1))]
        fs = [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * sides), (2 * i + 2) % (2 * sides)) for i in range(sides)]
        o = ll.mesh("tyre", vs, fs, col, mat, smooth=True)
        parts.append(o)
    w = ll.join("rim", parts)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(w.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(w.data)
    bm.free()
    ll.shade(w, 50)
    parts = [w, tube("hub", [(-hub_w / 2, 0, 0), (-hub_w * 0.36, 0, 0), (hub_w * 0.36, 0, 0), (hub_w / 2, 0, 0)], [0.007, 0.007, 0.007, 0.007], sides=8), tube("hub", [(-hub_w * 0.36, 0, 0), (-hub_w * 0.33, 0, 0), (-hub_w * 0.2, 0, 0), (hub_w * 0.2, 0, 0), (hub_w * 0.33, 0, 0), (hub_w * 0.36, 0, 0)], [0.024, 0.024, 0.015, 0.015, 0.024, 0.024], sides=12)]
    n = 28
    for k in range(n):
        a = k * math.tau / n
        x, lead = hub_w * 0.33 * (1 if k % 2 else -1), a + 0.62 * (1 if (k // 2) % 2 else -1)
        parts.append(ll.tube("spoke", [ring(0.022, lead, x), ring(r - 0.036, a, x * 0.08)], 0.0016, ll.mix("steel", "white", 0.45), "LL_Metal", sides=3, caps=False))
    parts.append(tube("valve", [ring(r - 0.036, 0.11), ring(r - 0.075, 0.11)], 0.003, "charcoal", "LL_Paint", 5))
    parts.append(K.place(K.slab("reflector", (0.012, 0.055, 0.020), (0, 0, 0), "orange", "LL_Emit", r=0.004), (0, 0, r * 0.62), (0, 0, 0)))
    return K.place(ll.join(name, parts), (0, y, r))


def mudguard(y, a0, a1, color=CREAM, gap=0.016, w=0.029, n=18):
    """A curved strip with a rolled edge, from a0 to a1 degrees: 0 points forwards, 90 up."""
    vs, rr, row = [], R + gap, [(-w, -0.014), (-w * 1.02, -0.009), (-w * 0.6, -0.0015), (0, 0), (w * 0.6, -0.0015), (w * 1.02, -0.009), (w, -0.014)]
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        vs += [(x, y - (rr + q) * math.cos(a), R + (rr + q) * math.sin(a)) for x, q in row]
    m = len(row)
    g = ll.mesh("mudguard", vs, [(m * i + k, m * i + k + 1, m * i + k + m + 1, m * i + k + m) for i in range(n) for k in range(m - 1)], color, "LL_Gloss", smooth=True)
    if g.data.polygons[n * 3].normal.z < 0:
        g.data.flip_normals()
    ll.shade(g, 60)
    return K.double(g)


def grip_frame(side):
    """Where a hand sits: x outwards along the grip, y back towards the rider, z up."""
    s, c = math.sin(SWEEP), math.cos(SWEEP)
    x, z = Vector((side * c, s, -0.05)).normalized(), Vector((0, 0, 1))
    y = z.cross(x).normalized() * side
    z = x.cross(y).normalized() * side
    return x, y, z


def basket(at, w, d, h):
    """Rattan on a frame, with a folded blanket inside. Kaki rides here."""
    x0, y0, z0 = at
    cane, dark = ll.mix("timber", "cream", 0.30), ll.mix("timber", "bark", 0.45)
    parts = []

    def ring(t, grow=0.0):
        k = 0.80 + 0.20 * t                      # narrower at the foot
        return [(x0 + x, y0 + y, z0 + h * t) for x, y in K.rrect(-w / 2 * k - grow, -d / 2 * k - grow, w / 2 * k + grow, d / 2 * k + grow, 0.055 * k, 4)]
    inner = K.loft("inside", [ring(t, -0.006) for t in (0.02, 0.35, 0.7, 0.985)], ll.mix(cane, "bark", 0.25), "LL_Paint", caps=(True, False), angle=50)
    inner.data.flip_normals()
    parts.append(K.double(inner))
    rows = 9
    for k in range(rows):
        t = (k + 0.5) / rows
        q = ring(t)
        wave = [(px + (px - x0) * 0.022 * math.sin((i + k) * math.pi), py + (py - y0) * 0.022 * math.sin((i + k) * math.pi), pz) for i, (px, py, pz) in enumerate(q)]
        parts.append(ll.tube("weave", wave, h / rows * 0.47, K.vary(cane if k % 3 else dark, 0.05), sides=5, closed=True))
    n = len(ring(0))
    for i in range(0, n, 2):
        parts.append(ll.tube("stake", [ring(0)[i], ring(1.0, 0.004)[i]], 0.0042, dark, sides=4, caps=False))
    parts.append(ll.tube("rim", ring(1.0, 0.003), 0.0095, ll.mix(cane, "white", 0.12), sides=7, closed=True))
    parts.append(ll.tube("rim", ring(0.94, 0.006), 0.0055, dark, sides=5, closed=True))
    # a blanket, so she doesn't rattle
    b = K.stack("blanket", K.rrect(-w * 0.36, -d * 0.35, w * 0.36, d * 0.35, 0.04, 3), [(0.02, 0.0), (0.0, 0.012), (0.0, 0.030), (0.012, 0.043), (0.05, 0.040)], "loop_yellow", "LL_Cloth", at=(x0, y0, z0 + 0.008), angle=60)
    parts.append(b)
    # leather straps to the bars, and the badge on the front
    for s in (-1, 1):
        parts.append(K.slab("strap", (0.018, 0.006, 0.075), (x0 + s * w * 0.24, y0 + d / 2 + 0.007, z0 + h - 0.070), TAN, "LL_Cloth", r=0.002))
    f = y0 - d / 2 * 0.93 - 0.020
    parts += [K.lathe("badge", [(0.036, 0), (0.036, 0.004), (0.032, 0.006), (0, 0.006)], (x0, f, z0 + h * 0.60), GREEN, "LL_Gloss", sides=20, rot=(97, 0, 0))]
    for sx in (-0.0125, 0.0035):
        parts.append(K.place(K.decal("L", [(sx, -0.012), (sx + 0.0105, -0.012), (sx + 0.0105, -0.0075), (sx + 0.0045, -0.0075), (sx + 0.0045, 0.013), (sx, 0.013)], (0, 0, 0), CREAM), (x0, f - 0.0068, z0 + h * 0.60 - 0.0006), (7, 0, 0)))
    return parts


@K.asset("vehicles", "SM_LoopBike", views=[(58, 0.20, 1.15), (236, 0.30, 1.15), (180, 0.62, 2.3, (0, -0.22, 1.0)), (20, 0.35, 2.2, (0, -0.4, 0.95)), (90, 0.05, 1.2)], size=SIZE, ao=False)
def loop_bike():
    """A step-through city bike in the bus's own green and cream."""
    seat_dir = (SEAT - BB).normalized()
    top, low = on_axis(0.868), on_axis(0.700)
    f = [tube("head", [low - AXIS * 0.012, low, low + AXIS * 0.012, top - AXIS * 0.012, top, top + AXIS * 0.008], [0.027, 0.027, 0.0235, 0.0235, 0.027, 0.027], GREEN, "LL_Gloss", 14),
         tube("down", [low + AXIS * 0.035, (0, -0.235, 0.480), (0, -0.085, 0.330), tuple(BB)], 0.0215, GREEN, "LL_Gloss", 12, False, 7),
         tube("down", [low + AXIS * 0.110, (0, -0.215, 0.595), (0, -0.030, 0.475), tuple(BB.lerp(SEAT, 0.46))], 0.0165, GREEN, "LL_Gloss", 10, False, 7),
         tube("seat_tube", [BB, SEAT - seat_dir * 0.02, SEAT - seat_dir * 0.019, SEAT], [0.0175, 0.0175, 0.0215, 0.0215], GREEN, "LL_Gloss", 12), tube("bracket", [BB - Vector((0.037, 0, 0)), BB + Vector((0.037, 0, 0))], 0.0265, GREEN, "LL_Gloss", 14)]
    f.append(tube("clamp", [SEAT + Vector((0.022, 0.004, -0.010)), SEAT + Vector((0.040, 0.006, -0.010))], 0.005, sides=6))
    for s in (-1, 1):
        axle = Vector((s * 0.066, REAR, R))
        f += [tube("chainstay", [BB + Vector((s * 0.024, 0.022, 0)), (s * 0.050, 0.25, 0.300), axle], [0.0115, 0.0105, 0.009], GREEN, "LL_Gloss", 8, True, 4), tube("seatstay", [SEAT + Vector((s * 0.014, 0.004, -0.045)), (s * 0.050, 0.345, 0.590), axle], [0.0095, 0.009, 0.0085], GREEN, "LL_Gloss", 8, True, 4)]
        f += [tube("stay", [(s * 0.069, REAR, R), (s * 0.030, REAR + (R + 0.012) * 0.62, R + (R + 0.012) * 0.78)], 0.0024, sides=4, caps=False), tube("nut", [(s * 0.062, REAR, R), (s * 0.082, REAR, R)], 0.0085, sides=6)]
    f.append(mudguard(REAR, 12, 172))
    f.append(tube("bridge", [(-0.036, 0.292, 0.645), (0.036, 0.292, 0.645)], 0.007, GREEN, "LL_Gloss", 8))
    # chain, its case and the hub's little bell-shaped guard
    case = K.plate("case", K.round_poly([(-0.045, 0.200, 0.075), (0.10, 0.205, 0.05), (REAR - 0.01, R - 0.043, 0.04), (REAR + 0.045, R, 0.045), (REAR - 0.01, R + 0.043, 0.04), (0.10, 0.372, 0.05), (-0.045, 0.372, 0.075)], 0.05, 5), 0, 0.022, CREAM, "LL_Gloss", r=0.007, seg=2)
    f.append(K.place(K.place(case, (0, 0, 0), (90, 0, 90)), (-0.066, 0, 0)))
    line = K.plate("line", K.round_poly([(-0.005, 0.262, 0.02), (REAR - 0.02, R - 0.008, 0.01), (REAR - 0.02, R + 0.008, 0.01), (-0.005, 0.308, 0.02)], 0.01, 3), 0, 0.001, "loop_yellow", "LL_Gloss", r=0.0004)
    f.append(K.place(K.place(line, (0, 0, 0), (90, 0, 90)), (-0.0668, 0, 0)))
    # carrier, with a red lamp that the game lights at night
    rack = K.rrect(-0.062, 0.285, 0.062, 0.660, 0.035, 3)
    f.append(ll.tube("rack", [(x, y, 0.735) for x, y in rack], 0.0058, "charcoal", "LL_Gloss", sides=7, closed=True))
    f += [tube("slat", [(x, 0.287, 0.735), (x, 0.658, 0.735)], 0.0045, "charcoal", "LL_Gloss", 5, False) for x in (-0.021, 0.021)]
    f += [tube("leg", [(s * 0.062, 0.545, 0.734), (s * 0.067, 0.525, 0.58), (s * 0.069, REAR + 0.004, R + 0.012)], 0.0048, "charcoal", "LL_Gloss", 6, False, 4) for s in (-1, 1)]
    f.append(tube("rack_stay", [(0, 0.285, 0.735), (0, 0.262, 0.728)], 0.0055, "charcoal", "LL_Gloss", 6))
    f.append(K.slab("lamp_box", (0.074, 0.024, 0.036), (0, 0.672, 0.706), "charcoal", "LL_Gloss", r=0.008))
    # a yellow stripe round the down tube, and rings on the seat tube
    for z in (0.62, 0.636):
        c = BB.lerp(SEAT, (z - BB.z) / (SEAT.z - BB.z))
        f.append(tube("ring", [c - seat_dir * 0.004, c + seat_dir * 0.004], 0.0182, "loop_yellow", "LL_Gloss", 12, False))
    body = finish("SM_LoopBike", f)

    # ---- what turns with the bars
    crown = on_axis(0.690)
    s_ = [tube("stem", [top + AXIS * 0.006, top + AXIS * 0.030, top + AXIS * 0.128], [0.0165, 0.0125, 0.0125], sides=10), tube("crown", [crown - Vector((0.048, 0, 0)), crown + Vector((0.048, 0, 0))], 0.0165, GREEN, "LL_Gloss", 10)]
    head = top + AXIS * 0.134 + Vector((0, -0.020, 0))
    s_ += [tube("quill", [top + AXIS * 0.128, head + Vector((0, 0.004, 0))], [0.0145, 0.0165], sides=10), tube("cap", [top + AXIS * 0.120, top + AXIS * 0.139], [0.0150, 0.0120], sides=12)]
    for s in (-1, 1):
        s_ += [tube("fork", [crown + Vector((s * 0.043, 0, 0.004)), on_axis(0.52) + Vector((s * 0.048, -0.004, 0)), (s * 0.051, FRONT + 0.030, R + 0.070), (s * 0.052, FRONT, R)], [0.0135, 0.0125, 0.0105, 0.0085], GREEN, "LL_Gloss", 10, True, 6), tube("nut", [(s * 0.048, FRONT, R), (s * 0.068, FRONT, R)], 0.008, sides=6), tube("stay", [(s * 0.055, FRONT, R), (s * 0.030, FRONT - (R + 0.012) * 0.76, R + (R + 0.012) * 0.64)], 0.0024, sides=4, caps=False)]
    s_.append(mudguard(FRONT, 22, 152, n=15))
    # bars: out, forward a touch, then back into the grips
    gx, gy, gz = grip_frame(1)
    a, b = GRIP - gx * 0.062, GRIP + gx * 0.062
    half = [tuple(head), (0.055, head.y - 0.004, head.z + 0.004), (0.125, head.y + 0.006, head.z + 0.022), tuple(a - gx * 0.012), tuple(a), tuple(b)]
    pts = K.spline([(-x, y, z) for x, y, z in half[:0:-1]] + half, 5)
    s_.append(ll.tube("bars", pts, 0.0112, ll.mix("steel", "white", 0.35), "LL_Metal", sides=12))
    for s in (-1, 1):
        x, y, z = grip_frame(s)
        g = Vector((s * GRIP.x, GRIP.y, GRIP.z))
        # rubber grips with rings to hold on to
        prof = [(-0.064, 0.0150), (-0.061, 0.0192), (-0.056, 0.0192), (-0.054, 0.0162)] + [(-0.050 + 0.0125 * k + d, r) for k in range(8) for d, r in ((0, 0.0162), (0.003, 0.0174), (0.0085, 0.0174), (0.0115, 0.0162))] + [(0.053, 0.0165), (0.058, 0.0190), (0.063, 0.0180), (0.0655, 0.0120)]
        s_.append(ll.tube("grip", [g + x * t for t, _ in prof], [r for _, r in prof], TAN, "LL_Cloth", sides=12))
        # brake: a clamp, a lever in front of the fingers, and its cable
        c = g - x * 0.083
        s_ += [tube("clamp", [c - x * 0.010, c + x * 0.010], 0.0158, "charcoal", "LL_Gloss", 10), tube("pivot", [c - y * 0.010 - z * 0.002, c - y * 0.036 - z * 0.006], [0.0095, 0.0075], "charcoal", "LL_Gloss", 8),
               ll.tube("lever", K.spline([c - y * 0.034 - z * 0.006, c - y * 0.050 - z * 0.009 + x * 0.022, g - y * 0.049 - z * 0.012 - x * 0.010, g - y * 0.045 - z * 0.013 + x * 0.034, g - y * 0.052 - z * 0.013 + x * 0.050], 4), [0.0062] * 13 + [0.0068, 0.0072, 0.0074, 0.0074], ll.mix("steel", "white", 0.3), "LL_Metal", sides=7)]
        s_.append(tube("cable", [c - y * 0.034 - z * 0.004 - x * 0.004, c - y * 0.060 + z * 0.018 - x * 0.040, Vector((s * 0.085, -0.355, 1.085)), Vector((s * 0.026, -0.352, 0.965)), Vector((s * 0.014, low.y - 0.026, 0.800))], 0.0026, "charcoal", "LL_Paint", 6, False, 6))
    # the speedometer, tipped back so that it faces the rider's eyes
    m, up = head + Vector((0, 0.004, 0.034)), 42
    face = Vector((0, math.cos(math.radians(up)), math.sin(math.radians(up))))
    s_ += [K.place(K.stack("computer", K.rrect(-0.044, -0.034, 0.044, 0.034, 0.014, 4), [(0.006, 0.0), (0.0, 0.005), (0.0, 0.013), (0.004, 0.017)], "charcoal", "LL_Gloss", angle=50), tuple(m), (up - 90, 0, 0)), tube("mount", [head + Vector((0, 0, 0.008)), m + face * 0.004], 0.010, "charcoal", "LL_Gloss", 8)]
    s_.append(K.screen("dial", 0.074, 0.054, tuple(m + face * 0.0176), (-up, 0, 180)))
    # lamp on the fork crown, basket on a carrier over the wheel
    base = Vector((0, -0.520, 0.725))
    s_ += basket(tuple(base), 0.350, 0.262, 0.185)
    for s in (-1, 1):
        s_ += [tube("carrier", [(s * 0.056, FRONT + 0.002, R + 0.010), (s * 0.075, -0.575, 0.60), (s * 0.075, -0.560, 0.722)], 0.005, "charcoal", "LL_Gloss", 6, False, 4), tube("carrier", [(s * 0.100, -0.635, 0.721), (s * 0.100, -0.400, 0.721)], 0.0052, "charcoal", "LL_Gloss", 6), tube("carrier", [(s * 0.100, -0.402, 0.721), (s * 0.030, on_axis(0.735).y - 0.018, 0.735)], 0.0052, "charcoal", "LL_Gloss", 6)]
    s_ += [tube("carrier", [(-0.105, y, 0.721), (0.105, y, 0.721)], 0.0048, "charcoal", "LL_Gloss", 6) for y in (-0.632, -0.545, -0.460)]
    s_.append(K.lathe("lamp", [(0.012, -0.030), (0.024, -0.022), (0.031, 0.0), (0.033, 0.018), (0.031, 0.021), (0.027, 0.019)], (0, -0.668, 0.690), "charcoal", "LL_Gloss", sides=18, rot=(94, 0, 0)))
    s_.append(tube("lamp_arm", [(0, -0.632, 0.718), (0, -0.650, 0.695)], 0.006, "charcoal", "LL_Gloss", 6))
    steer = finish("steer", s_, 0.35, 1.08)

    # ---- the rest of the moving parts
    crank = [tube("axle", [BB - Vector((0.062, 0, 0)), BB + Vector((0.052, 0, 0))], 0.0095, sides=10)]
    for s in (-1, 1):
        x0, x1 = (0.050, 0.062) if s > 0 else (-0.074, -0.082)
        c, e = Vector((x0, BB.y, BB.z)), Vector((x1, BB.y, BB.z + s * CRANK))
        crank += [tube("arm", [c, c.lerp(e, 0.12), c.lerp(e, 0.88), e], [0.0125, 0.0098, 0.0085, 0.0105], ll.mix("steel", "white", 0.3), "LL_Metal", 8), tube("bolt", [c - Vector((s * 0.004, 0, 0)), c + Vector((s * 0.013, 0, 0))], 0.0105, sides=8)]
    crank.append(K.lathe("chainwheel", [(0.074, 0), (0.074, 0.003), (0.060, 0.004), (0.026, 0.004)], (-0.046, BB.y, BB.z), "steel", "LL_Metal", sides=24, rot=(0, -90, 0)))
    crank = finish("crank", crank)
    pedals = []
    for s, n in ((1, "pedal_l"), (-1, "pedal_r")):
        x1 = 0.062 if s > 0 else -0.082
        e = Vector((x1, BB.y, BB.z + s * CRANK))
        q = [tube("spindle", [e, e + Vector((s * 0.100, 0, 0))], 0.0052, sides=6)]
        q += [K.slab("tread", (0.082, 0.021, 0.021), (e.x + s * 0.060, e.y + d, e.z - 0.0105), "charcoal", r=0.005) for d in (-0.030, 0.030)]
        q += [K.slab("cage", (0.007, 0.078, 0.016), (e.x + s * d, e.y, e.z - 0.008), "steel", "LL_Metal", r=0.002) for d in (0.021, 0.099)]
        q += [K.slab("reflector", (0.052, 0.003, 0.013), (e.x + s * 0.060, e.y + d, e.z - 0.0065), "orange", "LL_Emit", r=0.001) for d in (-0.0415, 0.0415)]
        pedals.append((finish(n, q), e, n))
    # a sprung saddle on its post
    st = SEAT
    peak = Vector((0, st.y + 0.042, st.z + SADDLE))
    outline = K.round_poly([(-0.019, -0.150, 0.018), (0.019, -0.150, 0.018), (0.030, -0.045, 0.08), (0.074, 0.040, 0.05), (0.098, 0.100, 0.04), (0.070, 0.135, 0.04), (-0.070, 0.135, 0.04), (-0.098, 0.100, 0.04), (-0.074, 0.040, 0.05), (-0.030, -0.045, 0.08)], 0.03, 3)
    top_ = K.stack("top", outline, [(0.004, -0.052), (0.0, -0.034), (0.002, -0.014), (0.012, -0.003), (0.030, 0.002)], TAN, "LL_Cloth", angle=70)
    for v in top_.data.vertices:                 # a dip in the middle, and the nose a little lower
        v.co.z += 0.010 * max(0, (v.co.y - 0.02) / 0.115) ** 2 - 0.006 * max(0, (-v.co.y - 0.06) / 0.09) - 0.006 * math.exp(-(v.co.x / 0.018) ** 2) * (v.co.z > -0.012)
    K.crisp(top_, 70)
    sad = [K.place(top_, tuple(peak)), tube("post", [st - seat_dir * 0.09, peak - Vector((0, 0.006, 0.062))], 0.0128, ll.mix("steel", "white", 0.3), "LL_Metal", 12)]
    sad += [tube("rail", [peak + Vector((s * 0.018, -0.125, -0.046)), peak + Vector((s * 0.022, -0.03, -0.062)), peak + Vector((s * 0.045, 0.10, -0.060))], 0.0036, sides=6, caps=False, step=4) for s in (-1, 1)]
    for s in (-1, 1):                            # springs
        c = peak + Vector((s * 0.050, 0.092, -0.100))
        sad.append(ll.tube("spring", [c + Vector((0.0125 * math.cos(t), 0.0125 * math.sin(t), 0.058 * t / (math.tau * 4))) for t in (k * math.tau / 7 for k in range(29))], 0.0028, "steel", "LL_Metal", sides=4))
    sad.append(tube("clamp", [peak + Vector((-0.050, 0.092, -0.101)), peak + Vector((0, -0.004, -0.066)), peak + Vector((0.050, 0.092, -0.101))], 0.005, "charcoal", "LL_Gloss", 6, True, 3))
    sad += [K.lathe("rivet", [(0.0052, 0), (0.0045, 0.002), (0, 0.003)], tuple(peak + Vector((x, y, z))), "loop_yellow", "LL_Metal", sides=8) for x, y, z in ((-0.062, 0.108, 0.006), (0.062, 0.108, 0.006), (0, -0.136, -0.006))]
    sad = finish("saddle", sad, 0.5, 1.0)
    # the bell on the left, and the thumb lever that rings it
    x, y, z = grip_frame(1)
    c = GRIP - x * 0.118 + z * 0.014 + y * 0.004
    up = (z + y * 0.25).normalized()
    turn = up.to_track_quat("Z", "Y").to_euler()
    bl = K.lathe("dome", [(0.0275, 0.0), (0.0285, 0.002), (0.0278, 0.0075), (0.0235, 0.0145), (0.0150, 0.0195), (0.0060, 0.0212), (0.0052, 0.0245), (0, 0.0252)], color="C9962E", mat="LL_Metal", sides=22, angle=50)
    bl.data.transform(Matrix.Translation(c + up * 0.004) @ turn.to_matrix().to_4x4())
    bell = finish("bell", [bl, tube("base", [c - up * 0.010, c + up * 0.004], [0.0125, 0.0165], "charcoal", "LL_Gloss", 12), tube("lever", [c + up * 0.002 + y * 0.012, c + up * 0.001 + y * 0.034 + x * 0.006], [0.0042, 0.0062], "charcoal", "LL_Gloss", 7)])
    stand = finish("stand", [tube("foot", [(0.040, 0.205, 0.283), (0.062, 0.220, 0.270), (0.135, 0.262, 0.012), (0.158, 0.268, 0.010)], [0.0085, 0.0085, 0.0075, 0.0065], "charcoal", "LL_Gloss", 8, True, 3)])
    lamps = [ll.join("lamp_front", [K.lathe("glow", [(0.0265, 0.0), (0.018, 0.0045), (0, 0.006)], (0, -0.6868, 0.6887), LAMP, "LL_Emit", sides=16, rot=(94, 0, 0))]),
             ll.join("lamp_rear", [K.place(K.decal("glow", K.rrect(-0.031, -0.012, 0.031, 0.012, 0.006, 3), (0, 0, 0), RED, mat="LL_Emit"), (0, 0.6850, 0.724), (0, 0, 180))])]
    wf, wr = finish("wheel_f", [wheel("wheel_f", FRONT, 0.094)]), finish("wheel_r", [wheel("wheel_r", REAR, 0.118)])
    return [body, K.pivot(steer, FOOT, "steer"), K.pivot(wf, (0, FRONT, R), "wheel_f"), K.pivot(wr, (0, REAR, R), "wheel_r"), K.pivot(crank, BB, "crank"), *[K.pivot(o, p, n) for o, p, n in pedals],
            K.pivot(sad, SEAT, "saddle"), K.pivot(bell, c, "bell"), K.pivot(stand, (0.040, 0.205, 0.283), "stand"), *[K.pivot(o, o.matrix_world @ (sum((Vector(v) for v in o.bound_box), Vector()) / 8), o.name) for o in lamps]]


def finish(name, parts, z0=0.0, z1=1.0):
    """Join, grade and shade one part."""
    o = K.grade(ll.join(name, parts), 0.92, 1.04, z0, z1)
    if not DRAFT:
        K.ao(o, distance=0.16, samples=40, ground=False, floor=0.40)
    return o


# ---------------------------------------------------------------- what the rider needs

def limb(Q, pts, r):
    d = None
    for a, b, ra, rb in zip(pts[:-1], pts[1:], r[:-1], r[1:]):
        s = P.capsule(Q, a, b, ra, rb)
        d = s if d is None else P.smin(d, s, 0.02)
    return d


def hand(side, arm=False):
    """A hand closed round a grip, with the wrist running on into a sleeve, or the bare arm to past the elbow (for the view over the
    handlebars). Made white, so the game can give it anyone's skin. x runs out along the grip, y back to the wrist, z up."""
    v = P.V3
    fingers = [(-0.0305, 0.0106, 0.94), (-0.0095, 0.0112, 1.0), (0.0118, 0.0107, 0.97), (0.0318, 0.0094, 0.86)]

    def f(Q):
        back = P.block(Q, v(0.0005, 0.026, 0.0335), (0.0405, 0.034, 0.0135), 0.0128, P.rot("x", -7))
        d = P.smin(back, P.ellipsoid(Q, v(0.022, 0.034, 0.016), (0.019, 0.032, 0.018)), 0.012)          # the heel of the hand
        for x, r, l in fingers:
            a, b, c, e = v(x, -0.004, 0.0345), v(x * 1.02, -0.0335 * l, 0.0255), v(x * 0.98, -0.0375 * l, -0.0055), v(x * 0.94, -0.0160, -0.0250)
            q = P.smin(P.capsule(Q, a, b, r * 1.10, r * 1.02), P.smin(P.capsule(Q, b, c, r * 1.02, r * 0.95), P.capsule(Q, c, e, r * 0.95, r * 0.82), 0.004), 0.004)
            d = P.smin(d, q, 0.0055)
        t = P.smin(P.capsule(Q, v(-0.030, 0.046, 0.020), v(-0.0500, 0.0240, 0.0040), 0.0168, 0.0128), P.smin(P.capsule(Q, v(-0.0500, 0.0240, 0.0040), v(-0.0490, -0.0060, -0.0140), 0.0124, 0.0112), P.capsule(Q, v(-0.0490, -0.0060, -0.0140), v(-0.0380, -0.0270, -0.0235), 0.0112, 0.0090), 0.004), 0.005)
        d = P.smin(d, t, 0.012)
        q = Q.copy()
        q[:, 2] = (q[:, 2] - 0.030) * 1.22 + 0.030      # a wrist is wider than it is deep
        d = P.smin(d, P.capsule(q, v(0.001, 0.050, 0.030), v(0.004, 0.140, 0.026) if arm else v(0.008, 0.185, 0.015), 0.0262, 0.0275), 0.020)
        return P.smin(d, limb(Q, [v(0.004, 0.130, 0.0245), v(0.012, 0.190, 0.010), v(0.026, 0.290, -0.018), v(0.042, 0.395, -0.050), v(0.05, 0.480, -0.078)], [0.0255, 0.0310, 0.0395, 0.0425, 0.0430]), 0.03) if arm else d

    lo, hi = v(-0.085, -0.066, -0.160 if arm else -0.055), v(0.130 if arm else 0.070, 0.450 if arm else 0.156, 0.072)
    p = P.sculpt(f, lo, hi, 0.0034 if arm else 0.0030, 1950 if arm else 1550, lambda Q: np.clip(0.35 + 0.6 * P.step(0.035, 0.005, Q[:, 1]) - 0.25 * P.step(0.08, 0.16, Q[:, 1]), 0, 1), 0.0010, "LL_Skin")

    def tone(Q, N):
        # knuckles and fingertips a little warmer, and shade between the fingers
        gap = np.min([np.abs(Q[:, 0] - (a[0] + b[0]) / 2) for a, b in zip(fingers[:-1], fingers[1:])], axis=0)
        warm = np.clip(np.exp(-(((Q[:, 1] + 0.004) / 0.010) ** 2)) * P.step(0.030, 0.045, Q[:, 2]) * 0.8 + np.exp(-(((Q[:, 1] + 0.034) / 0.008) ** 2)) * P.step(0.012, 0.030, Q[:, 2]) * 0.7, 0, 1) * 0.35
        dark = P.step(0.0032, 0.0, gap) * P.step(0.012, -0.012, Q[:, 1]) * 0.30
        c = np.ones((len(Q), 3)) * (1 - dark)[:, None]
        return c * (1 - warm[:, None] * np.array((0.02, 0.30, 0.34)))
    p.paint(tone)
    if side < 0:
        p = p.mirror()
    o = P.to_object(p, ("arm_" if arm else "hand_") + ("l" if side > 0 else "r"))
    if not DRAFT:
        K.ao(o, distance=0.03, samples=48, ground=False, floor=0.5)
    return o


def sleeve(side):
    """A long sleeve from the wrist to past the elbow, for the view over the handlebars. White, like the hand."""
    v = P.V3
    pts = [v(0.003, 0.108, 0.0275), v(0.012, 0.190, 0.010), v(0.026, 0.290, -0.018), v(0.042, 0.395, -0.050), v(0.05, 0.470, -0.075)]

    def f(Q):                                    # soft folds, more of them at the cuff
        t = Q[:, 1]
        return limb(Q, pts, [0.0330, 0.0375, 0.0455, 0.0495, 0.0520]) + 0.0016 * np.sin(t * 190 + 2.1 * np.sin(Q[:, 0] * 60)) * P.step(0.34, 0.14, t) + 0.0012 * np.sin(t * 95 + Q[:, 0] * 40)
    p = P.sculpt(f, v(-0.060, 0.104, -0.150), v(0.130, 0.440, 0.080), 0.0050, 620, None, 0.0012, "LL_Cloth")
    p.paint(lambda Q, N: np.ones((len(Q), 3)))
    p.hem(0.0035, 0.018, where=lambda Q: Q[:, 1] < 0.15)
    if side < 0:
        p = p.mirror()
    o = P.to_object(p, "sleeve_" + ("l" if side > 0 else "r"))
    if not DRAFT:
        K.ao(o, distance=0.05, samples=32, ground=False, floor=0.6)
    return o


def helmet():
    """A smooth city helmet, white for the game to colour. Its origin is the middle of a head 1 unit in each half-direction: see cycle.js."""
    v = P.V3
    rim = lambda y: 0.10 - 0.16 * P.step(-0.5, 0.95, y)                       # lower at the back
    egg = lambda Q: P.ellipsoid(Q, v(0, 0.02, 0.05), (1.10, 1.12, 1.02))
    slots = ((0.0, -0.34, 0.40), (0.36, -0.20, 0.36), (-0.36, -0.20, 0.36), (0.18, 0.50, 0.30), (-0.18, 0.50, 0.30))

    def f(Q):
        d = P.smax(egg(Q), rim(Q[:, 1]) - Q[:, 2], 0.06)
        for x, y, l in slots:                    # air vents: long dimples, front to back
            top = math.sqrt(1 - (x / 1.1) ** 2 - ((y - 0.02) / 1.12) ** 2) * 1.02 + 0.05
            tilt = math.degrees(math.atan2(y - 0.02, 1.2 * (top - 0.05)))
            d = P.smax(d, -P.ellipsoid(Q, v(x, y, top + 0.02), (0.095, l * 0.80, 0.17), P.rot("x", -tilt)), 0.07)
        return d
    p = P.sculpt(f, v(-1.3, -1.3, -0.30), v(1.3, 1.35, 1.30), 0.034, 2000, None, 0.008, "LL_Gloss")
    dark = np.array(ll.rgb("charcoal"))

    def tone(Q, N):                              # dark down in the vents and up inside
        k = np.maximum(P.step(-0.030, -0.085, egg(Q)), P.step(0.97, 0.90, np.hypot(Q[:, 0] / 1.10, (Q[:, 1] - 0.02) / 1.12)) * P.step(0.05, 0.02, Q[:, 2] - rim(Q[:, 1])))[:, None]
        return (1 - k) + dark * k
    p.paint(tone)
    o = P.to_object(p, "helmet")
    ring = [2 * math.pi * k / 36 for k in range(36)]
    trim = ll.tube("trim", [(1.10 * math.cos(t), 0.02 + 1.12 * math.sin(t), float(rim(0.02 + 1.12 * math.sin(t))) + 0.012) for t in ring], 0.046, "charcoal", "LL_Cloth", sides=6, closed=True)
    rows = []
    for a in np.radians(np.linspace(-54, 54, 13)):          # the peak
        sx, sy, out = math.sin(a), -math.cos(a), 0.34 * max(math.cos(a * 1.62), 0.0) ** 0.6
        x0, y0, x1, y1 = 1.04 * sx, 0.02 + 1.06 * sy, (1.10 + out) * sx, 0.02 + (1.12 + out) * sy
        z0 = float(rim(y0)) + 0.13
        z1 = z0 - 0.05 - 0.30 * out
        rows.append([(x0, y0, z0 + 0.03), (x1, y1, z1 + 0.016), (x1 * 1.004, y1 * 1.004, z1 - 0.012), (x0, y0, z0 - 0.045)])
    peak = K.loft("peak", rows, "white", "LL_Gloss", angle=50)
    o = ll.join("helmet", [o, trim, peak])
    # straps down to the chin
    st = [ll.tube("strap", K.spline([(s * 0.96, y, 0.10), (s * 0.97, -0.02, -0.42), (s * 0.60, -0.42, -1.05), (0, -0.52, -1.20)], 5), 0.022, "charcoal", "LL_Cloth", sides=5) for s in (-1, 1) for y in (-0.30, 0.34)]
    o = ll.join("helmet", [o] + st)
    if not DRAFT:
        K.ao(o, distance=0.5, samples=40, ground=False, floor=0.45)
    return o


def child_seat():
    """A moulded seat for the carrier, with a high back, arms and foot rests."""
    # half width, y, z and how far the edges wrap round the child, from the front of the seat to the top of the back
    line = ((0.112, -0.168, 0.004, 0.004), (0.130, -0.130, 0.000, 0.016), (0.137, 0.000, 0.000, 0.036), (0.138, 0.082, 0.010, 0.050), (0.138, 0.130, 0.048, 0.060), (0.139, 0.152, 0.120, 0.062), (0.140, 0.164, 0.220, 0.060), (0.137, 0.177, 0.330, 0.056), (0.124, 0.188, 0.410, 0.048), (0.098, 0.194, 0.455, 0.036), (0.060, 0.197, 0.480, 0.022), (0.022, 0.198, 0.488, 0.010))
    rows = []
    for k, (w, y, z, lip) in enumerate(line):
        a, b = line[max(k - 1, 0)], line[min(k + 1, len(line) - 1)]
        d = math.hypot(b[1] - a[1], b[2] - a[2])
        ny, nz = -(b[2] - a[2]) / d, (b[1] - a[1]) / d       # towards the child
        rows.append([(u * w, y + ny * lip * abs(u) ** 3, z + nz * lip * abs(u) ** 3) for u in (-1, -0.84, -0.5, 0, 0.5, 0.84, 1)])
    parts = [K.double(K.loft("shell", rows, "loop_yellow", "LL_Gloss", closed=False, caps=(False, False), angle=70))]
    parts.append(ll.tube("edge", [r[0] for r in rows] + rows[-1][1:-1] + [r[-1] for r in rows[::-1]] + rows[0][1:-1][::-1], 0.0065, ll.mix("loop_yellow", "terracotta", 0.18), "LL_Gloss", sides=5, closed=True))
    for s in (-1, 1):
        parts.append(K.pipe("arm", [(s * 0.140, 0.140, 0.17), (s * 0.160, -0.02, 0.155), (s * 0.150, -0.13, 0.13), (s * 0.128, -0.13, 0.02)], 0.012, "charcoal", "LL_Gloss", 8, bend=0.04, seg=3))
        parts += [K.slab("leg", (0.055, 0.022, 0.274), (s * 0.108, -0.150, -0.265), "charcoal", "LL_Gloss", r=0.008), K.slab("foot", (0.085, 0.150, 0.016), (s * 0.112, -0.190, -0.275), "charcoal", "LL_Gloss", r=0.006), K.slab("guard", (0.012, 0.150, 0.055), (s * 0.070, -0.190, -0.272), "charcoal", "LL_Gloss", r=0.004)]
        parts.append(ll.tube("belt", K.spline([(s * 0.045, 0.158, 0.31), (s * 0.052, 0.10, 0.27), (s * 0.040, 0.02, 0.16), (s * 0.012, -0.02, 0.07)], 4), 0.006, "charcoal", "LL_Cloth", sides=5))
    parts += [K.slab("bar", (0.290, 0.030, 0.030), (0, -0.140, 0.115), "charcoal", "LL_Gloss", r=0.012), K.slab("cushion", (0.205, 0.165, 0.022), (0, -0.045, 0.004), "loop_cream", "LL_Cloth", r=0.010), K.slab("mount", (0.13, 0.28, 0.022), (0, 0.0, -0.028), "charcoal", "LL_Gloss", r=0.006)]
    return finish("child_seat", parts, -0.3, 0.5)


@K.asset("vehicles", "SM_RiderKit", views=[(150, 0.55, 1.6, (0, 0.03, 0.0)), (20, 0.35, 1.6, (0, 0.03, 0.0))], size=SIZE, ao=False)
def rider_kit():
    return [K.pivot(o, (0, 0, 0), o.name) for o in (hand(1), hand(-1), hand(1, True), hand(-1, True), sleeve(1), sleeve(-1), helmet(), child_seat())]


@K.asset("street", "SM_BikeSign", views=[(28, 0.30, 1.15), (205, 0.30, 1.15)], ao_distance=0.35)
def bike_sign():
    """Where shared bikes are parked: a post, a blue sign with a bicycle, and the code you scan to end your ride."""
    from kit_street import STEEL, STEEL_DARK, post
    p = post(0, 0, 2.30, 0.030, STEEL, sides=10)
    p.append(K.plate("sign", K.rrect(-0.23, 1.70, 0.23, 2.26, 0.035, 3), -0.006, 0.006, ll.mix("sea", "navy", 0.45), "LL_Gloss", r=0.003, rot=(90, 0, 0), at=(0, -0.040, 0)))
    ink, y = "white", -0.0475
    for cx in (-0.105, 0.105):
        p.append(K.ribbon("wheel", K.circle(0.066, 22, (cx, 1.845)), 0.014, (0, y, 0), ink, closed=True))
    line = lambda *q: K.ribbon("line", list(q), 0.014, (0, y, 0), ink)
    p += [line((-0.105, 1.845), (-0.045, 1.955), (0.062, 1.955)), line((-0.105, 1.845), (-0.010, 1.845), (0.062, 1.955)), line((-0.010, 1.845), (-0.055, 1.975)), line((0.105, 1.845), (0.054, 1.995), (0.090, 2.010)), line((-0.085, 1.978), (-0.025, 1.978))]
    # a P above it, for parking
    p.append(K.ribbon("P", [(-0.028, 2.065), (-0.028, 2.205), (0.012, 2.205), (0.036, 2.190), (0.042, 2.168), (0.036, 2.146), (0.012, 2.131), (-0.028, 2.131)], 0.020, (0, y, 0), ink))
    # the code: a made-up one, so nobody's phone goes anywhere
    p.append(K.slab("plate", (0.27, 0.016, 0.33), (0, -0.041, 1.13), "loop_yellow", "LL_Gloss", r=0.006))
    p.append(K.decal("paper", K.rrect(-0.110, 1.205, 0.110, 1.425, 0.006, 1), (0, -0.0500, 0), "white"))
    n, u = 17, 0.196 / 17
    rng = np.random.default_rng(7)
    grid = rng.random((n, n)) < 0.46
    for a, b in ((0, 0), (0, n - 7), (n - 7, 0)):
        grid[a:a + 7, b:b + 7] = False
        grid[max(0, a - 1):a + 8, max(0, b - 1):b + 8] &= False
        grid[a:a + 7, b:b + 7] = True
        grid[a + 1:a + 6, b + 1:b + 6] = False
        grid[a + 2:a + 5, b + 2:b + 5] = True
    vs, fs = [], []
    for j in range(n):
        i = 0
        while i < n:
            k = i
            while k < n and grid[j, k]:
                k += 1
            if k > i:
                x0, x1, z1 = -0.098 + i * u, -0.098 + k * u, 1.413 - j * u
                b = len(vs)
                vs += [(x0, -0.0512, z1 - u), (x1, -0.0512, z1 - u), (x1, -0.0512, z1), (x0, -0.0512, z1)]
                fs.append((b, b + 1, b + 2, b + 3))
            i = max(k, i + 1)
    p.append(ll.mesh("code", vs, fs, "25282E"))
    p.append(K.decal("arrow", [(-0.030, 1.182), (0, 1.150), (0.030, 1.182)], (0, -0.0500, 0), "charcoal"))
    p += [K.slab("clip", (0.05, 0.05, 0.03), (0, -0.018, z), STEEL_DARK, r=0.006) for z in (1.22, 1.36, 1.80, 2.16)]
    return K.grade(ll.join("SM_BikeSign", p), 0.88, 1.04)
