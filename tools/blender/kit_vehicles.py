"""The road's other vehicles: four cars, taxi, van and lorry. Registered by kit_street.py; bodies come from kit_cars.py."""
import math

import kit_cars as C
import kit_util as K
import ll
from kit_cars import DRAFT, FRIT, LAMP, RED, RUBBER, band, door, lamp, plates

CAR = [(35, 0.22, 1.2), (150, 0.28, 1.2), (90, 0.06, 1.15)]
SIZE = (1000, 620)


def pane(points, r=0.05):
    """A side window: corners in the side view."""
    return K.round_poly([(*p[:2], p[2] if len(p) > 2 else r) for p in points], r, 2)


@K.asset("vehicles", "SM_Car_A", views=CAR, size=SIZE, ao=False)
def hatch():
    """A small hatchback, the car that does the school run."""
    sil = [(-1.86, 0.21), (-1.955, 0.30, 0.05), (-1.965, 0.58, 0.10), (-1.80, 0.800, 0.16), (-1.02, 0.965, 0.10), (-0.24, 1.425, 0.22), (0.30, 1.505, 0.6), (1.02, 1.480, 0.4), (1.60, 1.375, 0.10), (1.83, 1.000, 0.12), (1.945, 0.880, 0.10), (1.965, 0.42, 0.10), (1.86, 0.22)]
    front, rear = pane([(-0.85, 0.965), (0.245, 0.965), (0.245, 1.415), (-0.10, 1.395), (-0.36, 1.285, 0.10)]), pane([(0.355, 0.965), (1.12, 0.980), (1.26, 1.10), (1.16, 1.355), (0.80, 1.40), (0.355, 1.415)])
    doors = [door(front, -0.875, 0.345, 0.290), door(rear, 0.310, 0.345, wheel=(1.27, 0.30, 0.40))]
    faces = {"paint": [(band(0.38, 0.52, 0.50, 0.06, smile=0.05), FRIT, "LL_Gloss")] + plates(0.405, 0.66), "lamps": [("lamp_head", lamp(0.61, 0.745, 0.40, 0.66, 0.06, tilt=0.03), LAMP), ("lamp_tail", lamp(0.70, 0.865, 0.46, 0.70, 0.05, True), RED)]}
    return C.build_car("SM_Car_A", sil, 1.72, 0.935, (-1.29, 1.27), 0.30, "coral", [front, rear], doors, [(-0.985, 0.985, -0.29, 1.395), (1.62, 1.335, 1.815, 1.03)], faces, seats=(-0.15, 0.72))


@K.asset("vehicles", "SM_Car_B", views=CAR, size=SIZE, ao=False)
def sedan():
    """The family saloon."""
    sil = [(-2.16, 0.21), (-2.262, 0.30, 0.05), (-2.268, 0.56, 0.10), (-2.10, 0.760, 0.16), (-1.18, 0.935, 0.14), (-0.30, 1.385, 0.26), (0.28, 1.452, 0.6), (0.95, 1.415, 0.5), (1.62, 1.075, 0.22), (2.12, 1.030, 0.14), (2.262, 0.90, 0.08), (2.265, 0.42, 0.10), (2.16, 0.22)]
    front, rear = pane([(-0.96, 0.940), (0.225, 0.945), (0.225, 1.365), (-0.12, 1.345), (-0.42, 1.225, 0.10)]), pane([(0.335, 0.945), (1.20, 0.980), (1.28, 1.050), (0.98, 1.260, 0.10), (0.70, 1.340, 0.12), (0.335, 1.365)])
    doors = [door(front, -0.985, 0.345, 0.270), door(rear, 0.290, 0.345, wheel=(1.36, 0.32, 0.42))]
    faces = {"paint": [(band(0.37, 0.545, 0.46, 0.08, smile=0.02), FRIT, "LL_Gloss")] + plates(0.40, 0.70), "lamps": [("lamp_head", lamp(0.585, 0.685, 0.42, 0.74, 0.045, tilt=0.03), LAMP), ("lamp_tail", lamp(0.76, 0.885, 0.38, 0.75, 0.05, True), RED)]}
    return C.build_car("SM_Car_B", sil, 1.80, 0.910, (-1.42, 1.36), 0.32, ll.mix("steel", "white", 0.55), [front, rear], doors, [(-1.13, 0.965, -0.36, 1.350), (1.02, 1.375, 1.56, 1.110)], faces, seats=(-0.15, 0.78))


