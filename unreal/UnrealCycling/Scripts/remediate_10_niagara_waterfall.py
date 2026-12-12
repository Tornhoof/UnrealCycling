import os
import json
import math
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
MAT_DEFAULT_SP = "/Niagara/DefaultAssets/DefaultSpriteMaterial"
T_WF_SPLASH    = "/Game/WaterMaterials/Textures/T_WaterSplash2"
T_WF_SPLASH_N  = "/Game/WaterMaterials/Textures/T_WaterSplash2_N"
T_WF_FOAM_DIR  = "/Game/WaterMaterials/Textures/T_Waterfall_Foam_Directional"
T_WF_FOAM      = "/Game/WaterMaterials/Textures/T_Waterfall_Foam"
T_WATER_NORM1  = "/Game/WaterMaterials/Textures/T_River_Waves01_Normals"
T_WATER_NORM2  = "/Game/WaterMaterials/Textures/T_Lake_Waves02_Normals"

# 100% SOLID 360-DEGREE CLOSED Quixel Megascans boulders & rock outcrops (ZERO hollow 1-sided cliff shells!)
SM_SOLID_BOULDER = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
SM_SOLID_OUTCROP = "/Game/Fab/Megascans/3D/Mossy_Rock_Formation_wjwqfcy/Raw/wjwqfcy_tier_0/StaticMeshes/wjwqfcy_tier_0"
SM_SOLID_CLUSTER = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def make_slw_alpine_pond_mat():
    """Build a 100% native UE 5.9 SingleLayerWater (MSM_SINGLE_LAYER_WATER + BLEND_OPAQUE) Alpine pond material
    accepted natively by WaterBodyLake & WaterBodyRiver WaterMeshComponent:
      - ZERO WaterInfoTexture white shore-foam artifacts!
      - Real physical SingleLayerWater depth-based absorption & scattering (crystal-clear shallow edges -> deep emerald-slate plunge basin!)
      - World-space dual-panning real water normal maps (T_River_Waves01_Normals + T_Lake_Waves02_Normals) for crisp watery ripples & sky/cliff reflections!
    """
    name = "M_MossGorge_SLW_Pond"
    full = f"/Game/Materials/v2/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    at = unreal.AssetToolsHelpers.get_asset_tools()
    mel = unreal.MaterialEditingLibrary
    mat = at.create_asset(name, "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    def must_c(src, sp, dst, dp):
        if not mel.connect_material_expressions(src, sp, dst, dp):
            raise RuntimeError(f"[NiagWf] SLW FAILED connect {src.get_name()}.{sp} -> {dst.get_name()}.{dp}")

    # 1. SingleLayerWaterMaterialOutput (real Beer-Lambert depth refraction + dark Alpine mineral tint!)
    slw = mel.create_material_expression(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 240, 340)
    scat = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -140, 260)
    scat.set_editor_property("constant", unreal.LinearColor(0.005, 0.020, 0.022, 1.0))
    absorb = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -140, 390)
    absorb.set_editor_property("constant", unreal.LinearColor(0.45, 0.17, 0.13, 1.0))
    phase = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -140, 520)
    phase.set_editor_property("r", 0.35)
    must_c(scat, "", slw, "ScatteringCoefficients")
    must_c(absorb, "", slw, "AbsorptionCoefficients")
    must_c(phase, "", slw, "PhaseG")

    # 2. Glossy watery BaseColor / Roughness / Specular
    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, 0, -240)
    bc.set_editor_property("constant", unreal.LinearColor(0.008, 0.026, 0.030, 1.0))
    rg = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 0, -110)
    rg.set_editor_property("r", 0.032)
    sp = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 0, -30)
    sp.set_editor_property("r", 0.72)
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rg, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)

    # 3. World-space dual-panning normal maps (crisp, lively, unmistakably watery ripples!)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1250, 60)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1040, 60)
    cm_xy.set_editor_property("r", True)
    cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False)
    cm_xy.set_editor_property("a", False)
    must_c(wp, "", cm_xy, "Input")

    t_node = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -1040, 220)

    # Layer 1: ~3.2m world tile panning downstream
    s1 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -900, 10)
    s1.set_editor_property("r", 0.0030)
    uv1_base = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -760, 40)
    must_c(cm_xy, "", uv1_base, "A")
    must_c(s1, "", uv1_base, "B")
    v1 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant2Vector, -900, 170)
    v1.set_editor_property("r", 0.14)
    v1.set_editor_property("g", 0.06)
    off1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -760, 180)
    must_c(v1, "", off1, "A")
    must_c(t_node, "", off1, "B")
    uv1 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -600, 80)
    must_c(uv1_base, "", uv1, "A")
    must_c(off1, "", uv1, "B")

    # Layer 2: ~1.9m fine cross-ripples panning obliquely
    s2 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -900, 320)
    s2.set_editor_property("r", 0.0052)
    uv2_base = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -760, 320)
    must_c(cm_xy, "", uv2_base, "A")
    must_c(s2, "", uv2_base, "B")
    v2 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant2Vector, -900, 430)
    v2.set_editor_property("r", -0.09)
    v2.set_editor_property("g", 0.12)
    off2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -760, 440)
    must_c(v2, "", off2, "A")
    must_c(t_node, "", off2, "B")
    uv2 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -600, 360)
    must_c(uv2_base, "", uv2, "A")
    must_c(off2, "", uv2, "B")

    n_tex1 = unreal.EditorAssetLibrary.load_asset(T_WATER_NORM1)
    n_tex2 = unreal.EditorAssetLibrary.load_asset(T_WATER_NORM2)
    ts_n1 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 60)
    ts_n1.set_editor_property("texture", n_tex1)
    try:
        ts_n1.auto_set_sample_type()
    except Exception:
        pass
    must_c(uv1, "", ts_n1, "UVs")

    ts_n2 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 320)
    ts_n2.set_editor_property("texture", n_tex2)
    try:
        ts_n2.auto_set_sample_type()
    except Exception:
        pass
    must_c(uv2, "", ts_n2, "UVs")

    # Blend the two normal maps & soften slightly toward (0,0,1) for realistic calm-but-lively pond ripples!
    c_half = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 220)
    c_half.set_editor_property("r", 0.5)
    lrp_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, 140)
    must_c(ts_n1, "", lrp_n, "A")
    must_c(ts_n2, "", lrp_n, "B")
    must_c(c_half, "", lrp_n, "Alpha")

    flat_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -80, 300)
    flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    c_nstr = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -80, 420)
    c_nstr.set_editor_property("r", 0.52)
    lrp_str = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 100, 160)
    must_c(flat_n, "", lrp_str, "A")
    must_c(lrp_n, "", lrp_str, "B")
    must_c(c_nstr, "", lrp_str, "Alpha")
    mel.connect_material_property(lrp_str, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"[NiagWf] Built native UE5 SingleLayerWater pond material {full} (ZERO white foam!)")
    return mat


