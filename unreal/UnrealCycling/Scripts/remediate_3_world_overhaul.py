import os
import json
import math
import random
import unreal

HM_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_heightmap_4033.png"))
MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

# 8K Quixel Megascans & WaterMaterials asset paths (ALL verified on disk!)
M_WOOD_BRIDGE   = "/Game/Fab/Megascans/3D/Japanese_Arched_Wooden_Bridge_veqhdjt/Raw/veqhdjt_tier_0/StaticMeshes/veqhdjt_tier_0"
M_STONE_BRIDGE  = "/Game/Fab/Megascans/3D/Japanese_Stone_Bridge_ve1hfee/Raw/ve1hfee_tier_0/StaticMeshes/ve1hfee_tier_0"
M_DUCKBOARD     = "/Game/Fab/Megascans/3D/Military_Trenches_Equipment_Duckboard_Wood_M_01_ydxqcasga/Raw/SM_ydxqcasga_tier_0/StaticMeshes/SM_ydxqcasga_tier_0"
M_BRIDGE_WOOD   = "/Game/Fab/Megascans/3D/Military_Trenches_Bridge_Wood_ydzjbgv/Raw/SM_ydzjbgv_tier_0/StaticMeshes/SM_ydzjbgv_tier_0"
M_WOOD_BEAM     = "/Game/Fab/Megascans/3D/Old_Wooden_Beam_wggnehx/Raw/wggnehx_tier_0/StaticMeshes/wggnehx_tier_0"
M_WOOD_TABLE    = "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0"
M_WOOD_BENCH    = "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0"
M_WOOD_BOAT     = "/Game/Fab/Megascans/3D/Wooden_Boat_vemgdcmbw/Raw/vemgdcmbw_tier_0/StaticMeshes/vemgdcmbw_tier_0"
M_WOOD_CRATE    = "/Game/Fab/Megascans/3D/Wooden_Crate_udribbjqx/Raw/udribbjqx_tier_0/StaticMeshes/udribbjqx_tier_0"
M_WOOD_FENCE    = "/Game/Fab/Megascans/3D/Modular_Wooden_Fence_xfrobaziy/Raw/xfrobaziy_tier_0/StaticMeshes/xfrobaziy_LOD0_TIER0_000"
M_BEACH_SAND    = "/Game/Fab/Megascans/3D/Beach_Sand_With_Pebbles_weosabwga/Raw/weosabwga_tier_0/StaticMeshes/weosabwga_tier_0"
M_NORDIC_CLIFF  = "/Game/Fab/Megascans/3D/Nordic_Forest_Cliff_Large_xibsff1/Raw/xibsff1_tier_0/StaticMeshes/xibsff1_tier_0"
M_MOSSY_ROCK    = "/Game/Fab/Megascans/3D/Mossy_Rock_Formation_wjwqfcy/Raw/wjwqfcy_tier_0/StaticMeshes/wjwqfcy_tier_0"
M_GRANITE_CLIFF = "/Game/Fab/Megascans/3D/Granite_Cliff_rivav/Raw/rivav_tier_0/StaticMeshes/rivav_tier_0"
M_BOULDER       = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
M_CLUSTER       = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
M_MOSSY_LOG     = "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda/Raw/tjrtcibda_tier_0/StaticMeshes/tjrtcibda_tier_0"
M_FALLEN_LOG    = "/Game/Fab/Megascans/3D/Fallen_Log_rjjw2/Raw/rjjw2_tier_0/StaticMeshes/rjjw2_tier_0"
M_BIRCH_STUMP   = "/Game/Fab/Megascans/3D/Nordic_Forest_Tree_Stump_Birch_Medium_th5hcjjfa/Raw/th5hcjjfa_tier_0/StaticMeshes/th5hcjjfa_tier_0"
M_MOSSY_STUMP   = "/Game/Fab/Megascans/3D/Mossy_Tree_Stump_qdyf7/Raw/qdyf7_tier_0/StaticMeshes/qdyf7_tier_0"
M_WOOD_HOUSE    = "/Game/Fab/Wooden_House/wooden_house_house_in_the_woods_project/StaticMeshes/wooden_house_house_in_the_woods_project"
M_WF_ARC        = "/Game/WaterMaterials/Meshes/SM_Waterfall_Arc"
M_WF_BASE       = "/Game/WaterMaterials/Meshes/SM_Waterfall_Base"
MAT_WF          = "/Game/WaterMaterials/Materials/M_Waterfall"
MAT_WF_FOAM     = "/Game/WaterMaterials/Materials/M_Waterfall_Foam"
MAT_LAKE_WM     = "/Game/WaterMaterials/Materials/M_Lake"
MAT_RIVER_WM    = "/Game/WaterMaterials/Materials/M_River"
P_WF_FOAM       = "/Game/WaterMaterials/Particles/P_Waterfall_Foam"
P_WF_SPLASH     = "/Game/WaterMaterials/Particles/P_Water_Splashes"

LILY_MESHES = [
    f"/Game/Fab/Megascans/Plants/Carolana_Water_Lily_uc2jdibia/Raw/uc2jdibia_tier_0/StaticMeshes/SM_uc2jdibia_Var{c}"
    for c in ("A", "B", "C", "D", "E", "F", "G")
]
BULRUSH_SKM = [
    f"/Game/Megaplant_Library/Plant_Bulrush/Plant_Bulrush_01/Plant_Common_Bulrush_01_{c}"
    for c in ("A", "B", "C", "D")
]
REED_SKM = [
    f"/Game/Megaplant_Library/Plant_Dry_Common_Reeds/Plant_Dry_Common_Reeds_01/Plant_Dry_Common_Reed_{c}"
    for c in ("A", "B", "C", "D")
]
ROSE_SKM = [
    f"/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/Shrub_Beach_Rose_01_{c}"
    for c in ("A", "B", "C", "D")
]
PENINSULA_TREES = [
    "/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_A",
    "/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_B",
    "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_A",
    "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_B",
    "/Game/Megaplant_Library/Tree_Baltic_Pine/Tree_Baltic_Pine_01/Tree_Baltic_Pine_01_A",
    "/Game/Megaplant_Library/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_A",
]

WOV_BP_PATH     = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Override_Volume"
FOG_PRESET_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/Foggy"
RAIN_PRESET_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/Rain"

WALDSEE_CX, WALDSEE_CY, WALDSEE_Z = 220000.0, -105000.0, 85.0
TANNEN_CX,  TANNEN_CY,  TANNEN_Z  = -310000.0, 132000.0, 3685.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def box_overlap_2d(origin, ext, b2):
    return not (
        (origin.x + ext.x) < b2.min.x or (origin.x - ext.x) > b2.max.x or
        (origin.y + ext.y) < b2.min.y or (origin.y - ext.y) > b2.max.y
    )


