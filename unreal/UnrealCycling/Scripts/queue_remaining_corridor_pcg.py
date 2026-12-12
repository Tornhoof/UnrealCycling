import os
import json
import traceback
import unreal

QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

ALREADY_DONE = {
    "PCG_v2_BirchMeadow_239",
    "PCG_v2_BirchMeadow_252",
    "PCG_v2_LakesidePine_217",
    "PCG_v2_LakesidePine_224",
    "PCG_v2_Spruce_202",
    "PCG_v2_Spruce_203",
    "PCG_v2_Spruce_204",
    "PCG_v2_Spruce_207",
    "PCG_v2_Spruce_209",
    "PCG_v2_Spruce_210",
    "PCG_v2_Spruce_211",
    "PCG_v2_Spruce_214",
    "PCG_v2_Spruce_216",
    "PCG_v2_Spruce_218",
    "PCG_v2_Spruce_225",
    "PCG_v2_Spruce_234",
    "PCG_v2_Spruce_241",
    "PCG_v2_Spruce_249",
}


class QueueRemainingCorridor:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        all_descs = self.lib.get_actor_descs()
        self.all_descs = all_descs
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        trail_guids = [d.guid for d in all_descs if "CyclingTrail" in str(d.label)]
        self.lib.load_actors(trail_guids)
        self.ticks = 0
        self.done = False
        self.handle = None

    def tick(self, dt):
        if self.done:
            return
        self.ticks += 1
        if self.ticks < 3:
            return
        self.done = True
        try:
            trail = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
            sp = trail.get_component_by_class(unreal.SplineComponent)
            total_len = sp.get_spline_length()
            # Sample spline every 80m along the entire 36.8km loop to find EVERY PCG_v2_ tile within 150m of the road!
            pts = []
            d = 0.0
            while d < total_len:
                pts.append(sp.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD))
                d += 8000.0

            corridor = []
            for desc in self.all_descs:
                lbl = str(desc.label)
                if not lbl.startswith("PCG_v2_"):
                    continue
                b = desc.bounds
                # Expand bounds by 150m to catch adjacent roadside tiles too
                min_x, max_x = b.min.x - 15000.0, b.max.x + 15000.0
                min_y, max_y = b.min.y - 15000.0, b.max.y + 15000.0
                if any(min_x <= p.x <= max_x and min_y <= p.y <= max_y for p in pts):
                    corridor.append(lbl)

            corridor = sorted(set(corridor))
            remaining = [t for t in corridor if t not in ALREADY_DONE]
            with open(QUEUE_PATH, "w") as f:
                json.dump(remaining, f, indent=2)
            unreal.log(f"[QueueAll] Total corridor tiles={len(corridor)}, already done={len(ALREADY_DONE)}, remaining to regen={len(remaining)}: {remaining}")
        except Exception:
            unreal.log_error("[QueueAll] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_qa = QueueRemainingCorridor()
_qa.handle = unreal.register_slate_post_tick_callback(_qa.tick)