@K.asset("vehicles", "SM_Car_C", views=CAR, size=SIZE, ao=False)
def suv():
    """Tall, square-shouldered, usually full of football boots."""
    sil = [(-2.06, 0.27), (-2.185, 0.36, 0.05), (-2.200, 0.72, 0.10), (-2.06, 0.930, 0.16), (-1.10, 1.075, 0.12), (-0.46, 1.565, 0.22), (0.10, 1.665, 0.6), (1.30, 1.655, 0.6), (1.86, 1.560, 0.10), (2.05, 1.120, 0.12), (2.165, 1.010, 0.10), (2.190, 0.52, 0.10), (2.06, 0.28)]
    front, rear = pane([(-0.89, 1.080), (0.205, 1.080), (0.205, 1.570), (-0.20, 1.550), (-0.50, 1.420, 0.10)]), pane([(0.315, 1.080), (1.14, 1.080), (1.22, 1.16), (1.18, 1.550), (0.315, 1.570)])
    quarter = pane([(1.36, 1.10), (1.72, 1.16), (1.66, 1.50), (1.33, 1.55)], 0.06)
    doors = [door(front, -0.915, 0.455, 0.250), door(rear, 0.270, 0.455, wheel=(1.33, 0.36, 0.47))]
    faces = {"paint": [(band(0.47, 0.72, 0.42, 0.07), FRIT, "LL_Gloss"), (band(0.625, 0.650, 0.38, 0.012), ll.mix("steel", "white", 0.4), "LL_Gloss")] + plates(0.495, 0.80), "lamps": [("lamp_head", lamp(0.735, 0.865, 0.46, 0.74, 0.05), LAMP), ("lamp_tail", lamp(0.84, 1.00, 0.52, 0.76, 0.05, True), RED)]}

    def rails(b, ov, sides):
        x = b.half(0.4, 1.62) - 0.13
        return [K.pipe("rail", [(s * x, -0.30, 1.645), (s * x, -0.18, 1.725), (s * x, 1.36, 1.725), (s * x, 1.50, 1.650)], 0.018, ll.mix("steel", "white", 0.3), "LL_Metal", 5, bend=0.05, seg=1) for s in (1, -1)]
    return C.build_car("SM_Car_C", sil, 1.86, 1.045, (-1.40, 1.33), 0.36, ll.mix("sea", "navy", 0.35), [front, rear, quarter], doors, [(-1.055, 1.105, -0.51, 1.530), (1.875, 1.515, 2.035, 1.150)], faces, trim_low=0.44, extras=rails, seats=(-0.15, 0.74), arch_r=0.425, wheel_w=0.23)


