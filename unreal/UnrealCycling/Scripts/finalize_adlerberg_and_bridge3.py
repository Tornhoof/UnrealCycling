import math
import unreal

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
            "Landscape", "CyclingTrail", "Adlerberg_", "TimberBridge_3", "CreekWater_3", "MossGorge"
        ))
    ]
    lib.load_actors(to_load)

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 60000.0), unreal.Vector(x, y, -40000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    gz3 = trace_z(-134705.4, 340257.8, -1.0)
    unreal.log(f"[FinalizePeak] Bridge 3 Landscape Z = {gz3:.1f} cm (target ~2402 cm)")

    # Find exact Adlerberg summit Z on the newly saved heightmap
    sx, sy = -25000.0, 20000.0
    best_z = -99999.0
    best_x, best_y = sx, sy
    for ox in range(-12000, 12001, 2000):
        for oy in range(-12000, 12001, 2000):
            z = trace_z(sx + ox, sy + oy, -99999.0)
            if z > best_z:
                best_z = z
                best_x, best_y = sx + ox, sy + oy
    unreal.log(f"[FinalizePeak] Adlerberg Summit Landscape Z = {best_z:.1f} cm ({best_z/100:.1f} m) at ({best_x:.0f},{best_y:.0f})")

    # Shift Adlerberg_Tower_* and Adlerberg_SummitClearingMask to exact summit Z, and ground each Adlerberg_Boulder_*
    base = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "Adlerberg_Tower_Base"), None)
    if base:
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
                bz = trace_z(nx, ny, best_z - 300.0)
                a.set_actor_location(unreal.Vector(nx, ny, bz - 120.0), False, False)
                a.modify()
        unreal.log(f"[FinalizePeak] Elevated Adlerberg Lookout Tower & boulders by dZ={dz:.1f} cm onto {best_z/100:.1f}m peak!")

    # Re-snap CyclingTrailLoop points to the newly saved clean heightmap
    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    if spline_actor:
        spline = spline_actor.get_component_by_class(unreal.SplineComponent)
        for i in range(spline.get_number_of_spline_points()):
            p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
            gz = trace_z(p.x, p.y, p.z)
            spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
        spline.update_spline()
        spline_actor.modify()
        unreal.log("[FinalizePeak] Re-snapped CyclingTrailLoop to newly saved Landscape!")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[FinalizePeak] SAVED!")

if __name__ == "__main__":
    main()
