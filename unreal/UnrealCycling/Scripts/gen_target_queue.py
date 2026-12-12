import json
import os
import time
import unreal

QUEUE_FILE = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))
MAX_PER_RUN = 4

class QueuePCG:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        with open(QUEUE_FILE, "r") as f:
            self.queue = json.load(f)

        all_descs = self.lib.get_actor_descs()
        self.desc_by_lbl = {str(d.label): d for d in all_descs}

        # Unload ALL PCG_v2_ tiles immediately so GPU skinning starts at 0,
        # AND ALWAYS load CyclingTrailLoop + all CanopyClearingMask/CreekWaterMask actors so road & vistas ALWAYS clear!
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        always_needed = [
            d.guid for d in all_descs
            if any(k in str(d.label) for k in ("CyclingTrail", "CanopyClearing", "LakeVistaClearing", "WaterClearingMask", "CreekWater_", "Waldsee_AlpineLake", "Tannensee_ForestLake"))
        ]
        self.lib.load_actors(always_needed)

        self.ran = 0
        self.active_res = None
        self.active_vol = None
        self.active_desc = None
        self.active_lbl = None
        self.active_t0 = 0.0
        self.done = False
        self.handle = None
        unreal.log(f"[QueuePCG] Starting pass: {len(self.queue)} tiles remaining (cap={MAX_PER_RUN})")

    def finish(self):
        self.done = True
        with open(QUEUE_FILE, "w") as f:
            json.dump(self.queue, f, indent=2)
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)
        unreal.SystemLibrary.quit_editor()

    def tick(self, dt):
        if self.done:
            return
        if self.active_res is not None:
            if not self.active_res.is_complete:
                return
            vol = self.active_vol
            ism = sum(c.get_instance_count() for c in vol.get_components_by_class(unreal.InstancedStaticMeshComponent))
            iskm = 0
            for c in vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent):
                iskm += c.get_instance_count()
                c.set_editor_property("render_static", True)
                try:
                    c.mark_render_state_dirty()
                except Exception:
                    pass
            vol.modify()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            if self.active_lbl in self.queue:
                self.queue.remove(self.active_lbl)
            with open(QUEUE_FILE, "w") as f:
                json.dump(self.queue, f, indent=2)
            unreal.log(f"[QueuePCG] DONE {self.active_lbl}: ISM={ism:,} ISKM={iskm:,} ({time.time()-self.active_t0:.1f}s) left={len(self.queue)}")
            self.lib.unload_actors([self.active_desc.guid])
            self.ran += 1
            self.active_res = None
            self.active_vol = None
            self.active_desc = None
            if self.ran >= MAX_PER_RUN or not self.queue:
                self.finish()
            return

        while self.queue:
            lbl = self.queue[0]
            d = self.desc_by_lbl.get(lbl)
            if not d:
                unreal.log_warning(f"[QueuePCG] Skipping unknown tile: {lbl}")
                self.queue.pop(0)
                continue
            inter = self.lib.get_intersecting_actor_descs(d.bounds)
            ls_guids = [x.guid for x in inter if "Landscape" in str(x.label) or "Landscape" in str(x.native_class)]
            self.lib.load_actors(list(ls_guids) + [d.guid])
            vol = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
            if not vol:
                unreal.log_warning(f"[QueuePCG] Could not load {lbl}")
                self.queue.pop(0)
                continue
            comp = vol.get_component_by_class(unreal.PCGComponent)
            comp.cleanup_local(True)
            self.active_lbl = lbl
            self.active_desc = d
            self.active_vol = vol
            self.active_t0 = time.time()
            self.active_res = self.sub.execute_graph_instance(comp)
            return

        self.finish()

_q = QueuePCG()
_q.handle = unreal.register_slate_post_tick_callback(_q.tick)
