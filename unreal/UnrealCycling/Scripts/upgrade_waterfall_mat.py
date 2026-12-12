import unreal

WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"


def main():
    if unreal.EditorAssetLibrary.does_asset_exist(WATERFALL_MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(WATERFALL_MAT_PATH)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_AlpineWaterfall", "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    # Smooth edge feathering using sin(U * 0.5) * sin(V * 0.5) -> zero hard box edges
    tc_raw = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1450, 360)
    mask_u = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1250, 300)
    mask_u.set_editor_property("r", True)
    mask_u.set_editor_property("g", False)
    mel.connect_material_expressions(tc_raw, "", mask_u, "")

    mask_v = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1250, 420)
    mask_v.set_editor_property("r", False)
    mask_v.set_editor_property("g", True)
    mel.connect_material_expressions(tc_raw, "", mask_v, "")

    half_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -1250, 520)
    half_c.set_editor_property("r", 0.5)

    u_half = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1060, 300)
    mel.connect_material_expressions(mask_u, "", u_half, "A")
    mel.connect_material_expressions(half_c, "", u_half, "B")
    sin_u = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -880, 300)
    mel.connect_material_expressions(u_half, "", sin_u, "")

    v_half = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1060, 420)
    mel.connect_material_expressions(mask_v, "", v_half, "A")
    mel.connect_material_expressions(half_c, "", v_half, "B")
    sin_v = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -880, 420)
    mel.connect_material_expressions(v_half, "", sin_v, "")

    edge_mask = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -700, 360)
    mel.connect_material_expressions(sin_u, "", edge_mask, "A")
    mel.connect_material_expressions(sin_v, "", edge_mask, "B")

    # Layer 1: Fine fast vertical white-water filaments (u_tiling=16, v_tiling=1.8)
    tc_fast = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1450, -180)
    tc_fast.set_editor_property("u_tiling", 16.0)
    tc_fast.set_editor_property("v_tiling", 1.8)
    pan_fast = mel.create_material_expression(mat, unreal.MaterialExpressionPanner, -1220, -180)
    pan_fast.set_editor_property("speed_x", 0.0)
    pan_fast.set_editor_property("speed_y", -2.6)
    mel.connect_material_expressions(tc_fast, "", pan_fast, "Coordinate")

    z0 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -1220, -40)
    z0.set_editor_property("r", 0.0)
    app1 = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -1020, -160)
    mel.connect_material_expressions(pan_fast, "", app1, "A")
    mel.connect_material_expressions(z0, "", app1, "B")

    noise1 = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -820, -160)
    noise1.set_editor_property("scale", 2.8)
    noise1.set_editor_property("levels", 4)
    noise1.set_editor_property("output_min", 0.0)
    noise1.set_editor_property("output_max", 1.0)
    noise1.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
    mel.connect_material_expressions(app1, "", noise1, "Position")

    # Layer 2: Broader slower tumbling cascade ribbons (u_tiling=6, v_tiling=0.9)
    tc_slow = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1450, 60)
    tc_slow.set_editor_property("u_tiling", 6.0)
    tc_slow.set_editor_property("v_tiling", 0.9)
    pan_slow = mel.create_material_expression(mat, unreal.MaterialExpressionPanner, -1220, 60)
    pan_slow.set_editor_property("speed_x", 0.0)
    pan_slow.set_editor_property("speed_y", -1.4)
    mel.connect_material_expressions(tc_slow, "", pan_slow, "Coordinate")

    app2 = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -1020, 60)
    mel.connect_material_expressions(pan_slow, "", app2, "A")
    mel.connect_material_expressions(z0, "", app2, "B")

    noise2 = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -820, 60)
    noise2.set_editor_property("scale", 2.2)
    noise2.set_editor_property("levels", 3)
    noise2.set_editor_property("output_min", 0.0)
    noise2.set_editor_property("output_max", 1.0)
    noise2.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
    mel.connect_material_expressions(app2, "", noise2, "Position")

    # Blend dual streak frequencies for crisp cascading white-water filaments
    blend_alpha = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -820, 190)
    blend_alpha.set_editor_property("r", 0.45)
    streak = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -620, -40)
    mel.connect_material_expressions(noise1, "", streak, "A")
    mel.connect_material_expressions(noise2, "", streak, "B")
    mel.connect_material_expressions(blend_alpha, "", streak, "Alpha")

    # Contrast power so bright foam ribbons pop crisply against translucent water
    pow_exp = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -620, 90)
    pow_exp.set_editor_property("r", 1.35)
    foam_mask = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -450, -40)
    mel.connect_material_expressions(streak, "", foam_mask, "Base")
    mel.connect_material_expressions(pow_exp, "", foam_mask, "Exp")

    # Rich alpine cascade palette: deep glacial teal -> sunlit frothy white-water foam
    col_water = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -280)
    col_water.set_editor_property("constant", unreal.LinearColor(0.09, 0.22, 0.28, 1.0))
    col_foam = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -150)
    col_foam.set_editor_property("constant", unreal.LinearColor(0.88, 0.94, 0.98, 1.0))

    lerp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -240, -180)
    mel.connect_material_expressions(col_water, "", lerp_col, "A")
    mel.connect_material_expressions(col_foam, "", lerp_col, "B")
    mel.connect_material_expressions(foam_mask, "", lerp_col, "Alpha")

    # Subtle emissive sunlit foam highlight (0.14) so water reads crisply in cliff shadow
    em_str = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, -20)
    em_str.set_editor_property("r", 0.14)
    em_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -100, -60)
    mel.connect_material_expressions(lerp_col, "", em_mul, "A")
    mel.connect_material_expressions(em_str, "", em_mul, "B")

    # Feathered translucent streaky opacity: edge_mask * Lerp(0.24, 0.94, foam_mask)
    op_a = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -460, 160)
    op_a.set_editor_property("r", 0.24)
    op_b = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -460, 230)
    op_b.set_editor_property("r", 0.94)
    lerp_op = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, 180)
    mel.connect_material_expressions(op_a, "", lerp_op, "A")
    mel.connect_material_expressions(op_b, "", lerp_op, "B")
    mel.connect_material_expressions(foam_mask, "", lerp_op, "Alpha")

    final_op = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -100, 260)
    mel.connect_material_expressions(lerp_op, "", final_op, "A")
    mel.connect_material_expressions(edge_mask, "", final_op, "B")

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 60)
    rough.set_editor_property("r", 0.06)
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 120)
    spec.set_editor_property("r", 0.90)

    mel.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(em_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(final_op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log("[WaterfallMat] Upgraded M_AlpineWaterfall to dual-frequency streaky alpine white-water cascade!")


if __name__ == "__main__":
    main()
