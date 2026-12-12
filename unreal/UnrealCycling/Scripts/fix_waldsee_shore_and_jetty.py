import os
import json
import math
import time
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
DISTANT_PCG_PATH = "/Game/PCG/v2/PCG_Alpine40km_DistantTrees"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"
WALDSEE_Z = 85.0


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class WaldseeFixer:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

        # Unload all heavy corridor PCG tiles first so GPU skinning stays near zero
        all_descs = self.lib.get_actor_descs()
        heavy_pcg = [
            d for d in all_descs
            if str(d.label).startswith("PCG_v2_")
            and not str(d.label).startswith("PCG_v2_Interior_")
            and not str(d.label).startswith("PCG_v2_FarShore_")
        ]
        self.lib.unload_actors([d.guid for d in heavy_pcg])

        # Load Landscape + CyclingTrail + Waldsee + Jetty + Interior/FarShore tiles
        keep = [
            d.guid for d in all_descs
            if any(k in str(d.label) or k in str(d.native_class) for k in (
                "Landscape", "CyclingTrail", "Waldsee", "PCG_v2_Interior_", "PCG_v2_FarShore_", "LakeVistaClearing_"
            ))
        ]
        self.lib.load_actors(keep)

        self.g_distant = unreal.EditorAssetLibrary.load_asset(DISTANT_PCG_PATH)
        self.phase = "setup"
        self.wait_ticks = 4
        self.tiles_to_gen = []
        self.gen_idx = 0
        self.active_res = None
        self.active_vol = None
        self.active_t0 = 0.0
        self.done = False
        self.handle = None

    def trace_landscape_z(self, x, y, fb=0.0):
        non_ls = [a for a in self.eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
        hit = unreal.SystemLibrary.line_trace_single(
            self.world, unreal.Vector(x, y, 50000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    def rebuild_waldsee_jetty_and_vistas(self):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        by_lbl = {a.get_actor_label(): a for a in self.eas.get_all_level_actors()}
        spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)
        cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
        timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)

        # Clean old jetty actors
        for a in list(self.eas.get_all_level_actors()):
            lbl = a.get_actor_label()
            if lbl.startswith("Waldsee_TimberJetty") or lbl.startswith("Waldsee_JettyPost") or lbl.startswith("Waldsee_Boardwalk"):
                self.eas.destroy_actor(a)

        # Build Boardwalk + Jetty from roadside at km 7.875 straight out to & OVER Waldsee water!
        sp = spline.get_location_at_distance_along_spline(787500.0, unreal.SplineCoordinateSpace.WORLD)
        cx, cy = 220000.0, -105000.0
        dx, dy = cx - sp.x, cy - sp.y
        dist_to_center = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist_to_center, dy / dist_to_center
        j_yaw = math.degrees(math.atan2(uy, ux))
        rx, ry = -uy, ux

        # Walk along ray from road toward lake center to find exact shoreline (first point where LandscapeZ <= WALDSEE_Z + 10)
        shore_d = 4500.0
        for d in range(600, 18000, 200):
            gz = self.trace_landscape_z(sp.x + ux * d, sp.y + uy * d, sp.z)
            if gz <= WALDSEE_Z + 15.0:
                shore_d = float(d)
                break
        unreal.log(f"[WaldseeFix] Traced Waldsee shoreline at km 7.875: shore_d={shore_d/100:.1f}m from road (road_z={sp.z:.0f}cm)")

        def spawn_wood(lbl, loc, rot, sc):
            a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
            a.set_actor_label(lbl)
            a.set_folder_path("WaterAndLandmarks")
            a.static_mesh_component.set_static_mesh(cube)
            if timber_mat:
                a.static_mesh_component.set_material(0, timber_mat)
            a.set_actor_scale3d(sc)
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()
            return a

        # 1. Gently sloping timber boardwalk from 5.5m off road right to shoreline!
        start_d = 550.0
        start_z = self.trace_landscape_z(sp.x + ux * start_d, sp.y + uy * start_d, sp.z) + 12.0
        end_z = WALDSEE_Z + 48.0
        bw_len = max(600.0, shore_d - start_d)
        mid_d = 0.5 * (start_d + shore_d)
        mid_z = 0.5 * (start_z + end_z)
        bw_pitch = math.degrees(math.atan2(end_z - start_z, bw_len))
        spawn_wood(
            "Waldsee_Boardwalk_Deck",
            unreal.Vector(sp.x + ux * mid_d, sp.y + uy * mid_d, mid_z),
            rot_yaw(j_yaw, pitch_deg=bw_pitch),
            unreal.Vector(bw_len / 100.0 + 0.8, 3.2, 0.22),
        )
        # 2. Flat 30m Timber Jetty extending straight out over the sparkling SingleLayerWater lake!
        jetty_len = 3000.0
        jetty_mid = shore_d + jetty_len * 0.5
        spawn_wood(
            "Waldsee_TimberJetty_Deck",
            unreal.Vector(sp.x + ux * jetty_mid, sp.y + uy * jetty_mid, end_z),
            rot_yaw(j_yaw),
            unreal.Vector(jetty_len / 100.0, 3.8, 0.24),
        )
        # Side handrails + sturdy timber pilings all the way from road to jetty end!
        total_walk = shore_d + jetty_len - start_d
        num_posts = max(6, int(total_walk / 450.0))
        for i in range(num_posts + 1):
            d = start_d + (total_walk * i) / num_posts
            z_top = (start_z + (end_z - start_z) * min(1.0, (d - start_d) / bw_len)) if d < shore_d else end_z
            for side_lbl, side in (("L", -165.0), ("R", 165.0)):
                px = sp.x + ux * d + rx * side
                py = sp.y + uy * d + ry * side
                spawn_wood(
                    f"Waldsee_JettyPost_{i}_{side_lbl}",
                    unreal.Vector(px, py, z_top - 40.0),
                    rot_yaw(j_yaw),
                    unreal.Vector(0.24, 0.24, 3.2),
                )
        # Left & right jetty handrails over the water
        for side_lbl, side in (("L", -165.0), ("R", 165.0)):
            spawn_wood(
                f"Waldsee_TimberJetty_Rail_{side_lbl}",
                unreal.Vector(sp.x + ux * jetty_mid + rx * side, sp.y + uy * jetty_mid + ry * side, end_z + 95.0),
                rot_yaw(j_yaw),
                unreal.Vector(jetty_len / 100.0, 0.14, 0.14),
            )
        unreal.log(f"[WaldseeFix] Built full roadside-to-water boardwalk ({bw_len/100:.1f}m) + 30m Timber Jetty over Waldsee!")

        # 3. Also open a clean wide vista right at km 6.93 (South-West Waldsee overlook where user looked across lake!)
        sp69 = spline.get_location_at_distance_along_spline(693000.0, unreal.SplineCoordinateSpace.WORLD)
        v69x, v69y = cx - sp69.x, cy - sp69.y
        l69 = max(1.0, math.hypot(v69x, v69y))
        u69x, u69y = v69x / l69, v69y / l69
        clr = by_lbl.get("LakeVistaClearing_Waldsee_693")
        if not clr:
            clr = self.eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(sp69.x + u69x * 2800.0, sp69.y + u69y * 2800.0, sp69.z),
                rot_yaw(math.degrees(math.atan2(u69y, u69x))),
            )
            clr.set_actor_label("LakeVistaClearing_Waldsee_693")
            clr.set_folder_path("WaterAndLandmarks")
            clr.static_mesh_component.set_static_mesh(cube)
            clr.static_mesh_component.set_collision_profile_name("NoCollision")
            clr.static_mesh_component.set_cast_shadow(False)
            clr.static_mesh_component.set_visibility(False, True)
            clr.static_mesh_component.set_hidden_in_game(True, True)
            clr.set_actor_hidden_in_game(True)
            clr.tags = [unreal.Name("CanopyClearingMask")]
            clr.set_editor_property("is_spatially_loaded", False)
        clr.set_actor_scale3d(unreal.Vector(140.0, 140.0, 30.0))
        clr.modify()

    def setup_always_loaded_far_shore_and_interior_trees(self):
        # 1. Mark all existing PCG_v2_Interior_* tiles as is_spatially_loaded = False so Adlerberg & interior are ALWAYS forested from any distance!
        self.tiles_to_gen = []
        for a in self.eas.get_all_level_actors():
            lbl = a.get_actor_label()
            if lbl.startswith("PCG_v2_Interior_"):
                a.set_editor_property("is_spatially_loaded", False)
                a.modify()
                # Regenerate PCG_v2_Interior_3_3 (had 0 trees earlier!) + Adlerberg slopes
                iskm = sum(c.get_instance_count() for c in a.get_components_by_class(unreal.InstancedSkinnedMeshComponent))
                if iskm == 0 or "3_3" in lbl or "2_3" in lbl:
                    self.tiles_to_gen.append(a)

        # 2. Spawn 4 ALWAYS-LOADED lightweight Trees-Only far-shore rings around Waldsee & Tannensee
        #    so looking across the 1.35 km wide lake NEVER shows bare brown/green unstreamed hills!
        for a in list(self.eas.get_all_level_actors()):
            if a.get_actor_label().startswith("PCG_v2_FarShore_"):
                self.eas.destroy_actor(a)

        self.sub.set_graph_automatic_regeneration_paused(self.g_distant, True)
        far_specs = [
            # North, East, West, South banks of Waldsee (centered around (2200, -1050)m)
            ("PCG_v2_FarShore_Waldsee_N",  220000.0,  -35000.0, 750.0, 420.0, 7101),
            ("PCG_v2_FarShore_Waldsee_E",  315000.0, -105000.0, 420.0, 620.0, 7102),
            ("PCG_v2_FarShore_Waldsee_W",  125000.0, -105000.0, 420.0, 620.0, 7103),
            ("PCG_v2_FarShore_Waldsee_S",  220000.0, -175000.0, 750.0, 420.0, 7104),
            # Far bank of Tannensee (-3100, 1320)m
            ("PCG_v2_FarShore_Tannensee", -310000.0,  132000.0, 520.0, 440.0, 7105),
        ]
        for lbl, cx, cy, sx, sy, seed in far_specs:
            info = self.sub.spawn_graph_instance(
                self.g_distant,
                lbl,
                unreal.Transform(
                    location=unreal.Vector(cx, cy, 0.0),
                    rotation=rot_yaw(0.0),
                    scale=unreal.Vector(sx, sy, 220.0),
                ),
            )
            actor = info.actor
            actor.set_actor_label(lbl)
            actor.set_folder_path("ForestPCGTiles_v2/FarShoreAlwaysLoaded")
            actor.set_editor_property("is_spatially_loaded", False)
            comp = actor.get_component_by_class(unreal.PCGComponent)
            comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
            comp.set_editor_property("seed", seed)
            actor.modify()
            self.tiles_to_gen.append(actor)

        unreal.log(f"[WaldseeFix] Queued {len(self.tiles_to_gen)} always-loaded lightweight Trees-Only tiles for far shores & Adlerberg!")

    def tick(self, dt):
        if self.done:
            return

        if self.phase == "setup":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            self.rebuild_waldsee_jetty_and_vistas()
            self.setup_always_loaded_far_shore_and_interior_trees()
            self.phase = "gen"
            return

        if self.phase == "gen":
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
                unreal.log(f"[WaldseeFix] [{self.gen_idx}/{len(self.tiles_to_gen)}] {vol.get_actor_label()}: {iskm:,} static trees ({time.time()-self.active_t0:.1f}s)")
                self.active_res = None
                self.active_vol = None
                return

            if self.gen_idx < len(self.tiles_to_gen):
                vol = self.tiles_to_gen[self.gen_idx]
                self.gen_idx += 1
                comp = vol.get_component_by_class(unreal.PCGComponent)
                comp.cleanup_local(True)
                self.active_vol = vol
                self.active_t0 = time.time()
                self.active_res = self.sub.execute_graph_instance(comp)
                return

            self.done = True
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[WaldseeFix] ALL FAR-SHORE TREES + WALDSEE BOARDWALK & JETTY SAVED!")
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_wf = WaldseeFixer()
_wf.handle = unreal.register_slate_post_tick_callback(_wf.tick)
