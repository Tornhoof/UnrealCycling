import os
import json
import math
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
            "Landscape", "CyclingTrail", "Adlerberg_"
        ))
    ]
    lib.load_actors(to_load)

    # Set Scale.Z = 200.0 on ALandscape AND every single ALandscapeStreamingProxy!
    ls_count = 0
    for a in eas.get_all_level_actors():
        cname = a.get_class().get_name()
        if "Landscape" in cname:
            sc = a.get_actor_scale3d()
            if abs(sc.z - 200.0) > 0.1:
                a.set_actor_scale3d(unreal.Vector(sc.x, sc.y, 200.0))
                a.modify()
                ls_count += 1
    unreal.log(f"[FixScaleZ] Updated Scale.Z = 200.0 on {ls_count} Landscape/Proxy actor(s)")

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 80000.0), unreal.Vector(x, y, -60000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline_actor = by_lbl["CyclingTrailLoop"]
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # Verify key elevations!
    p0 = spline.get_location_at_distance_along_spline(0.0, unreal.SplineCoordinateSpace.WORLD)
    unreal.log(f"[FixScaleZ] Trailhead Landscape Z = {trace_z(p0.x, p0.y):.1f} cm (target ~1400 cm)")
    unreal.log(f"[FixScaleZ] Bridge 3 Landscape Z  = {trace_z(-134705.4, 340257.8):.1f} cm (target ~2042 cm)")
    unreal.log(f"[FixScaleZ] Waldsee Landscape Z   = {trace_z(220000.0, -105000.0):.1f} cm (target ~-750 cm)")
    unreal.log(f"[FixScaleZ] Tannensee Landscape Z = {trace_z(-310000.0, 132000.0):.1f} cm (target ~3050 cm)")

    # Find exact 400m Adlerberg summit Z and elevate Tower + 18 boulders onto it!
    sx, sy = -25000.0, 20000.0
    best_z = -99999.0
    best_x, best_y = sx, sy
    for ox in range(-12000, 12001, 2000):
        for oy in range(-12000, 12001, 2000):
            z = trace_z(sx + ox, sy + oy, -99999.0)
            if z > best_z:
                best_z = z
                best_x, best_y = sx + ox, sy + oy
    unreal.log(f"[FixScaleZ] Adlerberg Summit Z = {best_z:.1f} cm ({best_z/100:.1f} m) at ({best_x:.0f},{best_y:.0f})")

    base = by_lbl.get("Adlerberg_Tower_Base")
    if base and best_z > 30000.0:
        old_loc = base.get_actor_location()
        dx = best_x - old_loc.x
        dy = best_y - old_loc.y
        dz = (best_z + 150.0) - old_loc.z
        for a in eas.get_all_level_actors():
            lbl = a.get_actor_label()
            if lbl.startswith("Adlerberg_Tower_") or lbl == "Adlerberg_SummitClearingMask":
                loc = a.get_actor_location()
                a.set_actor_location(unreal.Vector(loc.x + dx, loc.y + dy, loc.z + dz), False, False)
                a.modify()
            elif lbl.startswith("Adlerberg_Boulder_"):
                loc = a.get_actor_location()
                nx, ny = loc.x + dx, loc.y + dy
                bz = trace_z(nx, ny, best_z - 400.0)
                a.set_actor_location(unreal.Vector(nx, ny, bz - 120.0), False, False)
                a.modify()
        unreal.log(f"[FixScaleZ] Elevated Adlerberg Tower & boulders onto {best_z/100:.1f}m summit!")

    # Re-snap CyclingTrailLoop to exact restored road Z, keeping all 3 bridges level at manifest Z!
    bridges = manifest["bridges"]
    for i in range(spline.get_number_of_spline_points()):
        p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_z(p.x, p.y, p.z)
        for br in bridges:
            if math.hypot(p.x - br["x_cm"], p.y - br["y_cm"]) < 3500.0 and gz < br["z_cm"] - 20.0:
                gz = br["z_cm"]
                break
        spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
    spline.update_spline()
    spline_actor.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[FixScaleZ] SAVED!")

if __name__ == "__main__":
    main()
