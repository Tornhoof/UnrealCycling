import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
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
            world, unreal.Vector(x, y, 60000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)
    boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane.Plane")
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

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

    # Clean up previous lower-tier / patch actors
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("MossGorge_SlopePatch_") or a.get_actor_label().startswith("MossGorge_Waterfall_Lower"):
            eas.destroy_actor(a)

    # Compute camera vector at km 23.22 so we place low-profile slope-hugging boulders STRICTLY to the RIGHT
    # of the waterfall line (plugging that exact bare orange slope triangle without touching the waterfall view!)
    cam_p = spline.get_location_at_distance_along_spline(2322000.0, unreal.SplineCoordinateSpace.WORLD)
    to_wf = unreal.Vector(wf_x - cam_p.x, wf_y - cam_p.y, 0.0)
    to_wf.normalize()
    cam_right = unreal.Vector(-to_wf.y, to_wf.x, 0.0)  # +right on screen!

    # Plug the exact bare brown-orange slope triangle (to the RIGHT of waterfall center from camera POV, low-to-mid height)
    rng = random.Random(9001)
    idx = 0
    for r_off in (260.0, 580.0, 920.0, 1260.0):
        for d_off in (-520.0, -180.0, 140.0):
            px = wf_x + cam_right.x * r_off + to_wf.x * d_off
            py = wf_y + cam_right.y * r_off + to_wf.y * d_off
            gz = trace_z(px, py, bz)
            # Seat tightly INTO the slope (gz - 55cm) at moderate scale so it clads the orange dirt completely
            # without rising up into the waterfall chute!
            sc = rng.uniform(3.8, 5.4)
            a = eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(px, py, gz - 30.0),
                rot_yaw(rng.uniform(0, 360), rng.uniform(-16, 16), rng.uniform(-16, 16)),
            )
            a.set_actor_label(f"MossGorge_SlopePatch_{idx:02d}")
            a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
            a.static_mesh_component.set_static_mesh(boulder if idx % 2 == 0 else cluster)
            a.set_actor_scale3d(unreal.Vector(sc, sc * rng.uniform(0.85, 1.15), sc * 0.72))
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()
            idx += 1

    # Add a gorgeous 2nd-tier LOWER WATERFALL CASCADE tumbling right over the middle boulder into the rocky splash pool!
    for lbl, r_off, d_off, z_off, pitch, sc in (
        ("MossGorge_Waterfall_LowerA", -40.0, -560.0, 410.0, 62.0, unreal.Vector(13.5, 6.2, 1.0)),
        ("MossGorge_Waterfall_LowerB",  40.0, -640.0, 310.0, 56.0, unreal.Vector(11.0, 4.6, 1.0)),
    ):
        a = eas.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(wf_x + cam_right.x * r_off + to_wf.x * d_off, wf_y + cam_right.y * r_off + to_wf.y * d_off, bz + z_off),
            rot_yaw(wf_yaw, pitch_deg=pitch),
        )
        a.set_actor_label(lbl)
        a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
        a.static_mesh_component.set_static_mesh(plane_mesh)
        if wf_mat:
            a.static_mesh_component.set_material(0, wf_mat)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()

    unreal.log(f"[WaterfallPerf] Placed {idx} low-profile mossy granite slope patch boulders + 2-tier cascading lower waterfall!")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[WaterfallPerf] SAVED!")


if __name__ == "__main__":
    main()
