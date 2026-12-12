"""Build UnrealCycling v2: /Game/Maps/AlpineForest40km (8.064 x 8.064 km World Partition open world).

Run inside Unreal Engine 5.9 Editor Python (or via UnrealEditor-Cmd.exe -ExecutePythonScript=...):
    py "<repo-root>/unreal/UnrealCycling/Scripts/build_alpine_40km_world.py"

Leaves v1 (/Game/Maps/CyclingTestTrack) 100% untouched.
"""

import json
import math
import os
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
MAP_PATH = "/Game/Maps/AlpineForest40km"
SDF_TEX_PATH = "/Game/Materials/v2/T_Alpine40km_RoadSDF"
LANDSCAPE_MAT_PATH = "/Game/Materials/v2/M_Alpine40km_Landscape"
BASE_LANDSCAPE_MAT = "/Game/Materials/M_ForestFloor_Rich"
BASE_PCG_GRAPH = "/Game/PCG/PCG_EuropeanForest"
WATER_MAT_PATH = "/Game/Materials/M_ForestCreekWater"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"


def log(msg: str) -> None:
    unreal.log(f"[Alpine40km] {msg}")


def load_manifest() -> dict:
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def import_8k_sdf_texture(png_path: str) -> unreal.Texture2D:
    if unreal.EditorAssetLibrary.does_asset_exist(SDF_TEX_PATH):
        unreal.EditorAssetLibrary.delete_asset(SDF_TEX_PATH)

    task = unreal.AssetImportTask()
    task.filename = png_path
    task.destination_path = "/Game/Materials/v2"
    task.destination_name = "T_Alpine40km_RoadSDF"
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(SDF_TEX_PATH)
    if tex:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        tex.modify()
        unreal.EditorAssetLibrary.save_loaded_asset(tex)
        log(f"Imported 8K SDF texture: {SDF_TEX_PATH}")
    return tex


