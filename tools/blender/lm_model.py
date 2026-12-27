"""What a landmark script hands back, and the steps from there to a finished GLB."""
from dataclasses import dataclass, field

import bpy

import ll
import lm_kit as k


@dataclass
class Model:
    key: str                      # name in footprints.json
    title: str
    geo: k.Geo                    # the body: becomes SM_LM_<key>
    height: float
    replaces: list
    about: str
    source: str
    clear: k.Geo = None           # see-through glass: kept out of the shading bake, then joined to the body
    parts: dict = field(default_factory=dict)   # name -> (Geo, origin): separate objects (wheel, water, lights)
    pivots: dict = field(default_factory=dict)  # name -> the axis that part turns about
    extra: dict = field(default_factory=dict)   # anything else worth writing in landmarks.json
    ao: float = 12.0
    ao_samples: int = 24
    root: float = 5.0                            # how far its foundations go below the ground, for sites that are not quite level
    outlines: list = field(default_factory=list)
    plan: tuple = (150, 60, (0, 0))              # radius, height to draw the outlines at, centre
    shots: list = field(default_factory=list)    # (suffix, camera, look at, lens, sun)
    floor: str = "C4BCAA"


def finish(m, quick=False, want=None, draw_plan=False, export=True):
    body = m.geo.obj(f"SM_LM_{m.key}")
    parts = [geo.obj(name, origin) for name, (geo, origin) in m.parts.items()]
    clear = m.clear.obj("_clear") if m.clear and m.clear.f else None
    under = m.geo.footing(m.root)
    under = under.obj("_under") if under.f else None
    if not quick:
        extra = [o for o in (clear, under, *parts) if o]
        k.bake(body, m.ao, m.ao_samples, hide=extra)
        for p in parts:
            if {s.name for s in p.data.materials} - {"LL_Emit", "LL_Water", "LL_Leaf"}:
                k.bake(p, m.ao, m.ao_samples, hide=[body] + [o for o in extra if o is not p])
    if clear or under:
        body = ll.join(f"SM_LM_{m.key}", [body, clear, under])
    total = sum(ll.tris(o) for o in (body, *parts))
    lo = min((o.matrix_world @ v.co).z for o in (body, *parts) for v in o.data.vertices)
    hi = max((o.matrix_world @ v.co).z for o in (body, *parts) for v in o.data.vertices)
    print(f"MODEL {m.key}: {total} triangles, z {lo:.1f} to {hi:.1f}", flush=True)
    if not quick and export:
        k.save(m.key, [body, *parts], m.title, m.height, m.replaces, m.about, m.source, m.pivots, m.extra)
    if draw_plan:
        k.plan(f"lm_{m.key}_plan", m.plan[0], m.plan[1], m.outlines, m.plan[2])
    for s in m.shots:
        if want and s[0] not in want:
            continue
        name, cam, look, lens, sun = s
        k.shot(f"lm_{m.key}_{name}", cam, look, lens, sun=sun, floor=m.floor)
    return total
