import os
import json
import math
import unreal

HM_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_heightmap_4033.png"))
MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
RAIN_PRESET_PATH = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets/Rain"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class MasterFixer:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

        all_descs = self.lib.get_actor_descs()
        # Unload ALL PCG tiles immediately so GPU skinning is 0 while we import the 400m heightmap!
        pcg_guids = [d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")]
        self.lib.unload_actors(pcg_guids)

        keep = [
            d.guid for d in all_descs
            if not str(d.label).startswith("PCG_v2_")
        ]
        self.lib.load_actors(keep)

        self.phase = "import_hm"
        self.wait_ticks = 4
        self.done = False
        self.handle = None
        unreal.log("[MasterFix] Initialized (0 PCG tiles loaded, ready to import 400m Adlerberg massif).")

    def trace_z(self, x, y, fb=0.0):
        non_ls = [a for a in self.eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
        hit = unreal.SystemLibrary.line_trace_single(
            self.world, unreal.Vector(x, y, 70000.0), unreal.Vector(x, y, -60000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    def apply_sightlines_and_rain(self):
        by_lbl = {a.get_actor_label(): a for a in self.eas.get_all_level_actors()}
        spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)
        cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
        timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)

        # 1. RESTORE LOCALIZED NEBELWALD RAIN SHOWER (UDW_RainZone_Nebelwald_v2)!
        rain_preset = unreal.EditorAssetLibrary.load_asset(RAIN_PRESET_PATH)
        wov = by_lbl.get("UDW_RainZone_Nebelwald_v2")
        if wov and rain_preset:
            # Position centered around km 30.0 (just past Nebelwald Overlook)
            sp_r = spline.get_location_at_distance_along_spline(3000000.0, unreal.SplineCoordinateSpace.WORLD)
            wov.set_actor_location(unreal.Vector(sp_r.x, sp_r.y, sp_r.z + 1000.0), False, False)
            wov.set_actor_scale3d(unreal.Vector(1.8, 1.8, 36.0))
            wov.set_editor_property("Weather", rain_preset)
            wov.set_editor_property("Priority", 1)
            wov.set_editor_property("is_spatially_loaded", False)
            wov.modify()
            unreal.log(f"[MasterFix] Enabled UDW_RainZone_Nebelwald_v2 with Rain preset at km 30.0 ({sp_r.x:.0f},{sp_r.y:.0f})")

        def set_clearing(lbl, loc, rot, scale_m):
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
                a.tags = [unreal.Name("CanopyClearingMask")]
                a.set_editor_property("is_spatially_loaded", False)
                by_lbl[lbl] = a
            a.set_actor_location(loc, False, False)
            a.set_actor_rotation(rot, False)
            a.set_actor_scale3d(scale_m)
            a.modify()

        # Helper: place a clearing whose NEAR edge starts exactly `near_offset_m` off the road toward (tx, ty)
        # so ZERO roadside trees/shrubs/understory block the view!
        def open_road_edge_corridor(lbl, km, tx, ty, width_m, depth_m, near_offset_m=3.5):
            sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            vx, vy = tx - sp.x, ty - sp.y
            vlen = max(1.0, math.hypot(vx, vy))
            ux, uy = vx / vlen, vy / vlen
            yaw = math.degrees(math.atan2(uy, ux))
            # Center = near_offset + depth/2 along (ux, uy)
            center_dist = (near_offset_m + depth_m * 0.5) * 100.0
            set_clearing(
                lbl,
                unreal.Vector(sp.x + ux * center_dist, sp.y + uy * center_dist, sp.z + 500.0),
                rot_yaw(yaw),
                unreal.Vector(depth_m, width_m, 65.0),
            )

        # 2. WALDSEE ROAD-EDGE VISTAS (start 3.5m from road -> ZERO foreground shrubs blocking lake or jetty!)
        for vname, km, w_m, d_m in (
            ("LakeVistaClearing_Waldsee_693",       6.93, 180.0, 140.0),
            ("LakeVistaClearing_Waldsee_South",     7.20, 180.0, 140.0),
            ("LakeVistaClearing_Waldsee_JettyBay",  7.87, 190.0, 150.0),
            ("LakeVistaClearing_Waldsee_EastShore", 8.40, 180.0, 140.0),
            ("LakeVistaClearing_Waldsee_NorthBay",  9.00, 180.0, 140.0),
            ("LakeVistaClearing_Waldsee_WestView",  9.50, 210.0, 160.0),
        ):
            open_road_edge_corridor(vname, km, 220000.0, -105000.0, w_m, d_m, near_offset_m=3.2)

        # 3. SILVER BIRCH MEADOW & CROSSING TRAIL CORRIDOR (km 15.79) pointing right toward 400m Adlerberg!
        open_road_edge_corridor("CanopyClearing_BirchMeadow", 15.79, -25000.0, 20000.0, 110.0, 220.0, near_offset_m=3.2)

        # 4. MOSS GORGE WATERFALL (km 23.24) clear right from road edge to the 45 granite boulders & white-water cascade!
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        wfm = manifest["waterfall"]
        open_road_edge_corridor(
            "LakeVistaClearing_Waterfall", 23.23,
            wfm["x_cm"] + wfm["nx"] * 3000.0, wfm["y_cm"] + wfm["ny"] * 3000.0,
            90.0, 80.0, near_offset_m=3.2,
        )

        # 5. NEBELWALD OVERLOOK (km 28.97) — wide 240x320m corridor starting 3.2m from road straight toward 400m Adlerberg!
        open_road_edge_corridor("LakeVistaClearing_NebelwaldValley", 28.97, -25000.0, 20000.0, 240.0, 320.0, near_offset_m=3.2)
        # Also move the overlook railing right to the Adlerberg-facing edge (4.2m off road)
        ov_sp = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
        ov_tan = spline.get_tangent_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
        ov_tan.z = 0.0
        ov_tan.normalize()
        ov_yaw = math.degrees(math.atan2(ov_tan.y, ov_tan.x))
        to_pk = unreal.Vector(-25000.0 - ov_sp.x, 20000.0 - ov_sp.y, 0.0)
        ov_n = unreal.Vector(-ov_tan.y, ov_tan.x, 0.0)
        if (ov_n.x * to_pk.x + ov_n.y * to_pk.y) < 0:
            ov_n = unreal.Vector(-ov_n.x, -ov_n.y, 0.0)
        rx, ry = ov_sp.x + ov_n.x * 420.0, ov_sp.y + ov_n.y * 420.0
        rail = by_lbl.get("Nebelwald_VistaRail_Top")
        if rail:
            rail.set_actor_location(unreal.Vector(rx, ry, ov_sp.z + 95.0), False, False)
            rail.set_actor_rotation(rot_yaw(ov_yaw), False)
            rail.modify()
        for p_i, along in enumerate((-1000.0, -500.0, 0.0, 500.0, 1000.0)):
            rp = by_lbl.get(f"Nebelwald_VistaRail_Post_{p_i}")
            if rp:
                rp.set_actor_location(unreal.Vector(rx + ov_tan.x * along, ry + ov_tan.y * along, ov_sp.z + 50.0), False, False)
                rp.modify()

        # 6. FORSTHÜTTE & TANNENSEE (km 34.66) — clear right from 3.0m off road across cabin all the way to Tannensee!
        open_road_edge_corridor("CanopyClearing_Forsthuette", 34.66, -310000.0, 132000.0, 130.0, 180.0, near_offset_m=3.0)
        open_road_edge_corridor("LakeVistaClearing_Tannensee_Shore", 34.45, -310000.0, 132000.0, 140.0, 160.0, near_offset_m=3.2)

        # Add warm cozy glowing lantern light under Forsthütte eaves so the cabin pops invitingly!
        fh_floor = by_lbl.get("Forsthuette_Floor")
        if fh_floor:
            floc = fh_floor.get_actor_location()
            lgt = by_lbl.get("Forsthuette_WarmLantern")
            if not lgt:
                lgt = self.eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(floc.x, floc.y, floc.z + 260.0))
                lgt.set_actor_label("Forsthuette_WarmLantern")
                lgt.set_folder_path("WaterAndLandmarks")
                lgt.set_editor_property("is_spatially_loaded", False)
            plc = lgt.point_light_component
            plc.set_intensity(1800.0)
            plc.set_light_color(unreal.LinearColor(1.0, 0.68, 0.28, 1.0))
            plc.set_attenuation_radius(1400.0)
            lgt.modify()

        unreal.log("[MasterFix] Configured Rain Zone + all 6 road-edge sightline corridors + Forsthütte lantern!")

    def tick(self, dt):
        if self.done:
            return

        if self.phase == "import_hm":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            ls = next((a for a in self.eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
            if ls:
                # Set Z scale = 200 -> [-512m .. +512m] range so 400m Adlerberg massif fits cleanly while keeping roads identical!
                sc = ls.get_actor_scale3d()
                ls.set_actor_scale3d(unreal.Vector(sc.x, sc.y, 200.0))
                layers = self.ls_sub.get_edit_layer_names(ls)
                base_layer = layers[0] if layers else unreal.Name("Layer")
                self.ls_sub.import_heightmap_from_file(ls, base_layer, HM_PATH, True, False)
                ls.modify()
                unreal.log(f"[MasterFix] Set Landscape Z scale=200 and GPU-imported 400m Adlerberg massif heightmap!")
            self.wait_ticks = 8
            self.phase = "apply"
            return

        if self.phase == "apply":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            self.apply_sightlines_and_rain()
            self.done = True
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[MasterFix] ALL SAVED CLEANLY!")
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_mf = MasterFixer()
_mf.handle = unreal.register_slate_post_tick_callback(_mf.tick)
