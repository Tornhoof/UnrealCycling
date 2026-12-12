import os
import json
import math
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
WALDSEE_CX, WALDSEE_CY, WALDSEE_Z = 220000.0, -105000.0, 120.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class FixWfAndPierRock:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        self.lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])
        self.ticks = 0
        self.done = False
        self.handle = None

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
            trail = by_lbl["CyclingTrailLoop"]
            spline = trail.get_component_by_class(unreal.SplineComponent)

            # 1. FLIP MOSS GORGE WATERFALL ARC +180 DEG SO WATER POURS FROM THE GRANITE CLIFF OUTWARD & DOWN!
            #    SM_Waterfall_Arc bbox: y_min=-893 (TOP crest), y_max=+92 (BOTTOM splash) -> water flows local -Y -> +Y!
            #    Local +Y has world yaw = rot_yaw + 90.
            #    We want local +Y to point in direction (-wf_right) (FROM cliff OUTWARD TOWARD the bridge/road)!
            #    Therefore rot_yaw = atan2(-wf_right.y, -wf_right.x) - 90.0!
            bm3 = manifest["bridges"][2]
            k_in = spline.find_input_key_closest_to_world_location(unreal.Vector(bm3["x_cm"], bm3["y_cm"], bm3["z_cm"]))
            wf_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan.z = 0.0
            wf_tan.normalize()
            wf_right = unreal.Vector(-wf_tan.y, wf_tan.x, 0.0)

            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw - 90.0  # Local +Y now points OUTWARD toward bridge; local -Y crest sits back on granite cliff!

            # Since bottom splash is at local y=+92 (with scale.y=0.75 -> +69cm toward road)
            # and top crest is at local y=-893 (with scale.y=0.75 -> +670cm deeper into cliff!),
            # placing actor origin at +920cm along +wf_right puts:
            #   - TOP CREST at +920 + 670 = +1590cm (embedded cleanly in the granite cliff crest!)
            #   - BOTTOM SPLASH at +920 - 69 = +851cm (plunging directly into the white foam pool at +900cm!)
            wf_base_z = wf_loc.z - 220.0
            ax = wf_loc.x + wf_right.x * 960.0 + wf_tan.x * 240.0
            ay = wf_loc.y + wf_right.y * 960.0 + wf_tan.y * 240.0

            arc_main = by_lbl.get("Rem_MossGorge_WaterfallArc_Main")
            if arc_main:
                arc_main.set_actor_location(unreal.Vector(ax, ay, wf_base_z - 60.0), False, False)
                arc_main.set_actor_rotation(rot_yaw(arc_yaw), False)
                arc_main.set_actor_scale3d(unreal.Vector(2.8, 0.78, 0.72))
                arc_main.modify()

            arc_side = by_lbl.get("Rem_MossGorge_WaterfallArc_Side")
            if arc_side:
                arc_side.set_actor_location(
                    unreal.Vector(ax - wf_tan.x * 360.0 + wf_right.x * 40.0, ay - wf_tan.y * 360.0 + wf_right.y * 40.0, wf_base_z - 90.0),
                    False, False,
                )
                arc_side.set_actor_rotation(rot_yaw(arc_yaw - 5.0), False)
                arc_side.set_actor_scale3d(unreal.Vector(1.55, 0.72, 0.66))
                arc_side.modify()

            # Ensure cap cliff sits right behind the top crest (+1680cm) so zero gap behind water top!
            cap = by_lbl.get("Rem_MossGorge_CapCliff")
            if cap:
                cap.set_actor_location(
                    unreal.Vector(wf_loc.x + wf_right.x * 1750.0 + wf_tan.x * 220.0, wf_loc.y + wf_right.y * 1750.0 + wf_tan.y * 220.0, wf_base_z + 1100.0),
                    False, False,
                )
                cap.modify()
            unreal.log(f"[FixWf] Flipped Waterfall Arcs to arc_yaw={arc_yaw:.1f} -> pours FROM cliff (+16.3m) OUTWARD & DOWN into plunge pool (+8.9m)!")

            # 2. FIND & DELETE ANY STRAY ROCK/BOULDER FLOATING IN WATER NEAR PIER TIP (km 6.72)!
            sp_pier = spline.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
            vx, vy = WALDSEE_CX - sp_pier.x, WALDSEE_CY - sp_pier.y
            vl = max(1.0, math.hypot(vx, vy))
            ux, uy = vx / vl, vy / vl
            tip_x = sp_pier.x + ux * 4200.0
            tip_y = sp_pier.y + uy * 4200.0
            killed = []
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                if any(k in lbl for k in ("Pier", "Boat", "Water", "Landscape", "Cycling", "Flora", "Picnic")):
                    continue
                if isinstance(a, unreal.StaticMeshActor):
                    loc = a.get_actor_location()
                    d_tip = math.hypot(loc.x - tip_x, loc.y - tip_y)
                    if d_tip < 3500.0:
                        killed.append(f"{lbl}@({loc.x:.0f},{loc.y:.0f},{loc.z:.0f})")
                        self.eas.destroy_actor(a)
            unreal.log(f"[FixWf] Removed {len(killed)} stray rocks near pier tip: {killed}")

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[FixWf] SAVED CLEANLY!")
        except Exception:
            unreal.log_error("[FixWf] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_x = FixWfAndPierRock()
_x.handle = unreal.register_slate_post_tick_callback(_x.tick)
