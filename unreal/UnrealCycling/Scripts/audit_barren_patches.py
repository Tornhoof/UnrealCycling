import os
"""Automated World-Wide Barren-Patch & Distant-Ridge Vegetation Audit for /Game/Maps/AlpineForest40km.

Performs three complementary checks across the full 8 km x 8 km landscape and 36.8 km trail:
  1. Mask & Clearing Corridor Audit:
     Flags oversized CreekWaterMask or CanopyClearingMask boxes along the trail.
  2. Uncovered Terrain & Distant-Ridge Sightline Audit:
     Loads all 64 LandscapeStreamingProxies, samples the entire 8 km x 8 km terrain on an 80 m grid,
     checks coverage against every PCG_v2_* tile and manual Rem_*Forest* actor, and tests terrain
     line-of-sight from 368 viewpoints (every 100 m) along CyclingTrailLoop (up to 2,200 m range).
     Clusters contiguous visible bare hills/patches with trail km, distance, elevation, and cause.
  3. PCG Tile Tree-Density & Interior-Gap Audit (optional, pass check_pcg_density=True):
     Loads PCG_v2_* tiles in batches, bins every actual tree/ISM/SKM instance into 120 m x 120 m
     cells, and flags any elevated interior hilltops/slopes (visible from the trail) that have
     zero trees even though they sit inside a PCG volume (e.g. slope/corridor cutoffs).

Run inside Unreal Editor Python console:
    import importlib, sys
    sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "unreal/UnrealCycling/Scripts")))
    import audit_barren_patches; importlib.reload(audit_barren_patches)
    audit_barren_patches.run_full_audit()
"""
import math
from collections import defaultdict, deque
import unreal


def _point_in_box2d(x: float, y: float, b: unreal.Box) -> bool:
    return (b.min.x <= x <= b.max.x) and (b.min.y <= y <= b.max.y)


def _cluster_cells(cells):
    """8-connected clustering of (gx, gy) integer grid cells."""
    cell_set = set(cells)
    visited = set()
    clusters = []
    for c in cell_set:
        if c in visited:
            continue
        q = deque([c])
        visited.add(c)
        comp = []
        while q:
            cx, cy = q.popleft()
            comp.append((cx, cy))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nb = (cx + dx, cy + dy)
                    if nb in cell_set and nb not in visited:
                        visited.add(nb)
                        q.append(nb)
        clusters.append(comp)
    clusters.sort(key=len, reverse=True)
    return clusters


def audit_masks(corridor_half_m: float = 105.0) -> str:
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = eas.get_all_level_actors()
    spline_actor = next((a for a in actors if a.get_actor_label() == "CyclingTrailLoop"), None)
    if not spline_actor:
        return "ERROR: CyclingTrailLoop not found."
    sc = spline_actor.get_component_by_class(unreal.SplineComponent)

    rows = []
    for a in actors:
        tags = [str(t) for t in a.tags]
        if not any(t in ("CreekWaterMask", "CanopyClearingMask") for t in tags):
            continue
        loc = a.get_actor_location()
        _, ext = a.get_actor_bounds(False)
        key = sc.find_input_key_closest_to_world_location(loc)
        km = sc.get_distance_along_spline_at_spline_input_key(key) / 100000.0
        sp = sc.get_location_at_spline_input_key(key, unreal.SplineCoordinateSpace.WORLD)
        lat_m = math.hypot(loc.x - sp.x, loc.y - sp.y) / 100.0
        sx, sy = 2.0 * ext.x / 100.0, 2.0 * ext.y / 100.0
        far_edge_m = lat_m + 0.5 * max(sx, sy)
        area_m2 = sx * sy
        risk = ""
        if (
            "CreekWaterMask" in tags
            and area_m2 > 220.0
            and "Tannensee" not in a.get_actor_label()
            and "Water" not in a.get_actor_label()
        ):
            risk = "HIGH (large CreekWaterMask clears all grass/ferns)"
        elif "CanopyClearingMask" in tags and far_edge_m > corridor_half_m:
            risk = f"CHECK (far edge {far_edge_m:.0f}m > {corridor_half_m:.0f}m corridor)"
        rows.append((km, a.get_actor_label(), tags, lat_m, sx, sy, risk))

    lines = ["=== PART 1: MASK & CLEARING CORRIDOR AUDIT ==="]
    flagged = 0
    for km, lbl, tags, lat, sx, sy, risk in sorted(rows):
        if risk:
            flagged += 1
        suffix = f"  <-- {risk}" if risk else ""
        lines.append(
            f"  km {km:5.2f} | {lbl:<36} | {tags} | lat={lat:5.1f}m | {sx:5.0f}x{sy:5.0f}m{suffix}"
        )
    lines.append(f"  Masks scanned: {len(rows)}, flagged: {flagged}")
    return "\n".join(lines)