@K.asset("vehicles", "SM_Car_D", views=CAR, size=SIZE, ao=False)
def electric():
    """The little electric one, round as a pebble, with a cream roof."""
    sil = [(-1.60, 0.22), (-1.715, 0.31, 0.06), (-1.755, 0.62, 0.20), (-1.56, 0.905, 0.24), (-1.10, 1.030, 0.20), (-0.52, 1.470, 0.30), (0.10, 1.590, 0.7), (0.80, 1.560, 0.6), (1.42, 1.370, 0.24), (1.66, 0.960, 0.24), (1.735, 0.60, 0.20), (1.70, 0.31, 0.08), (1.60, 0.22)]
    front, rear = pane([(-0.85, 1.005), (0.295, 1.000), (0.295, 1.490), (-0.14, 1.470), (-0.52, 1.325, 0.14)], 0.09), pane([(0.405, 1.000), (1.14, 1.012), (1.22, 1.13, 0.10), (1.03, 1.405, 0.14), (0.405, 1.490)], 0.09)
    doors = [door(front, -0.850, 0.350, 0.340, nose=(-1.15, 0.30, 0.40)), door(rear, 0.360, 0.350, wheel=(1.14, 0.30, 0.40))]
    faces = {"paint": [(band(0.500, 0.545, 0.42, 0.02, smile=0.07), FRIT, "LL_Gloss")] + plates(0.365, 0.50), "lamps": [("lamp_head", lamp(0.655, 0.845, 0.40, 0.60, 0.10), LAMP), ("lamp_tail", lamp(0.70, 0.86, 0.44, 0.61, 0.08, True), RED)]}

    def plug(b, ov, sides):
        s = sides[1]
        return [C.shell(s.pad("flap", K.circle(0.065, 8, (-1.33, 0.84)), 0.004, ll.mix("mint", "white", 0.25), "LL_Gloss", b=0.004), 0.2, 0.6), s.sheet("bolt", K.ccw([(-1.340, 0.872), (-1.355, 0.836), (-1.333, 0.838), (-1.320, 0.806), (-1.306, 0.846), (-1.328, 0.844)]), depth=-0.0055, color="loop_green")]
    return C.build_car("SM_Car_D", sil, 1.68, 0.980, (-1.15, 1.14), 0.30, ll.mix("mint", "teal", 0.30), [front, rear], doors, [(-1.055, 1.060, -0.565, 1.440), (1.435, 1.330, 1.635, 1.010)], faces, roof="loop_cream", extras=plug, seats=(-0.15, 0.64), body={"r": 0.13, "bow": (0.18, 0.13), "front": (0.60, 0.17), "back": (0.55, 0.15)}, rim="loop_cream", bulb=0.33)


@K.asset("vehicles", "SM_Taxi", views=CAR, size=SIZE, ao=False)
def taxi():
    """A city taxi in the Loop's own colours, with a lit blank sign on the roof."""
    sil = [(-2.14, 0.21), (-2.250, 0.30, 0.05), (-2.262, 0.58, 0.10), (-2.09, 0.790, 0.16), (-1.18, 0.960, 0.14), (-0.36, 1.450, 0.26), (0.24, 1.530, 0.6), (1.02, 1.500, 0.5), (1.72, 1.110, 0.22), (2.14, 1.050, 0.14), (2.252, 0.92, 0.08), (2.258, 0.42, 0.10), (2.14, 0.22)]
    front, rear = pane([(-0.96, 0.965), (0.225, 0.965), (0.225, 1.440), (-0.16, 1.420), (-0.46, 1.285, 0.10)]), pane([(0.335, 0.965), (1.24, 0.998), (1.34, 1.078), (1.06, 1.318, 0.10), (0.76, 1.415, 0.12), (0.335, 1.440)])
    doors = [door(front, -0.985, 0.345, 0.270), door(rear, 0.290, 0.345, wheel=(1.36, 0.32, 0.42))]
    faces = {"paint": [(band(0.37, 0.555, 0.46, 0.08, smile=0.03), FRIT, "LL_Gloss")] + plates(0.40, 0.72), "lamps": [("lamp_head", lamp(0.600, 0.720, 0.42, 0.73, 0.055, tilt=0.02), LAMP), ("lamp_tail", lamp(0.78, 0.905, 0.42, 0.74, 0.05, True), RED)]}
    line = [(-2.02, 0.742), (2.16, 0.800), (2.16, 0.832), (-2.02, 0.760)]

    def sign(b, ov, sides):
        base = K.stack("sign_base", K.rrect(-0.33, 0.205, 0.33, 0.415, 0.05, 1), [(0.0, 0.0), (0.0, 0.035), (0.02, 0.045)], "loop_green", "LL_Gloss", (0, 0, 1.525), angle=50)
        lit = K.stack("sign_lit", K.rrect(-0.30, 0.225, 0.30, 0.395, 0.05, 1), [(0.0, 0.0), (0.0, 0.03), (0.022, 0.120), (0.048, 0.135)], ll.mix("sun", "loop_cream", 0.55), "LL_Emit", (0, 0, 1.565), angle=50)
        return [base, lit]
    return C.build_car("SM_Taxi", sil, 1.80, 0.930, (-1.42, 1.36), 0.32, "loop_green", [front, rear], doors, [(-1.13, 0.990, -0.42, 1.415), (1.09, 1.460, 1.66, 1.145)], faces, roof="loop_cream", extras=sign, seats=(-0.15, 0.80), flank=[(line, "loop_yellow")], roof_line=[(-3, 0.945), (1.38, 0.945), (1.74, 1.122), (1.74, 9), (-3, 9)])


