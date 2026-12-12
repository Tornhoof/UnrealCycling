import unreal

BIOME_SPECS = {
    "/Game/PCG/v2/PCG_Alpine40km_Forest": {
        "trees": [
            ("/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/Tree_English_Oak_Forest_01_A", 2),
            ("/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/Tree_English_Oak_Forest_01_B", 2),
            ("/Game/Megaplant_Library/Tree_Hornbeam/Tree_Hornbeam_01/Tree_Hornbeam_01_A", 2),
            ("/Game/Megaplant_Library/Tree_Hornbeam/Tree_Hornbeam_01/Tree_Hornbeam_01_B", 2),
            ("/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_A", 2),
            ("/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_C", 2),
            ("/Game/Megaplant_Library/Tree_Dead_Pine/Tree_Dead_Pine_01/Tree_Dead_Pine_A", 1),
            ("/Game/Megaplant_Library/Tree_Dead_Pine/Tree_Dead_Pine_01/Tree_Dead_Pine_B", 1),
            ("/Game/Megaplant_Library/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_A", 2),
        ],
        "shrubs": [
            ("/Game/Megaplant_Library/Tree_Elder/Tree_Elder_01/Tree_Elder_01_A", 2),
            ("/Game/Megaplant_Library/Tree_Elder/Tree_Elder_01/Tree_Elder_01_B", 2),
        ],
        "understory": [
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_A", 3),
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_B", 3),
            ("/Game/Megaplant_Library/Plant_Small_Balsam/Plant_Small_Balsam_01/Plant_Small_Balsam_01_A", 3),
            ("/Game/Megaplant_Library/Plant_Small_Balsam/Plant_Small_Balsam_01/Plant_Small_Balsam_01_B", 3),
        ],
    },
    "/Game/PCG/v2/PCG_Alpine40km_Lakeside": {
        "trees": [
            ("/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_A", 4),
            ("/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_B", 4),
            ("/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_A", 3),
            ("/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_B", 3),
            ("/Game/Megaplant_Library/Tree_Black_Poplar/Tree_Black_Poplar_01/Tree_Black_Poplar_01_A", 3),
            ("/Game/Megaplant_Library/Tree_Black_Poplar/Tree_Black_Poplar_01/Tree_Black_Poplar_01_B", 2),
            ("/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/Tree_English_Oak_Forest_01_A", 2),
            ("/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_A", 2),
        ],
        "shrubs": [
            ("/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/Shrub_Beach_Rose_01_A", 4),
            ("/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/Shrub_Beach_Rose_01_B", 4),
            ("/Game/Megaplant_Library/Tree_Elder/Tree_Elder_01/Tree_Elder_01_A", 2),
        ],
        "understory": [
            ("/Game/Megaplant_Library/Plant_Dry_Common_Reeds/Plant_Dry_Common_Reeds_01/Plant_Dry_Common_Reed_A", 4),
            ("/Game/Megaplant_Library/Plant_Dry_Common_Reeds/Plant_Dry_Common_Reeds_01/Plant_Dry_Common_Reed_B", 4),
            ("/Game/Megaplant_Library/Plant_Bulrush/Plant_Bulrush_01/Plant_Common_Bulrush_01_A", 4),
            ("/Game/Megaplant_Library/Plant_Bulrush/Plant_Bulrush_01/Plant_Common_Bulrush_01_B", 4),
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_A", 3),
        ],
    },
    "/Game/PCG/v2/PCG_Alpine40km_Birch": {
        "trees": [
            ("/Game/Megaplant_Library/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_A", 4),
            ("/Game/Megaplant_Library/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_B", 4),
            ("/Game/Megaplant_Library/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_C", 3),
            ("/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_A", 3),
            ("/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_B", 3),
            ("/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/Tree_English_Oak_Forest_01_A", 2),
            ("/Game/Megaplant_Library/Tree_Hornbeam/Tree_Hornbeam_01/Tree_Hornbeam_01_A", 2),
        ],
        "shrubs": [
            ("/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/Shrub_Beach_Rose_01_A", 3),
            ("/Game/Megaplant_Library/Tree_Elder/Tree_Elder_01/Tree_Elder_01_A", 2),
        ],
        "understory": [
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_A", 5),
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_B", 5),
            ("/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_C", 4),
            ("/Game/Megaplant_Library/Plant_Small_Balsam/Plant_Small_Balsam_01/Plant_Small_Balsam_01_A", 4),
            ("/Game/Megaplant_Library/Plant_Small_Balsam/Plant_Small_Balsam_01/Plant_Small_Balsam_01_B", 4),
        ],
    },
}


