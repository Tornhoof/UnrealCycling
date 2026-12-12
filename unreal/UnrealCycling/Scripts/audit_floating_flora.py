"""
Systematic world-wide scanner & fixer for floating, flipped, or road-encroaching
custom flora/shrub/tree/rock instances across /Game/Maps/AlpineForest40km.

Checks BOTH InstancedStaticMeshComponent AND InstancedSkinnedMeshComponent
(plus individual StaticMeshActors) against TRUE Landscape-only Z traces.

Usage (inside Unreal Editor Python):
  import audit_floating_flora
  audit_floating_flora.scan_world(fix=False)   # dry-run audit report
  audit_floating_flora.scan_world(fix=True)    # re-ground, upright & clear road
"""
import math
import random
import unreal

# Prefixes of intentionally elevated structures / mountain meshes to skip
SKIP_PREFIXES = (
    "Adlerberg_AlpineMassif",
    "Adlerberg_3Zone_Foliage",  # seated on SM_Adlerberg_AlpineMassif, not Landscape
    "TimberBridge_",
    "Bridge_",
    "SignV2_",
    "Forsthuette_",
    "Rem_Forsthuette_",
    "Rem_Pier1_TimberPier",
    "Rem_EastJetty_PlankJetty",
    "Rem_WaterSurface_",
    "WaterBody",
    "WaterZone",
    "CanopyClearing_",
    "WaterClearingMask_",
    "Rem_EastJetty_PathClearMask",
    "PCG_v2_",
    "Landscape",
    "CyclingTrail",
    "UDW_",
    "Ultra_Dynamic_",
)

FLORA_KEYWORDS = (
    "flora", "fern", "bracken", "bilberry", "heather", "grass", "fescue",
    "birch", "spruce", "pine", "tree", "shrub", "bush", "reed", "plant",
    "anemone", "clover", "clover", "moss", "clover", "wildflower",
)


def _is_flora_actor_or_mesh(label: str, mesh_name: str) -> bool:
    s = (label + " " + mesh_name).lower()
    return any(k in s for k in FLORA_KEYWORDS)


def _sample_spline_xy(eas, step_cm: int = 200):
    pts = []
    for a in eas.get_all_level_actors():
        if "CyclingTrailLoop" in a.get_actor_label():
            sc = a.get_component_by_class(unreal.SplineComponent)
            if sc:
                total = sc.get_spline_length()
                for d in range(0, int(total), step_cm):
                    p = sc.get_location_at_distance_along_spline(float(d), unreal.SplineCoordinateSpace.WORLD)
                    pts.append((p.x, p.y))
            break
    return pts


def _min_road_dist_cm(x: float, y: float, spline_pts) -> float:
    best2 = 1e18
    for sx, sy in spline_pts:
        dx = x - sx
        dy = y - sy
        d2 = dx * dx + dy * dy
        if d2 < best2:
            best2 = d2
    return math.sqrt(best2)


