import math
import os
import unreal

OUT_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_verify"))
os.makedirs(OUT_DIR, exist_ok=True)

# (name, km_pos, look_yaw_offset_deg, look_pitch_deg, dist_back_m)
SPOTS = [
    ("01_Bridge1_km1.95",     1.930,   0.0, -5.0),
    ("02_Waldsee_km9.50",     9.500, -55.0, -4.0),
    ("03_Road_km12.50",      12.500,   0.0, -6.0),
    ("04_BirchMeadow_km15.8",15.770,  22.0, -3.0),
    ("05_Bridge2_km19.1",    19.080,   0.0, -5.0),
    ("06_Waterfall_km23.2",  23.220,  38.0,  6.0),
    ("07_Nebelwald_km29.0",  28.950, -35.0, -5.0),
    ("08_Forsthuette_km34.7",34.640,  32.0, -3.0),
]

class VerifyCapturer:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

        # Unload all PCG tiles initially
        self.all_pcg = [d for d in self.lib.get_actor_descs() if str(d.label).startswith("PCG_v2_")]
        self.lib.unload_actors([d.guid for d in self.all_pcg])

        # Ensure spline, UDS, water, landmarks are loaded
        keep = [d.guid for d in self.lib.get_actor_descs() if not str(d.label).startswith("PCG_v2_")]
        self.lib.load_actors(keep)

        spline_actor = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
        self.spline = spline_actor.get_component_by_class(unreal.SplineComponent)

        self.idx = 0
        self.phase = "load"
        self.wait_ticks = 0
        self.loaded_pcg = []
        self.done = False
        self.handle = None
        unreal.log("[AlpineVerify] Initialized 8-spot visual verifier.")

    def tick(self, dt):
        if self.done:
            return

        if self.idx >= len(SPOTS):
            self.done = True
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.log("[AlpineVerify] ALL 8 SCREENSHOTS CAPTURED!")
            unreal.SystemLibrary.quit_editor()
            return

        name, km, yaw_off, pitch = SPOTS[self.idx]

        if self.phase == "load":
            # Unload previous spot's PCG tiles
            if self.loaded_pcg:
                self.lib.unload_actors(self.loaded_pcg)
                self.loaded_pcg = []

            sp = self.spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            tan = self.spline.get_tangent_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
            tan.z = 0.0
            tan.normalize()
            yaw = math.degrees(math.atan2(tan.y, tan.x)) + yaw_off

            # Load PCG tiles within 1.2km of camera
            box = unreal.Box(
                unreal.Vector(sp.x - 120000.0, sp.y - 120000.0, -50000.0),
                unreal.Vector(sp.x + 120000.0, sp.y + 120000.0, 50000.0),
            )
            inter = self.lib.get_intersecting_actor_descs(box)
            self.loaded_pcg = [d.guid for d in inter if str(d.label).startswith("PCG_v2_")]
            self.lib.load_actors(self.loaded_pcg)

            cam_loc = unreal.Vector(sp.x, sp.y, sp.z + 175.0)
            cam_rot = unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw)
            self.ues.set_level_viewport_camera_info(cam_loc, cam_rot)
            self.wait_ticks = 12
            self.phase = "wait"
            return

        if self.phase == "wait":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            out_path = os.path.join(OUT_DIR, f"{name}.png")
            unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, out_path)
            unreal.log(f"[AlpineVerify] Captured {out_path}")
            self.wait_ticks = 6
            self.phase = "post"
            return

        if self.phase == "post":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            self.idx += 1
            self.phase = "load"

_v = VerifyCapturer()
_v.handle = unreal.register_slate_post_tick_callback(_v.tick)
