"""Classroom, workshop and campus props for the Lifelong Loop kit.

    py tools\\slot.py --need 1.5 -- blender.exe -b --factory-startup --python tools\\blender\\kit_school.py -- [names] [--look]

With no names it builds everything. Screens that the game draws on are separate objects called `screen`.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ll
import kit_util as K
import numpy as np
from mathutils import Matrix, Vector

METAL_LEG = ll.mix("steel", "charcoal", 0.55)
WARM_WHITE = ll.mix("white", "cream", 0.5)
BOOK_TONES = ("sea", "coral", "loop_yellow", "sage", "lilac", "teal", "terracotta", "pink", "navy", "mint", "orange", "plum")


# ---------------------------------------------------------------- small shared props

def wood_top(name, w, d, h, at=(0, 0, 0), color="timber", r=0.010, corner=0.035, cells=(7, 3), seed=1, amount=0.06, seg=2):
    """A timber or laminate board with softened edges and a gentle, uneven tone."""
    o = K.plate(name, K.rrect(-w / 2, -d / 2, w / 2, d / 2, corner, 3), 0, h, color, r=r, seg=seg)
    K.slice_at(o, "x", [-w / 2 + w * i / cells[0] for i in range(1, cells[0])])
    K.slice_at(o, "y", [-d / 2 + d * i / cells[1] for i in range(1, cells[1])])
    K.crisp(o, 40)
    K.mottle(o, amount, 0.22, seed, warm=0.04)
    ll.paint(o, K.dim(color, 0.74), where=lambda c, n: abs(n.z) < 0.35)
    return K.place(o, at)


def exercise_book(at, cover, turn=0.0, w=0.168, d=0.215, h=0.0075, label=False, tip=(0, 0)):
    """The thin staple-bound book every Singapore pupil fills by the dozen: coloured cover, dark spine, pale pages."""
    o = K.plate("ebook", K.rrect(-w / 2, -d / 2, w / 2, d / 2, (0.002, 0.012, 0.012, 0.002), 1), 0, h, "white", r=0)
    ll.paint(o, cover, where=lambda c, n: abs(n.z) > 0.5 or n.x < -0.9)
    parts = [o, K.decal("spine", K.rrect(-w / 2, -d / 2, -w / 2 + 0.018, d / 2, 0), (0, 0, h + 0.0004), K.dim(cover, 0.55), (0, 0, 0))]
    if label:
        parts.append(K.decal("label", K.rrect(-0.045, -0.026, 0.045, 0.026, 0.006, 1), (0.010, 0.030, h + 0.0005), "white", (0, 0, 0)))
        for k in range(2):
            parts.append(K.decal("rule", K.rrect(-0.034, 0, 0.034, 0.0022, 0), (0.010, 0.034 - k * 0.016, h + 0.0008), "steel", (0, 0, 0)))
    b = ll.join("ebook", parts)
    return K.place(b, at, (tip[0], tip[1], turn))


def hard_book(at, cover, w=0.17, d=0.24, h=0.032, turn=0.0, rot=(0, 0), band=None):
    """A bound book lying flat, spine to -X: boards, page block set in, a rounded spine."""
    parts = [K.slab("board", (w, d, 0.0035), (0, 0, 0), cover, r=0.0012), K.slab("board", (w, d, 0.0035), (0, 0, h - 0.0035), cover, r=0.0012)]
    parts.append(K.clean(K.slab("pages", (w - 0.010, d - 0.010, h - 0.006), (-0.002, 0, 0.003), WARM_WHITE, r=0)))
    arc = [(-w / 2 + 0.002 - 0.007 * math.sin(math.pi * i / 4), h / 2 - h / 2 * math.cos(math.pi * i / 4)) for i in range(5)]
    sp = K.plate("spine", [(x, z) for x, z in arc] + [(-w / 2 + 0.006, h), (-w / 2 + 0.006, 0)], -d / 2, d / 2, cover, r=0)
    sp.data.transform(Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    parts.append(sp)
    b = ll.join("book", parts)
    if band:
        ll.paint(b, band, where=lambda c, n: abs(c.y - d * 0.28) < 0.02 and n.x < -0.2)
    return K.place(b, at, (rot[0], rot[1], turn))


def mug(at, color="coral", inside="cream", drink="bark_dark", turn=0.0, r=0.041, h=0.095, sides=14, fine=False):
    parts = [K.lathe("mug", [(0, 0.004), (r * 0.78, 0.0), (r * 0.94, 0.008), (r, 0.022), (r, h - 0.004), (r - 0.002, h), (r - 0.006, h - 0.002), (r - 0.007, h * 0.80), (0, h * 0.80)], color=color, mat="LL_Gloss", sides=sides,
                     colors=[color, color, color, color, inside, inside, inside, drink])]
    grip = [(r - 0.004, 0, h * 0.80), (r + 0.022, 0, h * 0.78), (r + 0.031, 0, h * 0.52), (r + 0.022, 0, h * 0.27), (r - 0.004, 0, h * 0.24)]
    parts.append(ll.tube("handle", K.spline(grip, 4) if fine else grip, 0.0062, color, "LL_Gloss", sides=9 if fine else 6))
    return K.place(ll.join("mug", parts), at, (0, 0, turn))


def pencil_pot(at, color="teal", seed=1, count=6):
    rng = random.Random(seed)
    parts = [K.lathe("pot", [(0, 0), (0.036, 0), (0.039, 0.004), (0.040, 0.098), (0.038, 0.101), (0.035, 0.098), (0.034, 0.030), (0, 0.030)], color=color, mat="LL_Gloss", sides=12)]
    for i in range(count):
        a = i * math.tau / count + rng.uniform(-0.3, 0.3)
        lean = rng.uniform(0.020, 0.027)
        foot, tip = Vector((-math.cos(a) * 0.012, -math.sin(a) * 0.012, 0.032)), Vector((math.cos(a) * lean, math.sin(a) * lean, 0.10))
        d = (tip - foot).normalized()
        L = rng.uniform(0.15, 0.185)
        c = ("coral", "loop_yellow", "sea", "sage", "charcoal", "magenta")[i % 6]
        p = [foot, foot + d * (L - 0.016), foot + d * L]
        parts.append(ll.tube("pencil", p, [0.0036, 0.0036, 0.0008], c, sides=5))
        parts.append(ll.tube("wood", [foot + d * (L - 0.015), foot + d * (L + 0.001)], [0.0038, 0.0005], "timber", sides=5))
    return K.place(ll.join("pencils", parts), at)


def laptop(at=(0, 0, 0), turn=0.0, open_deg=112, shell="steel", w=0.32, d=0.22, glow=None):
    """An open laptop whose screen faces -Y. Returns (body, screen)."""
    t = 0.014
    body = [K.plate("base", K.rrect(-w / 2, -d / 2, w / 2, d / 2, 0.014, 3), 0, t, shell, "LL_Metal", r=0.004)]
    body.append(K.decal("well", K.rrect(-w * 0.42, -d * 0.02, w * 0.42, d * 0.40, 0.006, 1), (0, 0, t + 0.0004), "charcoal", (0, 0, 0)))
    for row in range(5):
        for k in range(10):
            kw = w * 0.84 / 10
            body.append(K.decal("key", K.rrect(-kw * 0.41, 0, kw * 0.41, d * 0.064, 0.0015, 1), (-w * 0.42 + kw * (k + 0.5), d * (-0.005 + row * 0.082), t + 0.0012), ll.mix("charcoal", "steel", 0.28), (0, 0, 0)))
    body.append(K.decal("pad", K.rrect(-0.045, -0.026, 0.045, 0.026, 0.005, 1), (0, -d * 0.27, t + 0.0005), ll.mix(shell, "charcoal", 0.18), (0, 0, 0)))
    lid_h = d * 0.98
    lid = [K.plate("lid", K.rrect(-w / 2, 0, w / 2, lid_h, 0.014, 3), -0.007, 0, shell, "LL_Metal", r=0.003),
           K.decal("bezel", K.rrect(-w / 2 + 0.003, 0.004, w / 2 - 0.003, lid_h - 0.003, 0.012, 2), (0, 0, 0.0005), "charcoal", (0, 0, 0), "LL_Gloss")]
    lid = ll.join("lid", lid)
    scr = K.screen("screen", w - 0.022, lid_h - 0.030, (0, 0, 0), (-90, 0, 0), glow or "sky")
    scr.data.transform(Matrix.Translation((0, lid_h / 2 + 0.004, 0.0012)))
    hinge = Matrix.Translation((0, d / 2 - 0.004, t - 0.002)) @ Matrix.Rotation(math.radians(180 - open_deg), 4, "X")
    for o in (lid, scr):
        o.data.transform(hinge)
        o.data.update()
    body.append(lid)
    body.append(ll.tube("hinge", [(-w * 0.36, d / 2 - 0.003, t), (w * 0.36, d / 2 - 0.003, t)], 0.0052, "charcoal", sides=6))
    b = ll.join("laptop", body)
    return K.place(b, at, (0, 0, turn)), K.place(scr, at, (0, 0, turn))


def drawer_front(w, h, at, color, handle="steel", face=1):
    """A drawer front with a bar handle; face is +1 for +Y, -1 for -Y."""
    parts = [K.slab("drawer", (w, 0.018, h), at, color, r=0.005)]
    y = at[1] + face * 0.030
    z = at[2] + h * 0.72
    parts.append(K.pipe("handle", [(at[0] - w * 0.18, at[1], z), (at[0] - w * 0.18, y, z), (at[0] + w * 0.18, y, z), (at[0] + w * 0.18, at[1], z)], 0.0055, handle, "LL_Metal", 6, bend=0.012, seg=2, caps=False))
    return parts


# ---------------------------------------------------------------- classroom

@K.asset("school", "SM_TeacherDesk", views=[(-24, 0.42, 1.15), (158, 0.55, 1.2), (172, 0.62, 2.6, (0.15, 0, 0.86))], ao_distance=0.45, ao_samples=64, extra={"top_z": 0.75, "chairs": [[0.12, 0.62, 0]]})
def teacher_desk():
    rng = random.Random(21)
    p = [wood_top("top", 1.44, 0.72, 0.036, (0, 0, 0.714), "timber", corner=0.045)]
    # drawers on the teacher's right, a steel frame on the left, a coloured panel towards the class
    x = -0.46
    p.append(K.slab("pedestal", (0.40, 0.60, 0.612), (x, 0.0, 0.085), ll.mix("cream", "white", 0.4), r=0.010, cuts=(0.06, 0.94)))
    p.append(K.slab("plinth", (0.36, 0.54, 0.085), (x, 0.0, 0.0), METAL_LEG, r=0.006))
    for i, h in enumerate((0.265, 0.155, 0.155)):
        z = 0.095 + (0, 0.273, 0.436)[i]
        p += drawer_front(0.376, h, (x, 0.302, z), ("sage", ll.mix("sage", "white", 0.18), ll.mix("sage", "white", 0.32))[i])
    for y in (-0.27, 0.27):
        p.append(K.pipe("leg", [(0.60, y, 0.012), (0.60, y, 0.705), (0.30, y, 0.705)], 0.020, METAL_LEG, "LL_Paint", 8, bend=0.05))
        p.append(K.lathe("glide", [(0.026, 0), (0.026, 0.014), (0.018, 0.020)], (0.60, y, 0), "charcoal", sides=8))
    p.append(K.pipe("stretcher", [(0.60, -0.27, 0.12), (0.60, 0.27, 0.12)], 0.014, METAL_LEG, "LL_Paint", 6, caps=False))
    p.append(K.slab("rail", (0.88, 0.024, 0.05), (0.18, 0.27, 0.664), METAL_LEG, r=0.006))
    p.append(K.slab("panel", (0.92, 0.018, 0.44), (0.17, -0.27, 0.262), ll.mix("teal", "loop_green", 0.35), r=0.006))
    p.append(K.slab("back", (0.38, 0.010, 0.59), (x, -0.303, 0.095), ll.mix("teal", "loop_green", 0.35), r=0.004))

    # drawings from the class, taped where everyone can see them
    face = -0.282
    def paper(cx, cz, w, h, tilt, tone):
        o = [K.decal("paper", K.rrect(-w / 2, -h / 2, w / 2, h / 2, 0.004, 1), (0, 0, 0), tone)]
        o.append(K.decal("tape", K.rrect(-0.022, h / 2 - 0.010, 0.022, h / 2 + 0.012, 0), (0, -0.0012, 0), ll.mix("sun", "white", 0.35)))
        return o, Matrix.Translation((cx, face, cz)) @ Matrix.Rotation(math.radians(tilt), 4, "Y")

    def pin(items, m):
        o = ll.join("drawing", items)
        K.clean(o) if not o.data.attributes.get("clean") else None
        o.data.transform(m)
        p.append(o)

    s, m = paper(-0.09, 0.505, 0.21, 0.150, -3, "white")                      # a green bus with a yellow stripe
    s += [K.decal("bus", K.rrect(-0.070, -0.040, 0.070, 0.030, 0.012, 2), (0, -0.0010, 0), "loop_green"), K.decal("stripe", K.rrect(-0.070, -0.006, 0.070, 0.004, 0), (0, -0.0018, 0), "loop_yellow")]
    s += [K.decal("win", K.rrect(a, 0.010, a + 0.022, 0.024, 0.003, 1), (0, -0.0018, 0), "sky") for a in (-0.058, -0.028, 0.002, 0.032)]
    s += [K.decal("wheel", K.circle(0.013, 9, (a, -0.042)), (0, -0.0024, 0), "charcoal") for a in (-0.040, 0.042)]
    pin(s, m)
    s, m = paper(0.17, 0.490, 0.150, 0.200, 4, ll.mix("sky", "white", 0.55))        # a sun over a red-roofed house
    s += [K.decal("sun", K.circle(0.021, 10, (0.040, 0.060)), (0, -0.0010, 0), "loop_yellow"), K.decal("house", K.rrect(-0.044, -0.075, 0.026, -0.018, 0), (0, -0.0010, 0), "cream"),
          K.decal("roof", [(-0.055, -0.020), (0.037, -0.020), (-0.009, 0.028)], (0, -0.0018, 0), "terracotta"), K.decal("door", K.rrect(-0.018, -0.075, 0.000, -0.040, 0), (0, -0.0018, 0), "sea"),
          K.decal("lawn", K.rrect(-0.075, -0.100, 0.075, -0.072, 0), (0, -0.0024, 0), "leaf_light")]
    pin(s, m)
    s, m = paper(0.43, 0.500, 0.190, 0.140, -2, ll.mix("sun", "white", 0.60))       # two friends holding hands
    for cx, c, skin in ((-0.034, "coral", "C98F68"), (0.034, "sea", "8A5A3C")):
        s += [K.decal("body", [(cx - 0.018, -0.045), (cx + 0.018, -0.045), (cx + 0.007, 0.010), (cx - 0.007, 0.010)], (0, -0.0010, 0), c), K.decal("head", K.circle(0.014, 9, (cx, 0.024)), (0, -0.0018, 0), skin)]
    s.append(K.decal("hands", K.rrect(-0.026, -0.012, 0.026, -0.006, 0), (0, -0.0024, 0), ll.mix("C98F68", "8A5A3C", 0.5)))
    pin(s, m)

    # on the desk: marking that never ends
    z, lx, ly = 0.7505, 0.0, 0.0
    tones = ["sea", "sage", "coral", "loop_yellow", "sea", "lilac", "teal", "terracotta", "sage", "pink", "sea", "loop_yellow", "coral", "teal", "sage", "lilac", "navy", "coral"]
    for i, c in enumerate(tones):
        lx += 0.0042 + rng.uniform(-0.004, 0.005) if i > 3 else rng.uniform(-0.003, 0.003)
        ly += rng.uniform(-0.004, 0.0045)
        p.append(exercise_book((0.46 + lx, -0.05 + ly, z), K.vary(ll.mix(c, "white", 0.10), 0.05, rng), 90 + rng.uniform(-9, 9), label=i == len(tones) - 1))
        z += 0.0079
    p.append(ll.tube("pen", [(0.50, -0.09, z + 0.005), (0.60, -0.01, z + 0.005), (0.612, 0.0, z + 0.005)], [0.0045, 0.0045, 0.0012], "red", "LL_Gloss", sides=6))
    body, scr = laptop((-0.10, -0.04, 0.7502), 180 + 6, glow=ll.mix("sky", "white", 0.45))
    p += [body, scr]
    p.append(mug((-0.42, 0.12, 0.7502), turn=35))
    p.append(pencil_pot((-0.50, -0.20, 0.7502), "loop_yellow"))
    # the book being marked, open, with a gold star
    for side in (-1, 1):
        o = K.plate("page", K.rrect(0.001, -0.108, 0.168, 0.108, 0.003, 1), 0, 0.004, WARM_WHITE, r=0)
        for v in o.data.vertices:
            v.co.z += 0.004 * math.sin(min(1, v.co.x / 0.05) * math.pi / 2) if v.co.z > 0.002 else 0
        K.place(o, (0, 0, 0), (0, 0, 0 if side > 0 else 180))
        p.append(K.place(o, (0.20, 0.215, 0.7503), (0, 0, 4)))
    star = [(0.020 * (1 if k % 2 == 0 else 0.45) * math.sin(k * math.pi / 5), 0.020 * (1 if k % 2 == 0 else 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    p.append(K.decal("star", star, (0.275, 0.262, 0.7596), "loop_yellow", (0, 0, 184)))
    for k in range(6):
        for side in (-1, 1):
            p.append(K.decal("line", K.rrect(-0.055, 0, 0.055 - 0.03 * ((k * 7 + side) % 3) * 0.5, 0.0022, 0), (0.20 + side * 0.085, 0.150 + k * 0.022, 0.7594), ll.mix("steel", "navy", 0.3), (0, 0, 4)))
    o = ll.join("SM_TeacherDesk", p)
    return K.grade(o, 0.88, 1.03, 0, 0.75)


if __name__ == "__main__":
    import kit_school_cart  # noqa: F401  (coffee cart)
    import kit_school_early  # noqa: F401  (preschool and play)
    import kit_school_furniture  # noqa: F401  (desks, chairs, tables, sofa, bed)
    import kit_school_gear  # noqa: F401  (3D printer, server rack, nursing bed, drone, telescope, sewing)
    import kit_school_life  # noqa: F401  (shelves, books, bags, lunch, prizes, plants)
    import kit_school_shop  # noqa: F401  (robot arm, lathe, electric car chassis)
    import kit_school_tech  # noqa: F401  (boards, computer desk, study pod, microscope, fume hood)
    import kit_school_work  # noqa: F401  (lab, workshop, lecture, clinic, library, small things)
    K.run("school")
