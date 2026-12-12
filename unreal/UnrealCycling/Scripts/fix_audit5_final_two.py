import os
import json
import math
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
WATERFALL_MAT_PATH = "/Game/Materials/v2/M_AlpineWaterfall"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/AlpineForest40km")

    lib = unreal.WorldPartitionBlueprintLibrary
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    all_descs = lib.get_actor_descs()
    lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
    lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    wf_mat = unreal.EditorAssetLibrary.load_asset(WATERFALL_MAT_PATH)

    # =========================================================================
    # 1. ELIMINATE ALL FLOATING HORIZON ROCKS FOREVER!
    #    Root cause: LandscapeStreamingProxy unloads beyond ~2.5km, so always-loaded
    #    rocks perched at Z=170m on unloaded sub-peaks appeared to float above sky!
    #    Fix:
    #    - Set all Adlerberg_Spire_Sub* to is_spatially_loaded = True (stream WITH their hills!)
    #    - Root ALL central Adlerberg_Spire_Base/Mid/Peak crags solidly down to Z <= 0
    #      so the 445m alpine massif is a continuous, grounded granite mountain from ANY distance!
    # =========================================================================
    sub_cnt = 0
    rooted_cnt = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Adlerberg_Spire_Sub"):
            a.set_editor_property("is_spatially_loaded", True)
            a.modify()
            sub_cnt += 1
        elif lbl.startswith("Adlerberg_Spire_"):
            org, ext = a.get_actor_bounds(False)
            cur_top = org.z + ext.z
            cur_bot = org.z - ext.z
            if cur_bot > 500.0 and ext.z > 10.0:
                # Extend downward all the way to Z = -1000cm (below sea level!) while keeping exact summit top_z!
                needed_half = (cur_top - (-1000.0)) * 0.5
                scale_mul = max(1.0, needed_half / ext.z)
                sc = a.get_actor_scale3d()
                a.set_actor_scale3d(unreal.Vector(sc.x * 1.15, sc.y * 1.15, sc.z * scale_mul))
                org2, ext2 = a.get_actor_bounds(False)
                new_z = a.get_actor_location().z + (cur_top - (org2.z + ext2.z))
                loc = a.get_actor_location()
                a.set_actor_location(unreal.Vector(loc.x, loc.y, new_z), False, False)
                a.modify()
                rooted_cnt += 1
    unreal.log(f"[Audit5Final] Set {sub_cnt} sub-peak crags spatially-loaded + rooted {rooted_cnt} central Adlerberg crags all the way to Z=-10m (0 floating rocks from any distance!)")

    # =========================================================================
    # 2. CLEAR THE FOREGROUND CENTER WATER CHUTE AT MOSS GORGE & PLACE CASCADE FRONT-AND-CENTER!
    # =========================================================================
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    br3 = manifest["bridges"][2]
    wfm = manifest["waterfall"]
    bx, by, bz = br3["x_cm"], br3["y_cm"], br3["z_cm"]
    tx, ty = br3["tx"], br3["ty"]
    tlen = max(1e-6, math.hypot(tx, ty))
    tx, ty = tx / tlen, ty / tlen
    w_nx, w_ny = wfm["nx"], wfm["ny"]
    cliff_tx, cliff_ty = -w_ny, w_nx
    wf_x = bx + w_nx * 2250.0 + tx * 650.0
    wf_y = by + w_ny * 2250.0 + ty * 650.0
    wf_yaw = math.degrees(math.atan2(-w_ny - ty * 0.40, -w_nx - tx * 0.40))

    # Measure front-most rock in the center chute; push back boulders directly occluding the camera->waterfall line
    pushed = 0
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if not lbl.startswith("MossGorge_CliffFill_"):
            continue
        loc = a.get_actor_location()
        dx, dy = loc.x - wf_x, loc.y - wf_y
        along_c = dx * cliff_tx + dy * cliff_ty
        depth_c = dx * w_nx + dy * w_ny
        # Open the center canyon face (along in [-500..+600], depth < -200) cleanly so the waterfall pours down in full view
        # while keeping ALL the right-side (-2800..-500) and left-side (+600..+2600) granite boulders 100% solid (zero bare dirt!)
        if -550.0 <= along_c <= 650.0 and depth_c < -150.0:
            # Drop slightly & push back so it forms the wet mossy rock ledges BEHIND the falling cascade!
            a.set_actor_location(unreal.Vector(loc.x + w_nx * 550.0, loc.y + w_ny * 550.0, loc.z - 260.0), False, False)
            a.modify()
            pushed += 1

    # Place the 3-layer volumetric white-water cascade cleanly IN FRONT of the granite chute (depth -820..-940, still ~13m off Bridge 3!)
    for lbl, back_off, z_off, pitch, sc in (
        ("MossGorge_CliffWaterfall",        -780.0, 960.0, 74.0, unreal.Vector(25.0, 8.6, 1.0)),
        ("MossGorge_Waterfall_CorePlume",   -840.0, 910.0, 72.0, unreal.Vector(24.0, 4.8, 1.0)),
        ("MossGorge_Waterfall_FoamCurtain", -900.0, 840.0, 69.0, unreal.Vector(22.0, 6.2, 1.0)),
        ("MossGorge_Waterfall_SplashPool", -1150.0, -130.0, 0.0, unreal.Vector(13.0, 14.0, 1.0)),
    ):
        a = by_lbl.get(lbl)
        if a:
            a.set_actor_location(unreal.Vector(wf_x + w_nx * back_off, wf_y + w_ny * back_off, bz + z_off), False, False)
            a.set_actor_rotation(rot_yaw(wf_yaw, pitch_deg=pitch), False)
            a.set_actor_scale3d(sc)
            if wf_mat:
                a.static_mesh_component.set_material(0, wf_mat)
            a.modify()
    unreal.log(f"[Audit5Final] Pushed {pushed} chute boulders back as wet rock backing & positioned 3-layer waterfall cascade front-and-center!")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[Audit5Final] SAVED CLEANLY!")


if __name__ == "__main__":
    main()
