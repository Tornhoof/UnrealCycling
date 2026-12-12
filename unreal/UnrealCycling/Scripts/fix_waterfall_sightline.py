import os
import json
import math
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    all_descs = lib.get_actor_descs()
    lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
    lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)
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
    wf_x = bx + w_nx * 2250.0 + tx * 650.0
    wf_y = by + w_ny * 2250.0 + ty * 650.0
    wf_yaw = math.degrees(math.atan2(-w_ny - ty * 0.40, -w_nx - tx * 0.40))

    # Position the 3-layer waterfall cascade right in the rocky amphitheater pocket (exact sweet spot from audit3 + slightly wider/richer)
    for lbl, back_off, z_off, pitch, sc in (
        ("MossGorge_CliffWaterfall",        -180.0, 960.0, 80.0, unreal.Vector(24.0, 9.2, 1.0)),
        ("MossGorge_Waterfall_CorePlume",   -240.0, 920.0, 78.0, unreal.Vector(23.0, 5.2, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -310.0, 860.0, 75.0, unreal.Vector(22.0, 6.4, 1.0)),
        ("MossGorge_Waterfall_SplashPool",  -660.0, -190.0, 0.0, unreal.Vector(14.0, 15.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * back_off, wf_y + w_ny * back_off, bz + z_off), False, False)
            a.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()

    # Exact 3D sightline cone check from rider cameras (km 23.20 .. 23.24) to waterfall face!
    # Remove/lower ONLY the MossGorge_CliffFill_* boulders that physically cross BETWEEN the road camera and the waterfall!
    # Keep ALL MossGorge_CliffFill_* boulders that sit BEHIND/RIGHT of the waterfall (which cover the bare brown dirt triangle)!
    cam_pts = [
        spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD) + unreal.Vector(0, 0, 165.0)
        for km in (23.21, 23.22, 23.235)
    ]
    wf_center = unreal.Vector(wf_x + w_nx * -220.0, wf_y + w_ny * -220.0, bz + 850.0)

    def dist_point_to_segment(p, a_pt, b_pt):
        ab = b_pt - a_pt
        ab2 = ab.x * ab.x + ab.y * ab.y + ab.z * ab.z
        if ab2 < 1e-3:
            return (p - a_pt).length(), 0.0
        t = ((p.x - a_pt.x) * ab.x + (p.y - a_pt.y) * ab.y + (p.z - a_pt.z) * ab.z) / ab2
        t_clamped = max(0.0, min(1.0, t))
        proj = unreal.Vector(a_pt.x + ab.x * t_clamped, a_pt.y + ab.y * t_clamped, a_pt.z + ab.z * t_clamped)
        return math.sqrt((p.x - proj.x) ** 2 + (p.y - proj.y) ** 2 + (p.z - proj.z) ** 2), t

    removed = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if not lbl.startswith("MossGorge_CliffFill_"):
            continue
        org, ext = a.get_actor_bounds(False)
        rad = max(ext.x, ext.y, ext.z) * 0.72
        blocks = False
        for cp in cam_pts:
            for z_t in (bz + 150.0, bz + 650.0, bz + 1250.0):
                tgt = unreal.Vector(wf_center.x, wf_center.y, z_t)
                d, t = dist_point_to_segment(org, cp, tgt)
                # Only block if boulder sits strictly IN FRONT of the waterfall (0.05 < t < 0.96)
                if 0.05 < t < 0.96 and d < rad + 180.0:
                    blocks = True
                    break
            if blocks:
                break
        if blocks:
            eas.destroy_actor(a)
            removed += 1

    unreal.log(f"[WaterfallSightline] Destroyed {removed} foreground MossGorge_CliffFill_* boulders blocking the camera->waterfall sightline (kept all back/right cliff boulders covering the dirt!)")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[WaterfallSightline] SAVED!")


if __name__ == "__main__":
    main()