@K.asset("vehicles", "SM_Van", views=CAR, size=SIZE, ao=False)
def van():
    """A delivery van with a sliding door on each side."""
    sil = [(-2.32, 0.25), (-2.430, 0.35, 0.06), (-2.450, 0.78, 0.14), (-2.26, 1.040, 0.18), (-1.92, 1.140, 0.16), (-1.10, 1.840, 0.26), (-0.50, 1.965, 0.4), (1.60, 1.965, 0.5), (2.34, 1.935, 0.12), (2.445, 1.10, 0.8), (2.450, 0.40, 0.08), (2.36, 0.26)]
    front = pane([(-1.70, 1.150), (-0.42, 1.150), (-0.42, 1.730), (-0.94, 1.705), (-1.26, 1.525, 0.12)], 0.06)
    hatch_ = K.round_poly([(-0.325, 0.44, 0.04), (0.82, 0.44, 0.04), (0.82, 1.800, 0.05), (-0.325, 1.800, 0.05)], 0.05, 3)
    doors = [door(front, -1.72, 0.44, -0.365, nose=(-1.58, 0.34, 0.45)), hatch_]
    white = ll.mix("white", "sky", 0.10)
    seam = lambda b, R: [(-0.008, b.t(2.34, 1.90)), (0.008, b.t(2.34, 1.90)), (0.008, b.t(2.45, 0.46)), (-0.008, b.t(2.45, 0.46))]
    faces = {"paint": [(band(0.46, 0.68, 0.50, 0.07, smile=0.02), FRIT, "LL_Gloss"), (seam, K.dim(white, 0.45), "LL_Gloss")] + plates(0.50, 0.60),
             "lamps": [("lamp_head", lamp(0.80, 0.965, 0.48, 0.74, 0.06), LAMP), ("lamp_tail", lamp(0.86, 1.13, 0.66, 0.79, 0.04, True), RED)]}
    sky, sun = ll.mix("sky", "teal", 0.25), "loop_yellow"
    wave = K.round_poly([(0.97, 1.25), (2.16, 1.25), (2.16, 1.72, 0.10), (1.42, 1.72, 0.25), (0.97, 1.46, 0.25)], 0.06, 3)
    dot = K.circle(0.13, 14, (1.12, 1.66))

    def dress(b, ov, sides):
        return [sides[s].pad("track", sides[s].m(K.rrect(0.88, 1.135, 2.05, 1.170, 0.015, 1)), 0.006, K.dim(white, 0.55), "LL_Gloss", b=0.004, us=[s * 1.4]) for s in (1, -1)]
    return C.build_car("SM_Van", sil, 1.92, 1.115, (-1.58, 1.46), 0.34, white, [front], doors, [(-1.875, 1.175, -1.145, 1.800), (2.360, 1.80, 2.435, 1.18)], faces, trim_low=0.42, extras=dress, seats=(-0.95,), slide=(1,), body={"tumble": 0.17, "r": 0.12, "bow": (0.17, 0.03), "mid": 0.75}, arch_r=0.405, wheel_w=0.21, rim=ll.mix("steel", "white", 0.2), flank=[(wave, sky), (dot, sun)])


