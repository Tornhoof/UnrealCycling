import os
import math
import random
import time
import unreal

HM_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_heightmap_4033.png"))
DISTANT_PCG_PATH = "/Game/PCG/v2/PCG_Alpine40km_DistantTrees"
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def create_distant_trees_graph():
    """Create lightweight Trees-Only PCG graph for interior/horizon forest tiles (~22K trees/tile, zero grass/clutter)."""
    if unreal.EditorAssetLibrary.does_asset_exist(DISTANT_PCG_PATH):
        unreal.EditorAssetLibrary.delete_asset(DISTANT_PCG_PATH)
    unreal.EditorAssetLibrary.duplicate_asset("/Game/PCG/v2/PCG_Alpine40km_Forest", DISTANT_PCG_PATH)
    g = unreal.EditorAssetLibrary.load_asset(DISTANT_PCG_PATH)

    # Remove all non-tree spawners (keep only Trees!)
    remove_prefixes = ("Sample_Shrubs", "Diff_Shrubs", "Xform_Shrubs", "Prune_Shrubs", "Pick_Shrubs", "Spawn_Shrubs", "Corridor_Shrubs",
                       "Sample_Understory", "Diff_Understory", "Xform_Understory", "Prune_Understory", "Pick_Understory", "Spawn_Understory", "Corridor_Understory",
                       "Sample_Grass", "Diff_Grass", "Xform_Grass", "Prune_Grass", "Spawn_Grass", "Corridor_Grass",
                       "Sample_Clutter", "Diff_Clutter", "Xform_Clutter", "Prune_Clutter", "Spawn_Clutter", "Corridor_Clutter",
                       "Sample_Mushrooms", "Diff_Mushrooms", "Xform_Mushrooms", "Prune_Mushrooms", "Spawn_Mushrooms", "Corridor_Mushrooms",
                       "Corridor_Detail")
    to_remove = []
    for n in list(g.nodes):
        t = str(n.node_title)
        if any(t.startswith(p) for p in remove_prefixes):
            to_remove.append(n)
        elif t == "Sample_Trees":
            n.get_settings().set_editor_property("points_per_squared_meter", 0.12)
    for n in to_remove:
        try:
            g.remove_node(n)
        except Exception:
            pass

    g.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(g)
    unreal.log(f"[Centerpiece] Created lightweight Trees-Only graph {DISTANT_PCG_PATH}")
    return g