def _sample_landscape_grid(world, ls_proxies, step_m: float = 80.0):
    """Trace vertically against Landscape proxies ONLY to build a height & normal grid."""
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls_set = set(ls_proxies)
    ignore = [a for a in eas.get_all_level_actors() if a not in ls_set]

    min_x = min(a.get_actor_bounds(False)[0].x - a.get_actor_bounds(False)[1].x for a in ls_proxies)
    max_x = max(a.get_actor_bounds(False)[0].x + a.get_actor_bounds(False)[1].x for a in ls_proxies)
    min_y = min(a.get_actor_bounds(False)[0].y - a.get_actor_bounds(False)[1].y for a in ls_proxies)
    max_y = max(a.get_actor_bounds(False)[0].y + a.get_actor_bounds(False)[1].y for a in ls_proxies)

    step_cm = step_m * 100.0
    nx = int((max_x - min_x) / step_cm)
    ny = int((max_y - min_y) / step_cm)
    grid = {}  # (gx, gy) -> (x_cm, y_cm, z_cm, nz)
    for gx in range(nx):
        x = min_x + (gx + 0.5) * step_cm
        for gy in range(ny):
            y = min_y + (gy + 0.5) * step_cm
            hit = unreal.SystemLibrary.line_trace_single(
                world,
                unreal.Vector(x, y, 50000.0),
                unreal.Vector(x, y, -5000.0),
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                False,
                ignore,
                unreal.DrawDebugTrace.NONE,
                True,
            )
            if hit:
                vals = hit.to_tuple()
                loc = vals[4]
                normal = vals[6]
                grid[(gx, gy)] = (x, y, loc.z, normal.z)
    return grid, min_x, min_y, step_cm


def _has_terrain_los(vp, target, grid, min_x, min_y, step_cm, tree_counts=None, samples: int = 18) -> bool:
    """Fast heightfield + canopy raymarch from rider eye (vp) to target (x, y, z+250cm)."""
    vx, vy, vz = vp
    tx, ty, tz = target[0], target[1], target[2] + 250.0
    for i in range(1, samples):
        t = i / float(samples)
        rx = vx + (tx - vx) * t
        ry = vy + (ty - vy) * t
        rz = vz + (tz - vz) * t
        gx = int((rx - min_x) / step_cm)
        gy = int((ry - min_y) / step_cm)
        cell = grid.get((gx, gy))
        if cell:
            # Account for ~18 m tree canopy height on forested intermediate cells
            canopy_cm = 1800.0 if (tree_counts and tree_counts.get((gx, gy), 0) >= 2 and i >= 2) else 0.0
            if cell[2] + canopy_cm > rz + 400.0:
                return False
    return True


def _sample_spline_viewpoints(sc, spacing_m: float = 100.0):
    total_cm = sc.get_spline_length()
    vps = []
    d = 0.0
    step_cm = spacing_m * 100.0
    while d < total_cm:
        loc = sc.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
        tan = sc.get_tangent_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
        tan.normalize()
        vps.append((d / 100000.0, loc.x, loc.y, loc.z + 175.0, tan.x, tan.y))
        d += step_cm
    return vps


