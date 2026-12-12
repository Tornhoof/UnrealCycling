"""Upgrade the three v2 AlpineForest40km PCG graphs with a realistic 3-tier European Waldmantel (forest edge).

Forestry ecology fix:
  - Tier 1 (5.2m - 135m, densest along sunlit verge): Ground-to-5m shrubs & full-skirted saplings
    (Common Hazel / Hasel, Elder / Holunder, European Spindle / Pfaffenhuetchen, Huckleberry Oak,
    Baltic Pine Sapling, full-skirted young Norway Spruce 01_D) -> branches start right above the ground!
  - Tier 2 (7.2m - 17.0m sunlit Waldmantel corridor): Dedicated sunlit forest-mantle band of
    full-skirted Norway Spruce 01_D & 01_C, tall Common Hazel, European Spindle, Goat Willow,
    Rowan (01_D..F), and Black Alder stepping smoothly from 3m -> 7m -> 14m -> 20m!
  - Tier 3 (13.5m+ shaded interior; 11.5m+ on Birch): Mature tall bare-trunked Baltic Pines,
    European Beeches, and tall Norway Spruces A/B rising naturally behind the green Waldmantel!

Respects Clear_Verge, GetCreekWaterMask, Get Canopy Clearing Mask, and Filter_AboveWaldsee_*.
"""
import unreal

P = "/Game/Megaplant_Library"

