import os
import json
import traceback
import unreal

QUEUE_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\regen_queue.json"))

PRIORITY_TILES = [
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
]


class ConvertWaldseeFlora:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        target_guids = [
            d.guid for d in all_descs
            if any(k in str(d.label) for k in ("Rem_Waldsee_PenTree_", "Rem_Waldsee_Bulrush_", "Rem_Waldsee_Reed_", "Rem_Waldsee_Rose_", "Rem_Waldsee_Flora_ISKM"))
        ]
        self.lib.load_actors(target_guids)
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
            by_mesh = {}
            to_destroy = []
            for a in self.eas.get_all_level_actors():
                lbl = a.get_actor_label()
                if lbl == "Rem_Waldsee_Flora_ISKM":
                    to_destroy.append(a)
                    continue
                if any(lbl.startswith(p) for p in ("Rem_Waldsee_PenTree_", "Rem_Waldsee_Bulrush_", "Rem_Waldsee_Reed_", "Rem_Waldsee_Rose_")):
                    comp = a.get_component_by_class(unreal.SkeletalMeshComponent)
                    if comp:
                        skm = comp.get_skeletal_mesh_asset()
                        if skm:
                            by_mesh.setdefault(skm, []).append(a.get_actor_transform())
                    to_destroy.append(a)

            for a in to_destroy:
                self.eas.destroy_actor(a)

            holder = self.eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(0.0, 0.0, 0.0),
                unreal.Rotator(0.0, 0.0, 0.0),
            )
            holder.set_actor_label("Rem_Waldsee_Flora_ISKM")
            holder.set_folder_path("WaterAndLandmarks/WaldseeShore")
            holder.static_mesh_component.set_collision_profile_name("NoCollision")
            holder.set_editor_property("is_spatially_loaded", True)

            sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
            handles = sds.k2_gather_subobject_data_for_instance(holder)
            root_handle = handles[0]

            tot_inst = 0
            comp_cnt = 0
            for skm, transforms in by_mesh.items():
                params = unreal.AddNewSubobjectParams(
                    parent_handle=root_handle,
                    new_class=unreal.InstancedSkinnedMeshComponent,
                    blueprint_context=None,
                )
                new_handle, fail_reason = sds.add_new_subobject(params)
                sub_data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(new_handle)
                isc = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(sub_data)
                if not isc:
                    unreal.log_warning(f"[FixWaldsee] add_new_subobject failed: {fail_reason}")
                    continue
                if hasattr(isc, "set_skinned_asset_and_update"):
                    isc.set_skinned_asset_and_update(skm, True)
                else:
                    isc.set_editor_property("skinned_asset", skm)
                isc.set_collision_profile_name("NoCollision")
                isc.set_editor_property("render_static", True)
                for xf in transforms:
                    try:
                        isc.add_instance(xf, 0, True)
                        tot_inst += 1
                    except Exception:
                        try:
                            isc.add_instance(xf, 0)
                            tot_inst += 1
                        except Exception as ex2:
                            unreal.log_warning(f"[FixWaldsee] add_instance err: {ex2}")
                isc.modify()
                comp_cnt += 1

            holder.modify()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

            with open(QUEUE_PATH, "w") as f:
                json.dump(PRIORITY_TILES, f, indent=2)

            unreal.log(f"[FixWaldsee] SUCCESS! Collapsed {len(to_destroy)} SkeletalMeshActors -> {comp_cnt} static ISKM components ({tot_inst} instances) & re-queued {len(PRIORITY_TILES)} PCG tiles!")
        except Exception:
            unreal.log_error("[FixWaldsee] EXCEPTION:\n" + traceback.format_exc())
        finally:
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_c = ConvertWaldseeFlora()
_c.handle = unreal.register_slate_post_tick_callback(_c.tick)
