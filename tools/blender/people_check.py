#!/usr/bin/env python3
"""Check every file in Art/people without Blender: py tools\\blender\\people_check.py [NAME...]

Reads the GLB itself (its JSON and its numbers) and confirms that each person has one skinned mesh, the shared
bones in the shared order, every clip and expression, vertex colours, sane weights and allowed materials. It also
plays the walk back from the file: loops must close, feet must stay on the ground, and a planted foot must move at
the walk speed written in people.json.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

ART = Path(__file__).resolve().parents[2] / "Art" / "people"
PARENTS = {"pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "neck": "spine_02", "head": "neck"}
for s in "lr":
    PARENTS.update({f"clavicle_{s}": "spine_02", f"upperarm_{s}": f"clavicle_{s}", f"lowerarm_{s}": f"upperarm_{s}", f"hand_{s}": f"lowerarm_{s}", f"thigh_{s}": "pelvis", f"calf_{s}": f"thigh_{s}", f"foot_{s}": f"calf_{s}"})
CLIPS = {"idle", "walk", "run", "talk", "listen", "wave", "cheer", "think", "worried", "sit_idle", "sit_write", "sit_type", "read", "phone", "point"}
FACES = {"blink", "smile", "sad", "mouth_open", "brows_up", "brows_worried"}
ONCE = {"wave", "cheer", "point"}
MATERIALS = {"LL_Skin", "LL_Cloth", "LL_Hair", "LL_Eye", "LL_Gloss", "LL_Metal", "LL_Emit", "LL_Paint"}
KAKI = dict(parents={"body": "root", "head": "body", "ear_l": "head", "ear_r": "head", "paw_l": "body", "paw_r": "body", "tail_01": "body", "tail_02": "tail_01"},
            clips={"hover", "happy", "think", "talk", "alert", "sleep"}, faces={"blink", "happy", "curious", "worried"})
TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Glb:
    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, size = struct.unpack("<III", raw[:12])
        assert magic == 0x46546C67 and version == 2 and size == len(raw), "not a complete GLB 2.0 file"
        n = struct.unpack("<I", raw[12:16])[0]
        self.j = json.loads(raw[20:20 + n])
        self.bin = raw[28 + n:]

    def view(self, i, dtype, count, width, offset=0):
        v = self.j["bufferViews"][i]
        at, stride, item = v.get("byteOffset", 0) + offset, v.get("byteStride"), np.dtype(dtype).itemsize * width
        if stride and stride != item:
            rows = np.frombuffer(self.bin, np.uint8, stride * (count - 1) + item, at)
            return np.stack([rows[k * stride:k * stride + item] for k in range(count)]).copy().view(dtype).reshape(count, width)
        return np.frombuffer(self.bin, dtype, count * width, at).reshape(count, width)

    def read(self, i):
        a = self.j["accessors"][i]
        t, w = TYPES[a["componentType"]], WIDTH[a["type"]]
        out = self.view(a["bufferView"], t, a["count"], w, a.get("byteOffset", 0)).copy() if "bufferView" in a else np.zeros((a["count"], w), t)
        if "sparse" in a:
            s = a["sparse"]
            idx = self.view(s["indices"]["bufferView"], TYPES[s["indices"]["componentType"]], s["count"], 1, s["indices"].get("byteOffset", 0)).ravel()
            out[idx] = self.view(s["values"]["bufferView"], t, s["count"], w, s["values"].get("byteOffset", 0))
        if a.get("normalized"):
            out = out / np.iinfo(t).max
        return out


def matrix(q):
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(*q.shape[:-1], 3, 3)


def play(g, anim, times, joints, parents):
    """World rotation and position of every joint at the given times."""
    nodes, tracks = g.j["nodes"], {}
    for c in anim["channels"]:
        s = anim["samplers"][c["sampler"]]
        tracks[c["target"]["node"], c["target"]["path"]] = (g.read(s["input"]).ravel(), g.read(s["output"]))
    R, P = {}, {}
    for name in ["root" if "root" in joints else next(iter(joints))] + list(parents):
        i = joints[name]
        n = nodes[i]
        q, t = np.tile(np.array(n.get("rotation", [0, 0, 0, 1]), float), (len(times), 1)), np.tile(np.array(n.get("translation", [0, 0, 0]), float), (len(times), 1))
        if (i, "rotation") in tracks:
            k, v = tracks[i, "rotation"]
            q = np.stack([np.interp(times, k, v[:, c]) for c in range(4)], 1)
        if (i, "translation") in tracks:
            k, v = tracks[i, "translation"]
            t = np.stack([np.interp(times, k, v[:, c]) for c in range(3)], 1)
        L = matrix(q)
        p = parents.get(name)
        R[name], P[name] = (L, t) if p is None else (R[p] @ L, P[p] + np.einsum("nij,nj->ni", R[p], t))
    return R, P


def check(path, facts):
    g = Glb(path)
    j, bad = g.j, []
    say = lambda ok, text: bad.append(text) if not ok else None
    kaki = path.stem == "SK_kaki"
    parents = KAKI["parents"] if kaki else PARENTS
    clips = KAKI["clips"] if kaki else CLIPS | set(facts.get("extra_clips", [])) | ({"drive_idle"} if "captain" in path.stem else set())
    faces = KAKI["faces"] if kaki else FACES
    skinned = [n for n in j["nodes"] if "skin" in n]
    say(len(skinned) == 1 and len(j.get("skins", [])) == 1 and len(j["meshes"]) == 1, "needs exactly one skinned mesh")
    say(not j.get("images") and not j.get("textures") and not j.get("cameras") and "KHR_lights_punctual" not in j.get("extensionsUsed", []), "has images, cameras or lights")
    ids = j["skins"][0]["joints"]
    names = [j["nodes"][i]["name"] for i in ids]
    joints = dict(zip(names, ids))
    say(set(names) == set(parents) | {"root"}, f"joints differ: {sorted(set(names) ^ (set(parents) | {'root'}))}")
    up = {c: j["nodes"][i]["name"] for i in ids for c in j["nodes"][i].get("children", [])}
    say(all(up.get(joints.get(k)) == v for k, v in parents.items()), "bone hierarchy differs")
    anims = {a["name"]: a for a in j.get("animations", [])}
    say(set(anims) == clips and len(anims) == len(j.get("animations", [])), f"clips differ: {sorted(set(anims) ^ clips)}")
    mesh = j["meshes"][0]
    say(set(mesh.get("extras", {}).get("targetNames", [])) == faces, f"expressions differ: {mesh.get('extras')}")
    say({m["name"] for m in j["materials"]} <= MATERIALS, f"materials: {[m['name'] for m in j['materials']]}")
    tris, verts, low, high = 0, 0, np.full(3, 9.0), np.full(3, -9.0)
    moved = np.zeros(len(faces))
    for p in mesh["primitives"]:
        a = p["attributes"]
        say("COLOR_0" in a and "NORMAL" in a and "JOINTS_0" in a and "JOINTS_1" not in a, "missing colours, normals or joints, or more than 4 influences")
        say(len(p.get("targets", [])) == len(faces), "expressions missing on part of the mesh")
        V, W, C = g.read(a["POSITION"]), g.read(a["WEIGHTS_0"]).astype(float), g.read(a["COLOR_0"]).astype(float)
        say(np.abs(W.sum(1) - 1).max() < .01, "weights don't add up to 1")
        say(np.isfinite(V).all() and C.shape[1] == 4, "bad numbers, or colours without alpha")
        say(C[:, 3].min() > .2 and C[:, 3].std() > 0 or len(V) < 400, "ambient occlusion looks unbaked")
        for i, t in enumerate(p.get("targets", [])):
            moved[i] = max(moved[i], np.abs(g.read(t["POSITION"])).max())
        tris += j["accessors"][p["indices"]]["count"] // 3
        verts += len(V)
        low, high = np.minimum(low, V.min(0)), np.maximum(high, V.max(0))
    say((moved > .0005).all(), f"an expression moves nothing: {moved.round(4)}")
    say(6000 <= tris <= 12000 or kaki and tris <= 12000, f"{tris} triangles")
    size = path.stat().st_size / 1024
    say(size < 1536, f"{size:.0f} KB")
    say(low[1] > -.02, f"goes {low[1]:.3f} m below the ground")
    if not kaki:
        say(abs(facts.get("height", 0) - high[1]) < .16, f"is {high[1]:.2f} m tall but should be {facts.get('height')}")
    for n, a in anims.items():
        end = max(g.read(s["input"]).max() for s in a["samplers"])
        say(abs(end - facts.get("clips", {}).get(n, end)) < .02, f"{n} is {end:.2f} s, not {facts.get('clips', {}).get(n)}")
        R, P = play(g, a, np.array([0.0, end]), joints, parents)
        gap = max(np.abs(P[k][0] - P[k][1]).max() for k in parents)
        say(gap < .002, f"{n} does not return to where it starts ({gap:.3f} m)")
    slide = ""
    if facts.get("wheelchair"):                       # the feet rest on the footplate; the hands travel with the push rim
        t = np.arange(0, facts["clips"]["walk"], 1 / 60)
        for clip in anims:
            R, P = play(g, anims[clip], np.linspace(0, facts["clips"][clip], 40), joints, parents)
            say(max(np.ptp(P[k], axis=0).max() for k in ("foot_l", "foot_r", "thigh_l")) < .025, f"{clip}: feet or hips leave the chair")
        for clip in ("walk", "run"):
            t = np.linspace(0, .28 * facts["clips"][clip], 12)
            P = play(g, anims[clip], t, joints, parents)[1]["hand_l"]
            speed = np.linalg.norm(np.diff(P, axis=0), axis=1).mean() / (t[1] - t[0])
            say(.7 < speed / facts[clip + "_speed"] < 1.25, f"{clip}: the pushing hand moves at {speed:.2f} m/s, people.json says {facts[clip + '_speed']}")
            slide += f" {clip} {speed:.2f}"
    elif not kaki and "walk" in anims:
        for clip, key in (("walk", "walk_speed"), ("run", "run_speed")):
            v = facts.get(key, 0)
            end = max(g.read(s["input"]).max() for s in anims[clip]["samplers"])
            t = np.arange(0, end, 1 / 60)
            R, P = play(g, anims[clip], t, joints, parents)
            rest = {k: np.linalg.inv(np.array(g.read(j["skins"][0]["inverseBindMatrices"])[ids.index(joints[k])]).reshape(4, 4).T) for k in ("foot_l", "foot_r")}
            for k in rest:
                ball = rest[k][:3, 3] + rest[k][:3, 1] * facts.get("ball", .12)          # along the foot bone
                ball = np.array([rest[k][0, 3], 0, ball[2]])
                A = R[k] @ rest[k][:3, :3].T
                b = P[k] + np.einsum("nij,j->ni", A, ball - rest[k][:3, 3])
                down = (b[1:, 1] < .004) & (b[:-1, 1] < .004)
                speed = np.median(-np.diff(b[:, 2])[down] * 60) if down.any() else 0
                say(abs(speed - v) < .05 * max(v, .5) + .01, f"{clip}: planted {k} moves at {speed:.2f} m/s, people.json says {v}")
                say(b[:, 1].min() > -.012, f"{clip}: {k} sinks {b[:, 1].min():.3f} m")
                slide = f"{slide} {clip} {speed:.2f}" if k == "foot_l" else slide
    print(f"{'ok  ' if not bad else 'FAIL'} {path.name:28s} {tris:6d} tris {verts:6d} verts {size:6.0f} KB {len(anims):2d} clips{slide}")
    for b in dict.fromkeys(bad):
        print("       -", b)
    return not bad


if __name__ == "__main__":
    listed = {p["file"]: p for p in json.loads((ART / "people.json").read_text(encoding="utf-8"))["people"]} if (ART / "people.json").exists() else {}
    files = [ART / f"SK_{n}.glb" for n in sys.argv[1:]] or sorted(ART.glob("SK_*.glb"))
    good = [check(f, listed.get(f.name, {})) for f in files]
    print(f"{sum(good)} of {len(good)} files pass")
    sys.exit(0 if all(good) else 1)
