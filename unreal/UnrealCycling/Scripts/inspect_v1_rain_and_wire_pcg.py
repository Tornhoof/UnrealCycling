import unreal

def main():
    # 1. Wire Get Canopy Clearing Mask -> Diff_Understory.Differences on all 3 v2 biome graphs
    for gpath in (
        "/Game/PCG/v2/PCG_Alpine40km_Forest",
        "/Game/PCG/v2/PCG_Alpine40km_Lakeside",
        "/Game/PCG/v2/PCG_Alpine40km_Birch",
    ):
        g = unreal.EditorAssetLibrary.load_asset(gpath)
        by_t = {str(n.node_title): n for n in g.nodes}
        cm = by_t.get("Get Canopy Clearing Mask")
        du = by_t.get("Diff_Understory")
        if cm and du:
            g.add_edge(cm, "Out", du, "Differences")
            g.modify()
            unreal.EditorAssetLibrary.save_loaded_asset(g)
            unreal.log(f"[RainAndPCG] Wired CanopyClearingMask -> Diff_Understory on {gpath}")

    # 2. Inspect v1 CyclingTestTrack Weather_Override_Volume exact properties so we replicate Rain 100%!
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/CyclingTestTrack")
    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    descs = lib.get_actor_descs()
    rain_guids = [d.guid for d in descs if "Weather" in str(d.label) or "Rain" in str(d.label) or "Weather_Override" in str(d.native_class)]
    if rain_guids:
        lib.load_actors(rain_guids)
    for a in eas.get_all_level_actors():
        cname = a.get_class().get_name()
        lbl = a.get_actor_label()
        if "Weather_Override" in cname or "Rain" in lbl or "Ultra_Dynamic_Weather" in cname:
            unreal.log(f"[RainAndPCG] v1 ACTOR: {lbl} ({cname}) loc={a.get_actor_location()} scale={a.get_actor_scale3d()}")
            for prop in ("Weather", "Weather_Preset", "WeatherPreset", "Fade_Distance", "FadeDistance", "Priority", "Override_Weather", "Rain", "Fog", "Cloud_Coverage", "CloudCoverage"):
                try:
                    val = a.get_editor_property(prop)
                    unreal.log(f"[RainAndPCG]    {prop} = {val}")
                except Exception:
                    pass
            # Also list all box components & their extents
            for bc in a.get_components_by_class(unreal.BoxComponent):
                unreal.log(f"[RainAndPCG]    BoxComp {bc.get_name()} extent={bc.get_unscaled_box_extent()} scale={bc.get_component_scale()}")

if __name__ == "__main__":
    main()
