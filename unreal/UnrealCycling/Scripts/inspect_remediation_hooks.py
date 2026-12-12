import unreal

def main():
    # 1. Check UE 5.9 Water plugin classes!
    water_classes = [n for n in dir(unreal) if "WaterBody" in n or "WaterZone" in n or "LandscapeGrass" in n]
    unreal.log(f"[RemInspect] UE5 Water/Grass classes: {water_classes}")

    # 2. Check Landscape material nodes & RoadSDF/noise expressions
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/M_Alpine40km_Landscape")
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)
    unreal.log(f"[RemInspect] M_Alpine40km_Landscape has {len(exprs)} expressions:")
    for e in exprs:
        cls = e.get_class().get_name()
        extra = ""
        if "Constant" in cls and hasattr(e, "get_editor_property"):
            for p in ("r", "g", "constant"):
                try:
                    extra += f" {p}={e.get_editor_property(p)}"
                except Exception:
                    pass
        elif "TextureSample" in cls:
            try:
                t = e.get_editor_property("texture")
                extra = f" tex={t.get_name() if t else None}"
            except Exception:
                pass
        elif "MaterialFunctionCall" in cls:
            try:
                mf = e.get_editor_property("material_function")
                extra = f" fn={mf.get_name() if mf else None}"
            except Exception:
                pass
        if any(k in cls for k in ("Constant", "TextureSample", "MaterialFunctionCall", "LandscapeGrass", "Noise", "SmoothStep", "LinearInterpolate")):
            unreal.log(f"[RemInspect]   {e.get_name()} ({cls}){extra}")

    # 3. Inspect PCG_Alpine40km_Forest nodes & road exclusion bounds
    g = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Forest")
    unreal.log(f"[RemInspect] PCG_Alpine40km_Forest ({len(g.nodes)} nodes):")
    for n in g.nodes:
        t = str(n.node_title)
        s = n.get_settings()
        sc = s.get_class().get_name() if s else "None"
        extra = ""
        if s:
            for p in ("bounds_min", "bounds_max", "interior_sample_spacing", "points_per_squared_meter", "spline_sampling_dimension"):
                try:
                    extra += f" {p}={s.get_editor_property(p)}"
                except Exception:
                    pass
        unreal.log(f"[RemInspect]   node '{t}' ({sc}){extra}")

    # 4. Measure exact bounding boxes (in cm) of all key Quixel/Fab StaticMeshes!
    meshes = [
        "/Game/Fab/Megascans/3D/Japanese_Arched_Wooden_Bridge_veqhdjt/Raw/veqhdjt_tier_0/StaticMeshes/veqhdjt_tier_0",
        "/Game/Fab/Megascans/3D/Japanese_Stone_Bridge_ve1hfee/Raw/ve1hfee_tier_0/StaticMeshes/ve1hfee_tier_0",
        "/Game/Fab/Megascans/3D/Military_Trenches_Equipment_Duckboard_Wood_M_01_ydxqcasga/Raw/SM_ydxqcasga_tier_0/StaticMeshes/SM_ydxqcasga_tier_0",
        "/Game/Fab/Megascans/3D/Military_Trenches_Bridge_Wood_ydzjbgv/Raw/SM_ydzjbgv_tier_0/StaticMeshes/SM_ydzjbgv_tier_0",
        "/Game/Fab/Megascans/3D/Old_Wooden_Beam_wggnehx/Raw/wggnehx_tier_0/StaticMeshes/wggnehx_tier_0",
        "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0",
        "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0",
        "/Game/Fab/Megascans/3D/Wooden_Boat_vemgdcmbw/Raw/vemgdcmbw_tier_0/StaticMeshes/vemgdcmbw_tier_0",
        "/Game/Fab/Megascans/3D/Wooden_Crate_udribbjqx/Raw/udribbjqx_tier_0/StaticMeshes/udribbjqx_tier_0",
        "/Game/Fab/Megascans/3D/Modular_Wooden_Fence_xfrobaziy/Raw/xfrobaziy_tier_0/StaticMeshes/xfrobaziy_LOD0_TIER0_000",
        "/Game/Fab/Megascans/3D/Beach_Sand_With_Pebbles_weosabwga/Raw/weosabwga_tier_0/StaticMeshes/weosabwga_tier_0",
        "/Game/Fab/Megascans/3D/Nordic_Forest_Cliff_Large_xibsff1/Raw/xibsff1_tier_0/StaticMeshes/xibsff1_tier_0",
        "/Game/Fab/Megascans/3D/Mossy_Rock_Formation_wjwqfcy/Raw/wjwqfcy_tier_0/StaticMeshes/wjwqfcy_tier_0",
        "/Game/Fab/Megascans/3D/Granite_Cliff_rivav/Raw/rivav_tier_0/StaticMeshes/rivav_tier_0",
        "/Game/WaterMaterials/Meshes/SM_Waterfall_Arc",
        "/Game/WaterMaterials/Meshes/SM_Waterfall_Base",
        "/Game/Fab/Wooden_House/wooden_house_house_in_the_woods_project/StaticMeshes/wooden_house_house_in_the_woods_project",
    ]
    for mp in meshes:
        sm = unreal.EditorAssetLibrary.load_asset(mp)
        if sm:
            bb = sm.get_bounding_box()
            sz = bb.max - bb.min
            unreal.log(f"[RemInspect] MESH {sm.get_name()}: min=({bb.min.x:.1f},{bb.min.y:.1f},{bb.min.z:.1f}) max=({bb.max.x:.1f},{bb.max.y:.1f},{bb.max.z:.1f}) size=({sz.x:.1f},{sz.y:.1f},{sz.z:.1f})")
        else:
            unreal.log_warning(f"[RemInspect] MISSING MESH: {mp}")

    # 5. Also list main tree/plant SkeletalMesh assets inside all new Megaplant folders
    for d in (
        "Tree_Black_Alder", "Tree_Goat_Willow", "Tree_English_Oak", "Tree_European_Aspen",
        "Tree_Rowan", "Tree_Dead_Pine", "Tree_Hornbeam", "Tree_Elder", "Tree_Black_Poplar",
        "Plant_Dry_Common_Reeds", "Plant_Dandelion", "Plant_Bulrush", "Shrub_Beach_Rose",
        "Plant_Small_Balsam", "Plant_Stinging_Nettle"
    ):
        base = f"/Game/Megaplant_Library/{d}"
        if not unreal.EditorAssetLibrary.does_directory_exist(base):
            continue
        assets = unreal.EditorAssetLibrary.list_assets(base, recursive=True)
        # Main tree assets live inside <d>_01/ or similar (NOT Instances/)
        roots = []
        for a in assets:
            if "/Instances/" in a or "/Materials/" in a or "/Textures/" in a or "Skeleton" in a or "Data" in a:
                continue
            obj = unreal.EditorAssetLibrary.load_asset(a.split(".")[0])
            if obj and ("SkeletalMesh" in obj.get_class().get_name() or "StaticMesh" in obj.get_class().get_name()):
                roots.append(f"{a.split('.')[0]} ({obj.get_class().get_name()})")
        unreal.log(f"[RemInspect] MP {d}: {roots[:6]}")

if __name__ == "__main__":
    main()
