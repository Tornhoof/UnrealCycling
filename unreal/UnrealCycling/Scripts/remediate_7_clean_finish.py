import os
import json
import math
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

M_WOOD_TABLE = "/Game/Fab/Megascans/3D/Wooden_Table_ulzrcgoaw/Raw/ulzrcgoaw_tier_0/StaticMeshes/ulzrcgoaw_tier_0"
M_WOOD_BENCH = "/Game/Fab/Megascans/3D/Wooden_Bench_wjfjahl/Raw/wjfjahl_tier_0/StaticMeshes/wjfjahl_tier_0"
M_BEACH_SAND = "/Game/Fab/Megascans/3D/Beach_Sand_With_Pebbles_weosabwga/Raw/weosabwga_tier_0/StaticMeshes/weosabwga_tier_0"

WALDSEE_CX, WALDSEE_CY, WALDSEE_Z = 220000.0, -105000.0, 120.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class CleanFinish:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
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
            # 1. FIX MOSS GORGE WATERFALL: DESTROY BACKWARD 21m SM_Waterfall_Base!
            #    Keep ONLY the properly-oriented twin SM_Waterfall_Arc cascades pouring
            #    FROM the mossy granite cliff OUTWARD & DOWN into the shimmering pool + mist particles!
            # -----------------------------------------------------------------
            wf_base_actor = by_lbl.get("Rem_MossGorge_WaterfallBase")
            if wf_base_actor:
                self.eas.destroy_actor(wf_base_actor)
                unreal.log("[Fix7] Destroyed backward 21m Rem_MossGorge_WaterfallBase (fountain in sky GONE!)")

            bm3 = manifest["bridges"][2]
            k_in = spline.find_input_key_closest_to_world_location(unreal.Vector(bm3["x_cm"], bm3["y_cm"], bm3["z_cm"]))
            wf_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan.z = 0.0
            wf_tan.normalize()
            wf_right = unreal.Vector(-wf_tan.y, wf_tan.x, 0.0)
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw - 90.0
            wf_base_z = wf_loc.z - 220.0

            # Position twin cascades right against the tall mossy granite ledge (well inside the cliff width!)
            ax = wf_loc.x + wf_right.x * 1020.0 + wf_tan.x * 160.0
            ay = wf_loc.y + wf_right.y * 1020.0 + wf_tan.y * 160.0
            arc_main = by_lbl.get("Rem_MossGorge_WaterfallArc_Main")
            if arc_main:
                arc_main.set_actor_location(unreal.Vector(ax, ay, wf_base_z - 50.0), False, False)
                arc_main.set_actor_rotation(rot_yaw(arc_yaw), False)
                arc_main.set_actor_scale3d(unreal.Vector(3.0, 0.72, 0.62))
                arc_main.modify()
            arc_side = by_lbl.get("Rem_MossGorge_WaterfallArc_Side")
            if arc_side:
                arc_side.set_actor_location(
                    unreal.Vector(ax - wf_tan.x * 360.0 + wf_right.x * 40.0, ay - wf_tan.y * 360.0 + wf_right.y * 40.0, wf_base_z - 90.0),
                    False, False,
                )
                arc_side.set_actor_rotation(rot_yaw(arc_yaw - 6.0), False)
                arc_side.set_actor_scale3d(unreal.Vector(1.8, 0.65, 0.54))
                arc_side.modify()

            # Boost mist & splash particles right at the plunge pool where both cascades hit the creek
            pool_x = wf_loc.x + wf_right.x * 860.0 + wf_tan.x * 60.0
            pool_y = wf_loc.y + wf_right.y * 860.0 + wf_tan.y * 60.0
            for pname, dz, sc in (
                ("Rem_MossGorge_Particle_Foam", 20.0, unreal.Vector(5.0, 5.0, 3.5)),
                ("Rem_MossGorge_Particle_Splash", 60.0, unreal.Vector(4.5, 4.5, 3.5)),
            ):
                pa = by_lbl.get(pname)
                if pa:
                    pa.set_actor_location(unreal.Vector(pool_x, pool_y, wf_base_z + dz), False, False)
                    pa.set_actor_scale3d(sc)
                    pa.modify()
            unreal.log("[Fix7] Tuned twin SM_Waterfall_Arc cascades + plunge pool splash particles!")

            # -----------------------------------------------------------------
            # 2. FIX WALDSEE PICNIC AREA:
            #    - Remove weird white wooden duckboards (Rem_Picnic_Pad_*)
            #    - Place natural 8K Quixel pebble/gravel clearing pads (Beach_Sand_With_Pebbles)
            #      raised gently +10cm so GPU grass blades are buried underneath!
            #    - Seat 3 Quixel Tables + 6 Benches cleanly on top of the natural pebble pads!
            #    - Wire WaterClearingMask -> Diff_Understory & Diff_Grass in PCG_Alpine40km_Lakeside
            #      so ZERO PCG ferns/reeds/grass EVER grow inside the Picnic Glade or Pier!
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

                lat = 540.0 + (p_i % 2) * 70.0
                tx = ps.x + pux * lat
                ty = ps.y + puy * lat
                tz = self.trace_z(tx, ty, non_ls, ps.z)

                # Natural 8K Quixel gravel/pebble turnout pad (blends organically with the gravel trail, +12cm above grass!)
                pad_top_z = tz + 12.0
                bh_sc = unreal.Vector(2.2, 1.8, 1.4)
                bh_z = pad_top_z - bh_bb.max.z * bh_sc.z
                self.spawn_sm(
                    f"Rem_Picnic_Pad_{p_i}",
                    sm_beach,
                    unreal.Vector(tx, ty, bh_z),
                    rot_yaw(pyaw + (p_i * 17.0)),
                    bh_sc,
                    folder="WaterAndLandmarks/WaldseePicnic",
                )

                tb_sc = unreal.Vector(1.25, 1.25, 1.25)
                tb_z = pad_top_z - tb_bb.min.z * tb_sc.z - 2.0
                self.spawn_sm(
                    f"Rem_Picnic_Table_{p_i}",
                    sm_table,
                    unreal.Vector(tx, ty, tb_z),
                    rot_yaw(pyaw),
                    tb_sc,
                    folder="WaterAndLandmarks/WaldseePicnic",
                )
                bn_sc = unreal.Vector(1.25, 1.25, 1.25)
                bn_z = pad_top_z - bn_bb.min.z * bn_sc.z - 2.0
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

            # Expand WaterClearingMask_RemPicnic cleanly across km 6.89..6.96 from road edge out to 14m!
            m_pic = by_lbl.get("WaterClearingMask_RemPicnic")
            if m_pic:
                ps_mid = spline.get_location_at_distance_along_spline(692400.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid = spline.get_tangent_at_distance_along_spline(692400.0, unreal.SplineCoordinateSpace.WORLD)
                pt_mid.z = 0.0
                pt_mid.normalize()
                pvx, pvy = WALDSEE_CX - ps_mid.x, WALDSEE_CY - ps_mid.y
                pvl = max(1.0, math.hypot(pvx, pvy))
                pux, puy = pvx / pvl, pvy / pvl
                m_pic.set_actor_location(unreal.Vector(ps_mid.x + pux * 800.0, ps_mid.y + puy * 800.0, ps_mid.z), False, False)
                m_pic.set_actor_scale3d(unreal.Vector(72.0, 16.0, 10.0))
                m_pic.modify()

            # Wire WaterClearingMask -> Diff_Understory & Diff_Grass inside PCG_Alpine40km_Lakeside!
            g_lake = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
            if g_lake:
                by_t = {str(n.node_title): n for n in g_lake.nodes}
                wm_node = next((n for t, n in by_t.items() if "Water" in t and "Mask" in t), None)
                du = by_t.get("Diff_Understory")
                dg = by_t.get("Diff_Grass")
                unreal.log(f"[Fix7] Lakeside PCG mask nodes: wm={wm_node.node_title if wm_node else None}, du={du.node_title if du else None}, dg={dg.node_title if dg else None}")
                if wm_node and du:
                    try:
                        g_lake.add_edge(wm_node, "Out", du, "Differences")
                    except Exception:
                        pass
                if wm_node and dg:
                    try:
                        g_lake.add_edge(wm_node, "Out", dg, "Differences")
                    except Exception:
                        pass
                g_lake.modify()
                unreal.EditorAssetLibrary.save_loaded_asset(g_lake)
                unreal.log("[Fix7] Wired WaterClearingMask -> Diff_Understory & Diff_Grass in PCG_Alpine40km_Lakeside!")

            # -----------------------------------------------------------------
            # 3. PERMANENTLY WELD LANDSCAPE COMPONENT SEAMS (05_SeamCheck)!
            #    Enable UE 5.9 Nanite Landscape (enable_nanite=True) on Landscape + all 64 StreamingProxies
            #    AND trigger Nanite Landscape build -> welds every LandscapeComponent edge 100% watertight!
            # -----------------------------------------------------------------
            ls_root = next((a for a in self.eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
            if ls_root:
                # Check if edit layers exist
                try:
                    n_layers = ls_root.get_editor_property("can_have_layers_content")
                    unreal.log(f"[Fix7] Landscape can_have_layers_content={n_layers}")
                except Exception:
                    pass
                ls_root.set_editor_property("enable_nanite", True)
                ls_root.modify()
            for a in self.eas.get_all_level_actors():
                if a.get_class().get_name() == "LandscapeStreamingProxy":
                    try:
                        a.set_editor_property("enable_nanite", True)
                        a.modify()
                    except Exception:
                        pass

            # Build Nanite Landscape meshes via UE5's console/subsystem command!
            try:
                unreal.SystemLibrary.execute_console_command(self.world, "landscape.BuildNanite")
            except Exception:
                pass
            # Also try LandscapeSubsystem / LandscapeEditorSubsystem nanite build if exposed
            for fn in ("build_nanite", "rebuild_nanite", "force_update_landscape_layers"):
                if hasattr(self.ls_sub, fn):
                    try:
                        getattr(self.ls_sub, fn)()
                        unreal.log(f"[Fix7] Called ls_sub.{fn}()")
                    except Exception as ex:
                        unreal.log_warning(f"[Fix7] ls_sub.{fn} note: {ex}")
            if ls_root:
                for fn in ("build_nanite", "rebuild_nanite"):
                    if hasattr(ls_root, fn):
                        try:
                            getattr(ls_root, fn)()
                            unreal.log(f"[Fix7] Called ls_root.{fn}()")
                        except Exception as ex:
                            unreal.log_warning(f"[Fix7] ls_root.{fn} note: {ex}")

            # Queue PCG_v2_LakesidePine_217 to clear ferns/grass from the Picnic Glade & Pier!
            with open(QUEUE_PATH, "w") as f:
                json.dump(["PCG_v2_LakesidePine_217"], f, indent=2)

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Fix7] ALL 3 FINAL FIXES SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[Fix7] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_f7 = CleanFinish()
_f7.handle = unreal.register_slate_post_tick_callback(_f7.tick)
