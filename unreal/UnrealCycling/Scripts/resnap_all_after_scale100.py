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
        if not str(d.label).startswith("PCG_v2_")
    ]
    lib.load_actors(to_load)

    non_ls = [a for a in eas.get_all_level_actors() if "Landscape" not in a.get_class().get_name()]
    def trace_z(x, y, fb=0.0):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 70000.0), unreal.Vector(x, y, -50000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, non_ls, unreal.DrawDebugTrace.NONE, True,
        )
        return hit.to_tuple()[4].z if hit else fb

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline_actor = by_lbl["CyclingTrailLoop"]
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # 1. Re-snap ALL 736 CyclingTrailLoop points to exact Scale.Z=100 Landscape Z, keeping bridges level at manifest Z!
    bridges = manifest["bridges"]
    n_pts = spline.get_number_of_spline_points()
    min_z, max_z = 1e9, -1e9
    for i in range(n_pts):
        p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_z(p.x, p.y, p.z)
        for br in bridges:
            if math.hypot(p.x - br["x_cm"], p.y - br["y_cm"]) < 3500.0 and gz < br["z_cm"] - 20.0:
                gz = br["z_cm"]
                break
        spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, gz), unreal.SplineCoordinateSpace.WORLD, False)
        min_z = min(min_z, gz)
        max_z = max(max_z, gz)
    spline.update_spline()
    spline_actor.modify()
    unreal.log(f"[ResnapAll] Snapped all {n_pts} spline points to restored Landscape Z (range {min_z/100:.1f}m .. {max_z/100:.1f}m)")

    # Verify key road heights!
    for km in (0.05, 1.93, 6.94, 7.86, 15.78, 19.08, 23.22, 28.97, 34.65):
        sp = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_z(sp.x, sp.y, sp.z)
        unreal.log(f"[ResnapAll]   km {km:5.2f}: spline_z={sp.z:.1f} cm, landscape_z={gz:.1f} cm")

    # 2. Re-ground all 9 Signposts to exact Landscape Z (with bridge road override for signs near bridges)
    for i, lm in enumerate(manifest["landmarks"], start=1):
        sp = spline.get_location_at_distance_along_spline(lm["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        tan = spline.get_tangent_at_distance_along_spline(lm["km"] * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        tan.z = 0.0
        tan.normalize()
        nx, ny = -tan.y, tan.x
        sx, sy = sp.x + nx * 360.0, sp.y + ny * 360.0
        sgz = max(sp.z, trace_z(sx, sy, sp.z))
        for suffix, dz, ot in (("_Post", 95.0, 0.0), ("_Board", 175.0, 0.0), ("_Text", 175.0, -8.0)):
            a = by_lbl.get(f"SignV2_{i:02d}{suffix}")
            if a:
                a.set_actor_location(unreal.Vector(sx + tan.x * ot, sy + tan.y * ot, sgz + dz), False, False)
                a.modify()

    # 3. Re-ground Nebelwald Overlook railing & bench to exact 52m road Z
    ov_sp = spline.get_location_at_distance_along_spline(2897100.0, unreal.SplineCoordinateSpace.WORLD)
    rail = by_lbl.get("Nebelwald_VistaRail_Top")
    if rail:
        loc = rail.get_actor_location()
        rgz = trace_z(loc.x, loc.y, ov_sp.z)
        rail.set_actor_location(unreal.Vector(loc.x, loc.y, rgz + 95.0), False, False)
        rail.modify()
    for p_i in range(5):
        rp = by_lbl.get(f"Nebelwald_VistaRail_Post_{p_i}")
        if rp:
            loc = rp.get_actor_location()
            rp.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, ov_sp.z) + 50.0), False, False)
            rp.modify()

    # 4. Re-ground BirchMeadow fence & bench
    for lbl, a in by_lbl.items():
        if lbl.startswith("BirchMeadow_FencePost_"):
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, loc.z) + 60.0), False, False)
            a.modify()
        elif lbl == "BirchMeadow_FenceRail_55":
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, loc.z) + 55.0), False, False)
            a.modify()
        elif lbl == "BirchMeadow_FenceRail_100":
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, loc.z) + 100.0), False, False)
            a.modify()
        elif lbl == "BirchMeadow_BenchSeat":
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, loc.z) + 46.0), False, False)
            a.modify()
        elif lbl.startswith("BirchMeadow_BenchLeg"):
            loc = a.get_actor_location()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, trace_z(loc.x, loc.y, loc.z) + 22.0), False, False)
            a.modify()

    # 5. Re-ground Forsthütte cabin + warm lantern right on the restored surface
    fh_floor = by_lbl.get("Forsthuette_Floor")
    if fh_floor:
        floc = fh_floor.get_actor_location()
        fgz = trace_z(floc.x, floc.y, floc.z)
        dz = (fgz + 12.0) - floc.z
        if abs(dz) > 1.0:
            for lbl, a in by_lbl.items():
                if lbl.startswith("Forsthuette_"):
                    loc = a.get_actor_location()
                    a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + dz), False, False)
                    a.modify()
            unreal.log(f"[ResnapAll] Shifted Forsthütte cabin + lantern by dZ={dz:.1f} cm onto fgz={fgz:.1f} cm")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[ResnapAll] ALL SPLINE & LANDMARK ELEVATIONS RESTORED & SAVED!")


if __name__ == "__main__":
    main()
