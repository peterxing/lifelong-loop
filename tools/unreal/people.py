"""Import the characters: Art/people/SK_*.glb -> /Game/People/<id>/SK_<id> and A_<id>_<clip>.

    tools\\unreal\\headless.ps1 -Python tools\\unreal\\people.py

Set LL_ONLY to a comma-separated list of ids to do just those; LL_FORCE=1 to redo everything.
"""
import json
import os
import re

import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
root = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
art = os.path.join(root, "Art", "people")
only = [s for s in os.environ.get("LL_ONLY", "").split(",") if s]
force = os.environ.get("LL_FORCE") == "1"
book = {p["name"]: p for p in json.load(open(os.path.join(art, "people.json"), encoding="utf8"))["people"]}
SKINNED = {"LL_Paint", "LL_Gloss", "LL_Metal", "LL_Emit", "LL_Cloth"}


def dress(name, mesh):
    """Give every slot its material. People need their own versions of the ones that furniture uses too."""
    slots, changed = [], False
    for s in mesh.get_editor_property("materials"):
        slot = str(s.get_editor_property("material_slot_name")).split(".")[0]
        path = f"/Game/Materials/Kit/MI_{slot}{'Skinned' if slot in SKINNED else ''}"
        m = lib.load_asset(path)
        if not m:
            unreal.log_error(f"LL {name}: no material for {slot}")
        changed |= s.get_editor_property("material_interface") != m
        s.set_editor_property("material_interface", m)
        slots.append(s)
    if changed:
        mesh.set_editor_property("materials", slots)
    return len(slots), changed


def pipeline():
    p = unreal.InterchangeGenericAssetsPipeline()
    p.set_editor_property("use_source_name_for_asset", False)
    mesh = p.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("import_static_meshes", False)
    mesh.set_editor_property("import_skeletal_meshes", True)
    mesh.set_editor_property("import_morph_targets", True)
    mesh.set_editor_property("create_physics_asset", False)
    both = p.get_editor_property("common_meshes_properties")
    both.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    both.set_editor_property("vertex_color_import_option", unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE)
    both.set_editor_property("recompute_normals", False)
    both.set_editor_property("recompute_tangents", True)
    anim = p.get_editor_property("animation_pipeline")
    anim.set_editor_property("import_animations", True)
    anim.set_editor_property("import_bone_tracks", True)
    mat = p.get_editor_property("material_pipeline")
    mat.set_editor_property("import_materials", False)
    mat.get_editor_property("texture_pipeline").set_editor_property("import_textures", False)
    return p


made = failed = skipped = 0
for name, info in book.items():
    glb = os.path.join(art, info["file"])
    folder = f"/Game/People/{name}"
    target = f"{folder}/SK_{name}"
    disk = os.path.join(root, "Content", "People", name, f"SK_{name}.uasset")
    if not os.path.exists(glb) or (only and name not in only):
        continue
    if not force and os.path.exists(disk) and os.path.getmtime(disk) > os.path.getmtime(glb):
        skipped += 1
        old = lib.load_asset(target)
        if old and dress(name, old)[1]:
            lib.save_loaded_asset(old, only_if_is_dirty=False)
            unreal.log(f"LL person {name}: new materials")
        continue
    if lib.does_directory_exist(folder):
        lib.delete_directory(folder)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", glb)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("automated", True)
    task.set_editor_property("async_", False)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline())
    task.set_editor_property("options", stack)
    tools.import_asset_tasks([task])

    mesh, clips = None, 0
    paths = lib.list_assets(folder, recursive=True, include_folder=False)
    for path in paths:
        a = lib.load_asset(path)
        short = a.get_name()
        if isinstance(a, unreal.SkeletalMesh):
            mesh = a
        elif isinstance(a, unreal.AnimSequence):
            clip = next((c for c in sorted(info["clips"], key=len, reverse=True) if re.search(rf"(^|[^a-z]){c}($|[^a-z])", short.lower())), None)
            if clip:
                lib.rename_asset(path, f"{folder}/A_{name}_{clip}")
                clips += 1
            else:
                unreal.log_warning(f"LL {name}: which clip is {short}?")
        elif isinstance(a, unreal.Skeleton):
            lib.rename_asset(path, f"{folder}/SKEL_{name}")
    if not mesh or not clips:
        failed += 1
        unreal.log_error(f"LL {name}: mesh {bool(mesh)}, {clips} clips from {[p.rsplit('/', 1)[-1] for p in paths]}")
        continue
    count = dress(name, mesh)[0]
    if mesh.get_path_name().split(".")[0] != target:
        lib.rename_asset(mesh.get_path_name(), target)
    lib.save_directory(folder, only_if_is_dirty=False, recursive=True)
    b = mesh.get_bounds()
    unreal.log(f"LL person {name}: {clips}/{len(info['clips'])} clips, {count} materials, {len(mesh.get_all_morph_target_names())} expressions, {b.box_extent.z * 2:.0f} cm tall")
    made += 1
unreal.log(f"LL people finished: {made} made, {skipped} up to date, {failed} failed")
