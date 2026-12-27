"""Import the music, ambience, effects and voices: Art/audio/*.wav -> /Game/Audio/<name>.

    tools\\unreal\\headless.ps1 -Python tools\\unreal\\audio.py -NoRender
"""
import json
import os

import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
root = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
art = os.path.join(root, "Art", "audio")
made = failed = skipped = 0
for f in json.load(open(os.path.join(art, "audio.json"), encoding="utf8"))["files"]:
    wav, name = os.path.join(art, f["file"]), f["name"]
    disk = os.path.join(root, "Content", "Audio", name + ".uasset")
    if os.path.exists(disk) and os.path.getmtime(disk) > os.path.getmtime(wav):
        skipped += 1
        continue
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", wav)
    task.set_editor_property("destination_path", "/Game/Audio")
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("async_", False)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    tools.import_asset_tasks([task])
    s = lib.load_asset(f"/Game/Audio/{name}")
    if not isinstance(s, unreal.SoundWave):
        failed += 1
        unreal.log_error(f"LL audio {name} didn't import")
        continue
    long = f["kind"] in ("music", "ambience")
    s.set_editor_property("looping", bool(f.get("loop")))
    s.set_editor_property("compression_quality", 62 if long else 50)
    if long:
        s.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.FORCE_INLINE if f["seconds"] < 1 else unreal.SoundWaveLoadingBehavior.LOAD_ON_DEMAND)
    lib.save_loaded_asset(s)
    made += 1
unreal.log(f"LL audio finished: {made} made, {skipped} up to date, {failed} failed")
