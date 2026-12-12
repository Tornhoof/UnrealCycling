import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    descs = lib.get_actor_descs()
    lib.load_actors([d.guid for d in descs if not str(d.label).startswith("PCG_v2_")])

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}

    # 1. CRITICAL: Mark CyclingTrailLoop as is_spatially_loaded = False so PCG ALWAYS sees the road spline on every tile!
    trail = by_lbl.get("CyclingTrailLoop")
    if trail:
        trail.set_editor_property("is_spatially_loaded", False)
        if unreal.Name("CyclingTrail") not in list(trail.tags):
            tags = list(trail.tags)
            tags.append(unreal.Name("CyclingTrail"))
            trail.tags = tags
        trail.modify()
        unreal.log("[Audit2Fix] Set CyclingTrailLoop is_spatially_loaded=False (always loaded for PCG!)")

    # 2. Mark ALL CanopyClearingMask & CreekWaterMask actors as is_spatially_loaded=False AND expand road-edge overlap!
    clr_count = 0
    for a in eas.get_all_level_actors():
        tags = [str(t) for t in a.tags]
        if "CanopyClearingMask" in tags or "CreekWaterMask" in tags:
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()
            clr_count += 1
    unreal.log(f"[Audit2Fix] Ensured {clr_count} CanopyClearingMask/CreekWaterMask actors are is_spatially_loaded=False")

    # Pull all vista clearings 10m closer across the road verge so ZERO roadside shrubs block sightlines!
    spline = trail.get_component_by_class(unreal.SplineComponent)
    def pull_clearing_across_road(lbl, km, tx, ty, width_m, depth_m):
        a = by_lbl.get(lbl)
        if not a:
            return
        sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        vx, vy = tx - sp.x, ty - sp.y
        vlen = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / vlen, vy / vlen
        yaw = math.degrees(math.atan2(uy, ux))
        # Near edge starts at -8m (across the road!) so roadside shrubs on the vista side are 100% cleared!
        center_dist = (-8.0 + depth_m * 0.5) * 100.0
        a.set_actor_location(unreal.Vector(sp.x + ux * center_dist, sp.y + uy * center_dist, sp.z + 500.0), False, False)
        a.set_actor_rotation(rot_yaw(yaw), False)
        a.set_actor_scale3d(unreal.Vector(depth_m, width_m, 70.0))
        a.modify()

    pull_clearing_across_road("LakeVistaClearing_Waldsee_693",       6.93,  220000.0, -105000.0, 200.0, 160.0)
    pull_clearing_across_road("LakeVistaClearing_Waldsee_South",     7.20,  220000.0, -105000.0, 200.0, 160.0)
    pull_clearing_across_road("LakeVistaClearing_Waldsee_JettyBay",  7.87,  220000.0, -105000.0, 210.0, 170.0)
    pull_clearing_across_road("LakeVistaClearing_Waldsee_EastShore", 8.40,  220000.0, -105000.0, 200.0, 160.0)
    pull_clearing_across_road("LakeVistaClearing_Waldsee_NorthBay",  9.00,  220000.0, -105000.0, 200.0, 160.0)
    pull_clearing_across_road("LakeVistaClearing_Waldsee_WestView",  9.50,  220000.0, -105000.0, 220.0, 180.0)
    pull_clearing_across_road("CanopyClearing_BirchMeadow",         15.79,  -25000.0,   20000.0, 130.0, 240.0)
    pull_clearing_across_road("LakeVistaClearing_NebelwaldValley",  28.97,  -25000.0,   20000.0, 260.0, 340.0)
    pull_clearing_across_road("CanopyClearing_Forsthuette",         34.66, -310000.0,  132000.0, 150.0, 200.0)
    pull_clearing_across_road("LakeVistaClearing_Tannensee_Shore",  34.45, -310000.0,  132000.0, 150.0, 180.0)

    # 3. Tone down Forsthütte lantern from blown-out 1800 -> warm subtle 85 candela!
    lgt = by_lbl.get("Forsthuette_WarmLantern")
    if lgt:
        lgt.point_light_component.set_intensity(85.0)
        lgt.point_light_component.set_attenuation_radius(900.0)
        lgt.modify()
        unreal.log("[Audit2Fix] Softened Forsthuette_WarmLantern intensity to 85 (natural warm timber look)")

    # 4. Add 6 extra mossy granite boulders on the far-right flank of Moss Gorge Waterfall to cover that exposed slope edge!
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
    boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
    rng = random.Random(777)
    for k in range(6):
        lbl = f"MossGorge_CliffRock_ExtraR_{k}"
        if lbl in by_lbl:
            eas.destroy_actor(by_lbl[lbl])
        along = -2100.0 - k * 320.0
        z_pos = bz + (k % 3) * 650.0 + 150.0
        rx_p = wf_x + cliff_tx * along + w_nx * (180.0 + (k % 3) * 160.0)
        ry_p = wf_y + cliff_ty * along + w_ny * (180.0 + (k % 3) * 160.0)
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(rx_p, ry_p, z_pos), rot_yaw(rng.uniform(0, 360), rng.uniform(-15, 15), rng.uniform(-15, 15)))
        a.set_actor_label(lbl)
        a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
        a.static_mesh_component.set_static_mesh(boulder)
        sc = rng.uniform(6.5, 10.0)
        a.set_actor_scale3d(unreal.Vector(sc, sc * 1.1, sc * 1.25))
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()

    # Re-assign upgraded M_AlpineWaterfall material to all 3 waterfall planes
    wf_mat = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/M_AlpineWaterfall")
    for lbl in ("MossGorge_CliffWaterfall", "MossGorge_Waterfall_FoamCurtain", "MossGorge_Waterfall_SplashPool"):
        a = by_lbl.get(lbl)
        if a and wf_mat:
            a.static_mesh_component.set_material(0, wf_mat)
            a.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[Audit2Fix] ALL AUDIT-2 CATCHES FIXED & SAVED!")


if __name__ == "__main__":
    main()
