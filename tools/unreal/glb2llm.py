#!/usr/bin/env python3
"""Turn the Blender models (Art/**/*.glb) into the simple mesh files the Unreal importer reads.

    py tools\\unreal\\glb2llm.py --out <folder> [--only LoopBus Merlion]

Each file's largest object becomes <name>.llm. Other objects (doors, wheels, lamps) become
<name>__<part>.llm, and Content/Data/parts.json records where each one sits. Coordinates go back to
Blender's: metres, Z up. Characters (Art/people) aren't handled here; Unreal imports those itself.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read(path):
    b = path.read_bytes()
    assert b[:4] == b"glTF", f"{path} isn't a GLB"
    n = struct.unpack_from("<I", b, 12)[0]
    return json.loads(b[20:20 + n]), b[20 + n + 8:]


def accessor(g, blob, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    t, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
    at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    step = v.get("byteStride", 0) or t.itemsize * w
    if step == t.itemsize * w:
        x = np.frombuffer(blob, t, a["count"] * w, at).reshape(-1, w)
    else:
        x = np.stack([np.frombuffer(blob, t, w, at + k * step) for k in range(a["count"])])
    if a.get("normalized"):
        x = x.astype(np.float32) / np.iinfo(t).max
    return x


def matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m[:3, :3] = r * np.array(node.get("scale", (1, 1, 1)), float)
    m[:3, 3] = node.get("translation", (0, 0, 0))
    return m


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def convert(path, out):
    g, blob = read(path)
    found = []

    def walk(i, up):
        n = g["nodes"][i]
        m = up @ matrix(n)
        if "mesh" in n:
            found.append((n.get("name", f"node{i}"), g["meshes"][n["mesh"]], m))
        for c in n.get("children", []):
            walk(c, m)
    for i in g["scenes"][g.get("scene", 0)]["nodes"]:
        walk(i, np.eye(4))
    if not found:
        raise ValueError("no meshes")
    to_z = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # glTF's Y up -> Z up
    parts = []
    for name, mesh, m in found:
        sections, count, pivot = {}, 0, m[:3, 3].copy()
        for p in mesh["primitives"]:
            if p.get("mode", 4) != 4:
                continue
            a = p["attributes"]
            pos = accessor(g, blob, a["POSITION"]).astype(float)
            idx = accessor(g, blob, p["indices"]).ravel().astype(np.uint32) if "indices" in p else np.arange(len(pos), dtype=np.uint32)
            nrm = accessor(g, blob, a["NORMAL"]).astype(float) if "NORMAL" in a else np.tile((0, 1, 0), (len(pos), 1))
            uv = accessor(g, blob, a["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in a else np.zeros((len(pos), 2), np.float32)
            if "COLOR_0" in a:
                c = accessor(g, blob, a["COLOR_0"]).astype(float)
                c = np.column_stack([c, np.ones(len(c))]) if c.shape[1] == 3 else c
            else:
                c = np.ones((len(pos), 4))
            r = m[:3, :3]
            pos = pos @ r.T  # keep each part around its own pivot
            nrm = nrm @ np.linalg.inv(r)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
            tri = idx.reshape(-1, 3)
            if np.linalg.det(r) < 0:
                tri = tri[:, ::-1]
            mat = g["materials"][p["material"]]["name"].split(".")[0] if "material" in p else "LL_Paint"
            s = sections.setdefault(mat, [[], [], [], [], [], 0])
            s[0].append(pos @ to_z.T)
            s[1].append(nrm @ to_z.T)
            s[2].append(uv)
            s[3].append(np.column_stack([srgb(c[:, :3]), np.clip(c[:, 3], 0, 1)]))
            s[4].append(tri + s[5])
            s[5] += len(pos)
            count += len(tri)
        if count:
            parts.append((name, sections, pivot @ to_z.T, count))
    base = path.stem
    main = max(parts, key=lambda p: (p[0] == base, p[3]))
    # Nanite can't draw see-through glass, so the main piece's glass goes in a file of its own.
    if "LL_GlassClear" in main[1] and len(main[1]) > 1 and not any(p[0] == "glass" for p in parts):
        pane = main[1].pop("LL_GlassClear")
        parts.append(("glass", {"LL_GlassClear": pane}, main[2], sum(len(t) for t in pane[4])))
        parts[[p[0] for p in parts].index(main[0])] = main = (main[0], main[1], main[2], main[3] - parts[-1][3])
    record = {}
    for name, sections, pivot, count in parts:
        is_main = name == main[0]
        file = base if is_main else f"{base}__{name.replace('.', '_')}"
        if is_main:
            shift = pivot
        else:
            shift = np.zeros(3)
            record[name.replace(".", "_")] = [round(float(v), 4) for v in pivot]
        out.mkdir(parents=True, exist_ok=True)
        with open(out / f"{file}.llm", "wb") as f:
            f.write(b"LLM1" + struct.pack("<I", len(sections)))
            for mat, s in sorted(sections.items()):
                p, n, u, c, t = (np.concatenate(v) for v in s[:5])
                f.write(mat.encode().ljust(32, b"\0") + struct.pack("<II", len(p), len(t)))
                f.write((p + shift).astype("<f4").tobytes())
                f.write((np.clip(n, -1, 1) * 127).round().astype(np.int8).tobytes())
                f.write(u.astype("<f4").tobytes())
                f.write(np.zeros((len(p), 2), "<f4").tobytes())
                f.write((c * 255).round().astype(np.uint8).tobytes())
                f.write(t.astype("<u4").tobytes())
    allp = np.concatenate([np.concatenate(s[0]) + (main[2] if n == main[0] else pv) for n, ss, pv, _ in parts for s in ss.values()])
    return dict(parts=record, size=[round(float(v), 2) for v in allp.max(0) - allp.min(0)], tris=sum(p[3] for p in parts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    table = ROOT / "Content" / "Data" / "parts.json"
    table.parent.mkdir(parents=True, exist_ok=True)
    book = json.loads(table.read_text()) if table.exists() else {}
    done = bad = 0
    for path in sorted((ROOT / "Art").rglob("*.glb")):
        cat = path.parent.name
        if cat in ("people", "test") or (a.only and not any(o in path.stem for o in a.only)):
            continue
        dst = a.out / cat
        if (dst / f"{path.stem}.llm").exists() and (dst / f"{path.stem}.llm").stat().st_mtime > path.stat().st_mtime and path.stem in book:
            continue
        try:
            for old in dst.glob(f"{path.stem}__*.llm"):
                old.unlink()
            book[path.stem] = dict(cat=cat, **convert(path, dst))
            done += 1
        except Exception as e:
            bad += 1
            print("FAILED", path.name, repr(e), file=sys.stderr)
    table.write_text(json.dumps(book, indent=0, sort_keys=True))
    print(f"{done} models converted, {bad} failed, {len(book)} in the book")


if __name__ == "__main__":
    main()
