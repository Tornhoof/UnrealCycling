import os
import json
import math
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
LANDSCAPE_MAT_PATH = "/Game/Materials/v2/M_Alpine40km_Landscape"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"
WATER_MAT_PATH = "/Game/Materials/M_ForestCreekWater"
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
MLOG_PATH = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
MOUND_PATH = "/Game/Fab/Megascans/3D/Mossy_Mounds_tkwwacofa/Raw/tkwwacofa_tier_0/StaticMeshes/tkwwacofa_tier_0"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    # CRITICAL: In UE5 Python, unreal.Rotator positional args are (roll, pitch, yaw)!
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def create_waterfall_material():
    """Create an animated foaming white-water Alpine waterfall material (/Game/Materials/v2/M_AlpineWaterfall)."""
    if unreal.EditorAssetLibrary.does_asset_exist(WATERFALL_MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(WATERFALL_MAT_PATH)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_AlpineWaterfall", "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    # Scrolling UV (fast vertical cascade downward)
    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 0)
    tc.set_editor_property("u_tiling", 3.5)
    tc.set_editor_property("v_tiling", 1.2)

    panner = mel.create_material_expression(mat, unreal.MaterialExpressionPanner, -850, 0)
    panner.set_editor_property("speed_x", 0.0)
    panner.set_editor_property("speed_y", -1.65)
    mel.connect_material_expressions(tc, "", panner, "Coordinate")

    # Convert 2D scrolling UV to 3D position for Noise streaks
    z0 = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -850, 160)
    z0.set_editor_property("r", 0.0)
    app = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -650, 40)
    mel.connect_material_expressions(panner, "", app, "A")
    mel.connect_material_expressions(z0, "", app, "B")

    # Streaky white-water foam noise
    noise = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -450, 40)
    noise.set_editor_property("scale", 2.2)
    noise.set_editor_property("levels", 4)
    noise.set_editor_property("output_min", 0.0)
    noise.set_editor_property("output_max", 1.0)
    noise.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
    mel.connect_material_expressions(app, "", noise, "Position")

    # Lerp between crisp alpine aqua-blue and bright sunlit white foam
    col_water = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -450, -220)
    col_water.set_editor_property("constant", unreal.LinearColor(0.22, 0.46, 0.56, 1.0))
    col_foam = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -450, -90)
    col_foam.set_editor_property("constant", unreal.LinearColor(0.92, 0.96, 0.99, 1.0))

    lerp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -200, -120)
    mel.connect_material_expressions(col_water, "", lerp_col, "A")
    mel.connect_material_expressions(col_foam, "", lerp_col, "B")
    mel.connect_material_expressions(noise, "", lerp_col, "Alpha")

    # Subtle emissive glint so waterfall reads crisply in shaded gorge
    em_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -20, -20)
    em_str = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -200, 30)
    em_str.set_editor_property("r", 0.14)
    mel.connect_material_expressions(lerp_col, "", em_mul, "A")
    mel.connect_material_expressions(em_str, "", em_mul, "B")

    # Wet specular + low roughness
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -200, 140)
    rough.set_editor_property("r", 0.12)
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -200, 220)
    spec.set_editor_property("r", 0.85)

    # Opacity: 0.62..0.94 (thick foaming cascade, softer edges)
    op_a = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -450, 260)
    op_a.set_editor_property("r", 0.60)
    op_b = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -450, 330)
    op_b.set_editor_property("r", 0.94)
    lerp_op = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -200, 280)
    mel.connect_material_expressions(op_a, "", lerp_op, "A")
    mel.connect_material_expressions(op_b, "", lerp_op, "B")
    mel.connect_material_expressions(noise, "", lerp_op, "Alpha")

    mel.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(em_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(lerp_op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log("[AlpineFix] Created animated foaming white-water material /Game/Materials/v2/M_AlpineWaterfall")
    return mat


def fix_road_gravel_tiling():
    mat = unreal.EditorAssetLibrary.load_asset(LANDSCAPE_MAT_PATH)
    if not mat:
        unreal.log_warning("[AlpineFix] Could not load M_Alpine40km_Landscape")
        return
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)

    for e in exprs:
        if isinstance(e, unreal.MaterialExpressionNoise) and "RoadMacroNoise" in str(e.get_editor_property("desc")):
            unreal.log("[AlpineFix] RoadMacroNoise already present on M_Alpine40km_Landscape")
            return

    c3_tint = next((e for e in exprs if e.get_name() == "MaterialExpressionConstant3Vector_4"), None)
    mul_18 = next((e for e in exprs if e.get_name() == "MaterialExpressionMultiply_18"), None)
    c3_tint2 = next((e for e in exprs if e.get_name() == "MaterialExpressionConstant3Vector_5"), None)
    mul_19 = next((e for e in exprs if e.get_name() == "MaterialExpressionMultiply_19"), None)

    if c3_tint and mul_18:
        wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1200, 1400)
        noise_big = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -950, 1350)
        noise_big.set_editor_property("desc", "RoadMacroNoise_Big")
        noise_big.set_editor_property("scale", 0.00055)  # ~18m organic patches
        noise_big.set_editor_property("levels", 3)
        noise_big.set_editor_property("output_min", 0.72)
        noise_big.set_editor_property("output_max", 1.18)
        noise_big.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
        mel.connect_material_expressions(wp, "", noise_big, "Position")

        noise_med = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -950, 1550)
        noise_med.set_editor_property("desc", "RoadMacroNoise_Med")
        noise_med.set_editor_property("scale", 0.0022)  # ~4.5m medium patches
        noise_med.set_editor_property("levels", 2)
        noise_med.set_editor_property("output_min", 0.86)
        noise_med.set_editor_property("output_max", 1.10)
        noise_med.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_SIMPLEX_TEX)
        mel.connect_material_expressions(wp, "", noise_med, "Position")

        mul_noise = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -700, 1420)
        mel.connect_material_expressions(noise_big, "", mul_noise, "A")
        mel.connect_material_expressions(noise_med, "", mul_noise, "B")

        mul_tint = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, 1420)
        mel.connect_material_expressions(c3_tint, "", mul_tint, "A")
        mel.connect_material_expressions(mul_noise, "", mul_tint, "B")
        mel.connect_material_expressions(mul_tint, "", mul_18, "B")

        if c3_tint2 and mul_19:
            mul_tint2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, 1620)
            mel.connect_material_expressions(c3_tint2, "", mul_tint2, "A")
            mel.connect_material_expressions(mul_noise, "", mul_tint2, "B")
            mel.connect_material_expressions(mul_tint2, "", mul_19, "B")

        mel.recompile_material(mat)
        mat.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        unreal.log("[AlpineFix] Added dual-scale World-Space Macro Noise anti-tiling to M_Alpine40km_Landscape!")


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    # Load Landscape + all landmarks, signs, bridges, water, spline, and polish props
    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "Waldsee", "Tannensee", "TimberBridge", "CreekWater",
            "MossGorge", "Forsthuette", "SignV2", "Polish_v2_", "CanopyClearing", "LakeVista", "BirchMeadow_"
        ))
    ]
    lib.load_actors(to_load)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # Helper: trace exact Landscape Z (ignoring non-landscape static meshes)
    all_non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]

    def trace_landscape_z(x, y, fallback_z):
        hit = unreal.SystemLibrary.line_trace_single(
            world,
            unreal.Vector(x, y, 50000.0),
            unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            False,
            all_non_ls,
            unreal.DrawDebugTrace.NONE,
            True,
        )
        if hit:
            return hit.to_tuple()[4].z
        return fallback_z

    # =========================================================================
    # 0. RESAMPLE & SNAP CYCLINGTRAILLOOP TO EXACT LANDSCAPE Z EVERY 50m (fix #5 & #7!)
    # =========================================================================
    total_len = spline.get_spline_length()
    step_cm = 5000.0  # 50m spacing (~736 points around 36.81 km -> zero dips below ground!)
    num_samples = max(200, int(round(total_len / step_cm)))
    sampled = []
    max_delta = 0.0
    for i in range(num_samples):
        dist = (total_len * i) / num_samples
        p = spline.get_location_at_distance_along_spline(dist, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_landscape_z(p.x, p.y, p.z)
        delta = abs(gz - p.z)
        if delta > max_delta:
            max_delta = delta
        sampled.append([p.x, p.y, gz])

    # Gentle 1-pass circular vertical smoothing (0.25, 0.50, 0.25) so crests/dips never feel wavy
    smoothed_z = []
    for i in range(num_samples):
        z_prev = sampled[(i - 1) % num_samples][2]
        z_cur  = sampled[i][2]
        z_next = sampled[(i + 1) % num_samples][2]
        # Never dip below actual ground Z (clamp >= gz)
        smoothed_z.append(max(z_cur, 0.25 * z_prev + 0.50 * z_cur + 0.25 * z_next))

    spline.clear_spline_points(False)
    for i in range(num_samples):
        spline.add_spline_point(unreal.Vector(sampled[i][0], sampled[i][1], smoothed_z[i]), unreal.SplineCoordinateSpace.WORLD, False)
    spline.set_closed_loop(True, True)
    spline.update_spline()
    spline_actor.modify()
    unreal.log(f"[AlpineFix] Resampled & snapped {num_samples} CyclingTrailLoop points (50m spacing) to exact Landscape Z (max correction={max_delta:.1f} cm)")

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane.Plane")
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)
    m_mlog = unreal.EditorAssetLibrary.load_asset(MLOG_PATH)
    m_mound = unreal.EditorAssetLibrary.load_asset(MOUND_PATH)

    # =========================================================================
    # 1. FIX BOTH LAKES WATER LEVEL (+85 cm above flat lakebed -> ZERO Z-fighting!)
    # =========================================================================
    WALDSEE_Z = 85.0
    TANNENSEE_Z = 3685.0

    w_lake = by_lbl.get("Waldsee_AlpineLake_Water")
    if w_lake:
        loc = w_lake.get_actor_location()
        w_lake.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z), False, False)
        w_lake.set_actor_rotation(rot_yaw(0.0), False)
        w_lake.modify()
        unreal.log(f"[AlpineFix] Raised Waldsee_AlpineLake_Water to Z={WALDSEE_Z:.1f} cm")

    t_lake = by_lbl.get("Tannensee_ForestLake_Water")
    if t_lake:
        loc = t_lake.get_actor_location()
        t_lake.set_actor_location(unreal.Vector(loc.x, loc.y, TANNENSEE_Z), False, False)
        t_lake.set_actor_rotation(rot_yaw(0.0), False)
        t_lake.modify()
        unreal.log(f"[AlpineFix] Raised Tannensee_ForestLake_Water to Z={TANNENSEE_Z:.1f} cm")

    for lbl, a in by_lbl.items():
        if lbl.startswith("Polish_v2_Waldsee_Shore_") or lbl.startswith("Polish_v2_Tannensee_Shore_"):
            loc = a.get_actor_location()
            base_z = WALDSEE_Z if "Waldsee" in lbl else TANNENSEE_Z
            if loc.z < base_z - 55.0:
                a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + 80.0), False, False)
                a.modify()

    # =========================================================================
    # 2. FIX ALL 3 CREEK BRIDGES & CREEK WATER PLANES (fix #1 & #4!)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if "TimberBridge_" in a.get_actor_label() and "_Post_" in a.get_actor_label():
            eas.destroy_actor(a)

    for idx, br in enumerate(manifest["bridges"], start=1):
        # Find exact closest point on spline
        key = spline.find_input_key_closest_to_world_location(unreal.Vector(br["x_cm"], br["y_cm"], br["z_cm"]))
        dist_cm = spline.get_distance_along_spline_at_spline_input_key(key)
        sp = spline.get_location_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_landscape_z(sp.x, sp.y, sp.z)
        tan = spline.get_tangent_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        tan_xy = unreal.Vector(tan.x, tan.y, 0.0)
        tan_xy.normalize()
        horiz = math.hypot(tan.x, tan.y)
        road_pitch = math.degrees(math.atan2(tan.z, max(1.0, horiz)))
        yaw = math.degrees(math.atan2(tan_xy.y, tan_xy.x))
        nx, ny = -tan_xy.y, tan_xy.x

        # CreekWater: strictly HORIZONTAL (pitch=0, roll=0) cleanly below road
        cw_lbl = f"CreekWater_{idx}_{br['name'].replace(' ', '_')}"
        cw = by_lbl.get(cw_lbl)
        if cw:
            cw.set_actor_location(unreal.Vector(sp.x, sp.y, gz - 120.0), False, False)
            cw.set_actor_rotation(rot_yaw(yaw + 90.0, pitch_deg=0.0, roll_deg=0.0), False)
            cw.set_actor_scale3d(unreal.Vector(140.0, 12.0, 1.0))
            cw.modify()

        # Bridge Deck: flush with road surface (gz - 10cm), aligned with yaw + road_pitch
        deck = by_lbl.get(f"TimberBridge_{idx}_Deck")
        if deck:
            deck.set_actor_location(unreal.Vector(sp.x, sp.y, gz - 10.0), False, False)
            deck.set_actor_rotation(rot_yaw(yaw, pitch_deg=road_pitch, roll_deg=0.0), False)
            deck.set_actor_scale3d(unreal.Vector(16.0, 5.4, 0.26))
            deck.modify()

        # Left & Right Railings + 4 vertical dark-oak support posts per side
        for side_lbl, sign in (("L", 1.0), ("R", -1.0)):
            rail = by_lbl.get(f"TimberBridge_{idx}_Rail_{side_lbl}")
            if rail:
                rail.set_actor_location(unreal.Vector(sp.x + nx * 255.0 * sign, sp.y + ny * 255.0 * sign, gz + 85.0), False, False)
                rail.set_actor_rotation(rot_yaw(yaw, pitch_deg=road_pitch, roll_deg=0.0), False)
                rail.set_actor_scale3d(unreal.Vector(16.0, 0.16, 0.16))
                rail.modify()
            for p_i, along in enumerate((-720.0, -240.0, 240.0, 720.0)):
                px = sp.x + tan_xy.x * along + nx * 255.0 * sign
                py = sp.y + tan_xy.y * along + ny * 255.0 * sign
                pz = gz + math.tan(math.radians(road_pitch)) * along - 35.0
                post = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(px, py, pz), rot_yaw(yaw))
                post.set_actor_label(f"TimberBridge_{idx}_Post_{side_lbl}_{p_i}")
                post.set_folder_path("WaterAndLandmarks")
                post.static_mesh_component.set_static_mesh(cube)
                if timber_mat:
                    post.static_mesh_component.set_material(0, timber_mat)
                post.set_actor_scale3d(unreal.Vector(0.20, 0.20, 2.5))
                post.static_mesh_component.set_collision_profile_name("NoCollision")
                post.modify()

        unreal.log(f"[AlpineFix] Fixed Bridge {idx} ({br['name']}): gz={gz:.0f} yaw={yaw:.1f} pitch={road_pitch:.2f}")

    # =========================================================================
    # 3. FIX ALL 9 TRAIL SIGNPOSTS (upright, facing rider, grounded)
    # =========================================================================
    for i, lm in enumerate(manifest["landmarks"], start=1):
        dist_cm = lm["km"] * 100000.0
        sp = spline.get_location_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        tan = spline.get_tangent_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        tan_xy = unreal.Vector(tan.x, tan.y, 0.0)
        tan_xy.normalize()
        yaw = math.degrees(math.atan2(tan_xy.y, tan_xy.x))
        nx, ny = -tan_xy.y, tan_xy.x
        sx, sy = sp.x + nx * 360.0, sp.y + ny * 360.0
        sgz = trace_landscape_z(sx, sy, sp.z)

        post = by_lbl.get(f"SignV2_{i:02d}_Post")
        if post:
            post.set_actor_location(unreal.Vector(sx, sy, sgz + 95.0), False, False)
            post.set_actor_rotation(rot_yaw(yaw), False)
            post.modify()

        board = by_lbl.get(f"SignV2_{i:02d}_Board")
        if board:
            board.set_actor_location(unreal.Vector(sx, sy, sgz + 175.0), False, False)
            board.set_actor_rotation(rot_yaw(yaw + 180.0), False)
            board.set_actor_scale3d(unreal.Vector(0.08, 1.95, 0.68))
            board.modify()

        txt = by_lbl.get(f"SignV2_{i:02d}_Text")
        if txt:
            txt.set_actor_location(unreal.Vector(sx - tan_xy.x * 8.0, sy - tan_xy.y * 8.0, sgz + 175.0), False, False)
            txt.set_actor_rotation(rot_yaw(yaw + 180.0, pitch_deg=0.0, roll_deg=0.0), False)
            trc = txt.get_component_by_class(unreal.TextRenderComponent)
            if trc:
                # Wrap long names cleanly onto 2 lines so every label fits comfortably on the dark-oak board!
                raw_name = lm["name"]
                if "FORSTH" in raw_name.upper():
                    raw_name = "TANNENSEE &\nFORSTHÜTTE"
                elif len(raw_name) > 16 and " " in raw_name:
                    parts = raw_name.split(" ")
                    mid = len(parts) // 2
                    raw_name = " ".join(parts[:mid]) + "\n" + " ".join(parts[mid:])
                trc.set_text(unreal.Text(f"{raw_name}\n{lm['km']:.1f} KM"))
                trc.set_world_size(16.5)
            txt.modify()
    unreal.log("[AlpineFix] Fixed all 9 Trail Signposts (upright, wrapped cleanly to fit board, grounded)")

    # =========================================================================
    # 4. REBUILD MOSS GORGE WATERFALL (real animated foaming white-water cascade! fix #6!)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("MossGorge_Waterfall_"):
            eas.destroy_actor(a)

    wf = by_lbl.get("MossGorge_CliffWaterfall")
    if wf:
        wfm = manifest["waterfall"]
        key = spline.find_input_key_closest_to_world_location(unreal.Vector(wfm["x_cm"], wfm["y_cm"], wfm["z_cm"]))
        dist_cm = spline.get_distance_along_spline_at_spline_input_key(key)
        sp = spline.get_location_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_landscape_z(sp.x, sp.y, sp.z)
        tan = spline.get_tangent_at_distance_along_spline(dist_cm, unreal.SplineCoordinateSpace.WORLD)
        tan_xy = unreal.Vector(tan.x, tan.y, 0.0)
        tan_xy.normalize()
        # Place waterfall 16m off the side of the road, rising 22m above road/creek facing the rider!
        nx, ny = -tan_xy.y, tan_xy.x
        wf_yaw = math.degrees(math.atan2(-ny, -nx))
        wx = sp.x + nx * 1650.0
        wy = sp.y + ny * 1650.0
        # Main vertical/steep cascade sheet (BasicShapes/Plane lies in XY with normal +Z; pitch=+80 stands it upright facing +X!)
        wf.set_actor_location(unreal.Vector(wx, wy, gz + 950.0), False, False)
        wf.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=78.0, roll_deg=0.0), False)
        wf.set_actor_scale3d(unreal.Vector(22.0, 8.5, 1.0))
        wf.static_mesh_component.set_material(0, wf_mat)
        wf.modify()

        # Secondary overlapping white-foam curtain slightly in front for depth
        wf2 = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wx - nx * 90.0, wy - ny * 90.0, gz + 850.0), rot_yaw(wf_yaw, pitch_deg=74.0, roll_deg=0.0))
        wf2.set_actor_label("MossGorge_Waterfall_FoamCurtain")
        wf2.set_folder_path("WaterAndLandmarks")
        wf2.static_mesh_component.set_static_mesh(plane_mesh)
        wf2.static_mesh_component.set_material(0, wf_mat)
        wf2.set_actor_scale3d(unreal.Vector(20.0, 5.5, 1.0))
        wf2.static_mesh_component.set_collision_profile_name("NoCollision")
        wf2.modify()

        # Churning white-foam splash pool at base of waterfall
        pool = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wx - nx * 420.0, wy - ny * 420.0, gz - 105.0), rot_yaw(wf_yaw, pitch_deg=0.0, roll_deg=0.0))
        pool.set_actor_label("MossGorge_Waterfall_SplashPool")
        pool.set_folder_path("WaterAndLandmarks")
        pool.static_mesh_component.set_static_mesh(plane_mesh)
        pool.static_mesh_component.set_material(0, wf_mat)
        pool.set_actor_scale3d(unreal.Vector(11.0, 12.0, 1.0))
        pool.static_mesh_component.set_collision_profile_name("NoCollision")
        pool.modify()
        unreal.log(f"[AlpineFix] Rebuilt MossGorge_CliffWaterfall with animated white-water foam at gz={gz:.0f}")

    # =========================================================================
    # 5. FIX WALDSEE TIMBER JETTY & FORSTHÜTTE ROTATORS & GROUNDING
    # =========================================================================
    lk = manifest["lake"]
    jetty_lm = manifest["landmarks"][3]
    jx, jy = jetty_lm["x"], jetty_lm["y"]
    dx, dy = lk["cx_cm"] - jx, lk["cy_cm"] - jy
    j_yaw = math.degrees(math.atan2(dy, dx))
    ux, uy = dx / max(1.0, math.hypot(dx, dy)), dy / max(1.0, math.hypot(dx, dy))

    j_deck = by_lbl.get("Waldsee_TimberJetty_Deck")
    if j_deck:
        j_deck.set_actor_location(unreal.Vector(jx + ux * 1800.0, jy + uy * 1800.0, WALDSEE_Z + 45.0), False, False)
        j_deck.set_actor_rotation(rot_yaw(j_yaw), False)
        j_deck.set_actor_scale3d(unreal.Vector(24.0, 3.4, 0.20))
        j_deck.modify()
    for p_idx in range(4):
        d_out = 750.0 + p_idx * 600.0
        for side in (-145.0, 145.0):
            jp = by_lbl.get(f"Waldsee_JettyPost_{p_idx}_{int(side)}")
            if jp:
                px = jx + ux * d_out - uy * side
                py = jy + uy * d_out + ux * side
                jp.set_actor_location(unreal.Vector(px, py, WALDSEE_Z - 20.0), False, False)
                jp.set_actor_rotation(rot_yaw(j_yaw), False)
                jp.modify()

    fh = manifest["landmarks"][8]
    fh_sp = spline.get_location_at_distance_along_spline(fh["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan = spline.get_tangent_at_distance_along_spline(fh["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan.z = 0.0
    fh_tan.normalize()
    f_yaw = math.degrees(math.atan2(fh_tan.y, fh_tan.x))
    fnx, fny = -fh_tan.y, fh_tan.x
    hx, hy = fh_sp.x + fnx * 950.0, fh_sp.y + fny * 950.0
    fz = trace_landscape_z(hx, hy, fh_sp.z)
    for name, off, pitch in (
        ("Forsthuette_Floor", unreal.Vector(0, 0, 10.0), 0.0),
        ("Forsthuette_BackWall", unreal.Vector(fnx * 185.0, fny * 185.0, 150.0), 0.0),
        ("Forsthuette_Roof", unreal.Vector(0, 0, 305.0), 14.0),
    ):
        a = by_lbl.get(name)
        if a:
            a.set_actor_location(unreal.Vector(hx + off.x, hy + off.y, fz + off.z), False, False)
            a.set_actor_rotation(rot_yaw(f_yaw, pitch_deg=pitch, roll_deg=0.0), False)
            a.modify()

    # Add 4 sturdy dark-oak corner posts so Forsthütte reads unmistakably as a rustic Bavarian timber cabin!
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Forsthuette_Post_"):
            eas.destroy_actor(a)
    for pi, (along, across) in enumerate(((-250.0, -180.0), (250.0, -180.0), (-250.0, 180.0), (250.0, 180.0))):
        px = hx + fh_tan.x * along + fnx * across
        py = hy + fh_tan.y * along + fny * across
        post = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(px, py, fz + 150.0), rot_yaw(f_yaw))
        post.set_actor_label(f"Forsthuette_Post_{pi}")
        post.set_folder_path("WaterAndLandmarks")
        post.static_mesh_component.set_static_mesh(cube)
        if timber_mat:
            post.static_mesh_component.set_material(0, timber_mat)
        post.set_actor_scale3d(unreal.Vector(0.24, 0.24, 3.0))
        post.static_mesh_component.set_collision_profile_name("NoCollision")
        post.modify()

    # =========================================================================
    # 6. DRESS SILVER BIRCH MEADOW (fix #3: sunlit meadow rest bench, split-rail fence & mossy logs!)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("BirchMeadow_"):
            eas.destroy_actor(a)

    bm_lm = manifest["landmarks"][4]
    bm_sp = spline.get_location_at_distance_along_spline(bm_lm["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
    bm_tan = spline.get_tangent_at_distance_along_spline(bm_lm["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
    bm_tan.z = 0.0
    bm_tan.normalize()
    bm_yaw = math.degrees(math.atan2(bm_tan.y, bm_tan.x))
    bnx, bny = -bm_tan.y, bm_tan.x

    # Split-rail dark-oak Alpine pasture fence along the meadow side (32m long, 5.5m from road)
    for seg in range(-2, 3):
        px = bm_sp.x + bm_tan.x * (seg * 650.0) + bnx * 560.0
        py = bm_sp.y + bm_tan.y * (seg * 650.0) + bny * 560.0
        pgz = trace_landscape_z(px, py, bm_sp.z)
        fp = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(px, py, pgz + 55.0), rot_yaw(bm_yaw))
        fp.set_actor_label(f"BirchMeadow_FencePost_{seg+2}")
        fp.set_folder_path("WaterAndLandmarks")
        fp.static_mesh_component.set_static_mesh(cube)
        if timber_mat:
            fp.static_mesh_component.set_material(0, timber_mat)
        fp.set_actor_scale3d(unreal.Vector(0.16, 0.16, 1.25))
        fp.static_mesh_component.set_collision_profile_name("NoCollision")
        fp.modify()

    for rail_z in (55.0, 95.0):
        rx = bm_sp.x + bnx * 560.0
        ry = bm_sp.y + bny * 560.0
        rgz = trace_landscape_z(rx, ry, bm_sp.z)
        fr = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(rx, ry, rgz + rail_z), rot_yaw(bm_yaw))
        fr.set_actor_label(f"BirchMeadow_FenceRail_{int(rail_z)}")
        fr.set_folder_path("WaterAndLandmarks")
        fr.static_mesh_component.set_static_mesh(cube)
        if timber_mat:
            fr.static_mesh_component.set_material(0, timber_mat)
        fr.set_actor_scale3d(unreal.Vector(26.5, 0.10, 0.12))
        fr.static_mesh_component.set_collision_profile_name("NoCollision")
        fr.modify()

    # Rustic rest bench & mossy logs in the sunlit birch glade
    bx, by = bm_sp.x + bnx * 850.0, bm_sp.y + bny * 850.0
    bgz = trace_landscape_z(bx, by, bm_sp.z)
    bseat = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(bx, by, bgz + 44.0), rot_yaw(bm_yaw))
    bseat.set_actor_label("BirchMeadow_BenchSeat")
    bseat.static_mesh_component.set_static_mesh(cube)
    if timber_mat:
        bseat.static_mesh_component.set_material(0, timber_mat)
    bseat.set_actor_scale3d(unreal.Vector(2.4, 0.52, 0.09))
    bseat.static_mesh_component.set_collision_profile_name("NoCollision")
    bseat.modify()

    if m_mlog:
        lx, ly = bm_sp.x + bm_tan.x * 750.0 + bnx * 1100.0, bm_sp.y + bm_tan.y * 750.0 + bny * 1100.0
        lgz = trace_landscape_z(lx, ly, bm_sp.z)
        lg = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(lx, ly, lgz - 10.0), rot_yaw(bm_yaw + 28.0))
        lg.set_actor_label("BirchMeadow_MossyLog")
        lg.static_mesh_component.set_static_mesh(m_mlog)
        lg.set_actor_scale3d(unreal.Vector(1.8, 1.8, 1.8))
        lg.static_mesh_component.set_collision_profile_name("NoCollision")
        lg.modify()

    unreal.log("[AlpineFix] Dressed Silver Birch Meadow with split-rail pasture fence, rest bench & mossy log")

    # =========================================================================
    # 7. SPAWN 6 WIDE LAKEFRONT VISTA CLEARINGS (fix #2: panoramic Waldsee & Tannensee views!)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("LakeVistaClearing_"):
            eas.destroy_actor(a)

    vista_specs = [
        ("Waldsee_South",     7.00, 220000.0, -105000.0, 140.0, 110.0),
        ("Waldsee_JettyBay",  7.75, 220000.0, -105000.0, 150.0, 115.0),
        ("Waldsee_EastShore", 8.35, 220000.0, -105000.0, 145.0, 110.0),
        ("Waldsee_NorthBay",  9.00, 220000.0, -105000.0, 150.0, 115.0),
        ("Waldsee_WestView",  9.55, 220000.0, -105000.0, 155.0, 115.0),
        ("Tannensee_Shore",  34.45, -310000.0, 132000.0, 110.0,  90.0),
    ]
    for vname, km, lcx, lcy, sx_m, sy_m in vista_specs:
        sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        vx, vy = lcx - sp.x, lcy - sp.y
        vlen = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / vlen, vy / vlen
        cx_v = sp.x + ux * 6000.0
        cy_v = sp.y + uy * 6000.0
        vyaw = math.degrees(math.atan2(uy, ux))
        clr = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(cx_v, cy_v, sp.z), rot_yaw(vyaw))
        clr.set_actor_label(f"LakeVistaClearing_{vname}")
        clr.set_folder_path("WaterAndLandmarks")
        smc = clr.static_mesh_component
        smc.set_static_mesh(cube)
        clr.set_actor_scale3d(unreal.Vector(sx_m, sy_m, 30.0))
        smc.set_collision_profile_name("NoCollision")
        smc.set_cast_shadow(False)
        smc.set_visibility(False, True)
        smc.set_hidden_in_game(True, True)
        clr.set_actor_hidden_in_game(True)
        clr.tags = [unreal.Name("CanopyClearingMask")]
        clr.set_editor_property("is_spatially_loaded", False)
        clr.modify()

    # Also open a wide panoramic valley vista clearing on the DOWNHILL side of Nebelwald Overlook (km 28.971)!
    ov_sp = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    ov_tan = spline.get_tangent_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    ov_tan.z = 0.0
    ov_tan.normalize()
    ov_n = unreal.Vector(-ov_tan.y, ov_tan.x, 0.0)
    z_plus = trace_landscape_z(ov_sp.x + ov_n.x * 4000.0, ov_sp.y + ov_n.y * 4000.0, ov_sp.z)
    z_minus = trace_landscape_z(ov_sp.x - ov_n.x * 4000.0, ov_sp.y - ov_n.y * 4000.0, ov_sp.z)
    down_sign = 1.0 if z_plus < z_minus else -1.0
    vx, vy = ov_n.x * down_sign, ov_n.y * down_sign
    vyaw = math.degrees(math.atan2(vy, vx))
    ov_clr = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(ov_sp.x + vx * 7500.0, ov_sp.y + vy * 7500.0, ov_sp.z - 500.0), rot_yaw(vyaw))
    ov_clr.set_actor_label("LakeVistaClearing_NebelwaldValley")
    ov_clr.set_folder_path("WaterAndLandmarks")
    ov_clr.static_mesh_component.set_static_mesh(cube)
    ov_clr.set_actor_scale3d(unreal.Vector(160.0, 140.0, 60.0))
    ov_clr.static_mesh_component.set_collision_profile_name("NoCollision")
    ov_clr.static_mesh_component.set_cast_shadow(False)
    ov_clr.static_mesh_component.set_visibility(False, True)
    ov_clr.static_mesh_component.set_hidden_in_game(True, True)
    ov_clr.set_actor_hidden_in_game(True)
    ov_clr.tags = [unreal.Name("CanopyClearingMask")]
    ov_clr.set_editor_property("is_spatially_loaded", False)
    ov_clr.modify()

    # Scenic dark-oak overlook guardrail facing the valley at Nebelwald Overlook (5.2m from road)
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Nebelwald_VistaRail_"):
            eas.destroy_actor(a)
    ov_yaw = math.degrees(math.atan2(ov_tan.y, ov_tan.x))
    rx, ry = ov_sp.x + vx * 520.0, ov_sp.y + vy * 520.0
    rgz = trace_landscape_z(rx, ry, ov_sp.z)
    rail = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(rx, ry, rgz + 95.0), rot_yaw(ov_yaw))
    rail.set_actor_label("Nebelwald_VistaRail_Top")
    rail.set_folder_path("WaterAndLandmarks")
    rail.static_mesh_component.set_static_mesh(cube)
    if timber_mat:
        rail.static_mesh_component.set_material(0, timber_mat)
    rail.set_actor_scale3d(unreal.Vector(22.0, 0.14, 0.14))
    rail.static_mesh_component.set_collision_profile_name("NoCollision")
    rail.modify()
    for p_i, along in enumerate((-1000.0, -500.0, 0.0, 500.0, 1000.0)):
        px = rx + ov_tan.x * along
        py = ry + ov_tan.y * along
        pgz = trace_landscape_z(px, py, rgz)
        rp = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(px, py, pgz + 50.0), rot_yaw(ov_yaw))
        rp.set_actor_label(f"Nebelwald_VistaRail_Post_{p_i}")
        rp.set_folder_path("WaterAndLandmarks")
        rp.static_mesh_component.set_static_mesh(cube)
        if timber_mat:
            rp.static_mesh_component.set_material(0, timber_mat)
        rp.set_actor_scale3d(unreal.Vector(0.16, 0.16, 1.25))
        rp.static_mesh_component.set_collision_profile_name("NoCollision")
        rp.modify()

    unreal.log("[AlpineFix] Spawned 6 LakeVistaClearing masks + NebelwaldValley panoramic vista & overlook railing")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[AlpineFix] ALL 10 FIXES SAVED!")


if __name__ == "__main__":
    main()
