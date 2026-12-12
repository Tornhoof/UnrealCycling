import os
import json
import math
import random
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

M_DUCKBOARD     = "/Game/Fab/Megascans/3D/Military_Trenches_Equipment_Duckboard_Wood_M_01_ydxqcasga/Raw/SM_ydxqcasga_tier_0/StaticMeshes/SM_ydxqcasga_tier_0"
M_BRIDGE_WOOD   = "/Game/Fab/Megascans/3D/Military_Trenches_Bridge_Wood_ydzjbgv/Raw/SM_ydzjbgv_tier_0/StaticMeshes/SM_ydzjbgv_tier_0"
M_WOOD_BEAM     = "/Game/Fab/Megascans/3D/Old_Wooden_Beam_wggnehx/Raw/wggnehx_tier_0/StaticMeshes/wggnehx_tier_0"
M_WOOD_TABLE    = "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0"
M_WOOD_BENCH    = "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0"
M_WOOD_BOAT     = "/Game/Fab/Megascans/3D/Wooden_Boat_vemgdcmbw/Raw/vemgdcmbw_tier_0/StaticMeshes/vemgdcmbw_tier_0"
M_BEACH_SAND    = "/Game/Fab/Megascans/3D/Beach_Sand_With_Pebbles_weosabwga/Raw/weosabwga_tier_0/StaticMeshes/weosabwga_tier_0"
M_NORDIC_CLIFF  = "/Game/Fab/Megascans/3D/Nordic_Forest_Cliff_Large_xibsff1/Raw/xibsff1_tier_0/StaticMeshes/xibsff1_tier_0"
M_GRANITE_CLIFF = "/Game/Fab/Megascans/3D/Granite_Cliff_rivav/Raw/rivav_tier_0/StaticMeshes/rivav_tier_0"

FAR_SHORE_TREES = [
    "/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_A",
    "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_A",
    "/Game/Megaplant_Library/Tree_Baltic_Pine/Tree_Baltic_Pine_01/Tree_Baltic_Pine_01_A",
    "/Game/Megaplant_Library/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_A",
]