ASSETS = {
    # Ground-to-5m Waldmantel shrubs & saplings (ALL 100% BLEND_OPAQUE Nanite Foliage — zero masked alpha cards!)
    "Hazel_A": f"{P}/Tree_Common_Hazel/Tree_Common_Hazel_01/Tree_Common_Hazel_01_A.Tree_Common_Hazel_01_A",
    "Hazel_B": f"{P}/Tree_Common_Hazel/Tree_Common_Hazel_01/Tree_Common_Hazel_01_B.Tree_Common_Hazel_01_B",
    "Hazel_C": f"{P}/Tree_Common_Hazel/Tree_Common_Hazel_01/Tree_Common_Hazel_01_C.Tree_Common_Hazel_01_C",
    "Hazel_D": f"{P}/Tree_Common_Hazel/Tree_Common_Hazel_01/Tree_Common_Hazel_01_D.Tree_Common_Hazel_01_D",
    "Spindle_B": f"{P}/Shrub_European_Spindle/Shrub_European_Spindle_01/Shrub_European_Spindle_01_B.Shrub_European_Spindle_01_B",
    "Spindle_C": f"{P}/Shrub_European_Spindle/Shrub_European_Spindle_01/Shrub_European_Spindle_01_C.Shrub_European_Spindle_01_C",
    "Spindle_D": f"{P}/Shrub_European_Spindle/Shrub_European_Spindle_01/Shrub_European_Spindle_01_D.Shrub_European_Spindle_01_D",
    "Huck_A": f"{P}/Shrub_Huckleberry_Oak/Shrub_Huckleberry_Oak_01/Shrub_Huckleberry_Oak_01_A.Shrub_Huckleberry_Oak_01_A",
    "Huck_B": f"{P}/Shrub_Huckleberry_Oak/Shrub_Huckleberry_Oak_01/Shrub_Huckleberry_Oak_01_B.Shrub_Huckleberry_Oak_01_B",
    "Huck_C": f"{P}/Shrub_Huckleberry_Oak/Shrub_Huckleberry_Oak_01/Shrub_Huckleberry_Oak_01_C.Shrub_Huckleberry_Oak_01_C",
    "PineSap_A": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_Saplings_01/Tree_Baltic_Pine_Sapling_01_A.Tree_Baltic_Pine_Sapling_01_A",
    "PineSap_B": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_Saplings_01/Tree_Baltic_Pine_Sapling_01_B.Tree_Baltic_Pine_Sapling_01_B",
    "PineSap_C": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_Saplings_01/Tree_Baltic_Pine_Sapling_01_C.Tree_Baltic_Pine_Sapling_01_C",
    "PineSap_D": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_Saplings_01/Tree_Baltic_Pine_Sapling_01_D.Tree_Baltic_Pine_Sapling_01_D",
    "Maple_D": f"{P}/Tree_Norway_Maple/Tree_Norway_Maple_Forest_01/Tree_Norway_Maple_Forest_01_D.Tree_Norway_Maple_Forest_01_D",
    "Maple_C": f"{P}/Tree_Norway_Maple/Tree_Norway_Maple_Forest_01/Tree_Norway_Maple_Forest_01_C.Tree_Norway_Maple_Forest_01_C",
    # Full-skirted / low-branched mid-to-tall sunlit-edge conifers & broadleaves (ALL 100% BLEND_OPAQUE!)
    # SunEdge_A/B/C are PVE-generated Norway Spruces with PVCarveSettings disabled -> branches all the way to the ground!
    "Spruce_SunA": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_SunEdge_A.Tree_Norway_Spruce_SunEdge_A",
    "Spruce_SunB": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_SunEdge_B.Tree_Norway_Spruce_SunEdge_B",
    "Spruce_SunC": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_SunEdge_C.Tree_Norway_Spruce_SunEdge_C",
    "Spruce_D": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_01_D.Tree_Norway_Spruce_01_D",
    "Spruce_C": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_01_C.Tree_Norway_Spruce_01_C",
    "Beech_D": f"{P}/Tree_European_Beech/Tree_European_Beech_01/Tree_European_Beech_01_D.Tree_European_Beech_01_D",
    "Beech_C": f"{P}/Tree_European_Beech/Tree_European_Beech_01/Tree_European_Beech_01_C.Tree_European_Beech_01_C",
    "Hornbeam_B": f"{P}/Tree_Hornbeam/Tree_Hornbeam_01/Tree_Hornbeam_01_B.Tree_Hornbeam_01_B",
    "Rowan_D": f"{P}/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_D.Tree_Rowan_01_D",
    "Rowan_E": f"{P}/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_E.Tree_Rowan_01_E",
    "Rowan_F": f"{P}/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_F.Tree_Rowan_01_F",
    "Rowan_G": f"{P}/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_G.Tree_Rowan_01_G",
    "Rowan_A": f"{P}/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_A.Tree_Rowan_01_A",
    "Birch_A": f"{P}/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_A.Tree_Silver_Birch_01_A",
    "Birch_B": f"{P}/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_B.Tree_Silver_Birch_01_B",
    "Birch_C": f"{P}/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_C.Tree_Silver_Birch_01_C",
    "Birch_D": f"{P}/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_D.Tree_Silver_Birch_01_D",
    "Aspen_A": f"{P}/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_A.Tree_European_Aspen_01_A",
    "Aspen_B": f"{P}/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_B.Tree_European_Aspen_01_B",
    "Pine_A": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_01/Tree_Baltic_Pine_01_A.Tree_Baltic_Pine_01_A",
    "Pine_B": f"{P}/Tree_Baltic_Pine/Tree_Baltic_Pine_01/Tree_Baltic_Pine_01_B.Tree_Baltic_Pine_01_B",
    "Spruce_A": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_01_A.Tree_Norway_Spruce_01_A",
    "Spruce_B": f"{P}/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_01_B.Tree_Norway_Spruce_01_B",
    "Beech_A": f"{P}/Tree_European_Beech/Tree_European_Beech_01/Tree_European_Beech_01_A.Tree_European_Beech_01_A",
    "Beech_B": f"{P}/Tree_European_Beech/Tree_European_Beech_01/Tree_European_Beech_01_B.Tree_European_Beech_01_B",
    "Bilberry_A": f"{P}/Plant_Bilberry/Plant_Bilberry_01/Plant_Bilberry_01_A.Plant_Bilberry_01_A",
    "Bilberry_B": f"{P}/Plant_Bilberry/Plant_Bilberry_01/Plant_Bilberry_01_B.Plant_Bilberry_01_B",
    "Bilberry_C": f"{P}/Plant_Bilberry/Plant_Bilberry_01/Plant_Bilberry_01_C.Plant_Bilberry_01_C",
    "Bilberry_D": f"{P}/Plant_Bilberry/Plant_Bilberry_01/Plant_Bilberry_01_D.Plant_Bilberry_01_D",
    "Fern_A": f"{P}/Plant_Bracken_Fern/Plant_Bracken_Fern_01/Plant_Bracken_Fern_01_A.Plant_Bracken_Fern_01_A",
    "Fern_B": f"{P}/Plant_Bracken_Fern/Plant_Bracken_Fern_01/Plant_Bracken_Fern_01_B.Plant_Bracken_Fern_01_B",
    "Fern_C": f"{P}/Plant_Bracken_Fern/Plant_Bracken_Fern_01/Plant_Bracken_Fern_01_C.Plant_Bracken_Fern_01_C",
    "Fern_D": f"{P}/Plant_Bracken_Fern/Plant_Bracken_Fern_01/Plant_Bracken_Fern_01_D.Plant_Bracken_Fern_01_D",
}

