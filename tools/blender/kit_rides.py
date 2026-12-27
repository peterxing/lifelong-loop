"""Two wheels, small wheels and no wheels: motorbike, bicycle, mobility scooter and the river bumboat."""
import math

import kit_util as K
import ll
from kit_cars import DRAFT, FRIT, LAMP, RED, RUBBER
from mathutils import Vector

SIZE = (1000, 620)


def finish(name, parts, moving, z0=0.0, z1=1.0, distance=0.4, floor=0.30):
    """Join the fixed parts, bake shade, and return them with the moving ones (object, pivot, name)."""
    body = K.grade(ll.join(name, parts), 0.90, 1.04, z0, z1)
    if not DRAFT:
        for o in [body] + [m[0] for m in moving]:
            K.ao(o, distance=distance, samples=40, floor=floor)
    return [body] + [K.pivot(o, p, n) for o, p, n in moving]


def ring_wheel(r, tyre, rim_c, spokes, hub_r, hub_w, sides=22, tube=6, spoke_r=0.0035, spoke_c="steel"):
    """A spoked wheel standing in the y-z plane about the origin."""
    parts = [ll.tube("tyre", [(0, (r - tyre) * math.cos(a), (r - tyre) * math.sin(a)) for a in (k * math.tau / sides for k in range(sides))], tyre, RUBBER, sides=tube, closed=True),
             ll.tube("rim", [(0, (r - 2.25 * tyre) * math.cos(a), (r - 2.25 * tyre) * math.sin(a)) for a in (k * math.tau / sides for k in range(sides))], tyre * 0.55, rim_c, "LL_Metal", sides=4, closed=True),
             ll.tube("hub", [(-hub_w / 2, 0, 0), (hub_w / 2, 0, 0)], hub_r, "steel", "LL_Metal", sides=8)]
    for k in range(spokes):
        a = k * math.tau / spokes
        x = hub_w * 0.42 * (1 if k % 2 else -1)
        lead = a + (0.5 if (k // 2) % 2 else -0.5)
        parts.append(ll.tube("spoke", [(x, hub_r * math.cos(lead), hub_r * math.sin(lead)), (0, (r - 2.3 * tyre) * math.cos(a), (r - 2.3 * tyre) * math.sin(a))], spoke_r, spoke_c, "LL_Metal", sides=3, caps=False))
    return parts


def stand(o, y, r):
    """Put a wheel built about the origin at its axle."""
    return K.place(o, (0, y, r))


# ---------------------------------------------------------------- bicycle

@K.asset("vehicles", "SM_Bicycle", views=[(60, 0.18, 1.2), (235, 0.24, 1.2)], size=SIZE, ao=False)
def bicycle():
    """A step-through town bicycle with a basket: the first big purchase of many a student."""
    r, front, rear, paint = 0.33, -0.53, 0.52, ll.mix("mint", "teal", 0.35)
    bb = Vector((0, 0.08, 0.28))                           # the crank axle
    head_t, head_b = Vector((0, -0.335, 0.86)), Vector((0, -0.375, 0.70))
    seat_t = Vector((0, 0.235, 0.74))
    p = [ll.tube("down", K.spline([head_b, (0, -0.22, 0.44), (0, -0.06, 0.31), bb], 4), 0.021, paint, "LL_Gloss", sides=8, caps=False), ll.tube("top", K.spline([head_b + Vector((0, 0.01, 0.06)), (0, -0.18, 0.55), (0, 0.02, 0.44), bb.lerp(seat_t, 0.42)], 4), 0.017, paint, "LL_Gloss", sides=7, caps=False),
         ll.tube("seat_tube", [bb, seat_t], 0.018, paint, "LL_Gloss", sides=8), ll.tube("post", [seat_t, seat_t + (seat_t - bb).normalized() * 0.12], 0.013, "steel", "LL_Metal", sides=7), ll.tube("head", [head_b - Vector((0, 0.005, 0.02)), head_t], 0.024, paint, "LL_Gloss", sides=8),
         ll.tube("bracket", [bb - Vector((0.045, 0, 0)), bb + Vector((0.045, 0, 0))], 0.026, paint, "LL_Gloss", sides=8)]
    for s in (-1, 1):
        p += [ll.tube("chainstay", [bb + Vector((s * 0.03, 0.02, 0)), (s * 0.062, 0.30, 0.30), (s * 0.062, rear, r)], 0.010, paint, "LL_Gloss", sides=5), ll.tube("seatstay", [seat_t + Vector((s * 0.018, 0, -0.03)), (s * 0.058, 0.40, 0.52), (s * 0.062, rear, r)], 0.009, paint, "LL_Gloss", sides=5)]
        p.append(ll.tube("fork", [head_b + Vector((s * 0.03, 0, -0.03)), (s * 0.05, -0.41, 0.55), (s * 0.052, front + 0.03, 0.42), (s * 0.052, front, r)], [0.013, 0.013, 0.011, 0.009], paint, "LL_Gloss", sides=6))
        p.append(ll.tube("stay", [(s * 0.055, front, r), (s * 0.025, front - 0.05, r + 0.335)], 0.0035, "steel", "LL_Metal", sides=3, caps=False))
        p.append(ll.tube("stay", [(s * 0.065, rear, r), (s * 0.030, rear + 0.22, r + 0.262)], 0.0035, "steel", "LL_Metal", sides=3, caps=False))
        # pedals: one up, one down
        c = bb + Vector((s * 0.055, 0, 0))
        e = c + Vector((s * 0.012, -0.10 * s, 0.135 * s * 0.98))
        p += [ll.tube("crank", [c, e], 0.0095, "steel", "LL_Metal", sides=5), K.slab("pedal", (0.085, 0.065, 0.022), (e.x + s * 0.052, e.y, e.z - 0.011), "charcoal", r=0.005)]
    # mudguards: curved strips
    for y, a0, a1 in ((front, 40, 175), (rear, 0, 168)):
        n, w, rr = 9, 0.030, r + 0.018
        vs = []
        for i in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            for x, q in ((-w, rr - 0.010), (0, rr), (w, rr - 0.010)):
                vs.append((x, y - q * math.cos(a) * -1, r + q * math.sin(a)))
        fs = [(3 * i + k, 3 * i + k + 1, 3 * i + k + 4, 3 * i + k + 3) for i in range(n) for k in range(2)]
        g = ll.mesh("mudguard", vs, fs, "loop_cream", "LL_Gloss", smooth=True)
        g.data.flip_normals()
        p.append(K.double(g))
    # chain case, saddle, bars, basket, carrier, lamps
    case = K.plate("chaincase", K.round_poly([(-0.02, 0.215, 0.05), (rear - 0.02, r - 0.045, 0.04), (rear + 0.03, r + 0.045, 0.04), (0.10, 0.375, 0.08), (-0.02, 0.345, 0.06)], 0.05, 3), 0, 0.016, "loop_cream", "LL_Gloss", r=0.005)
    p.append(K.place(K.place(case, (0, 0, 0), (90, 0, 90)), (-0.050, 0, 0)))
    top = seat_t + (seat_t - bb).normalized() * 0.12
    saddle = K.stack("saddle", K.round_poly([(-0.022, -0.155, 0.02), (0.022, -0.155, 0.02), (0.034, -0.02, 0.08), (0.088, 0.075, 0.05), (0.070, 0.125, 0.04), (-0.070, 0.125, 0.04), (-0.088, 0.075, 0.05), (-0.034, -0.02, 0.08)], 0.03, 2), [(0.02, 0), (0.0, 0.018), (0.004, 0.044), (0.022, 0.058)], ll.mix("bark", "terracotta", 0.35), "LL_Cloth", angle=60)
    p.append(K.place(saddle, top + Vector((0, 0.0, 0.0)), (-4, 0, 0)))
    stem = head_t + Vector((0, 0.028, 0.13))
    p.append(ll.tube("stem", [head_t, stem], 0.012, "steel", "LL_Metal", sides=7))
    bar = K.spline([(-0.285, 0.0, 1.015), (-0.24, -0.10, 1.045), (-0.12, -0.265, 1.035), stem + Vector((0, 0, 0.0)), (0.12, -0.265, 1.035), (0.24, -0.10, 1.045), (0.285, 0.0, 1.015)], 3)
    p.append(ll.tube("bars", bar, 0.0105, "steel", "LL_Metal", sides=6))
    for s in (-1, 1):
        p += [ll.tube("grip", [(s * 0.293, 0.018, 1.010), (s * 0.262, -0.055, 1.034)], 0.0165, ll.mix("bark", "terracotta", 0.35), sides=7), ll.tube("lever", [(s * 0.235, -0.115, 1.030), (s * 0.268, -0.075, 0.995), (s * 0.300, 0.0, 0.985)], 0.005, "steel", "LL_Metal", sides=4)]
    p.append(K.lathe("bell", [(0.022, 0), (0.022, 0.008), (0.014, 0.018), (0, 0.021)], (0.15, -0.235, 1.045), ll.mix("orange", "sun", 0.4), "LL_Metal", sides=10))
    p += basket((0, -0.565, 0.735), (0.33, 0.24, 0.21))
    p += [ll.tube("bracket", [(s * 0.08, -0.36, 0.79), (s * 0.08, -0.47, 0.745)], 0.006, "steel", "LL_Metal", sides=4, caps=False) for s in (-1, 1)]
    p.append(K.slab("lamp_body", (0.052, 0.045, 0.05), (0, -0.70, 0.79), "charcoal", "LL_Gloss", r=0.012))
    p.append(K.decal("lamp", K.circle(0.019, 10, (0, 0.815)), (0, -0.7235, 0), LAMP, mat="LL_Emit"))
    rack = [(-0.055, 0.32), (0.055, 0.32), (0.055, 0.70), (-0.055, 0.70)]
    p.append(K.pipe("carrier", [(x, y, 0.725) for x, y in rack], 0.006, "steel", "LL_Metal", 4, bend=0.03, seg=2, closed=True))
    p += [ll.tube("slat", [(x, 0.32, 0.725), (x, 0.70, 0.725)], 0.004, "steel", "LL_Metal", sides=3, caps=False) for x in (-0.02, 0.02)]
    p += [ll.tube("leg", [(s * 0.055, 0.60, 0.725), (s * 0.066, rear, r)], 0.005, "steel", "LL_Metal", sides=4, caps=False) for s in (-1, 1)]
    p.append(K.slab("reflector", (0.05, 0.014, 0.035), (0, 0.707, 0.685), RED, "LL_Emit", r=0.005))
    p.append(ll.tube("kickstand", [(0.05, 0.30, 0.28), (0.115, 0.34, 0.012)], 0.0075, "steel", "LL_Metal", sides=5))
    wheels = []
    for n, y in (("wheel_f", front), ("wheel_r", rear)):
        w = ll.join(n, ring_wheel(r, 0.021, "steel", 16, 0.022 if y < 0 else 0.030, 0.085))
        wheels.append((stand(w, y, r), (0, y, r), n))
    return finish("SM_Bicycle", p, wheels, 0.0, 1.0, 0.25, 0.42)


def basket(at, size, color=None):
    """A woven basket: solid sides with a rolled rim, drawn as strips so it stays light."""
    w, d, h = size
    color = color or ll.mix("timber", "cream", 0.25)
    out = K.stack("basket", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.045, 2), [(0.030, 0.0), (0.022, 0.012), (0.0, h)], color, at=at, angle=50)
    ll.paint(out, "white", where=lambda c, n: n.z > 0.9)
    outer = K.slice_at(out, "z", [at[2] + h * k / 5 for k in range(1, 5)])
    ll.paint(outer, K.dim(color, 0.80), where=lambda c, n: abs(n.z) < 0.5 and int((c.z - at[2]) / h * 5) % 2 == 0)
    ll.paint(outer, K.dim(color, 0.42), where=lambda c, n: n.z > 0.9)
    rim = K.pipe("rim", [(at[0] + x, at[1] + y, at[2] + h) for x, y in K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.045, 2)], 0.008, K.dim(color, 0.9), "LL_Paint", 5, closed=True)
    return [outer, rim]


