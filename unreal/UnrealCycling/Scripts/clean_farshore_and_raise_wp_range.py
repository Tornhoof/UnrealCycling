import unreal

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lib = unreal.WorldPartitionBlueprintLibrary

    # 1. Remove the 4 always-loaded FarShore PCG actors so boot skinning buffer stays clean!
    removed = 0
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("PCG_v2_FarShore_"):
            eas.destroy_actor(a)
            removed += 1
    unreal.log(f"[CleanFarShore] Removed {removed} always-loaded PCG_v2_FarShore_ actors")

    # 2. Inspect WorldSettings -> WorldPartition -> RuntimeHash MainGrid LoadingRange!
    ws = next((a for a in eas.get_all_level_actors() if a.get_class().get_name() == "WorldSettings"), None)
    if ws:
        wp = ws.get_editor_property("world_partition")
        if wp:
            rh = wp.get_editor_property("runtime_hash")
            unreal.log(f"[CleanFarShore] RuntimeHash = {rh} ({rh.get_class().get_name() if rh else None})")
            if rh:
                try:
                    grids = rh.get_editor_property("runtime_grids")
                    for g in grids:
                        gname = g.get_editor_property("grid_name")
                        cell = g.get_editor_property("cell_size")
                        lrange = g.get_editor_property("loading_range")
                        unreal.log(f"[CleanFarShore]   Grid '{gname}': cell_size={cell} loading_range={lrange}")
                        # Increase MainGrid loading_range to 165000cm (1.65km) so Waldsee's far shore (1.35km across) ALWAYS streams in!
                        if lrange < 165000:
                            g.set_editor_property("loading_range", 165000)
                            unreal.log(f"[CleanFarShore]   -> Raised '{gname}' loading_range to 165000 cm (1.65 km)!")
                    rh.set_editor_property("runtime_grids", grids)
                    ws.modify()
                except Exception as ex:
                    unreal.log(f"[CleanFarShore]   Grid inspect note: {ex}")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[CleanFarShore] SAVED!")

if __name__ == "__main__":
    main()