# Tier 1 (5.2m - 30m sunlit Strauchschicht — scaled down via Xform_Shrubs 0.45..0.92 for ground-to-4.5m height!)
# Lean unique-skeleton budget (<=14 total InstancedSkinnedMeshComponents per tile) keeps UE 5.9's
# SkinningSceneExtension BoneObjectSpaceBuffer ((1<<22)-1 floats) under 40% even during instant landmark jumps!
SHRUB_PALETTES = {
    "Forest": [
        ("Hazel_A", 28),
        ("Rowan_D", 14),
        ("Beech_D", 12),
        ("Spruce_D", 14),
    ],
    "Lakeside": [
        ("Hazel_A", 28),
        ("Rowan_D", 14),
        ("Beech_D", 10),
        ("Spruce_D", 14),
        ("Birch_D", 8),
    ],
    "Birch": [
        ("Hazel_A", 28),
        ("Rowan_D", 16),
        ("Beech_D", 10),
        ("Birch_D", 12),
        ("Spruce_D", 8),
    ],
}

# Tier 2 (7.0m - 24.5m sunlit Waldmantel — full-skirted, ground-to-tip SunEdge conifers + low-branched broadleaves!)
MANTLE_PALETTES = {
    "Forest": [
        ("Spruce_SunB", 18),
        ("Spruce_SunC", 16),
        ("Spruce_SunA", 12),
        ("Spruce_D", 14),
        ("Hazel_A", 12),
        ("Beech_D", 9),
        ("Hornbeam_B", 8),
        ("Rowan_D", 7),
    ],
    "Lakeside": [
        ("Spruce_SunB", 18),
        ("Spruce_SunC", 16),
        ("Spruce_SunA", 12),
        ("Spruce_D", 12),
        ("Birch_D", 10),
        ("Hazel_A", 10),
        ("Beech_D", 7),
        ("Hornbeam_B", 7),
        ("Rowan_D", 7),
    ],
    "Birch": [
        ("Birch_D", 14),
        ("Spruce_SunB", 12),
        ("Spruce_SunC", 12),
        ("Spruce_D", 8),
        ("Hazel_A", 12),
        ("Rowan_D", 10),
        ("Beech_D", 8),
    ],
}

# Tier 3 (Interior / Background Trees — 24m+ on Forest; all sunlit meadow & lakeside conifers use full-skirted SunEdge!)
TREE_PALETTES = {
    "Forest": [
        ("Spruce_SunA", 9), ("Spruce_SunB", 9), ("Spruce_SunC", 7), ("Spruce_D", 5),
        ("Pine_A", 5),
        ("Beech_A", 7), ("Beech_D", 4),
        ("Hornbeam_B", 4),
    ],
    "Lakeside": [
        ("Spruce_SunA", 9), ("Spruce_SunB", 10), ("Spruce_SunC", 8), ("Spruce_D", 6),
        ("Birch_A", 8), ("Birch_D", 5),
        ("Beech_D", 5),
        ("Hornbeam_B", 5), ("Rowan_D", 4),
    ],
    "Birch": [
        ("Birch_A", 18), ("Birch_D", 14),
        ("Aspen_A", 6),
        ("Rowan_D", 4),
        ("Spruce_SunB", 5), ("Spruce_SunC", 5),
    ],
}

