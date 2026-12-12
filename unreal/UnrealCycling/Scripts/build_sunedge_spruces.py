"""Generate full-skirted sunlit-edge Norway Spruce variants (Tree_Norway_Spruce_SunEdge_A/B/C) locally
from Quixel Megaplants' PVE_Norway_Spruce_01 by disabling its PVCarveSettings lower-branch pruning nodes.

Prerequisites:
  - Install Quixel Megaplants "Norway Spruce" from Fab into /Game/Megaplant_Library/Tree_Norway_Spruce/.

Usage (inside UE 5.9 Editor Python or offscreen via -ExecCmds):
  UnrealEditor.exe UnrealCycling.uproject -RenderOffScreen -nosplash -unattended -nop4 \
      -ExecCmds="py <repo-root>/unreal/UnrealCycling/Scripts/build_sunedge_spruces.py"
"""
import time
import unreal

SRC_PVE = "/Game/Megaplant_Library/Tree_Norway_Spruce/Tree_Norway_Spruce_01/PVE_Norway_Spruce_01"
DST_PVE = "/Game/PCG/v2/SunEdgeTrees/PVE_Norway_Spruce_SunEdge"
EXPORTS = [
    ("Tree_Norway_Spruce_01_A_0", "Tree_Norway_Spruce_SunEdge_A"),
    ("Tree_Norway_Spruce_01_B_0", "Tree_Norway_Spruce_SunEdge_B"),
    ("Tree_Norway_Spruce_01_C_0", "Tree_Norway_Spruce_SunEdge_C"),
]


class SunEdgeSpruceBuilder:
    def __init__(self):
        self.sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
        self.eal = unreal.EditorAssetLibrary
        self.stage = "init"
        self.exec_res = None
        self.export_res = None
        self.queue = list(EXPORTS)
        self.active_name = ""
        self.t0 = time.time()
        self.handle = None

        if not self.eal.does_asset_exist(SRC_PVE):
            unreal.log_error(f"[SunEdge] Missing {SRC_PVE}. Install Quixel Megaplants Norway Spruce from Fab first.")
            self.stage = "done"
            return

        if self.eal.does_asset_exist(DST_PVE):
            self.eal.delete_asset(DST_PVE)
        self.eal.duplicate_asset(SRC_PVE, DST_PVE)
        self.asset = self.eal.load_asset(DST_PVE)
        g = self.sub.get_graph(self.asset)

        disabled = 0
        for n in g.nodes:
            s = n.get_settings()
            if s and s.get_class().get_name() == "PVCarveSettings":
                s.set_editor_property("enabled", False)
                disabled += 1
        self.eal.save_asset(DST_PVE, only_if_is_dirty=False)
        unreal.log(f"[SunEdge] Duplicated {SRC_PVE} -> {DST_PVE} and disabled {disabled} PVCarveSettings nodes.")

        self.es_map = {
            str(x.get_editor_property("node_name")): x.get_editor_property("settings")
            for x in self.sub.get_export_settings(self.asset)
        }
        self.stage = "executing"
        self.exec_res = self.sub.execute_graph(self.asset)

    def finish(self):
        self.stage = "done"
        # Save any rebuilt Nanite foliage part meshes in Instances/ so Nanite foliage stays intact after restart
        for pkg_path in self.eal.list_assets("/Game/Megaplant_Library/Tree_Norway_Spruce/Instances", recursive=True):
            self.eal.save_asset(pkg_path, only_if_is_dirty=True)
        unreal.log(f"[SunEdge] Finished in {time.time() - self.t0:.1f}s.")
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)

    def tick(self, dt):
        if self.stage == "done":
            return
        if self.stage == "executing":
            if not self.exec_res.is_complete:
                return
            unreal.log(f"[SunEdge] Graph executed in {time.time() - self.t0:.1f}s (err={self.exec_res.error})")
            self.stage = "next_export"
            return
        if self.stage == "exporting":
            if not self.export_res.is_complete:
                return
            unreal.log(f"[SunEdge] Exported {self.active_name} (err={self.export_res.error})")
            self.stage = "next_export"
            return
        if self.stage == "next_export":
            if not self.queue:
                self.finish()
                return
            node_name, out_name = self.queue.pop(0)
            self.active_name = out_name
            st = self.es_map[node_name]
            st.set_editor_property("mesh_name", out_name)
            self.stage = "exporting"
            self.export_res = self.sub.export_with_settings(
                self.asset, node_name, st, save=True, overwrite_existing=True
            )


_builder = SunEdgeSpruceBuilder()
if _builder.stage != "done":
    _builder.handle = unreal.register_slate_post_tick_callback(_builder.tick)
