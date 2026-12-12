import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))

BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
MOUND_PATH   = "/Game/Fab/Megascans/3D/Mossy_Mounds_tkwwacofa/Raw/tkwwacofa_tier_0/StaticMeshes/tkwwacofa_tier_0"
MLOG_PATH    = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
FLOG_PATH    = "/Game/Fab/Megascans/3D/Fallen_Log_rjjw2/Raw/rjjw2_tier_0/StaticMeshes/rjjw2_tier_0"
STUMP_PATH   = "/Game/Fab/Megascans/3D/Broken_Stump_rkswd/Raw/rkswd_tier_0/StaticMeshes/rkswd_tier_0"
TIMBER_MAT   = "/Game/Materials/M_WeatheredTimber"

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lib = unreal.WorldPartitionBlueprintLibrary

    # Load spline actor and landmark actors
    descs = lib.get_actor_descs()
    keep_guids = [
        d.guid for d in descs
        if any(k in str(d.label) for k in ("CyclingTrail", "Waldsee", "Tannensee", "MossGorge", "Forsthuette", "Bridge", "CreekWater", "Overlook", "Polish_"))
    ]
    lib.load_actors(keep_guids)

    # Remove any previous v2 polish actors so script is idempotent
    removed = 0
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Polish_v2_"):
            eas.destroy_actor(a)
            removed += 1

    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    with open(MANIFEST_PATH, "r") as f:
        manifest = json.load(f)

    # Sample road centerline every 15m for fast exact road clearance check
    total_len = spline.get_spline_length()
    road_pts = []
    d = 0.0
    while d < total_len:
        p = spline.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
        road_pts.append((p.x, p.y, p.z))
        d += 1500.0

    def min_dist_to_road_cm(x, y):
        best = 1e18
        for rx, ry, _ in road_pts:
            dx = x - rx
            dy = y - ry
            d2 = dx * dx + dy * dy
            if d2 < best:
                best = d2
        return math.sqrt(best)

    m_boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    m_cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
    m_mound   = unreal.EditorAssetLibrary.load_asset(MOUND_PATH)
    m_mlog    = unreal.EditorAssetLibrary.load_asset(MLOG_PATH)
    m_flog    = unreal.EditorAssetLibrary.load_asset(FLOG_PATH)
    m_stump   = unreal.EditorAssetLibrary.load_asset(STUMP_PATH)
    m_cube    = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    mat_timber = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT)

    rng = random.Random(4207)
    spawned = 0

    def spawn_prop(label, mesh, loc, rot, scale, mat=None):
        nonlocal spawned
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        a.set_actor_label(f"Polish_v2_{label}")
        smc = a.static_mesh_component
        smc.set_static_mesh(mesh)
        if mat is not None:
            smc.set_material(0, mat)
        a.set_actor_scale3d(scale)
        smc.set_collision_profile_name("NoCollision")
        a.modify()
        spawned += 1
        return a

    # 1. Waldsee & Tannensee organic shoreline boulders & logs
    lakes = [
        ("Waldsee",   220000.0, -105000.0,    0.0, 67800.0, 46200.0, 62),
        ("Tannensee", -310000.0, 132000.0, 3600.0, 27200.0, 20200.0, 30),
    ]
    for lname, cx, cy, wz, rx, ry, count in lakes:
        placed = 0
        for i in range(count):
            # Cluster angles naturally using slight sinusoidal bunching
            base_ang = (2.0 * math.pi * i) / count + rng.uniform(-0.07, 0.07)
            rad_mul = rng.uniform(0.95, 1.05)
            px = cx + math.cos(base_ang) * rx * rad_mul
            py = cy + math.sin(base_ang) * ry * rad_mul
            if min_dist_to_road_cm(px, py) < 700.0:  # >= 7.0 m from road center
                continue
            choice = rng.random()
            if choice < 0.55:
                mesh = m_boulder
                sc = rng.uniform(1.4, 3.6)
                pz = wz + rng.uniform(-55.0, 15.0)
            elif choice < 0.85:
                mesh = m_cluster
                sc = rng.uniform(1.8, 3.8)
                pz = wz + rng.uniform(-35.0, 20.0)
            else:
                mesh = m_mlog
                sc = rng.uniform(1.2, 2.2)
                pz = wz + rng.uniform(5.0, 40.0)
            rot = unreal.Rotator(rng.uniform(-6, 6), rng.uniform(0, 360), rng.uniform(-6, 6))
            spawn_prop(f"{lname}_Shore_{i:02d}", mesh, unreal.Vector(px, py, pz), rot, unreal.Vector(sc, sc * rng.uniform(0.85, 1.15), sc * rng.uniform(0.75, 1.1)))
            placed += 1
        unreal.log(f"[AlpinePolish] {lname}: placed {placed} shoreline boulders/logs")

    # 2. Moss Gorge 24m Cliff Waterfall dramatic rocky gorge framing & splash pool
    wf = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "MossGorge_CliffWaterfall"), None)
    if wf is not None:
        wloc = wf.get_actor_location()
        wrot = wf.get_actor_rotation()
        fwd = wrot.get_forward_vector()
        right = wrot.get_right_vector()
        # Left & right cliff flanks rising 24m
        for side in (-1.0, 1.0):
            for tier in range(4):
                lateral = side * (650.0 + tier * 160.0 + rng.uniform(-80, 80))
                z_off = -1000.0 + tier * 680.0
                back = -220.0 + rng.uniform(-120, 120)
                pos = wloc + right * lateral + fwd * back + unreal.Vector(0, 0, z_off)
                if min_dist_to_road_cm(pos.x, pos.y) < 650.0:
                    continue
                sc = rng.uniform(3.2, 5.8)
                spawn_prop(
                    f"Waterfall_Flank_{'L' if side < 0 else 'R'}_{tier}",
                    m_boulder,
                    pos,
                    unreal.Rotator(rng.uniform(-12, 12), rng.uniform(0, 360), rng.uniform(-12, 12)),
                    unreal.Vector(sc, sc * rng.uniform(0.8, 1.2), sc * rng.uniform(1.0, 1.4)),
                )
        # Splash-pool boulders at base
        for k in range(8):
            ang = -math.pi * 0.45 + (math.pi * 0.90) * (k / 7.0)
            rad = rng.uniform(550.0, 1050.0)
            pos = wloc + fwd * (math.cos(ang) * rad) + right * (math.sin(ang) * rad) + unreal.Vector(0, 0, -1180.0)
            if min_dist_to_road_cm(pos.x, pos.y) < 600.0:
                continue
            sc = rng.uniform(1.5, 3.0)
            spawn_prop(f"Waterfall_Pool_{k}", m_cluster if k % 2 else m_boulder, pos, unreal.Rotator(0, rng.uniform(0, 360), 0), unreal.Vector(sc, sc, sc * 0.85))
        unreal.log("[AlpinePolish] Framed MossGorge_CliffWaterfall with granite gorge & splash pool boulders")

    # 3. Anchor all 3 Creek Bridges with mossy bank boulders
    for b_idx, b_dist_m in enumerate((1958.0, 19105.0, 23242.0), start=1):
        loc = spline.get_location_at_distance_along_spline(b_dist_m * 100.0, unreal.SplineCoordinateSpace.WORLD)
        tan = spline.get_tangent_at_distance_along_spline(b_dist_m * 100.0, unreal.SplineCoordinateSpace.WORLD)
        tan.z = 0.0
        tan.normalize()
        right = unreal.Vector(-tan.y, tan.x, 0.0)
        for end in (-1.0, 1.0):
            for side in (-1.0, 1.0):
                pos = loc + tan * (end * 1100.0) + right * (side * 580.0) + unreal.Vector(0, 0, -140.0)
                if min_dist_to_road_cm(pos.x, pos.y) < 520.0:
                    continue
                sc = rng.uniform(1.4, 2.4)
                spawn_prop(
                    f"Bridge{b_idx}_Abutment_{int(end)}_{int(side)}",
                    m_boulder if (int(end + side) % 2 == 0) else m_cluster,
                    pos,
                    unreal.Rotator(rng.uniform(-8, 8), rng.uniform(0, 360), rng.uniform(-8, 8)),
                    unreal.Vector(sc, sc, sc * 0.85),
                )
    unreal.log("[AlpinePolish] Anchored all 3 timber bridges with bank boulders")

    # 4. Nebelwald Overlook (km 28.971) — scenic weathered timber bench & overlook boulders
    ov_loc = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    ov_tan = spline.get_tangent_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    ov_tan.z = 0.0
    ov_tan.normalize()
    ov_right = unreal.Vector(-ov_tan.y, ov_tan.x, 0.0)
    ov_yaw = math.degrees(math.atan2(ov_tan.y, ov_tan.x))
    bench_pos = ov_loc + ov_right * 680.0 + unreal.Vector(0, 0, 22.0)
    if min_dist_to_road_cm(bench_pos.x, bench_pos.y) >= 600.0:
        # Timber bench seat + 2 legs
        spawn_prop("Nebelwald_Bench_Seat", m_cube, bench_pos + unreal.Vector(0, 0, 24.0), unreal.Rotator(0, ov_yaw, 0), unreal.Vector(2.2, 0.52, 0.09), mat_timber)
        spawn_prop("Nebelwald_Bench_LegA", m_cube, bench_pos + ov_tan * -80.0, unreal.Rotator(0, ov_yaw, 0), unreal.Vector(0.18, 0.48, 0.48), mat_timber)
        spawn_prop("Nebelwald_Bench_LegB", m_cube, bench_pos + ov_tan * 80.0, unreal.Rotator(0, ov_yaw, 0), unreal.Vector(0.18, 0.48, 0.48), mat_timber)
        spawn_prop("Nebelwald_Overlook_RockA", m_boulder, bench_pos + ov_tan * 320.0 + ov_right * 180.0 + unreal.Vector(0, 0, -55.0), unreal.Rotator(0, 42, 0), unreal.Vector(2.2, 2.0, 1.5))
        spawn_prop("Nebelwald_Overlook_RockB", m_cluster, bench_pos + ov_tan * -280.0 + ov_right * 150.0 + unreal.Vector(0, 0, -40.0), unreal.Rotator(0, 165, 0), unreal.Vector(2.0, 1.8, 1.3))

    # 5. Forsthütte & Tannensee clearing (km 34.667) — rustic logs, stump & split-log bench
    fh_loc = spline.get_location_at_distance_along_spline(3466700.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan = spline.get_tangent_at_distance_along_spline(3466700.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan.z = 0.0
    fh_tan.normalize()
    fh_right = unreal.Vector(-fh_tan.y, fh_tan.x, 0.0)
    fh_yaw = math.degrees(math.atan2(fh_tan.y, fh_tan.x))
    fh_side = fh_loc + fh_right * 780.0
    if min_dist_to_road_cm(fh_side.x, fh_side.y) >= 620.0:
        spawn_prop("Forsthuette_Bench_Seat", m_cube, fh_side + unreal.Vector(0, 0, 42.0), unreal.Rotator(0, fh_yaw, 0), unreal.Vector(2.4, 0.55, 0.10), mat_timber)
        spawn_prop("Forsthuette_Bench_LegA", m_cube, fh_side + fh_tan * -85.0 + unreal.Vector(0, 0, 18.0), unreal.Rotator(0, fh_yaw, 0), unreal.Vector(0.20, 0.50, 0.45), mat_timber)
        spawn_prop("Forsthuette_Bench_LegB", m_cube, fh_side + fh_tan * 85.0 + unreal.Vector(0, 0, 18.0), unreal.Rotator(0, fh_yaw, 0), unreal.Vector(0.20, 0.50, 0.45), mat_timber)
        spawn_prop("Forsthuette_LogA", m_flog, fh_side + fh_tan * 380.0 + fh_right * 150.0 + unreal.Vector(0, 0, -10.0), unreal.Rotator(0, fh_yaw + 15, 0), unreal.Vector(1.5, 1.5, 1.5))
        spawn_prop("Forsthuette_Stump", m_stump, fh_side + fh_tan * -320.0 + fh_right * 200.0 + unreal.Vector(0, 0, -15.0), unreal.Rotator(0, 110, 0), unreal.Vector(1.6, 1.6, 1.6))

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log(f"[AlpinePolish] DONE: removed={removed}, spawned={spawned} Megascans/timber landmark props and saved!")

if __name__ == "__main__":
    main()
