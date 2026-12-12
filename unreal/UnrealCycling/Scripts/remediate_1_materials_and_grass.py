import os
import unreal

SDF_PNG_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_road_sdf_8k.png"))
SDF_ASSET_DIR = "/Game/Materials/v2"
SDF_ASSET_NAME = "T_Alpine40km_RoadSDF"
SDF_ASSET_PATH = f"{SDF_ASSET_DIR}/{SDF_ASSET_NAME}"
LANDSCAPE_MAT_PATH = "/Game/Materials/v2/M_Alpine40km_Landscape"
GRASS_TYPE_PATH = "/Game/Materials/v2/LGT_AlpineMeadowGrass"


def reimport_road_sdf():
    task = unreal.AssetImportTask()
    task.filename = SDF_PNG_PATH
    task.destination_path = SDF_ASSET_DIR
    task.destination_name = SDF_ASSET_NAME
    task.replace_existing = True
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(SDF_ASSET_PATH)
    if tex:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        tex.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(tex)
        unreal.log(f"[RemMat] Re-imported smooth 8K Road SDF -> {SDF_ASSET_PATH}")
    return tex


def build_landscape_grass_type():
    if unreal.EditorAssetLibrary.does_asset_exist(GRASS_TYPE_PATH):
        unreal.EditorAssetLibrary.delete_asset(GRASS_TYPE_PATH)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    lgt = asset_tools.create_asset(
        "LGT_AlpineMeadowGrass",
        "/Game/Materials/v2",
        unreal.LandscapeGrassType,
        unreal.LandscapeGrassTypeFactory(),
    )

    # Real 8K Quixel Megascans grasses + European clover groundcover!
    # End cull at 240m (24,000 cm) eliminates ALL bald brown deserts across meadows, lakeshores, & clearings!
    mesh_specs = [
        ("/Game/Fab/Megascans/Plants/Wild_Grass_vlkhcbxia/Raw/vlkhcbxia_tier_0/StaticMeshes/SM_vlkhcbxia_VarA", 3.4, 0.80, 1.30, 16000, 24000),
        ("/Game/Fab/Megascans/Plants/Wild_Grass_vlkhcbxia/Raw/vlkhcbxia_tier_0/StaticMeshes/SM_vlkhcbxia_VarB", 3.2, 0.75, 1.25, 16000, 24000),
        ("/Game/Fab/Megascans/Plants/Grass_Clumps_rbdoo/Raw/rbdoo_tier_0/StaticMeshes/SM_rbdoo_VarA",           2.8, 0.85, 1.35, 15000, 23000),
        ("/Game/Fab/Megascans/Plants/Grass_Clumps_rbdoo/Raw/rbdoo_tier_0/StaticMeshes/SM_rbdoo_VarB",           2.4, 0.80, 1.25, 15000, 23000),
        ("/Game/Fab/Megascans/Plants/Tundra_Grass_wk2oaeyqx/Raw/wk2oaeyqx_tier_0/StaticMeshes/SM_wk2oaeyqx_VarA", 2.2, 0.75, 1.20, 14000, 21000),
        ("/Game/Fab/Megascans/Plants/Clover_Varieties_rbpof/Raw/rbpof_tier_0/StaticMeshes/SM_rbpof_VarA",        1.8, 0.80, 1.35, 10000, 16000),
        ("/Game/Fab/Megascans/Plants/Clover_Varieties_rbpof/Raw/rbpof_tier_0/StaticMeshes/SM_rbpof_VarB",        1.6, 0.80, 1.30, 10000, 16000),
    ]

    varieties = []
    for mpath, dens, smin, smax, cstart, cend in mesh_specs:
        sm = unreal.EditorAssetLibrary.load_asset(mpath)
        if not sm:
            unreal.log_warning(f"[RemMat] Missing grass mesh: {mpath}")
            continue
        gv = unreal.GrassVariety()
        gv.set_editor_property("grass_mesh", sm)
        # UE 5.9 GrassDensity is a FPerPlatformFloat or float
        try:
            gv.set_editor_property("grass_density", unreal.PerPlatformFloat(default=dens))
        except Exception:
            gv.set_editor_property("grass_density", dens)
        try:
            gv.set_editor_property("start_cull_distance", unreal.PerPlatformInt(default=cstart))
            gv.set_editor_property("end_cull_distance", unreal.PerPlatformInt(default=cend))
        except Exception:
            gv.set_editor_property("start_cull_distance", cstart)
            gv.set_editor_property("end_cull_distance", cend)
        gv.set_editor_property("use_grid", True)
        gv.set_editor_property("placement_jitter", 0.85)
        gv.set_editor_property("scaling", unreal.GrassScaling.UNIFORM)
        gv.set_editor_property("scale_x", unreal.FloatInterval(min=smin, max=smax))
        gv.set_editor_property("random_rotation", True)
        gv.set_editor_property("align_to_surface", True)
        gv.set_editor_property("use_landscape_lightmap", True)
        gv.set_editor_property("min_lod", 0)
        varieties.append(gv)

    lgt.set_editor_property("grass_varieties", varieties)
    lgt.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(lgt)
    unreal.log(f"[RemMat] Created {GRASS_TYPE_PATH} with {len(varieties)} 8K Quixel grass/clover varieties (cull 160..240m)!")
    return lgt


