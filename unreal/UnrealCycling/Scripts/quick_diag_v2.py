import os
import json
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))

def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in (
            "Landscape", "CyclingTrail", "TimberBridge_", "CreekWater_", "Waldsee_AlpineLake", "Tannensee_ForestLake", "SignV2_", "Forsthuette_"
        ))
    ]
    lib.load_actors(to_load)

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 60000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else None

    with open(MANIFEST_PATH, "r") as f:
        m = json.load(f)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline = by_lbl["CyclingTrailLoop"].get_component_by_class(unreal.SplineComponent)

    # Check Landscape Z vs Spline Z vs Actor Z at Trailhead, Bridges 1-3, Waldsee, Tannensee, Forsthuette
    p0 = spline.get_location_at_distance_along_spline(0.0, unreal.SplineCoordinateSpace.WORLD)
    unreal.log(f"[QuickDiag] Trailhead km0: spline_z={p0.z:.1f} landscape_z={trace_z(p0.x, p0.y)}")

    for i, br in enumerate(m["bridges"], 1):
        gz = trace_z(br["x_cm"], br["y_cm"])
        deck = by_lbl.get(f"TimberBridge_{i}_Deck")
        dz = deck.get_actor_location().z if deck else None
        unreal.log(f"[QuickDiag] Bridge {i} ({br['name']}): manifest_z={br['z_cm']:.1f} landscape_z={gz} deck_z={dz}")

    unreal.log(f"[QuickDiag] Waldsee center landscape_z={trace_z(220000, -105000)} water_z={by_lbl['Waldsee_AlpineLake_Water'].get_actor_location().z if 'Waldsee_AlpineLake_Water' in by_lbl else None}")
    unreal.log(f"[QuickDiag] Tannensee center landscape_z={trace_z(-310000, 132000)} water_z={by_lbl['Tannensee_ForestLake_Water'].get_actor_location().z if 'Tannensee_ForestLake_Water' in by_lbl else None}")

    # Check Landscape edit layers!
    ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
    ls = next((a for a in eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
    if ls:
        unreal.log(f"[QuickDiag] Landscape location={ls.get_actor_location()} scale={ls.get_actor_scale3d()} layers={ls_sub.get_edit_layer_names(ls)}")

    # Check M_Alpine40km_Landscape road UV & blend nodes
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/M_Alpine40km_Landscape")
    mel = unreal.MaterialEditingLibrary
    for e in mel.get_material_expressions(mat):
        n = e.get_name()
        if n in ("MaterialExpressionMultiply_18", "MaterialExpressionMultiply_19", "MaterialExpressionConstant_13", "MaterialExpressionConstant_14", "MaterialExpressionConstant3Vector_4", "MaterialExpressionConstant3Vector_5"):
            extra = ""
            if "Constant3Vector" in n:
                extra = f" val={e.get_editor_property('constant')}"
            elif "Constant_" in n:
                extra = f" r={e.get_editor_property('r')}"
            unreal.log(f"[QuickDiag] Mat {n}{extra}")

if __name__ == "__main__":
    main()
