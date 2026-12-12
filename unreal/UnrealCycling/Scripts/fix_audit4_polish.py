import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    all_descs = lib.get_actor_descs()
    lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
    lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]

    def trace_z(x, y, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 70000.0), unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)

    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    # =========================================================================
    # 1. FIX FORSTHÜTTE A-FRAME GABLE ROOF (flip roll sign +26 <-> -26!) + WARM INTERIOR LIGHT
    # =========================================================================
    rf = by_lbl.get("Forsthuette_RoofFront")
    rr = by_lbl.get("Forsthuette_RoofRear")
    if rf and rr:
        r_rf = rf.get_actor_rotation()
        r_rr = rr.get_actor_rotation()
        # Flip roll signs so the two halves pitch DOWNWARD from the central ridge beam into a classic Bavarian A-frame!
        rf.set_actor_rotation(unreal.Rotator(roll=-r_rf.roll, pitch=r_rf.pitch, yaw=r_rf.yaw), False)
        rr.set_actor_rotation(unreal.Rotator(roll=-r_rr.roll, pitch=r_rr.pitch, yaw=r_rr.yaw), False)
        # Drop roof panels slightly (-10cm) so they nestle snugly on top of the eaves & meet the ridge beam seamlessly
        loc_f = rf.get_actor_location()
        loc_r = rr.get_actor_location()
        rf.set_actor_location(unreal.Vector(loc_f.x, loc_f.y, loc_f.z - 12.0), False, False)
        rr.set_actor_location(unreal.Vector(loc_r.x, loc_r.y, loc_r.z - 12.0), False, False)
        rf.modify()
        rr.modify()
        # Adjust ridge beam to cap the exact A-frame peak seamlessly
        rb = by_lbl.get("Forsthuette_RidgeBeam")
        if rb:
            loc_b = rb.get_actor_location()
            rb.set_actor_location(unreal.Vector(loc_b.x, loc_b.y, loc_b.z - 12.0), False, False)
            rb.modify()
        unreal.log("[Audit4Polish] Fixed Forsthütte A-frame gable roof slope (classic downward-pitched Bavarian eaves!)")

    lgt = by_lbl.get("Forsthuette_WarmLantern")
    if lgt:
        # Warm inviting glow inside the open porch so bench & table are clearly visible (no dark cave, no blowout!)
        lgt.point_light_component.set_intensity(190.0)
        lgt.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.74, 0.36, 1.0))
        lgt.point_light_component.set_attenuation_radius(1100.0)
        lgt.modify()

    # =========================================================================
    # 2. BRING MOSS GORGE WATERFALL CASCADE CLEANLY IN FRONT OF THE SOLID GRANITE CLIFF!
    # =========================================================================
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    br3 = manifest["bridges"][2]
    wfm = manifest["waterfall"]
    bx, by, bz = br3["x_cm"], br3["y_cm"], br3["z_cm"]
    tx, ty = br3["tx"], br3["ty"]
    tlen = max(1e-6, math.hypot(tx, ty))
    tx, ty = tx / tlen, ty / tlen
    w_nx, w_ny = wfm["nx"], wfm["ny"]
    cliff_tx, cliff_ty = -w_ny, w_nx
    wf_x = bx + w_nx * 2250.0 + tx * 650.0
    wf_y = by + w_ny * 2250.0 + ty * 650.0
    wf_yaw = math.degrees(math.atan2(-w_ny - ty * 0.40, -w_nx - tx * 0.40))

    # Push back any CliffFill boulder that sits directly in front of the center waterfall chute (keeps 100% granite backing, zero occlusion!)
    carved = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if not lbl.startswith("MossGorge_CliffFill_"):
            continue
        loc = a.get_actor_location()
        dx, dy = loc.x - wf_x, loc.y - wf_y
        along_c = dx * cliff_tx + dy * cliff_ty
        depth_c = dx * w_nx + dy * w_ny
        # Carve a clean 9m-wide recessed rocky gorge chute in the foreground so the falling cascade pours right down the rock face!
        if abs(along_c) < 520.0 and depth_c < -150.0:
            # Push boulder back 420cm into the chute backing wall so zero bare dirt appears behind the water!
            a.set_actor_location(unreal.Vector(loc.x + w_nx * 420.0, loc.y + w_ny * 420.0, loc.z - 120.0), False, False)
            a.modify()
            carved += 1

    # Pull all 3 vertical waterfall planes cleanly forward in front of the mossy granite chute!
    for lbl, back_off, z_off, pitch, sc in (
        ("MossGorge_CliffWaterfall",        -520.0, 960.0, 76.0, unreal.Vector(25.0, 8.8, 1.0)),
        ("MossGorge_Waterfall_CorePlume",   -580.0, 910.0, 74.0, unreal.Vector(24.0, 4.8, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -640.0, 840.0, 71.0, unreal.Vector(22.0, 6.4, 1.0)),
        ("MossGorge_Waterfall_SplashPool",  -920.0, -140.0, 0.0, unreal.Vector(14.0, 15.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * back_off, wf_y + w_ny * back_off, bz + z_off), False, False)
            a.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()
    unreal.log(f"[Audit4Polish] Recessed {carved} center chute boulders & pulled Moss Gorge waterfall cascade cleanly in front of granite cliff!")

    # =========================================================================
    # 3. ELEVATE WALDSEE BOARDWALK + 32m TIMBER JETTY ABOVE MEADOW GRASS + ADD HANDRAILS!
    # =========================================================================
    # Raise existing boardwalk, jetty, posts, rails, and pier details by +68cm so the entire weathered timber
    # boardwalk & jetty stand out crisply above the tall lakeside meadow grass!
    raised_j = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if any(lbl.startswith(p) for p in ("Waldsee_Boardwalk", "Waldsee_TimberJetty", "Waldsee_JettyPost", "Waldsee_PierDetail_Bench", "Waldsee_PierDetail_Bollard")):
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + 68.0), False, False)
            a.modify()
            raised_j += 1

    # Add crisp weathered timber handrails on BOTH sides of the boardwalk too (matching the jetty rails!)
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Waldsee_Boardwalk_Rail_"):
            eas.destroy_actor(a)
    bw = by_lbl.get("Waldsee_Boardwalk_Deck")
    if bw:
        bw_loc = bw.get_actor_location()
        bw_rot = bw.get_actor_rotation()
        bw_sc = bw.get_actor_scale3d()
        bw_right = bw_rot.get_right_vector()
        for side_lbl, side in (("L", -175.0), ("R", 175.0)):
            r = eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                bw_loc + bw_right * side + unreal.Vector(0.0, 0.0, 96.0),
                bw_rot,
            )
            r.set_actor_label(f"Waldsee_Boardwalk_Rail_{side_lbl}")
            r.set_folder_path("WaterAndLandmarks")
            r.static_mesh_component.set_static_mesh(cube)
            if timber_mat:
                r.static_mesh_component.set_material(0, timber_mat)
            r.set_actor_scale3d(unreal.Vector(bw_sc.x, 0.16, 0.16))
            r.static_mesh_component.set_collision_profile_name("NoCollision")
            r.set_editor_property("is_spatially_loaded", False)
            r.modify()
    unreal.log(f"[Audit4Polish] Elevated {raised_j} Waldsee boardwalk/jetty elements +68cm & added full boardwalk handrails!")

    # =========================================================================
    # 4. REBUILD MONOLITHIC GROUNDED 440m ADLERBERG GRANITE MASSIF (ZERO FLOATING ROCKS!)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Adlerberg_Spire_"):
            eas.destroy_actor(a)

    px, py = -25000.0, 20000.0
    peak_gz = trace_z(px, py, 23800.0)
    rng = random.Random(4400)

    def spawn_grounded_spire(lbl, x, y, top_target_z, sxy, sz, pitch=0.0, roll=0.0):
        # First spawn at z=0, measure mesh vertical half-extent, then place so bottom embeds into ground/core
        # and top reaches top_target_z!
        a = eas.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(x, y, top_target_z),
            rot_yaw(rng.uniform(0, 360), pitch, roll),
        )
        a.set_actor_label(lbl)
        a.set_folder_path("WaterAndLandmarks/AdlerbergMassif")
        a.static_mesh_component.set_static_mesh(boulder)
        a.set_actor_scale3d(unreal.Vector(sxy, sxy * rng.uniform(0.85, 1.15), sz))
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        org, ext = a.get_actor_bounds(False)
        # Position so TOP of rock is at top_target_z
        cur_top = org.z + ext.z
        shift = top_target_z - cur_top
        new_z = top_target_z + shift
        # Verify bottom_z is NEVER floating above Landscape!
        gz = trace_z(x, y, peak_gz - 4000.0)
        new_bottom = (org.z + shift) - ext.z
        if new_bottom > gz - 1000.0:
            # Stretch Z scale slightly downward instead of floating!
            needed_half = (top_target_z - (gz - 1800.0)) * 0.5
            if ext.z > 10.0:
                scale_mul = max(1.0, needed_half / ext.z)
                sc = a.get_actor_scale3d()
                a.set_actor_scale3d(unreal.Vector(sc.x, sc.y, sc.z * scale_mul))
                org2, ext2 = a.get_actor_bounds(False)
                new_z = a.get_actor_location().z + (top_target_z - (org2.z + ext2.z))
        a.set_actor_location(unreal.Vector(x, y, new_z), False, False)
        a.modify()
        return a

    # Tier 1: Wide grounded granite skirt ring (radius 140..250m, top 285..325m, bottom embedded 18m INTO terrain!)
    for i in range(16):
        ang = (2.0 * math.pi * i) / 16.0 + rng.uniform(-0.07, 0.07)
        rad = rng.uniform(14000.0, 24000.0)
        sx = rng.uniform(52.0, 72.0)
        spawn_grounded_spire(
            f"Adlerberg_Spire_Base_{i:02d}",
            px + math.cos(ang) * rad, py + math.sin(ang) * rad,
            rng.uniform(28500.0, 32500.0), sx, sx * 1.35, rng.uniform(-8, 8), rng.uniform(-8, 8),
        )

    # Tier 2: Steep middle alpine buttresses (radius 60..135m, top 345..395m, bottom embedded into mountain!)
    for i in range(12):
        ang = (2.0 * math.pi * i) / 12.0 + rng.uniform(-0.08, 0.08)
        rad = rng.uniform(6000.0, 13500.0)
        sx = rng.uniform(46.0, 64.0)
        spawn_grounded_spire(
            f"Adlerberg_Spire_Mid_{i:02d}",
            px + math.cos(ang) * rad, py + math.sin(ang) * rad,
            rng.uniform(34500.0, 39500.0), sx, sx * 1.6, rng.uniform(-10, 10), rng.uniform(-10, 10),
        )

    # Tier 3: Towering jagged central alpine summit horn rising cleanly to 445m, SOLID all the way into the mountain!
    for i, (ox, oy, top_z, sxy) in enumerate((
        (    0.0,     0.0, 44500.0, 58.0),
        (-3800.0,  2600.0, 42200.0, 48.0),
        ( 4200.0, -2200.0, 41500.0, 46.0),
        (-1600.0, -4000.0, 40500.0, 44.0),
    )):
        spawn_grounded_spire(f"Adlerberg_Spire_Peak_{i:02d}", px + ox, py + oy, top_z, sxy, sxy * 2.0, rng.uniform(-6, 6), rng.uniform(-6, 6))

    # Grounded crags on the 3 flanking alpine sub-peaks (bottom embedded 18m into each hilltop!)
    for p_idx, (fx, fy) in enumerate((
        ( 48000.0,  58000.0),
        (-92000.0, -38000.0),
        (-65000.0, 105000.0),
    )):
        sub_gz = trace_z(fx, fy, 17500.0)
        for k in range(5):
            ang = (2.0 * math.pi * k) / 5.0
            rad = 0.0 if k == 0 else 6500.0
            sx = 42.0 if k == 0 else rng.uniform(28.0, 36.0)
            top_z = sub_gz + (5800.0 if k == 0 else rng.uniform(2800.0, 4400.0))
            spawn_grounded_spire(f"Adlerberg_Spire_Sub{p_idx}_{k}", fx + math.cos(ang) * rad, fy + math.sin(ang) * rad, top_z, sx, sx * 1.4, rng.uniform(-8, 8), rng.uniform(-8, 8))

    # Also log Nebelwald Overlook -> Adlerberg camera sightline geometry for verification!
    ov_p = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    ov_tan = spline.get_tangent_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    road_yaw = math.degrees(math.atan2(ov_tan.y, ov_tan.x))
    pk_yaw = math.degrees(math.atan2(py - ov_p.y, px - ov_p.x))
    rel_yaw = ((pk_yaw - road_yaw + 180.0) % 360.0) - 180.0
    dist_m = math.hypot(px - ov_p.x, py - ov_p.y) / 100.0
    elev_deg = math.degrees(math.atan2((44500.0 - ov_p.z) / 100.0, dist_m))
    unreal.log(f"[Audit4Polish] Built monolithic grounded 445m Adlerberg Massif (peak_gz={peak_gz/100:.1f}m)! From Nebelwald: dist={dist_m:.0f}m rel_yaw={rel_yaw:.1f}deg elev={elev_deg:.2f}deg")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[Audit4Polish] ALL 4 POLISH FIXES SAVED CLEANLY!")


if __name__ == "__main__":
    main()