@K.asset("vehicles", "SM_Lorry", views=[(35, 0.22, 1.2), (150, 0.28, 1.2)], size=SIZE, ao=False)
def lorry():
    """A 6 m box lorry: tilt cab, corrugated box, roller door at the back (a separate object)."""
    sil = [(-3.02, 0.42), (-3.085, 0.50, 0.05), (-3.10, 1.05, 0.30), (-3.04, 1.32, 0.12), (-2.72, 2.12, 0.18), (-2.40, 2.235, 0.20), (-1.62, 2.235, 0.10), (-1.50, 2.10, 0.08), (-1.50, 0.46, 0.05), (-1.60, 0.42)]
    front = pane([(-2.82, 1.30), (-1.92, 1.30), (-1.92, 1.98), (-2.52, 1.98), (-2.66, 1.90, 0.08)], 0.06)
    side = [K.round_poly([(-2.62, 0.98, 0.06), (-2.18, 0.98, 0.05), (-1.95, 0.72, 0.10), (-1.86, 0.72, 0.04), (-1.86, 2.045, 0.06), (-2.54, 2.045, 0.08), (-2.91, 1.33, 0.08), (-2.93, 1.05, 0.06)], 0.05, 3)]
    c = ll.mix("orange", "coral", 0.25)
    faces = {"paint": [(band(0.86, 1.10, 0.62, 0.05), FRIT, "LL_Gloss"), (band(0.50, 0.585, 0.24, 0.012), "white", "LL_Gloss")], "lamps": [("lamp_head", lamp(0.64, 0.79, 0.56, 0.80, 0.05), LAMP)]}
    parts = C.build_car("SM_Lorry", sil, 2.04, 1.27, (-2.36, 1.62), 0.42, c, [front], side, [(-3.015, 1.385, -2.735, 2.085)], faces, trim_low=0.60, seats=(-2.05,), body={"tumble": 0.06, "r": 0.10, "bow": (0.10, 0.0), "crown": 0.012, "back": (0.1, 0.0), "front": (0.5, 0.08), "mid": 1.0, "barrel": 0.01}, arch_r=0.50, wheel_w=0.24, rim=ll.mix("steel", "white", 0.3), handle_z=1.18)
    steel, box_c, edge = K.dim(RUBBER, 0.9), ll.mix("white", "cream", 0.35), ll.mix(ll.mix("white", "cream", 0.35), "steel", 0.3)
    p = [K.slab("rail", (0.10, 4.75, 0.20), (x, 0.80, 0.55), steel, r=0.008) for x in (-0.42, 0.42)] + [K.slab("cross", (1.9, 0.09, 0.12), (0, y, 0.68), steel, r=0) for y in (-1.1, 0.0, 1.0, 2.2, 3.0)]
    x0, y0, y1, z0, z1 = 1.10, -1.38, 3.14, 0.80, 2.86
    for s in (1, -1):                                      # corrugated sides
        n, vs = 40, []
        for k in range(n + 1):
            y = y0 + 0.06 + (y1 - y0 - 0.12) * k / n
            q = s * (x0 - (0.034 if (k // 2) % 2 else 0.004))
            vs += [(q, y, z0 + 0.10), (q, y, z1 - 0.10)]
        fs = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(n)]
        p.append(ll.mesh("corrugated", vs, fs if s > 0 else [f[::-1] for f in fs], box_c, "LL_Paint"))
        ll.shade(p[-1], 12)
        p += [K.slab("frame", (0.06, y1 - y0, 0.11), (s * (x0 - 0.02), (y0 + y1) / 2, z), c if z < 1 else edge, "LL_Gloss", r=0.010) for z in (z0 - 0.01, z1 - 0.10)]
        p += [K.slab("corner", (0.07, 0.07, z1 - z0), (s * (x0 - 0.025), y, z0), edge, "LL_Gloss", r=0.012) for y in (y0 + 0.03, y1 - 0.03)]
        p += [K.slab("side_lamp", (0.012, 0.09, 0.035), (s * (x0 + 0.014), y, z0 + 0.03), "orange", "LL_Emit", r=0) for y in (y0 + 0.5, y1 - 0.5)]
    p += [K.slab("roof", (2 * x0 - 0.02, y1 - y0, 0.05), (0, (y0 + y1) / 2, z1 - 0.045), box_c, "LL_Gloss", r=0.015), K.slab("nose", (2 * x0 - 0.08, 0.04, z1 - z0), (0, y0 + 0.02, z0), box_c, "LL_Gloss", r=0.01), K.slab("bed", (2 * x0 - 0.08, y1 - y0 - 0.04, 0.05), (0, (y0 + y1) / 2, z0), ll.mix("timber", "warm_grey", 0.4), r=0)]
    p.append(ll.mesh("lining", [(-x0 + 0.05, y0 + 0.05, z0 + 0.05), (x0 - 0.05, y0 + 0.05, z0 + 0.05), (x0 - 0.05, y1 - 0.05, z0 + 0.05), (-x0 + 0.05, y1 - 0.05, z0 + 0.05), (-x0 + 0.05, y0 + 0.05, z1 - 0.06), (x0 - 0.05, y0 + 0.05, z1 - 0.06), (x0 - 0.05, y1 - 0.05, z1 - 0.06), (-x0 + 0.05, y1 - 0.05, z1 - 0.06)], [(1, 0, 4, 5), (2, 1, 5, 6), (0, 3, 7, 4), (4, 7, 6, 5)], ll.mix("timber", "cream", 0.5)))
    p += [K.slab("header", (2 * x0 - 0.10, 0.08, 0.20), (0, y1 - 0.04, z1 - 0.23), edge, "LL_Gloss", r=0.012), K.slab("bumper", (2.10, 0.12, 0.13), (0, y1 - 0.02, 0.48), "charcoal", r=0.015), K.slab("plate", (0.47, 0.012, 0.10), (0, y1 + 0.045, 0.495), "sun", "LL_Gloss", r=0.004)]
    p += [K.slab("guard", (0.03, 1.75, 0.06), (s * 0.98, -0.02, z), ll.mix("steel", "white", 0.3), "LL_Metal", r=0) for s in (1, -1) for z in (0.44, 0.60)] + [K.slab("mudflap", (0.34, 0.02, 0.36), (s * 0.80, 2.18, 0.16), RUBBER, r=0) for s in (1, -1)]
    p.append(K.lathe("tank", [(0, 0), (0.18, 0), (0.20, 0.02), (0.20, 0.72), (0.18, 0.74), (0, 0.74)], (0.72, -1.10, 0.50), "steel", "LL_Metal", sides=12, rot=(-90, 0, 0)))
    tail = [K.slab("lamp_tail", (0.16, 0.03, 0.11), (s * 0.86, y1 + 0.05, 0.50), RED, "LL_Emit", r=0.008) for s in (1, -1)]
    vs, slats = [], 14
    for k in range(slats + 1):
        d, z = 0.0 if k % 2 else 0.014, z0 + 0.06 + (z1 - 0.24 - z0 - 0.06) * k / slats
        vs += [(-x0 + 0.07, y1 - 0.035 + d, z), (x0 - 0.07, y1 - 0.035 + d, z)]
    shut = K.double(ll.mesh("shutter", vs, [(2 * k + 1, 2 * k, 2 * k + 2, 2 * k + 3) for k in range(slats)], ll.mix("steel", "white", 0.55), "LL_Metal"))
    shut = ll.join("door_rear", [shut, K.slab("grip", (0.30, 0.04, 0.04), (0, y1 - 0.0, z0 + 0.10), "loop_yellow", "LL_Gloss", r=0.010)])
    box = K.grade(ll.join("box", p), 0.90, 1.02, 0.4, 2.0)
    if not DRAFT:
        for o in (box, shut):
            K.ao(o, distance=0.6, samples=36, floor=0.30)
    parts[0] = ll.join("SM_Lorry", [parts[0], box])
    return parts + [K.pivot(shut, (0, y1 - 0.03, z1 - 0.24), "door_rear"), ll.join("lamp_tail", tail)]