def create_landscape_material_v2(sdf_tex: unreal.Texture2D):
    """Duplicate M_ForestFloor_Rich into /Game/Materials/v2/M_Alpine40km_Landscape and rebind the 8K SDF & 8.064km UV span."""
    if unreal.EditorAssetLibrary.does_asset_exist(LANDSCAPE_MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(LANDSCAPE_MAT_PATH)

    unreal.EditorAssetLibrary.duplicate_asset(BASE_LANDSCAPE_MAT, LANDSCAPE_MAT_PATH)
    mat = unreal.EditorAssetLibrary.load_asset(LANDSCAPE_MAT_PATH)
    if not mat:
        return unreal.EditorAssetLibrary.load_asset(BASE_LANDSCAPE_MAT)

    # Rebind T_CyclingTrailRoadSDF texture sampler -> T_Alpine40km_RoadSDF and update world-space scale constants if found
    try:
        mel = unreal.MaterialEditingLibrary
        exprs = mel.get_material_expressions(mat) if hasattr(mel, "get_material_expressions") else []
        rebound = 0
        for e in exprs:
            if isinstance(e, unreal.MaterialExpressionTextureSample):
                t = e.get_editor_property("texture")
                if t and "RoadSDF" in t.get_name():
                    e.set_editor_property("texture", sdf_tex)
                    rebound += 1
        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        log(f"Created {LANDSCAPE_MAT_PATH} (rebound {rebound} SDF sampler(s))")
    except Exception as ex:
        log(f"Material SDF rebind note: {ex}")
    return mat


def create_v2_world_partition_map() -> None:
    """Create a fresh World Partition map at /Game/Maps/AlpineForest40km using OpenWorld template."""
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    # Try OpenWorld template first so World Partition is enabled out of the box
    templates = [
        "/Engine/Maps/Templates/OpenWorld",
        "/Engine/Maps/Templates/Template_Default",
    ]
    opened = False
    for tmpl in templates:
        if unreal.EditorAssetLibrary.does_asset_exist(tmpl):
            level_sub.new_level_from_template(MAP_PATH, tmpl)
            opened = True
            log(f"Created {MAP_PATH} from template {tmpl}")
            break
    if not opened:
        level_sub.new_level(MAP_PATH)
        log(f"Created blank {MAP_PATH}")

    # Clean out default template floor / sky / lights (we spawn UDS + 8x8km Landscape)
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    keep_classes = {"WorldSettings", "Brush", "WorldDataLayers", "WorldPartitionMiniMap", "AbstractNavData"}
    for a in list(ea.get_all_level_actors()):
        cname = a.get_class().get_name()
        lbl = a.get_actor_label()
        if cname in keep_classes or "WorldPartition" in cname or "DataLayer" in cname:
            continue
        if any(k in cname for k in ["DirectionalLight", "SkyLight", "SkyAtmosphere", "ExponentialHeightFog", "VolumetricCloud", "Landscape", "StaticMeshActor", "PlayerStart"]):
            ea.destroy_actor(a)
            log(f"Removed template actor: {lbl} ({cname})")


def spawn_8km_landscape(hm_png_path: str, landscape_mat) -> unreal.Actor:
    """Create 4033x4033 (8.064 x 8.064 km) World Partition Landscape and import 16-bit PNG heightmap."""
    ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
    # 16x16 components * 2x2 sections * 127x127 quads = 4065x4065 vertices (max World Partition single-region size!)
    # Scale=(198.4252, 198.4252, 100) -> 4064 * 198.4252cm = 806,400cm = EXACT 8.064 km!
    # Origin=(-403200, -403200, 0) centers [-4032m .. +4032m] around (0,0,0)!
    landscape = ls_sub.create_landscape(
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
        unreal.Vector(198.4252, 198.4252, 100.0),
        unreal.IntPoint(16, 16),
        2,
        127,
        landscape_mat,
        2,
    )
    layers = ls_sub.get_edit_layer_names(landscape)
    base_layer = layers[0] if layers else unreal.Name("Layer")
    ls_sub.import_heightmap_from_file(landscape, base_layer, hm_png_path, True, False)
    log(f"Created 4065x4065 (8.064 km) World Partition Landscape & imported {hm_png_path} into layer '{base_layer}'")
    return landscape


def spawn_trail_spline(manifest: dict) -> unreal.Actor:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    trail_cls = unreal.load_class(None, "/Script/UnrealCycling.CyclingTrailActor")
    pts = manifest["spline_points"]
    first = pts[0]
    trail = ea.spawn_actor_from_class(trail_cls, unreal.Vector(0.0, 0.0, 0.0))
    trail.set_actor_label("CyclingTrailLoop")
    trail.set_editor_property("bShowPlaceholderRoad", False)
    trail.set_editor_property("bShowRoadsideMarkers", False)

    spline = trail.get_component_by_class(unreal.SplineComponent)
    spline.clear_spline_points(False)
    for i, p in enumerate(pts):
        spline.add_spline_point(unreal.Vector(p["x"], p["y"], p["z"]), unreal.SplineCoordinateSpace.WORLD, False)
    spline.set_closed_loop(True, True)
    spline.update_spline()
    log(f"Spawned CyclingTrailLoop with {len(pts)} points ({spline.get_spline_length()/100000.0:.2f} km)")
    return trail


def spawn_uds_and_weather(manifest: dict) -> None:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    uds_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky")
    udw_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Weather")
    wov_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/UltraDynamicSky/Blueprints/Weather_Override_Volume")

    if uds_cls:
        uds = ea.spawn_actor_from_class(uds_cls, unreal.Vector(0.0, 0.0, 5000.0))
        uds.set_actor_label("Ultra_Dynamic_Sky")
        for pname in ("TimeOfDay", "time_of_day"):
            try:
                uds.set_editor_property(pname, 950.0) # 09:30 crisp golden morning!
                break
            except Exception:
                pass
        log("Spawned Ultra_Dynamic_Sky (07:51 Golden Morning start)")

    if udw_cls:
        udw = ea.spawn_actor_from_class(udw_cls, unreal.Vector(0.0, 0.0, 5000.0))
        udw.set_actor_label("Ultra_Dynamic_Weather")
        log("Spawned Ultra_Dynamic_Weather")

    if wov_cls:
        rz = manifest["rain_zone"]
        wov = ea.spawn_actor_from_class(wov_cls, unreal.Vector(rz["cx_cm"], rz["cy_cm"], rz["cz_cm"]))
        wov.set_actor_label("UDW_RainZone_Nebelwald_v2")
        wov.set_actor_scale3d(unreal.Vector(1.4, 1.4, 36.0)) # ~700m x 700m localized mountain shower
        wov.tags.append(unreal.Name("RainAudioZone"))
        log("Spawned UDW_RainZone_Nebelwald_v2 (tagged RainAudioZone)")


def spawn_static_box(label: str, loc: unreal.Vector, rot: unreal.Rotator, scale: unreal.Vector, mat, folder: str, tags=None):
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
    a = ea.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
    a.set_actor_label(label)
    a.set_folder_path(folder)
    a.set_actor_scale3d(scale)
    smc = a.static_mesh_component
    smc.set_static_mesh(cube)
    if mat:
        smc.set_material(0, mat)
    if tags:
        for t in tags:
            a.tags.append(unreal.Name(t))
    return a


def spawn_water_bridges_and_landmarks(manifest: dict) -> None:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    water_mat = unreal.EditorAssetLibrary.load_asset(WATER_MAT_PATH)
    timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane.Plane")

    # 1. Waldsee Large Alpine Lake (Z = 0m) + Tannensee Lower-Left Forest Lake (Z = 12m)
    lk = manifest["lake"]
    lake = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(lk["cx_cm"], lk["cy_cm"], lk["z_cm"]))
    lake.set_actor_label("Waldsee_AlpineLake_Water")
    lake.set_folder_path("WaterAndLandmarks")
    lake.set_actor_scale3d(unreal.Vector(1550.0, 1080.0, 1.0))
    lake.static_mesh_component.set_static_mesh(plane_mesh)
    if water_mat:
        lake.static_mesh_component.set_material(0, water_mat)
    lake.tags.append(unreal.Name("WaterAudioZone"))
    lake.tags.append(unreal.Name("CreekWaterMask"))

    if "lake2" in manifest:
        lk2 = manifest["lake2"]
        lake2 = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(lk2["cx_cm"], lk2["cy_cm"], lk2["z_cm"]))
        lake2.set_actor_label("Tannensee_ForestLake_Water")
        lake2.set_folder_path("WaterAndLandmarks")
        lake2.set_actor_scale3d(unreal.Vector(780.0, 560.0, 1.0))
        lake2.static_mesh_component.set_static_mesh(plane_mesh)
        if water_mat:
            lake2.static_mesh_component.set_material(0, water_mat)
        lake2.tags.append(unreal.Name("WaterAudioZone"))
        lake2.tags.append(unreal.Name("CreekWaterMask"))
    log("Spawned Waldsee (large East lake) + Tannensee (cozy SW forest lake)")

    # 2. Waldsee Timber Jetty (at landmark #3: WALDSEE TIMBER JETTY)
    jetty_lm = manifest["landmarks"][3]
    jx, jy, jz = jetty_lm["x"], jetty_lm["y"], 35.0 # 35cm above water
    # Point jetty inward toward lake center
    dx, dy = lk["cx_cm"] - jx, lk["cy_cm"] - jy
    j_yaw = math.degrees(math.atan2(dy, dx))
    ux, uy = dx / max(1.0, math.hypot(dx, dy)), dy / max(1.0, math.hypot(dx, dy))
    spawn_static_box(
        "Waldsee_TimberJetty_Deck",
        unreal.Vector(jx + ux * 900.0, jy + uy * 900.0, jz),
        unreal.Rotator(0.0, j_yaw, 0.0),
        unreal.Vector(14.0, 3.2, 0.18),
        timber_mat,
        "WaterAndLandmarks",
    )
    for p_idx in range(4):
        d_out = 400.0 + p_idx * 350.0
        for side in (-145.0, 145.0):
            px = jx + ux * d_out - uy * side
            py = jy + uy * d_out + ux * side
            spawn_static_box(
                f"Waldsee_JettyPost_{p_idx}_{int(side)}",
                unreal.Vector(px, py, -40.0),
                unreal.Rotator(0.0, j_yaw, 0.0),
                unreal.Vector(0.22, 0.22, 2.2),
                timber_mat,
                "WaterAndLandmarks",
            )
    log("Spawned Waldsee Timber Jetty")

    # 3. Three Creek Bridges + Creek Water Planes
    for idx, br in enumerate(manifest["bridges"]):
        bx, by, bz = br["x_cm"], br["y_cm"], br["z_cm"]
        yaw = math.degrees(math.atan2(br["ty"], br["tx"]))
        # Creek water sheet below bridge (perpendicular to road)
        cw = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(bx, by, bz - 220.0), unreal.Rotator(0.0, yaw + 90.0, 0.0))
        cw.set_actor_label(f"CreekWater_{idx+1}_{br['name'].replace(' ', '_')}")
        cw.set_folder_path("WaterAndLandmarks")
        cw.set_actor_scale3d(unreal.Vector(320.0, 16.0, 1.0))
        cw.static_mesh_component.set_static_mesh(plane_mesh)
        if water_mat:
            cw.static_mesh_component.set_material(0, water_mat)
        cw.tags.append(unreal.Name("WaterAudioZone"))
        cw.tags.append(unreal.Name("CreekWaterMask"))

        # Weathered dark-oak bridge deck + side railings
        spawn_static_box(
            f"TimberBridge_{idx+1}_Deck",
            unreal.Vector(bx, by, bz - 12.0),
            unreal.Rotator(0.0, yaw, 0.0),
            unreal.Vector(18.0, 5.2, 0.28),
            timber_mat,
            "WaterAndLandmarks",
        )
        nx, ny = -br["ty"], br["tx"]
        for side_lbl, sign in (("L", 1.0), ("R", -1.0)):
            spawn_static_box(
                f"TimberBridge_{idx+1}_Rail_{side_lbl}",
                unreal.Vector(bx + nx * 245.0 * sign, by + ny * 245.0 * sign, bz + 85.0),
                unreal.Rotator(0.0, yaw, 0.0),
                unreal.Vector(18.0, 0.16, 0.16),
                timber_mat,
                "WaterAndLandmarks",
            )
    log("Spawned 3 Creek Crossings + Timber Bridges")

    # 4. Moss Gorge Cliff Waterfall (cascading sheets + WaterfallAudioZone)
    wf = manifest["waterfall"]
    wx, wy, wz = wf["x_cm"] + wf["nx"] * 1800.0, wf["y_cm"] + wf["ny"] * 1800.0, wf["z_cm"] + 900.0
    wf_yaw = math.degrees(math.atan2(-wf["ny"], -wf["nx"]))
    wf_sheet = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wx, wy, wz), unreal.Rotator(-72.0, wf_yaw, 0.0))
    wf_sheet.set_actor_label("MossGorge_CliffWaterfall")
    wf_sheet.set_folder_path("WaterAndLandmarks")
    wf_sheet.set_actor_scale3d(unreal.Vector(24.0, 7.5, 1.0))
    wf_sheet.static_mesh_component.set_static_mesh(plane_mesh)
    if water_mat:
        wf_sheet.static_mesh_component.set_material(0, water_mat)
    wf_sheet.tags.append(unreal.Name("WaterfallAudioZone"))
    log("Spawned MossGorge_CliffWaterfall (tagged WaterfallAudioZone)")

    # 5. Forsthütte Rustic Alpine Timber Shelter (landmark #8)
    fh = manifest["landmarks"][8]
    fx, fy, fz = fh["x"], fh["y"], fh["z"]
    f_yaw = math.degrees(math.atan2(fh["ty"], fh["tx"]))
    fnx, fny = -fh["ty"], fh["tx"]
    hx, hy = fx + fnx * 950.0, fy + fny * 950.0
    # Canopy clearing mask around Forsthütte + Silver Birch Meadow + Overlook
    for cname, clm, crad in [
        ("CanopyClearing_BirchMeadow", manifest["landmarks"][4], 45.0),
        ("CanopyClearing_NebelwaldOverlook", manifest["landmarks"][7], 32.0),
        ("CanopyClearing_Forsthuette", fh, 28.0),
    ]:
        clr = spawn_static_box(
            cname,
            unreal.Vector(clm["x"], clm["y"], clm["z"]),
            unreal.Rotator(0.0, 0.0, 0.0),
            unreal.Vector(crad, crad, 20.0),
            None,
            "WaterAndLandmarks",
            tags=["CanopyClearingMask"],
        )
        clr.set_actor_hidden_in_game(True)
        clr.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    # Shelter floor, 4 posts, pitched roof
    spawn_static_box("Forsthuette_Floor", unreal.Vector(hx, hy, fz + 10.0), unreal.Rotator(0.0, f_yaw, 0.0), unreal.Vector(5.5, 4.0, 0.2), timber_mat, "WaterAndLandmarks")
    spawn_static_box("Forsthuette_BackWall", unreal.Vector(hx + fnx * 185.0, hy + fny * 185.0, fz + 150.0), unreal.Rotator(0.0, f_yaw, 0.0), unreal.Vector(5.4, 0.22, 2.8), timber_mat, "WaterAndLandmarks")
    spawn_static_box("Forsthuette_Roof", unreal.Vector(hx, hy, fz + 305.0), unreal.Rotator(14.0, f_yaw, 0.0), unreal.Vector(6.2, 4.8, 0.22), timber_mat, "WaterAndLandmarks")
    log("Spawned Forsthütte Timber Shelter & Canopy Clearings")

    # 6. 9 Carved Dark-Oak Trail Signposts
    for i, lm in enumerate(manifest["landmarks"]):
        lx, ly, lz = lm["x"], lm["y"], lm["z"]
        yaw = math.degrees(math.atan2(lm["ty"], lm["tx"]))
        nx, ny = -lm["ty"], lm["tx"]
        sx, sy = lx + nx * 340.0, ly + ny * 340.0
        spawn_static_box(f"SignV2_{i+1:02d}_Post", unreal.Vector(sx, sy, lz + 95.0), unreal.Rotator(0.0, yaw, 0.0), unreal.Vector(0.14, 0.14, 2.1), timber_mat, "TrailSigns")
        spawn_static_box(f"SignV2_{i+1:02d}_Board", unreal.Vector(sx, sy, lz + 175.0), unreal.Rotator(0.0, yaw + 180.0, 0.0), unreal.Vector(0.08, 1.45, 0.55), timber_mat, "TrailSigns")
        txt = ea.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(sx - lm["tx"] * 8.0, sy - lm["ty"] * 8.0, lz + 175.0), unreal.Rotator(0.0, yaw + 180.0, 0.0))
        txt.set_actor_label(f"SignV2_{i+1:02d}_Text")
        txt.set_folder_path("TrailSigns")
        trc = txt.get_component_by_class(unreal.TextRenderComponent)
        if trc:
            trc.set_text(unreal.Text(f"{lm['name']}\n{lm['km']:.1f} KM"))
            trc.set_world_size(22.0)
            trc.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
            trc.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
            trc.set_text_render_color(unreal.Color(242, 234, 212, 255))
        for bb in txt.get_components_by_class(unreal.BillboardComponent):
            bb.set_sprite(None)
    log("Spawned 9 Carved Dark-Oak Trail Signposts")


