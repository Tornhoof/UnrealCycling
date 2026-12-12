import os
import json
import math
import traceback
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
P_WF_FOAM   = "/Game/WaterMaterials/Particles/P_Waterfall_Foam"
P_WF_SPLASH = "/Game/WaterMaterials/Particles/P_Water_Splashes"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class WaterfallClean:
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

            bm3 = manifest["bridges"][2]
            k_in = spline.find_input_key_closest_to_world_location(unreal.Vector(bm3["x_cm"], bm3["y_cm"], bm3["z_cm"]))
            wf_loc = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            wf_tan.z = 0.0
            wf_tan.normalize()
            wf_right = unreal.Vector(-wf_tan.y, wf_tan.x, 0.0)
            to_road_yaw = math.degrees(math.atan2(-wf_right.y, -wf_right.x))
            arc_yaw = to_road_yaw - 90.0
            wf_base_z = wf_loc.z - 205.0

            ax0 = wf_loc.x + wf_right.x * 1020.0 + wf_tan.x * 140.0
            ay0 = wf_loc.y + wf_right.y * 1020.0 + wf_tan.y * 140.0

            # 1. Remove ALL floating mid-cliff rocks (flat dark undersides!) & ALL old horizontal foam ribbons!
            for a in list(self.eas.get_all_level_actors()):
                lbl = a.get_actor_label()
                if lbl.startswith("Rem_MossGorge_LedgeRock_") or lbl.startswith("Rem_MossGorge_Particle_"):
                    self.eas.destroy_actor(a)

            # Also tune MIC_MossGorge_WaterfallCore opacity slightly up (0.34 -> 0.44) so the falling water reads richly against sunlit granite
            core_mic = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/MIC_MossGorge_WaterfallCore")
            if core_mic:
                mel = unreal.MaterialEditingLibrary
                mel.set_material_instance_scalar_parameter_value(core_mic, "Opacity", 0.44)
                mel.set_material_instance_scalar_parameter_value(core_mic, "WPO_Vertex_Intensity", 2.2)
                mel.update_material_instance(core_mic)
                core_mic.modify()
                unreal.EditorAssetLibrary.save_loaded_asset(core_mic)

            # 2. Spawn ONLY vertical water-droplet splashes (P_Water_Splashes) + compact plunge-pool surface mist!
            #    NO huge horizontal P_Waterfall_Foam planes slicing through mid-air or across the road!
            ps_splash = unreal.EditorAssetLibrary.load_asset(P_WF_SPLASH)
            ps_foam   = unreal.EditorAssetLibrary.load_asset(P_WF_FOAM)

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

            # Rich vertical water-droplet spray right along the plunge pool impact zone & rock splash base!
            for ei, (to, ro, zo, sx, sy, sz, tmpl) in enumerate([
                # Plunge pool vertical water-droplet splashes (6 overlapping fountains right where water hits rocks & pool!)
                ( 180.0, -130.0,  15.0, 2.0, 2.0, 2.2, ps_splash),
                (  30.0, -155.0,  20.0, 2.3, 2.3, 2.5, ps_splash),
                (-120.0, -150.0,  20.0, 2.3, 2.3, 2.4, ps_splash),
                (-280.0, -130.0,  15.0, 2.0, 2.0, 2.1, ps_splash),
                ( -40.0, -210.0,  10.0, 1.8, 1.8, 1.8, ps_splash),
                (-200.0, -195.0,  10.0, 1.8, 1.8, 1.8, ps_splash),
                # Upper rock crest splash droplets (2 subtle vertical splashes right at the rock lip!)
                (  50.0,   40.0, 880.0, 1.2, 1.2, 1.3, ps_splash),
                (-170.0,   60.0, 800.0, 1.1, 1.1, 1.2, ps_splash),
                # 2 TIGHT low-profile surface-only foam clouds seated right ON the water surface (Z+6cm, scale 0.45 -> stays strictly in pool!)
                ( -20.0, -145.0,   6.0, 0.42, 0.42, 0.55, ps_foam),
                (-210.0, -135.0,   6.0, 0.38, 0.38, 0.50, ps_foam),
            ]):
                if tmpl:
                    spawn_ps(
                        f"Rem_MossGorge_Particle_{ei:02d}",
                        tmpl,
                        unreal.Vector(ax0 + wf_tan.x * to + wf_right.x * ro, ay0 + wf_tan.y * to + wf_right.y * ro, wf_base_z + zo),
                        rot_yaw(arc_yaw),
                        unreal.Vector(sx, sy, sz),
                    )

            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Fix9b] Removed floating dark rocks & horizontal mid-air foam streaks; placed rich vertical plunge splashes & tight pool-only foam!")
        except Exception:
            unreal.log_error("[Fix9b] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_w = WaterfallClean()
_w.handle = unreal.register_slate_post_tick_callback(_w.tick)
