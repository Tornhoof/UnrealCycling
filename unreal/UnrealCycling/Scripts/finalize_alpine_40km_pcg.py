import unreal

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    pcg_descs = sorted(
        [d for d in lib.get_actor_descs() if str(d.label).startswith("PCG_v2_")],
        key=lambda d: str(d.label),
    )

    total_ism = 0
    total_iskm = 0
    nonzero = 0
    empty = []

    # Process in batches of 9 so memory stays tiny
    for i in range(0, len(pcg_descs), 9):
        batch = pcg_descs[i:i+9]
        lib.load_actors([d.guid for d in batch])
        for d in batch:
            lbl = str(d.label)
            vol = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
            if not vol:
                continue
            comp = vol.get_component_by_class(unreal.PCGComponent)
            if comp:
                comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
            ism = sum(c.get_instance_count() for c in vol.get_components_by_class(unreal.InstancedStaticMeshComponent))
            iskm = 0
            for c in vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent):
                iskm += c.get_instance_count()
                c.set_editor_property("render_static", True)
            vol.modify()
            total_ism += ism
            total_iskm += iskm
            if ism + iskm > 0:
                nonzero += 1
            else:
                empty.append(lbl)
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        lib.unload_actors([d.guid for d in batch])

    unreal.log(f"[AlpinePCG] FINALIZED {len(pcg_descs)} tiles | nonzero={nonzero} empty={len(empty)} ({empty}) | TOTAL ISM={total_ism:,} ISKM={total_iskm:,} GRAND={total_ism+total_iskm:,}")

if __name__ == "__main__":
    main()