def make_photoreal_water_particle_mat(
    name: str,
    primary_tex_path: str,
    secondary_tex_path,
    normal_tex_path,
    surface_lit: bool,
    radial_pow: float,
    mask_pow: float,
    shadow_rgb: tuple,
    foam_rgb: tuple,
    rough_min: float,
    rough_max: float,
    specular: float,
    sky_scatter: float,
    fade_dist: float,
    op_mult: float,
):
    """Build a 100% clean from-scratch photorealistic waterfall Niagara sprite material:
      - Guaranteed circular radial feather: pow(clamp(1 - dot(UV-0.5, UV-0.5)*4, 0, 1), radial_pow) -> ZERO square corners EVER!
      - Per-particle ParticleRandom UV offset -> zero repeating tiling across sprites!
      - True lacy broken liquid opacity (NO flat white milk!) using T_Waterfall_Foam_Directional & T_WaterSplash2!
      - Two-tone Alpine water shading (cool shadowed slate-teal liquid -> bright sunlit whitewater froth)!
      - Real T_WaterSplash2_N wet normal map + TLM_SURFACE specular glints in sunlight!
      - OutputTranslucentVelocity=False -> DepthFade compiles with ZERO errors!
    """
    full = f"/Game/Materials/v2/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    at = unreal.AssetToolsHelpers.get_asset_tools()
    mel = unreal.MaterialEditingLibrary
    mat = at.create_asset(name, "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        return unreal.EditorAssetLibrary.load_asset(MAT_DEFAULT_SP)

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("output_translucent_velocity", False)
    try:
        tlm = unreal.TranslucencyLightingMode.TLM_SURFACE if surface_lit else unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL
        mat.set_editor_property("translucency_lighting_mode", tlm)
    except Exception:
        pass

    def must_connect(src, src_pin, dst, dst_pin):
        ok = mel.connect_material_expressions(src, src_pin, dst, dst_pin)
        if not ok:
            raise RuntimeError(f"[NiagWf] FAILED connect {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")
        return ok

    # --- 1. Guaranteed circular radial falloff (0.0 strictly at radius=0.5, ZERO square corners!) ---
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 120)
    half2 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant2Vector, -1100, 240)
    half2.set_editor_property("r", 0.5)
    half2.set_editor_property("g", 0.5)
    sub_c = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -920, 140)
    must_connect(uv, "", sub_c, "A")
    must_connect(half2, "", sub_c, "B")

    dot_c = mel.create_material_expression(mat, unreal.MaterialExpressionDotProduct, -760, 140)
    must_connect(sub_c, "", dot_c, "A")
    must_connect(sub_c, "", dot_c, "B")

    c_four = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -760, 260)
    c_four.set_editor_property("r", 4.0)
    mul_4 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 160)
    must_connect(dot_c, "", mul_4, "A")
    must_connect(c_four, "", mul_4, "B")

    om = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -460, 160)
    must_connect(mul_4, "", om, "Input")

    cl = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, -320, 160)
    must_connect(om, "", cl, "Input")

    c_rpow = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 280)
    c_rpow.set_editor_property("r", radial_pow)
    soft_rad = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -160, 180)
    must_connect(cl, "", soft_rad, "Base")
    must_connect(c_rpow, "", soft_rad, "Exp")

    # --- 2. Randomized UV per particle (ParticleRandom -> zero repeating sprite look!) ---
    prand = mel.create_material_expression(mat, unreal.MaterialExpressionParticleRandom, -1100, -260)
    rv2 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant2Vector, -1100, -160)
    rv2.set_editor_property("r", 3.73)
    rv2.set_editor_property("g", 1.91)
    mul_ro = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -900, -220)
    must_connect(prand, "", mul_ro, "A")
    must_connect(rv2, "", mul_ro, "B")
    uv_rand = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -740, -180)
    must_connect(uv, "", uv_rand, "A")
    must_connect(mul_ro, "", uv_rand, "B")

    # --- 3. Lacy frothy liquid mask from T_Waterfall_Foam_Directional & T_WaterSplash2 ---
    p_tex = unreal.EditorAssetLibrary.load_asset(primary_tex_path)
    ts1 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -520, -240)
    ts1.set_editor_property("texture", p_tex)
    try:
        ts1.auto_set_sample_type()
    except Exception:
        pass
    must_connect(uv_rand, "", ts1, "UVs")
    foam_val_node, foam_val_pin = ts1, "R"

    if secondary_tex_path:
        s_tex = unreal.EditorAssetLibrary.load_asset(secondary_tex_path)
        if s_tex:
            ts2 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -520, -40)
            ts2.set_editor_property("texture", s_tex)
            try:
                ts2.auto_set_sample_type()
            except Exception:
                pass
            must_connect(uv, "", ts2, "UVs")
            # Blend 0.25..1.0 of splash breakup with primary directional foam for rich lacy holes!
            c_lo = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, -20)
            c_lo.set_editor_property("r", 0.25)
            c_hi = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 40)
            c_hi.set_editor_property("r", 1.0)
            lrp_s = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -180, -40)
            must_connect(c_lo, "", lrp_s, "A")
            must_connect(c_hi, "", lrp_s, "B")
            must_connect(ts2, "R", lrp_s, "Alpha")

            mul_f = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -40, -100)
            must_connect(ts1, "R", mul_f, "A")
            must_connect(lrp_s, "", mul_f, "B")
            foam_val_node, foam_val_pin = mul_f, ""

    c_mpow = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -40, 60)
    c_mpow.set_editor_property("r", mask_pow)
    lacy_mask = mel.create_material_expression(mat, unreal.MaterialExpressionPower, 100, -40)
    must_connect(foam_val_node, foam_val_pin, lacy_mask, "Base")
    must_connect(c_mpow, "", lacy_mask, "Exp")

    # --- 4. Two-Tone Alpine Water Color * ParticleColor (shadowed cool grey-slate -> sunlit whitewater froth!) ---
    pcol = mel.create_material_expression(mat, unreal.MaterialExpressionParticleColor, -200, -520)
    c_shad = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -200, -400)
    c_shad.set_editor_property("constant", unreal.LinearColor(shadow_rgb[0], shadow_rgb[1], shadow_rgb[2], 1.0))
    c_foam = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -200, -300)
    c_foam.set_editor_property("constant", unreal.LinearColor(foam_rgb[0], foam_rgb[1], foam_rgb[2], 1.0))

    lrp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 60, -380)
    must_connect(c_shad, "", lrp_col, "A")
    must_connect(c_foam, "", lrp_col, "B")
    must_connect(foam_val_node, foam_val_pin, lrp_col, "Alpha")

    mul_bc = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 240, -440)
    must_connect(lrp_col, "", mul_bc, "A")
    must_connect(pcol, "RGB", mul_bc, "B")
    mel.connect_material_property(mul_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Subtle icy sky ambient scatter (only 4-7% so sunlit highlights pop while deep overhang shadows keep natural depth!)
    c_sc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 240, -320)
    c_sc.set_editor_property("r", sky_scatter)
    mul_em = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 400, -380)
    must_connect(mul_bc, "", mul_em, "A")
    must_connect(c_sc, "", mul_em, "B")
    mel.connect_material_property(mul_em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    # Wet glossy Roughness (0.04 on liquid edges -> 0.28 on froth) + Specular!
    c_rmin = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 100, -240)
    c_rmin.set_editor_property("r", rough_min)
    c_rmax = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 100, -180)
    c_rmax.set_editor_property("r", rough_max)
    lrp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 280, -220)
    must_connect(c_rmin, "", lrp_r, "A")
    must_connect(c_rmax, "", lrp_r, "B")
    must_connect(foam_val_node, foam_val_pin, lrp_r, "Alpha")
    mel.connect_material_property(lrp_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    c_sp = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 280, -120)
    c_sp.set_editor_property("r", specular)
    mel.connect_material_property(c_sp, "", unreal.MaterialProperty.MP_SPECULAR)

    # --- 5. Real Wet Normal Map (T_WaterSplash2_N) for sparkling sunlight glints on surface-lit water! ---
    if normal_tex_path:
        n_tex = unreal.EditorAssetLibrary.load_asset(normal_tex_path)
        if n_tex:
            ts_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, 120, 380)
            ts_n.set_editor_property("texture", n_tex)
            try:
                ts_n.auto_set_sample_type()
            except Exception:
                pass
            must_connect(uv_rand, "", ts_n, "UVs")
            mel.connect_material_property(ts_n, "", unreal.MaterialProperty.MP_NORMAL)

    # --- 6. Final Soft Radial * Lacy Breakup * ParticleColor.A * op_mult -> DepthFade (EXACT pin "Opacity"!) ---
    mul_a1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 240, 140)
    must_connect(soft_rad, "", mul_a1, "A")
    must_connect(lacy_mask, "", mul_a1, "B")

    mul_a2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 380, 140)
    must_connect(mul_a1, "", mul_a2, "A")
    must_connect(pcol, "A", mul_a2, "B")

    c_op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 380, 260)
    c_op.set_editor_property("r", op_mult)
    mul_a3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 520, 140)
    must_connect(mul_a2, "", mul_a3, "A")
    must_connect(c_op, "", mul_a3, "B")

    c_fd = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 520, 260)
    c_fd.set_editor_property("r", fade_dist)
    df = mel.create_material_expression(mat, unreal.MaterialExpressionDepthFade, 680, 140)
    must_connect(mul_a3, "", df, "Opacity")
    must_connect(c_fd, "", df, "FadeDistance")
    mel.connect_material_property(df, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"[NiagWf] Built & VERIFIED all pins on {full} (surface_lit={surface_lit})")
    return mat


