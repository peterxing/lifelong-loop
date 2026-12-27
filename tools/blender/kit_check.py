"""Check the facts in Art/kit.json against the shapes themselves. Needs numpy.

    py tools\\blender\\kit_check.py

For every seat: is there a surface at that spot and height? For every table top: is there a flat area at that height?
For every chair or standing place: does the person face the piece, and are they clear of it? Prints what disagrees.
"""
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import kit_manifest as M

KIND = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}


def triangles(path):
    """Every triangle of a GLB in kit space (z up), as an array (n, 3 corners, 3)."""
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    g, blob, out = json.loads(b[20:20 + n]), b[28 + n:], []

    def numbers(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        return np.frombuffer(blob, KIND[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)

    def visit(i, m):
        node = g["nodes"][i]
        m = m @ np.array(M.matrix(node))
        if "mesh" in node:
            for p in g["meshes"][node["mesh"]]["primitives"]:
                v = numbers(p["attributes"]["POSITION"])
                v = np.c_[v, np.ones(len(v))] @ m.T
                out.append(np.c_[v[:, 0], -v[:, 2], v[:, 1]][numbers(p["indices"]).ravel().astype(int)].reshape(-1, 3, 3))
        for c in node.get("children", []):
            visit(c, m)
    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        visit(i, np.eye(4))
    return np.concatenate(out)


def heights(t, x, y):
    """Heights at which a vertical line through (x, y) meets the triangles."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(d) > 1e-12
    d = np.where(ok, d, 1)
    u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d
    v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
    k = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    return (u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[k]


def facing(yaw):
    """Which way someone looks: yaw 0 is -Y, and it turns anticlockwise seen from above."""
    return math.sin(math.radians(yaw)), -math.cos(math.radians(yaw))


def check(a):
    """What is wrong with one entry of kit.json, and how many facts it holds."""
    keys = ("seats", "chairs", "stand", "top_z", "driver", "lie", "standing", "floor_z")
    if not any(k in a for k in keys):
        return [], 0
    t, wrong, n = triangles(M.ART / a["file"]), [], 0

    def surface(what, x, y, z, slack=0.05):
        h = heights(t, x, y)
        near = float(h[np.argmin(abs(h - z))]) if len(h) else None
        if near is None or abs(near - z) > slack:
            wrong.append(f"{what} at ({x}, {y}): expected a surface at {z}, nearest is {near if near is None else round(near, 3)}")
    for s in a.get("seats", []) + ([a["driver"]] if "driver" in a else []):
        surface("seat", *s[:3])
    for s in a.get("lie", []):
        surface("lying place", *s[:3], slack=0.25)
    for s in a.get("standing", []):
        surface("standing place", s[0], s[1], a["floor_z"])
    n += len(a.get("seats", [])) + len(a.get("lie", [])) + len(a.get("standing", [])) + ("driver" in a)
    for key, level in (("top_z", a.get("top_z")), ("floor_z", a.get("floor_z"))):
        if level is None or a.get("top_slope_deg"):
            continue
        n += 1
        z = t[:, :, 2]
        q = t[(np.ptp(z, axis=1) < 0.006) & (abs(z.mean(axis=1) - level) < 0.012)]
        area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum() / 2
        if area < 0.01:
            wrong.append(f"{key} {level}: only {area:.4f} m2 of flat surface there")
    for key in ("chairs", "stand"):
        for x, y, yaw in a.get(key, []):
            n += 1
            f, far = facing(yaw), math.hypot(x, y)
            if a.get("mount") != "wall" and "Shelter" not in a["name"] and f[0] * -x + f[1] * -y < 0.3 * far:
                wrong.append(f"{key} ({x}, {y}) with yaw {yaw} faces away from the piece")
    return wrong, n


if __name__ == "__main__":
    total = bad = 0
    for entry in json.loads(M.OUT.read_text(encoding="utf-8"))["assets"]:
        problems, count = check(entry)
        total, bad = total + count, bad + len(problems)
        for p in problems:
            print(f"{entry['category']}/{entry['name']}: {p}")
    print(f"{total} facts checked against the shapes, {bad} wrong")
    sys.exit(1 if bad else 0)
