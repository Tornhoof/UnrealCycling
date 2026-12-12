import unreal

def inspect_weather(level_path, tag):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(level_path)
    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    descs = lib.get_actor_descs()
    guids = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in ("Weather", "Rain", "Ultra_Dynamic_Sky", "UDS"))
    ]
    if guids:
        lib.load_actors(guids)
    for a in eas.get_all_level_actors():
        cn = a.get_class().get_name()
        lbl = a.get_actor_label()
        if any(k in cn or k in lbl for k in ("Weather", "Rain")):
            unreal.log(f"[Diag][{tag}] ACTOR {lbl} ({cn}) loc={a.get_actor_location()} scale={a.get_actor_scale3d()} spatial={a.get_editor_property('is_spatially_loaded')}")
            for prop in (
                "Weather", "Weather_Preset", "Weather_Type", "Change_Weather_Randomly",
                "Use_Weather_Override_Volumes", "Priority", "Fade_Distance", "FadeDistance",
                "Volume_Extent", "Extent", "Radius", "Rain", "Cloud_Coverage", "Fog",
                "Override_Weather", "Enabled", "Active", "Soft_Transition_Distance"
            ):
                try:
                    v = a.get_editor_property(prop)
                    unreal.log(f"[Diag][{tag}]   prop {prop} = {v}")
                except Exception:
                    pass
            # Also inspect all Box/Sphere/Brush components
            for c in a.get_components_by_class(unreal.SceneComponent):
                ccn = c.get_class().get_name()
                if any(k in ccn for k in ("Box", "Sphere", "Shape", "Brush", "Collision")):
                    extra = ""
                    if hasattr(c, "get_unscaled_box_extent"):
                        extra = f" unscaled_extent={c.get_unscaled_box_extent()} scaled_extent={c.get_scaled_box_extent()}"
                    unreal.log(f"[Diag][{tag}]   comp {c.get_name()} ({ccn}) scale={c.get_component_scale()}{extra}")

def main():
    inspect_weather("/Game/Maps/CyclingTestTrack", "V1")
    inspect_weather("/Game/Maps/AlpineForest40km", "V2")

    # Now inspect exact PCG tiles intersecting our clearing masks and landmark positions on V2
    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    all_descs = lib.get_actor_descs()
    non_pcg = [d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")]
    lib.load_actors(non_pcg)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    pcg_descs = [d for d in all_descs if str(d.label).startswith("PCG_v2_")]

    def box_overlap(b1_origin, b1_ext, b2):
        # b2 is unreal.Box (min, max)
        return not (
            (b1_origin.x + b1_ext.x) < b2.min.x or (b1_origin.x - b1_ext.x) > b2.max.x or
            (b1_origin.y + b1_ext.y) < b2.min.y or (b1_origin.y - b1_ext.y) > b2.max.y
        )

    for clr_lbl in (
        "LakeVistaClearing_Waldsee_693",
        "LakeVistaClearing_Waldsee_JettyBay",
        "CanopyClearing_BirchMeadow",
        "LakeVistaClearing_Waterfall",
        "LakeVistaClearing_NebelwaldValley",
        "CanopyClearing_Forsthuette",
        "LakeVistaClearing_Tannensee_Shore",
    ):
        a = by_lbl.get(clr_lbl)
        if not a:
            unreal.log_warning(f"[Diag][V2] MISSING clearing: {clr_lbl}")
            continue
        org, ext = a.get_actor_bounds(False)
        hits = [str(d.label) for d in pcg_descs if box_overlap(org, ext, d.bounds)]
        unreal.log(f"[Diag][V2] {clr_lbl}: loc=({a.get_actor_location().x:.0f},{a.get_actor_location().y:.0f},{a.get_actor_location().z:.0f}) ext=({ext.x:.0f},{ext.y:.0f},{ext.z:.0f}) tags={list(a.tags)} -> PCG tiles: {sorted(hits)}")

    # Also check exact PCG tiles covering the exact camera spline points km 7.86, 23.22, 28.97, 30.00, 34.65
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)
    for name, km in (("Jetty", 7.86), ("Waterfall", 23.22), ("Nebelwald", 28.97), ("RainZone", 30.00), ("Forsthuette", 34.65)):
        p = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        hits = [str(d.label) for d in pcg_descs if d.bounds.min.x <= p.x <= d.bounds.max.x and d.bounds.min.y <= p.y <= d.bounds.max.y]
        unreal.log(f"[Diag][V2] Spot {name} km={km} pos=({p.x:.0f},{p.y:.0f},{p.z:.0f}) -> PCG tiles: {sorted(hits)}")

    for lbl in ("Waldsee_Boardwalk_Deck", "Waldsee_TimberJetty_Deck", "Forsthuette_Floor", "Forsthuette_Roof", "Tannensee_ForestLake_Water", "Nebelwald_VistaRail_Top"):
        a = by_lbl.get(lbl)
        if a:
            unreal.log(f"[Diag][V2] Actor {lbl}: loc={a.get_actor_location()} rot={a.get_actor_rotation()} scale={a.get_actor_scale3d()}")

if __name__ == "__main__":
    main()
