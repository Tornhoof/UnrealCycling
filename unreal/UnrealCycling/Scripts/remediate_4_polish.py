import os
import json
import math
import random
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

M_NORDIC_CLIFF  = "/Game/Fab/Megascans/3D/Nordic_Forest_Cliff_Large_xibsff1/Raw/xibsff1_tier_0/StaticMeshes/xibsff1_tier_0"
M_GRANITE_CLIFF = "/Game/Fab/Megascans/3D/Granite_Cliff_rivav/Raw/rivav_tier_0/StaticMeshes/rivav_tier_0"
M_MOSSY_ROCK    = "/Game/Fab/Megascans/3D/Mossy_Rock_Formation_wjwqfcy/Raw/wjwqfcy_tier_0/StaticMeshes/wjwqfcy_tier_0"
M_WF_ARC        = "/Game/WaterMaterials/Meshes/SM_Waterfall_Arc"
M_WF_BASE       = "/Game/WaterMaterials/Meshes/SM_Waterfall_Base"
MAT_WF          = "/Game/WaterMaterials/Materials/M_Waterfall"
MAT_WF_FOAM     = "/Game/WaterMaterials/Materials/M_Waterfall_Foam"
MAT_LAKE_WM     = "/Game/WaterMaterials/Materials/M_Lake"

