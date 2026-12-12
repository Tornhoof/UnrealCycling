import os
import json
import math
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
HM_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_heightmap_4033.png"))
LAKE_WATER_MAT_PATH = "/Game/Materials/v2/M_AlpineLakeWater"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    # Load Landscape + all landmarks, water, spline, signs
    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "Waldsee", "Tannensee", "TimberBridge", "CreekWater",
            "MossGorge", "Forsthuette", "SignV2", "CanopyClearing", "LakeVista"
        ))
    ]
    lib.load_actors(to_load)

    # 1. Re-import fixed heightmap (removes 16m dirt wall blocking road at Moss Gorge km 23.24!)
    ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
    landscape = next((a for a in eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
    if landscape:
        layers = ls_sub.get_edit_layer_names(landscape)
        base_layer = layers[0] if layers else unreal.Name("Layer")
        ls_sub.import_heightmap_from_file(landscape, base_layer, HM_PATH, True, False)
        landscape.modify()
        unreal.log(f"[AlpinePass2] Re-imported clean heightmap into Landscape layer '{base_layer}'")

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

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # Re-snap spline points to the newly imported clean heightmap (eliminates the km 23.24 spike!)
    num_pts = spline.get_number_of_spline_points()
    for i in range(num_pts):
        p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_landscape_z(p.x, p.y, p.z)
        spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
    spline.update_spline()
    spline_actor.modify()
    unreal.log(f"[AlpinePass2] Re-snapped {num_pts} spline points to clean heightmap")

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane.Plane")
    lake_mat = unreal.EditorAssetLibrary.load_asset(LAKE_WATER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)

    # 2. Apply photorealistic SingleLayerWater M_AlpineLakeWater to BOTH lakes!
    for lbl, wz in (("Waldsee_AlpineLake_Water", 85.0), ("Tannensee_ForestLake_Water", 3685.0)):
        a = by_lbl.get(lbl)
        if a:
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, wz), False, False)
            a.set_actor_rotation(rot_yaw(0.0), False)
            if lake_mat:
                a.static_mesh_component.set_material(0, lake_mat)
            a.modify()
            unreal.log(f"[AlpinePass2] Assigned SingleLayerWater M_AlpineLakeWater to {lbl} at Z={wz}")

    # 3. Fix Bridge 3 + Moss Gorge 24m Waterfall right beside Bridge 3 (clearly visible on approach!)
    br3 = manifest["bridges"][2]
    key3 = spline.find_input_key_closest_to_world_location(unreal.Vector(br3["x_cm"], br3["y_cm"], br3["z_cm"]))
    dist3 = spline.get_distance_along_spline_at_spline_input_key(key3)
    sp3 = spline.get_location_at_distance_along_spline(dist3, unreal.SplineCoordinateSpace.WORLD)
    gz3 = trace_landscape_z(sp3.x, sp3.y, sp3.z)
    tan3 = spline.get_tangent_at_distance_along_spline(dist3, unreal.SplineCoordinateSpace.WORLD)
    tan3_xy = unreal.Vector(tan3.x, tan3.y, 0.0)
    tan3_xy.normalize()
    yaw3 = math.degrees(math.atan2(tan3_xy.y, tan3_xy.x))
    pitch3 = math.degrees(math.atan2(tan3.z, max(1.0, math.hypot(tan3.x, tan3.y))))
    nx3, ny3 = -tan3_xy.y, tan3_xy.x

    # Bridge 3 flush at clean creek-crossing height (now ~2400cm instead of 4052cm!)
    deck3 = by_lbl.get("TimberBridge_3_Deck")
    if deck3:
        deck3.set_actor_location(unreal.Vector(sp3.x, sp3.y, gz3 - 10.0), False, False)
        deck3.set_actor_rotation(rot_yaw(yaw3, pitch_deg=pitch3), False)
        deck3.modify()
    for side_lbl, sign in (("L", 1.0), ("R", -1.0)):
        rail = by_lbl.get(f"TimberBridge_3_Rail_{side_lbl}")
        if rail:
            rail.set_actor_location(unreal.Vector(sp3.x + nx3 * 255.0 * sign, sp3.y + ny3 * 255.0 * sign, gz3 + 85.0), False, False)
            rail.set_actor_rotation(rot_yaw(yaw3, pitch_deg=pitch3), False)
            rail.modify()
        for p_i, along in enumerate((-720.0, -240.0, 240.0, 720.0)):
            post = by_lbl.get(f"TimberBridge_3_Post_{side_lbl}_{p_i}")
            if post:
                px = sp3.x + tan3_xy.x * along + nx3 * 255.0 * sign
                py = sp3.y + tan3_xy.y * along + ny3 * 255.0 * sign
                pz = gz3 + math.tan(math.radians(pitch3)) * along - 35.0
                post.set_actor_location(unreal.Vector(px, py, pz), False, False)
                post.modify()
    cw3 = by_lbl.get(f"CreekWater_3_{br3['name'].replace(' ', '_')}")
    if cw3:
        cw3.set_actor_location(unreal.Vector(sp3.x, sp3.y, gz3 - 130.0), False, False)
        cw3.set_actor_rotation(rot_yaw(yaw3 + 90.0), False)
        cw3.modify()

    # Place 24m animated foaming white-water cascade right in front of the cliff face, facing toward the road & rider!
    # Look for which side has the +24m cliff (+nx3 vs -nx3)
    wfm = manifest["waterfall"]
    w_nx, w_ny = wfm["nx"], wfm["ny"]
    # Position waterfall 24m off-road on cliff side (cliff rises 12..44m off-road!), angled toward approaching rider
    wf_x = sp3.x + w_nx * 2400.0 + tan3_xy.x * 600.0
    wf_y = sp3.y + w_ny * 2400.0 + tan3_xy.y * 600.0
    wf_face_yaw = math.degrees(math.atan2(-w_ny - tan3_xy.y * 0.45, -w_nx - tan3_xy.x * 0.45))

    wf = by_lbl.get("MossGorge_CliffWaterfall")
    if wf:
        wf.set_actor_location(unreal.Vector(wf_x, wf_y, gz3 + 950.0), False, False)
        wf.set_actor_rotation(rot_yaw(wf_face_yaw, pitch_deg=82.0, roll_deg=0.0), False)
        wf.set_actor_scale3d(unreal.Vector(22.0, 9.0, 1.0))
        if wf_mat:
            wf.static_mesh_component.set_material(0, wf_mat)
        wf.modify()

    wf2 = by_lbl.get("MossGorge_Waterfall_FoamCurtain")
    if wf2:
        wf2.set_actor_location(unreal.Vector(wf_x - w_nx * 140.0, wf_y - w_ny * 140.0, gz3 + 850.0), False, False)
        wf2.set_actor_rotation(rot_yaw(wf_face_yaw, pitch_deg=78.0, roll_deg=0.0), False)
        wf2.set_actor_scale3d(unreal.Vector(20.0, 6.0, 1.0))
        if wf_mat:
            wf2.static_mesh_component.set_material(0, wf_mat)
        wf2.modify()

    pool = by_lbl.get("MossGorge_Waterfall_SplashPool")
    if pool:
        pool.set_actor_location(unreal.Vector(wf_x - w_nx * 550.0, wf_y - w_ny * 550.0, gz3 - 115.0), False, False)
        pool.set_actor_rotation(rot_yaw(wf_face_yaw), False)
        pool.set_actor_scale3d(unreal.Vector(14.0, 14.0, 1.0))
        if wf_mat:
            pool.static_mesh_component.set_material(0, wf_mat)
        pool.modify()

    # Add a clearing mask right in front of the waterfall so trees never block the view of the cascade!
    wf_clr = by_lbl.get("LakeVistaClearing_Waterfall")
    if not wf_clr:
        wf_clr = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wf_x - w_nx * 900.0, wf_y - w_ny * 900.0, gz3 + 400.0), rot_yaw(wf_face_yaw))
        wf_clr.set_actor_label("LakeVistaClearing_Waterfall")
        wf_clr.set_folder_path("WaterAndLandmarks")
        wf_clr.static_mesh_component.set_static_mesh(cube)
        wf_clr.static_mesh_component.set_collision_profile_name("NoCollision")
        wf_clr.static_mesh_component.set_cast_shadow(False)
        wf_clr.static_mesh_component.set_visibility(False, True)
        wf_clr.static_mesh_component.set_hidden_in_game(True, True)
        wf_clr.set_actor_hidden_in_game(True)
        wf_clr.tags = [unreal.Name("CanopyClearingMask")]
        wf_clr.set_editor_property("is_spatially_loaded", False)
    wf_clr.set_actor_scale3d(unreal.Vector(42.0, 42.0, 35.0))
    wf_clr.modify()
    unreal.log(f"[AlpinePass2] Fixed Bridge 3 & MossGorge Waterfall at clean gz={gz3:.0f} cm (was 4052 cm!)")

    # 4. Pull Waldsee LakeVistaClearing masks closer to road (32m from centerline) so zero foreground shrubs block the lake!
    for vname, km in (
        ("Waldsee_South", 7.00), ("Waldsee_JettyBay", 7.75), ("Waldsee_EastShore", 8.35),
        ("Waldsee_NorthBay", 9.00), ("Waldsee_WestView", 9.55),
    ):
        a = by_lbl.get(f"LakeVistaClearing_{vname}")
        if a:
            sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            vx, vy = 220000.0 - sp.x, -105000.0 - sp.y
            vlen = max(1.0, math.hypot(vx, vy))
            ux, uy = vx / vlen, vy / vlen
            a.set_actor_location(unreal.Vector(sp.x + ux * 3600.0, sp.y + uy * 3600.0, sp.z), False, False)
            a.set_actor_scale3d(unreal.Vector(165.0, 120.0, 30.0))
            a.modify()

    # 5. Make Forsthütte unmistakable right at km 34.66 (6.2m off road on the Tannensee side + wide clearing!)
    fh_sp = spline.get_location_at_distance_along_spline(3466700.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan = spline.get_tangent_at_distance_along_spline(3466700.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan.z = 0.0
    fh_tan.normalize()
    f_yaw = math.degrees(math.atan2(fh_tan.y, fh_tan.x))
    # Point toward Tannensee (-310000, 132000) so cabin sits on the Tannensee lakeside of the trail!
    to_lake = unreal.Vector(-310000.0 - fh_sp.x, 132000.0 - fh_sp.y, 0.0)
    fn = unreal.Vector(-fh_tan.y, fh_tan.x, 0.0)
    if (fn.x * to_lake.x + fn.y * to_lake.y) < 0:
        fn = unreal.Vector(-fn.x, -fn.y, 0.0)
    hx, hy = fh_sp.x + fn.x * 680.0, fh_sp.y + fn.y * 680.0
    fz = trace_landscape_z(hx, hy, fh_sp.z)

    for name, off, sc, pitch in (
        ("Forsthuette_Floor",    unreal.Vector(0, 0, 12.0),                     unreal.Vector(6.2, 4.4, 0.25),  0.0),
        ("Forsthuette_BackWall", unreal.Vector(fn.x * 200.0, fn.y * 200.0, 165.0), unreal.Vector(6.0, 0.25, 3.1), 0.0),
        ("Forsthuette_Roof",     unreal.Vector(0, 0, 335.0),                    unreal.Vector(7.0, 5.4, 0.26), 12.0),
    ):
        a = by_lbl.get(name)
        if a:
            a.set_actor_location(unreal.Vector(hx + off.x, hy + off.y, fz + off.z), False, False)
            a.set_actor_rotation(rot_yaw(f_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            a.modify()
    for pi, (along, across) in enumerate(((-280.0, -195.0), (280.0, -195.0), (-280.0, 195.0), (280.0, 195.0))):
        post = by_lbl.get(f"Forsthuette_Post_{pi}")
        if post:
            px = hx + fh_tan.x * along + fn.x * across
            py = hy + fh_tan.y * along + fn.y * across
            post.set_actor_location(unreal.Vector(px, py, fz + 165.0), False, False)
            post.set_actor_rotation(rot_yaw(f_yaw), False)
            post.set_actor_scale3d(unreal.Vector(0.28, 0.28, 3.3))
            post.modify()

    # Expand CanopyClearing_Forsthuette to 48m right around cabin & toward Tannensee
    fh_clr = by_lbl.get("CanopyClearing_Forsthuette")
    if fh_clr:
        fh_clr.set_actor_location(unreal.Vector(hx + fn.x * 1200.0, hy + fn.y * 1200.0, fz), False, False)
        fh_clr.set_actor_scale3d(unreal.Vector(55.0, 55.0, 30.0))
        fh_clr.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[AlpinePass2] ALL PASS-2 POLISH SAVED!")


if __name__ == "__main__":
    main()
