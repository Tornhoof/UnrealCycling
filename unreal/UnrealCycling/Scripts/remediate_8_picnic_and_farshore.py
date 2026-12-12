import os
import json
import math
import random
import traceback
import unreal

QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))
M_WOOD_TABLE = "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0"
M_WOOD_BENCH = "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0"
M_BEACH_SAND = "/Game/Fab/Megascans/3D/Beach_Sand_With_Pebbles_weosabwga/Raw/weosabwga_tier_0/StaticMeshes/weosabwga_tier_0"

WALDSEE_CX, WALDSEE_CY = 220000.0, -105000.0
WALDSEE_Z = 155.0   # +35cm -> completely submerges exposed far-shore mud strip so water laps lush green treeline!


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class PicnicAndFarShore:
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
            actors = list(self.eas.get_all_level_actors())
            by_lbl = {a.get_actor_label(): a for a in actors}
            non_ls = [a for a in actors if "Landscape" not in a.get_class().get_name()]
            trail = by_lbl["CyclingTrailLoop"]
            spline = trail.get_component_by_class(unreal.SplineComponent)

            # -----------------------------------------------------------------
            # 1. INSPECT EXISTING WaterClearingMask TAGS SO OUR PICNIC MASK CLEARS 100% OF FERNS & REEDS!
            # -----------------------------------------------------------------
            ref_tags = []
            for a in actors:
                lbl = a.get_actor_label()
                if "WaterClearingMask" in lbl and not lbl.startswith("WaterClearingMask_Rem"):
                    t = list(a.tags)
                    unreal.log(f"[Fix8] Ref mask {lbl}: tags={[str(x) for x in t]} class={a.get_class().get_name()}")
                    if t:
                        ref_tags = t
                        break
            if not ref_tags:
                ref_tags = [unreal.Name("WaterClearingMask"), unreal.Name("WaterClearing")]

            # Also inspect PCG_Alpine40km_Lakeside's Get Water Clearing Mask actor filter tag!
            g_lake = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
            pcg_water_tag = None
            if g_lake:
                for n in g_lake.nodes:
                    t = str(n.node_title)
                    if "Water" in t and "Mask" in t:
                        s = n.get_settings()
                        try:
                            sel = s.get_editor_property("actor_selector")
                            pcg_water_tag = sel.get_editor_property("actor_selection_tag")
                            unreal.log(f"[Fix8] PCG node '{t}' actor_selection_tag='{pcg_water_tag}' filter={sel.get_editor_property('actor_filter')} sel={sel.get_editor_property('actor_selection')}")
                        except Exception as ex:
                            unreal.log_warning(f"[Fix8] sel inspect: {ex}")
            if pcg_water_tag and pcg_water_tag not in ref_tags:
                ref_tags.append(pcg_water_tag)

            # Apply exact PCG tag to WaterClearingMask_RemPicnic & WaterClearingMask_RemPier AND give them proper BlockAll/QueryOnly bounds!
            for mname in ("WaterClearingMask_RemPicnic", "WaterClearingMask_RemPier"):
                ma = by_lbl.get(mname)
                if ma:
                    ma.tags = list(ref_tags)
                    ma.set_actor_hidden_in_game(True)
                    # Note: keep component visible in editor bounds / valid collision query if PCG queries bounds!
                    ma.static_mesh_component.set_visibility(True)
                    ma.static_mesh_component.set_hidden_in_game(True)
                    ma.modify()
                    unreal.log(f"[Fix8] Tagged {mname} with {[str(x) for x in ref_tags]}!")

            # Also check M_Alpine40km_Landscape GPU grass mask: make sure WaterClearingMask_RemPicnic covers 100% of km 6.895..6.960!
            m_pic = by_lbl.get("WaterClearingMask_RemPicnic")
            if m_pic:
                ps_mid = spline.get_location_at_distance_along_spline(692400.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid = spline.get_tangent_at_distance_along_spline(692400.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid.z = 0.0
                pt_mid.normalize()
                pvx, pvy = WALDSEE_CX - ps_mid.x, WALDSEE_CY - ps_mid.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                m_pic.set_actor_location(unreal.Vector(ps_mid.x + pux * 850.0, ps_mid.y + puy * 850.0, ps_mid.z), False, False)
                m_pic.set_actor_rotation(rot_yaw(math.degrees(math.atan2(pt_mid.y, pt_mid.x))), False)
                m_pic.set_actor_scale3d(unreal.Vector(80.0, 18.0, 12.0))
                m_pic.modify()

            # -----------------------------------------------------------------
            # 2. RE-SEAT PICNIC TABLES & BENCHES PERFECTLY LEVEL ON BROAD FLAT PEBBLE TURNOUT PADS!
            # -----------------------------------------------------------------
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                if any(k in lbl for k in ("Rem_Picnic_Pad_", "Rem_Picnic_Table_", "Rem_Picnic_Bench_")):
                    self.eas.destroy_actor(a)

            sm_table = unreal.EditorAssetLibrary.load_asset(M_WOOD_TABLE)
            sm_bench = unreal.EditorAssetLibrary.load_asset(M_WOOD_BENCH)
            sm_beach = unreal.EditorAssetLibrary.load_asset(M_BEACH_SAND)
            tb_bb = sm_table.get_bounding_box()
            bn_bb = sm_bench.get_bounding_box()
            bh_bb = sm_beach.get_bounding_box()

            for p_i, p_dist in enumerate((690800.0, 692400.0, 694000.0)):
                ps = spline.get_location_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt = spline.get_tangent_at_distance_along_spline(p_dist, unreal.SplineCoordinateSpace.WORLD)
                pt.z = 0.0
                pt.normalize()
                pvx, pvy = WALDSEE_CX - ps.x, WALDSEE_CY - ps.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                pyaw = math.degrees(math.atan2(pt.y, pt.x))

                lat = 580.0 + (p_i % 2) * 50.0
                tx = ps.x + pux * lat
                ty = ps.y + puy * lat
                # Trace all 4 corners of the 5m x 4m pad and use MAX Z so the pad is completely level & above grass!
                z_samples = [
                    self.trace_z(tx + pt.x * dx + pux * dy, ty + pt.y * dx + puy * dy, non_ls, ps.z)
                    for dx in (-200.0, 0.0, 200.0)
                    for dy in (-180.0, 0.0, 180.0)
                ]
                pad_top_z = max(z_samples) + 10.0

                # Broad flat pebble/sand turnout pad (3.2 * 300cm = 9.6m long x 2.6 * 279cm = 7.3m wide!)
                # Slightly thicker Z (1.6 -> 26cm thick) so edges tuck cleanly into the gentle slope with zero floating!
                bh_sc = unreal.Vector(3.2, 2.6, 1.6)
                bh_z = pad_top_z - bh_bb.max.z * bh_sc.z
                self.spawn_sm(
                    f"Rem_Picnic_Pad_{p_i}",
                    sm_beach,
                    unreal.Vector(tx, ty, bh_z),
                    rot_yaw(pyaw),
                    bh_sc,
                    folder="WaterAndLandmarks/WaldseePicnic",
                )

                # Seat Table & 2 Benches squarely on top of the flat pebble pad (sunk 3cm so every leg seats firmly in pebbles!)
                tb_sc = unreal.Vector(1.25, 1.25, 1.25)
                tb_z = pad_top_z - tb_bb.min.z * tb_sc.z - 3.0
                self.spawn_sm(
                    f"Rem_Picnic_Table_{p_i}",
                    sm_table,
                    unreal.Vector(tx, ty, tb_z),
                    rot_yaw(pyaw),
                    tb_sc,
                    folder="WaterAndLandmarks/WaldseePicnic",
                )
                bn_sc = unreal.Vector(1.25, 1.25, 1.25)
                bn_z = pad_top_z - bn_bb.min.z * bn_sc.z - 3.0
                for b_side, b_idx in ((-1.0, 0), (1.0, 1)):
                    bnx = tx + pux * (b_side * 120.0)
                    bny = ty + puy * (b_side * 120.0)
                    self.spawn_sm(
                        f"Rem_Picnic_Bench_{p_i}_{b_idx}",
                        sm_bench,
                        unreal.Vector(bnx, bny, bn_z),
                        rot_yaw(pyaw + (180.0 if b_side > 0 else 0.0)),
                        bn_sc,
                        folder="WaterAndLandmarks/WaldseePicnic",
                    )
            unreal.log("[Fix8] Seated 3 Quixel Picnic Sets squarely on broad level pebble pads with tagged PCG exclusion mask!")

            # -----------------------------------------------------------------
            # 3. RAISE WALDSEE TO Z=155cm (+35cm) + PLANT DENSE CONTINUOUS FAR-SHORE TREELINE!
            #    Submerges BOTH far-left & far-right mud strips so lush green trees meet shimmering water!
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

            # Adjust pier planks (+35cm -> Z=220cm), posts, and docked wooden boat (+35cm -> Z=153cm) to match new lake level!
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                loc = a.get_actor_location()
                if lbl.startswith("Rem_Pier_Deck_"):
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z + 62.0), False, False)
                    a.modify()
                elif lbl.startswith("Rem_Pier_Post_"):
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z + 7.0), False, False)
                    a.modify()
                elif lbl == "Rem_Waldsee_QuixelBoat_Pier":
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z - 2.0), False, False)
                    a.modify()
                elif lbl == "Rem_Waldsee_QuixelBoat_Beach":
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, WALDSEE_Z + 2.0), False, False)
                    a.modify()

            # Plant dense continuous green waterfront treeline (every 1.5 deg!) all around the far shore right at water's edge!
            holder = by_lbl.get("Rem_Waldsee_Flora_ISKM")
            if holder:
                rng = random.Random(2027)
                iscs = holder.get_components_by_class(unreal.InstancedSkinnedMeshComponent)
                tree_iscs = [c for c in iscs if c.get_editor_property("skinned_asset") and "Tree_" in str(c.get_editor_property("skinned_asset").get_name())]
                added = 0
                if tree_iscs:
                    sp_pier = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
                    sp_pic  = spline.get_location_at_distance_along_spline(692400.0, unreal.SplineCoordinateSpace.WORLD)
                    for step in range(240):
                        ang = (2.0 * math.pi * step) / 240.0
                        # March outward from 0.65 to 1.15 in fine 0.025 steps to find exact waterline!
                        for s_i in range(20):
                            frac = 0.65 + s_i * 0.025
                            px = WALDSEE_CX + math.cos(ang) * (78000.0 * frac)
                            py = WALDSEE_CY + math.sin(ang) * (54000.0 * frac)
                            # Keep road/pier/picnic vista clear on south-west shore!
                            if math.hypot(px - sp_pier.x, py - sp_pier.y) < 35000.0 or math.hypot(px - sp_pic.x, py - sp_pic.y) < 35000.0:
                                continue
                            gz = self.trace_z(px, py, non_ls, -999.0)
                            if gz >= WALDSEE_Z + 2.0:
                                k_near = spline.find_input_key_closest_to_world_location(unreal.Vector(px, py, gz))
                                p_near = spline.get_location_at_spline_input_key(k_near, unreal.SplineCoordinateSpace.WORLD)
                                if math.hypot(px - p_near.x, py - p_near.y) < 1600.0:
                                    break
                                # Plant a tight cluster of 2 lush trees right at the waterline + 12m back!
                                for row_off in (0.0, 1200.0):
                                    tx_p = px + math.cos(ang) * row_off + rng.uniform(-350, 350)
                                    ty_p = py + math.sin(ang) * row_off + rng.uniform(-350, 350)
                                    tz_p = self.trace_z(tx_p, ty_p, non_ls, gz)
                                    sc_t = rng.uniform(1.25, 1.85)
                                    xf = unreal.Transform(
                                        location=unreal.Vector(tx_p, ty_p, tz_p - 30.0),
                                        rotation=rot_yaw(rng.uniform(0, 360)),
                                        scale=unreal.Vector(sc_t, sc_t, sc_t),
                                    )
                                    try:
                                        rng.choice(tree_iscs).add_instance(xf, 0, True)
                                        added += 1
                                    except Exception:
                                        pass
                                break
                    holder.modify()
                unreal.log(f"[Fix8] Raised Waldsee to Z={WALDSEE_Z}cm & planted {added} dense far-shore waterline trees!")

            with open(QUEUE_PATH, "w") as f:
                json.dump(["PCG_v2_LakesidePine_217"], f, indent=2)

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Fix8] SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[Fix8] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_f8 = PicnicAndFarShore()
_f8.handle = unreal.register_slate_post_tick_callback(_f8.tick)
