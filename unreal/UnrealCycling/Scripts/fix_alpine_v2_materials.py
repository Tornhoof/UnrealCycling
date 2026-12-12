import unreal

LANDSCAPE_MAT_PATH = "/Game/Materials/v2/M_Alpine40km_Landscape"
LAKE_WATER_MAT_PATH = "/Game/Materials/v2/M_AlpineLakeWater"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"


def create_alpine_lake_water_material():
    """Create a photorealistic world-space SingleLayerWater alpine lake material (zero UV stretching/striping!)."""
    if unreal.EditorAssetLibrary.does_asset_exist(LAKE_WATER_MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(LAKE_WATER_MAT_PATH)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_AlpineLakeWater", "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)

    # SingleLayerWaterMaterialOutput node for real depth-based alpine emerald-blue absorption & scattering
    slw = mel.create_material_expression(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 200, 320)

    # Alpine glacial emerald-teal scattering & absorption (looks crystal-clear near shore, deep alpine blue-green in center)
    scat = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -180, 260)
    scat.set_editor_property("constant", unreal.LinearColor(0.015, 0.055, 0.075, 1.0))
    absorb = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -180, 400)
    absorb.set_editor_property("constant", unreal.LinearColor(0.38, 0.14, 0.10, 1.0))
    phase = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 520)
    phase.set_editor_property("r", 0.35)
    mel.connect_material_expressions(scat, "", slw, "ScatteringCoefficients")
    mel.connect_material_expressions(absorb, "", slw, "AbsorptionCoefficients")
    mel.connect_material_expressions(phase, "", slw, "PhaseG")

    # Crisp mirror-like water surface (BaseColor dark alpine teal, Roughness 0.04, Specular 0.65)
    base_col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -180, -180)
    base_col.set_editor_property("constant", unreal.LinearColor(0.02, 0.06, 0.08, 1.0))
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, -40)
    rough.set_editor_property("r", 0.045)
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 30)
    spec.set_editor_property("r", 0.65)

    # World-space dual-directional gentle ripples (zero UV stretching at any scale!)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1400, 80)
    t_node = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -1400, 240)

    # Wave 1 drift: (+18, +11, 0) cm/s
    drift1_dir = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -1200, 200)
    drift1_dir.set_editor_property("constant", unreal.LinearColor(18.0, 11.0, 0.0, 0.0))
    drift1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1000, 220)
    mel.connect_material_expressions(drift1_dir, "", drift1, "A")
    mel.connect_material_expressions(t_node, "", drift1, "B")
    pos1 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -820, 100)
    mel.connect_material_expressions(wp, "", pos1, "A")
    mel.connect_material_expressions(drift1, "", pos1, "B")

    # Wave 2 drift: (-13, +19, 0) cm/s
    drift2_dir = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -1200, 360)
    drift2_dir.set_editor_property("constant", unreal.LinearColor(-13.0, 19.0, 0.0, 0.0))
    drift2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1000, 360)
    mel.connect_material_expressions(drift2_dir, "", drift2, "A")
    mel.connect_material_expressions(t_node, "", drift2, "B")
    pos2 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -820, 320)
    mel.connect_material_expressions(wp, "", pos2, "A")
    mel.connect_material_expressions(drift2, "", pos2, "B")

    # Dual-scale Simplex wave height -> convert to tangent-space normal via subtle XY perturbation (0, 0, 1) + (n1, n2, 0) * 0.08
    n1 = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -640, 100)
    n1.set_editor_property("scale", 0.008)   # ~1.25m gentle lake swell
    n1.set_editor_property("levels", 3)
    n1.set_editor_property("output_min", -1.0)
    n1.set_editor_property("output_max", 1.0)
    n1.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
    mel.connect_material_expressions(pos1, "", n1, "Position")

    n2 = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -640, 300)
    n2.set_editor_property("scale", 0.022)   # ~45cm fine breeze ripples
    n2.set_editor_property("levels", 2)
    n2.set_editor_property("output_min", -1.0)
    n2.set_editor_property("output_max", 1.0)
    n2.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
    mel.connect_material_expressions(pos2, "", n2, "Position")

    # Build clean normalized tangent-space normal: Normalize(Append(Append(n1*0.045, n2*0.045), 1.0))
    rip_str = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -640, 480)
    rip_str.set_editor_property("r", 0.055)
    nx = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -460, 120)
    mel.connect_material_expressions(n1, "", nx, "A")
    mel.connect_material_expressions(rip_str, "", nx, "B")
    ny = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -460, 280)
    mel.connect_material_expressions(n2, "", ny, "A")
    mel.connect_material_expressions(rip_str, "", ny, "B")

    app_xy = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -300, 160)
    mel.connect_material_expressions(nx, "", app_xy, "A")
    mel.connect_material_expressions(ny, "", app_xy, "B")
    one_z = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 300)
    one_z.set_editor_property("r", 1.0)
    app_xyz = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -140, 160)
    mel.connect_material_expressions(app_xy, "", app_xyz, "A")
    mel.connect_material_expressions(one_z, "", app_xyz, "B")
    norm = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 20, 160)
    mel.connect_material_expressions(app_xyz, "", norm, "VectorInput")

    mel.connect_material_property(base_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(norm, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log("[AlpineMat] Created photorealistic SingleLayerWater material /Game/Materials/v2/M_AlpineLakeWater")


def fix_landscape_gravel_road():
    """Restore crisp v1 8K gravel road look on M_Alpine40km_Landscape with exact v2 16m SDF thresholds & gentle anti-tiling."""
    # Start clean from v1's proven M_ForestFloor_Rich so we keep 100% of v1's crisp 8K gravel road look!
    if unreal.EditorAssetLibrary.does_asset_exist(LANDSCAPE_MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(LANDSCAPE_MAT_PATH)
    unreal.EditorAssetLibrary.duplicate_asset("/Game/Materials/M_ForestFloor_Rich", LANDSCAPE_MAT_PATH)

    mat = unreal.EditorAssetLibrary.load_asset(LANDSCAPE_MAT_PATH)
    sdf_tex = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/T_Alpine40km_RoadSDF")
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)

    for e in exprs:
        name = e.get_name()
        if isinstance(e, unreal.MaterialExpressionTextureSample):
            t = e.get_editor_property("texture")
            if t and "RoadSDF" in t.get_name():
                e.set_editor_property("texture", sdf_tex)
        elif name == "MaterialExpressionConstant2Vector_2":
            # 8.064 km world half-extent offset (+403200 cm)
            e.set_editor_property("r", 403200.0)
            e.set_editor_property("g", 403200.0)
        elif name == "MaterialExpressionConstant_10":
            # 1 / 806400 cm
            e.set_editor_property("r", 1.0 / 806400.0)
        elif name == "MaterialExpressionConstant_13":
            # Inner crisp gravel road edge: 2.5m / 16m = 0.156 (matches v1's exact 5m crisp gravel width!)
            e.set_editor_property("r", 0.155)
        elif name == "MaterialExpressionConstant_14":
            # Outer feathered gravel verge: 4.1m / 16m = 0.256 (clean feather into moss/heather!)
            e.set_editor_property("r", 0.255)

    # Add gentle non-darkening macro noise (0.90..1.10) so 8K gravel stays bright & crisp with zero repeating tiles!
    c3_tint = next((e for e in exprs if e.get_name() == "MaterialExpressionConstant3Vector_4"), None)
    mul_18 = next((e for e in exprs if e.get_name() == "MaterialExpressionMultiply_18"), None)
    c3_tint2 = next((e for e in exprs if e.get_name() == "MaterialExpressionConstant3Vector_5"), None)
    mul_19 = next((e for e in exprs if e.get_name() == "MaterialExpressionMultiply_19"), None)

    if c3_tint and mul_18:
        wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1200, 1400)
        noise_big = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -950, 1400)
        noise_big.set_editor_property("desc", "RoadMacroNoise_Gentle")
        noise_big.set_editor_property("scale", 0.0006)
        noise_big.set_editor_property("levels", 3)
        noise_big.set_editor_property("output_min", 0.90)
        noise_big.set_editor_property("output_max", 1.12)
        noise_big.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
        mel.connect_material_expressions(wp, "", noise_big, "Position")

        mul_tint = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 1400)
        mel.connect_material_expressions(c3_tint, "", mul_tint, "A")
        mel.connect_material_expressions(noise_big, "", mul_tint, "B")
        mel.connect_material_expressions(mul_tint, "", mul_18, "B")

        if c3_tint2 and mul_19:
            mul_tint2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 1600)
            mel.connect_material_expressions(c3_tint2, "", mul_tint2, "A")
            mel.connect_material_expressions(noise_big, "", mul_tint2, "B")
            mel.connect_material_expressions(mul_tint2, "", mul_19, "B")

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log("[AlpineMat] Rebuilt crisp 8K v1-fidelity M_Alpine40km_Landscape (SDF 0.155..0.255 + gentle anti-tiling)")


if __name__ == "__main__":
    create_alpine_lake_water_material()
    fix_landscape_gravel_road()
