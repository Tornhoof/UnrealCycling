import unreal

WOV_BP_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Override_Volume"
RAIN_PRESET_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/Rain"


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    all_descs = lib.get_actor_descs()
    lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
    lib.load_actors([
        d.guid for d in all_descs
        if any(k in str(d.label) for k in ("CyclingTrail", "UDW_RainZone", "Ultra_Dynamic_Weather"))
    ])

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)

    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label() == "UDW_RainZone_Nebelwald_v2":
            eas.destroy_actor(a)

    wov_cls = unreal.EditorAssetLibrary.load_blueprint_class(WOV_BP_PATH)
    rain_preset = unreal.EditorAssetLibrary.load_asset(RAIN_PRESET_PATH)
    assert wov_cls and rain_preset, f"Missing wov_cls={wov_cls} or rain_preset={rain_preset}"

    sp_r = spline.get_location_at_distance_along_spline(3000000.0, unreal.SplineCoordinateSpace.WORLD)
    wov = eas.spawn_actor_from_class(wov_cls, unreal.Vector(sp_r.x, sp_r.y, sp_r.z + 1000.0))
    wov.set_actor_label("UDW_RainZone_Nebelwald_v2")
    wov.set_folder_path("Lighting")
    # Match v1's scale Z=36, wider XY=1.4 (~1.3km along km 29.45..30.65 -> keeps Nebelwald Overlook at km 28.97 bright & dry!)
    wov.set_actor_scale3d(unreal.Vector(1.4, 1.4, 36.0))
    wov.set_editor_property("Weather", rain_preset)
    wov.set_editor_property("Priority", 1)
    wov.set_editor_property("is_spatially_loaded", False)
    wov.tags = [unreal.Name("RainAudioZone")]
    wov.modify()

    # Log box bounds so we know exact km coverage!
    org, ext = wov.get_actor_bounds(False)
    unreal.log(f"[RainSpawn] Spawned UDW_RainZone_Nebelwald_v2 at ({sp_r.x:.0f},{sp_r.y:.0f},{sp_r.z+1000:.0f}) bounds_ext=({ext.x:.0f},{ext.y:.0f},{ext.z:.0f}) Weather={wov.get_editor_property('Weather')}")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[RainSpawn] SAVED!")


if __name__ == "__main__":
    main()