def append_weighted_meshes(pick_node, mesh_list):
    s = pick_node.get_settings()
    inst = s.get_editor_property("match_and_set_instance")
    entries = list(inst.get_editor_property("entries"))
    existing_paths = set()
    for e in entries:
        v = e.get_editor_property("value")
        existing_paths.add(str(v.get_editor_property("soft_object_path_value")))

    added = 0
    for mpath, weight in mesh_list:
        full = f"{mpath}.{mpath.split('/')[-1]}"
        if full in existing_paths or mpath in existing_paths:
            continue
        if not unreal.EditorAssetLibrary.does_asset_exist(mpath):
            unreal.log_warning(f"[RemPCG] Missing asset {mpath}")
            continue
        entry = unreal.PCGMatchAndSetWeightedEntry()
        val = unreal.PCGMetadataTypesConstantStruct()
        val.set_editor_property("type", unreal.PCGMetadataTypes.SOFT_OBJECT_PATH)
        val.set_editor_property("soft_object_path_value", unreal.SoftObjectPath(full))
        entry.set_editor_property("value", val)
        entry.set_editor_property("weight", int(weight))
        entries.append(entry)
        existing_paths.add(full)
        added += 1

    if added > 0:
        inst.set_editor_property("entries", entries)
        inst.modify()
        s.modify()
    return added, len(entries)


def main():
    for gpath, spec in BIOME_SPECS.items():
        g = unreal.EditorAssetLibrary.load_asset(gpath)
        if not g:
            continue
        by_t = {str(n.node_title): n for n in g.nodes}

        # 1. WIDEN ROAD EXCLUSION BOUNDS -> ZERO LOW BRANCHES CROSSING THE RIDING PATH!
        #    Clear_Trees:  +-950cm (9.5m trunk setback from centerline -> 19m canopy tunnel!)
        #    Clear_Shrubs: +-600cm (6.0m bush setback from centerline -> clean gravel shoulders!)
        #    Clear_Verge:  +-330cm (3.3m verge setback -> ferns/flowers right beside gravel edge!)
        if "Clear_Trees" in by_t:
            st = by_t["Clear_Trees"].get_settings()
            st.set_editor_property("bounds_min", unreal.Vector(-950.0, -950.0, -1500.0))
            st.set_editor_property("bounds_max", unreal.Vector( 950.0,  950.0,  1500.0))
        if "Clear_Shrubs" in by_t:
            st = by_t["Clear_Shrubs"].get_settings()
            st.set_editor_property("bounds_min", unreal.Vector(-600.0, -600.0, -1500.0))
            st.set_editor_property("bounds_max", unreal.Vector( 600.0,  600.0,  1500.0))
        if "Clear_Verge" in by_t:
            st = by_t["Clear_Verge"].get_settings()
            st.set_editor_property("bounds_min", unreal.Vector(-330.0, -330.0, -1500.0))
            st.set_editor_property("bounds_max", unreal.Vector( 330.0,  330.0,  1500.0))

        # 2. DISCONNECT CanopyClearingMask -> Diff_Understory so meadow & lake clearings keep 100% lush wildflowers/ferns!
        cm = by_t.get("Get Canopy Clearing Mask")
        du = by_t.get("Diff_Understory")
        if cm and du:
            try:
                g.remove_edge(cm, "Out", du, "Differences")
                unreal.log(f"[RemPCG] Disconnected CanopyClearingMask -> Diff_Understory on {gpath} (clearings stay lush!)")
            except Exception as ex:
                unreal.log_warning(f"[RemPCG] remove_edge note on {gpath}: {ex}")

        # 3. ADD ALL NEW EUROPEAN QUIXEL MEGAPLANTS INTO BIOME SPAWNERS!
        t_add, t_tot = append_weighted_meshes(by_t["Pick_Trees"], spec["trees"]) if "Pick_Trees" in by_t else (0, 0)
        s_add, s_tot = append_weighted_meshes(by_t["Pick_Shrubs"], spec["shrubs"]) if "Pick_Shrubs" in by_t else (0, 0)
        u_add, u_tot = append_weighted_meshes(by_t["Pick_Understory"], spec["understory"]) if "Pick_Understory" in by_t else (0, 0)

        g.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(g)
        unreal.log(f"[RemPCG] Saved {gpath}: Clear_Trees=+-9.5m, Clear_Shrubs=+-6.0m, Clear_Verge=+-3.3m | Trees +{t_add} ({t_tot}), Shrubs +{s_add} ({s_tot}), Understory +{u_add} ({u_tot})")

if __name__ == "__main__":
    main()
