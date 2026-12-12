import unreal

# Curate each biome's PCG Pick_* nodes so EVERY European Quixel species is represented
# with 1 hero variant per species (<= ~32 ISKM components/tile instead of 77),
# keeping UE 5.9 SkinningSceneExtension ObjectSpaceBuffer well below the 1<<22 limit
# even when 16+ World Partition tiles stream in simultaneously!

BIOME_CAPS = {
    "/Game/PCG/v2/PCG_Alpine40km_Forest":   {"Pick_Trees": 12, "Pick_Shrubs": 7, "Pick_Understory": 8},
    "/Game/PCG/v2/PCG_Alpine40km_Lakeside": {"Pick_Trees": 12, "Pick_Shrubs": 7, "Pick_Understory": 9},
    "/Game/PCG/v2/PCG_Alpine40km_Birch":    {"Pick_Trees": 11, "Pick_Shrubs": 6, "Pick_Understory": 8},
}

# Prioritize keeping our diverse European species (1 variant per species folder first!)
def species_key(path_str: str) -> str:
    # e.g. /Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_A.Tree_Black_Alder_01_A
    parts = path_str.split("/")
    if "Megaplant_Library" in parts:
        idx = parts.index("Megaplant_Library")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    return parts[-1]


def trim_pick_node(pick_node, max_entries: int):
    s = pick_node.get_settings()
    inst = s.get_editor_property("match_and_set_instance")
    entries = list(inst.get_editor_property("entries"))

    # Group by species folder, keeping highest-weight variant first
    by_sp = {}
    for e in entries:
        v = e.get_editor_property("value")
        p = str(v.get_editor_property("soft_object_path_value"))
        w = int(e.get_editor_property("weight"))
        sp = species_key(p)
        if sp not in by_sp:
            by_sp[sp] = []
        by_sp[sp].append((w, p, e))

    kept = []
    # Pass 1: 1 hero variant per species (preserves 100% of our European species diversity!)
    for sp, items in by_sp.items():
        items.sort(key=lambda x: (-x[0], x[1]))
        kept.append((items[0][0], sp, items[0][2]))

    # If still over cap, keep highest-weight species
    if len(kept) > max_entries:
        kept.sort(key=lambda x: -x[0])
        kept = kept[:max_entries]

    # If under cap, add a 2nd variant of the highest-weight hero species
    used_entries = {id(x[2]) for x in kept}
    if len(kept) < max_entries:
        extras = []
        for sp, items in by_sp.items():
            if len(items) > 1 and id(items[1][2]) not in used_entries:
                extras.append((items[1][0], sp, items[1][2]))
        extras.sort(key=lambda x: -x[0])
        for ex in extras:
            if len(kept) >= max_entries:
                break
            kept.append(ex)

    final_entries = [x[2] for x in kept]
    inst.set_editor_property("entries", final_entries)
    inst.modify()
    s.modify()
    return len(entries), len(final_entries), sorted({x[1] for x in kept})


def main():
    for gpath, caps in BIOME_CAPS.items():
        g = unreal.EditorAssetLibrary.load_asset(gpath)
        if not g:
            continue
        by_t = {str(n.node_title): n for n in g.nodes}
        tot_before = 0
        tot_after = 0
        summary = []
        for node_name, cap in caps.items():
            if node_name in by_t:
                b, a, sps = trim_pick_node(by_t[node_name], cap)
                tot_before += b
                tot_after += a
                summary.append(f"{node_name}:{b}->{a}({len(sps)}sp)")
        # Also trim Sample_Understory slightly (1.15 -> 0.65) since 240m GPU LandscapeGrassType now blankets all ground!
        if "Sample_Understory" in by_t:
            st = by_t["Sample_Understory"].get_settings()
            st.set_editor_property("points_per_squared_meter", 0.65)
            st.modify()
        g.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(g)
        unreal.log(f"[TrimPCG] {gpath.split('/')[-1]}: total ISKM species {tot_before} -> {tot_after} | " + ", ".join(summary))


if __name__ == "__main__":
    main()
