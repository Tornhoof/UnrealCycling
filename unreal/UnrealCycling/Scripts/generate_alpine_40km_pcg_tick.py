import json
import os
import time
import unreal

DONE_FILE = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\pcg_done.json"))
MAX_TILES_PER_RUN = 5

class AlpinePCGGenerator:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        self.g_forest = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Forest")
        self.g_lakeside = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
        self.g_birch = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Birch")

        if os.path.exists(DONE_FILE):
            with open(DONE_FILE, "r") as f:
                self.done_map = json.load(f)
        else:
            self.done_map = {}

        all_pcg = sorted(
            [d for d in self.lib.get_actor_descs() if str(d.label).startswith("PCG_v2_")],
            key=lambda d: str(d.label),
        )
        # Unload all PCG tiles immediately so only our batch is ever loaded
        self.lib.unload_actors([d.guid for d in all_pcg])

        self.todo = [d for d in all_pcg if str(d.label) not in self.done_map]
        self.total_tiles = len(all_pcg)
        self.idx = 0
        self.active_res = None
        self.active_vol = None
        self.active_desc = None
        self.active_t0 = 0.0
        self.generated_now = 0
        self.t_start = time.time()
        self.finished = False
        self.handle = None

        unreal.log(f"[AlpinePCG] Run started: {len(self.done_map)}/{self.total_tiles} done, {len(self.todo)} remaining (cap={MAX_TILES_PER_RUN}/run).")

    def save_progress(self):
        with open(DONE_FILE, "w") as f:
            json.dump(self.done_map, f, indent=2)

    def finish_run(self):
        self.finished = True
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        self.save_progress()
        unreal.log(
            f"[AlpinePCG] Run finished in {time.time()-self.t_start:.1f}s | "
            f"generated_this_run={self.generated_now} | total_done={len(self.done_map)}/{self.total_tiles}"
        )
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)
        unreal.SystemLibrary.quit_editor()

    def tick(self, delta_seconds):
        if self.finished:
            return

        if self.active_res is not None:
            if not self.active_res.is_complete:
                return
            lbl = str(self.active_desc.label)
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
            comp = vol.get_component_by_class(unreal.PCGComponent)
            if comp:
                comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
            vol.modify()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            self.lib.unload_actors([self.active_desc.guid])

            self.done_map[lbl] = {"ism": ism, "iskm": iskm}
            self.save_progress()
            self.generated_now += 1
            unreal.log(f"[AlpinePCG] [{len(self.done_map)}/{self.total_tiles}] {lbl}: DONE ISM={ism:,} ISKM={iskm:,} ({time.time()-self.active_t0:.1f}s) err={self.active_res.error}")

            self.active_res = None
            self.active_vol = None
            self.active_desc = None

            if self.generated_now >= MAX_TILES_PER_RUN:
                self.finish_run()
            return

        if self.idx >= len(self.todo):
            self.finish_run()
            return

        d = self.todo[self.idx]
        self.idx += 1
        lbl = str(d.label)

        inter = self.lib.get_intersecting_actor_descs(d.bounds)
        ls_guids = [x.guid for x in inter if "Landscape" in str(x.label) or "Landscape" in str(x.native_class)]
        self.lib.load_actors(list(ls_guids) + [d.guid])

        vol = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
        if not vol:
            unreal.log_warning(f"[AlpinePCG] {lbl}: NOT FOUND after load")
            return

        comp = vol.get_component_by_class(unreal.PCGComponent)
        comp.cleanup_local(True)
        comp.set_graph(self.g_lakeside if "Lakeside" in lbl else (self.g_birch if "Birch" in lbl else self.g_forest))
        comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)

        self.active_t0 = time.time()
        self.active_desc = d
        self.active_vol = vol
        self.active_res = self.sub.execute_graph_instance(comp)

_gen = AlpinePCGGenerator()
_gen.handle = unreal.register_slate_post_tick_callback(_gen.tick)