# ---------------------------------------------------------------- motorbike

@K.asset("vehicles", "SM_Motorbike", views=[(55, 0.18, 1.2), (230, 0.26, 1.2)], size=SIZE, ao=False)
def motorbike():
    """The underbone 110 that carries half the island's dinners, box and all."""
    r, front, rear, paint = 0.285, -0.61, 0.60, "coral"
    pale, dark = "loop_cream", ll.mix("charcoal", "steel", 0.15)
    p = []
    # leg shield and nose: a curved sheet from the headstock to the footboard
    sec = [(-0.415, 0.98, 0.075), (-0.440, 0.80, 0.150), (-0.420, 0.62, 0.195), (-0.330, 0.42, 0.205), (-0.215, 0.33, 0.185)]
    rings = []
    for y, z, w in sec:
        rings.append([(-w, y + 0.075, z), (-w * 0.62, y + 0.010, z), (0, y - 0.022, z), (w * 0.62, y + 0.010, z), (w, y + 0.075, z), (w * 0.60, y + 0.048, z), (0, y + 0.026, z), (-w * 0.60, y + 0.048, z)])
    p.append(K.loft("shield", rings, paint, "LL_Gloss", angle=48))
    # the spine, engine, seat and tail
    p.append(K.loft("spine", [K_ring(y, z, w, h) for y, z, w, h in ((-0.36, 0.62, 0.060, 0.10), (-0.20, 0.50, 0.065, 0.085), (0.0, 0.47, 0.075, 0.085), (0.12, 0.54, 0.09, 0.12))], paint, "LL_Gloss", angle=50))
    p.append(K.loft("tail", [K_ring(y, z, w, h) for y, z, w, h in ((-0.02, 0.60, 0.085, 0.085), (0.18, 0.615, 0.125, 0.10), (0.50, 0.66, 0.125, 0.085), (0.76, 0.72, 0.085, 0.055), (0.84, 0.735, 0.05, 0.035))], paint, "LL_Gloss", angle=50))
    p.append(K.loft("seat", [K_ring(y, z, w, h) for y, z, w, h in ((-0.02, 0.705, 0.060, 0.022), (0.06, 0.725, 0.115, 0.040), (0.24, 0.735, 0.130, 0.042), (0.36, 0.760, 0.125, 0.045), (0.62, 0.785, 0.115, 0.040), (0.72, 0.790, 0.075, 0.022))], "charcoal", "LL_Cloth", angle=55))
    p += [K.slab("engine", (0.20, 0.27, 0.20), (0, 0.03, 0.235), dark, "LL_Metal", r=0.035), ll.tube("cylinder", [(0, -0.09, 0.345), (0, -0.25, 0.375)], 0.062, ll.mix(dark, "steel", 0.4), "LL_Metal", sides=10), K.lathe("clutch", [(0.085, 0), (0.085, 0.02), (0.06, 0.034), (0, 0.036)], (0.095, 0.07, 0.33), "steel", "LL_Metal", sides=12, rot=(0, 90, 0)), K.lathe("clutch", [(0.075, 0), (0.075, 0.02), (0.05, 0.030), (0, 0.032)], (-0.095, 0.02, 0.33), "steel", "LL_Metal", sides=12, rot=(0, -90, 0))]
    p += [ll.tube("fin", [(0, -0.12 - 0.035 * k, 0.352 + 0.006 * k), (0, -0.132 - 0.035 * k, 0.354 + 0.006 * k)], 0.076, ll.mix(dark, "steel", 0.25), "LL_Metal", sides=10) for k in range(3)]
    p.append(ll.tube("exhaust", K.spline([(-0.03, -0.24, 0.34), (-0.07, -0.20, 0.22), (-0.115, 0.0, 0.165), (-0.150, 0.28, 0.20)], 4), 0.016, "steel", "LL_Metal", sides=6, caps=False))
    p.append(ll.tube("silencer", [(-0.150, 0.26, 0.198), (-0.155, 0.34, 0.215), (-0.165, 0.74, 0.31), (-0.166, 0.77, 0.317)], [0.020, 0.043, 0.046, 0.030], "steel", "LL_Metal", sides=9))
    # front fork, mudguard, headstock, bars and lamp pod
    for s in (-1, 1):
        p.append(ll.tube("fork", [(s * 0.082, -0.455, 0.72), (s * 0.082, front, r)], [0.021, 0.018], ll.mix("steel", "white", 0.2), "LL_Metal", sides=7))
        p.append(ll.tube("swingarm", [(s * 0.088, 0.12, 0.31), (s * 0.095, rear, r)], 0.018, dark, "LL_Metal", sides=5))
        p.append(ll.tube("shock", [(s * 0.115, 0.42, 0.62), (s * 0.115, 0.47, 0.50), (s * 0.108, rear - 0.05, 0.315)], [0.018, 0.026, 0.013], "steel", "LL_Metal", sides=6))
        p.append(ll.tube("peg", [(s * 0.10, 0.02, 0.255), (s * 0.27, 0.02, 0.262)], 0.014, "charcoal", sides=6))
        p.append(ll.tube("grip", [(s * 0.215, -0.335, 1.005), (s * 0.335, -0.290, 0.995)], 0.0175, "charcoal", sides=7))
        p.append(ll.tube("lever", [(s * 0.215, -0.365, 1.000), (s * 0.325, -0.340, 0.985)], 0.006, "steel", "LL_Metal", sides=4))
        p.append(ll.tube("mirror_stalk", [(s * 0.190, -0.345, 1.02), (s * 0.235, -0.335, 1.155)], 0.006, "charcoal", sides=4))
        m = K.lathe("mirror", [(0.045, 0), (0.058, 0.012), (0.052, 0.022), (0, 0.024)], color="charcoal", mat="LL_Gloss", sides=12)
        p.append(K.place(m, (s * 0.250, -0.337, 1.195), (90, 0, 0)))
        p.append(K.decal("mirror_glass", K.circle(0.046, 12), (s * 0.250, -0.3365, 1.195), ll.mix("sky", "white", 0.4), (90, 0, 180), "LL_Metal"))
        p.append(K.lathe("indicator", [(0.030, 0), (0.026, 0.020), (0, 0.026)], (s * 0.118, -0.462, 0.855), "orange", "LL_Emit", sides=10, rot=(90, 0, s * 24)))
        p.append(K.lathe("indicator", [(0.024, 0), (0.020, 0.016), (0, 0.020)], (s * 0.075, 0.822, 0.725), "orange", "LL_Emit", sides=8, rot=(-90, 0, 0)))
    p.append(ll.tube("steerer", [(0, -0.45, 0.72), (0, -0.375, 0.985)], 0.026, dark, "LL_Metal", sides=8))
    p.append(ll.tube("bars", K.spline([(-0.30, -0.305, 0.998), (-0.17, -0.352, 1.008), (0, -0.372, 0.99), (0.17, -0.352, 1.008), (0.30, -0.305, 0.998)], 2), 0.0115, "steel", "LL_Metal", sides=6))
    p.append(K.loft("pod", [K_ring(y, z, w, h) for y, z, w, h in ((-0.515, 0.965, 0.085, 0.062), (-0.485, 0.970, 0.110, 0.080), (-0.40, 0.985, 0.120, 0.062), (-0.33, 0.985, 0.075, 0.030))], paint, "LL_Gloss", angle=50))
    p.append(K.lathe("lens", [(0.070, 0.0), (0.056, 0.016), (0, 0.024)], (0, -0.512, 0.965), LAMP, "LL_Emit", sides=14, rot=(90, 0, 0)))
    p.append(K.slab("lamp_tail", (0.105, 0.03, 0.045), (0, 0.842, 0.712), RED, "LL_Emit", r=0.012))
    p.append(K.slab("plate_holder", (0.17, 0.012, 0.13), (0, 0.880, 0.555), "sun", "LL_Gloss", r=0.004, rot=(-14, 0, 0)))
    p += [ll.tube("plate_arm", [(s * 0.045, 0.78, 0.705), (s * 0.045, 0.868, 0.650)], 0.008, "charcoal", sides=5, caps=False) for s in (-1, 1)]
    for y, a0, a1, c in ((front, 30, 150, pale), (rear, 20, 135, dark)):
        n, w, rr = 8, 0.058, r + 0.030
        vs = []
        for i in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            for x, q in ((-w, rr - 0.035), (-w * 0.6, rr), (w * 0.6, rr), (w, rr - 0.035)):
                vs.append((x, y - q * math.cos(a) * -1, r + q * math.sin(a)))
        g = ll.mesh("mudguard", vs, [(4 * i + k, 4 * i + k + 1, 4 * i + k + 5, 4 * i + k + 4) for i in range(n) for k in range(3)], c, "LL_Gloss", smooth=True)
        g.data.flip_normals()
        p.append(K.double(g))
    p.append(ll.tube("stand", [(0.10, 0.06, 0.24), (0.205, 0.10, 0.014)], 0.011, "charcoal", sides=5))
    # the delivery box, plain mint, with a reflective band
    box = K.slab("box", (0.42, 0.40, 0.38), (0, 0.735, 0.865), ll.mix("mint", "teal", 0.25), "LL_Gloss", r=0.030, seg=2)
    p += [box, K.slab("box_lid", (0.435, 0.415, 0.05), (0, 0.735, 1.225), pale, "LL_Gloss", r=0.018), K.slab("latch", (0.06, 0.012, 0.06), (0, 0.523, 1.195), "charcoal", "LL_Gloss", r=0.004), K.slab("rack", (0.26, 0.42, 0.02), (0, 0.70, 0.846), "steel", "LL_Metal", r=0.006)]
    p += [ll.tube("rack_strut", [(s * 0.10, y, 0.70), (s * 0.115, y + 0.03, 0.850)], 0.011, "steel", "LL_Metal", sides=5, caps=False) for s in (-1, 1) for y in (0.55, 0.74)]
    p += [K.decal("band", K.rrect(-0.175, 0.985, 0.175, 1.030, 0.01, 1), (0, 0.9365, 0), "loop_yellow", (90, 0, 180)), K.decal("band", K.rrect(-0.165, 0.985, 0.165, 1.030, 0.01, 1), (0.2115, 0.735, 0), "loop_yellow", (90, 0, 90)), K.decal("band", K.rrect(-0.165, 0.985, 0.165, 1.030, 0.01, 1), (-0.2115, 0.735, 0), "loop_yellow", (90, 0, -90))]
    wheels = []
    for n, y in (("wheel_f", front), ("wheel_r", rear)):
        t = 0.044 if y < 0 else 0.050
        w = K.lathe("tyre", [(r - 0.085, -t * 0.62), (r - 0.045, -t), (r - 0.012, -t * 0.80), (r, 0), (r - 0.012, t * 0.80), (r - 0.045, t), (r - 0.085, t * 0.62)], color=RUBBER, sides=20, angle=60)
        rim = K.lathe("rim", [(r - 0.105, -t * 0.55), (r - 0.083, -t * 0.62), (r - 0.083, t * 0.62), (r - 0.105, t * 0.55), (r - 0.105, -t * 0.55)], color="steel", mat="LL_Metal", sides=20)
        parts = [w, rim, ll.tube("hub", [(0, 0, -0.05), (0, 0, 0.05)], 0.050, "steel", "LL_Metal", sides=10)]
        for k in range(5):                                 # cast spokes
            a = k * math.tau / 5
            parts.append(K.place(K.slab("spoke", (0.155, 0.036, 0.030), (0.108, 0, -0.015), "steel", "LL_Metal", r=0.006, taper=(1, 1)), (0, 0, 0), (0, 0, math.degrees(a))))
        o = K.place(ll.join(n, parts), (0, 0, 0), (0, 90, 0))
        wheels.append((stand(o, y, r), (0, y, r), n))
    return finish("SM_Motorbike", p, wheels, 0.05, 1.0, 0.30, 0.34)


