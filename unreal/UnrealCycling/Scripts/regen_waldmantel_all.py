"""Headless, memory-safe, resumable Waldmantel PCG regeneration for all 54 trail-corridor v2 tiles.

Usage:
  UnrealEditor.exe UnrealCycling.uproject /Game/Maps/AlpineForest40km -RenderOffScreen -nosplash -unattended \
      -ExecCmds="py <path-to-repo>/unreal/UnrealCycling/Scripts/regen_waldmantel_all.py"
"""
import json
import os
import sys
import time
import unreal

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
import upgrade_pcg_waldmantel as upw

DONE_FILE = os.path.join(unreal.Paths.project_saved_dir(), "waldmantel_regen_done.json")
PREFIXES = ("PCG_v2_Spruce_", "PCG_v2_LakesidePine_", "PCG_v2_BirchMeadow_")
BANNED = ("Alder", "Willow", "Reed", "Elder")
MAX_TILES_PER_RUN = 18  # With <=14 SKM comps/tile (-62% BoneObjectSpaceBuffer), 18 tiles/wave stays well under (1<<22)


def boxes_overlap(b1, b2, margin=12000.0):
    return not (
        b1.max.x + margin < b2.min.x
        or b2.max.x + margin < b1.min.x
        or b1.max.y + margin < b2.min.y
        or b2.max.y + margin < b1.min.y
    )


class WaldmantelRegenerator:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        # Only run upw.run_all() on a fresh run (avoid bumping seeds between resumable waves!)
        if not os.path.exists(DONE_FILE):
            res = upw.run_all()
            unreal.log(f"[Waldmantel] Graphs updated:\n{res}")

        self.g_forest = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Forest")
        self.g_lakeside = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Lakeside")
        self.g_birch = unreal.EditorAssetLibrary.load_asset("/Game/PCG/v2/PCG_Alpine40km_Birch")
        for g in (self.g_forest, self.g_lakeside, self.g_birch):
            self.sub.set_graph_automatic_regeneration_paused(g, True)

        if os.path.exists(DONE_FILE):
            with open(DONE_FILE, "r") as f:
                self.done_map = json.load(f)
        else:
            self.done_map = {}

        all_descs = self.lib.get_actor_descs()
        all_pcg = sorted(
            [d for d in all_descs if str(d.label).startswith(PREFIXES)],
            key=lambda d: str(d.label),
        )
        self.landscapes = [
            d for d in all_descs
            if "LandscapeStreamingProxy" in str(d.native_class) or str(d.label).startswith("LandscapeStreamingProxy")
        ]
        # CRITICAL: keep CyclingTrailLoop + ALL clearing, creek, water, pier, jetty & landmark mask actors loaded!
        mask_keys = (
            "CyclingTrailLoop", "Clearing", "Creek", "Water", "Mask",
            "Waldsee", "Pier", "Jetty", "Bridge", "Forsthuette", "Overlook", "Vista",
        )
        masks = [
            d for d in all_descs
            if not str(d.label).startswith("PCG_v2_")
            and "Landscape" not in str(d.native_class)
            and any(k.lower() in str(d.label).lower() for k in mask_keys)
        ]
        self.lib.load_actors([d.guid for d in masks])
        unreal.log(f"[Waldmantel] Loaded {len(masks)} persistent trail/clearing/creek mask actors.")

        # Unload all PCG tiles up front so only 1 tile is ever loaded at once
        all_v2_pcg = [d for d in all_descs if str(d.label).startswith("PCG_v2_")]
        self.lib.unload_actors([d.guid for d in all_v2_pcg])

        self.todo = [d for d in all_pcg if str(d.label) not in self.done_map]
        self.total_tiles = len(all_pcg)
        self.idx = 0
        self.active_res = None
        self.active_vol = None
        self.active_desc = None
        self.active_ls_guids = []
        self.active_t0 = 0.0
        self.generated_now = 0
        self.t_start = time.time()
        self.finished = False
        self.handle = None

        unreal.log(
            f"[Waldmantel] Starting batch regen: {len(self.done_map)}/{self.total_tiles} done, "
            f"{len(self.todo)} remaining."
        )

    def save_progress(self):
        os.makedirs(os.path.dirname(DONE_FILE), exist_ok=True)
        with open(DONE_FILE, "w") as f:
            json.dump(self.done_map, f, indent=2)

    def finish_run(self):
        self.finished = True
        for g in (self.g_forest, self.g_lakeside, self.g_birch):
            self.sub.set_graph_automatic_regeneration_paused(g, False)
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        self.save_progress()
        unreal.log(
            f"[Waldmantel] COMPLETE in {time.time() - self.t_start:.1f}s | "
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
            bad = set()
            skm_comps = vol.get_components_by_class(unreal.InstancedSkinnedMeshComponent)
            for c in skm_comps:
                iskm += c.get_instance_count()
                c.set_editor_property("render_static", True)
                sm = c.get_editor_property("skinned_asset")
                if sm and any(b in sm.get_name() for b in BANNED):
                    bad.add(sm.get_name())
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

            status = "OK" if (iskm >= 5000 and not bad) else "WARN"
            self.done_map[lbl] = {
                "ism": ism,
                "iskm": iskm,
                "skm_comps": len(skm_comps),
                "bad": sorted(bad),
                "status": status,
            }
            self.save_progress()
            self.generated_now += 1
            unreal.log(
                f"[Waldmantel] [{len(self.done_map)}/{self.total_tiles}] {lbl}: {status} "
                f"ISM={ism:,} ISKM={iskm:,} comps={len(skm_comps)} bad={sorted(bad)} "
                f"({time.time() - self.active_t0:.1f}s) err={self.active_res.error}"
            )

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

        ls_guids = [ld.guid for ld in self.landscapes if boxes_overlap(ld.bounds, d.bounds)]
        self.lib.load_actors(ls_guids + [d.guid])

        vol = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == lbl), None)
        if not vol:
            unreal.log_warning(f"[Waldmantel] {lbl}: NOT FOUND after load!")
            return

        comp = vol.get_component_by_class(unreal.PCGComponent)
        comp.cleanup_local(True)
        target_g = self.g_lakeside if "Lakeside" in lbl else (self.g_birch if "Birch" in lbl else self.g_forest)
        comp.set_graph(target_g)
        comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)

        self.active_t0 = time.time()
        self.active_desc = d
        self.active_vol = vol
        self.active_res = self.sub.execute_graph_instance(comp)


_gen = WaldmantelRegenerator()
_gen.handle = unreal.register_slate_post_tick_callback(_gen.tick)
