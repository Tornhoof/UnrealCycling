import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
MLOG_PATH = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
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

    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "MossGorge", "Polish_v2_Waterfall", "BirchMeadow_", "CanopyClearing_BirchMeadow"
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

    boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
    mlog = unreal.EditorAssetLibrary.load_asset(MLOG_PATH)
    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    # =========================================================================
    # 1. CLAD ENTIRE MOSS GORGE 24m WATERFALL CLIFF IN 8K MEGASCANS GRANITE BOULDERS!
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Polish_v2_Waterfall_") or lbl.startswith("MossGorge_CliffRock_"):
            eas.destroy_actor(a)

    br3 = manifest["bridges"][2]
    wfm = manifest["waterfall"]
    bx, by, bz = br3["x_cm"], br3["y_cm"], br3["z_cm"]
    tx, ty = br3["tx"], br3["ty"]
    tlen = max(1e-6, math.hypot(tx, ty))
    tx, ty = tx / tlen, ty / tlen
    w_nx, w_ny = wfm["nx"], wfm["ny"]
    # Vector along the cliff face (perpendicular to w_n)
    cliff_tx, cliff_ty = -w_ny, w_nx

    # Waterfall face center: 22m off-road on cliff side, angled toward approaching rider
    wf_x = bx + w_nx * 2250.0 + tx * 650.0
    wf_y = by + w_ny * 2250.0 + ty * 650.0
    wf_yaw = math.degrees(math.atan2(-w_ny - ty * 0.40, -w_nx - tx * 0.40))

    rng = random.Random(2324)
    rock_count = 0

    def spawn_rock(lbl, mesh, pos, rot, sc):
        nonlocal rock_count
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, pos, rot)
        a.set_actor_label(lbl)
        a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
        a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()
        rock_count += 1

    # Wall of 30 huge overlapping 8K mossy granite boulders (6 columns x 5 height tiers) completely covering the 24m cliff!
    for col in range(-3, 4):
        along = col * 620.0 + rng.uniform(-140.0, 140.0)
        for tier in range(5):
            # Step back slightly as cliff rises so it forms a natural jagged granite cliff wall
            depth_back = 280.0 + tier * 180.0 + (0.0 if abs(col) <= 1 else -180.0) + rng.uniform(-90.0, 90.0)
            z_pos = (bz - 350.0) + tier * 560.0 + rng.uniform(-80.0, 80.0)
            rx = wf_x + cliff_tx * along + w_nx * depth_back
            ry = wf_y + cliff_ty * along + w_ny * depth_back
            sc = rng.uniform(5.2, 8.8) if abs(col) <= 2 else rng.uniform(6.5, 10.5)
            spawn_rock(
                f"MossGorge_CliffRock_{col+3}_{tier}",
                boulder,
                unreal.Vector(rx, ry, z_pos),
                rot_yaw(rng.uniform(0, 360), rng.uniform(-18, 18), rng.uniform(-18, 18)),
                unreal.Vector(sc, sc * rng.uniform(0.85, 1.2), sc * rng.uniform(0.95, 1.35)),
            )

    # Plunge-pool granite boulders at base of waterfall (creek level bz - 280cm)
    for k in range(10):
        ang = -1.2 + (2.4 * k) / 9.0
        rad = rng.uniform(650.0, 1150.0)
        rx = wf_x - w_nx * (math.cos(ang) * rad) + cliff_tx * (math.sin(ang) * rad)
        ry = wf_y - w_ny * (math.cos(ang) * rad) + cliff_ty * (math.sin(ang) * rad)
        # Keep >= 6m clear of road centerline
        if math.hypot(rx - bx, ry - by) < 750.0:
            continue
        sc = rng.uniform(2.2, 4.2)
        spawn_rock(
            f"MossGorge_PoolRock_{k}",
            cluster if k % 2 else boulder,
            unreal.Vector(rx, ry, bz - 270.0),
            rot_yaw(rng.uniform(0, 360), rng.uniform(-8, 8), rng.uniform(-8, 8)),
            unreal.Vector(sc, sc, sc * 0.85),
        )

    # Position the 2-layer foaming white-water cascade cleanly in front of the granite rock wall!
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

    unreal.log(f"[WaterfallBirch] Clad Moss Gorge 24m cliff with {rock_count} 8K granite boulders + 2-layer foaming cascade!")

    # =========================================================================
    # 2. MAKE SILVER BIRCH MEADOW (km 15.79) AN UNMISTAKABLE SUNLIT BIRCH GLADE!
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

    # Expand CanopyClearing_BirchMeadow to a wide 95 x 75m sunlit meadow clearing offset onto the meadow side!
    bm_clr = by_lbl.get("CanopyClearing_BirchMeadow")
    if bm_clr:
        bm_clr.set_actor_location(unreal.Vector(bm_sp.x + bnx * 2400.0, bm_sp.y + bny * 2400.0, bm_sp.z), False, False)
        bm_clr.set_actor_rotation(rot_yaw(bm_yaw), False)
        bm_clr.set_actor_scale3d(unreal.Vector(95.0, 75.0, 35.0))
        bm_clr.set_editor_property("is_spatially_loaded", False)
        bm_clr.modify()

    def spawn_bm(lbl, mesh, loc, rot, sc, mat=None):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        a.set_actor_label(f"BirchMeadow_{lbl}")
        a.set_folder_path("WaterAndLandmarks/SilverBirchMeadow")
        a.static_mesh_component.set_static_mesh(mesh)
        if mat:
            a.static_mesh_component.set_material(0, mat)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()

    # Dark-oak split-rail Alpine pasture fence RIGHT ALONG the gravel verge (3.8m from centerline, 42m long!)
    for seg in range(-3, 4):
        px = bm_sp.x + bm_tan.x * (seg * 650.0) + bnx * 380.0
        py = bm_sp.y + bm_tan.y * (seg * 650.0) + bny * 380.0
        pgz = trace_z(px, py, bm_sp.z)
        spawn_bm(f"FencePost_{seg+3}", cube, unreal.Vector(px, py, pgz + 60.0), rot_yaw(bm_yaw), unreal.Vector(0.18, 0.18, 1.35), timber_mat)

    for rail_z in (55.0, 100.0):
        rx = bm_sp.x + bnx * 380.0
        ry = bm_sp.y + bny * 380.0
        rgz = trace_z(rx, ry, bm_sp.z)
        spawn_bm(f"FenceRail_{int(rail_z)}", cube, unreal.Vector(rx, ry, rgz + rail_z), rot_yaw(bm_yaw), unreal.Vector(39.5, 0.12, 0.14), timber_mat)

    # Rustic timber rest bench + mossy logs right inside the sunlit meadow clearing!
    bx_m, by_m = bm_sp.x + bnx * 700.0, bm_sp.y + bny * 700.0
    bgz = trace_z(bx_m, by_m, bm_sp.z)
    spawn_bm("BenchSeat", cube, unreal.Vector(bx_m, by_m, bgz + 46.0), rot_yaw(bm_yaw), unreal.Vector(2.8, 0.58, 0.10), timber_mat)
    spawn_bm("BenchLegA", cube, unreal.Vector(bx_m - bm_tan.x * 100.0, by_m - bm_tan.y * 100.0, bgz + 22.0), rot_yaw(bm_yaw), unreal.Vector(0.22, 0.54, 0.48), timber_mat)
    spawn_bm("BenchLegB", cube, unreal.Vector(bx_m + bm_tan.x * 100.0, by_m + bm_tan.y * 100.0, bgz + 22.0), rot_yaw(bm_yaw), unreal.Vector(0.22, 0.54, 0.48), timber_mat)
    if mlog:
        lx, ly = bm_sp.x + bm_tan.x * 900.0 + bnx * 1050.0, bm_sp.y + bm_tan.y * 900.0 + bny * 1050.0
        spawn_bm("MossyLog", mlog, unreal.Vector(lx, ly, trace_z(lx, ly, bgz) - 8.0), rot_yaw(bm_yaw + 25.0), unreal.Vector(2.0, 2.0, 2.0))

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[WaterfallBirch] Upgraded Silver Birch Meadow (95x75m sunlit clearing + roadside split-rail fence & bench) and saved!")


if __name__ == "__main__":
    main()