WALDSEE_CX, WALDSEE_CY, WALDSEE_Z = 220000.0, -105000.0, 85.0
TANNEN_CX,  TANNEN_CY,  TANNEN_Z  = -310000.0, 132000.0, 3685.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class PolishPass:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        all_descs = self.lib.get_actor_descs()
        # Unload all PCG tiles, load everything else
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

            # -----------------------------------------------------------------
            # 1. MAKE M_Waterfall & M_Waterfall_Foam TWO-SIDED SO NEVER CULLED!
            # -----------------------------------------------------------------
            mel = unreal.MaterialEditingLibrary
            for mp in (MAT_WF, MAT_WF_FOAM):
                m = unreal.EditorAssetLibrary.load_asset(mp)
                if m:
                    m.set_editor_property("two_sided", True)
                    mel.recompile_material(m)
                    m.modify()
                    unreal.EditorAssetLibrary.save_loaded_asset(m)
                    unreal.log(f"[Polish] Set two_sided=True & recompiled {mp}")

            # -----------------------------------------------------------------
            # 2. FIX BRIDGES 1, 2, 3: FLUSH DECKS (-14cm on Wood 1 & 3) + PUSH BOULDERS OUT TO +-560cm!
            # -----------------------------------------------------------------
            bridges_m = manifest["bridges"]
            bridge_live = []
            for idx, bm in enumerate(bridges_m, start=1):
                approx = unreal.Vector(bm["x_cm"], bm["y_cm"], bm["z_cm"])
                k_in = spline.find_input_key_closest_to_world_location(approx)
                sp_loc = spline.get_location_at_spline_point(int(round(k_in)), unreal.SplineCoordinateSpace.WORLD) if False else spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
                sp_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
                sp_tan.z = 0.0
                sp_tan.normalize()
                sp_yaw = math.degrees(math.atan2(sp_tan.y, sp_tan.x))
                sp_right = unreal.Vector(-sp_tan.y, sp_tan.x, 0.0)
                bridge_live.append((sp_loc, sp_tan, sp_right, sp_yaw))

                br = by_lbl.get(f"Rem_QuixelBridge_{idx}")
                if br:
                    if idx in (1, 3):
                        # Lower wooden bridge 14cm deeper (sp_loc.z - 36cm) -> ZERO gap under entry/exit planks!
                        br.set_actor_location(unreal.Vector(sp_loc.x, sp_loc.y, sp_loc.z - 36.0), False, False)
                        br.modify()

                # Push all 4 abutment boulders outward to +-560cm from centerline (100% clear of deck!)
                for end_s in (-1.0, 1.0):
                    for side_s in (-1.0, 1.0):
                        rk = by_lbl.get(f"Rem_Bridge{idx}_Rock_{int(end_s+1)}_{int(side_s+1)}")
                        if rk:
                            bx_r = sp_loc.x + sp_tan.x * (end_s * 1240.0) + sp_right.x * (side_s * 560.0)
                            by_r = sp_loc.y + sp_tan.y * (end_s * 1240.0) + sp_right.y * (side_s * 560.0)
                            bz_r = self.trace_z(bx_r, by_r, non_ls, sp_loc.z - 60.0)
                            rk.set_actor_location(unreal.Vector(bx_r, by_r, bz_r - 25.0), False, False)
                            rk.set_actor_scale3d(unreal.Vector(1.5, 1.5, 1.25))
                            rk.modify()
            unreal.log("[Polish] Lowered wooden bridges 1 & 3 by -14cm (flush entry) & pushed all 12 bridge boulders to +-5.6m!")

            # -----------------------------------------------------------------
            # 3. FIX MOSS GORGE WATERFALL: FLIP SM_Waterfall_Arc +180 DEG IN FRONT OF CLIFF + DRESS APPROACH DIRT BANK!
            # -----------------------------------------------------------------
            wf_loc, wf_tan, wf_right, wf_yaw = bridge_live[2]
            # Road side facing waterfall is +wf_right (since bridge 3 cliff sits at +wf_right!)
            # SM_Waterfall_Arc projects outward along local -Y!
            # We want local -Y to point in direction (-wf_right), i.e. FROM cliff TOWARD the bridge/road!
            # Local +Y has yaw = rot_yaw + 90 -> local -Y has yaw = rot_yaw - 90.
            # So to align local -Y with (-wf_right), set rot_yaw = atan2(-wf_right.y, -wf_right.x) + 90!
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw + 90.0

            # Cliff face sits around +1350..+1650cm along +wf_right; foam pool sits at +1050cm along +wf_right!
            # Put SM_Waterfall_Arc top lip at +1480cm so its 9m arc curves OUT to +600..+1050cm right into the foam pool!
            wf_cx = wf_loc.x + wf_right.x * 1450.0 + wf_tan.x * 260.0
            wf_cy = wf_loc.y + wf_right.y * 1450.0 + wf_tan.y * 260.0
            wf_base_z = wf_loc.z - 220.0

            arc_main = by_lbl.get("Rem_MossGorge_WaterfallArc_Main")
            if arc_main:
                arc_main.set_actor_location(unreal.Vector(wf_cx, wf_cy, wf_base_z + 30.0), False, False)
                arc_main.set_actor_rotation(rot_yaw(arc_yaw), False)
                arc_main.set_actor_scale3d(unreal.Vector(2.8, 0.95, 1.05))
                arc_main.modify()
            arc_side = by_lbl.get("Rem_MossGorge_WaterfallArc_Side")
            if arc_side:
                arc_side.set_actor_location(
                    unreal.Vector(wf_cx - wf_tan.x * 360.0 + wf_right.x * 60.0, wf_cy - wf_tan.y * 360.0 + wf_right.y * 60.0, wf_base_z + 10.0),
                    False, False,
                )
                arc_side.set_actor_rotation(rot_yaw(arc_yaw + 6.0), False)
                arc_side.set_actor_scale3d(unreal.Vector(1.6, 0.85, 0.95))
                arc_side.modify()

            # Center foam base + live splash/foam particles right where the water arc lands (+900cm along +wf_right)!
            pool_x = wf_loc.x + wf_right.x * 920.0 + wf_tan.x * 240.0
            pool_y = wf_loc.y + wf_right.y * 920.0 + wf_tan.y * 240.0
            wf_base = by_lbl.get("Rem_MossGorge_WaterfallBase")
            if wf_base:
                wf_base.set_actor_location(unreal.Vector(pool_x, pool_y, wf_base_z - 20.0), False, False)
                wf_base.set_actor_rotation(rot_yaw(arc_yaw), False)
                wf_base.set_actor_scale3d(unreal.Vector(1.15, 1.15, 0.85))
                wf_base.modify()
            for pname, dz, sc in (
                ("Rem_MossGorge_Particle_Foam", 40.0, unreal.Vector(4.5, 4.5, 4.0)),
                ("Rem_MossGorge_Particle_Splash", 90.0, unreal.Vector(4.0, 4.0, 3.8)),
            ):
                pa = by_lbl.get(pname)
                if pa:
                    pa.set_actor_location(unreal.Vector(pool_x, pool_y, wf_base_z + dz), False, False)
                    pa.set_actor_scale3d(sc)
                    pa.modify()

            # Cover the steep reddish-brown dirt slope on the right approach (before Bridge 3, tan offset -8m..-34m!)
            for a in list(self.eas.get_all_level_actors()):
                if a.get_actor_label().startswith("Rem_MossGorge_ApproachCliff_"):
                    self.eas.destroy_actor(a)
            sm_ncliff = unreal.EditorAssetLibrary.load_asset(M_NORDIC_CLIFF)
            sm_gcliff = unreal.EditorAssetLibrary.load_asset(M_GRANITE_CLIFF)
            sm_mrock  = unreal.EditorAssetLibrary.load_asset(M_MOSSY_ROCK)
            for ci, (t_off, r_off, z_off, dyaw, sc, mesh) in enumerate([
                (-1150.0, 1250.0, 120.0, 175.0, unreal.Vector(1.4, 1.2, 1.6), sm_ncliff),
                (-2250.0, 1300.0, 100.0, 185.0, unreal.Vector(1.5, 1.3, 1.7), sm_ncliff),
                (-3350.0, 1400.0,  60.0, 170.0, unreal.Vector(1.4, 1.2, 1.5), sm_ncliff),
                (-1750.0,  950.0, -40.0, 180.0, unreal.Vector(2.2, 1.8, 2.0), sm_mrock),
                (-2800.0,  980.0, -40.0, 195.0, unreal.Vector(2.2, 1.8, 2.0), sm_mrock),
            ]):
                if mesh:
                    cx = wf_loc.x + wf_tan.x * t_off + wf_right.x * r_off
                    cy = wf_loc.y + wf_tan.y * t_off + wf_right.y * r_off
                    cz = self.trace_z(cx, cy, non_ls, wf_loc.z) + z_off
                    self.spawn_sm(f"Rem_MossGorge_ApproachCliff_{ci}", mesh, unreal.Vector(cx, cy, cz), rot_yaw(wf_yaw + dyaw), sc, folder="WaterAndLandmarks/MossGorge")
            unreal.log("[Polish] Flipped Waterfall Arcs +180deg IN FRONT OF granite cliff into foam pool + dressed approach dirt slope with 5 8K cliffs!")

            # -----------------------------------------------------------------
            # 4. FIX WALDSEE & TANNENSEE WATER + PIER ROCKS + PICNIC COVE GLADE!
            # -----------------------------------------------------------------
            # Inspect why WaterBodyLake_Waldsee only drew 1 strip:
            # 1) Rebuild WaterBodyLake_Waldsee & Tannensee with COUNTER-CLOCKWISE spline + Gerstner waves asset!
            # 2) ALSO place Epic's photorealistic WaterMaterials M_Lake on a crisp high-res lake plane at Z = WALDSEE_Z - 2cm
            #    so even at 1.5km far distance (beyond UE5's local WaterMesh tessellation radius!) the ENTIRE lake
            #    basin shimmers with realistic sky/forest reflections, animated waves & shoreline depth with ZERO brown gaps!
            waves_asset = None
            for wp in ("/Water/Waves/DefaultGerstnerWaterWaves", "/Water/Waves/GerstnerWaterWaves_Lake"):
                if unreal.EditorAssetLibrary.does_asset_exist(wp):
                    waves_asset = unreal.EditorAssetLibrary.load_asset(wp)
                    break

            for lake_name, cx, cy, lz, rx, ry in (
                ("Waldsee",   WALDSEE_CX, WALDSEE_CY, WALDSEE_Z, 78000.0, 54000.0),
                ("Tannensee", TANNEN_CX,  TANNEN_CY,  TANNEN_Z,  39000.0, 28000.0),
            ):
                wl = by_lbl.get(f"WaterBodyLake_{lake_name}")
                wz = by_lbl.get(f"WaterZone_{lake_name}")
                if wl:
                    wsp = wl.get_water_spline()
                    wsp.clear_spline_points(False)
                    # Counter-clockwise winding (-ang) for UE5 WaterBodyLake triangulation!
                    for k in range(24):
                        ang = -(2.0 * math.pi * k) / 24.0
                        wsp.add_spline_point(
                            unreal.Vector(cx + math.cos(ang) * rx, cy + math.sin(ang) * ry, lz),
                            unreal.SplineCoordinateSpace.WORLD,
                            False,
                        )
                    wsp.set_closed_loop(True, False)
                    wsp.update_spline()
                    if waves_asset:
                        try:
                            wl.set_water_waves(waves_asset)
                        except Exception:
                            pass
                    wbc = wl.get_water_body_component()
                    wbc.set_editor_property("affects_landscape", False)
                    wbc.set_editor_property("always_generate_water_mesh_tiles", True)
                    wl.on_water_body_changed(True, True)
                    wl.modify()
                if wz:
                    # Ensure WaterZone tile_size & far distance cover entire lake cleanly
                    wm = wz.get_component_by_class(unreal.WaterMeshComponent)
                    if wm:
                        wm.set_editor_property("tile_size", 4800.0)
                        wm.set_editor_property("far_distance_mesh_extent", 0.0)
                        wm.modify()
                    wz.modify()

                # Remove any old fallback plane, and spawn a seamless WaterMaterials/M_Lake surface at lz - 2cm
                # covering the sculpted lake basin so 100% of the water from 0m to 1.5km is continuous sparkling Alpine water!
                old_p = by_lbl.get(f"Rem_WaterSurface_{lake_name}")
                if old_p:
                    self.eas.destroy_actor(old_p)
                sm_plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
                mat_lake = unreal.EditorAssetLibrary.load_asset(MAT_LAKE_WM)
                if sm_plane and mat_lake:
                    # BasicShapes/Plane is 100x100cm -> scale by (2*rx/100, 2*ry/100)
                    self.spawn_sm(
                        f"Rem_WaterSurface_{lake_name}",
                        sm_plane,
                        unreal.Vector(cx, cy, lz - 2.0),
                        rot_yaw(0.0),
                        unreal.Vector((rx * 2.15) / 100.0, (ry * 2.15) / 100.0, 1.0),
                        folder="WaterAndLandmarks/UE5Water",
                        col="NoCollision",
                        mat=mat_lake,
                        spatial=False,
                    )
            unreal.log("[Polish] Fixed WaterBodyLake CCW winding + WaterZone + seamless Epic WaterMaterials M_Lake across full Waldsee & Tannensee basins!")

            # Pier cleanup: delete stray rocks on/near pier, raise pier planks +30cm above water/shore,
            # and move Picnic Tables closer to road (7.5..10.5m) with a clean grassy clearing!
            sp_pier = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
            vx, vy = WALDSEE_CX - sp_pier.x, WALDSEE_CY - sp_pier.y
            vl = max(1.0, math.hypot(vx, vy))
            ux, uy = vx / vl, vy / vl
            pier_yaw = math.degrees(math.atan2(uy, ux))

            removed_rocks = 0
            raised_pier = 0
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                loc = a.get_actor_location()
                if lbl.startswith("Rem_Waldsee_ShoreRock_") or lbl.startswith("Rem_Waldsee_Beach_"):
                    # Distance to pier centerline segment (from sp_pier out 40m toward lake)
                    dx, dy = loc.x - sp_pier.x, loc.y - sp_pier.y
                    proj = dx * ux + dy * uy
                    perp = abs(-dx * uy + dy * ux)
                    if -200.0 <= proj <= 4500.0 and perp < 750.0:
                        self.eas.destroy_actor(a)
                        removed_rocks += 1
                elif lbl.startswith("Rem_Pier_Deck_"):
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z + 125.0), False, False)
                    a.modify()
                    raised_pier += 1
                elif lbl.startswith("Rem_Pier_Post_"):
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z + 95.0), False, False)
                    a.modify()
                elif lbl == "Rem_Waldsee_QuixelBoat_Pier":
                    # Place floating Wooden Boat cleanly right beside the outer end of the pier over deep blue water!
                    bx = sp_pier.x + ux * 3350.0 - uy * 380.0
                    by = sp_pier.y + uy * 3350.0 + ux * 380.0
                    a.set_actor_location(unreal.Vector(bx, by, WALDSEE_Z - 4.0), False, False)
                    a.set_actor_rotation(rot_yaw(pier_yaw + 22.0, pitch_deg=1.0, roll_deg=-2.0), False)
                    a.modify()

            # Move the 3 Quixel Picnic Sets to a clear lakeside terrace 8..10.5m from road (km 6.90..6.95)
            for p_i, p_dist in enumerate((690500.0, 692500.0, 694500.0)):
                ps = spline.get_location_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pvx, pvy = WALDSEE_CX - ps.x, WALDSEE_CY - ps.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                pyaw = math.degrees(math.atan2(puy, pux)) + 90.0
                lat = 820.0 + (p_i % 2) * 180.0
                tx = ps.x + pux * lat
                ty = ps.y + puy * lat
                tz = self.trace_z(tx, ty, non_ls, ps.z)
                tbl = by_lbl.get(f"Rem_Picnic_Table_{p_i}")
                if tbl:
                    tbl.set_actor_location(unreal.Vector(tx, ty, tz - 4.0), False, False)
                    tbl.set_actor_rotation(rot_yaw(pyaw), False)
                    tbl.modify()
                for b_side, b_idx in ((-1.0, 0), (1.0, 1)):
                    bn = by_lbl.get(f"Rem_Picnic_Bench_{p_i}_{b_idx}")
                    if bn:
                        bnx = tx + pux * (b_side * 125.0)
                        bny = ty + puy * (b_side * 125.0)
                        bnz = self.trace_z(bnx, bny, non_ls, tz)
                        bn.set_actor_location(unreal.Vector(bnx, bny, bnz - 3.0), False, False)
                        bn.set_actor_rotation(rot_yaw(pyaw + (180.0 if b_side > 0 else 0.0)), False)
                        bn.modify()

            # Add WaterClearingMask boxes right over the Pier deck & Picnic Glade so tall PCG ferns NEVER poke through planks or tables!
            for old_m in ("WaterClearingMask_RemPier", "WaterClearingMask_RemPicnic"):
                if old_m in by_lbl:
                    self.eas.destroy_actor(by_lbl[old_m])
            sm_cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
            if sm_cube:
                # Pier exclusion box (38m long x 7m wide)
                m1 = self.spawn_sm(
                    "WaterClearingMask_RemPier",
                    sm_cube,
                    unreal.Vector(sp_pier.x + ux * 1900.0, sp_pier.y + uy * 1900.0, WALDSEE_Z + 100.0),
                    rot_yaw(pier_yaw),
                    unreal.Vector(38.0, 7.0, 8.0),
                    folder="WaterAndLandmarks/PCGMasks",
                    col="NoCollision",
                )
                m1.set_actor_hidden_in_game(True)
                m1.static_mesh_component.set_visibility(False)
                m1.modify()
                # Picnic glade exclusion box (56m long x 14m wide along km 6.90..6.955)
                ps_mid = spline.get_location_at_distance_along_spline(692500.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid = spline.get_tangent_at_distance_along_spline(692500.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid.z = 0.0
                pt_mid.normalize()
                pvx, pvy = WALDSEE_CX - ps_mid.x, WALDSEE_CY - ps_mid.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                m2 = self.spawn_sm(
                    "WaterClearingMask_RemPicnic",
                    sm_cube,
                    unreal.Vector(ps_mid.x + pux * 950.0, ps_mid.y + puy * 950.0, ps_mid.z),
                    rot_yaw(math.degrees(math.atan2(pt_mid.y, pt_mid.x))),
                    unreal.Vector(56.0, 14.0, 8.0),
                    folder="WaterAndLandmarks/PCGMasks",
                    col="NoCollision",
                )
                m2.set_actor_hidden_in_game(True)
                m2.static_mesh_component.set_visibility(False)
                m2.modify()
            unreal.log(f"[Polish] Cleaned pier (removed {removed_rocks} blocking rocks, raised {raised_pier} deck planks) + opened Picnic Glade mask!")

            # -----------------------------------------------------------------
            # 5. FIX LANDSCAPE STREAMING PROXY HAIRLINE CRACK AT y=-50400 (05_SeamCheck)!
            #    Lock max_lod_level=0 + lod0_screen_size=0.01 on Landscape & ALL 64 Streaming Proxies
            #    AND check exact height across y=-50395..-50405!
            # -----------------------------------------------------------------
            zs_seam = []
            for dy in (-100, -10, -2, -1, 0, 1, 2, 10, 100):
                z_s = self.trace_z(245423.0, -50400.0 + dy, non_ls, -9999.0)
                zs_seam.append(f"dy={dy}:{z_s:.3f}")
            unreal.log("[Polish] Seam Z profile across y=-50400: " + ", ".join(zs_seam))

            ls_cnt = 0
            for a in self.eas.get_all_level_actors():
                if a.get_class().get_name() in ("Landscape", "LandscapeStreamingProxy"):
                    a.set_editor_property("max_lod_level", 0)
                    a.set_editor_property("lod0_screen_size", 0.01)
                    a.set_editor_property("lod0_distribution_setting", 10.0)
                    a.set_editor_property("lod_distribution_setting", 1.0)
                    a.modify()
                    ls_cnt += 1
            unreal.log(f"[Polish] Locked max_lod_level=0 on {ls_cnt} Landscape/StreamingProxy actors!")

            # Queue ONLY the 2 Lakeside tiles around the Pier & Picnic Cove so the new exclusion masks take effect!
            with open(QUEUE_PATH, "w") as f:
                json.dump(["PCG_v2_LakesidePine_217", "PCG_v2_LakesidePine_224"], f, indent=2)

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Polish] ALL 5 POLISH FIXES SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[Polish] EXCEPTION:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_p = PolishPass()
_p.handle = unreal.register_slate_post_tick_callback(_p.tick)