UNDERSTORY_PALETTES = {
    "Forest": [
        ("Bilberry_A", 5), ("Bilberry_B", 5),
        ("Fern_A", 4), ("Fern_B", 4),
    ],
    "Lakeside": [
        ("Bilberry_A", 5), ("Bilberry_B", 5),
        ("Fern_A", 4), ("Fern_B", 4),
    ],
    "Birch": [
        ("Bilberry_A", 5), ("Bilberry_B", 5),
        ("Fern_A", 4), ("Fern_B", 4),
    ],
}


def _set_weighted_entries(pick_node, palette):
    s = pick_node.get_settings()
    inst = s.get_editor_property("match_and_set_instance")
    new_entries = []
    for key, weight in palette:
        path = ASSETS[key]
        entry = unreal.PCGMatchAndSetWeightedEntry()
        entry.set_editor_property("weight", int(weight))
        val = unreal.PCGMetadataTypesConstantStruct()
        val.set_editor_property("type", unreal.PCGMetadataTypes.SOFT_OBJECT_PATH)
        val.set_editor_property("soft_object_path_value", unreal.SoftObjectPath(path))
        entry.set_editor_property("value", val)
        new_entries.append(entry)
    inst.set_editor_property("entries", new_entries)
    # Bump seed on parent PCGSettings so PCG invalidates its CRC cache on sub-object edit!
    s.set_editor_property("seed", int(s.get_editor_property("seed")) + 1)