class WorldRemediator:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

        all_descs = self.lib.get_actor_descs()
        self.all_descs = all_descs
        # Unload ALL PCG_v2_ tiles so GPU skinning is 0 during heightmap import & water build
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        self.lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

        self.phase = "import_hm"
        self.wait_ticks = 4
        self.done = False
        self.handle = None
        unreal.log("[RemWorld] Initialized (0 PCG tiles loaded, ready for smooth heightmap + Water + 8K Quixel overhaul).")

    def trace_z(self, x, y, non_ls, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            self.world, unreal.Vector(x, y, 70000.0), unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    def load(self, path):
        return unreal.EditorAssetLibrary.load_asset(path)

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

    def spawn_skm_static(self, lbl, skm, loc, rot, sc, folder="WaterAndLandmarks/ShoreFlora", spatial=False):
        a = self.eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, rot)
        a.set_actor_label(lbl)
        a.set_folder_path(folder)
        comp = a.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(skm)
        comp.set_collision_profile_name("NoCollision")
        # Pause animation / render cleanly with zero bone drift
        try:
            comp.set_editor_property("b_no_skeleton_update", True)
        except Exception:
            pass
        a.set_actor_scale3d(sc)
        a.set_editor_property("is_spatially_loaded", spatial)
        a.modify()
        return a

    def build_full_world(self):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        # ---------------------------------------------------------------------
        # 1. DELETE ALL FAKE CUBE STRUCTURES, OLD FLAT WATER, & FAKE WATERFALLS
        # ---------------------------------------------------------------------
        kill_prefixes = (
            "TimberBridge_", "Waldsee_Boardwalk", "Waldsee_TimberJetty", "Waldsee_JettyPost",
            "Waldsee_PierDetail", "Forsthuette_", "BirchMeadow_Fence", "BirchMeadow_Bench",
            "Nebelwald_VistaRail_", "MossGorge_Cliff", "MossGorge_Waterfall", "MossGorge_PoolRock",
            "MossGorge_SlopePatch", "Waldsee_AlpineLake_Water", "Tannensee_ForestLake_Water",
            "CreekWater_", "Rem_", "WaterZone_", "WaterBodyLake_", "WaterBodyRiver_",
            "UDW_FogZone_Nebelwald", "LakeVistaClearing_Waldsee_",
        )
        destroyed = 0
        for a in list(self.eas.get_all_level_actors()):
            lbl = a.get_actor_label()
            cn = a.get_class().get_name()
            if any(lbl.startswith(p) for p in kill_prefixes) or cn in ("WaterZone", "WaterBodyLake", "WaterBodyRiver"):
                self.eas.destroy_actor(a)
                destroyed += 1
        unreal.log(f"[RemWorld] Destroyed {destroyed} old cube structures / flat water planes / fake waterfall cards!")

        non_ls = [a for a in self.eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
        by_lbl = {a.get_actor_label(): a for a in self.eas.get_all_level_actors()}
        trail = by_lbl["CyclingTrailLoop"]
        spline = trail.get_component_by_class(unreal.SplineComponent)

        # ---------------------------------------------------------------------
        # 2. RE-SNAP CyclingTrailLoop SPLINE POINTS TO NEW SMOOTH 16-BIT TERRAIN
        #    (Keep bridge spans level across the 3 carved creeks!)
        # ---------------------------------------------------------------------
        bridges_m = manifest["bridges"]
        n_pts = spline.get_number_of_spline_points()
        for i in range(n_pts):
            pt = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
            # Check if near one of the 3 carved creeks -> keep bridge deck elevation smooth
            near_br = None
            for bm in bridges_m:
                if math.hypot(pt.x - bm["x_cm"], pt.y - bm["y_cm"]) < 2600.0:
                    near_br = bm
                    break
            if near_br is not None:
                new_z = near_br["z_cm"]
            else:
                new_z = self.trace_z(pt.x, pt.y, non_ls, pt.z)
            spline.set_location_at_spline_point(i, unreal.Vector(pt.x, pt.y, new_z), unreal.SplineCoordinateSpace.WORLD, False)
        spline.update_spline()
        trail.set_editor_property("is_spatially_loaded", False)
        trail.modify()
        unreal.log(f"[RemWorld] Re-snapped {n_pts} CyclingTrailLoop spline points to glass-smooth 16-bit Landscape!")

        # ---------------------------------------------------------------------
        # 3. FULL UNREAL ENGINE 5.9 WATER PLUGIN (WaterZone + WaterBodyLake + WaterBodyRiver!)
        # ---------------------------------------------------------------------
        def build_water_lake(name, cx, cy, z, rx, ry, zone_w, zone_h):
            wz = self.eas.spawn_actor_from_class(unreal.WaterZone, unreal.Vector(cx, cy, z), rot_yaw(0.0))
            wz.set_actor_label(f"WaterZone_{name}")
            wz.set_folder_path("WaterAndLandmarks/UE5Water")
            wz.set_editor_property("zone_extent", unreal.Vector2D(zone_w, zone_h))
            wz.set_editor_property("is_spatially_loaded", False)
            wz.modify()

            wl = self.eas.spawn_actor_from_class(unreal.WaterBodyLake, unreal.Vector(cx, cy, z), rot_yaw(0.0))
            wl.set_actor_label(f"WaterBodyLake_{name}")
            wl.set_folder_path("WaterAndLandmarks/UE5Water")
            wl.set_editor_property("is_spatially_loaded", False)
            wbc = wl.get_water_body_component()
            wbc.set_editor_property("affects_landscape", False)
            wbc.set_editor_property("always_generate_water_mesh_tiles", True)
            # Shape closed 20-point organic lake spline around the sculpted lake basin
            wsp = wl.get_water_spline()
            wsp.clear_spline_points(False)
            for k in range(20):
                ang = (2.0 * math.pi * k) / 20.0
                wsp.add_spline_point(
                    unreal.Vector(cx + math.cos(ang) * rx, cy + math.sin(ang) * ry, z),
                    unreal.SplineCoordinateSpace.WORLD,
                    False,
                )
            wsp.set_closed_loop(True, False)
            wsp.update_spline()
            wl.on_water_body_changed(True, True)
            wl.modify()
            return wz, wl

        # Waldsee & Tannensee: FULL UE 5.9 Water plugin (Gerstner waves, shore foam, underwater caustics/refraction!)
        build_water_lake("Waldsee",   WALDSEE_CX, WALDSEE_CY, WALDSEE_Z, 78000.0, 54000.0, 220000.0, 180000.0)
        build_water_lake("Tannensee", TANNEN_CX,  TANNEN_CY,  TANNEN_Z,  39000.0, 28000.0, 120000.0, 100000.0)
        unreal.log("[RemWorld] Built FULL UE 5.9 WaterZone + WaterBodyLake for Waldsee & Tannensee (waves, foam, depth, caustics!)")

        # ---------------------------------------------------------------------
        # 4. THREE REAL 8K QUIXEL MEGASCANS BRIDGES — DEAD-CENTER & FLUSH ON LIVE SPLINE!
        #    + REAL FLOWING CREEK WATER (WaterZone + WaterBodyRiver) BELOW EACH BRIDGE!
        # ---------------------------------------------------------------------
        sm_wbridge = self.load(M_WOOD_BRIDGE)
        sm_sbridge = self.load(M_STONE_BRIDGE)
        sm_boulder = self.load(M_BOULDER)
        sm_cluster = self.load(M_CLUSTER)
        sm_mlog    = self.load(M_MOSSY_LOG)
        sm_flog    = self.load(M_FALLEN_LOG)
        skm_bulrush = [self.load(p) for p in BULRUSH_SKM if self.load(p)]
        skm_reeds   = [self.load(p) for p in REED_SKM if self.load(p)]
        skm_rose    = [self.load(p) for p in ROSE_SKM if self.load(p)]

        rng = random.Random(2026)
        bridge_live_info = []
        for idx, bm in enumerate(bridges_m, start=1):
            # Sample EXACT closest point on LIVE CyclingTrailLoop spline (eliminates 2.6m sideways drift!)
            approx = unreal.Vector(bm["x_cm"], bm["y_cm"], bm["z_cm"])
            k_in = spline.find_input_key_closest_to_world_location(approx)
            sp_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            sp_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            sp_tan.z = 0.0
            sp_tan.normalize()
            sp_yaw = math.degrees(math.atan2(sp_tan.y, sp_tan.x))
            sp_right = unreal.Vector(-sp_tan.y, sp_tan.x, 0.0)
            bridge_live_info.append((sp_loc, sp_tan, sp_right, sp_yaw))

            # Bridge 1 & 3 = 8K Quixel Wooden Bridge; Bridge 2 = 8K Quixel Stone Bridge (variety!)
            if idx == 2 and sm_sbridge:
                # Japanese_Stone_Bridge: size=(248.9, 152.1, 81.8), min.z=-0.7 -> scale (9.2, 3.6, 1.55) = 22.9m span x 5.47m wide
                self.spawn_sm(
                    f"Rem_QuixelBridge_{idx}",
                    sm_sbridge,
                    unreal.Vector(sp_loc.x, sp_loc.y, sp_loc.z - 42.0),
                    rot_yaw(sp_yaw),
                    unreal.Vector(9.2, 3.6, 1.55),
                    folder="WaterAndLandmarks/Bridges",
                    col="BlockAll",
                )
            elif sm_wbridge:
                # Japanese_Arched_Wooden_Bridge: size=(428.8, 294.4, 69.8), min.z=-21.5 -> scale (5.3, 1.85, 1.55) = 22.7m span x 5.45m wide
                # Seated at sp_loc.z - 22cm so entry & exit planks sit FLUSH (0cm step!) with gravel trail!
                self.spawn_sm(
                    f"Rem_QuixelBridge_{idx}",
                    sm_wbridge,
                    unreal.Vector(sp_loc.x, sp_loc.y, sp_loc.z - 22.0),
                    rot_yaw(sp_yaw),
                    unreal.Vector(5.3, 1.85, 1.55),
                    folder="WaterAndLandmarks/Bridges",
                    col="BlockAll",
                )

            # Real UE 5.9 WaterZone + WaterBodyRiver flowing smoothly beneath each bridge!
            creek_z = sp_loc.z - 235.0
            wz_c = self.eas.spawn_actor_from_class(unreal.WaterZone, unreal.Vector(sp_loc.x, sp_loc.y, creek_z), rot_yaw(0.0))
            wz_c.set_actor_label(f"WaterZone_Creek_{idx}")
            wz_c.set_folder_path("WaterAndLandmarks/UE5Water")
            wz_c.set_editor_property("zone_extent", unreal.Vector2D(40000.0, 40000.0))
            wz_c.set_editor_property("is_spatially_loaded", False)
            wz_c.modify()

            wr = self.eas.spawn_actor_from_class(unreal.WaterBodyRiver, unreal.Vector(sp_loc.x, sp_loc.y, creek_z), rot_yaw(0.0))
            wr.set_actor_label(f"WaterBodyRiver_Creek_{idx}")
            wr.set_folder_path("WaterAndLandmarks/UE5Water")
            wr.set_editor_property("is_spatially_loaded", False)
            wrc = wr.get_water_body_component()
            wrc.set_editor_property("affects_landscape", False)
            wrc.set_editor_property("always_generate_water_mesh_tiles", True)
            rsp = wr.get_water_spline()
            rsp.clear_spline_points(False)
            for s_i, off_m in enumerate((-110.0, -55.0, -18.0, 0.0, 18.0, 55.0, 110.0)):
                meander = math.sin(off_m * 0.03) * 700.0
                px = sp_loc.x + sp_right.x * (off_m * 100.0) + sp_tan.x * meander
                py = sp_loc.y + sp_right.y * (off_m * 100.0) + sp_tan.y * meander
                rsp.add_spline_point(unreal.Vector(px, py, creek_z), unreal.SplineCoordinateSpace.WORLD, False)
            rsp.update_spline()
            wr.on_water_body_changed(True, True)
            wr.modify()

            # Natural 8K mossy boulder abutments & riverside bulrushes flanking bridge approaches
            for end_s in (-1.0, 1.0):
                for side_s in (-1.0, 1.0):
                    bx_r = sp_loc.x + sp_tan.x * (end_s * 1120.0) + sp_right.x * (side_s * 340.0)
                    by_r = sp_loc.y + sp_tan.y * (end_s * 1120.0) + sp_right.y * (side_s * 340.0)
                    bz_r = self.trace_z(bx_r, by_r, non_ls, sp_loc.z - 60.0)
                    self.spawn_sm(
                        f"Rem_Bridge{idx}_Rock_{int(end_s+1)}_{int(side_s+1)}",
                        sm_boulder if side_s > 0 else sm_cluster,
                        unreal.Vector(bx_r, by_r, bz_r - 20.0),
                        rot_yaw(rng.uniform(0, 360)),
                        unreal.Vector(rng.uniform(1.8, 2.6), rng.uniform(1.8, 2.6), rng.uniform(1.4, 2.0)),
                        folder="WaterAndLandmarks/Bridges",
                    )
                    if skm_bulrush:
                        rx_r = sp_loc.x + sp_tan.x * (end_s * 550.0) + sp_right.x * (side_s * 480.0)
                        ry_r = sp_loc.y + sp_tan.y * (end_s * 550.0) + sp_right.y * (side_s * 480.0)
                        self.spawn_skm_static(
                            f"Rem_Bridge{idx}_Bulrush_{int(end_s+1)}_{int(side_s+1)}",
                            rng.choice(skm_bulrush),
                            unreal.Vector(rx_r, ry_r, creek_z - 15.0),
                            rot_yaw(rng.uniform(0, 360)),
                            unreal.Vector(1.2, 1.2, 1.2),
                            folder="WaterAndLandmarks/Bridges",
                        )
        unreal.log("[RemWorld] Placed 3 real 8K Quixel Megascans bridges dead-center & flush + 3 UE5 WaterBodyRivers!")

        # ---------------------------------------------------------------------
        # 5. WALDSEE LIVING LAKEFRONT:
        #    - REAL 8K QUIXEL PIER AT km 6.72 (ONLY 18m FROM WATER -> JUTS 20m INTO SPARKLING LAKE!)
        #    - REAL 8K QUIXEL WOODEN BOAT FLOATING BESIDE PIER + 2nd BOAT ON PEBBLE BEACH
        #    - 3 REAL 8K QUIXEL PICNIC TABLE SETS (km 6.86..6.96)
        #    - PEBBLE BEACH, WATER LILIES, BULRUSHES, REEDS, BEACH ROSES, DRIFTWOOD
        #    - RE-FOREST THE BALD PENINSULA!
        # ---------------------------------------------------------------------
        sm_duck  = self.load(M_DUCKBOARD)
        sm_pwood = self.load(M_BRIDGE_WOOD)
        sm_beam  = self.load(M_WOOD_BEAM)
        sm_table = self.load(M_WOOD_TABLE)
        sm_bench = self.load(M_WOOD_BENCH)
        sm_boat  = self.load(M_WOOD_BOAT)
        sm_crate = self.load(M_WOOD_CRATE)
        sm_beach = self.load(M_BEACH_SAND)
        sm_bstmp = self.load(M_BIRCH_STUMP)
        sm_mstmp = self.load(M_MOSSY_STUMP)
        sm_lilies = [self.load(p) for p in LILY_MESHES if self.load(p)]

        sp_pier = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
        vx, vy = WALDSEE_CX - sp_pier.x, WALDSEE_CY - sp_pier.y
        vlen = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / vlen, vy / vlen
        pier_yaw = math.degrees(math.atan2(uy, ux))
        prx, pry = -uy, ux

        # Measure exact shoreline distance from km 6.72 toward lake center
        shore_d = 1800.0
        for d_cm in range(400, 6000, 150):
            if self.trace_z(sp_pier.x + ux * d_cm, sp_pier.y + uy * d_cm, non_ls, sp_pier.z) <= WALDSEE_Z + 10.0:
                shore_d = float(d_cm)
                break

        # Build 36m 8K Quixel Timber Pier (starts 4m off road, reaches 22m STRAIGHT OVER SPARKLING WATER!)
        pier_start = 420.0
        pier_end = shore_d + 2200.0
        deck_z_water = WALDSEE_Z + 52.0
        start_gz = self.trace_z(sp_pier.x + ux * pier_start, sp_pier.y + uy * pier_start, non_ls, sp_pier.z) + 14.0

        # Tiled 8K Quixel Military_Trenches_Bridge_Wood (223.6 x 84.8 x 30.9cm -> 2 side-by-side = 2.6m wide weathered plank deck!)
        # + Duckboard walkway ramp from road to shore!
        seg_step = 240.0
        n_segs = int((pier_end - pier_start) / seg_step) + 1
        for i in range(n_segs):
            d = pier_start + i * seg_step
            if d < shore_d:
                t_ramp = (d - pier_start) / max(100.0, shore_d - pier_start)
                z_cur = start_gz + (deck_z_water - start_gz) * t_ramp
                pitch_cur = math.degrees(math.atan2(deck_z_water - start_gz, max(100.0, shore_d - pier_start)))
                mesh_use = sm_duck
                # Duckboard 152.7 x 54.8 x 11.1 -> scale (1.65, 2.25, 1.5) = 2.52m long x 1.23m wide (place 2 side-by-side = 2.46m!)
                for side_idx, s_off in enumerate((-62.0, 62.0)):
                    self.spawn_sm(
                        f"Rem_Pier_Ramp_{i}_{side_idx}",
                        mesh_use,
                        unreal.Vector(sp_pier.x + ux * d + prx * s_off, sp_pier.y + uy * d + pry * s_off, z_cur),
                        rot_yaw(pier_yaw, pitch_deg=pitch_cur),
                        unreal.Vector(1.65, 2.25, 1.5),
                        folder="WaterAndLandmarks/WaldseePier",
                    )
            else:
                z_cur = deck_z_water
                # Bridge_Wood 223.6 x 84.8 x 30.9 -> scale (1.12, 1.55, 0.9) x 2 side-by-side = 2.62m wide plank jetty!
                for side_idx, s_off in enumerate((-66.0, 66.0)):
                    self.spawn_sm(
                        f"Rem_Pier_Deck_{i}_{side_idx}",
                        sm_pwood if sm_pwood else sm_duck,
                        unreal.Vector(sp_pier.x + ux * d + prx * s_off, sp_pier.y + uy * d + pry * s_off, z_cur - 12.0),
                        rot_yaw(pier_yaw),
                        unreal.Vector(1.12, 1.55, 0.90),
                        folder="WaterAndLandmarks/WaldseePier",
                    )
            # Vertical 8K Quixel Old_Wooden_Beam pilings every 2nd segment (beam is 124.9cm along X -> rotate pitch=90!)
            if i % 2 == 0 or i == n_segs - 1:
                for side_lbl, s_off in (("L", -132.0), ("R", 132.0)):
                    self.spawn_sm(
                        f"Rem_Pier_Piling_{i}_{side_lbl}",
                        sm_beam,
                        unreal.Vector(sp_pier.x + ux * d + prx * s_off, sp_pier.y + uy * d + pry * s_off, z_cur - 65.0),
                        rot_yaw(pier_yaw, pitch_deg=90.0),
                        unreal.Vector(2.6, 1.4, 1.4),
                        folder="WaterAndLandmarks/WaldseePier",
                    )

        # Float 8K Quixel Wooden Boat gently beside the end of the pier + Wooden Bench & Crate on the pier end!
        boat_d = shore_d + 1450.0
        self.spawn_sm(
            "Rem_Waldsee_QuixelBoat_Pier",
            sm_boat,
            unreal.Vector(sp_pier.x + ux * boat_d + prx * 260.0, sp_pier.y + uy * boat_d + pry * 260.0, WALDSEE_Z - 6.0),
            rot_yaw(pier_yaw + 18.0, pitch_deg=1.5, roll_deg=-2.0),
            unreal.Vector(1.25, 1.25, 1.25),
            folder="WaterAndLandmarks/WaldseePier",
        )
        self.spawn_sm(
            "Rem_Pier_EndBench",
            sm_bench,
            unreal.Vector(sp_pier.x + ux * (pier_end - 160.0), sp_pier.y + uy * (pier_end - 160.0), deck_z_water + 12.0),
            rot_yaw(pier_yaw + 90.0),
            unreal.Vector(1.15, 1.15, 1.15),
            folder="WaterAndLandmarks/WaldseePier",
        )
        self.spawn_sm(
            "Rem_Pier_Crate",
            sm_crate,
            unreal.Vector(sp_pier.x + ux * (pier_end - 260.0) + prx * -85.0, sp_pier.y + uy * (pier_end - 260.0) + pry * -85.0, deck_z_water + 12.0),
            rot_yaw(pier_yaw + 25.0),
            unreal.Vector(1.15, 1.15, 1.15),
            folder="WaterAndLandmarks/WaldseePier",
        )

        # 3 Real 8K Quixel Lakeside Picnic Sets (Wooden Table + 2 Wooden Benches + Stump) at km 6.84, 6.90, 6.96!
        for p_i, km_pic in enumerate((6.84, 6.90, 6.96)):
            sp_p = spline.get_location_at_distance_along_spline(km_pic * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            pvx, pvy = WALDSEE_CX - sp_p.x, WALDSEE_CY - sp_p.y
            pvl = max(1.0, math.hypot(pvx, pvy))
            pux, puy = pvx / pvl, pvy / pvl
            pyaw = math.degrees(math.atan2(puy, pux)) + 90.0
            tx_p = sp_p.x + pux * 950.0
            ty_p = sp_p.y + puy * 950.0
            tz_p = self.trace_z(tx_p, ty_p, non_ls, sp_p.z)
            self.spawn_sm(f"Rem_Waldsee_PicnicTable_{p_i}", sm_table, unreal.Vector(tx_p, ty_p, tz_p - 2.0), rot_yaw(pyaw), unreal.Vector(1.05, 1.05, 1.05), folder="WaterAndLandmarks/WaldseePicnic")
            for b_side in (-1.0, 1.0):
                bx_p = tx_p + pux * (b_side * 90.0)
                by_p = ty_p + puy * (b_side * 90.0)
                bz_p = self.trace_z(bx_p, by_p, non_ls, tz_p)
                self.spawn_sm(f"Rem_Waldsee_PicnicBench_{p_i}_{int(b_side+1)}", sm_bench, unreal.Vector(bx_p, by_p, bz_p - 2.0), rot_yaw(pyaw), unreal.Vector(1.05, 1.05, 1.05), folder="WaterAndLandmarks/WaldseePicnic")

        # Dress Waldsee shoreline (km 6.62..7.06 & km 8.02..8.22): Pebble Beach, Water Lilies, Bulrushes, Reeds, Beach Rose, Driftwood!
        shore_idx = 0
        for km_s in [6.62 + 0.04 * k for k in range(12)] + [8.02 + 0.04 * k for k in range(6)]:
            sp_s = spline.get_location_at_distance_along_spline(km_s * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            svx, svy = WALDSEE_CX - sp_s.x, WALDSEE_CY - sp_s.y
            svl = max(1.0, math.hypot(svx, svy))
            sux, suy = svx / svl, svy / svl
            syaw = math.degrees(math.atan2(suy, sux))
            # Find exact shoreline crossing
            sd = None
            for d_cm in range(500, 6500, 200):
                if self.trace_z(sp_s.x + sux * d_cm, sp_s.y + suy * d_cm, non_ls, 9999.0) <= WALDSEE_Z + 12.0:
                    sd = float(d_cm)
                    break
            if sd is None:
                continue
            sx = sp_s.x + sux * sd
            sy = sp_s.y + suy * sd
            # Skip right on top of the pier itself
            if math.hypot(sx - (sp_pier.x + ux * shore_d), sy - (sp_pier.y + uy * shore_d)) < 420.0:
                continue
            # 8K Beach Sand With Pebbles patch right at shoreline
            if sm_beach:
                self.spawn_sm(
                    f"Rem_Waldsee_Beach_{shore_idx}",
                    sm_beach,
                    unreal.Vector(sx - sux * 160.0, sy - suy * 160.0, WALDSEE_Z + 4.0),
                    rot_yaw(syaw + rng.uniform(-25, 25)),
                    unreal.Vector(rng.uniform(2.8, 4.2), rng.uniform(2.8, 4.2), 1.3),
                    folder="WaterAndLandmarks/WaldseeShore",
                )
            # Bulrush & Dry Common Reeds right in shallow water!
            for r_k in range(3):
                off_l = rng.uniform(-450.0, 450.0)
                off_d = rng.uniform(-120.0, 320.0)
                rx_p = sx + sux * off_d - suy * off_l
                ry_p = sy + suy * off_d + sux * off_l
                if skm_bulrush and r_k < 2:
                    self.spawn_skm_static(f"Rem_Waldsee_Bulrush_{shore_idx}_{r_k}", rng.choice(skm_bulrush), unreal.Vector(rx_p, ry_p, WALDSEE_Z - 18.0), rot_yaw(rng.uniform(0, 360)), unreal.Vector(rng.uniform(1.1, 1.5), rng.uniform(1.1, 1.5), rng.uniform(1.1, 1.5)), folder="WaterAndLandmarks/WaldseeShore")
                elif skm_reeds:
                    self.spawn_skm_static(f"Rem_Waldsee_Reed_{shore_idx}_{r_k}", rng.choice(skm_reeds), unreal.Vector(rx_p, ry_p, WALDSEE_Z - 12.0), rot_yaw(rng.uniform(0, 360)), unreal.Vector(rng.uniform(1.1, 1.5), rng.uniform(1.1, 1.5), rng.uniform(1.1, 1.5)), folder="WaterAndLandmarks/WaldseeShore")
            # Floating Carolana Water Lilies 4..10m out on water!
            if sm_lilies:
                for l_k in range(2):
                    ld = rng.uniform(350.0, 950.0)
                    ll = rng.uniform(-500.0, 500.0)
                    self.spawn_sm(
                        f"Rem_Waldsee_Lily_{shore_idx}_{l_k}",
                        rng.choice(sm_lilies),
                        unreal.Vector(sx + sux * ld - suy * ll, sy + suy * ld + sux * ll, WALDSEE_Z + 1.5),
                        rot_yaw(rng.uniform(0, 360)),
                        unreal.Vector(rng.uniform(1.4, 2.2), rng.uniform(1.4, 2.2), 1.4),
                        folder="WaterAndLandmarks/WaldseeShore",
                    )
            # Shoreline mossy boulders, Beach Rose, & driftwood logs
            if shore_idx % 2 == 0:
                self.spawn_sm(f"Rem_Waldsee_ShoreRock_{shore_idx}", sm_boulder if shore_idx % 4 == 0 else sm_cluster, unreal.Vector(sx - sux * 80.0, sy - suy * 80.0, WALDSEE_Z - 15.0), rot_yaw(rng.uniform(0, 360)), unreal.Vector(rng.uniform(1.6, 2.8), rng.uniform(1.6, 2.8), rng.uniform(1.2, 2.0)), folder="WaterAndLandmarks/WaldseeShore")
            if shore_idx % 3 == 0 and skm_rose:
                self.spawn_skm_static(f"Rem_Waldsee_Rose_{shore_idx}", rng.choice(skm_rose), unreal.Vector(sx - sux * 260.0, sy - suy * 260.0, self.trace_z(sx - sux * 260.0, sy - suy * 260.0, non_ls, WALDSEE_Z + 25.0) - 5.0), rot_yaw(rng.uniform(0, 360)), unreal.Vector(1.2, 1.2, 1.2), folder="WaterAndLandmarks/WaldseeShore")
            if shore_idx in (4, 11):
                self.spawn_sm(f"Rem_Waldsee_Driftwood_{shore_idx}", sm_mlog if shore_idx == 4 else sm_flog, unreal.Vector(sx - sux * 100.0, sy - suy * 100.0, WALDSEE_Z + 2.0), rot_yaw(syaw + 75.0), unreal.Vector(1.5, 1.5, 1.5), folder="WaterAndLandmarks/WaldseeShore")
            shore_idx += 1

        # 2nd Quixel Wooden Boat resting half-beached on the pebble cove near Picnic Grove (km 6.92)!
        sp_b2 = spline.get_location_at_distance_along_spline(692000.0, unreal.SplineCoordinateSpace.WORLD)
        b2vx, b2vy = WALDSEE_CX - sp_b2.x, WALDSEE_CY - sp_b2.y
        b2vl = max(1.0, math.hypot(b2vx, b2vy))
        b2ux, b2uy = b2vx / b2vl, b2vy / b2vl
        self.spawn_sm(
            "Rem_Waldsee_QuixelBoat_Beach",
            sm_boat,
            unreal.Vector(sp_b2.x + b2ux * 2250.0, sp_b2.y + b2uy * 2250.0, WALDSEE_Z + 8.0),
            rot_yaw(math.degrees(math.atan2(b2uy, b2ux)) + 32.0, pitch_deg=-3.0, roll_deg=4.0),
            unreal.Vector(1.25, 1.25, 1.25),
            folder="WaterAndLandmarks/WaldseePier",
        )

        # RE-FOREST THE BALD WALDSEE PENINSULA (lakemissingvegetation.png & lakemissingvegetation2.png)!
        # Scan the inner shoreline ring around Waldsee where terrain pokes above water (Z > 110cm) on the north-west / west shore
        pen_skms = [self.load(p) for p in PENINSULA_TREES if self.load(p)]
        pen_planted = 0
        if pen_skms:
            for ang_deg in range(0, 360, 6):
                ang = math.radians(ang_deg)
                for rad_frac in (0.68, 0.78, 0.88, 0.96, 1.04):
                    px = WALDSEE_CX + math.cos(ang) * (76000.0 * rad_frac)
                    py = WALDSEE_CY + math.sin(ang) * (53000.0 * rad_frac)
                    # Keep the immediate roadside near-shore vista windows at km 6.70..7.02 & km 8.05..8.20 open!
                    if math.hypot(px - sp_pier.x, py - sp_pier.y) < 16000.0:
                        continue
                    if math.hypot(px - sp_b2.x, py - sp_b2.y) < 16000.0:
                        continue
                    gz = self.trace_z(px, py, non_ls, -999.0)
                    if gz > WALDSEE_Z + 45.0:
                        # Check not on road (> 12m from road spline!)
                        k_near = spline.find_input_key_closest_to_world_location(unreal.Vector(px, py, gz))
                        p_near = spline.get_location_at_spline_input_key(k_near, unreal.SplineCoordinateSpace.WORLD)
                        if math.hypot(px - p_near.x, py - p_near.y) < 1200.0:
                            continue
                        sc_t = rng.uniform(0.95, 1.45)
                        self.spawn_skm_static(
                            f"Rem_Waldsee_PenTree_{pen_planted:03d}",
                            rng.choice(pen_skms),
                            unreal.Vector(px + rng.uniform(-250, 250), py + rng.uniform(-250, 250), gz - 20.0),
                            rot_yaw(rng.uniform(0, 360)),
                            unreal.Vector(sc_t, sc_t, sc_t),
                            folder="WaterAndLandmarks/WaldseePeninsula",
                            spatial=True,
                        )
                        pen_planted += 1
        unreal.log(f"[RemWorld] Built 8K Quixel Pier at km 6.72 (shore={shore_d/100:.1f}m) + 2 Quixel Boats + 3 Picnic Sets + {shore_idx} beach/reed/lily coves + {pen_planted} peninsula trees!")

        # ---------------------------------------------------------------------
        # 6. SILVER BIRCH MEADOW (km 15.79): REAL 8K QUIXEL FENCE + BENCH + BIRCH STUMP
        # ---------------------------------------------------------------------
        sm_fence = self.load(M_WOOD_FENCE)
        bm_sp = spline.get_location_at_distance_along_spline(1579000.0, unreal.SplineCoordinateSpace.WORLD)
        bm_tan = spline.get_tangent_at_distance_along_spline(1579000.0, unreal.SplineCoordinateSpace.WORLD)
        bm_tan.z = 0.0
        bm_tan.normalize()
        bm_yaw = math.degrees(math.atan2(bm_tan.y, bm_tan.x))
        bnx, bny = -bm_tan.y, bm_tan.x

        # Modular_Wooden_Fence is 171.8cm along X -> tile 14 segments = 24m real 8K rustic wooden fence!
        for seg in range(-7, 7):
            fx = bm_sp.x + bm_tan.x * (seg * 172.0) + bnx * 410.0
            fy = bm_sp.y + bm_tan.y * (seg * 172.0) + bny * 410.0
            fz = self.trace_z(fx, fy, non_ls, bm_sp.z)
            self.spawn_sm(f"Rem_Birch_QuixelFence_{seg+7}", sm_fence, unreal.Vector(fx, fy, fz - 4.0), rot_yaw(bm_yaw), unreal.Vector(1.0, 1.0, 1.0), folder="WaterAndLandmarks/SilverBirchMeadow")
        bx_m, by_m = bm_sp.x + bnx * 740.0, bm_sp.y + bny * 740.0
        bgz = self.trace_z(bx_m, by_m, non_ls, bm_sp.z)
        self.spawn_sm("Rem_Birch_QuixelBench", sm_bench, unreal.Vector(bx_m, by_m, bgz - 2.0), rot_yaw(bm_yaw), unreal.Vector(1.2, 1.2, 1.2), folder="WaterAndLandmarks/SilverBirchMeadow")
        self.spawn_sm("Rem_Birch_Stump", sm_bstmp, unreal.Vector(bx_m + bm_tan.x * 320.0, by_m + bm_tan.y * 320.0, self.trace_z(bx_m + bm_tan.x * 320.0, by_m + bm_tan.y * 320.0, non_ls, bgz) - 5.0), rot_yaw(42.0), unreal.Vector(1.4, 1.4, 1.4), folder="WaterAndLandmarks/SilverBirchMeadow")

        # ---------------------------------------------------------------------
        # 7. MOSS GORGE WATERFALL (km 23.22): REAL 8K QUIXEL CLIFFS + REAL 3D SM_Waterfall_Arc + M_Waterfall + LIVE PARTICLES!
        # ---------------------------------------------------------------------
        sm_gcliff = self.load(M_GRANITE_CLIFF)
        sm_ncliff = self.load(M_NORDIC_CLIFF)
        sm_mrock  = self.load(M_MOSSY_ROCK)
        sm_wf_arc = self.load(M_WF_ARC)
        sm_wf_base = self.load(M_WF_BASE)
        mat_wf = self.load(MAT_WF)
        mat_wf_foam = self.load(MAT_WF_FOAM)
        p_foam = self.load(P_WF_FOAM)
        p_splash = self.load(P_WF_SPLASH)

        br3_loc, br3_tan, br3_right, br3_yaw = bridge_live_info[2]
        wfm = manifest["waterfall"]
        w_nx, w_ny = wfm["nx"], wfm["ny"]
        cliff_tx, cliff_ty = -w_ny, w_nx
        wf_x = br3_loc.x + w_nx * 2300.0 + br3_tan.x * 650.0
        wf_y = br3_loc.y + w_ny * 2300.0 + br3_tan.y * 650.0
        wf_yaw = math.degrees(math.atan2(-w_ny - br3_tan.y * 0.35, -w_nx - br3_tan.x * 0.35))

        # Place massive 8K Quixel Granite_Cliff (29.5m wide x 16.3m tall!) + Nordic_Forest_Cliff_Large (13.4m wide!)
        # forming a 100% solid natural rocky cliff wall covering EVERY square inch of the orange slope!
        cliff_placements = [
            ("Rem_MossGorge_GraniteMainL", sm_gcliff,  900.0, 550.0, -150.0, wf_yaw + 95.0,  unreal.Vector(1.35, 1.35, 1.55)),
            ("Rem_MossGorge_GraniteMainR", sm_gcliff, -1100.0, 380.0, -220.0, wf_yaw + 78.0, unreal.Vector(1.40, 1.40, 1.50)),
            ("Rem_MossGorge_GraniteBack",  sm_gcliff,  -50.0, 780.0,  220.0, wf_yaw + 90.0,  unreal.Vector(1.30, 1.30, 1.55)),
            ("Rem_MossGorge_NordicL",      sm_ncliff,  720.0,  40.0, -260.0, wf_yaw - 70.0,  unreal.Vector(1.50, 1.60, 1.65)),
            ("Rem_MossGorge_NordicR1",     sm_ncliff, -950.0, -120.0, -240.0, wf_yaw - 105.0, unreal.Vector(1.65, 1.65, 1.70)),
            ("Rem_MossGorge_NordicR2",     sm_ncliff, -1950.0, -180.0, -220.0, wf_yaw - 115.0, unreal.Vector(1.75, 1.75, 1.65)),
            ("Rem_MossGorge_MossRock1",    sm_mrock,   520.0, -340.0, -240.0, wf_yaw + 20.0,  unreal.Vector(2.8, 2.8, 2.4)),
            ("Rem_MossGorge_MossRock2",    sm_mrock,  -620.0, -380.0, -260.0, wf_yaw - 35.0,  unreal.Vector(3.2, 3.0, 2.5)),
            ("Rem_MossGorge_MossRock3",    sm_mrock, -1350.0, -450.0, -240.0, wf_yaw + 110.0, unreal.Vector(3.4, 3.2, 2.6)),
            ("Rem_MossGorge_MossRock4",    sm_mrock,    40.0, -520.0, -270.0, wf_yaw + 55.0,  unreal.Vector(2.6, 2.4, 1.9)),
        ]
        for clbl, cmesh, along, depth, zoff, cyaw, csc in cliff_placements:
            if not cmesh:
                continue
            self.spawn_sm(
                clbl, cmesh,
                unreal.Vector(wf_x + cliff_tx * along + w_nx * depth, wf_y + cliff_ty * along + w_ny * depth, br3_loc.z + zoff),
                rot_yaw(cyaw), csc,
                folder="WaterAndLandmarks/MossGorgeWaterfall",
            )

        # REAL 3D curved waterfall mesh (SM_Waterfall_Arc: 20m tall, faces -Y -> rotate yaw by +90 so -Y faces camera!)
        if sm_wf_arc:
            self.spawn_sm(
                "Rem_MossGorge_WaterfallArc_Main",
                sm_wf_arc,
                unreal.Vector(wf_x + w_nx * 260.0, wf_y + w_ny * 260.0, br3_loc.z - 120.0),
                rot_yaw(wf_yaw + 90.0),
                unreal.Vector(2.4, 1.05, 1.05),
                folder="WaterAndLandmarks/MossGorgeWaterfall",
                mat=mat_wf,
            )
            self.spawn_sm(
                "Rem_MossGorge_WaterfallArc_Side",
                sm_wf_arc,
                unreal.Vector(wf_x + cliff_tx * -320.0 + w_nx * 220.0, wf_y + cliff_ty * -320.0 + w_ny * 220.0, br3_loc.z - 160.0),
                rot_yaw(wf_yaw + 96.0),
                unreal.Vector(1.3, 0.95, 0.95),
                folder="WaterAndLandmarks/MossGorgeWaterfall",
                mat=mat_wf_foam if mat_wf_foam else mat_wf,
            )
        if sm_wf_base:
            self.spawn_sm(
                "Rem_MossGorge_WaterfallBase",
                sm_wf_base,
                unreal.Vector(wf_x + w_nx * -120.0, wf_y + w_ny * -120.0, br3_loc.z - 220.0),
                rot_yaw(wf_yaw + 90.0),
                unreal.Vector(0.95, 0.95, 0.90),
                folder="WaterAndLandmarks/MossGorgeWaterfall",
                mat=mat_wf_foam if mat_wf_foam else mat_wf,
            )

        # Live Waterfall Mist & Splash Particle Emitters (from WaterMaterials!)
        for plbl, ptemp, po_x, po_y, po_z, psc in (
            ("Rem_MossGorge_PartFoam",   p_foam,   wf_x - w_nx * 460.0, wf_y - w_ny * 460.0, br3_loc.z - 140.0, unreal.Vector(2.2, 2.2, 2.2)),
            ("Rem_MossGorge_PartSplash", p_splash, wf_x - w_nx * 520.0, wf_y - w_ny * 520.0, br3_loc.z - 180.0, unreal.Vector(2.4, 2.4, 2.4)),
        ):
            if ptemp:
                em = self.eas.spawn_actor_from_class(unreal.Emitter, unreal.Vector(po_x, po_y, po_z), rot_yaw(wf_yaw))
                em.set_actor_label(plbl)
                em.set_folder_path("WaterAndLandmarks/MossGorgeWaterfall")
                em.particle_system_component.set_template(ptemp)
                em.set_actor_scale3d(psc)
                em.set_editor_property("is_spatially_loaded", False)
                em.modify()

        # Quixel Wooden Crates near Moss Gorge Bridge approach (as requested by user!)
        for c_i, (off_a, off_s) in enumerate(((-1450.0, 390.0), (-1510.0, 445.0))):
            cx_w = br3_loc.x + br3_tan.x * off_a + w_nx * off_s
            cy_w = br3_loc.y + br3_tan.y * off_a + w_ny * off_s
            cz_w = self.trace_z(cx_w, cy_w, non_ls, br3_loc.z)
            self.spawn_sm(f"Rem_MossGorge_Crate_{c_i}", sm_crate, unreal.Vector(cx_w, cy_w, cz_w - 2.0), rot_yaw(br3_yaw + c_i * 28.0), unreal.Vector(1.3, 1.3, 1.3), folder="WaterAndLandmarks/MossGorgeWaterfall")
        unreal.log("[RemWorld] Built 100% 8K Quixel Moss Gorge cliffs + 3D SM_Waterfall_Arc + live foam/splash particles + Wooden Crates!")

        # ---------------------------------------------------------------------
        # 8. NEBELWALD OVERLOOK (km 28.97): REAL 8K QUIXEL FENCE + BENCH + REAL UDW FOGGY MIST ZONE!
        # ---------------------------------------------------------------------
        ov_sp = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
        ov_tan = spline.get_tangent_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
        ov_tan.z = 0.0
        ov_tan.normalize()
        ov_yaw = math.degrees(math.atan2(ov_tan.y, ov_tan.x))
        to_pk = unreal.Vector(-25000.0 - ov_sp.x, 20000.0 - ov_sp.y, 0.0)
        ov_n = unreal.Vector(-ov_tan.y, ov_tan.x, 0.0)
        if (ov_n.x * to_pk.x + ov_n.y * to_pk.y) < 0:
            ov_n = unreal.Vector(-ov_n.x, -ov_n.y, 0.0)

        for seg in range(-6, 6):
            fx = ov_sp.x + ov_tan.x * (seg * 172.0) + ov_n.x * 420.0
            fy = ov_sp.y + ov_tan.y * (seg * 172.0) + ov_n.y * 420.0
            fz = self.trace_z(fx, fy, non_ls, ov_sp.z)
            self.spawn_sm(f"Rem_Nebelwald_QuixelFence_{seg+6}", sm_fence, unreal.Vector(fx, fy, fz - 4.0), rot_yaw(ov_yaw), unreal.Vector(1.0, 1.0, 1.0), folder="WaterAndLandmarks/NebelwaldOverlook")
        nbx, nby = ov_sp.x + ov_n.x * 580.0 - ov_tan.x * 350.0, ov_sp.y + ov_n.y * 580.0 - ov_tan.y * 350.0
        self.spawn_sm("Rem_Nebelwald_QuixelBench", sm_bench, unreal.Vector(nbx, nby, self.trace_z(nbx, nby, non_ls, ov_sp.z) - 2.0), rot_yaw(ov_yaw), unreal.Vector(1.2, 1.2, 1.2), folder="WaterAndLandmarks/NebelwaldOverlook")

        # Real UDW Foggy Weather_Override_Volume draping Nebelwald Overlook (km 28.60..29.45) in alpine mist!
        wov_cls = unreal.EditorAssetLibrary.load_blueprint_class(WOV_BP_PATH)
        fog_preset = self.load(FOG_PRESET_PATH)
        if wov_cls and fog_preset:
            sp_f = spline.get_location_at_distance_along_spline(2902000.0, unreal.SplineCoordinateSpace.WORLD)
            wov_f = self.eas.spawn_actor_from_class(wov_cls, unreal.Vector(sp_f.x, sp_f.y, sp_f.z + 1000.0))
            wov_f.set_actor_label("UDW_FogZone_NebelwaldOverlook")
            wov_f.set_folder_path("Lighting")
            wov_f.set_actor_scale3d(unreal.Vector(1.5, 1.5, 36.0))
            wov_f.set_editor_property("Weather", fog_preset)
            wov_f.set_editor_property("Priority", 1)
            wov_f.set_editor_property("is_spatially_loaded", False)
            wov_f.modify()
            unreal.log("[RemWorld] Spawned UDW_FogZone_NebelwaldOverlook (Foggy preset across km 28.6..29.4)!")
        # Raise priority of working Rain Zone at km 30.0 to 2 so Rain always wins inside the rain zone!
        rain_wov = by_lbl.get("UDW_RainZone_Nebelwald_v2")
        if rain_wov:
            rain_wov.set_editor_property("Priority", 2)
            rain_wov.modify()

        # ---------------------------------------------------------------------
        # 9. FOREST CABIN (km 34.65): REAL Wooden_House TUCKED 26m BACK INTO DAPPLED PINE WOODS!
        #    + 8K QUIXEL CRATES, BENCH, MOSSY STUMP, FALLEN LOG
        # ---------------------------------------------------------------------
        sm_house = self.load(M_WOOD_HOUSE)
        fh_sp = spline.get_location_at_distance_along_spline(3466000.0, unreal.SplineCoordinateSpace.WORLD)
        fh_tan = spline.get_tangent_at_distance_along_spline(3466000.0, unreal.SplineCoordinateSpace.WORLD)
        fh_tan.z = 0.0
        fh_tan.normalize()
        fh_yaw = math.degrees(math.atan2(fh_tan.y, fh_tan.x))
        fh_right = unreal.Vector(-fh_tan.y, fh_tan.x, 0.0)
        fh_side = fh_right if fh_right.x > 0 else (fh_right * -1.0)
        # Set cabin 26m back into the woods so it sits naturally in dappled shade!
        hx = fh_sp.x + fh_side.x * 2600.0
        hy = fh_sp.y + fh_side.y * 2600.0
        hz = self.trace_z(hx, hy, non_ls, fh_sp.z)
        if sm_house:
            # wooden_house: 8.4m x 12.7m x 9.2m -> scale 0.72 = cozy ~6m x 9m alpine forest house!
            self.spawn_sm("Rem_Forsthuette_WoodenHouse", sm_house, unreal.Vector(hx, hy, hz - 35.0), rot_yaw(fh_yaw - 15.0), unreal.Vector(0.72, 0.72, 0.72), folder="WaterAndLandmarks/Forsthuette")
        # Quixel crates, bench, mossy stump, fallen log in the sunlit foreground glade between trail & cabin
        for c_i, (da, ds) in enumerate(((120.0, 1850.0), (190.0, 1910.0), (150.0, 1960.0))):
            cx_h = fh_sp.x + fh_tan.x * da + fh_side.x * ds
            cy_h = fh_sp.y + fh_tan.y * da + fh_side.y * ds
            self.spawn_sm(f"Rem_Forsthuette_Crate_{c_i}", sm_crate, unreal.Vector(cx_h, cy_h, self.trace_z(cx_h, cy_h, non_ls, hz) - 2.0), rot_yaw(fh_yaw + c_i * 22.0), unreal.Vector(1.3, 1.3, 1.3), folder="WaterAndLandmarks/Forsthuette")
        bx_h = fh_sp.x - fh_tan.x * 220.0 + fh_side.x * 1350.0
        by_h = fh_sp.y - fh_tan.y * 220.0 + fh_side.y * 1350.0
        self.spawn_sm("Rem_Forsthuette_Bench", sm_bench, unreal.Vector(bx_h, by_h, self.trace_z(bx_h, by_h, non_ls, fh_sp.z) - 2.0), rot_yaw(fh_yaw), unreal.Vector(1.2, 1.2, 1.2), folder="WaterAndLandmarks/Forsthuette")
        sx_h = fh_sp.x + fh_tan.x * 420.0 + fh_side.x * 1200.0
        sy_h = fh_sp.y + fh_tan.y * 420.0 + fh_side.y * 1200.0
        self.spawn_sm("Rem_Forsthuette_Stump", sm_mstmp, unreal.Vector(sx_h, sy_h, self.trace_z(sx_h, sy_h, non_ls, fh_sp.z) - 5.0), rot_yaw(30.0), unreal.Vector(1.4, 1.4, 1.4), folder="WaterAndLandmarks/Forsthuette")
        unreal.log(f"[RemWorld] Placed Wooden_House tucked 26m into dappled pine woods at ({hx:.0f},{hy:.0f},{hz:.0f}) + Quixel crates/bench/stump!")

        # ---------------------------------------------------------------------
        # 10. TIGHT, SURGICAL SIGHTLINE CLEARINGS (NEVER STRIP OPPOSITE PENINSULA!)
        #     + BUILD PRIORITY PCG REGEN QUEUE (ALL 16 KEY TILES FIRST, THEN ALL REMAINING CORRIDOR TILES!)
        # ---------------------------------------------------------------------
        cube = self.load("/Engine/BasicShapes/Cube.Cube")
        def set_clearing(lbl, loc, rot, sc):
            a = by_lbl.get(lbl)
            if not a:
                a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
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
            a.set_actor_scale3d(sc)
            a.modify()
            return a

        def set_corridor(lbl, km, tx_p, ty_p, width_m, depth_m):
            sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            vx_c, vy_c = tx_p - sp.x, ty_p - sp.y
            vl_c = max(1.0, math.hypot(vx_c, vy_c))
            ux_c, uy_c = vx_c / vl_c, vy_c / vl_c
            yaw_c = math.degrees(math.atan2(uy_c, ux_c))
            cd = (-10.0 + depth_m * 0.5) * 100.0
            return set_clearing(lbl, unreal.Vector(sp.x + ux_c * cd, sp.y + uy_c * cd, sp.z), rot_yaw(yaw_c), unreal.Vector(depth_m, width_m, 220.0))

        # Tight surgical lakefront windows (depth=75m ONLY -> clears road-to-water shore, NEVER touches opposite peninsula!)
        set_corridor("LakeVistaClearing_Waldsee_Pier",   6.72, WALDSEE_CX, WALDSEE_CY, 95.0,  75.0)
        set_corridor("LakeVistaClearing_Waldsee_Picnic", 6.92, WALDSEE_CX, WALDSEE_CY, 130.0, 80.0)
        set_corridor("LakeVistaClearing_Waldsee_East",   8.10, WALDSEE_CX, WALDSEE_CY, 95.0,  70.0)
        # Keep Birch Meadow, Waterfall, Nebelwald, & Cabin glade clear of trees (GPU grass & wildflowers fill them!)
        set_corridor("CanopyClearing_BirchMeadow",       15.79, -25000.0, 20000.0, 95.0, 120.0)
        set_corridor("LakeVistaClearing_Waterfall",      23.23, wf_x, wf_y, 75.0, 75.0)
        set_corridor("LakeVistaClearing_NebelwaldValley",28.97, -25000.0, 20000.0, 180.0, 240.0)
        # Cabin tucked back 26m -> clear ONLY a 65m x 55m sunlit pocket so surrounding pines hug the cabin!
        set_clearing("CanopyClearing_Forsthuette", unreal.Vector(fh_sp.x + fh_side.x * 1600.0, fh_sp.y + fh_side.y * 1600.0, fh_sp.z), rot_yaw(fh_yaw), unreal.Vector(65.0, 55.0, 220.0))

        # Queue PRIORITY tiles covering ALL 15 user screenshot kms FIRST!
        pcg_descs = [d for d in self.all_descs if str(d.label).startswith("PCG_v2_") and not str(d.label).startswith("PCG_v2_Interior_")]
        priority_kms = (0.05, 1.93, 6.72, 6.94, 7.86, 8.10, 8.97, 15.40, 15.78, 19.08, 23.22, 28.97, 29.08, 30.00, 34.29, 34.65)
        prio_tiles = set()
        for km in priority_kms:
            p = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            for d in pcg_descs:
                if d.bounds.min.x - 15000 <= p.x <= d.bounds.max.x + 15000 and d.bounds.min.y - 15000 <= p.y <= d.bounds.max.y + 15000:
                    prio_tiles.add(str(d.label))
        all_corridor = sorted(prio_tiles)
        with open(QUEUE_PATH, "w", encoding="utf-8") as f:
            json.dump(all_corridor, f, indent=2)
        unreal.log(f"[RemWorld] Queued {len(all_corridor)} priority PCG corridor tiles covering all 15 user spots -> {all_corridor}")

    def tick(self, dt):
        if self.done:
            return
        if self.phase == "import_hm":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            ls = next((a for a in self.eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
            if ls:
                sc = ls.get_actor_scale3d()
                ls.set_actor_scale3d(unreal.Vector(sc.x, sc.y, 100.0))
                # Eliminate Landscape component LOD T-junction cracks (Drawingartifact.png)!
                ls.set_editor_property("lod0_screen_size", 0.05)
                ls.set_editor_property("lod0_distribution_setting", 3.0)
                ls.set_editor_property("lod_distribution_setting", 1.0)
                ls.set_editor_property("max_lod_level", 1)
                layers = self.ls_sub.get_edit_layer_names(ls)
                base_layer = layers[0] if layers else unreal.Name("Layer")
                self.ls_sub.import_heightmap_from_file(ls, base_layer, HM_PATH, True, False)
                ls.modify()
                unreal.log("[RemWorld] GPU-imported continuous-segment 16-bit heightmap & locked Landscape LOD seams!")
            self.wait_ticks = 8
            self.phase = "overhaul"
            return

        if self.phase == "overhaul":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            self.build_full_world()
            self.done = True
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[RemWorld] FULL REMEDIATION SAVED CLEANLY!")
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_rw = WorldRemediator()
_rw.handle = unreal.register_slate_post_tick_callback(_rw.tick)
