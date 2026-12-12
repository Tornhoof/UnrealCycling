import math
import unreal

def main():
    # 1. Inspect Japanese_Arched_Wooden_Bridge_veqhdjt and M_WeatheredTimber
    for folder in (
        "/Game/Fab/Megascans/3D/Japanese_Arched_Wooden_Bridge_veqhdjt",
        "/Game/Fab/Megascans/3D/Fallen_Log_rjjw2",
        "/Game/Fab/Megascans/3D/Mossy_Log_tjrtcibda",
        "/Game/Fab/Megascans/Surfaces/Gravel_Dirt_Road_ukgjeadew",
        "/Game/Fab/Megascans/Surfaces/Fine_Gravel_pjwu60",
        "/Game/Fab/Megascans/Surfaces/Forest_Path_vl4lccvn",
        "/Game/Fab/Megascans/Surfaces/Mossy_Ground_te4efhel",
        "/Game/Fab/Megascans/Plants",
    ):
        assets = unreal.EditorAssetLibrary.list_assets(folder, recursive=True)
        unreal.log(f"[UserDiag] ASSETS in {folder} ({len(assets)}):")
        for a in assets[:20]:
            unreal.log(f"[UserDiag]   {a}")

    # 2. Inspect Niagara / water / foam assets in UltraDynamicSky
    uds_assets = unreal.EditorAssetLibrary.list_assets("/Game/UltraDynamicSky", recursive=True)
    for a in uds_assets:
        al = a.lower()
        if any(k in al for k in ("niagara", "splash", "water", "rain", "mist", "fog", "ripple", "foam")):
            unreal.log(f"[UserDiag] UDS_FX: {a}")

    # 3. Inspect M_WeatheredTimber expressions
    wt = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_WeatheredTimber")
    if wt:
        exprs = unreal.MaterialEditingLibrary.get_material_property_input_node(wt, unreal.MaterialProperty.MP_BASE_COLOR)
        unreal.log(f"[UserDiag] M_WeatheredTimber BaseColor input={exprs}")

    # 4. Load AlpineForest40km & inspect km 8.97 (Drawingartifact), km 15.40 (wavypath), Bridges 1/2/3, Waldsee shore
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")
    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    all_descs = lib.get_actor_descs()
    lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
    lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)

    # Check Landscape proxy grid & seam at km 8.97
    p897 = spline.get_location_at_distance_along_spline(897000.0, unreal.SplineCoordinateSpace.WORLD)
    t897 = spline.get_tangent_at_distance_along_spline(897000.0, unreal.SplineCoordinateSpace.WORLD)
    unreal.log(f"[UserDiag] km 8.97 (Drawingartifact): pos=({p897.x:.1f},{p897.y:.1f},{p897.z:.1f}) tan=({t897.x:.3f},{t897.y:.3f},{t897.z:.3f})")
    for d in all_descs:
        if "Landscape" in str(d.native_class) or "Landscape" in str(d.label):
            b = d.bounds
            if b.min.x - 5000 <= p897.x <= b.max.x + 5000 and b.min.y - 5000 <= p897.y <= b.max.y + 5000:
                unreal.log(f"[UserDiag]   Near km 8.97 LS proxy: {d.label} min=({b.min.x:.0f},{b.min.y:.0f}) max=({b.max.x:.0f},{b.max.y:.0f})")

    # Check Landscape Actor properties (section size, components, LOD, scale)
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() == "Landscape":
            unreal.log(f"[UserDiag] Landscape actor: loc={a.get_actor_location()} scale={a.get_actor_scale3d()} mat={a.get_editor_property('landscape_material')}")
            for prop in ("max_lod_level", "lod0_screen_size", "lod0_distribution_setting", "lod_distribution_setting", "use_dynamic_material_instance", "b_cast_far_shadow"):
                try:
                    unreal.log(f"[UserDiag]   LS.{prop} = {a.get_editor_property(prop)}")
                except Exception:
                    pass

    # Check Bridges 1, 2, 3 vs ACTUAL spline location & yaw!
    for idx, km in ((1, 1.958), (2, 19.105), (3, 23.242)):
        deck = by_lbl.get(f"TimberBridge_{idx}_Deck")
        if deck:
            dloc = deck.get_actor_location()
            drot = deck.get_actor_rotation()
            # Find closest point on spline to deck!
            k_in = spline.find_input_key_closest_to_world_location(dloc)
            sp_c = spline.get_location_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            sp_t = spline.get_tangent_at_spline_input_key(k_in, unreal.SplineCoordinateSpace.WORLD)
            sp_yaw = math.degrees(math.atan2(sp_t.y, sp_t.x))
            dist_km = spline.get_distance_along_spline_at_spline_input_key(k_in) / 100000.0
            dx, dy, dz = dloc.x - sp_c.x, dloc.y - sp_c.y, dloc.z - sp_c.z
            unreal.log(f"[UserDiag] Bridge_{idx}: deck=({dloc.x:.0f},{dloc.y:.0f},{dloc.z:.1f}) yaw={drot.yaw:.1f} scale={deck.get_actor_scale3d()} | spline@{dist_km:.3f}km=({sp_c.x:.0f},{sp_c.y:.0f},{sp_c.z:.1f}) sp_yaw={sp_yaw:.1f} | DELTA=({dx:.0f},{dy:.0f},{dz:.1f})")

    # Check Waldsee shore distance along km 6.6 .. 9.6
    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y, fb=9999.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 50000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    cx, cy = 220000.0, -105000.0
    for km_i in range(67, 96, 2):
        km = km_i / 10.0
        sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        vx, vy = cx - sp.x, cy - sp.y
        vl = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / vl, vy / vl
        shore_m = -1
        for d_m in range(4, 90, 2):
            if trace_z(sp.x + ux * d_m * 100.0, sp.y + uy * d_m * 100.0) <= 85.0:
                shore_m = d_m
                break
        unreal.log(f"[UserDiag] Waldsee km={km:.1f}: roadZ={sp.z:.0f}cm shoreDist={shore_m}m")

    # Check km 15.40 (wavypath) terrain profile every 2m along road!
    zs = []
    for dm in range(-20, 42, 4):
        p = spline.get_location_at_distance_along_spline((15400.0 + dm) * 100.0, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_z(p.x, p.y, p.z)
        zs.append(f"{dm:+d}m:sp={p.z:.0f}/ls={gz:.0f}")
    unreal.log("[UserDiag] km 15.40 wavypath: " + " | ".join(zs))

if __name__ == "__main__":
    main()