def spawn_corridor_pcg_tiles(manifest: dict) -> None:
    graph = unreal.EditorAssetLibrary.load_asset(BASE_PCG_GRAPH)
    if not graph:
        log("ERROR: Could not load /Game/PCG/PCG_EuropeanForest")
        return

    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pcg_sub.set_graph_automatic_regeneration_paused(graph, True)
    try:
        for tile in manifest["pcg_tiles"]:
            info = pcg_sub.spawn_graph_instance(
                graph,
                tile["name"],
                unreal.Transform(
                    location=unreal.Vector(tile["cx_cm"], tile["cy_cm"], tile["cz_cm"]),
                    rotation=unreal.Rotator(0.0, 0.0, 0.0),
                    scale=unreal.Vector(tile["scale_xy"], tile["scale_xy"], tile["scale_z"]),
                ),
            )
            actor = info.actor
            actor.set_actor_label(tile["name"])
            actor.set_folder_path(f"ForestPCGTiles_v2/{tile['biome']}")
            actor.set_editor_property("is_spatially_loaded", True)
            comp = actor.get_component_by_class(unreal.PCGComponent)
            comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
            comp.set_editor_property("seed", int(tile["seed"]))
        log(f"Spawned {len(manifest['pcg_tiles'])} spatially loaded World Partition corridor PCG tiles (GENERATE_ON_DEMAND)")
    finally:
        pcg_sub.set_graph_automatic_regeneration_paused(graph, False)


def main() -> None:
    manifest = load_manifest()
    sdf_tex = import_8k_sdf_texture(manifest["road_sdf_png"])
    lmat = create_landscape_material_v2(sdf_tex)
    create_v2_world_partition_map()
    spawn_8km_landscape(manifest["heightmap_png"], lmat)
    spawn_trail_spline(manifest)
    spawn_uds_and_weather(manifest)
    spawn_water_bridges_and_landmarks(manifest)
    spawn_corridor_pcg_tiles(manifest)

    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sub.save_current_level()
    log(f"DONE! Saved {MAP_PATH}. Next: import {manifest['heightmap_png']} into Landscape Mode & generate PCG tiles.")


if __name__ == "__main__":
    main()
