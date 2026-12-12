import os
import math
import random
import unreal

HM_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", r"renders\alpine40km_build\alpine40km_heightmap_4033.png"))
BOULDER_PATH = "/Game/Fab/Megascans/3D/Mossy_Forest_Boulder_wfstcdnaw/Raw/wfstcdnaw_tier_0/StaticMeshes/wfstcdnaw_tier_0"
CLUSTER_PATH = "/Game/Fab/Megascans/3D/Nordic_Forest_Cluster_Rock_Small_xjijdiz/Raw/xjijdiz_tier_0/StaticMeshes/xjijdiz_tier_0"
TIMBER_MAT_PATH = "/Game/Materials/M_WeatheredTimber"


def rot_yaw(yaw_deg: float, pitch_deg: float = 0.0, roll_deg: float = 0.0) -> unreal.Rotator:
    return unreal.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg)


class GraniteMassifBuilder:
    def __init__(self):
        self.lib = unreal.WorldPartitionBlueprintLibrary
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.ls_sub = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)

        all_descs = self.lib.get_actor_descs()
        self.lib.unload_actors([d.guid for d in all_descs if str(d.label).startswith("PCG_v2_")])
        self.lib.load_actors([d.guid for d in all_descs if not str(d.label).startswith("PCG_v2_")])

        self.phase = "import"
        self.wait_ticks = 4
        self.done = False
        self.handle = None

    def build_granite_summit_and_pier_details(self):
        # 1. Remove old Adlerberg boulders/spires and build a monumental 8K Nanite granite massif rising from 220m to 415m!
        for a in list(self.eas.get_all_level_actors()):
            lbl = a.get_actor_label()
            if lbl.startswith("Adlerberg_Boulder_") or lbl.startswith("Adlerberg_Spire_") or lbl.startswith("Waldsee_PierDetail_"):
                self.eas.destroy_actor(a)

        boulder = unreal.EditorAssetLibrary.load_asset(BOULDER_PATH)
        cluster = unreal.EditorAssetLibrary.load_asset(CLUSTER_PATH)
        cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube")
        timber_mat = unreal.EditorAssetLibrary.load_asset(TIMBER_MAT_PATH)

        # Center of main Adlerberg peak: (-25000, 20000), Landscape base reaches ~238m (23800 cm)
        px, py = -25000.0, 20000.0
        base_z = 23200.0
        rng = random.Random(4100)

        def spawn_spire(lbl, mesh, loc, rot, sc):
            a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
            a.set_actor_label(lbl)
            a.set_folder_path("WaterAndLandmarks/AdlerbergMassif")
            a.static_mesh_component.set_static_mesh(mesh)
            a.set_actor_scale3d(sc)
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.set_editor_property("is_spatially_loaded", False)
            a.modify()

        # Tier 1: Wide craggy granite buttress ring (radius 180-320m, Z=210..295m)
        for i in range(16):
            ang = (2.0 * math.pi * i) / 16.0 + rng.uniform(-0.08, 0.08)
            rad = rng.uniform(16000.0, 31000.0)
            sc = rng.uniform(34.0, 56.0)
            spawn_spire(
                f"Adlerberg_Spire_Base_{i:02d}",
                boulder,
                unreal.Vector(px + math.cos(ang) * rad, py + math.sin(ang) * rad, base_z + rng.uniform(-1500.0, 2800.0)),
                rot_yaw(rng.uniform(0, 360), rng.uniform(-14, 14), rng.uniform(-14, 14)),
                unreal.Vector(sc, sc * rng.uniform(0.8, 1.25), sc * rng.uniform(1.1, 1.6)),
            )

        # Tier 2: Steep middle alpine cliff spires (radius 65-160m, Z=265..355m)
        for i in range(12):
            ang = (2.0 * math.pi * i) / 12.0 + rng.uniform(-0.1, 0.1)
            rad = rng.uniform(6500.0, 16000.0)
            sc = rng.uniform(32.0, 50.0)
            spawn_spire(
                f"Adlerberg_Spire_Mid_{i:02d}",
                boulder,
                unreal.Vector(px + math.cos(ang) * rad, py + math.sin(ang) * rad, base_z + rng.uniform(4500.0, 9500.0)),
                rot_yaw(rng.uniform(0, 360), rng.uniform(-16, 16), rng.uniform(-16, 16)),
                unreal.Vector(sc, sc * rng.uniform(0.75, 1.2), sc * rng.uniform(1.3, 1.9)),
            )

        # Tier 3: Towering jagged summit horn rising cleanly to ~415m (41,500 cm)!
        for i, (ox, oy, oz, sxy, sz) in enumerate((
            (    0.0,     0.0, 12500.0, 44.0, 68.0),
            (-4200.0,  2800.0, 11000.0, 38.0, 56.0),
            ( 4600.0, -2400.0, 10200.0, 36.0, 52.0),
            (-1800.0, -4500.0,  9600.0, 34.0, 48.0),
        )):
            spawn_spire(
                f"Adlerberg_Spire_Peak_{i:02d}",
                boulder,
                unreal.Vector(px + ox, py + oy, base_z + oz),
                rot_yaw(i * 85.0 + 18.0, rng.uniform(-10, 10), rng.uniform(-10, 10)),
                unreal.Vector(sxy, sxy * 0.9, sz),
            )

        # Also crown the 3 surrounding secondary peaks with rugged 8K granite summit crags!
        for p_idx, (fx, fy, fz) in enumerate((
            ( 48000.0,  58000.0, 20500.0),
            (-92000.0, -38000.0, 18800.0),
            (-65000.0, 105000.0, 17500.0),
        )):
            for k in range(5):
                ang = (2.0 * math.pi * k) / 5.0
                rad = 0.0 if k == 0 else 7500.0
                sc = 34.0 if k == 0 else rng.uniform(22.0, 30.0)
                spawn_spire(
                    f"Adlerberg_Spire_Sub{p_idx}_{k}",
                    boulder,
                    unreal.Vector(fx + math.cos(ang) * rad, fy + math.sin(ang) * rad, fz + (2200.0 if k == 0 else 600.0)),
                    rot_yaw(rng.uniform(0, 360), rng.uniform(-12, 12), rng.uniform(-12, 12)),
                    unreal.Vector(sc, sc * 0.9, sc * 1.35),
                )

        # Place the 30m Alpine Lookout Tower on the scenic rocky shoulder at (-12000, 12000, Z=31500) facing Waldsee & Nebelwald!
        by_lbl = {a.get_actor_label(): a for a in self.eas.get_all_level_actors()}
        base = by_lbl.get("Adlerberg_Tower_Base")
        if base:
            old_loc = base.get_actor_location()
            tx, ty, tz = px + 14500.0, py - 9500.0, 28500.0
            dx, dy, dz = tx - old_loc.x, ty - old_loc.y, tz - old_loc.z
            for lbl, a in by_lbl.items():
                if lbl.startswith("Adlerberg_Tower_") or lbl == "Adlerberg_SummitClearingMask":
                    loc = a.get_actor_location()
                    a.set_actor_location(unreal.Vector(loc.x + dx, loc.y + dy, loc.z + dz), False, False)
                    a.modify()

        # 2. Add rustic pier details on Waldsee_TimberJetty_Deck (end bench + 4 mooring bollards + shore boulders!)
        jdeck = by_lbl.get("Waldsee_TimberJetty_Deck")
        if jdeck:
            jloc = jdeck.get_actor_location()
            jrot = jdeck.get_actor_rotation()
            jfwd = jrot.get_forward_vector()
            jright = jrot.get_right_vector()
            # Rustic bench at the far water end of the 32m pier
            end_pos = jloc + jfwd * 1380.0
            for suffix, off, sc in (
                ("BenchSeat", unreal.Vector(0, 0, 56.0), unreal.Vector(0.65, 2.6, 0.10)),
                ("BenchLegL", jright * -100.0 + unreal.Vector(0, 0, 28.0), unreal.Vector(0.55, 0.20, 0.52)),
                ("BenchLegR", jright *  100.0 + unreal.Vector(0, 0, 28.0), unreal.Vector(0.55, 0.20, 0.52)),
                ("BollardFL", jfwd * 1500.0 + jright * -175.0 + unreal.Vector(0, 0, 48.0), unreal.Vector(0.32, 0.32, 1.1)),
                ("BollardFR", jfwd * 1500.0 + jright *  175.0 + unreal.Vector(0, 0, 48.0), unreal.Vector(0.32, 0.32, 1.1)),
            ):
                p = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, jloc + (end_pos - jloc if "Bench" in suffix else unreal.Vector(0, 0, 0)) + off, jrot)
                p.set_actor_label(f"Waldsee_PierDetail_{suffix}")
                p.set_folder_path("WaterAndLandmarks")
                p.static_mesh_component.set_static_mesh(cube)
                if timber_mat:
                    p.static_mesh_component.set_material(0, timber_mat)
                p.set_actor_scale3d(sc)
                p.static_mesh_component.set_collision_profile_name("NoCollision")
                p.set_editor_property("is_spatially_loaded", False)
                p.modify()
            # Mossy boulders flanking the shore entrance of the pier
            for side in (-1.0, 1.0):
                bpos = jloc - jfwd * 1650.0 + jright * (side * 340.0) + unreal.Vector(0, 0, -55.0)
                spawn_spire(f"Waldsee_PierDetail_Rock{'L' if side < 0 else 'R'}", cluster if side < 0 else boulder, bpos, rot_yaw(rng.uniform(0, 360)), unreal.Vector(2.4, 2.4, 2.0))

        unreal.log("[GraniteMassif] Built 415m 8K Nanite Granite Adlerberg Massif (47 crags) + 3 sub-peaks + Waldsee pier details!")

    def tick(self, dt):
        if self.done:
            return
        if self.phase == "import":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            for a in self.eas.get_all_level_actors():
                if "Landscape" in a.get_class().get_name():
                    sc = a.get_actor_scale3d()
                    a.set_actor_scale3d(unreal.Vector(sc.x, sc.y, 100.0))
                    a.modify()
            ls = next((a for a in self.eas.get_all_level_actors() if a.get_class().get_name() == "Landscape"), None)
            if ls:
                layers = self.ls_sub.get_edit_layer_names(ls)
                base_layer = layers[0] if layers else unreal.Name("Layer")
                self.ls_sub.import_heightmap_from_file(ls, base_layer, HM_PATH, True, False)
                ls.modify()
                unreal.log("[GraniteMassif] Restored Scale.Z=100 & GPU-imported exact +-256m heightmap!")
            self.wait_ticks = 8
            self.phase = "build"
            return

        if self.phase == "build":
            self.wait_ticks -= 1
            if self.wait_ticks > 0:
                return
            self.build_granite_summit_and_pier_details()
            self.done = True
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log("[GraniteMassif] SAVED!")
            if self.handle is not None:
                unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.quit_editor()


_gm = GraniteMassifBuilder()
_gm.handle = unreal.register_slate_post_tick_callback(_gm.tick)