def K_ring(y, z, w, h, n=10):
    """An oval ring across the bike at y, for lofted bodywork."""
    out = []
    for k in range(n):
        a = math.tau * k / n
        c, s = math.cos(a), math.sin(a)
        out.append((w * math.copysign(abs(c) ** 0.8, c), y, z + h * math.copysign(abs(s) ** 0.8, s)))
    return out


# ---------------------------------------------------------------- mobility scooter

@K.asset("vehicles", "SM_MobilityScooter", views=[(38, 0.24, 1.2), (215, 0.28, 1.2)], size=SIZE, ao=False)
def mobility_scooter():
    """A personal mobility scooter: low deck, armchair seat, basket, tiller. Nobody misses class for want of a ride."""
    r, front, rear, paint = 0.125, -0.46, 0.40, "loop_green"
    cream, dark = "loop_cream", ll.mix("charcoal", "steel", 0.12)
    p = [K.stack("deck", K.round_poly([(-0.20, -0.56, 0.10), (0.20, -0.56, 0.10), (0.25, -0.30, 0.10), (0.25, 0.20, 0.06), (-0.25, 0.20, 0.06), (-0.25, -0.30, 0.10)], 0.08, 3), [(0.02, 0.10), (0.0, 0.12), (0.0, 0.165), (0.016, 0.180)], paint, "LL_Gloss", angle=50),
         K.stack("mat", K.round_poly([(-0.17, -0.36, 0.06), (0.17, -0.36, 0.06), (0.21, -0.22, 0.06), (0.21, 0.16, 0.04), (-0.21, 0.16, 0.04), (-0.21, -0.22, 0.06)], 0.05, 2), [(0, 0.176), (0.004, 0.186)], dark),
         K.stack("rear", K.round_poly([(-0.25, 0.10, 0.06), (0.25, 0.10, 0.06), (0.25, 0.60, 0.12), (-0.25, 0.60, 0.12)], 0.08, 3), [(0.0, 0.12), (0.0, 0.26), (0.03, 0.345), (0.08, 0.375), (0.13, 0.380)], paint, "LL_Gloss", angle=50),
         K.stack("nose", K.round_poly([(-0.17, -0.60, 0.10), (0.17, -0.60, 0.10), (0.18, -0.34, 0.08), (-0.18, -0.34, 0.08)], 0.08, 3), [(0.0, 0.12), (0.0, 0.24), (0.035, 0.315), (0.085, 0.335)], paint, "LL_Gloss", angle=50)]
    p.append(K.slab("bumper", (0.30, 0.03, 0.035), (0, -0.612, 0.135), dark, r=0.010))
    for s in (-1, 1):
        for y, w in ((front, 0.085), (rear, 0.095)):       # mudguards
            n, rr, x0 = 7, r + 0.028, s * 0.195
            vs = []
            for i in range(n + 1):
                a = math.pi * (0.06 + 0.88 * i / n)
                vs += [(x0, y - rr * math.cos(a), r + rr * math.sin(a)), (x0 + s * (w + 0.018), y - rr * math.cos(a), r + rr * math.sin(a)), (x0 + s * (w + 0.026), y - (rr - 0.014) * math.cos(a), r + (rr - 0.014) * math.sin(a))]
            g = ll.mesh("mudguard", vs, [(3 * i + k, 3 * i + 3 + k, 3 * i + 4 + k, 3 * i + 1 + k) for i in range(n) for k in range(2)], paint, "LL_Gloss", smooth=True)
            if s < 0:
                g.data.flip_normals()
            p.append(K.double(g))
        p.append(K.decal("reflector", K.rrect(-0.035, -0.012, 0.035, 0.012, 0.008, 2), (s * 0.2515, 0.02, 0.145), "orange", (90, 0, 90 * s), "LL_Emit"))
        p.append(K.slab("lamp_tail", (0.07, 0.016, 0.035), (s * 0.15, 0.598, 0.235), RED, "LL_Emit", r=0.007))
    # seat on its post
    seat_c = ll.mix("navy", "sea", 0.35)
    p += [ll.tube("post", [(0, 0.27, 0.37), (0, 0.27, 0.50)], 0.035, "steel", "LL_Metal", sides=8), K.slab("cushion", (0.46, 0.43, 0.10), (0, 0.23, 0.50), seat_c, "LL_Cloth", r=0.035, seg=2), K.slab("back", (0.44, 0.09, 0.50), (0, 0.455, 0.545), seat_c, "LL_Cloth", r=0.035, seg=2, rot=(-9, 0, 0), taper=(0.88, 0.8)), K.slab("head", (0.24, 0.07, 0.12), (0, 0.545, 1.07), seat_c, "LL_Cloth", r=0.03, rot=(-9, 0, 0))]
    for s in (-1, 1):
        p.append(ll.tube("head_post", [(s * 0.055, 0.525, 1.00), (s * 0.055, 0.545, 1.10)], 0.008, "steel", "LL_Metal", sides=5, caps=False))
        p += [K.slab("arm", (0.055, 0.29, 0.035), (s * 0.268, 0.26, 0.735), dark, "LL_Cloth", r=0.014), K.pipe("arm_post", [(s * 0.225, 0.42, 0.56), (s * 0.268, 0.42, 0.60), (s * 0.268, 0.38, 0.735)], 0.012, "steel", "LL_Metal", 5, bend=0.03, seg=2)]
    # tiller with delta bars, lamp and basket
    lean = lambda z: -0.475 + (z - 0.30) * 0.30
    p += [ll.tube("tiller", [(0, lean(0.30), 0.30), (0, lean(0.86), 0.86)], 0.030, dark, "LL_Gloss", sides=8), K.slab("console", (0.22, 0.11, 0.075), (0, lean(0.88) + 0.02, 0.85), cream, "LL_Gloss", r=0.022, seg=2, rot=(18, 0, 0)), K.decal("dial", K.rrect(-0.05, -0.02, 0.05, 0.02, 0.01, 2), (0, lean(0.88) + 0.065, 0.925), "mint", (18 + 0, 0, 180), "LL_Emit")]
    p.append(K.pipe("delta", [(-0.10, lean(0.88), 0.88), (-0.245, lean(0.88) + 0.01, 0.89), (-0.225, lean(0.88) + 0.13, 0.875), (-0.09, lean(0.88) + 0.085, 0.87)], 0.012, "charcoal", "LL_Paint", 6, bend=0.04, seg=2))
    p.append(K.pipe("delta", [(0.10, lean(0.88), 0.88), (0.245, lean(0.88) + 0.01, 0.89), (0.225, lean(0.88) + 0.13, 0.875), (0.09, lean(0.88) + 0.085, 0.87)], 0.012, "charcoal", "LL_Paint", 6, bend=0.04, seg=2))
    p += basket((0, lean(0.70) - 0.155, 0.58), (0.32, 0.22, 0.20))
    p += [ll.tube("hook", [(0, lean(0.68), 0.68), (0, lean(0.70) - 0.05, 0.68)], 0.012, "steel", "LL_Metal", sides=5, caps=False)]
    p.append(K.lathe("lens", [(0.045, 0), (0.050, 0.010), (0.036, 0.024), (0, 0.030)], (0, -0.592, 0.215), LAMP, "LL_Emit", sides=12, rot=(90, 0, 0), colors=[cream, LAMP, LAMP]))
    p += [ll.tube("mirror_stalk", [(0.16, lean(0.88), 0.90), (0.225, lean(0.88) - 0.01, 1.03)], 0.006, "charcoal", sides=4), K.slab("mirror", (0.085, 0.014, 0.06), (0.235, lean(0.88) - 0.01, 1.02), "charcoal", "LL_Gloss", r=0.006), K.decal("mirror_glass", K.rrect(-0.036, -0.024, 0.036, 0.024, 0.01, 1), (0.235, lean(0.88) - 0.002, 1.05), ll.mix("sky", "white", 0.4), (90, 0, 180), "LL_Metal")]
    # a safety flag on a whip at the back
    p += [ll.tube("whip", [(0.21, 0.58, 0.35), (0.215, 0.60, 1.42)], 0.005, "loop_cream", "LL_Gloss", sides=4)]
    flag = K.double(ll.mesh("flag", [(0.215, 0.60, 1.42), (0.215, 0.60, 1.24), (0.215, 0.82, 1.33)], [(0, 1, 2)], "loop_yellow", "LL_Cloth"))
    p.append(flag)
    wheels = []
    for n, s, y, w in (("wheel_fl", 1, front, 0.075), ("wheel_fr", -1, front, 0.075), ("wheel_rl", 1, rear, 0.085), ("wheel_rr", -1, rear, 0.085)):
        o = K.lathe(n, [(0.05, 0), (r * 0.94, 0), (r, w * 0.22), (r, w * 0.78), (r * 0.94, w), (0.078, w), (0.070, w * 0.86), (0.030, w * 0.90), (0.026, w * 1.02), (0, w * 1.02)], color=RUBBER, sides=16, colors=[RUBBER] * 5 + [cream, cream, "steel", "steel"])
        K.place(o, (-w / 2, 0, 0), (0, 90, 0))
        if s < 0:
            K.place(o, (0, 0, 0), (0, 0, 180))
        x = s * (0.205 + w / 2)
        wheels.append((K.place(o, (x, y, r)), (x, y, r), n))
    return finish("SM_MobilityScooter", p, wheels, 0.05, 0.9, 0.30, 0.34)