def _trace_true_landscape_z(world, non_ls_actors, x: float, y: float):
    hits = unreal.SystemLibrary.line_trace_multi(
        world,
        unreal.Vector(x, y, 60000.0),
        unreal.Vector(x, y, -10000.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        False,
        non_ls_actors,
        unreal.DrawDebugTrace.NONE,
        True,
    )
    if hits:
        for h in hits:
            tup = h.to_tuple()
            ha = tup[9]
            if ha and "Landscape" in ha.get_class().get_name():
                return tup[4].z
    return None


def _get_sk_instance_transforms(comp):
    """Read all world transforms from an InstancedSkinnedMeshComponent in UE 5.9 via instance_data (Transform3f)."""
    arr = comp.get_editor_property("instance_data")
    if arr is None:
        return None
    comp_tf = comp.get_world_transform()
    cx, cy, cz = comp_tf.translation.x, comp_tf.translation.y, comp_tf.translation.z
    out = []
    for item in arr:
        t3f = item.get_editor_property("transform")
        tr = t3f.translation
        rq = t3f.rotation
        sc = t3f.scale3d
        q = unreal.Quat(float(rq.x), float(rq.y), float(rq.z), float(rq.w))
        loc = unreal.Vector(cx + float(tr.x), cy + float(tr.y), cz + float(tr.z))
        tf = unreal.Transform(location=loc, rotation=q.rotator(), scale=unreal.Vector(float(sc.x), float(sc.y), float(sc.z)))
        out.append(tf)
    return out


def scan_world(
    fix: bool = False,
    float_thresh_cm: float = 85.0,
    sink_thresh_cm: float = -150.0,
    tilt_thresh_deg: float = 18.0,
    min_road_flora_cm: float = 440.0,
    min_road_tree_cm: float = 750.0,
):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = ues.get_editor_world()
    all_actors = list(eas.get_all_level_actors())
    non_ls = [a for a in all_actors if "Landscape" not in a.get_class().get_name()]
    spline_pts = _sample_spline_xy(eas)

    report = []
    totals = {"actors_scanned": 0, "floating": 0, "flipped": 0, "on_road": 0, "unreadable_sk": 0, "fixed_actors": 0}

    for a in all_actors:
        lbl = a.get_actor_label()
        if any(lbl.startswith(p) for p in SKIP_PREFIXES):
            continue

        # 1. Scan InstancedStaticMeshComponents
        ism_comps = a.get_components_by_class(unreal.InstancedStaticMeshComponent)
        sk_comps = a.get_components_by_class(unreal.InstancedSkinnedMeshComponent)
        if not ism_comps and not sk_comps:
            continue

        totals["actors_scanned"] += 1
        actor_issues = []

        for c in ism_comps:
            mname = c.static_mesh.get_name() if c.static_mesh else ""
            if not _is_flora_actor_or_mesh(lbl, mname):
                continue
            is_tree = "tree_" in mname.lower() or "birch" in lbl.lower()
            road_min = min_road_tree_cm if is_tree else min_road_flora_cm
            cnt = c.get_instance_count()
            n_float = n_flip = n_road = 0
            rebuilt = []
            rng = random.Random(hash((lbl, mname)) & 0xFFFFFFFF)
            for i in range(cnt):
                tf = c.get_instance_transform(i, True)
                p = tf.translation
                rot = tf.rotation.rotator()
                gz = _trace_true_landscape_z(world, non_ls, p.x, p.y)
                dz = (p.z - gz) if gz is not None else 0.0
                rdist = _min_road_dist_cm(p.x, p.y, spline_pts) if spline_pts else 99999.0
                bad_float = gz is not None and (dz > float_thresh_cm or dz < sink_thresh_cm)
                bad_flip = abs(rot.pitch) > tilt_thresh_deg or abs(rot.roll) > tilt_thresh_deg
                bad_road = rdist < road_min
                if bad_float:
                    n_float += 1
                if bad_flip:
                    n_flip += 1
                if bad_road:
                    n_road += 1
                if fix:
                    if bad_road:
                        continue
                    new_z = (gz - (15.0 if is_tree else 3.0)) if (gz is not None and bad_float) else p.z
                    new_rot = unreal.Rotator(
                        pitch=rng.uniform(-1.5, 1.5) if is_tree else 0.0,
                        yaw=rot.yaw if not bad_flip else rng.uniform(0.0, 360.0),
                        roll=rng.uniform(-1.5, 1.5) if is_tree else 0.0,
                    ) if bad_flip else rot
                    rebuilt.append(unreal.Transform(location=unreal.Vector(p.x, p.y, new_z), rotation=new_rot, scale=tf.scale3d))
            if n_float or n_flip or n_road:
                totals["floating"] += n_float
                totals["flipped"] += n_flip
                totals["on_road"] += n_road
                actor_issues.append(f"ISM {mname} ({cnt}): float={n_float} flip={n_flip} road={n_road}")
                if fix:
                    a.modify()
                    c.modify()
                    c.clear_instances()
                    for ntf in rebuilt:
                        c.add_instance(ntf, True)
                    totals["fixed_actors"] += 1

        # 2. Scan InstancedSkinnedMeshComponents (Bracken Ferns, Bilberry, Heather, Trees!)
        for c in sk_comps:
            mname = c.skinned_asset.get_name() if c.skinned_asset else ""
            if not _is_flora_actor_or_mesh(lbl, mname):
                continue
            is_tree = "tree_" in mname.lower()
            road_min = min_road_tree_cm if is_tree else min_road_flora_cm
            cnt = c.get_instance_count()
            tfs = _get_sk_instance_transforms(c)
            if tfs is None:
                totals["unreadable_sk"] += 1
                actor_issues.append(f"SKM {mname} ({cnt}): UNREADABLE_API (needs direct rebuild or bounds check!)")
                continue
            n_float = n_flip = n_road = 0
            rebuilt = []
            rng = random.Random(hash((lbl, mname)) & 0xFFFFFFFF)
            for tf in tfs:
                p = tf.translation
                rot = tf.rotation.rotator()
                gz = _trace_true_landscape_z(world, non_ls, p.x, p.y)
                dz = (p.z - gz) if gz is not None else 0.0
                rdist = _min_road_dist_cm(p.x, p.y, spline_pts) if spline_pts else 99999.0
                bad_float = gz is not None and (dz > float_thresh_cm or dz < sink_thresh_cm)
                bad_flip = abs(rot.pitch) > tilt_thresh_deg or abs(rot.roll) > tilt_thresh_deg
                bad_road = rdist < road_min
                if bad_float:
                    n_float += 1
                if bad_flip:
                    n_flip += 1
                if bad_road:
                    n_road += 1
                if fix:
                    if bad_road:
                        continue
                    new_z = (gz - (15.0 if is_tree else 3.0)) if (gz is not None and bad_float) else p.z
                    new_rot = unreal.Rotator(
                        pitch=rng.uniform(-1.5, 1.5) if is_tree else 0.0,
                        yaw=rot.yaw if not bad_flip else rng.uniform(0.0, 360.0),
                        roll=rng.uniform(-1.5, 1.5) if is_tree else 0.0,
                    ) if bad_flip else rot
                    rebuilt.append(unreal.Transform(location=unreal.Vector(p.x, p.y, new_z), rotation=new_rot, scale=tf.scale3d))
            if n_float or n_flip or n_road:
                totals["floating"] += n_float
                totals["flipped"] += n_flip
                totals["on_road"] += n_road
                actor_issues.append(f"SKM {mname} ({cnt}): float={n_float} flip={n_flip} road={n_road}")
                if fix:
                    a.modify()
                    c.modify()
                    c.clear_instances()
                    for ntf in rebuilt:
                        c.add_instance(ntf, 0, True)
                    totals["fixed_actors"] += 1

        if actor_issues:
            report.append(f"ACTOR {lbl}:\n  " + "\n  ".join(actor_issues))

    summary = f"SCAN COMPLETE (fix={fix}): {totals}"
    report.insert(0, summary)
    return "\n".join(report)
