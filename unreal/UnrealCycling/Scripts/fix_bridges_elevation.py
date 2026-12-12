import os
import json
import math
import unreal

MANIFEST_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"unreal\UnrealCycling\Scripts\alpine_40km_manifest.json"))
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"

def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)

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
            "Landscape", "CyclingTrail", "TimberBridge_", "CreekWater_", "SignV2_"
        ))
    ]
    lib.load_actors(to_load)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    by_lbl = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    spline_actor = by_lbl["CyclingTrailLoop"]
    spline = spline_actor.get_component_by_class(unreal.SplineComponent)

    # 1. Fix ALL 3 Creek Bridges to span cleanly at manifest road Z (ABOVE the carved creek bed!)
    #    with BlockAll collision on the deck so the rider glides across the timber planks!
    for idx, br in enumerate(manifest["bridges"], start=1):
        bx, by, bz = br["x_cm"], br["y_cm"], br["z_cm"]
        tx, ty = br["tx"], br["ty"]
        tlen = max(1e-6, math.hypot(tx, ty))
        tx, ty = tx / tlen, ty / tlen
        nx, ny = -ty, tx
        yaw = math.degrees(math.atan2(ty, tx))

        # Deck at road level (bz - 10cm), 26m long so both ends embed smoothly into the road approaches, BlockAll collision!
        deck = by_lbl.get(f"TimberBridge_{idx}_Deck")
        if deck:
            deck.set_actor_location(unreal.Vector(bx, by, bz - 10.0), False, False)
            deck.set_actor_rotation(rot_yaw(yaw), False)
            deck.set_actor_scale3d(unreal.Vector(26.0, 5.6, 0.30))
            deck.static_mesh_component.set_collision_profile_name("BlockAll")
            deck.modify()

        # Left & right guardrails + tall vertical support posts extending down into the creek bed!
        for side_lbl, sign in (("L", 1.0), ("R", -1.0)):
            rail = by_lbl.get(f"TimberBridge_{idx}_Rail_{side_lbl}")
            if rail:
                rail.set_actor_location(unreal.Vector(bx + nx * 265.0 * sign, by + ny * 265.0 * sign, bz + 85.0), False, False)
                rail.set_actor_rotation(rot_yaw(yaw), False)
                rail.set_actor_scale3d(unreal.Vector(26.0, 0.16, 0.16))
                rail.modify()
            for p_i, along in enumerate((-1150.0, -380.0, 380.0, 1150.0)):
                post = by_lbl.get(f"TimberBridge_{idx}_Post_{side_lbl}_{p_i}")
                if post:
                    px = bx + tx * along + nx * 265.0 * sign
                    py = by + ty * along + ny * 265.0 * sign
                    post.set_actor_location(unreal.Vector(px, py, bz - 150.0), False, False)
                    post.set_actor_rotation(rot_yaw(yaw), False)
                    post.set_actor_scale3d(unreal.Vector(0.24, 0.24, 4.8))
                    post.modify()

        # Creek water plane flowing cleanly 2.4m BELOW bridge deck (+1.2m above carved creek bed)
        cw = by_lbl.get(f"CreekWater_{idx}_{br['name'].replace(' ', '_')}")
        if cw:
            cw.set_actor_location(unreal.Vector(bx, by, bz - 240.0), False, False)
            cw.set_actor_rotation(rot_yaw(yaw + 90.0), False)
            cw.modify()

        # Ensure any CyclingTrailLoop spline points within 30m of this bridge stay smoothly at road level (bz),
        # NOT dipping down into the carved creek bed!
        for i in range(spline.get_number_of_spline_points()):
            p = spline.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
            if math.hypot(p.x - bx, p.y - by) < 3500.0 and p.z < bz - 20.0:
                spline.set_location_at_spline_point(i, unreal.Vector(p.x, p.y, bz), unreal.SplineCoordinateSpace.WORLD, False)

        unreal.log(f"[FixBridges] Elevated Bridge {idx} ({br['name']}) cleanly to road Z={bz:.1f} cm (deck BlockAll, creek at {bz-240:.1f} cm)")

    spline.update_spline()
    spline_actor.modify()

    # Re-ground Bridge 1 & Bridge 2 signs to exact road Z so they don't sit down in the creek!
    for sign_idx, lm_idx in ((2, 1), (6, 5), (7, 6)):
        lm = manifest["landmarks"][lm_idx]
        lx, ly, lz = lm["x"], lm["y"], lm["z"]
        yaw = math.degrees(math.atan2(lm["ty"], lm["tx"]))
        nx, ny = -lm["ty"], lm["tx"]
        sx, sy = lx + nx * 360.0, ly + ny * 360.0
        for suffix, dz, off_t in (("_Post", 95.0, 0.0), ("_Board", 175.0, 0.0), ("_Text", 175.0, -8.0)):
            a = by_lbl.get(f"SignV2_{sign_idx:02d}{suffix}")
            if a:
                a.set_actor_location(unreal.Vector(sx + lm["tx"] * off_t, sy + lm["ty"] * off_t, lz + dz), False, False)
                a.modify()

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[FixBridges] ALL 3 BRIDGES + SPLINE + SIGNS SAVED!")

if __name__ == "__main__":
    main()