# ---------------------------------------------------------------- bumboat

@K.asset("vehicles", "SM_Bumboat", views=[(38, 0.20, 1.25), (150, 0.26, 1.25), (90, 0.06, 1.15), (20, 0.05, 2.6, (0, -4.6, 1.0))], size=(1100, 620), ao=False, extra={"waterline_z": 0.0})
def bumboat():
    """A Singapore River bumboat: fat tarred hull, tyres for fenders, painted eyes to see its way, benches under a low roof."""
    L, W = 13.0, 3.7
    green, red, tar, wood = ll.mix("loop_green", "navy", 0.40), ll.mix("red", "terracotta", 0.45), ll.mix("charcoal", "bark_dark", 0.35), ll.mix("timber_dark", "terracotta", 0.22)
    y0, y1 = -L / 2, L / 2

    def beam(t):                                           # half width at deck level, bow t = 0 to stern t = 1
        return W / 2 * (1 - (1 - min(1, t / 0.42)) ** 2.3) * (1 - 0.18 * max(0, (t - 0.72) / 0.28) ** 2) + 0.05

    sheer = lambda t: 0.80 + 0.62 * max(0, 1 - t / 0.42) ** 2 + 0.20 * max(0, (t - 0.72) / 0.28) ** 2     # deck height
    n, rings, tone = 18, [], []
    for i in range(n + 1):
        t = (i / n) ** 1.15
        rake = 0.75 * (1 - t) ** 3
        b, h = beam(t), sheer(t)
        keel = -0.55 + 0.75 * max(0, 1 - t / 0.16) ** 2
        y = y0 + L * t
        pts = [(0.0, keel, 1.0), (b * 0.55, keel + 0.06, 1.0), (b * 0.80, keel * 0.45, 0.8), (b * 0.93, 0.10, 0.6), (b * 0.985, h - 0.34, 0.25), (b * 0.99, h - 0.24, 0.2), (b, h - 0.02, 0.0), (b, h + 0.12, 0.0), (b - 0.09, h + 0.12, 0.0), (b - 0.09, h, 0.0)]
        ring = [(x, y + rake * k, z) for x, z, k in pts]
        rings.append(ring + [(-x, yy, z) for x, yy, z in ring[:0:-1]])
    cols = [tar, tar, tar, green, red, green, wood, wood, wood]
    m = len(rings[0])
    vs = [v for q in rings for v in q]
    fs, paint_ = [], []
    half = len(pts)
    for i in range(n):
        for k in range(m):
            j = (k + 1) % m
            if half - 1 <= k < half:                       # the deck closes the top later
                pass
            fs.append((i * m + k, (i + 1) * m + k, (i + 1) * m + j, i * m + j))
            a = k if k < half else m - 1 - k
            paint_.append(cols[min(a, len(cols) - 1)] if k != half - 1 else ll.mix("timber", "warm_grey", 0.35))
    fs += [tuple(range(m)), tuple(n * m + k for k in range(m))[::-1]]
    paint_ += [tar, green]
    hull = ll.mesh("hull", vs, fs, tar)
    at = hull.data.color_attributes["Color"]
    for q, c in zip(hull.data.polygons, paint_):
        for li in q.loop_indices:
            at.data[li].color = (*ll.rgb(c), 1)
    hull.data.materials.append(ll.material("LL_Gloss"))
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(hull.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(hull.data)
    bm.free()
    K.crisp(hull, 38)
    p = [hull]
    # deck planks
    for k in range(9):
        a, b = 0.13 + 0.092 * k, 0.13 + 0.092 * (k + 1) - 0.004
        ys = (y0 + L * a, y0 + L * b)
        w = min(beam(a), beam(b)) - 0.12
        z = max(sheer(a), sheer(b)) + 0.012
        p.append(K.slab("deck", (2 * w, ys[1] - ys[0], 0.03), (0, sum(ys) / 2, z - 0.02), K.vary(ll.mix("timber", "warm_grey", 0.3), 0.06), r=0))
    # eyes: white almond, red ring, black pupil, looking ahead on both bows
    for s in (1, -1):
        t0 = 0.115
        def on(u, v, off=0.012):                           # u along the hull from t0, v up from the middle of the band
            t = t0 + u / L
            h = sheer(t)
            z = h - 0.42 + v
            bb = beam(t) * (0.955 + 0.045 * max(0, min(1, (z - 0.1) / (h - 0.44))))
            e = 1e-3
            slope = (beam(t + e) - beam(t - e)) / (2 * e * L)
            nn = Vector((s, -s * 0 - slope, 0)).normalized()
            rake = 0.75 * (1 - t) ** 3 * 0.25
            return Vector((s * bb, y0 + L * t + rake, z)) + Vector((nn.x * off, -abs(nn.y) * off, 0))
        def shape(points, off, c):
            vs = [on(u, v, off) for u, v in points]
            o = ll.mesh("eye", vs, [tuple(range(len(vs))) if s > 0 else tuple(range(len(vs)))[::-1]], c, "LL_Gloss")
            return K.clean(o)
        almond = [(0.36 * math.cos(a), 0.155 * math.sin(a) * (1 - 0.35 * math.cos(a))) for a in (k * math.tau / 18 for k in range(18))]
        p += [shape([(u * 1.18, v * 1.22) for u, v in almond], 0.012, red), shape(almond, 0.018, "white"), shape([(0.02 + 0.120 * math.cos(a), 0.120 * math.sin(a)) for a in (k * math.tau / 14 for k in range(14))], 0.024, "teal"), shape([(-0.005 + 0.066 * math.cos(a), 0.066 * math.sin(a)) for a in (k * math.tau / 10 for k in range(10))], 0.030, FRIT), shape([(-0.03 + 0.022 * math.cos(a), 0.035 + 0.022 * math.sin(a)) for a in (k * math.tau / 6 for k in range(6))], 0.036, "white")]
    # tyres along the sides and one on the nose
    tyre = lambda r=0.29: K.lathe("tyre", [(r * 0.62, 0), (r * 0.90, 0), (r, 0.045), (r, 0.115), (r * 0.90, 0.16), (r * 0.62, 0.16), (r * 0.56, 0.08), (r * 0.62, 0)], color=RUBBER, sides=14, angle=50)
    for s in (1, -1):
        for k, t in enumerate((0.26, 0.38, 0.50, 0.62, 0.74, 0.86)):
            b, z = beam(t) + 0.02, sheer(t) - 0.26
            p.append(K.place(tyre(), (s * (b - 0.02), y0 + L * t, z), (0, 90 * s, 0)))
            p.append(ll.tube("rope", [(s * (b + 0.06), y0 + L * t, z + 0.22), (s * (b - 0.02), y0 + L * t, sheer(t) + 0.13)], 0.018, ll.mix("cream", "timber", 0.4), sides=4, caps=False))
    p.append(K.place(tyre(0.33), (0, y0 + 0.10, sheer(0) - 0.24), (90, 0, 0)))
    # the cabin: timber posts, a boarded dado, benches, roof with a cream top and a green edge
    c0, c1, hw, dz = -2.95, 4.55, 1.42, 0.90
    top = 2.92
    posts = [c0 + (c1 - c0) * k / 6 for k in range(7)]
    for s in (1, -1):
        p += [K.slab("post", (0.09, 0.09, top - dz), (s * hw, y, dz), wood, r=0.010) for y in posts]
        p.append(K.slab("dado", (0.05, c1 - c0, 0.42), (s * hw, (c0 + c1) / 2, dz), wood, r=0.008))
        p.append(K.slab("rail", (0.12, c1 - c0 + 0.1, 0.05), (s * hw, (c0 + c1) / 2, dz + 0.42), K.dim(wood, 1.25), r=0.012))
        for a, b in zip(posts, posts[1:]):                 # turned rails between the posts, curved brackets above
            p += [ll.tube("bracket", [(s * hw, a + 0.04, top - 0.34), (s * hw, a + 0.12, top - 0.12), (s * hw, a + 0.32, top - 0.05)], 0.018, wood, sides=4, caps=False), ll.tube("bracket", [(s * hw, b - 0.04, top - 0.34), (s * hw, b - 0.12, top - 0.12), (s * hw, b - 0.32, top - 0.05)], 0.018, wood, sides=4, caps=False)]
        p += [K.slab("bench", (0.42, c1 - c0 - 0.7, 0.05), (s * (hw - 0.28), (c0 + c1) / 2 + 0.1, dz + 0.36), K.dim(wood, 1.35), r=0.012), K.slab("bench_front", (0.03, c1 - c0 - 0.8, 0.34), (s * (hw - 0.44), (c0 + c1) / 2 + 0.1, dz), wood, r=0)]
    p += [K.slab("back_bench", (1.7, 0.42, 0.05), (0, c1 - 0.30, dz + 0.36), K.dim(wood, 1.35), r=0.012)]
    arc = [(-1.72, 0.0), (-1.70, 0.05), (-1.15, 0.155), (0, 0.215), (1.15, 0.155), (1.70, 0.05), (1.72, 0.0), (1.10, 0.09), (0, 0.145), (-1.10, 0.09)]
    rf = K.loft("roof", [[(x, y, top + z) for x, z in arc] for y in (c0 - 0.45, c0 + 1.6, 0.8, c1 - 1.6, c1 + 0.40)], ll.mix("loop_cream", "warm_grey", 0.12), "LL_Gloss", angle=35)
    ll.paint(rf, ll.mix("timber", "cream", 0.35), where=lambda c, q: q.z < -0.3)
    p.append(rf)
    for s in (1, -1):
        p.append(K.slab("fascia", (0.05, c1 - c0 + 0.90, 0.14), (s * 1.70, (c0 + c1) / 2 - 0.02, top - 0.07), green, "LL_Gloss", r=0.012))
        p.append(K.slab("trim", (0.055, c1 - c0 + 0.92, 0.03), (s * 1.702, (c0 + c1) / 2 - 0.02, top - 0.085), "loop_yellow", "LL_Gloss", r=0))
    for y, t in ((c0 - 0.44, 0), (c1 + 0.39, 1)):
        p.append(K.slab("fascia", (3.42, 0.05, 0.14), (0, y, top - 0.05), green, "LL_Gloss", r=0.012))
    p += [K.slab("ridge", (0.10, c1 - c0 + 0.5, 0.05), (x, (c0 + c1) / 2, top + z), K.dim("loop_cream", 0.82), r=0.010) for x, z in ((-0.75, 0.165), (0.75, 0.165))]
    # paper lanterns glow under the eaves
    for s in (1, -1):
        for a, b in zip(posts, posts[1:]):
            y = (a + b) / 2
            o = K.lathe("lantern", [(0.035, 0), (0.085, 0.03), (0.105, 0.08), (0.085, 0.13), (0.035, 0.16)], (s * 1.55, y, top - 0.33), ll.mix("red", "orange", 0.25), "LL_Emit", sides=10)
            p += [o, K.lathe("cap", [(0.040, 0), (0.040, 0.02), (0, 0.022)], (s * 1.55, y, top - 0.172), "sun", "LL_Gloss", sides=8), ll.tube("string", [(s * 1.55, y, top - 0.15), (s * 1.55, y, top)], 0.006, "charcoal", sides=3, caps=False)]
    # wheelhouse end: helm, engine box, exhaust, stern rail; bow: bitts, coiled rope, lifebuoys
    p += [K.slab("engine_box", (1.0, 0.9, 0.55), (0, 5.15, 0.98), wood, r=0.02), K.slab("engine_lid", (1.08, 0.98, 0.05), (0, 5.15, 1.53), K.dim(wood, 1.35), r=0.014), ll.tube("funnel", [(0.62, 5.35, 1.0), (0.62, 5.35, 2.5), (0.62, 5.48, 2.62)], 0.055, "steel", "LL_Metal", sides=8)]
    helm = Vector((0, c0 + 0.62, dz + 1.02))
    p += [K.slab("console", (0.70, 0.34, 0.92), (0, c0 + 0.36, dz), wood, r=0.02), ll.tube("helm", [helm + Vector((0.24 * math.cos(a), 0, 0.24 * math.sin(a))) for a in (k * math.tau / 14 for k in range(14))], 0.018, K.dim(wood, 1.3), sides=5, closed=True)]
    p += [ll.tube("spoke", [helm + Vector((0.31 * math.cos(a), 0, 0.31 * math.sin(a))), helm - Vector((0.31 * math.cos(a), 0, 0.31 * math.sin(a)))], 0.012, K.dim(wood, 1.3), sides=4) for a in (0, math.pi / 3, 2 * math.pi / 3)] + [ll.tube("shaft", [helm, helm - Vector((0, 0.14, 0))], 0.03, "steel", "LL_Metal", sides=6), K.slab("stool", (0.42, 0.36, 0.52), (0, c0 + 1.20, dz), "sea", "LL_Gloss", r=0.03)]
    zt = sheer(0.97) + 0.12
    rail = [(-1.38, 4.9), (-1.32, 6.2), (1.32, 6.2), (1.38, 4.9)]
    p += [K.pipe("stern_rail", [(x, y, zt + h) for x, y in rail], 0.024, wood, "LL_Paint", 5, bend=0.12, seg=2) for h in (0.62, 0.34)] + [ll.tube("baluster", [(x, y, zt - 0.02), (x, y, zt + 0.62)], 0.022, wood, sides=5, caps=False) for x, y in ((-1.37, 4.95), (-1.34, 5.6), (-1.30, 6.17), (-0.65, 6.2), (0, 6.2), (0.65, 6.2), (1.30, 6.17), (1.34, 5.6), (1.37, 4.95))]
    zb = sheer(0.16) + 0.02
    p += [K.slab("bitt", (0.13, 0.13, 0.42), (s * 0.42, y0 + 1.75, zb - 0.05), wood, r=0.015) for s in (1, -1)] + [ll.tube("bitt_bar", [(-0.62, y0 + 1.75, zb + 0.24), (0.62, y0 + 1.75, zb + 0.24)], 0.04, wood, sides=6)]
    rope = [(0.0 + (0.16 + 0.035 * (k // 12)) * math.cos(k * math.tau / 12), y0 + 2.65 + (0.16 + 0.035 * (k // 12)) * math.sin(k * math.tau / 12), 0.98 + 0.018 * k / 12) for k in range(37)]
    p.append(ll.tube("coil", rope, 0.022, ll.mix("cream", "timber", 0.4), sides=5))
    for s in (1, -1):
        for y in (posts[1], posts[5]):
            buoy = ll.tube("buoy", [(s * (hw + 0.10), y + 0.26 * math.cos(a), dz + 0.32 + 0.26 * math.sin(a)) for a in (k * math.tau / 16 for k in range(16))], 0.060, ll.mix("orange", "coral", 0.3), "LL_Gloss", sides=7, closed=True)
            ll.paint(buoy, "white", where=lambda c, q, yy=y: abs(abs(math.degrees(math.atan2(c.z - dz - 0.32, c.y - yy))) % 90 - 45) < 13)
            p.append(buoy)
    p += [ll.tube("mast", [(0, c0 + 0.1, top + 0.18), (0, c0 + 0.1, top + 1.0)], 0.025, "loop_cream", "LL_Gloss", sides=6), K.lathe("mast_lamp", [(0.045, 0), (0.055, 0.03), (0.045, 0.09), (0, 0.11)], (0, c0 + 0.1, top + 1.0), LAMP, "LL_Emit", sides=8)]
    flag = K.double(ll.mesh("pennant", [(0, c0 + 0.12, top + 0.96), (0, c0 + 0.12, top + 0.66), (0.02, c0 + 0.62, top + 0.81)], [(0, 1, 2)], "loop_yellow", "LL_Cloth"))
    p.append(flag)
    return finish("SM_Bumboat", p, [], -0.3, 2.4, 0.9, 0.28)