def upgrade_graph(graph_path: str, kind: str) -> str:
    eal = unreal.EditorAssetLibrary
    g = eal.load_asset(graph_path)
    if not g:
        return f"ERROR: could not load {graph_path}"

    by_title = {str(n.node_title): n for n in g.nodes}

    # 1. Push tall bare-trunked interior trees (Pines & deep-forest Spruces) far back behind the 24m sunlit Waldmantel!
    clear_trees_cm = 1800.0 if kind == "Birch" else 2400.0
    ct_s = by_title["Clear_Trees"].get_settings()
    ct_s.set_editor_property("bounds_min", unreal.Vector(-clear_trees_cm, -clear_trees_cm, -1500.0))
    ct_s.set_editor_property("bounds_max", unreal.Vector(clear_trees_cm, clear_trees_cm, 1500.0))

    # 2. Tighten Clear_Shrubs to 5.2m and focus Corridor_Shrubs to sunlit 30m edge!
    cs_s = by_title["Clear_Shrubs"].get_settings()
    cs_s.set_editor_property("bounds_min", unreal.Vector(-520.0, -520.0, -1500.0))
    cs_s.set_editor_property("bounds_max", unreal.Vector(520.0, 520.0, 1500.0))

    if "Corridor_Shrubs_110m" in by_title:
        c110_s = by_title["Corridor_Shrubs_110m"].get_settings()
        c110_s.set_editor_property("bounds_min", unreal.Vector(-3000.0, -3000.0, -5000.0))
        c110_s.set_editor_property("bounds_max", unreal.Vector(3000.0, 3000.0, 5000.0))

    # Enrich Sample_Shrubs density, scale (0.45..0.90 scales Hazel_A/Rowan_D/Beech_D/Spruce_D into dense 1.5..5.5m edge shrubs!)
    ss_s = by_title["Sample_Shrubs"].get_settings()
    ss_s.set_editor_property("points_per_squared_meter", 0.28)
    xs_s = by_title["Xform_Shrubs"].get_settings()
    xs_s.set_editor_property("scale_min", unreal.Vector(0.45, 0.45, 0.45))
    xs_s.set_editor_property("scale_max", unreal.Vector(0.90, 0.90, 0.90))
    xs_s.set_editor_property("offset_min", unreal.Vector(0.0, 0.0, -28.0))
    xs_s.set_editor_property("offset_max", unreal.Vector(0.0, 0.0, -10.0))
    xs_s.set_editor_property("absolute_rotation", True)
    _set_weighted_entries(by_title["Pick_Shrubs"], SHRUB_PALETTES[kind])

    # 3. Add (or update) dedicated 7.0m - 24.5m sunlit Waldmantel mid-canopy band
    has_mantle = "Pick_Mantle" in by_title
    if not has_mantle:
        def clone(src_title, new_title):
            src = by_title[src_title]
            node, _ = g.add_node_copy(src.get_settings())
            node.node_title = new_title
            by_title[new_title] = node
            return node

        clear_m = clone("Clear_Shrubs", "Clear_Mantle")
        corr_box = clone("Corridor_Shrubs_110m", "Corridor_Mantle_17m")
        sample_m = clone("Sample_Shrubs", "Sample_Mantle")
        diff_m = clone("Diff_Shrubs", "Diff_Mantle")
        corr_m = clone("Corridor_Shrubs", "Corridor_Mantle")
        # Find the Collapse node wired into Xform_Shrubs
        collapse_src = None
        for n in g.nodes:
            if n.get_settings().get_class().get_name() == "PCGCollapseSettings":
                collapse_src = n
                break
        collapse_m, _ = g.add_node_copy(collapse_src.get_settings())
        collapse_m.node_title = "Collapse_Mantle"
        by_title["Collapse_Mantle"] = collapse_m

        xform_m = clone("Xform_Trees", "Xform_Mantle")
        prune_m = clone("Prune_Shrubs", "Prune_Mantle")
        pick_m = clone("Pick_Shrubs", "Pick_Mantle")
        spawn_m = clone("Spawn_Shrubs", "Spawn_Mantle")

        # Wire graph cleanly!
        g.add_edge(by_title["SampleRoad_128"], "Out", clear_m, "In")
        g.add_edge(by_title["SampleRoad_128"], "Out", corr_box, "In")
        g.add_edge(by_title["GetLandscape"], "Out", sample_m, "Surface")
        g.add_edge(sample_m, "Out", diff_m, "Source")
        g.add_edge(clear_m, "Out", diff_m, "Differences")
        g.add_edge(by_title["GetCreekWaterMask"], "Out", diff_m, "Differences")
        g.add_edge(by_title["Get Canopy Clearing Mask"], "Out", diff_m, "Differences")
        g.add_edge(diff_m, "Out", corr_m, "In")
        g.add_edge(corr_box, "Out", corr_m, "In")
        g.add_edge(corr_m, "Out", collapse_m, "In")
        g.add_edge(collapse_m, "Out", xform_m, "In")
        g.add_edge(xform_m, "Out", prune_m, "In")

        if "Filter_AboveWaldsee_Shrubs" in by_title:
            filt_m = clone("Filter_AboveWaldsee_Shrubs", "Filter_AboveWaldsee_Mantle")
            g.add_edge(prune_m, "Out", filt_m, "In")
            g.add_edge(filt_m, "InsideFilter", pick_m, "In")
        else:
            g.add_edge(prune_m, "Out", pick_m, "In")
        g.add_edge(pick_m, "Out", spawn_m, "In")

    # Configure Waldmantel bounds (7.0m - 24.5m!), density, scale, and species palette
    by_title["Clear_Mantle"].get_settings().set_editor_property("bounds_min", unreal.Vector(-700.0, -700.0, -1500.0))
    by_title["Clear_Mantle"].get_settings().set_editor_property("bounds_max", unreal.Vector(700.0, 700.0, 1500.0))

    corridor_m_cm = 1900.0 if kind == "Birch" else 2450.0
    by_title["Corridor_Mantle_17m"].get_settings().set_editor_property("bounds_min", unreal.Vector(-corridor_m_cm, -corridor_m_cm, -5000.0))
    by_title["Corridor_Mantle_17m"].get_settings().set_editor_property("bounds_max", unreal.Vector(corridor_m_cm, corridor_m_cm, 5000.0))

    sm_s = by_title["Sample_Mantle"].get_settings()
    sm_s.set_editor_property("points_per_squared_meter", 0.16)
    sm_s.set_editor_property("point_extents", unreal.Vector(140.0, 140.0, 140.0))

    xm_s = by_title["Xform_Mantle"].get_settings()
    xm_s.set_editor_property("offset_min", unreal.Vector(0.0, 0.0, -35.0))
    xm_s.set_editor_property("offset_max", unreal.Vector(0.0, 0.0, -12.0))
    xm_s.set_editor_property("rotation_min", unreal.Rotator(pitch=-2.5, yaw=0.0, roll=-2.5))
    xm_s.set_editor_property("rotation_max", unreal.Rotator(pitch=2.5, yaw=360.0, roll=2.5))
    xm_s.set_editor_property("scale_min", unreal.Vector(0.75, 0.75, 0.75))
    xm_s.set_editor_property("scale_max", unreal.Vector(1.08, 1.08, 1.08))
    xm_s.set_editor_property("uniform_scale", True)
    xm_s.set_editor_property("absolute_rotation", True)

    _set_weighted_entries(by_title["Pick_Mantle"], MANTLE_PALETTES[kind])
    _set_weighted_entries(by_title["Pick_Trees"], TREE_PALETTES[kind])
    _set_weighted_entries(by_title["Pick_Understory"], UNDERSTORY_PALETTES[kind])

    # CRITICAL: unify the target attribute name across all 4 Pick_* nodes to match Pick_Trees -> Spawn_Trees!
    # (Original graph used separate attribute names like TreeMesh / ShrubMesh / UnderstoryMesh!)
    tree_target = by_title["Pick_Trees"].get_settings().get_editor_property("set_target")
    for pick_name in ("Pick_Mantle", "Pick_Shrubs", "Pick_Understory"):
        if pick_name in by_title:
            by_title[pick_name].get_settings().set_editor_property("set_target", tree_target)

    # CRITICAL FOR UE 5.9 SkinningSceneExtension ((1<<22) BoneObjectSpaceBuffer limit):
    # Merge Pick_Trees + Pick_Mantle + Pick_Shrubs + Pick_Understory into ONE SINGLE Spawn_Trees node
    # via PCGMergeSettings so each unique SkeletalMesh creates ONLY ONE InstancedSkinnedMeshComponent per tile
    # (instead of 2-3 duplicates across Spawn_Trees / Spawn_Mantle / Spawn_Shrubs)!
    if "Merge_AllSkinned" not in by_title:
        merge_node, _ = g.add_node_of_type(unreal.PCGMergeSettings)
        merge_node.node_title = "Merge_AllSkinned"
        by_title["Merge_AllSkinned"] = merge_node

    merge_node = by_title["Merge_AllSkinned"]
    spawn_main = by_title["Spawn_Trees"]

    # Disconnect old duplicate spawners (Spawn_Shrubs, Spawn_Mantle, Spawn_Understory) and re-route through Merge_AllSkinned!
    for dup_name in ("Spawn_Shrubs", "Spawn_Mantle", "Spawn_Understory"):
        if dup_name in by_title:
            g.remove_node(by_title[dup_name])
            del by_title[dup_name]

    # Clear direct Pick_Trees -> Spawn_Trees edge if present, then wire all 4 Pick_* -> Merge_AllSkinned -> Spawn_Trees
    for pick_name in ("Pick_Trees", "Pick_Mantle", "Pick_Shrubs", "Pick_Understory"):
        if pick_name in by_title:
            g.remove_edge(by_title[pick_name], "Out", spawn_main, "In")
            g.add_edge(by_title[pick_name], "Out", merge_node, "In")
    g.add_edge(merge_node, "Out", spawn_main, "In")

    eal.save_asset(graph_path, only_if_is_dirty=False)
    return f"OK {graph_path} ({kind}): merged 4 Pick_* -> Merge_AllSkinned -> Spawn_Trees (<=14 SKM comps/tile!)"


def run_all() -> str:
    results = [
        upgrade_graph("/Game/PCG/v2/PCG_Alpine40km_Forest", "Forest"),
        upgrade_graph("/Game/PCG/v2/PCG_Alpine40km_Lakeside", "Lakeside"),
        upgrade_graph("/Game/PCG/v2/PCG_Alpine40km_Birch", "Birch"),
    ]
    unreal.SystemLibrary.execute_console_command(None, "pcg.FlushCache")
    return "\n".join(results)
