import time
import unreal

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ok = les.load_level("/Game/Maps/AlpineForest40km")
    unreal.log(f"[AlpinePCG] Loaded /Game/Maps/AlpineForest40km: {ok}")

    lib = unreal.WorldPartitionBlueprintLibrary
    sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    g_forest = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Forest")
    g_lakeside = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
    g_birch = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Birch")

    pcg_descs = sorted(
        [d for d in lib.get_actor_descs() if str(d.label).startswith("PCG_v2_")],
        key=lambda d: str(d.label),
    )
    unreal.log(f"[AlpinePCG] Found {len(pcg_descs)} PCG_v2_ tiles")

    # Unload all PCG_v2_ tiles first
    lib.unload_actors([d.guid for d in pcg_descs])

    total_ism = 0
    total_iskm = 0
    generated_now = 0
    skipped = 0
    t_all = time.time()

    # Check if we can pump PCG subsystem ticks synchronously in NullRHI
    for idx, d in enumerate(pcg_descs):
        lbl = str(d.label)
        inter = lib.get_intersecting_actor_descs(d.bounds)
        ls_guids = [x.guid for x in inter if "Landscape" in str(x.label) or "Landscape" in str(x.native_class)]
        lib.load_actors(list(ls_guids) + [d.guid])

        vol = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
        if not vol:
            unreal.log_warning(f"[AlpinePCG] [{idx+1}/{len(pcg_descs)}] {lbl}: NOT FOUND after load")
            continue

        # Check if already generated and saved from Batch 1
        existing_ism = sum(c.get_instance_count() for c in vol.get_components_by_class(unreal.InstancedStaticMeshComponent))
        existing_iskm = sum(c.get_instance_count() for c in vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent))
        if existing_iskm > 0:
            # Ensure render_static = True
            for c in vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent):
                c.set_editor_property("render_static", True)
            total_ism += existing_ism
            total_iskm += existing_iskm
            skipped += 1
            unreal.log(f"[AlpinePCG] [{idx+1}/{len(pcg_descs)}] {lbl}: SKIP (already generated ISM={existing_ism:,} ISKM={existing_iskm:,})")
            lib.unload_actors([d.guid])
            continue

        comp = vol.get_component_by_class(unreal.PCGComponent)
        comp.cleanup_local(True)
        comp.set_graph(g_lakeside if "Lakeside" in lbl else (g_birch if "Birch" in lbl else g_forest))

        t0 = time.time()
        res = sub.execute_graph_instance(comp)
        # Wait using wait_for_graph_instance or poll
        unreal.log(f"[AlpinePCG] [{idx+1}/{len(pcg_descs)}] {lbl}: scheduled is_complete={res.is_complete} err={res.error}")
        # In commandlet mode, tick PCG graph execution via PCGWorldPartitionBuilderHelper or Editor tick
        # Wait up to 60s pumping engine ticks
        ticks = 0
        while not res.is_complete and ticks < 600:
            unreal.SystemLibrary.collect_garbage() if False else None
            time.sleep(0.05)
            ticks += 1
            if ticks == 40 and not res.is_complete:
                unreal.log_warning(f"[AlpinePCG] {lbl} not ticking in sync script — breaking test")
                return

        ism = sum(c.get_instance_count() for c in vol.get_components_by_class(unreal.InstancedStaticMeshComponent))
        iskm = 0
        for c in vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent):
            iskm += c.get_instance_count()
            c.set_editor_property("render_static", True)
        vol.modify()
        total_ism += ism
        total_iskm += iskm
        generated_now += 1
        unreal.log(f"[AlpinePCG] [{idx+1}/{len(pcg_descs)}] {lbl}: DONE ISM={ism:,} ISKM={iskm:,} ({time.time()-t0:.1f}s)")

        if generated_now % 6 == 0:
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log(f"[AlpinePCG] Saved checkpoint after {generated_now} tiles")

        lib.unload_actors([d.guid])

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log(f"[AlpinePCG] ALL DONE in {time.time()-t_all:.1f}s | generated={generated_now} skipped={skipped} | ISM={total_ism:,} ISKM={total_iskm:,}")

if __name__ == "__main__":
    main()
