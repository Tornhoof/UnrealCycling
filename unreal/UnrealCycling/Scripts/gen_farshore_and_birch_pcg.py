import time
import unreal

TARGET_LABELS = [
    "PCG_v2_FarShore_Waldsee_N",
    "PCG_v2_FarShore_Waldsee_E",
    "PCG_v2_FarShore_Waldsee_W",
    "PCG_v2_FarShore_Waldsee_S",
    "PCG_v2_BirchMeadow_239",
    "PCG_v2_BirchMeadow_240",
]

class TargetedPCG:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        all_descs = self.lib.get_actor_descs()
        # Unload all heavy PCG tiles first!
        unload = [d.guid for d in all_descs if str(d.label).startswith("PCG_v2_") and str(d.label) not in TARGET_LABELS]
        self.lib.unload_actors(unload)

        self.descs = [d for d in all_descs if str(d.label) in TARGET_LABELS]
        self.idx = 0
        self.active_res = None
        self.active_vol = None
        self.active_desc = None
        self.active_t0 = 0.0
        self.done = False
        self.handle = None
        unreal.log(f"[TargetedPCG] Queued {len(self.descs)} tiles: {[str(d.label) for d in self.descs]}")

    def tick(self, dt):
        if self.done:
            return
        if self.active_res is not None:
            if not self.active_res.is_complete:
                return
            vol = self.active_vol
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
            unreal.log(f"[TargetedPCG] [{self.idx}/{len(self.descs)}] {vol.get_actor_label()}: {iskm:,} ISKM ({time.time()-self.active_t0:.1f}s)")
            if str(self.active_desc.label).startswith("PCG_v2_BirchMeadow_"):
                self.lib.unload_actors([self.active_desc.guid])
            self.active_res = None
            self.active_vol = None
            self.active_desc = None
            return

        if self.idx < len(self.descs):
            d = self.descs[self.idx]
            self.idx += 1
            lbl = str(d.label)
            inter = self.lib.get_intersecting_actor_descs(d.bounds)
            ls_guids = [x.guid for x in inter if "Landscape" in str(x.label) or "Landscape" in str(x.native_class)]
            self.lib.load_actors(list(ls_guids) + [d.guid])
            vol = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
            if not vol:
                unreal.log_warning(f"[TargetedPCG] {lbl} not found")
                return
            comp = vol.get_component_by_class(unreal.PCGComponent)
            comp.cleanup_local(True)
            self.active_desc = d
            self.active_vol = vol
            self.active_t0 = time.time()
            self.active_res = self.sub.execute_graph_instance(comp)
            return

        self.done = True
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        unreal.log("[TargetedPCG] ALL 6 TARGETED TILES DONE & SAVED!")
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)
        unreal.SystemLibrary.quit_editor()

_tp = TargetedPCG()
_tp.handle = unreal.register_slate_post_tick_callback(_tp.tick)
