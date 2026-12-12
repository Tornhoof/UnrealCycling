import unreal

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    g_forest = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Forest")
    g_lakeside = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
    g_birch = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Birch")

    pcg_descs = sorted(
        [d for d in lib.get_actor_descs() if str(d.label).startswith("PCG_v2_")],
        key=lambda d: str(d.label),
    )
    lib.load_actors([d.guid for d in pcg_descs])

    counts = {"Forest": 0, "Lakeside": 0, "Birch": 0}
    for a in eas.get_all_level_actors():
        lbl = a.get_actor_label()
        if not lbl.startswith("PCG_v2_"):
            continue
        comp = a.get_component_by_class(unreal.PCGComponent)
        if not comp:
            continue
        if "Lakeside" in lbl:
            comp.set_graph(g_lakeside)
            counts["Lakeside"] += 1
        elif "Birch" in lbl:
            comp.set_graph(g_birch)
            counts["Birch"] += 1
        else:
            comp.set_graph(g_forest)
            counts["Forest"] += 1
        comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_LOAD)
        try:
            comp.set_editor_property("editing_mode", unreal.PCGEditorDirtyMode.NORMAL)
        except Exception:
            pass
        a.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log(f"[AlpinePCG] Assigned biome graphs to all {sum(counts.values())} tiles: {counts} and saved.")

if __name__ == "__main__":
    main()
