"""Build Singapore's landmarks at true size and true compass direction, one GLB each (Art/landmarks/SM_LM_<name>.glb).

    blender -b --factory-startup --python tools/blender/landmarks.py -- [names] [--quick] [--plan] [--shots a,b] [--no-shots] [--deck_z 36]

With no names it builds all of them. --quick skips the shading bake and the export and only draws the previews.
--deck_z sets the height of a bridge's deck above the ground (henderson_waves and helix_bridge).
Always start Blender through tools/slot.py, so that it waits for free memory.
"""
import argparse
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ll
import lm_model

WHERE = {
    "lm_bay": ("marina_bay_sands", "esplanade", "singapore_flyer", "supertree_grove", "garden_domes", "artscience"),
    "lm_merlion": ("merlion",),
    "lm_learning": ("the_hive", "adm_ntu", "utown", "lasalle"),
    "lm_civic": ("fusionopolis", "national_library", "moe_hq", "lifelong_learning"),
    "lm_city": ("jewel_changi", "changi_tower", "national_stadium", "pinnacle_duxton", "interlace"),
    "lm_heritage": ("sultan_mosque", "buddha_tooth", "national_gallery"),
    "lm_bridges": ("helix_bridge", "henderson_waves"),
}


def main():
    every = [n for v in WHERE.values() for n in v]
    ap = argparse.ArgumentParser(prog="landmarks.py")
    ap.add_argument("names", nargs="*", choices=[*every, []], help="which landmarks (default: all)")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--shots", type=lambda s: s.split(","))
    ap.add_argument("--deck_z", type=float)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    failed = []
    for name in a.names or every:
        module, t = next(m for m, v in WHERE.items() if name in v), time.time()
        try:
            ll.reset()
            options = {"deck_z": a.deck_z} if a.deck_z is not None and module == "lm_bridges" else {}
            model = getattr(__import__(module), name)(**options)
            print(f"BUILT {name} in {time.time() - t:.0f}s", flush=True)
            lm_model.finish(model, a.quick, ["-"] if a.no_shots else a.shots, a.plan)
        except Exception:
            traceback.print_exc()
            failed.append(name)
        print(f"DONE {name} in {time.time() - t:.0f}s", flush=True)
    if failed:
        raise SystemExit("Failed: " + ", ".join(failed))


main()