class BuildPureNiagaraWaterfall:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        self.lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])
        self.ticks = 0
        self.done = False
        self.handle = None

    def tick(self, dt):
        if self.done:
            return
        self.ticks += 1
        if self.ticks < 4:
            return
        self.done = True
        try:
            # 1. Build 3 clean from-scratch photorealistic Niagara water materials (v9: richer aerated sunlit whitewater + lacy braided transparency!)
            m_streak = make_photoreal_water_particle_mat(
                "M_AlpineWf_LitStreak",
                primary_tex_path=T_WF_FOAM_DIR,
                secondary_tex_path=T_WF_SPLASH,
                normal_tex_path=T_WF_SPLASH_N,
                surface_lit=True,
                radial_pow=1.45,
                mask_pow=0.72,
                shadow_rgb=(0.56, 0.63, 0.68),
                foam_rgb=(1.00, 1.00, 1.00),
                rough_min=0.04,
                rough_max=0.22,
                specular=1.00,
                sky_scatter=0.14,
                fade_dist=32.0,
                op_mult=1.78,
            )
            m_droplet = make_photoreal_water_particle_mat(
                "M_AlpineWf_LitDroplet",
                primary_tex_path=T_WF_SPLASH,
                secondary_tex_path=None,
                normal_tex_path=T_WF_SPLASH_N,
                surface_lit=True,
                radial_pow=1.35,
                mask_pow=0.62,
                shadow_rgb=(0.72, 0.78, 0.82),
                foam_rgb=(1.00, 1.00, 1.00),
                rough_min=0.03,
                rough_max=0.12,
                specular=1.00,
                sky_scatter=0.18,
                fade_dist=14.0,
                op_mult=1.85,
            )
            m_mist = make_photoreal_water_particle_mat(
                "M_AlpineWf_LitMist",
                primary_tex_path=T_WF_FOAM,
                secondary_tex_path=None,
                normal_tex_path=None,
                surface_lit=False,
                radial_pow=2.8,
                mask_pow=0.72,
                shadow_rgb=(0.78, 0.84, 0.88),
                foam_rgb=(0.98, 0.99, 1.00),
                rough_min=0.88,
                rough_max=0.95,
                specular=0.15,
                sky_scatter=0.06,
                fade_dist=185.0,
                op_mult=0.24,
            )

            systems = unreal.WaterfallNiagaraBuilder.build_alpine_waterfall_systems(
                "/Game/Effects",
                m_streak,
                m_droplet,
                m_mist,
            )
            if len(systems) != 5 or not all(systems):
                unreal.log_error(f"[NiagWf] BuildAlpineWaterfallSystems failed: {systems}")
                return
            ns_upper, ns_cascade, ns_sideveil, ns_spray, ns_mist = systems

            # 2. Remove old waterfall, creek3 plane, AND 100% of ALL old hollow 1-sided MossGorge/Approach cliff shells & clutter rocks!
            with open(MANIFEST_PATH, "r") as f:
                manifest = json.load(f)
            by_lbl = {a.get_actor_label(): a for a in self.eas.get_all_level_actors()}
            trail = by_lbl["CyclingTrailLoop"]
            spline = trail.get_component_by_class(unreal.SplineComponent)

            bm3 = manifest["bridges"][2]
            k_in = spline.find_input_key_closest_to_world_location(unreal.Vector(bm3["x_cm"], bm3["y_cm"], bm3["z_cm"]))
            wf_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan.z = 0.0
            wf_tan.normalize()
            wf_right = unreal.Vector(-wf_tan.y, wf_tan.x, 0.0)
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            wf_base_z = wf_loc.z - 205.0

            removed_hollow = 0
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                destroy_it = any(lbl.startswith(p) for p in (
                    "Rem_MossGorge_Stream_",
                    "Rem_MossGorge_WaterfallArc_",
                    "Rem_MossGorge_WaterfallBase",
                    "Rem_MossGorge_Niagara_",
                    "Rem_MossGorge_Particle_",
                    "Rem_MossGorge_ParticleWaterfall",
                    "Rem_MossGorge_Granite",
                    "Rem_MossGorge_Nordic",
                    "Rem_MossGorge_MossRock",
                    "Rem_MossGorge_ApproachCliff_",
                    "Rem_MossGorge_CapCliff",
                    "Rem_MossGorge_PoolRock_",
                    "Rem_MossGorge_SolidCliff_",
                    "Rem_MossGorge_PondBoulder_",
                    "WaterZone_MossGorge",
                    "WaterBodyLake_MossGorge",
                    "WaterBodyRiver_MossGorge",
                    "Rem_AlpineCreek_3",
                ))
                # Also catch ANY stray 1-sided hollow cliff shell (xibsff1_tier_0 / rivav_tier_0) within 60m of Bridge 3!
                if not destroy_it and isinstance(a, unreal.StaticMeshActor):
                    aloc = a.get_actor_location()
                    if math.hypot(aloc.x - wf_loc.x, aloc.y - wf_loc.y) < 6000.0:
                        sm = a.static_mesh_component.static_mesh
                        if sm and sm.get_name() in ("xibsff1_tier_0", "rivav_tier_0"):
                            destroy_it = True
                            removed_hollow += 1
                if destroy_it:
                    self.eas.destroy_actor(a)
            unreal.log(f"[NiagWf] Cleaned all old MossGorge waterfall/cliff/pool actors (extra hollow shells removed={removed_hollow})")

            def spawn_ns(lbl, sys_asset, r_off, t_off, z_off):
                loc = unreal.Vector(
                    wf_loc.x + wf_right.x * r_off + wf_tan.x * t_off,
                    wf_loc.y + wf_right.y * r_off + wf_tan.y * t_off,
                    wf_base_z + z_off,
                )
                na = self.eas.spawn_actor_from_class(unreal.NiagaraActor, loc, rot_yaw(to_road_yaw))
                na.set_actor_label(lbl)
                na.set_folder_path("WaterAndLandmarks/MossGorge")
                na.set_editor_property("is_spatially_loaded", False)
                nc = na.niagara_component
                nc.set_asset(sys_asset)
                nc.set_editor_property("auto_activate", True)
                na.modify()
                return na

            # 2b. REBUILD ENTIRE MOSS GORGE CLIFF WITH 100% SOLID 360-DEGREE CLOSED QUIXEL MOSSY BOULDERS!
            #     ZERO hollow 1-sided cliff shells, ZERO floating overhangs open from below, ZERO bare dirt!
            #     Forms a natural stepped Alpine gorge with a clear U-shaped spillway notch right at the TOPMOST rock crest!
            world = unreal.UnrealEditorSubsystem().get_editor_world()
            def to_world(r_off, t_off, z_off):
                return unreal.Vector(
                    wf_loc.x + wf_right.x * r_off + wf_tan.x * t_off,
                    wf_loc.y + wf_right.y * r_off + wf_tan.y * t_off,
                    wf_base_z + z_off,
                )

            sm_boulder = unreal.EditorAssetLibrary.load_asset(SM_SOLID_BOULDER)
            sm_outcrop = unreal.EditorAssetLibrary.load_asset(SM_SOLID_OUTCROP)
            sm_cluster = unreal.EditorAssetLibrary.load_asset(SM_SOLID_CLUSTER)

            def spawn_solid_rock(lbl, sm_asset, r_off, t_off, z_top_target, yaw_deg, pitch_deg, roll_deg, target_w_cm, target_h_cm, folder="WaterAndLandmarks/MossGorgeCliff"):
                """Place a 100% closed 360-degree Quixel mossy boulder scaled dynamically from its true mesh bounds
                so its top reaches z_top_target and its solid volume extends deeply down into the cliff/ground!"""
                if not sm_asset:
                    return None
                b = sm_asset.get_bounds()
                ext = b.box_extent
                org = b.origin
                sx = max(0.3, target_w_cm / max(40.0, ext.x * 2.0))
                sy = max(0.3, target_w_cm / max(40.0, ext.y * 2.0))
                sz = max(0.3, target_h_cm / max(40.0, ext.z * 2.0))
                # Place actor origin so (org.z + ext.z) * sz lands at z_top_target
                top_local = (org.z + ext.z) * sz
                loc = to_world(r_off, t_off, z_top_target - top_local)
                a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot_yaw(to_road_yaw + yaw_deg, pitch_deg, roll_deg))
                a.set_actor_label(lbl)
                a.set_folder_path(folder)
                a.set_editor_property("is_spatially_loaded", False)
                smc = a.static_mesh_component
                smc.set_static_mesh(sm_asset)
                a.set_actor_scale3d(unreal.Vector(sx, sy, sz))
                a.modify()
                return a

            if sm_boulder and sm_outcrop:
                eb = sm_boulder.get_bounds().box_extent
                eo = sm_outcrop.get_bounds().box_extent
                unreal.log(f"[NiagWf] Solid rock extents: Boulder=({eb.x*2:.0f},{eb.y*2:.0f},{eb.z*2:.0f}) Outcrop=({eo.x*2:.0f},{eo.y*2:.0f},{eo.z*2:.0f})")

            # Build interlocking solid stepped gorge wall from ground (z=0) all the way up to topmost crest:
            # WIDE OPEN POND SIGHTLINE from Bridge 3 (t = -480..+480cm kept completely clear of foreground boulders!)
            # ZERO hollow 1-sided shells anywhere along the entire approach (km 23.18..23.26)!
            # (label, mesh, r_off, t_off, z_top, yaw, pitch, roll, width_cm, height_cm)
            solid_cliff_specs = [
                # --- CENTRAL WATERFALL BACK WALL & TOPMOST SPILLWAY CREST (top notch at z = +870cm!) ---
                ("Rem_MossGorge_SolidCliff_BackLow",     sm_boulder, 1290.0,   90.0,  540.0,   12.0,  0.0,  0.0,  780.0,  660.0),
                ("Rem_MossGorge_SolidCliff_SpillwayTop", sm_outcrop, 1220.0,  100.0,  870.0,   -8.0,  4.0,  0.0,  680.0,  580.0),
                ("Rem_MossGorge_SolidCliff_UpperBed",    sm_boulder, 1460.0,  100.0, 1020.0,   25.0,  0.0,  0.0,  900.0,  700.0),
                ("Rem_MossGorge_SolidCliff_UpperSealL",  sm_boulder, 1380.0,  310.0, 1080.0,   60.0,  0.0,  0.0,  700.0,  680.0),
                # Mid-cliff wet stepping boulder (tucked cleanly into back wall so water breaks over it into open pond!)
                ("Rem_MossGorge_SolidCliff_MidLedge",    sm_boulder, 1140.0,   85.0,  350.0,  -30.0,  5.0,  0.0,  440.0,  420.0),
                # --- LEFT CANYON WALL (frames left side of topmost waterfall notch, clear of pond vista!) ---
                ("Rem_MossGorge_SolidCliff_LeftCrest",   sm_boulder, 1250.0,  560.0, 1150.0,   42.0,  0.0,  0.0,  760.0,  860.0),
                ("Rem_MossGorge_SolidCliff_LeftMid",     sm_outcrop, 1140.0,  740.0,  760.0,   68.0,  0.0,  0.0,  740.0,  760.0),
                ("Rem_MossGorge_SolidCliff_LeftLow",     sm_boulder, 1020.0,  980.0,  440.0,  110.0,  0.0,  0.0,  680.0,  560.0),
                ("Rem_MossGorge_SolidCliff_LeftBack",    sm_boulder, 1560.0,  780.0, 1260.0,  -22.0,  0.0,  0.0,  860.0,  920.0),
                # --- RIGHT CANYON WALL & APPROACH SLOPE (pushed back to t <= -520cm so Bridge 3 has a FULL PANORAMIC VIEW of the pond!) ---
                ("Rem_MossGorge_SolidCliff_RightCrest",  sm_boulder, 1240.0, -400.0, 1180.0,  -48.0,  0.0,  0.0,  780.0,  900.0),
                ("Rem_MossGorge_SolidCliff_RightMid1",   sm_outcrop, 1120.0, -680.0,  840.0,  -75.0,  0.0,  0.0,  820.0,  840.0),
                ("Rem_MossGorge_SolidCliff_RightMid2",   sm_boulder, 1020.0,-1180.0,  760.0, -115.0,  0.0,  0.0,  900.0,  820.0),
                ("Rem_MossGorge_SolidCliff_RightMid3",   sm_outcrop, 1000.0,-1760.0,  720.0,  -62.0,  0.0,  0.0,  960.0,  780.0),
                ("Rem_MossGorge_SolidCliff_RightMid4",   sm_boulder, 1040.0,-2420.0,  680.0,   44.0,  0.0,  0.0,  960.0,  760.0),
                ("Rem_MossGorge_SolidCliff_RightMid5",   sm_outcrop, 1080.0,-3120.0,  620.0,  -30.0,  0.0,  0.0,  960.0,  700.0),
                ("Rem_MossGorge_SolidCliff_RightLow1",   sm_boulder,  960.0, -780.0,  400.0,   20.0,  0.0,  0.0,  620.0,  520.0),
                ("Rem_MossGorge_SolidCliff_RightLow2",   sm_boulder,  840.0,-1220.0,  420.0,  145.0,  0.0,  0.0,  740.0,  540.0),
                ("Rem_MossGorge_SolidCliff_RightLow3",   sm_boulder,  840.0,-1860.0,  440.0,   88.0,  0.0,  0.0,  780.0,  560.0),
                ("Rem_MossGorge_SolidCliff_RightLow4",   sm_boulder,  880.0,-2620.0,  420.0,  -52.0,  0.0,  0.0,  820.0,  540.0),
                ("Rem_MossGorge_SolidCliff_RightLow5",   sm_boulder,  920.0,-3380.0,  380.0,  125.0,  0.0,  0.0,  800.0,  500.0),
                ("Rem_MossGorge_SolidCliff_RightBack1",  sm_boulder, 1560.0, -640.0, 1340.0,   35.0,  0.0,  0.0,  960.0, 1020.0),
                ("Rem_MossGorge_SolidCliff_RightBack2",  sm_boulder, 1520.0,-1380.0, 1280.0,  -85.0,  0.0,  0.0, 1020.0, 1020.0),
                ("Rem_MossGorge_SolidCliff_RightBack3",  sm_boulder, 1540.0,-2250.0, 1220.0,   18.0,  0.0,  0.0, 1080.0,  980.0),
                ("Rem_MossGorge_SolidCliff_RightBack4",  sm_boulder, 1580.0,-3150.0, 1120.0, -110.0,  0.0,  0.0, 1060.0,  920.0),
                # Upper ridge solid boulder caps covering the steep brown hillside at km 23.20 top-right!
                ("Rem_MossGorge_SolidCliff_RightTop1",   sm_boulder, 1980.0,-1450.0, 1680.0,   55.0,  0.0,  0.0, 1150.0, 1100.0),
                ("Rem_MossGorge_SolidCliff_RightTop2",   sm_outcrop, 2020.0,-2320.0, 1620.0,  -35.0,  0.0,  0.0, 1200.0, 1080.0),
                ("Rem_MossGorge_SolidCliff_RightTop3",   sm_boulder, 2050.0,-3220.0, 1520.0,  112.0,  0.0,  0.0, 1180.0, 1040.0),
                # --- 3 LOW HALF-SUBMERGED SHORELINE BOULDERS (frame pond perimeter WITHOUT blocking the bridge view!) ---
                ("Rem_MossGorge_PondBoulder_01",         sm_boulder,  480.0, -520.0,   54.0,   15.0,  0.0,  0.0,  220.0,  140.0),
                ("Rem_MossGorge_PondBoulder_02",         sm_boulder,  680.0,  460.0,   72.0,  112.0,  0.0,  0.0,  260.0,  160.0),
                ("Rem_MossGorge_PondBoulder_03",         sm_cluster,  920.0, -280.0,   75.0,  -40.0,  0.0,  0.0,  240.0,  150.0),
            ]
            for spec in solid_cliff_specs:
                spawn_solid_rock(*spec)
            unreal.log(f"[NiagWf] Rebuilt Moss Gorge + approach with {len(solid_cliff_specs)} 100% solid 360-degree Quixel mossy boulders (ZERO hollow shells!)")

            # Now place the 5-system (8-layer) Niagara Waterfall FLUSH ON THE TOPMOST SPILLWAY ROCK CREST (z_top = 870cm!):
            spawn_ns("Rem_MossGorge_ParticleWaterfall_UpperCrest", ns_upper,    1290.0,  100.0, 888.0)
            spawn_ns("Rem_MossGorge_ParticleWaterfall_Cascade",    ns_cascade,  1040.0,  100.0, 855.0)
            spawn_ns("Rem_MossGorge_ParticleWaterfall_SideVeil",   ns_sideveil, 1000.0,  310.0, 775.0)
            spawn_ns("Rem_MossGorge_ParticleWaterfall_Spray",      ns_spray,     710.0,  105.0,  18.0)
            spawn_ns("Rem_MossGorge_ParticleWaterfall_Mist",       ns_mist,      710.0,  105.0,  34.0)

            # 3. TRUE UNREAL ENGINE 5.9 WATER POND (WaterBodyLake) + OUTFLOW RIVER (WaterBodyRiver) AT BOTTOM OF WATERFALL!
            #    Use our native UE 5.9 SingleLayerWater (MSM_SINGLE_LAYER_WATER + BLEND_OPAQUE) material M_MossGorge_SLW_Pond!
            #    Accepted 100% natively by WaterMeshComponent -> crystal-clear refractive emerald-slate water, crisp animated wave normals, ZERO white foam!
            pond_x = wf_loc.x + wf_right.x * 200.0 + wf_tan.x * 40.0
            pond_y = wf_loc.y + wf_right.y * 200.0 + wf_tan.y * 40.0
            pond_z = wf_base_z + 14.0

            wz = self.eas.spawn_actor_from_class(unreal.WaterZone, unreal.Vector(pond_x, pond_y, pond_z), rot_yaw(0.0))
            wz.set_actor_label("WaterZone_MossGorgePond")
            wz.set_folder_path("WaterAndLandmarks/UE5Water")
            wz.set_editor_property("zone_extent", unreal.Vector2D(28000.0, 28000.0))
            wz.set_editor_property("is_spatially_loaded", False)
            wz.modify()

            slw_pond_mat = make_slw_alpine_pond_mat()
            mi_lake = slw_pond_mat
            mi_river = slw_pond_mat

            # 3a. Wide 17m x 14m rocky UE 5.9 WaterBodyLake plunge pond directly under the waterfall!
            lake_cx = wf_loc.x + wf_right.x * 780.0 + wf_tan.x * 110.0
            lake_cy = wf_loc.y + wf_right.y * 780.0 + wf_tan.y * 110.0
            wl = self.eas.spawn_actor_from_class(unreal.WaterBodyLake, unreal.Vector(lake_cx, lake_cy, pond_z), rot_yaw(0.0))
            wl.set_actor_label("WaterBodyLake_MossGorgePond")
            wl.set_folder_path("WaterAndLandmarks/UE5Water")
            wl.set_editor_property("is_spatially_loaded", False)
            wlc = wl.get_water_body_component()
            wlc.set_editor_property("affects_landscape", False)
            wlc.set_editor_property("always_generate_water_mesh_tiles", True)
            if mi_lake:
                wlc.set_editor_property("water_material", mi_lake)
            lsp = wl.get_water_spline()
            lsp.clear_spline_points(False)
            # Closed oval rocky basin around plunge impact (r=+300..+1280cm, t=-580..+780cm)
            lake_ring = [
                ( 320.0,   80.0),
                ( 480.0,  620.0),
                ( 920.0,  760.0),
                (1260.0,  420.0),
                (1280.0, -180.0),
                ( 960.0, -560.0),
                ( 520.0, -480.0),
                ( 340.0, -240.0),
            ]
            for r_o, t_o in lake_ring:
                lsp.add_spline_point(
                    unreal.Vector(wf_loc.x + wf_right.x * r_o + wf_tan.x * t_o, wf_loc.y + wf_right.y * r_o + wf_tan.y * t_o, pond_z),
                    unreal.SplineCoordinateSpace.WORLD,
                    False,
                )
            lsp.set_closed_loop(True, False)
            lsp.update_spline()
            wl.on_water_body_changed(True, True)
            wl.modify()

            # 3b. UE 5.9 WaterBodyRiver outflow streaming cleanly from the plunge pond edge under Bridge 3 & into the left gorge (no Z-fighting!)
            wr = self.eas.spawn_actor_from_class(unreal.WaterBodyRiver, unreal.Vector(pond_x, pond_y, pond_z - 2.0), rot_yaw(0.0))
            wr.set_actor_label("WaterBodyRiver_MossGorgePond")
            wr.set_folder_path("WaterAndLandmarks/UE5Water")
            wr.set_editor_property("is_spatially_loaded", False)
            wrc = wr.get_water_body_component()
            wrc.set_editor_property("affects_landscape", False)
            wrc.set_editor_property("always_generate_water_mesh_tiles", True)
            if mi_river:
                wrc.set_editor_property("water_material", mi_river)

            rsp = wr.get_water_spline()
            rsp.clear_spline_points(False)
            pts_spec = [
                (  360.0,   45.0, pond_z - 1.5),
                (    0.0,    0.0, pond_z - 2.5),  # Flows smoothly beneath Bridge 3!
                (-1800.0,  -80.0, pond_z - 6.0),
                (-4500.0,  220.0, pond_z - 14.0),
                (-7500.0, -150.0, pond_z - 22.0),
            ]
            for r_o, t_o, z_pt in pts_spec:
                rsp.add_spline_point(
                    unreal.Vector(wf_loc.x + wf_right.x * r_o + wf_tan.x * t_o, wf_loc.y + wf_right.y * r_o + wf_tan.y * t_o, z_pt),
                    unreal.SplineCoordinateSpace.WORLD,
                    False,
                )
            rsp.update_spline()
            wr.on_water_body_changed(True, True)
            wr.modify()

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[NiagWf] Built DefaultLit velocity-stretched Niagara Waterfall + UE5 WaterBodyRiver/Pond (dark Alpine MI)!")
        except Exception:
            unreal.log_error("[NiagWf] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_nw = BuildPureNiagaraWaterfall()
_nw.handle = unreal.register_slate_post_tick_callback(_nw.tick)
