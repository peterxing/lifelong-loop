"""Make the Singapore level: the sky and the city. The city's own actor (LLCity) brings in the map tiles
while the game runs, nearest first, so the level itself stays tiny.

    tools\\unreal\\headless.ps1 -Python tools\\unreal\\level.py
"""
import unreal

lib = unreal.EditorAssetLibrary
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAP = "/Game/Maps/Singapore"

levels.new_level(MAP, False)
for cls, label in ((unreal.LLSky, "Sky"), (unreal.LLCity, "City")):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0))
    a.set_actor_label(label)
start = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 30000))
start.set_actor_label("Player start")
levels.save_current_level()
unreal.log("LL level saved")