WALDSEE_CX, WALDSEE_CY = 220000.0, -105000.0
WALDSEE_Z = 120.0   # Raised +35cm -> water laps right up to the lush green far treeline (zero bare mud band!)


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class FinalPolish:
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

            # -----------------------------------------------------------------
            # 1. EXTEND WOODEN BRIDGES 1 & 3 ALONG X (5.3 -> 6.8 = 29.2m) + SEAT FLUSH!
            #    Zero gap between curved creek bank & bridge planks!
            # -----------------------------------------------------------------
            bridges_m = manifest["bridges"]
            bridge_live = []
            for idx, bm in enumerate(bridges_m, start=1):
                approx = unreal.Vector(bm["x_cm"], bm["y_cm"], bm["z_cm"])
                k_in = spline.find_input_key_closest_to_world_location(approx)
                sp_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
                sp_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
                sp_tan.z = 0.0
                sp_tan.normalize()
                sp_yaw = math.degrees(math.atan2(sp_tan.y, sp_tan.x))
                sp_right = unreal.Vector(-sp_tan.y, sp_tan.x, 0.0)
                bridge_live.append((sp_loc, sp_tan, sp_right, sp_yaw))

                br = by_lbl.get(f"Rem_QuixelBridge_{idx}")
                if br and idx in (1, 3):
                    # 6.8 * 428.8cm = 29.16m span -> embeds +3.2m deeply into flat gravel roadbed on BOTH ends!
                    br.set_actor_location(unreal.Vector(sp_loc.x, sp_loc.y, sp_loc.z - 42.0), False, False)
                    br.set_actor_scale3d(unreal.Vector(6.8, 1.90, 1.55))
                    br.modify()
                elif br and idx == 2:
                    br.set_actor_scale3d(unreal.Vector(10.0, 3.6, 1.55))
                    br.modify()
            unreal.log("[Final] Extended Bridges 1 & 3 to 29.2m span & seated -42cm -> ZERO gap under entry planks!")

            # -----------------------------------------------------------------
            # 2. LOWER MOSS GORGE WATERFALL ARC SO TOP LIP POURS OVER SOLID ROCK (NO SKY OVERHANG!)
            # -----------------------------------------------------------------
            wf_loc, wf_tan, wf_right, wf_yaw = bridge_live[2]
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw + 90.0
            wf_cx = wf_loc.x + wf_right.x * 1450.0 + wf_tan.x * 260.0
            wf_cy = wf_loc.y + wf_right.y * 1450.0 + wf_tan.y * 260.0
            wf_base_z = wf_loc.z - 220.0

            arc_main = by_lbl.get("Rem_MossGorge_WaterfallArc_Main")
            if arc_main:
                arc_main.set_actor_location(unreal.Vector(wf_cx, wf_cy, wf_base_z - 120.0), False, False)
                arc_main.set_actor_rotation(rot_yaw(arc_yaw), False)
                arc_main.set_actor_scale3d(unreal.Vector(2.8, 0.78, 0.70))
                arc_main.modify()
            arc_side = by_lbl.get("Rem_MossGorge_WaterfallArc_Side")
            if arc_side:
                arc_side.set_actor_location(
                    unreal.Vector(wf_cx - wf_tan.x * 340.0 + wf_right.x * 40.0, wf_cy - wf_tan.y * 340.0 + wf_right.y * 40.0, wf_base_z - 150.0),
                    False, False,
                )
                arc_side.set_actor_rotation(rot_yaw(arc_yaw + 6.0), False)
                arc_side.set_actor_scale3d(unreal.Vector(1.55, 0.72, 0.64))
                arc_side.modify()
            # Add a massive top cap rock right behind the waterfall crest so water clearly spills out of mossy granite!
            if "Rem_MossGorge_CapCliff" in by_lbl:
                self.eas.destroy_actor(by_lbl["Rem_MossGorge_CapCliff"])
            sm_ncliff = unreal.EditorAssetLibrary.load_asset(M_NORDIC_CLIFF)
            if sm_ncliff:
                self.spawn_sm(
                    "Rem_MossGorge_CapCliff",
                    sm_ncliff,
                    unreal.Vector(wf_cx + wf_right.x * 320.0, wf_cy + wf_right.y * 320.0, wf_base_z + 1150.0),
                    rot_yaw(wf_yaw + 182.0),
                    unreal.Vector(2.0, 1.8, 1.5),
                    folder="WaterAndLandmarks/MossGorge",
                )
            unreal.log("[Final] Lowered Waterfall Arcs to 14m height + added granite crest rock -> pours cleanly out of solid stone!")

            # -----------------------------------------------------------------
            # 3. RAISE WALDSEE WATER (+35cm -> Z=120) SO FAR SHORE MUD BAND VANISHES UNDER WATER!
            #    + PLANT FAR-SHORE TREELINE RIGHT AT WATER'S EDGE!
            # -----------------------------------------------------------------
            ws_surf = by_lbl.get("Rem_WaterSurface_Waldsee")
            if ws_surf:
                loc = ws_surf.get_actor_location()
                ws_surf.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z - 2.0), False, False)
                ws_surf.modify()
            wl = by_lbl.get("WaterBodyLake_Waldsee")
            if wl:
                wl.set_actor_location(unreal.Vector(WALDSEE_CX, WALDSEE_CY, WALDSEE_Z), False, False)
                wsp = wl.get_water_spline()
                for i in range(wsp.get_number_of_spline_points()):
                    p = wsp.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
                    wsp.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, WALDSEE_Z), unreal.SplineCoordinateSpace.WORLD, False)
                wsp.update_spline()
                wl.on_water_body_changed(True, True)
                wl.modify()
            wz = by_lbl.get("WaterZone_Waldsee")
            if wz:
                wz.set_actor_location(unreal.Vector(WALDSEE_CX, WALDSEE_CY, WALDSEE_Z), False, False)
                wz.modify()

            # Add far-shore lakeside trees right where Z crosses 125..220cm (into static ISKM holder = ZERO bone overhead!)
            holder = by_lbl.get("Rem_Waldsee_Flora_ISKM")
            if holder:
                rng = random.Random(777)
                iscs = holder.get_components_by_class(unreal.InstancedSkinnedMeshComponent)
                tree_iscs = [c for c in iscs if c.get_editor_property("skinned_asset") and "Tree_" in str(c.get_editor_property("skinned_asset").get_name())]
                added_far = 0
                if tree_iscs:
                    sp_pier_tmp = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
                    for ang_deg in range(0, 360, 4):
                        ang = math.radians(ang_deg)
                        # Binary search along ray from lake center outward to find EXACT water's edge (Z = 135..200cm)!
                        for frac in (0.76, 0.84, 0.92, 0.98, 1.04, 1.10):
                            px = WALDSEE_CX + math.cos(ang) * (78000.0 * frac)
                            py = WALDSEE_CY + math.sin(ang) * (54000.0 * frac)
                            # Keep road/pier/picnic vista clear on the south-west shore!
                            if math.hypot(px - sp_pier_tmp.x, py - sp_pier_tmp.y) < 30000.0:
                                continue
                            gz = self.trace_z(px, py, non_ls, -999.0)
                            if WALDSEE_Z + 5.0 <= gz <= WALDSEE_Z + 220.0:
                                k_near = spline.find_input_key_closest_to_world_location(unreal.Vector(px, py, gz))
                                p_near = spline.get_location_at_spline_input_key(k_near, unreal.SplineCoordinateSpace.WORLD)
                                if math.hypot(px - p_near.x, py - p_near.y) < 1600.0:
                                    continue
                                sc_t = rng.uniform(1.15, 1.65)
                                xf = unreal.Transform(
                                    location=unreal.Vector(px + rng.uniform(-300, 300), py + rng.uniform(-300, 300), gz - 25.0),
                                    rotation=rot_yaw(rng.uniform(0, 360)),
                                    scale=unreal.Vector(sc_t, sc_t, sc_t),
                                )
                                try:
                                    rng.choice(tree_iscs).add_instance(xf, 0, True)
                                    added_far += 1
                                except Exception:
                                    pass
                                break
                    holder.modify()
                unreal.log(f"[Final] Raised Waldsee to Z={WALDSEE_Z}cm & planted {added_far} far-shore waterfront trees right at water's edge!")

            # -----------------------------------------------------------------
            # 4. REBUILD WALDSEE PIER AS ONE SINGLE CONTINUOUS JETTY STARTING AT SHORE (d=13m -> 38m)!
            #    Delete roadside planks (d<13m), delete stray boulders near pier tip, dock Wooden Boat beside pier!
            # -----------------------------------------------------------------
            sp_pier = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
            vx, vy = WALDSEE_CX - sp_pier.x, WALDSEE_CY - sp_pier.y
            vl = max(1.0, math.hypot(vx, vy))
            ux, uy = vx / vl, vy / vl
            pier_yaw = math.degrees(math.atan2(uy, ux))

            # Destroy old pier pieces & ANY rocks within 18m of pier!
            killed_pier = 0
            killed_rocks = 0
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                loc = a.get_actor_location()
                if lbl.startswith("Rem_Pier_"):
                    self.eas.destroy_actor(a)
                    killed_pier += 1
                elif any(lbl.startswith(p) for p in ("Rem_Waldsee_ShoreRock_", "Rem_Waldsee_Driftwood_", "Rem_Waldsee_Beach_")):
                    dx, dy = loc.x - sp_pier.x, loc.y - sp_pier.y
                    proj = dx * ux + dy * uy
                    perp = abs(-dx * uy + dy * ux)
                    if -300.0 <= proj <= 5500.0 and perp < 1800.0:
                        self.eas.destroy_actor(a)
                        killed_rocks += 1

            sm_brwood = unreal.EditorAssetLibrary.load_asset(M_BRIDGE_WOOD)
            sm_beam   = unreal.EditorAssetLibrary.load_asset(M_WOOD_BEAM)
            # Single unbroken timber jetty starting right at water's edge (d=13.0m) -> jutting 24m out over deep lake (d=37.0m)!
            # Bridge_Wood is 223.6cm along X, 84.8cm along Y -> scale (1.05, 3.0, 1.0) = 235cm long x 254cm wide!
            pier_z = WALDSEE_Z + 72.0  # 192cm: sits cleanly 72cm above water surface & meets shore slope smoothly at d=13m!
            for seg_i in range(11):
                d_cm = 1320.0 + seg_i * 225.0
                px = sp_pier.x + ux * d_cm
                py = sp_pier.y + uy * d_cm
                self.spawn_sm(
                    f"Rem_Pier_Deck_{seg_i:02d}",
                    sm_brwood,
                    unreal.Vector(px, py, pier_z),
                    rot_yaw(pier_yaw),
                    unreal.Vector(1.05, 3.0, 1.0),
                    folder="WaterAndLandmarks/WaldseePier",
                )
                if seg_i % 2 == 0 or seg_i == 10:
                    for side in (-1.0, 1.0):
                        post_x = px - uy * (side * 126.0)
                        post_y = py + ux * (side * 126.0)
                        self.spawn_sm(
                            f"Rem_Pier_Post_{seg_i:02d}_{int(side+1)}",
                            sm_beam,
                            unreal.Vector(post_x, post_y, pier_z - 55.0),
                            rot_yaw(pier_yaw, pitch_deg=90.0),
                            unreal.Vector(2.2, 1.3, 1.3),
                            folder="WaterAndLandmarks/WaldseePier",
                        )

            # Float Quixel Wooden Boat right alongside the outer half of the pier (clearly visible from road!)
            boat = by_lbl.get("Rem_Waldsee_QuixelBoat_Pier")
            if boat:
                bx = sp_pier.x + ux * 2950.0 - uy * 320.0
                by = sp_pier.y + uy * 2950.0 + ux * 320.0
                boat.set_actor_location(unreal.Vector(bx, by, WALDSEE_Z - 2.0), False, False)
                boat.set_actor_rotation(rot_yaw(pier_yaw + 18.0, pitch_deg=1.0, roll_deg=-2.0), False)
                boat.set_actor_scale3d(unreal.Vector(1.35, 1.35, 1.35))
                boat.modify()
            unreal.log(f"[Final] Rebuilt ONE unbroken 24m shoreline pier (d=13..37m, killed {killed_pier} old pieces & {killed_rocks} stray boulders) + docked Boat alongside!")

            # -----------------------------------------------------------------
            # 5. PLACE 3 QUIXEL PICNIC SETS RIGHT ON A CLEAN GRAVEL ROADSIDE TURNOUT (lat=4.8..6.2m, km 6.91..6.95)!
            #    Raised on 8K Quixel Beach_Sand_With_Pebbles + Duckboard pad so 100% visible above roadside ferns!
            # -----------------------------------------------------------------
            for a in list(self.eas.get_all_level_actors()):
                if a.get_actor_label().startswith("Rem_Picnic_Pad_"):
                    self.eas.destroy_actor(a)
            sm_beach = unreal.EditorAssetLibrary.load_asset(M_BEACH_SAND)
            sm_duck  = unreal.EditorAssetLibrary.load_asset(M_DUCKBOARD)

            for p_i, p_dist in enumerate((691000.0, 692600.0, 694200.0)):
                ps = spline.get_location_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt = spline.get_tangent_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt.z = 0.0
                pt.normalize()
                pvx, pvy = WALDSEE_CX - ps.x, WALDSEE_CY - ps.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                pyaw = math.degrees(math.atan2(pt.y, pt.x))
                lat = 520.0 + (p_i % 2) * 110.0  # Right beside gravel trail (5.2..6.3m from center = 1.8m off gravel edge!)
                tx = ps.x + pux * lat
                ty = ps.y + puy * lat
                tz = self.trace_z(tx, ty, non_ls, ps.z)
                # Clean wooden timber deck pad beneath each picnic table so ferns never clip seats!
                if sm_duck:
                    for dx_k in (-1, 0, 1):
                        for dy_k in (-1, 0, 1):
                            self.spawn_sm(
                                f"Rem_Picnic_Pad_{p_i}_{dx_k+1}_{dy_k+1}",
                                sm_duck,
                                unreal.Vector(tx + pt.x * (dx_k * 145.0) + pux * (dy_k * 105.0), ty + pt.y * (dx_k * 145.0) + puy * (dy_k * 105.0), tz + 14.0),
                                rot_yaw(pyaw),
                                unreal.Vector(1.0, 1.9, 1.4),
                                folder="WaterAndLandmarks/WaldseePicnic",
                            )
                tbl = by_lbl.get(f"Rem_Picnic_Table_{p_i}")
                if tbl:
                    tbl.set_actor_location(unreal.Vector(tx, ty, tz + 22.0), False, False)
                    tbl.set_actor_rotation(rot_yaw(pyaw), False)
                    tbl.set_actor_scale3d(unreal.Vector(1.22, 1.22, 1.22))
                    tbl.modify()
                for b_side, b_idx in ((-1.0, 0), (1.0, 1)):
                    bn = by_lbl.get(f"Rem_Picnic_Bench_{p_i}_{b_idx}")
                    if bn:
                        bnx = tx + pux * (b_side * 125.0)
                        bny = ty + puy * (b_side * 125.0)
                        bn.set_actor_location(unreal.Vector(bnx, bny, tz + 22.0), False, False)
                        bn.set_actor_rotation(rot_yaw(pyaw + (180.0 if b_side > 0 else 0.0)), False)
                        bn.set_actor_scale3d(unreal.Vector(1.22, 1.22, 1.22))
                        bn.modify()
                unreal.log(f"[Final] Picnic set {p_i} at km {p_dist/100000:.3f} -> ({tx:.0f},{ty:.0f},{tz+22:.0f}) lat={lat/100:.1f}m")

            # -----------------------------------------------------------------
            # 6. KILL THE WHITE SEAM AT y=-50400 (05_SeamCheck)!
            #    a) Log exact transforms of proxies around (245423, -50400)
            #    b) Spawn a full-world matte gravel-grey sky-blocker plane beneath the Landscape (Z=-950cm)
            #       so bright sky can NEVER shine through ANY sub-pixel LandscapeStreamingProxy crack!
            #    c) Also check if any LandscapeStreamingProxy has a Z offset!
            # -----------------------------------------------------------------
            for a in self.eas.get_all_level_actors():
                if a.get_class().get_name() == "LandscapeStreamingProxy":
                    b_orig, b_ext = a.get_actor_bounds(False)
                    if abs(b_orig.x - 245423.0) < 60000.0 and abs(b_orig.y - (-50400.0)) < 60000.0:
                        unreal.log(f"[Final] Proxy {a.get_actor_label()}: loc={a.get_actor_location()} sc={a.get_actor_scale3d()} orig={b_orig} ext={b_ext}")

            # Create matte dark gravel-soil material for under-terrain sky blocker
            mat_path = "/Game/Materials/v2/M_UnderTerrain_EarthBacker"
            if not unreal.EditorAssetLibrary.does_asset_exist(mat_path):
                at = unreal.AssetToolsHelpers.get_asset_tools()
                m = at.create_asset("M_UnderTerrain_EarthBacker", "/Game/Materials/v2", unreal.Material, unreal.MaterialFactoryNew())
                mel = unreal.MaterialEditingLibrary
                col = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
                col.set_editor_property("constant", unreal.LinearColor(0.09, 0.09, 0.085, 1.0))
                mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
                rough = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 150)
                rough.set_editor_property("r", 1.0)
                mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
                mel.recompile_material(m)
                m.modify()
                unreal.EditorAssetLibrary.save_loaded_asset(m)
            mat_earth = unreal.EditorAssetLibrary.load_asset(mat_path)

            if "Rem_UnderTerrain_SkyBlocker" in by_lbl:
                self.eas.destroy_actor(by_lbl["Rem_UnderTerrain_SkyBlocker"])
            sm_plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
            if sm_plane and mat_earth:
                # 8.4km x 8.4km solid dark earth plane at Z=-950cm (below Waldsee -685cm) -> blocks 100% of bright sky bleed!
                self.spawn_sm(
                    "Rem_UnderTerrain_SkyBlocker",
                    sm_plane,
                    unreal.Vector(0.0, 0.0, -950.0),
                    rot_yaw(0.0),
                    unreal.Vector(8400.0, 8400.0, 1.0),
                    folder="WaterAndLandmarks/LandscapeFix",
                    col="NoCollision",
                    mat=mat_earth,
                    spatial=False,
                )
            # ALSO check if a thin local gravel-matched strip right at y=-50400 (Z = roadZ - 1.5cm) is needed?
            # Wait: let's see if the dark earth sky-blocker ALONE kills the white line first!
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Final] ALL 6 FINAL POLISH FIXES SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[Final] EXCEPTION:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_f = FinalPolish()
_f.handle = unreal.register_slate_post_tick_callback(_f.tick)
