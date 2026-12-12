import os
import json
import math
import random
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

M_WOOD_TABLE   = "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0"
M_WOOD_BENCH   = "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0"
M_BOULDER      = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
M_MOSSY_ROCK   = "/Game/Fab/Megascans/3D/Mossy_Rock_Formation_wjwqfcy/Raw/wjwqfcy_tier_0/StaticMeshes/wjwqfcy_tier_0"
M_CLUSTER      = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
M_WF_ARC       = "/Game/WaterMaterials/Meshes/SM_Waterfall_Arc"
MIC_WF_ARC     = "/Game/WaterMaterials/Materials/MIC_Waterfall_Arc"
MIC_LAKE_WF    = "/Game/WaterMaterials/Materials/MIC_Lake_Waterfall"
MAT_RIVER_WM   = "/Game/WaterMaterials/Materials/M_River"
P_WF_FOAM      = "/Game/WaterMaterials/Particles/P_Waterfall_Foam"
P_WF_SPLASH    = "/Game/WaterMaterials/Particles/P_Water_Splashes"
NS_FLIP_HOSE   = "/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_Flip_Hose"
NS_PUDDLE_SPL  = "/Game/UltraDynamicSky/Particles/Puddle_Splash"

WALDSEE_CX, WALDSEE_CY, WALDSEE_Z = 220000.0, -105000.0, 155.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class WaterfallAndPicnicPolish:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        self.lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])
        self.ticks = 0
        self.done = False
        self.handle = None

    def trace_z(self, x, y, non_ls, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            self.world, unreal.Vector(x, y, 70000.0), unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    def spawn_sm(self, lbl, mesh, loc, rot, sc, folder="WaterAndLandmarks/Quixel", col="NoCollision", mat=None, spatial=False):
        a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        a.set_actor_label(lbl)
        a.set_folder_path(folder)
        a.static_mesh_component.set_static_mesh(mesh)
        if mat is not None:
            a.static_mesh_component.set_material(0, mat)
        a.set_actor_scale3d(sc)
        a.static_mesh_component.set_collision_profile_name(col)
        a.set_editor_property("is_spatially_loaded", spatial)
        a.modify()
        return a

    def tick(self, dt):
        if self.done:
            return
        self.ticks += 1
        if self.ticks < 4:
            return
        self.done = True
        try:
            with open(MANIFEST_PATH, "r") as f:
                manifest = json.load(f)

            actors = list(self.eas.get_all_level_actors())
            by_lbl = {a.get_actor_label(): a for a in actors}
            non_ls = [a for a in actors if "Landscape" not in a.get_class().get_name()]
            trail = by_lbl["CyclingTrailLoop"]
            spline = trail.get_component_by_class(unreal.SplineComponent)

            # =================================================================
            # PART A: MOSS GORGE WATERFALL -> MULTI-LAYERED PARTICLE/SPRAY + FOAMING PLUNGE POOL!
            # =================================================================
            bm3 = manifest["bridges"][2]
            k_in = spline.find_input_key_closest_to_world_location(unreal.Vector(bm3["x_cm"], bm3["y_cm"], bm3["z_cm"]))
            wf_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan.z = 0.0
            wf_tan.normalize()
            wf_right = unreal.Vector(-wf_tan.y, wf_tan.x, 0.0)
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw - 90.0
            wf_base_z = wf_loc.z - 205.0  # Exact creek surface height (Rem_AlpineCreek_3)

            # 1. FIX BOUNDING BOXES ON P_Waterfall_Foam & P_Water_Splashes!
            #    Yesterday their fixed_relative_bounding_box was (-1,-1,-1)..(1,1,1) = 2cm -> 100% frustum-culled!
            ps_foam = unreal.EditorAssetLibrary.load_asset(P_WF_FOAM)
            ps_splash = unreal.EditorAssetLibrary.load_asset(P_WF_SPLASH)
            big_box = unreal.Box(unreal.Vector(-1200.0, -1200.0, -1200.0), unreal.Vector(1200.0, 1200.0, 1200.0))
            for ps, nm in ((ps_foam, "P_Waterfall_Foam"), (ps_splash, "P_Water_Splashes")):
                if ps:
                    ps.set_editor_property("fixed_relative_bounding_box", big_box)
                    ps.set_editor_property("use_fixed_relative_bounding_box", True)
                    ps.set_editor_property("warmup_time", 3.5)
                    ps.set_editor_property("warmup_tick_rate", 30.0)
                    ps.modify()
                    unreal.EditorAssetLibrary.save_loaded_asset(ps)
                    unreal.log(f"[Fix9] Fixed {nm} bounds to +-12m & warmup=3.5s so mist & spray ALWAYS render!")

            # 2. CREATE TUNED SOFT TRANSLUCENT WATERFALL CORE MATERIAL (MIC_MossGorge_Core)
            #    AND RADIAL FOAMING PLUNGE POOL MATERIAL (MIC_MossGorge_PlungePool)!
            mel = unreal.MaterialEditingLibrary
            asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

            core_mic_path = "/Game/Materials/v2/MIC_MossGorge_WaterfallCore"
            if unreal.EditorAssetLibrary.does_asset_exist(core_mic_path):
                unreal.EditorAssetLibrary.delete_asset(core_mic_path)
            mic_wf_parent = unreal.EditorAssetLibrary.load_asset(MIC_WF_ARC)
            core_mic = asset_tools.create_asset("MIC_MossGorge_WaterfallCore", "/Game/Materials/v2", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(core_mic, mic_wf_parent)
            mel.set_material_instance_scalar_parameter_value(core_mic, "Opacity", 0.34)
            mel.set_material_instance_scalar_parameter_value(core_mic, "Waterfall_Speed", 4.5)
            mel.set_material_instance_scalar_parameter_value(core_mic, "WPO_Vertex_Intensity", 2.4)
            mel.set_material_instance_scalar_parameter_value(core_mic, "DirectionalFoam1_Tiling", 10.0)
            mel.set_material_instance_scalar_parameter_value(core_mic, "DirectionalFoam2_Tiling", 14.0)
            mel.update_material_instance(core_mic)
            core_mic.modify()
            unreal.EditorAssetLibrary.save_loaded_asset(core_mic)

            pool_x = wf_loc.x + wf_right.x * 890.0 + wf_tan.x * 80.0
            pool_y = wf_loc.y + wf_right.y * 890.0 + wf_tan.y * 80.0

            pool_mic_path = "/Game/Materials/v2/MIC_MossGorge_PlungePool"
            if unreal.EditorAssetLibrary.does_asset_exist(pool_mic_path):
                unreal.EditorAssetLibrary.delete_asset(pool_mic_path)
            mic_pool_parent = unreal.EditorAssetLibrary.load_asset(MIC_LAKE_WF)
            pool_mic = asset_tools.create_asset("MIC_MossGorge_PlungePool", "/Game/Materials/v2", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(pool_mic, mic_pool_parent)
            mel.set_material_instance_vector_parameter_value(pool_mic, "LakeCentre", unreal.LinearColor(pool_x, pool_y, 0.0, 1.0))
            mel.set_material_instance_scalar_parameter_value(pool_mic, "Lake1_Intensity", 0.55)
            mel.set_material_instance_scalar_parameter_value(pool_mic, "Lake1_Speed", 0.45)
            mel.update_material_instance(pool_mic)
            pool_mic.modify()
            unreal.EditorAssetLibrary.save_loaded_asset(pool_mic)
            unreal.log(f"[Fix9] Created MIC_MossGorge_WaterfallCore (Opacity=0.34, WPO=2.4) & MIC_MossGorge_PlungePool (LakeCentre={pool_x:.0f},{pool_y:.0f})!")

            # Apply radial foaming MIC_MossGorge_PlungePool to Rem_AlpineCreek_3 so concentric ripples radiate directly from the plunge pool!
            creek3 = by_lbl.get("Rem_AlpineCreek_3")
            if creek3:
                creek3.static_mesh_component.set_material(0, pool_mic)
                creek3.modify()

            # 3. DESTROY OLD FLAT WATERFALL ARCS / OLD EMITTERS / OLD PLUNGE ROCKS & REBUILD ORGANICALLY!
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                if any(lbl.startswith(p) for p in (
                    "Rem_MossGorge_WaterfallArc_",
                    "Rem_MossGorge_Particle_",
                    "Rem_MossGorge_Niagara_",
                    "Rem_MossGorge_LedgeRock_",
                    "Rem_MossGorge_PoolRock_",
                    "Rem_MossGorge_Stream_",
                )):
                    self.eas.destroy_actor(a)

            # Ensure granite cliff meshes have BlockAll collision so Niagara water particles physically bounce off the rocks!
            for a in self.eas.get_all_level_actors():
                lbl = a.get_actor_label()
                if lbl.startswith("Rem_MossGorge_") and isinstance(a, unreal.StaticMeshActor):
                    a.static_mesh_component.set_collision_profile_name("BlockAll")
                    a.modify()

            sm_wf_arc = unreal.EditorAssetLibrary.load_asset(M_WF_ARC)
            sm_boulder = unreal.EditorAssetLibrary.load_asset(M_BOULDER)
            sm_mrock = unreal.EditorAssetLibrary.load_asset(M_MOSSY_ROCK)
            sm_cluster = unreal.EditorAssetLibrary.load_asset(M_CLUSTER)

            # 4 STAGGERED, NARROW, TRANSLUCENT REFRACTIVE STREAMS (NO SINGLE WIDE FLAT SHEET!)
            # Weaving between protruding wet mossy rocks so every edge is organic & broken up!
            ax0 = wf_loc.x + wf_right.x * 1020.0 + wf_tan.x * 140.0
            ay0 = wf_loc.y + wf_right.y * 1020.0 + wf_tan.y * 140.0
            stream_specs = [
                # (t_off, r_off, z_off, dyaw, sc_x, sc_y, sc_z)
                (  80.0,  20.0, -55.0,  0.0, 1.45, 0.72, 0.62),
                (-160.0,  50.0, -70.0, -4.0, 1.15, 0.68, 0.58),
                (-380.0,  80.0, -95.0, -8.0, 0.95, 0.62, 0.52),
                ( 240.0,  60.0, -85.0,  5.0, 0.85, 0.64, 0.54),
            ]
            for si, (to, ro, zo, dy, sx, sy, sz) in enumerate(stream_specs):
                self.spawn_sm(
                    f"Rem_MossGorge_Stream_{si}",
                    sm_wf_arc,
                    unreal.Vector(ax0 + wf_tan.x * to + wf_right.x * ro, ay0 + wf_tan.y * to + wf_right.y * ro, wf_base_z + zo),
                    rot_yaw(arc_yaw + dy),
                    unreal.Vector(sx, sy, sz),
                    folder="WaterAndLandmarks/MossGorge",
                    col="NoCollision",
                    mat=core_mic,
                )

            # PROTRUDING WET MOSSY BOULDERS MID-CLIFF (splitting streams) + RINGING THE PLUNGE POOL IMPACT LINE!
            # Completely breaks up any straight intersection line between falling water & river pool!
            rng = random.Random(909)
            ledge_rocks = [
                ( -40.0, -50.0, 460.0, sm_mrock,   unreal.Vector(0.95, 0.85, 0.85)),
                (-260.0, -10.0, 320.0, sm_boulder, unreal.Vector(1.35, 1.25, 1.10)),
                ( 190.0, -30.0, 380.0, sm_boulder, unreal.Vector(1.25, 1.15, 1.00)),
            ]
            for ri, (to, ro, zo, mesh, sc) in enumerate(ledge_rocks):
                if mesh:
                    self.spawn_sm(
                        f"Rem_MossGorge_LedgeRock_{ri}",
                        mesh,
                        unreal.Vector(ax0 + wf_tan.x * to + wf_right.x * ro, ay0 + wf_tan.y * to + wf_right.y * ro, wf_base_z + zo),
                        rot_yaw(arc_yaw + rng.uniform(-35, 35), pitch_deg=rng.uniform(-10, 10)),
                        sc,
                        folder="WaterAndLandmarks/MossGorge",
                        col="BlockAll",
                    )

            # Half-submerged mossy river boulders right along the plunge pool impact edge -> ZERO straight edge!
            pool_rocks = [
                ( 290.0, -150.0, -15.0, sm_boulder, unreal.Vector(1.5, 1.4, 1.0)),
                ( 110.0, -210.0, -25.0, sm_cluster, unreal.Vector(1.6, 1.5, 1.1)),
                ( -80.0, -190.0, -22.0, sm_boulder, unreal.Vector(1.4, 1.3, 0.95)),
                (-280.0, -170.0, -18.0, sm_boulder, unreal.Vector(1.6, 1.5, 1.1)),
                (-460.0, -120.0, -12.0, sm_mrock,   unreal.Vector(1.0, 0.9, 0.8)),
                ( 410.0,  -40.0, -10.0, sm_mrock,   unreal.Vector(1.1, 1.0, 0.85)),
                ( -10.0, -320.0, -35.0, sm_cluster, unreal.Vector(1.2, 1.2, 0.8)),
            ]
            for pi, (to, ro, zo, mesh, sc) in enumerate(pool_rocks):
                if mesh:
                    self.spawn_sm(
                        f"Rem_MossGorge_PoolRock_{pi}",
                        mesh,
                        unreal.Vector(ax0 + wf_tan.x * to + wf_right.x * ro, ay0 + wf_tan.y * to + wf_right.y * ro, wf_base_z + zo),
                        rot_yaw(rng.uniform(0, 360)),
                        sc,
                        folder="WaterAndLandmarks/MossGorge",
                        col="BlockAll",
                    )

            # 4. SPAWN 14 LIVE MULTI-SCALE MIST & SPLASH EMITTERS (NOW WITH FIXED +-12m BOUNDS & 3.5s WARMUP!)
            def spawn_ps(lbl, tmpl, loc, rot, sc):
                em = self.eas.spawn_actor_from_class(unreal.Emitter, loc, rot)
                em.set_actor_label(lbl)
                em.set_folder_path("WaterAndLandmarks/MossGorge")
                psc = em.particle_system_component
                psc.set_template(tmpl)
                psc.set_editor_property("auto_activate", True)
                em.set_actor_scale3d(sc)
                em.set_editor_property("is_spatially_loaded", False)
                em.modify()
                return em

            # Plunge-pool heavy mist & boiling whitewater splash cloud (6 emitters spanning full 8m impact zone!)
            for ei, (to, ro, zo, sc_m, tmpl) in enumerate([
                ( 140.0, -120.0,  20.0, 2.8, ps_foam),
                ( -60.0, -140.0,  25.0, 3.2, ps_foam),
                (-280.0, -120.0,  20.0, 2.8, ps_foam),
                ( 100.0, -150.0,  55.0, 2.4, ps_splash),
                (-110.0, -160.0,  60.0, 2.6, ps_splash),
                (-310.0, -130.0,  50.0, 2.2, ps_splash),
                # Mid-cliff rock-bounce impact spray & mist (4 emitters right on the protruding boulders!)
                ( -40.0,  -60.0, 500.0, 1.9, ps_splash),
                ( -40.0,  -60.0, 480.0, 2.0, ps_foam),
                (-250.0,  -20.0, 350.0, 1.7, ps_splash),
                ( 180.0,  -40.0, 410.0, 1.7, ps_splash),
                # Upper cliff lip aerated spray (2 emitters right where water pours off the crest!)
                (  40.0,   50.0, 920.0, 1.6, ps_splash),
                (-180.0,   70.0, 860.0, 1.5, ps_foam),
            ]):
                if tmpl:
                    spawn_ps(
                        f"Rem_MossGorge_Particle_{ei:02d}",
                        tmpl,
                        unreal.Vector(ax0 + wf_tan.x * to + wf_right.x * ro, ay0 + wf_tan.y * to + wf_right.y * ro, wf_base_z + zo),
                        rot_yaw(arc_yaw),
                        unreal.Vector(sc_m, sc_m, sc_m),
                    )

            # 5. SPAWN REAL UE 5.9 NIAGARA FLUIDS 3D FLIP LIQUID + BOUNCING SPRAY SYSTEM!
            #    Clone Grid3D_Flip_Hose into /Game/Materials/v2/NS_MossGorge_WaterfallFlip with 2.0s warmup & +-15m bounds
            #    so real GPU water + whitewater droplets physically collide with our 8K granite rocks & cascade into the pool!
            ns_flip_path = "/Game/Materials/v2/NS_MossGorge_WaterfallFlip"
            if unreal.EditorAssetLibrary.does_asset_exist(ns_flip_path):
                unreal.EditorAssetLibrary.delete_asset(ns_flip_path)
            if unreal.EditorAssetLibrary.does_asset_exist(NS_FLIP_HOSE):
                ns_flip = unreal.EditorAssetLibrary.duplicate_asset(NS_FLIP_HOSE, ns_flip_path)
                if ns_flip:
                    ns_flip.set_editor_property("warmup_time", 2.0)
                    ns_flip.set_editor_property("warmup_tick_count", 30)
                    ns_flip.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-1500.0, -1500.0, -1500.0), unreal.Vector(1500.0, 1500.0, 1500.0)))
                    ns_flip.modify()
                    unreal.EditorAssetLibrary.save_loaded_asset(ns_flip)

                    na = self.eas.spawn_actor_from_class(
                        unreal.NiagaraActor,
                        unreal.Vector(ax0 - wf_tan.x * 60.0 - wf_right.x * 50.0, ay0 - wf_tan.y * 60.0 - wf_right.y * 50.0, wf_base_z + 520.0),
                        rot_yaw(to_road_yaw),
                    )
                    na.set_actor_label("Rem_MossGorge_Niagara_FLIP")
                    na.set_folder_path("WaterAndLandmarks/MossGorge")
                    na.set_editor_property("is_spatially_loaded", True)
                    nc = na.niagara_component
                    nc.set_asset(ns_flip)
                    nc.set_editor_property("auto_activate", True)
                    # Configure real 3D FLIP domain (9m x 8m x 12m), high-res GPU grid, rock collisions ON, debug bounds OFF!
                    nc.set_variable_vec3(unreal.Name("User.World Grid Extents"), unreal.Vector(900.0, 800.0, 1200.0))
                    nc.set_variable_int(unreal.Name("User.Num Cells Max Axis"), 96)
                    nc.set_variable_int(unreal.Name("User.Particles Per Cell"), 3)
                    nc.set_variable_bool(unreal.Name("User.Show Bounds"), False)
                    nc.set_variable_bool(unreal.Name("User.StaticMeshCollisions"), True)
                    nc.set_variable_bool(unreal.Name("User.LandscapeCollisions"), True)
                    nc.set_variable_float(unreal.Name("User.Water Height"), 0.08)
                    na.modify()
                    unreal.log("[Fix9] Spawned real UE 5.9 NiagaraFluids Grid3D_Flip_Hose (9x8x12m, 96-cell GPU FLIP, rock collisions ON)!")

            # =================================================================
            # PART B: WALDSEE PICNIC AREA -> REMOVE FLOATING PEBBLE SLABS + SOFT NATURAL SHORELINE BLEND!
            # =================================================================
            # 1. Destroy ALL old floating Rem_Picnic_Pad_*, Rem_Picnic_Table_*, Rem_Picnic_Bench_*, and giant WaterClearingMask_RemPicnic!
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                if any(lbl.startswith(p) for p in ("Rem_Picnic_", "WaterClearingMask_RemPicnic")):
                    self.eas.destroy_actor(a)

            sm_table = unreal.EditorAssetLibrary.load_asset(M_WOOD_TABLE)
            sm_bench = unreal.EditorAssetLibrary.load_asset(M_WOOD_BENCH)
            sm_cube  = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
            tb_bb = sm_table.get_bounding_box()
            bn_bb = sm_bench.get_bounding_box()

            # 2. Place 3 cozy Quixel Table + 2 Bench sets DIRECTLY on the natural sloped bank (ZERO floating pebble slabs!)
            #    Trace exact ground Z independently under each table AND under each bench, sunk -4cm so all legs seat solidly!
            #    Place 3 TIGHT 5.8m x 4.4m PCG exclusion masks (tagged CreekWaterMask) ONLY over each table+benches footprint
            #    so lush ferns, grasses, & shoreline reeds remain thick right along the water's edge & between tables!
            for p_i, p_dist in enumerate((690800.0, 692400.0, 694000.0)):
                ps = spline.get_location_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt = spline.get_tangent_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt.z = 0.0
                pt.normalize()
                pvx, pvy = WALDSEE_CX - ps.x, WALDSEE_CY - ps.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                pyaw = math.degrees(math.atan2(pt.y, pt.x))

                # Position right beside the gravel turnout (lat = 4.9..5.5m) where the ground is naturally flat & above shore!
                lat = 490.0 + (p_i % 2) * 55.0
                tx = ps.x + pux * lat
                ty = ps.y + puy * lat
                # Trace all 4 corners of the table legs -> use MIN Z - 2cm so NO leg ever floats on the downhill side!
                tz_legs = [
                    self.trace_z(tx + pt.x * dx + pux * dy, ty + pt.y * dx + puy * dy, non_ls, ps.z)
                    for dx in (-120.0, 120.0) for dy in (-35.0, 35.0)
                ]
                tz = min(tz_legs)

                tb_sc = unreal.Vector(1.22, 1.22, 1.22)
                tb_z = tz - tb_bb.min.z * tb_sc.z - 2.0
                self.spawn_sm(
                    f"Rem_Picnic_Table_{p_i}",
                    sm_table,
                    unreal.Vector(tx, ty, tb_z),
                    rot_yaw(pyaw),
                    tb_sc,
                    folder="WaterAndLandmarks/WaldseePicnic",
                )

                bn_sc = unreal.Vector(1.22, 1.22, 1.22)
                for b_side, b_idx in ((-1.0, 0), (1.0, 1)):
                    bnx = tx + pux * (b_side * 115.0)
                    bny = ty + puy * (b_side * 115.0)
                    bz_legs = [
                        self.trace_z(bnx + pt.x * dx, bny + pt.y * dx, non_ls, tz)
                        for dx in (-75.0, 75.0)
                    ]
                    bz = min(bz_legs)
                    bn_z = bz - bn_bb.min.z * bn_sc.z - 2.0
                    self.spawn_sm(
                        f"Rem_Picnic_Bench_{p_i}_{b_idx}",
                        sm_bench,
                        unreal.Vector(bnx, bny, bn_z),
                        rot_yaw(pyaw + (180.0 if b_side > 0 else 0.0)),
                        bn_sc,
                        folder="WaterAndLandmarks/WaldseePicnic",
                    )

                # Tight individual clearing box ONLY over this table + 2 benches (5.8m x 4.6m) -> keeps shoreline 100% lush!
                if sm_cube:
                    m_i = self.spawn_sm(
                        f"WaterClearingMask_RemPicnic_{p_i}",
                        sm_cube,
                        unreal.Vector(tx, ty, tz),
                        rot_yaw(pyaw),
                        unreal.Vector(5.8, 4.6, 6.0),
                        folder="WaterAndLandmarks/PCGMasks",
                        col="NoCollision",
                    )
                    m_i.tags = [unreal.Name("CreekWaterMask")]
                    m_i.set_actor_hidden_in_game(True)
                    m_i.static_mesh_component.set_visibility(True)
                    m_i.static_mesh_component.set_hidden_in_game(True)
                    m_i.modify()

            # Add soft mossy shore boulders & reeds along the picnic cove shoreline edge so water meets lush vegetation organically!
            for s_i, s_dist in enumerate((690000.0, 691600.0, 693200.0, 694800.0)):
                ps = spline.get_location_at_distance_along_spline(s_dist, unreal.SplineCoordinateSpace.WORLD)
                pvx, pvy = WALDSEE_CX - ps.x, WALDSEE_CY - ps.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                rx = ps.x + pux * 1180.0
                ry = ps.y + puy * 1180.0
                rz = self.trace_z(rx, ry, non_ls, WALDSEE_Z - 10.0)
                if sm_cluster:
                    self.spawn_sm(
                        f"Rem_Picnic_ShoreRock_{s_i}",
                        sm_cluster if s_i % 2 == 0 else sm_boulder,
                        unreal.Vector(rx, ry, rz - 12.0),
                        rot_yaw(rng.uniform(0, 360)),
                        unreal.Vector(1.3, 1.3, 0.85),
                        folder="WaterAndLandmarks/WaldseePicnic",
                    )

            unreal.log("[Fix9] Removed floating pebble slabs, grounded 3 Picnic Sets directly on natural bank with 3 tight table-only masks (lush soft shoreline restored!)")

            # Queue PCG_v2_LakesidePine_217 so the lush shoreline ferns/grass/reeds grow right back up to the 3 cozy picnic nooks!
            with open(QUEUE_PATH, "w") as f:
                json.dump(["PCG_v2_LakesidePine_217"], f, indent=2)

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Fix9] ALL WATERFALL & PICNIC UPGRADES SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[Fix9] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_f9 = WaterfallAndPicnicPolish()
_f9.handle = unreal.register_slate_post_tick_callback(_f9.tick)