def _collect_tree_cells(actors, min_x, min_y, step_cm):
    """Count tree/foliage instances per grid cell across ISM + InstancedSkinnedMesh components."""
    counts = defaultdict(int)
    for a in actors:
        lbl = a.get_actor_label()
        if not (lbl.startswith("PCG_v2_") or lbl.startswith("Rem_") or lbl.startswith("Adlerberg")):
            continue
        # Static mesh instances (PCG & manual ISM/HISM)
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            name = sm.get_name().lower()
            # Filter to tall vegetation (trees/spruce/pine/birch/beech/alder/maple/fir/oak/tree)
            if not any(
                k in name
                for k in (
                    "spruce",
                    "pine",
                    "birch",
                    "beech",
                    "oak",
                    "maple",
                    "fir",
                    "alder",
                    "tree",
                    "aspen",
                    "larch",
                    "cypress",
                    "willow",
                    "picea",
                    "pinus",
                    "betula",
                    "fagus",
                    "quercus",
                    "acer",
                    "abies",
                )
            ):
                # Fallback: check mesh height >= 350 cm (3.5 m tall -> tree!)
                b = sm.get_bounds()
                if b.box_extent.z * 2.0 < 350.0:
                    continue
            n = comp.get_instance_count()
            # Fast cell-occupancy sampling (exact for <= 1200, stride for huge tiles)
            stride = max(1, n // 1500)
            for i in range(0, n, stride):
                t = comp.get_instance_transform(i, True)
                loc = t.translation
                gx = int((loc.x - min_x) / step_cm)
                gy = int((loc.y - min_y) / step_cm)
                counts[(gx, gy)] += stride
        # Nanite foliage / skinned foliage instances
        for comp in a.get_components_by_class(unreal.InstancedSkinnedMeshComponent):
            sk = comp.get_editor_property("skinned_asset")
            if not sk:
                continue
            b = sk.get_bounds()
            if b.box_extent.z * 2.0 < 350.0:
                continue
            inst_data = comp.get_editor_property("instance_data")
            c_xf = comp.get_world_transform()
            n_sk = len(inst_data)
            stride = max(1, n_sk // 1500)
            for i in range(0, n_sk, stride):
                lt = inst_data[i].get_editor_property("transform")
                tr = lt.translation
                wloc = c_xf.transform_location(
                    unreal.Vector(float(tr.x), float(tr.y), float(tr.z))
                )
                gx = int((wloc.x - min_x) / step_cm)
                gy = int((wloc.y - min_y) / step_cm)
                counts[(gx, gy)] += stride
    return counts


def audit_uncovered_and_bare_ridges(
    step_m: float = 80.0,
    max_los_m: float = 2200.0,
    min_cluster_cells: int = 3,
    check_actual_trees: bool = True,
) -> str:
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    wpbl = unreal.WorldPartitionBlueprintLibrary
    world = ues.get_editor_world()
    descs = wpbl.get_actor_descs()

    # Collect PCG volumes, manual forest patches, water surfaces, and Landscape proxies
    pcg_boxes = []
    rem_forest_boxes = []
    water_boxes = []
    ls_guids = []
    pcg_guids = []
    rem_forest_guids = []

    for d in descs:
        lbl = str(d.label)
        if lbl.startswith("PCG_v2_"):
            pcg_boxes.append((lbl, d.bounds))
            pcg_guids.append(d.guid)
        elif "LandscapeStreamingProxy" in lbl:
            ls_guids.append(d.guid)
        elif lbl.startswith("Rem_") and any(k in lbl for k in ("Forest", "Birches", "Trees")):
            rem_forest_boxes.append((lbl, d.bounds))
            rem_forest_guids.append(d.guid)
        elif lbl.startswith("Adlerberg") and ("Foliage" in lbl or "Massif" in lbl):
            rem_forest_boxes.append((lbl, d.bounds))
            rem_forest_guids.append(d.guid)
        elif "WaterSurface" in lbl or "Waldsee" in lbl and "Water" in lbl:
            water_boxes.append((lbl, d.bounds))

    # Load all LandscapeStreamingProxies so full 8x8km heightfield is queryable
    wpbl.load_actors(ls_guids)
    all_actors = eas.get_all_level_actors()
    ls_proxies = [a for a in all_actors if "LandscapeStreamingProxy" in a.get_actor_label()]
    spline_actor = next((a for a in all_actors if a.get_actor_label() == "CyclingTrailLoop"), None)
    if not spline_actor:
        return "ERROR: CyclingTrailLoop not found."
    sc = spline_actor.get_component_by_class(unreal.SplineComponent)

    # Also grab intentional clearings (meadows, viewpoints, water masks)
    clearing_boxes = []
    for a in all_actors:
        tags = [str(t) for t in a.tags]
        if any(t in ("CanopyClearingMask", "CreekWaterMask") for t in tags):
            c, e = a.get_actor_bounds(False)
            clearing_boxes.append(
                (a.get_actor_label(), unreal.Box(unreal.Vector(c.x - e.x, c.y - e.y, c.z - e.z), unreal.Vector(c.x + e.x, c.y + e.y, c.z + e.z)))
            )

    grid, min_x, min_y, step_cm = _sample_landscape_grid(world, ls_proxies, step_m=step_m)
    vps = _sample_spline_viewpoints(sc, spacing_m=100.0)

    # Optionally count actual tree instances in batches of PCG tiles (memory-safe!)
    tree_counts = defaultdict(int)
    if check_actual_trees:
        # First count manual forest actors
        wpbl.load_actors(rem_forest_guids)
        rem_actors = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Rem_")]
        for k, v in _collect_tree_cells(rem_actors, min_x, min_y, step_cm).items():
            tree_counts[k] += v

        # Batch-load PCG tiles (8 at a time) so we never exhaust editor RAM
        batch_size = 8
        for i in range(0, len(pcg_guids), batch_size):
            batch = pcg_guids[i : i + batch_size]
            wpbl.load_actors(batch)
            loaded_pcg = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("PCG_v2_")]
            for k, v in _collect_tree_cells(loaded_pcg, min_x, min_y, step_cm).items():
                tree_counts[k] += v
            wpbl.unload_actors(batch)

    # Evaluate every terrain cell
    bare_no_pcg = {}
    bare_inside_pcg = {}
    max_los_cm = max_los_m * 100.0

    for cell_key, (x, y, z, nz) in grid.items():
        # Skip lakebed / underwater
        if z < 200.0:
            continue
        if any(_point_in_box2d(x, y, wb) for _, wb in water_boxes) and z < 350.0:
            continue
        # Skip intentional clearings / meadows
        if any(_point_in_box2d(x, y, cb) for _, cb in clearing_boxes):
            continue

        # Nearest trail viewpoint
        best_dist = 1e18
        nearest_vp = None
        for vp in vps:
            d2 = (x - vp[1]) ** 2 + (y - vp[2]) ** 2
            if d2 < best_dist:
                best_dist = d2
                nearest_vp = vp
        dist_m = math.sqrt(best_dist) / 100.0
        # Skip the roadbed itself and cells beyond max LOS
        if dist_m < 28.0 or dist_m > max_los_m:
            continue

        in_pcg = any(_point_in_box2d(x, y, b) for _, b in pcg_boxes)
        in_rem = any(_point_in_box2d(x, y, b) for _, b in rem_forest_boxes)
        trees_here = tree_counts.get(cell_key, 0)

        # If we checked actual trees, any cell with >= 2 trees is forested!
        if check_actual_trees:
            if trees_here >= 2:
                continue
        else:
            if in_pcg or in_rem:
                continue

        # Check line-of-sight from any spline viewpoint within max_los_m
        visible_from = []
        for vp in vps:
            dx = x - vp[1]
            dy = y - vp[2]
            d_cm = math.hypot(dx, dy)
            if d_cm < 2500.0 or d_cm > max_los_cm:
                continue
            # Prefer viewpoints looking roughly toward this hill (not behind rider >135 deg)
            dot = (dx * vp[4] + dy * vp[5]) / max(d_cm, 1.0)
            if dot < -0.25:
                continue
            if _has_terrain_los((vp[1], vp[2], vp[3]), (x, y, z), grid, min_x, min_y, step_cm, tree_counts if check_actual_trees else None):
                visible_from.append((vp[0], d_cm / 100.0, (z - vp[3]) / 100.0))

        if not visible_from:
            continue

        info = (x, y, z, math.degrees(math.acos(max(-1.0, min(1.0, nz)))), dist_m, visible_from)
        if not in_pcg and not in_rem:
            bare_no_pcg[cell_key] = info
        else:
            bare_inside_pcg[cell_key] = info

    lines = [
        f"=== PART 2 & 3: WORLD-WIDE BARE HILL / RIDGE SIGHTLINE AUDIT (grid={step_m:.0f}m, max_los={max_los_m:.0f}m, actual_trees={check_actual_trees}) ===",
        f"  Terrain cells sampled: {len(grid)} | Tree-populated cells: {sum(1 for v in tree_counts.values() if v >= 2)}",
        f"  Visible bare cells OUTSIDE PCG: {len(bare_no_pcg)} | Visible bare cells INSIDE PCG (0-1 trees): {len(bare_inside_pcg)}",
    ]

    def _summarize_clusters(title, cell_map):
        lines.append(f"\n--- {title} ---")
        clusters = _cluster_cells(list(cell_map.keys()))
        shown = 0
        for idx, comp in enumerate(clusters):
            if len(comp) < min_cluster_cells:
                continue
            shown += 1
            xs = [cell_map[c][0] for c in comp]
            ys = [cell_map[c][1] for c in comp]
            zs = [cell_map[c][2] for c in comp]
            slopes = [cell_map[c][3] for c in comp]
            kms = sorted({round(v[0], 1) for c in comp for v in cell_map[c][5]})
            min_view_d = min(v[1] for c in comp for v in cell_map[c][5])
            area_ha = len(comp) * (step_m * step_m) / 10000.0
            cx, cy = sum(xs) / len(xs) / 100.0, sum(ys) / len(ys) / 100.0
            z_lo, z_hi = min(zs) / 100.0, max(zs) / 100.0
            s_avg = sum(slopes) / len(slopes)
            lines.append(
                f"  #{shown:2d} | cells={len(comp):3d} ({area_ha:5.1f} ha) | center=({cx:6.0f},{cy:6.0f})m "
                f"| Z=[{z_lo:4.0f},{z_hi:4.0f}]m | slope={s_avg:4.1f}deg | min_dist={min_view_d:4.0f}m "
                f"| seen_km=[{kms[0]:.1f}..{kms[-1]:.1f}] ({len(kms)} vps)"
            )
        if shown == 0:
            lines.append(f"  (none with >= {min_cluster_cells} cells)")

    _summarize_clusters("BARE AREAS WITH NO PCG TILE", bare_no_pcg)
    _summarize_clusters("BARE AREAS INSIDE PCG TILE (0-1 trees/cell)", bare_inside_pcg)
    return "\n".join(lines)


def run_full_audit(check_actual_trees: bool = True) -> str:
    p1 = audit_masks()
    p2 = audit_uncovered_and_bare_ridges(check_actual_trees=check_actual_trees)
    report = p1 + "\n\n" + p2
    unreal.log(report)
    return report


if __name__ == "__main__":
    run_full_audit()