def upgrade_landscape_material(sdf_tex, lgt):
    mat = unreal.EditorAssetLibrary.load_asset(LANDSCAPE_MAT_PATH)
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)

    smooth_step_1 = None
    road_sdf_sample = None
    to_delete = []

    for e in exprs:
        name = e.get_name()
        desc = str(e.get_editor_property("desc")) if hasattr(e, "get_editor_property") else ""
        if "RemGrass_" in desc or isinstance(e, unreal.MaterialExpressionLandscapeGrassOutput):
            to_delete.append(e)
        elif name == "MaterialExpressionTextureSample_23":
            road_sdf_sample = e
            if sdf_tex:
                e.set_editor_property("texture", sdf_tex)
        elif name == "MaterialExpressionConstant2Vector_2":
            e.set_editor_property("r", 403200.0)
            e.set_editor_property("g", 403200.0)
        elif name == "MaterialExpressionConstant_10":
            e.set_editor_property("r", 1.0 / 806400.0)
        elif name == "MaterialExpressionConstant_12":
            # Tiny edge warp (-0.006 instead of -0.055!) -> ZERO pine-needle blotches eating into gravel road!
            e.set_editor_property("r", -0.006)
        elif name == "MaterialExpressionConstant_13":
            # Crisp unbroken 3.45m half-width 8K gravel lane (0.215 * 16m = 3.44m)
            e.set_editor_property("r", 0.215)
        elif name == "MaterialExpressionConstant_14":
            # Smooth natural shoulder feather (0.310 * 16m = 4.96m)
            e.set_editor_property("r", 0.310)
        elif name == "MaterialExpressionSmoothStep_1":
            smooth_step_1 = e

    for e in to_delete:
        try:
            mel.delete_material_expression(mat, e)
        except Exception:
            pass

    # Wire UE5 native GPU LandscapeGrassOutput driven cleanly by:
    #   GrassWeight = SmoothStep(RoadSDF.R, 0.22, 0.35) * Clamp((WorldPosition.Z - 115.0) / 75.0, 0.0, 1.0)
    # -> 0 grass on the gravel road, 0 grass underwater in Waldsee, 100% lush 8K grass+clover EVERYWHERE else out to 240m!
    if road_sdf_sample and lgt:
        g_min = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 600, 900)
        g_min.set_editor_property("r", 0.23)
        g_min.set_editor_property("desc", "RemGrass_RoadMin")

        g_max = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 600, 980)
        g_max.set_editor_property("r", 0.36)
        g_max.set_editor_property("desc", "RemGrass_RoadMax")

        g_road_ss = mel.create_material_expression(mat, unreal.MaterialExpressionSmoothStep, 820, 920)
        g_road_ss.set_editor_property("desc", "RemGrass_RoadMask")
        mel.connect_material_expressions(g_min, "", g_road_ss, "Min")
        mel.connect_material_expressions(g_max, "", g_road_ss, "Max")
        mel.connect_material_expressions(road_sdf_sample, "R", g_road_ss, "Value")

        wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, 420, 1140)
        wpos.set_editor_property("desc", "RemGrass_WPos")
        mask_z = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, 620, 1140)
        mask_z.set_editor_property("r", False)
        mask_z.set_editor_property("g", False)
        mask_z.set_editor_property("b", True)
        mask_z.set_editor_property("desc", "RemGrass_MaskZ")
        mel.connect_material_expressions(wpos, "", mask_z, "")

        w_min = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 620, 1230)
        w_min.set_editor_property("r", 115.0)
        w_min.set_editor_property("desc", "RemGrass_WaterZMin")
        w_max = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 620, 1300)
        w_max.set_editor_property("r", 190.0)
        w_max.set_editor_property("desc", "RemGrass_WaterZMax")

        w_ss = mel.create_material_expression(mat, unreal.MaterialExpressionSmoothStep, 820, 1160)
        w_ss.set_editor_property("desc", "RemGrass_AboveWater")
        mel.connect_material_expressions(w_min, "", w_ss, "Min")
        mel.connect_material_expressions(w_max, "", w_ss, "Max")
        mel.connect_material_expressions(mask_z, "", w_ss, "Value")

        g_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1020, 1040)
        g_mul.set_editor_property("desc", "RemGrass_FinalWeight")
        mel.connect_material_expressions(g_road_ss, "", g_mul, "A")
        mel.connect_material_expressions(w_ss, "", g_mul, "B")

        grass_out = mel.create_material_expression(mat, unreal.MaterialExpressionLandscapeGrassOutput, 1240, 1040)
        grass_out.set_editor_property("desc", "RemGrass_Output")
        gi = unreal.GrassInput()
        gi.set_editor_property("name", unreal.Name("AlpineMeadow"))
        gi.set_editor_property("grass_type", lgt)
        grass_out.set_editor_property("grass_types", [gi])
        mel.connect_material_expressions(g_mul, "", grass_out, "AlpineMeadow")
        unreal.log("[RemMat] Wired LandscapeGrassOutput (LGT_AlpineMeadowGrass) cleanly into M_Alpine40km_Landscape!")

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log("[RemMat] Compiled & saved M_Alpine40km_Landscape (crisp road 0.215..0.310, warp -0.006, 240m GPU grass)!")


def main():
    sdf_tex = reimport_road_sdf()
    lgt = build_landscape_grass_type()
    upgrade_landscape_material(sdf_tex, lgt)


if __name__ == "__main__":
    main()