class CenterpieceBuilder:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

        # 1. Immediately unload all existing corridor PCG_v2_ tiles so GPU skinning stays near zero!
        all_descs = self.lib.get_actor_descs()
        corridor_pcg = [d for d in all_descs if str(d.label).startswith("PCG_v2_") and not str(d.label).startswith("PCG_v2_Interior_")]
        self.lib.unload_actors([d.guid for d in corridor_pcg])

        # Load Landscape + LandscapeStreamingProxy + CyclingTrail + Interior/Tower actors
        load_guids = [
            d.guid for d in all_descs
            if any(k in str(d.label) or k in str(d.native_class) for k in (
                "Landscape", "CyclingTrail", "PCG_v2_Interior_", "Adlerberg_", "TimberBridge_3", "CreekWater_3", "MossGorge"
            ))
        ]
        self.lib.load_actors(load_guids)

        self.g_distant = create_distant_trees_graph()
        self.phase = "import_hm"
        self.wait_ticks = 4
        self.interior_vols = []
        self.gen_idx = 0
        self.active_res = None
        self.active_vol = None
        self.active_t0 = 0.0
        self.done = False
        self.handle = None
        unreal.log("[Centerpiece] Initialized CenterpieceBuilder.")

    def trace_landscape_z(self, x, y, fallback_z=0.0):
        non_ls = [a for a in self.eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
        hit = unreal.SystemLibrary.line_trace_single(
            self.world, unreal.Vector(x, y, 60000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fallback_z

    def build_adlerberg_summit_and_tower(self):
        # Remove old Adlerberg props
        for a in list(self.eas.get_all_level_actors()):
            if a.get_actor_label().startswith("Adlerberg_"):
                self.eas.destroy_actor(a)

        # Peak center (-250m, +200m) -> (-25000, 20000)
        sx, sy = -25000.0, 20000.0
        # Find exact highest point in a 100m grid around (-250m, +200m)
        best_z = -99999.0
        best_x, best_y = sx, sy
        for ox in range(-6000, 6001, 2000):
            for oy in range(-6000, 6001, 2000):
                z = self.trace_landscape_z(sx + ox, sy + oy, -99999.0)
                if z > best_z:
                    best_z = z
                    best_x, best_y = sx + ox, sy + oy
        unreal.log(f"[Centerpiece] Adlerberg summit traced at ({best_x:.0f}, {best_y:.0f}, Z={best_z:.1f} cm = {best_z/100:.1f} m)")

        cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
        boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
        timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)

        def spawn_box(lbl, loc, rot, sc, mat=timber_mat):
            a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
            a.set_actor_label(f"Adlerberg_{lbl}")
            a.set_folder_path("WaterAndLandmarks/AdlerbergSummit")
            a.static_mesh_component.set_static_mesh(cube)
            if mat:
                a.static_mesh_component.set_material(0, mat)
            a.set_actor_scale3d(sc)
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()
            return a

        # 1. Dramatic craggy granite summit boulders ringing the peak
        rng = random.Random(1337)
        if boulder:
            for i in range(18):
                ang = (2.0 * math.pi * i) / 18.0 + rng.uniform(-0.1, 0.1)
                rad = rng.uniform(1400.0, 4800.0)
                bx = best_x + math.cos(ang) * rad
                by = best_y + math.sin(ang) * rad
                bz = self.trace_landscape_z(bx, by, best_z - 400.0)
                sc = rng.uniform(5.5, 11.0)
                b = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(bx, by, bz - 120.0), rot_yaw(rng.uniform(0, 360), rng.uniform(-10, 10), rng.uniform(-10, 10)))
                b.set_actor_label(f"Adlerberg_Boulder_{i:02d}")
                b.set_folder_path("WaterAndLandmarks/AdlerbergSummit")
                b.static_mesh_component.set_static_mesh(boulder)
                b.set_actor_scale3d(unreal.Vector(sc, sc * rng.uniform(0.8, 1.2), sc * rng.uniform(0.8, 1.3)))
                b.static_mesh_component.set_collision_profile_name("NoCollision")
                b.set_editor_property("is_spatially_loaded", False)
                b.modify()

        # 2. Towering 28m Alpine Timber & Stone Lookout Tower (recognizable landmark from all around the 36.8 km loop!)
        # Heavy stone base plinth (8m x 8m x 5m)
        spawn_box("Tower_Base", unreal.Vector(best_x, best_y, best_z + 150.0), rot_yaw(18.0), unreal.Vector(8.5, 8.5, 5.0))
        # 4 massive corner timber legs rising 24m
        for idx, (ox, oy) in enumerate(((-320, -320), (320, -320), (-320, 320), (320, 320))):
            spawn_box(f"Tower_Leg_{idx}", unreal.Vector(best_x + ox, best_y + oy, best_z + 1350.0), rot_yaw(18.0), unreal.Vector(0.65, 0.65, 22.0))
        # Mid-deck & top observation platform (10.5m x 10.5m)
        spawn_box("Tower_MidDeck", unreal.Vector(best_x, best_y, best_z + 1350.0), rot_yaw(18.0), unreal.Vector(8.2, 8.2, 0.45))
        spawn_box("Tower_TopDeck", unreal.Vector(best_x, best_y, best_z + 2350.0), rot_yaw(18.0), unreal.Vector(10.8, 10.8, 0.55))
        # Observation cabin walls (glass-open lookout) + 4 upper posts
        for idx, (ox, oy) in enumerate(((-420, -420), (420, -420), (-420, 420), (420, 420))):
            spawn_box(f"Tower_TopPost_{idx}", unreal.Vector(best_x + ox, best_y + oy, best_z + 2600.0), rot_yaw(18.0), unreal.Vector(0.45, 0.45, 4.6))
        # Wide dramatic pitched Alpine gable roof (two angled slabs forming peak at Z + 30.5m!)
        spawn_box("Tower_RoofA", unreal.Vector(best_x - 210.0, best_y, best_z + 2920.0), rot_yaw(18.0, pitch_deg=26.0), unreal.Vector(6.8, 12.2, 0.45))
        spawn_box("Tower_RoofB", unreal.Vector(best_x + 210.0, best_y, best_z + 2920.0), rot_yaw(18.0, pitch_deg=-26.0), unreal.Vector(6.8, 12.2, 0.45))

        # Add a summit clearing mask right around the tower so trees frame the tower without poking through it!
        clr = spawn_box("SummitClearingMask", unreal.Vector(best_x, best_y, best_z + 500.0), rot_yaw(0.0), unreal.Vector(34.0, 34.0, 40.0), mat=None)
        clr.static_mesh_component.set_cast_shadow(False)
        clr.static_mesh_component.set_visibility(False, True)
        clr.static_mesh_component.set_hidden_in_game(True, True)
        clr.set_actor_hidden_in_game(True)
        clr.tags = [unreal.Name("CanopyClearingMask")]
        clr.modify()
        unreal.log("[Centerpiece] Built Adlerberg 30m Alpine Lookout Tower + 18 granite summit boulders!")

    def spawn_interior_pcg_tiles(self):
        # Remove any existing interior PCG tiles
        for a in list(self.eas.get_all_level_actors()):
            if a.get_actor_label().startswith("PCG_v2_Interior_"):
                self.eas.destroy_actor(a)

        # Find existing corridor tile centers so we only fill EMPTY interior grid cells
        all_descs = self.lib.get_actor_descs()
        existing_centers = []
        for d in all_descs:
            if str(d.label).startswith("PCG_v2_") and not str(d.label).startswith("PCG_v2_Interior_"):
                b = d.bounds
                cx = 0.5 * (b.min.x + b.max.x)
                cy = 0.5 * (b.min.y + b.max.y)
                existing_centers.append((cx, cy))

        self.sub.set_graph_automatic_regeneration_paused(self.g_distant, True)
        self.interior_vols = []
        seed = 9001
        # 8x8 grid of 1008m cells across [-4032..+4032]m; interior cells are indices 1..6
        cell_cm = 100800.0
        for row in range(1, 7):
            for col in range(1, 7):
                cx = -403200.0 + (col + 0.5) * cell_cm
                cy = -403200.0 + (row + 0.5) * cell_cm
                # Skip if already covered by a corridor tile within 650m
                if any(math.hypot(cx - ex, cy - ey) < 65000.0 for ex, ey in existing_centers):
                    continue
                # Skip deep center of Waldsee lake
                if math.hypot((cx - 220000.0) / 60000.0, (cy - (-105000.0)) / 42000.0) < 0.85:
                    continue
                lbl = f"PCG_v2_Interior_{row}_{col}"
                info = self.sub.spawn_graph_instance(
                    self.g_distant,
                    lbl,
                    unreal.Transform(
                        location=unreal.Vector(cx, cy, 0.0),
                        rotation=rot_yaw(0.0),
                        scale=unreal.Vector(505.0, 505.0, 220.0),
                    ),
                )
                actor = info.actor
                actor.set_actor_label(lbl)
                actor.set_folder_path("ForestPCGTiles_v2/Interior")
                actor.set_editor_property("is_spatially_loaded", True)
                comp = actor.get_component_by_class(unreal.PCGComponent)
                comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
                comp.set_editor_property("seed", seed)
                seed += 17
                actor.modify()
                self.interior_vols.append(actor)

        unreal.log(f"[Centerpiece] Spawned {len(self.interior_vols)} lightweight Trees-Only interior PCG tiles!")

    def tick(self, dt):
        if self.done:
            return

        if self.phase == "import_hm":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            landscape = next((a for a in self.eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
            if landscape:
                layers = self.ls_sub.get_edit_layer_names(landscape)
                base_layer = layers[0] if layers else unreal.Name("Layer")
                self.ls_sub.import_heightmap_from_file(landscape, base_layer, HM_PATH, True, False)
                landscape.modify()
                unreal.log(f"[Centerpiece] GPU-imported updated heightmap (Adlerberg peak + clean Bridge 3!) into '{base_layer}'")
            self.wait_ticks = 10
            self.phase = "post_hm"
            return

        if self.phase == "post_hm":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            # Verify Bridge 3 landscape Z now!
            gz3 = self.trace_landscape_z(-134705.4, 340257.8, -1.0)
            unreal.log(f"[Centerpiece] Verified Bridge 3 landscape Z after GPU import = {gz3:.1f} cm (target ~2402 cm)")

            # Re-snap CyclingTrailLoop points around Bridge 3 (and whole loop) to exact new heightmap
            spline_actor = next((a for a in self.eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
            if spline_actor:
                spline = spline_actor.get_component_by_class(unreal.SplineComponent)
                for i in range(spline.get_number_of_spline_points()):
                    p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
                    gz = self.trace_landscape_z(p.x, p.y, p.z)
                    spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
                spline.update_spline()
                spline_actor.modify()

            self.build_adlerberg_summit_and_tower()
            self.spawn_interior_pcg_tiles()
            self.phase = "gen_interior"
            return

        if self.phase == "gen_interior":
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
                unreal.log(f"[Centerpiece] [{self.gen_idx}/{len(self.interior_vols)}] {vol.get_actor_label()}: {iskm:,} trees ({time.time()-self.active_t0:.1f}s)")
                self.active_res = None
                self.active_vol = None
                return

            if self.gen_idx < len(self.interior_vols):
                vol = self.interior_vols[self.gen_idx]
                self.gen_idx += 1
                comp = vol.get_component_by_class(unreal.PCGComponent)
                self.active_vol = vol
                self.active_t0 = time.time()
                self.active_res = self.sub.execute_graph_instance(comp)
                return

            # All interior tiles done! Save everything and quit cleanly!
            self.done = True
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[Centerpiece] ALL CENTERPIECE + HEIGHTMAP + INTERIOR FOREST SAVED!")
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_cb = CenterpieceBuilder()
_cb.handle = unreal.register_slate_post_tick_callback(_cb.tick)
