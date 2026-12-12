import math
import traceback
import unreal


class DiagScript:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        # Load Water, Landscape, CyclingTrail, Waterfall
        keep = [
            d.guid for d in all_descs
            if any(k in str(d.label) or k in str(d.native_class) for k in ("Water", "Landscape", "CyclingTrail", "MossGorge"))
        ]
        self.lib.load_actors(keep)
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
            actors = self.eas.get_all_level_actors()
            # 1. Inspect WaterZone & WaterBodyLake
            for a in actors:
                lbl = a.get_actor_label()
                if "WaterZone_Waldsee" in lbl or "WaterBodyLake_Waldsee" in lbl or "WaterBodyRiver_Creek_1" in lbl:
                    unreal.log(f"[Diag] Actor={lbl} class={a.get_class().get_name()} loc={a.get_actor_location()}")
                    if "WaterZone" in lbl:
                        for prop in ("zone_extent", "render_target_resolution", "tessellated_water_mesh_extent", "b_is_local_only_tessellation_enabled", "b_half_precision_water_info", "overlap_priority", "water_mesh"):
                            try:
                                unreal.log(f"[Diag]   WZ.{prop} = {a.get_editor_property(prop)}")
                            except Exception as ex:
                                unreal.log(f"[Diag]   WZ.{prop} err={ex}")
                        wm = a.get_component_by_class(unreal.WaterMeshComponent)
                        if wm:
                            for p2 in ("tile_size", "extent_in_tiles", "force_collapse_density_level", "far_distance_mesh_extent", "far_distance_material"):
                                try:
                                    unreal.log(f"[Diag]   WM.{p2} = {wm.get_editor_property(p2)}")
                                except Exception as ex:
                                    unreal.log(f"[Diag]   WM.{p2} err={ex}")
                    elif "WaterBody" in lbl:
                        wbc = a.get_water_body_component()
                        for p3 in ("water_material", "underwater_post_process_material", "target_wave_mask_depth", "max_wave_height", "affects_landscape", "always_generate_water_mesh_tiles"):
                            try:
                                unreal.log(f"[Diag]   WBC.{p3} = {wbc.get_editor_property(p3)}")
                            except Exception as ex:
                                unreal.log(f"[Diag]   WBC.{p3} err={ex}")
                        sp = a.get_water_spline()
                        if sp:
                            unreal.log(f"[Diag]   Spline pts={sp.get_number_of_spline_points()} p0={sp.get_location_at_spline_point(0, unreal.SplineCoordinateSpace.WORLD)} p5={sp.get_location_at_spline_point(min(5, sp.get_number_of_spline_points()-1), unreal.SplineCoordinateSpace.WORLD)}")

            # 2. Inspect Landscape & Seam location (km 8.97)
            trail = next((a for a in actors if a.get_actor_label() == "CyclingTrailLoop"), None)
            non_ls = [a for a in actors if "Landscape" not in a.get_class().get_name()]
            if trail:
                sp = trail.get_component_by_class(unreal.SplineComponent)
                p897 = sp.get_location_at_distance_along_spline(897000.0, unreal.SplineCoordinateSpace.WORLD)
                t897 = sp.get_tangent_at_distance_along_spline(897000.0, unreal.SplineCoordinateSpace.WORLD)
                unreal.log(f"[Diag] km 8.97 loc={p897} tan={t897}")
                # Check Waldsee elevation profile from km 6.72 toward lake center
                p672 = sp.get_location_at_distance_along_spline(672000.0, unreal.SplineCoordinateSpace.WORLD)
                vx, vy = 220000.0 - p672.x, -105000.0 - p672.y
                vl = math.hypot(vx, vy)
                ux, uy = vx / vl, vy / vl
                zs = []
                for dm in (0, 5, 10, 15, 20, 30, 50, 100, 200, 400):
                    tx, ty = p672.x + ux * dm * 100.0, p672.y + uy * dm * 100.0
                    hit = unreal.SystemLibrary.line_trace_single(
                        self.world, unreal.Vector(tx, ty, 50000.0), unreal.Vector(tx, ty, -50000.0),
                        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
                    )
                    zs.append(f"{dm}m:{hit.to_tuple()[4].z:.1f}" if hit else f"{dm}m:NONE")
                unreal.log(f"[Diag] Waldsee Z profile from km 6.72 (roadZ={p672.z:.1f}): " + ", ".join(zs))

            ls_actors = [a for a in actors if a.get_class().get_name() in ("Landscape", "LandscapeStreamingProxy")]
            unreal.log(f"[Diag] Loaded Landscape actors: {len(ls_actors)}")
            for la in ls_actors[:3]:
                props = {}
                for pn in ("b_enable_nanite", "enable_nanite", "lod0_screen_size", "lod0_distribution_setting", "lod_distribution_setting", "max_lod_level", "export_lod", "negative_z_bounds_extension", "positive_z_bounds_extension"):
                    try:
                        props[pn] = la.get_editor_property(pn)
                    except Exception:
                        pass
                unreal.log(f"[Diag]   {la.get_actor_label()} ({la.get_class().get_name()}): {props}")

            # 3. Inspect SM_Waterfall_Arc & M_Waterfall
            wf_arc = unreal.EditorAssetLibrary.load_asset("/Game/WaterMaterials/Meshes/SM_Waterfall_Arc")
            if wf_arc:
                bb = wf_arc.get_bounding_box()
                unreal.log(f"[Diag] SM_Waterfall_Arc bbox min={bb.min} max={bb.max} size={bb.max - bb.min}")
            m_wf = unreal.EditorAssetLibrary.load_asset("/Game/WaterMaterials/Materials/M_Waterfall")
            if m_wf:
                unreal.log(f"[Diag] M_Waterfall two_sided={m_wf.get_editor_property('two_sided')} blend={m_wf.get_editor_property('blend_mode')}")
            for a in actors:
                if "MossGorge_Waterfall" in a.get_actor_label():
                    unreal.log(f"[Diag]   {a.get_actor_label()}: loc={a.get_actor_location()} rot={a.get_actor_rotation()} sc={a.get_actor_scale3d()}")
        except Exception:
            unreal.log_error("[Diag] EXC:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_d = DiagScript()
_d.handle = unreal.register_slate_post_tick_callback(_d.tick)
