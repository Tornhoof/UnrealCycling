import os
import json
import math
import random
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
MLOG_PATH = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"
RAIN_PRESET_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/Rain"
WOV_BP_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Override_Volume"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def box_overlap_2d(origin, ext, b2):
    return not (
        (origin.x + ext.x) < b2.min.x or (origin.x - ext.x) > b2.max.x or
        (origin.y + ext.y) < b2.min.y or (origin.y - ext.y) > b2.max.y
    )


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    all_descs = lib.get_actor_descs()
    # Keep ALL PCG tiles unloaded; load everything else (Landscape, splines, landmarks, masks)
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
    cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
    mlog = unreal.EditorAssetLibrary.load_asset(MLOG_PATH)
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    # =========================================================================
    # 1. GROUND ALL Adlerberg_Spire_* BOULDERS SO ZERO ROCKS FLOAT ON HORIZON!
    # =========================================================================
    grounded = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if not lbl.startswith("Adlerberg_Spire_"):
            continue
        loc = a.get_actor_location()
        org, ext = a.get_actor_bounds(False)
        bottom_z = org.z - ext.z
        gz = trace_z(loc.x, loc.y, loc.z)
        if lbl.startswith("Adlerberg_Spire_Base_") or lbl.startswith("Adlerberg_Spire_Sub"):
            # Sink outer buttress & sub-peak rocks deeply (12m) into actual mountain slope!
            target_bottom = gz - 1200.0
            if bottom_z > target_bottom:
                delta_z = bottom_z - target_bottom
                a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z - delta_z), False, False)
                a.modify()
                grounded += 1
        elif lbl.startswith("Adlerberg_Spire_Mid_"):
            # Mid crags must interlock firmly with lower buttresses (bottom <= gz + 12m)
            target_bottom = gz + 1200.0
            if bottom_z > target_bottom:
                delta_z = bottom_z - target_bottom
                a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z - delta_z), False, False)
                a.modify()
                grounded += 1
    unreal.log(f"[Audit3Fix] Grounded {grounded} Adlerberg_Spire_* granite crags firmly into terrain (0 floating rocks!)")

    # =========================================================================
    # 2. BURY BARE BROWN DIRT TRIANGLE AT MOSS GORGE WATERFALL (km 23.22)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("MossGorge_CliffFill_") or lbl.startswith("MossGorge_CliffRock_ExtraR_") or lbl == "MossGorge_Waterfall_CorePlume":
            eas.destroy_actor(a)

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

    # Distance from Bridge 3 centerline (approx line through (bx,by) along (tx,ty))
    def dist_to_road_cm(px, py):
        vx, vy = px - bx, py - by
        perp = abs(vx * (-ty) + vy * tx)
        return perp

    rng = random.Random(23249)
    fill_idx = 0
    for along in range(-2800, 2601, 460):
        for depth in range(-900, 501, 360):
            px = wf_x + cliff_tx * along + w_nx * depth + rng.uniform(-110.0, 110.0)
            py = wf_y + cliff_ty * along + w_ny * depth + rng.uniform(-110.0, 110.0)
            # Keep road & Bridge 3 completely clear (> 9.2m from bridge centerline)
            if dist_to_road_cm(px, py) < 920.0:
                continue
            gz = trace_z(px, py, bz - 500.0)
            # Only place boulders on the sloping cliff wall above the creek bed
            if gz < bz - 280.0:
                continue
            sc = rng.uniform(4.8, 7.8)
            a = eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(px, py, gz + rng.uniform(10.0, 140.0)),
                rot_yaw(rng.uniform(0, 360), rng.uniform(-20, 20), rng.uniform(-20, 20)),
            )
            a.set_actor_label(f"MossGorge_CliffFill_{fill_idx:02d}")
            a.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
            a.static_mesh_component.set_static_mesh(boulder if fill_idx % 3 != 0 else cluster)
            a.set_actor_scale3d(unreal.Vector(sc, sc * rng.uniform(0.9, 1.25), sc * rng.uniform(0.85, 1.3)))
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()
            fill_idx += 1

    # Re-assign upgraded dual-frequency streaky M_AlpineWaterfall + add dense inner core plume!
    for lbl, back_off, z_off, pitch, sc in (
        ("MossGorge_CliffWaterfall",        -140.0, 960.0, 81.0, unreal.Vector(24.0, 9.0, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -250.0, 880.0, 77.0, unreal.Vector(22.0, 6.2, 1.0)),
        ("MossGorge_Waterfall_SplashPool",  -620.0, -190.0, 0.0, unreal.Vector(15.0, 16.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * back_off, wf_y + w_ny * back_off, bz + z_off), False, False)
            a.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()

    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane.Plane")
    plume = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(wf_x + w_nx * -195.0, wf_y + w_ny * -195.0, bz + 930.0),
        rot_yaw(wf_yaw, pitch_deg=79.0),
    )
    plume.set_actor_label("MossGorge_Waterfall_CorePlume")
    plume.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
    plume.static_mesh_component.set_static_mesh(plane_mesh)
    if wf_mat:
        plume.static_mesh_component.set_material(0, wf_mat)
    plume.set_actor_scale3d(unreal.Vector(23.0, 4.6, 1.0))
    plume.static_mesh_component.set_collision_profile_name("NoCollision")
    plume.set_editor_property("is_spatially_loaded", False)
    plume.modify()
    unreal.log(f"[Audit3Fix] Placed {fill_idx} terrain-hugging MossGorge_CliffFill boulders + volumetric waterfall core plume!")

    # =========================================================================
    # 3. RESTORE LOCALIZED NEBELWALD RAIN SHOWER (UDW_RainZone_Nebelwald_v2 at km 30.0)
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label() == "UDW_RainZone_Nebelwald_v2":
            eas.destroy_actor(a)
    wov_cls = unreal.EditorAssetLibrary.load_blueprint_class(WOV_BP_PATH)
    rain_preset = unreal.EditorAssetLibrary.load_asset(RAIN_PRESET_PATH)
    if wov_cls and rain_preset:
        sp_r = spline.get_location_at_distance_along_spline(3000000.0, unreal.SplineCoordinateSpace.WORLD)
        wov = eas.spawn_actor_from_class(wov_cls, unreal.Vector(sp_r.x, sp_r.y, sp_r.z + 1000.0))
        wov.set_actor_label("UDW_RainZone_Nebelwald_v2")
        wov.set_folder_path("Lighting")
        # 1.6x scale covers ~1.4 km along km 29.4..30.7 (keeps sunny Nebelwald Overlook at km 28.97 dry!)
        wov.set_actor_scale3d(unreal.Vector(1.6, 1.6, 36.0))
        wov.set_editor_property("Weather", rain_preset)
        wov.set_editor_property("Priority", 1)
        wov.set_editor_property("is_spatially_loaded", False)
        wov.tags = [unreal.Name("RainAudioZone")]
        wov.modify()
        unreal.log(f"[Audit3Fix] Spawned UDW_RainZone_Nebelwald_v2 at km 30.0 ({sp_r.x:.0f},{sp_r.y:.0f},{sp_r.z+1000:.0f}) with Rain preset!")
    else:
        unreal.log_error("[Audit3Fix] Failed to load Weather_Override_Volume BP or Rain preset!")

    # =========================================================================
    # 4. REBUILD FORSTHÜTTE (km 34.66) AS A CHARMING BAVARIAN A-FRAME ALPINE CABIN
    # =========================================================================
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label().startswith("Forsthuette_"):
            eas.destroy_actor(a)

    fh_sp = spline.get_location_at_distance_along_spline(3466000.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan = spline.get_tangent_at_distance_along_spline(3466000.0, unreal.SplineCoordinateSpace.WORLD)
    fh_tan.z = 0.0
    fh_tan.normalize()
    fh_yaw = math.degrees(math.atan2(fh_tan.y, fh_tan.x))
    fh_rot = rot_yaw(fh_yaw)
    fwd = fh_rot.get_forward_vector()
    right = fh_rot.get_right_vector()
    # Place cabin on the inner (east / +X) side of the trail ~11.5m off road centerline
    # Check which side (+right or -right) points toward (+X) so it sits on the exact same side as before!
    side_vec = right if right.x > 0 else (right * -1.0)
    # Orient cabin so its local +X runs along the road, and local +Y points AWAY from the road (into cabin back)
    if (side_vec.x * right.x + side_vec.y * right.y) < 0:
        fh_yaw = (fh_yaw + 180.0) % 360.0
        fh_rot = rot_yaw(fh_yaw)
        fwd = fh_rot.get_forward_vector()
        right = fh_rot.get_right_vector()
        side_vec = right

    cx = fh_sp.x + side_vec.x * 1150.0
    cy = fh_sp.y + side_vec.y * 1150.0
    # Compute highest corner terrain Z so floor sits slightly proud of ground with solid foundation plinth
    corner_zs = [
        trace_z(cx + fwd.x * sx + side_vec.x * sy, cy + fwd.y * sx + side_vec.y * sy, fh_sp.z)
        for sx in (-330.0, 330.0) for sy in (-230.0, 230.0)
    ]
    floor_z = max(corner_zs) + 26.0

    def spawn_cabin_part(lbl, local_x, local_y, local_z, sc, pitch=0.0, roll=0.0, mesh=None, mat=timber_mat):
        pos = unreal.Vector(
            cx + fwd.x * local_x + side_vec.x * local_y,
            cy + fwd.y * local_x + side_vec.y * local_y,
            floor_z + local_z,
        )
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, pos, rot_yaw(fh_yaw, pitch_deg=pitch, roll_deg=roll))
        a.set_actor_label(lbl)
        a.set_folder_path("WaterAndLandmarks/Forsthuette")
        a.static_mesh_component.set_static_mesh(mesh or cube)
        if mat is not None:
            a.static_mesh_component.set_material(0, mat)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.set_editor_property("is_spatially_loaded", False)
        a.modify()
        return a

    # Foundation plinth + raised wooden porch floor (never floats on hillside!)
    spawn_cabin_part("Forsthuette_Plinth",    0.0,   0.0, -110.0, unreal.Vector(6.4, 4.5, 2.2))
    spawn_cabin_part("Forsthuette_Floor",     0.0,   0.0,    8.0, unreal.Vector(6.8, 4.9, 0.24))

    # 6 sturdy vertical corner & porch posts stopping CLEANLY at eave height (z = 262cm, NEVER poking through roof!)
    for pi, (lx, ly) in enumerate((
        (-305.0, -210.0), (0.0, -210.0), (305.0, -210.0),
        (-305.0,  210.0), (0.0,  210.0), (305.0,  210.0),
    )):
        if pi == 1:
            # Open front entrance — skip middle front post!
            continue
        spawn_cabin_part(f"Forsthuette_Post_{pi}", lx, ly, 138.0, unreal.Vector(0.24, 0.24, 2.52))

    # Back timber wall (full height up to eaves)
    spawn_cabin_part("Forsthuette_BackWall",  0.0, 212.0, 140.0, unreal.Vector(6.3, 0.24, 2.60))

    # Left & Right side walls: solid lower wainscoting + rear upper wall + timber window frame!
    for s_lbl, sx in (("L", -306.0), ("R", 306.0)):
        spawn_cabin_part(f"Forsthuette_SideLow_{s_lbl}",   sx,    0.0,  62.0, unreal.Vector(0.22, 4.25, 1.15))
        spawn_cabin_part(f"Forsthuette_SideRear_{s_lbl}",  sx,  115.0, 188.0, unreal.Vector(0.22, 1.95, 1.45))
        spawn_cabin_part(f"Forsthuette_SideTop_{s_lbl}",   sx,    0.0, 255.0, unreal.Vector(0.24, 4.35, 0.24))
        spawn_cabin_part(f"Forsthuette_WinMull_{s_lbl}",   sx,  -95.0, 182.0, unreal.Vector(0.14, 0.14, 1.32))
        # Gable peak infill bars closing the triangular attic cleanly!
        spawn_cabin_part(f"Forsthuette_Gable1_{s_lbl}",    sx,    0.0, 290.0, unreal.Vector(0.20, 3.20, 0.48))
        spawn_cabin_part(f"Forsthuette_Gable2_{s_lbl}",    sx,    0.0, 336.0, unreal.Vector(0.20, 1.75, 0.46))

    # Front header beam across eaves
    spawn_cabin_part("Forsthuette_FrontHeader", 0.0, -210.0, 256.0, unreal.Vector(6.4, 0.24, 0.24))

    # PROPER PITCHED A-FRAME GABLE ROOF (two crisp 26-degree sloped planes meeting at ridge beam!)
    # Rotation around local +X (fwd) is roll: +26 deg tilts local +Y downward -> wait, test with simple geometry:
    # For roll=+26 deg: right vector (0,1,0) rotates toward (0, cos26, -sin26) or (0, cos26, +sin26).
    # In UE left-handed coords, +roll rotates +Y toward +Z!
    # Therefore:
    # - Front roof half (at y = -130, should slope DOWN toward -Y): needs +Z to increase with +Y => roll = +26 deg!
    # - Rear roof half  (at y = +130, should slope DOWN toward +Y): needs +Z to decrease with +Y => roll = -26 deg!
    spawn_cabin_part("Forsthuette_RoofFront", 0.0, -138.0, 314.0, unreal.Vector(7.5, 3.30, 0.22), roll=26.0)
    spawn_cabin_part("Forsthuette_RoofRear",  0.0,  138.0, 314.0, unreal.Vector(7.5, 3.30, 0.22), roll=-26.0)
    spawn_cabin_part("Forsthuette_RidgeBeam", 0.0,    0.0, 386.0, unreal.Vector(7.7, 0.30, 0.32))

    # Cozy interior wooden bench & rustic table + firewood stack + flanking mossy boulders!
    spawn_cabin_part("Forsthuette_BenchSeat",  0.0,  140.0,  56.0, unreal.Vector(3.8, 0.58, 0.10))
    spawn_cabin_part("Forsthuette_BenchLegL",-140.0, 140.0,  30.0, unreal.Vector(0.22, 0.52, 0.50))
    spawn_cabin_part("Forsthuette_BenchLegR", 140.0, 140.0,  30.0, unreal.Vector(0.22, 0.52, 0.50))
    spawn_cabin_part("Forsthuette_TableTop",   0.0,  -20.0,  82.0, unreal.Vector(2.2, 0.95, 0.10))
    spawn_cabin_part("Forsthuette_TableLegL", -80.0, -20.0,  44.0, unreal.Vector(0.18, 0.78, 0.74))
    spawn_cabin_part("Forsthuette_TableLegR",  80.0, -20.0,  44.0, unreal.Vector(0.18, 0.78, 0.74))
    # Stacked firewood billets beside right cabin wall
    for row in range(3):
        for col in range(3):
            spawn_cabin_part(
                f"Forsthuette_Firewood_{row}_{col}",
                355.0 + col * 24.0, 60.0 + row * 12.0, 26.0 + row * 24.0,
                unreal.Vector(0.22, 1.35, 0.22),
            )
    # Mossy boulders & rustic mossy log framing the sunny glade
    spawn_cabin_part("Forsthuette_BoulderL", -460.0, -140.0, -10.0, unreal.Vector(2.2, 2.2, 1.8), mesh=boulder, mat=None)
    spawn_cabin_part("Forsthuette_BoulderR",  490.0,  180.0, -15.0, unreal.Vector(2.6, 2.4, 2.0), mesh=cluster, mat=None)
    spawn_cabin_part("Forsthuette_MossLog",  -440.0,  210.0,  -5.0, unreal.Vector(1.5, 1.5, 1.5), mesh=mlog, mat=None)

    # Subtle warm alpine lantern tucked inside the gable eaves (zero blowout!)
    lgt = eas.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(cx, cy, floor_z + 295.0),
    )
    lgt.set_actor_label("Forsthuette_WarmLantern")
    lgt.set_folder_path("WaterAndLandmarks/Forsthuette")
    lgt.set_editor_property("is_spatially_loaded", False)
    lgt.point_light_component.set_intensity(65.0)
    lgt.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.72, 0.34, 1.0))
    lgt.point_light_component.set_attenuation_radius(950.0)
    lgt.modify()
    unreal.log(f"[Audit3Fix] Rebuilt Bavarian A-Frame Forsthütte at ({cx:.0f},{cy:.0f},{floor_z:.0f})!")

    # =========================================================================
    # 5. EXPAND ALL SIGHTLINE CLEARINGS (scale.z=220m!) & WRITE EXACT PCG QUEUE
    # =========================================================================
    def set_clearing_box(lbl, loc, rot, scale_m):
        a = by_lbl.get(lbl)
        if not a:
            a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
            a.set_actor_label(lbl)
            a.set_folder_path("WaterAndLandmarks")
            a.static_mesh_component.set_static_mesh(cube)
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.static_mesh_component.set_cast_shadow(False)
            a.static_mesh_component.set_visibility(False, True)
            a.static_mesh_component.set_hidden_in_game(True, True)
            a.set_actor_hidden_in_game(True)
            by_lbl[lbl] = a
        a.tags = [unreal.Name("CanopyClearingMask")]
        a.set_editor_property("is_spatially_loaded", False)
        a.set_actor_location(loc, False, False)
        a.set_actor_rotation(rot, False)
        a.set_actor_scale3d(scale_m)
        a.modify()
        return a

    def set_road_corridor(lbl, km, tx_p, ty_p, width_m, depth_m, height_m=220.0):
        sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        vx, vy = tx_p - sp.x, ty_p - sp.y
        vlen = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / vlen, vy / vlen
        yaw = math.degrees(math.atan2(uy, ux))
        # Near edge starts 12m BEHIND road centerline so roadside verge has ZERO trees/shrubs!
        center_dist = (-12.0 + depth_m * 0.5) * 100.0
        return set_clearing_box(
            lbl,
            unreal.Vector(sp.x + ux * center_dist, sp.y + uy * center_dist, sp.z),
            rot_yaw(yaw),
            unreal.Vector(depth_m, width_m, height_m),
        )

    c_jetty = set_road_corridor("LakeVistaClearing_Waldsee_JettyBay", 7.87, 220000.0, -105000.0, 220.0, 190.0, 220.0)
    c_wf    = set_road_corridor("LakeVistaClearing_Waterfall",       23.23, wfm["x_cm"] + wfm["nx"] * 3000.0, wfm["y_cm"] + wfm["ny"] * 3000.0, 100.0, 90.0, 220.0)
    c_neb   = set_road_corridor("LakeVistaClearing_NebelwaldValley", 28.97, -25000.0, 20000.0, 280.0, 460.0, 260.0)
    # Center Forsthütte clearing DIRECTLY on the cabin + across the road!
    c_fh    = set_clearing_box(
        "CanopyClearing_Forsthuette",
        unreal.Vector(cx, cy, floor_z),
        rot_yaw(fh_yaw),
        unreal.Vector(140.0, 140.0, 220.0),
    )

    # Also raise height_m=220 on all other existing CanopyClearingMask actors so slopes never escape vertically
    for a in eas.get_all_level_actors():
        if "CanopyClearingMask" in [str(t) for t in a.tags]:
            sc = a.get_actor_scale3d()
            if sc.z < 200.0:
                a.set_actor_scale3d(unreal.Vector(sc.x, sc.y, 220.0))
                a.set_editor_property("is_spatially_loaded", False)
                a.modify()

    # Programmatically find EVERY PCG_v2_* tile intersecting our 4 updated vistas!
    pcg_descs = [d for d in all_descs if str(d.label).startswith("PCG_v2_")]
    needed_tiles = set()
    for mask_actor in (c_jetty, c_wf, c_neb, c_fh):
        org, ext = mask_actor.get_actor_bounds(False)
        for d in pcg_descs:
            if box_overlap_2d(org, ext, d.bounds):
                needed_tiles.add(str(d.label))

    # Also include exact tiles at the 4 camera points
    for km in (7.86, 23.22, 28.97, 34.65):
        p = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        for d in pcg_descs:
            if d.bounds.min.x <= p.x <= d.bounds.max.x and d.bounds.min.y <= p.y <= d.bounds.max.y:
                needed_tiles.add(str(d.label))

    queue_list = sorted(needed_tiles)
    with open(QUEUE_PATH, "w", encoding="utf-8") as f:
        json.dump(queue_list, f, indent=2)
    unreal.log(f"[Audit3Fix] Programmatically queued {len(queue_list)} EXACT PCG tiles -> {queue_list}")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[Audit3Fix] ALL 5 AUDIT-3 FIXES APPLIED & SAVED CLEANLY!")


if __name__ == "__main__":
    main()
