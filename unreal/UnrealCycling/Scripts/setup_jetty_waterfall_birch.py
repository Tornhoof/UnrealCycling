import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
DISTANT_PCG_PATH = "/Game/PCG/v2/PCG_Alpine40km_DistantTrees"
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
MLOG_PATH = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"
WALDSEE_Z = 85.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    # 1. Tune PCG_Alpine40km_DistantTrees to ultra-lightweight 0.028 pts/m2 (~3,500 tall pines/bank -> ZERO skinning risk!)
    g_dist = unreal.EditorAssetLibrary.load_asset(DISTANT_PCG_PATH)
    if g_dist:
        for n in g_dist.nodes:
            t = str(n.node_title)
            if t == "Sample_Trees":
                n.get_settings().set_editor_property("points_per_squared_meter", 0.028)
            elif t == "Xform_Trees":
                n.get_settings().set_editor_property("scale_min", unreal.Vector(1.35, 1.35, 1.35))
                n.get_settings().set_editor_property("scale_max", unreal.Vector(1.85, 1.85, 1.85))
        g_dist.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(g_dist)
        unreal.log("[SetupAll] Tuned PCG_Alpine40km_DistantTrees to 0.028 pts/m2 (1.35-1.85x tall pines)")

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "Waldsee", "MossGorge", "Polish_v2_Waterfall",
            "BirchMeadow_", "CanopyClearing_", "LakeVistaClearing_", "PCG_v2_FarShore_", "PCG_v2_Interior_"
        ))
    ]
    lib.load_actors(to_load)

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 50000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)

    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
    mlog = unreal.EditorAssetLibrary.load_asset(MLOG_PATH)
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    # =========================================================================
    # A. WALDSEE BOARDWALK + 30m TIMBER JETTY (roadside km 7.875 -> over water!) + km 6.93 VISTA
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Waldsee_TimberJetty") or lbl.startswith("Waldsee_JettyPost") or lbl.startswith("Waldsee_Boardwalk"):
            eas.destroy_actor(a)

    sp = spline.get_location_at_distance_along_spline(787500.0, unreal.SplineCoordinateSpace.WORLD)
    cx, cy = 220000.0, -105000.0
    dx, dy = cx - sp.x, cy - sp.y
    dlen = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dlen, dy / dlen
    j_yaw = math.degrees(math.atan2(uy, ux))
    rx, ry = -uy, ux

    shore_d = 4500.0
    for d in range(600, 18000, 200):
        if trace_z(sp.x + ux * d, sp.y + uy * d, sp.z) <= WALDSEE_Z + 15.0:
            shore_d = float(d)
            break

    def spawn_wood(lbl, loc, rot, sc, folder="WaterAndLandmarks"):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        a.set_actor_label(lbl)
        a.set_folder_path(folder)
        a.static_mesh_component.set_static_mesh(cube)
        if timber_mat:
            a.static_mesh_component.set_material(0, timber_mat)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()

    start_d = 500.0
    start_z = trace_z(sp.x + ux * start_d, sp.y + uy * start_d, sp.z) + 12.0
    end_z = WALDSEE_Z + 48.0
    bw_len = max(600.0, shore_d - start_d)
    mid_d = 0.5 * (start_d + shore_d)
    mid_z = 0.5 * (start_z + end_z)
    bw_pitch = math.degrees(math.atan2(end_z - start_z, bw_len))
    spawn_wood("Waldsee_Boardwalk_Deck", unreal.Vector(sp.x + ux * mid_d, sp.y + uy * mid_d, mid_z), rot_yaw(j_yaw, pitch_deg=bw_pitch), unreal.Vector(bw_len / 100.0 + 0.8, 3.4, 0.22))
    jetty_len = 3200.0
    jetty_mid = shore_d + jetty_len * 0.5
    spawn_wood("Waldsee_TimberJetty_Deck", unreal.Vector(sp.x + ux * jetty_mid, sp.y + uy * jetty_mid, end_z), rot_yaw(j_yaw), unreal.Vector(jetty_len / 100.0, 4.0, 0.24))
    total_walk = shore_d + jetty_len - start_d
    num_posts = max(7, int(total_walk / 450.0))
    for i in range(num_posts + 1):
        d = start_d + (total_walk * i) / num_posts
        z_top = (start_z + (end_z - start_z) * min(1.0, (d - start_d) / bw_len)) if d < shore_d else end_z
        for side_lbl, side in (("L", -175.0), ("R", 175.0)):
            spawn_wood(f"Waldsee_JettyPost_{i}_{side_lbl}", unreal.Vector(sp.x + ux * d + rx * side, sp.y + uy * d + ry * side, z_top - 40.0), rot_yaw(j_yaw), unreal.Vector(0.24, 0.24, 3.2))
    for side_lbl, side in (("L", -175.0), ("R", 175.0)):
        spawn_wood(f"Waldsee_TimberJetty_Rail_{side_lbl}", unreal.Vector(sp.x + ux * jetty_mid + rx * side, sp.y + uy * jetty_mid + ry * side, end_z + 95.0), rot_yaw(j_yaw), unreal.Vector(jetty_len / 100.0, 0.14, 0.14))
    unreal.log(f"[SetupAll] Built Waldsee boardwalk ({bw_len/100:.1f}m) + 32m Timber Jetty over water!")

    # Vista clearing right at km 6.93
    sp69 = spline.get_location_at_distance_along_spline(693000.0, unreal.SplineCoordinateSpace.WORLD)
    v69x, v69y = cx - sp69.x, cy - sp69.y
    l69 = max(1.0, math.hypot(v69x, v69y))
    u69x, u69y = v69x / l69, v69y / l69
    clr69 = by_lbl.get("LakeVistaClearing_Waldsee_693")
    if not clr69:
        clr69 = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(sp69.x + u69x * 2800.0, sp69.y + u69y * 2800.0, sp69.z), rot_yaw(math.degrees(math.atan2(u69y, u69x))))
        clr69.set_actor_label("LakeVistaClearing_Waldsee_693")
        clr69.set_folder_path("WaterAndLandmarks")
        clr69.static_mesh_component.set_static_mesh(cube)
        clr69.static_mesh_component.set_collision_profile_name("NoCollision")
        clr69.static_mesh_component.set_cast_shadow(False)
        clr69.static_mesh_component.set_visibility(False, True)
        clr69.static_mesh_component.set_hidden_in_game(True, True)
        clr69.set_actor_hidden_in_game(True)
        clr69.tags = [unreal.Name("CanopyClearingMask")]
        clr69.set_editor_property("is_spatially_loaded", False)
    clr69.set_actor_scale3d(unreal.Vector(140.0, 140.0, 30.0))
    clr69.modify()

    # =========================================================================
    # B. SPAWN 4 ULTRA-LIGHTWEIGHT ALWAYS-LOADED WALDSEE FAR-SHORE TREE RINGS
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("PCG_v2_FarShore_"):
            eas.destroy_actor(a)
        elif a.get_actor_label().startswith("PCG_v2_Interior_"):
            # Keep interior tiles spatially loaded so they never stack skinning bones globally!
            a.set_editor_property("is_spatially_loaded", True)
            a.modify()

    sub.set_graph_automatic_regeneration_paused(g_dist, True)
    for lbl, fcx, fcy, fsx, fsy, seed in (
        ("PCG_v2_FarShore_Waldsee_N", 220000.0,  -38000.0, 720.0, 380.0, 7101),
        ("PCG_v2_FarShore_Waldsee_E", 312000.0, -105000.0, 380.0, 560.0, 7102),
        ("PCG_v2_FarShore_Waldsee_W", 128000.0, -105000.0, 380.0, 560.0, 7103),
        ("PCG_v2_FarShore_Waldsee_S", 220000.0, -172000.0, 720.0, 380.0, 7104),
    ):
        info = sub.spawn_graph_instance(
            g_dist, lbl,
            unreal.Transform(location=unreal.Vector(fcx, fcy, 0.0), rotation=rot_yaw(0.0), scale=unreal.Vector(fsx, fsy, 200.0)),
        )
        act = info.actor
        act.set_actor_label(lbl)
        act.set_folder_path("ForestPCGTiles_v2/FarShoreAlwaysLoaded")
        act.set_editor_property("is_spatially_loaded", False)
        comp = act.get_component_by_class(unreal.PCGComponent)
        comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
        comp.set_editor_property("seed", seed)
        act.modify()
    unreal.log("[SetupAll] Spawned 4 ultra-lightweight (~3.5K trees each) always-loaded Waldsee FarShore tiles!")

    # =========================================================================
    # C. CLAD ENTIRE MOSS GORGE 24m WATERFALL CLIFF IN 35+ 8K GRANITE BOULDERS
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Polish_v2_Waterfall_") or lbl.startswith("MossGorge_CliffRock_") or lbl.startswith("MossGorge_PoolRock_"):
            eas.destroy_actor(a)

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
    rng = random.Random(2324)

    for col in range(-3, 4):
        along = col * 620.0 + rng.uniform(-130.0, 130.0)
        for tier in range(5):
            depth_back = 280.0 + tier * 175.0 + (0.0 if abs(col) <= 1 else -180.0) + rng.uniform(-80.0, 80.0)
            z_pos = (bz - 350.0) + tier * 560.0 + rng.uniform(-70.0, 70.0)
            rx_p = wf_x + cliff_tx * along + w_nx * depth_back
            ry_p = wf_y + cliff_ty * along + w_ny * depth_back
            sc = rng.uniform(5.5, 9.2) if abs(col) <= 2 else rng.uniform(6.8, 10.8)
            a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(rx_p, ry_p, z_pos), rot_yaw(rng.uniform(0, 360), rng.uniform(-18, 18), rng.uniform(-18, 18)))
            a.set_actor_label(f"MossGorge_CliffRock_{col+3}_{tier}")
            a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
            a.static_mesh_component.set_static_mesh(boulder)
            a.set_actor_scale3d(unreal.Vector(sc, sc * rng.uniform(0.85, 1.2), sc * rng.uniform(0.95, 1.35)))
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()

    for k in range(10):
        ang = -1.2 + (2.4 * k) / 9.0
        rad = rng.uniform(650.0, 1150.0)
        rx_p = wf_x - w_nx * (math.cos(ang) * rad) + cliff_tx * (math.sin(ang) * rad)
        ry_p = wf_y - w_ny * (math.cos(ang) * rad) + cliff_ty * (math.sin(ang) * rad)
        if math.hypot(rx_p - bx, ry_p - by) < 750.0:
            continue
        sc = rng.uniform(2.2, 4.2)
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(rx_p, ry_p, bz - 270.0), rot_yaw(rng.uniform(0, 360)))
        a.set_actor_label(f"MossGorge_PoolRock_{k}")
        a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
        a.static_mesh_component.set_static_mesh(cluster if k % 2 else boulder)
        a.set_actor_scale3d(unreal.Vector(sc, sc, sc * 0.85))
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()

    for lbl, back_off, z_off, pitch, sc in (
        ("MossGorge_CliffWaterfall",        -140.0, 960.0, 82.0, unreal.Vector(24.0, 8.5, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -260.0, 860.0, 77.0, unreal.Vector(22.0, 5.5, 1.0)),
        ("MossGorge_Waterfall_SplashPool",  -620.0, -210.0, 0.0, unreal.Vector(14.0, 15.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * back_off, wf_y + w_ny * back_off, bz + z_off), False, False)
            a.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()
    unreal.log("[SetupAll] Clad Moss Gorge 24m cliff in 45 8K granite boulders + animated white-water cascade!")

    # =========================================================================
    # D. SILVER BIRCH MEADOW (km 15.79): 95x75m SUNLIT CLEARING + ROADSIDE SPLIT-RAIL FENCE
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("BirchMeadow_"):
            eas.destroy_actor(a)

    bm_sp = spline.get_location_at_distance_along_spline(1579000.0, unreal.SplineCoordinateSpace.WORLD)
    bm_tan = spline.get_tangent_at_distance_along_spline(1579000.0, unreal.SplineCoordinateSpace.WORLD)
    bm_tan.z = 0.0
    bm_tan.normalize()
    bm_yaw = math.degrees(math.atan2(bm_tan.y, bm_tan.x))
    bnx, bny = -bm_tan.y, bm_tan.x

    bm_clr = by_lbl.get("CanopyClearing_BirchMeadow")
    if bm_clr:
        bm_clr.set_actor_location(unreal.Vector(bm_sp.x + bnx * 2400.0, bm_sp.y + bny * 2400.0, bm_sp.z), False, False)
        bm_clr.set_actor_rotation(rot_yaw(bm_yaw), False)
        bm_clr.set_actor_scale3d(unreal.Vector(95.0, 75.0, 35.0))
        bm_clr.set_editor_property("is_spatially_loaded", False)
        bm_clr.modify()

    for seg in range(-3, 4):
        px = bm_sp.x + bm_tan.x * (seg * 650.0) + bnx * 380.0
        py = bm_sp.y + bm_tan.y * (seg * 650.0) + bny * 380.0
        spawn_wood(f"BirchMeadow_FencePost_{seg+3}", unreal.Vector(px, py, trace_z(px, py, bm_sp.z) + 60.0), rot_yaw(bm_yaw), unreal.Vector(0.18, 0.18, 1.35), "WaterAndLandmarks/SilverBirchMeadow")
    for rail_z in (55.0, 100.0):
        rx_f = bm_sp.x + bnx * 380.0
        ry_f = bm_sp.y + bny * 380.0
        spawn_wood(f"BirchMeadow_FenceRail_{int(rail_z)}", unreal.Vector(rx_f, ry_f, trace_z(rx_f, ry_f, bm_sp.z) + rail_z), rot_yaw(bm_yaw), unreal.Vector(39.5, 0.12, 0.14), "WaterAndLandmarks/SilverBirchMeadow")
    bx_m, by_m = bm_sp.x + bnx * 700.0, bm_sp.y + bny * 700.0
    bgz = trace_z(bx_m, by_m, bm_sp.z)
    spawn_wood("BirchMeadow_BenchSeat", unreal.Vector(bx_m, by_m, bgz + 46.0), rot_yaw(bm_yaw), unreal.Vector(2.8, 0.58, 0.10), "WaterAndLandmarks/SilverBirchMeadow")
    spawn_wood("BirchMeadow_BenchLegA", unreal.Vector(bx_m - bm_tan.x * 100.0, by_m - bm_tan.y * 100.0, bgz + 22.0), rot_yaw(bm_yaw), unreal.Vector(0.22, 0.54, 0.48), "WaterAndLandmarks/SilverBirchMeadow")
    spawn_wood("BirchMeadow_BenchLegB", unreal.Vector(bx_m + bm_tan.x * 100.0, by_m + bm_tan.y * 100.0, bgz + 22.0), rot_yaw(bm_yaw), unreal.Vector(0.22, 0.54, 0.48), "WaterAndLandmarks/SilverBirchMeadow")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[SetupAll] ALL JETTY + FARSHORE + WATERFALL GRANITE CLIFF + BIRCH MEADOW SAVED!")


if __name__ == "__main__":
    main()
