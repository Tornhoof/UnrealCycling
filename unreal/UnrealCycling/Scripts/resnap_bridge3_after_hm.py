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
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "TimberBridge_3", "CreekWater_3", "MossGorge", "SignV2_07", "LakeVistaClearing_Waterfall"
        ))
    ]
    lib.load_actors(to_load)

    all_non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_landscape_z(x, y, fallback_z):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 50000.0), unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, all_non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fallback_z

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    br3 = manifest["bridges"][2]
    gz3_direct = trace_landscape_z(br3["x_cm"], br3["y_cm"], br3["z_cm"])
    unreal.log(f"[ResnapB3] Direct landscape Z at Bridge 3 ({br3['x_cm']:.0f},{br3['y_cm']:.0f}) = {gz3_direct:.1f} cm (manifest={br3['z_cm']:.1f} cm)")

    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # Re-snap spline points to the freshly saved heightmap
    num_pts = spline.get_number_of_spline_points()
    for i in range(num_pts):
        p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_landscape_z(p.x, p.y, p.z)
        spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
    spline.update_spline()
    spline_actor.modify()

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    key3 = spline.find_input_key_closest_to_world_location(unreal.Vector(br3["x_cm"], br3["y_cm"], br3["z_cm"]))
    dist3 = spline.get_distance_along_spline_at_spline_input_key(key3)
    sp3 = spline.get_location_at_distance_along_spline(dist3, unreal.SplineCoordinateSpace.WORLD)
    # Bridge sits at clean manifest road height (~2402 cm) spanning the carved creek valley!
    gz3 = max(br3["z_cm"], gz3_direct) if gz3_direct < br3["z_cm"] + 300.0 else br3["z_cm"]
    tan3 = spline.get_tangent_at_distance_along_spline(dist3, unreal.SplineCoordinateSpace.WORLD)
    tan3_xy = unreal.Vector(tan3.x, tan3.y, 0.0)
    tan3_xy.normalize()
    yaw3 = math.degrees(math.atan2(tan3_xy.y, tan3_xy.x))
    nx3, ny3 = -tan3_xy.y, tan3_xy.x

    deck3 = by_lbl.get("TimberBridge_3_Deck")
    if deck3:
        deck3.set_actor_location(unreal.Vector(sp3.x, sp3.y, gz3 - 10.0), False, False)
        deck3.set_actor_rotation(rot_yaw(yaw3), False)
        deck3.modify()
    for side_lbl, sign in (("L", 1.0), ("R", -1.0)):
        rail = by_lbl.get(f"TimberBridge_3_Rail_{side_lbl}")
        if rail:
            rail.set_actor_location(unreal.Vector(sp3.x + nx3 * 255.0 * sign, sp3.y + ny3 * 255.0 * sign, gz3 + 85.0), False, False)
            rail.set_actor_rotation(rot_yaw(yaw3), False)
            rail.modify()
        for p_i, along in enumerate((-720.0, -240.0, 240.0, 720.0)):
            post = by_lbl.get(f"TimberBridge_3_Post_{side_lbl}_{p_i}")
            if post:
                px = sp3.x + tan3_xy.x * along + nx3 * 255.0 * sign
                py = sp3.y + tan3_xy.y * along + ny3 * 255.0 * sign
                post.set_actor_location(unreal.Vector(px, py, gz3 - 35.0), False, False)
                post.modify()
    cw3 = by_lbl.get(f"CreekWater_3_{br3['name'].replace(' ', '_')}")
    if cw3:
        cw3.set_actor_location(unreal.Vector(sp3.x, sp3.y, gz3 - 130.0), False, False)
        cw3.set_actor_rotation(rot_yaw(yaw3 + 90.0), False)
        cw3.modify()

    wfm = manifest["waterfall"]
    w_nx, w_ny = wfm["nx"], wfm["ny"]
    wf_x = sp3.x + w_nx * 2400.0 + tan3_xy.x * 800.0
    wf_y = sp3.y + w_ny * 2400.0 + tan3_xy.y * 800.0
    wf_face_yaw = math.degrees(math.atan2(-w_ny - tan3_xy.y * 0.45, -w_nx - tan3_xy.x * 0.45))

    for lbl, dx_m, dz_cm, pitch, sc in (
        ("MossGorge_CliffWaterfall",        0.0, 950.0, 82.0, unreal.Vector(22.0, 9.5, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -140.0, 850.0, 78.0, unreal.Vector(20.0, 6.5, 1.0)),
        ("MossGorge_Waterfall_SplashPool",  -550.0, -115.0, 0.0, unreal.Vector(14.0, 14.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * dx_m, wf_y + w_ny * dx_m, gz3 + dz_cm), False, False)
            a.set_actor_rotation(rot_yaw(wf_face_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log(f"[ResnapB3] Saved Bridge 3 + Waterfall at gz3={gz3:.1f} cm!")

if __name__ == "__main__":
    main()
