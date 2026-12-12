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

    # Load all LandscapeStreamingProxy + CyclingTrail + Water/Landmarks
    descs = lib.get_actor_descs()
    to_load = [
        d.guid for d in descs
        if any(k in str(d.label) or k in str(d.native_class) for k in ("Landscape", "CyclingTrail", "Waldsee", "Tannensee", "Bridge", "CreekWater", "Waterfall", "SignV2"))
    ]
    lib.load_actors(to_load)

    def trace_z(x, y):
        start = unreal.Vector(x, y, 50000.0)
        end = unreal.Vector(x, y, -50000.0)
        hit = unreal.SystemLibrary.line_trace_single(
            world, start, end,
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            False, [], unreal.DrawDebugTrace.NONE, True
        )
        if hit:
            loc = hit.to_tuple()[4]  # impact_point
            return loc.z
        return None

    with open(MANIFEST_PATH, "r") as f:
        m = json.load(f)

    # 1. Bridges
    unreal.log("[Diag] === BRIDGES ===")
    for i, br in enumerate(m["bridges"], 1):
        gz = trace_z(br["x_cm"], br["y_cm"])
        unreal.log(f"[Diag] Bridge {i} ({br['name']}): manifest_z={br['z_cm']:.1f}cm, landscape_z={gz}")

    # 2. Waldsee center, rings, and road around km 7..11
    lk = m["lake"]
    cx, cy, wz = lk["cx_cm"], lk["cy_cm"], lk["z_cm"]
    unreal.log(f"[Diag] === WALDSEE center=({cx:.0f},{cy:.0f}) water_z={wz:.1f} ===")
    unreal.log(f"[Diag] Waldsee center landscape_z = {trace_z(cx, cy)}")
    for frac in (0.3, 0.6, 0.85, 1.0, 1.15):
        zs = []
        for k in range(8):
            ang = k * math.pi / 4.0
            px = cx + math.cos(ang) * 67500.0 * frac
            py = cy + math.sin(ang) * 46000.0 * frac
            z = trace_z(px, py)
            if z is not None:
                zs.append(round(z, 0))
        unreal.log(f"[Diag] Waldsee ring frac={frac:.2f}: min={min(zs) if zs else None} max={max(zs) if zs else None} vals={zs}")

    spline_actor = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "CyclingTrailLoop"), None)
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)
    for km in (6.5, 7.0, 7.8, 8.5, 9.5, 10.5, 11.5):
        p = spline.get_location_at_distance_along_spline(km * 100000.0, unreal.SplineCoordinateSpace.WORLD)
        gz = trace_z(p.x, p.y)
        unreal.log(f"[Diag] Road km {km:.1f}: spline_z={p.z:.0f} landscape_z={gz} pos=({p.x:.0f},{p.y:.0f})")

    # 3. Tannensee
    lk2 = m["lake2"]
    c2x, c2y, w2z = lk2["cx_cm"], lk2["cy_cm"], lk2["z_cm"]
    unreal.log(f"[Diag] === TANNENSEE center=({c2x:.0f},{c2y:.0f}) water_z={w2z:.1f} ===")
    unreal.log(f"[Diag] Tannensee center landscape_z = {trace_z(c2x, c2y)}")
    for frac in (0.5, 0.85, 1.0, 1.15):
        zs = []
        for k in range(8):
            ang = k * math.pi / 4.0
            px = c2x + math.cos(ang) * 27000.0 * frac
            py = c2y + math.sin(ang) * 20000.0 * frac
            z = trace_z(px, py)
            if z is not None:
                zs.append(round(z, 0))
        unreal.log(f"[Diag] Tannensee ring frac={frac:.2f}: min={min(zs) if zs else None} max={max(zs) if zs else None} vals={zs}")

    # 4. Inspect M_Alpine40km_Landscape texture samplers
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/M_Alpine40km_Landscape")
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)
    unreal.log(f"[Diag] === M_Alpine40km_Landscape ({len(exprs)} exprs) ===")
    for e in exprs:
        cname = e.get_class().get_name()
        if "TextureSample" in cname or "Constant" in cname or "Multiply" in cname:
            extra = ""
            if "TextureSample" in cname:
                t = e.get_editor_property("texture")
                extra = f" tex={t.get_name() if t else None}"
            elif cname == "MaterialExpressionConstant":
                extra = f" r={e.get_editor_property('r')}"
            elif cname == "MaterialExpressionConstant2Vector":
                extra = f" ({e.get_editor_property('r')}, {e.get_editor_property('g')})"
            unreal.log(f"[Diag]   {e.get_name()} ({cname}){extra}")

if __name__ == "__main__":
    main()
