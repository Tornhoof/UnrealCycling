"""Spawn and generate the 8 outer World Partition PCG forest tiles for the 41.4 km circuit.

Run inside the Unreal Engine 5.9 Editor Python interpreter with /Game/Maps/CyclingTestTrack open.
Generates ~10M spatially loaded instances (all render_static=True, GENERATE_ON_DEMAND) surrounding
the center PCG_EuropeanForestVolume across X=[-860m..+860m], Y=[-780m..+840m], Z=[-10m..+160m].
"""

import unreal

GRAPH_PATH = "/Game/PCG/PCG_EuropeanForest.PCG_EuropeanForest"

# (ActorLabel, (LocX, LocY, LocZ), (ScaleX, ScaleY, ScaleZ), Seed)
OUTER_TILES = [
    ("PCG_ForestTile_N",  (  5000.0,  57000.0, 7500.0), (270.0, 270.0, 85.0), 101),
    ("PCG_ForestTile_S",  (  5000.0, -51000.0, 7500.0), (270.0, 270.0, 85.0), 102),
    ("PCG_ForestTile_E",  ( 59000.0,   3000.0, 7500.0), (270.0, 270.0, 85.0), 103),
    ("PCG_ForestTile_W",  (-54000.0,   3000.0, 7500.0), (320.0, 270.0, 85.0), 104),
    ("PCG_ForestTile_NE", ( 59000.0,  57000.0, 7500.0), (270.0, 270.0, 85.0), 105),
    ("PCG_ForestTile_NW", (-54000.0,  57000.0, 7500.0), (320.0, 270.0, 85.0), 106),
    ("PCG_ForestTile_SE", ( 59000.0, -51000.0, 7500.0), (270.0, 270.0, 85.0), 107),
    ("PCG_ForestTile_SW", (-54000.0, -51000.0, 7500.0), (320.0, 270.0, 85.0), 108),
]


def build_outer_forest_tiles() -> None:
    graph = unreal.load_asset(GRAPH_PATH)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

    existing = {a.get_actor_label(): a for a in actor_sub.get_all_level_actors()}
    pcg_sub.set_graph_automatic_regeneration_paused(graph, True)

    try:
        spawned_components = []
        for name, loc, scl, seed in OUTER_TILES:
            if name in existing:
                actor = existing[name]
            else:
                info = pcg_sub.spawn_graph_instance(
                    graph,
                    name,
                    unreal.Transform(
                        location=unreal.Vector(loc[0], loc[1], loc[2]),
                        rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
                        scale=unreal.Vector(scl[0], scl[1], scl[2]),
                    ),
                )
                actor = info.actor

            actor.set_actor_label(name)
            actor.set_folder_path("ForestPCGTiles")
            actor.set_editor_property("is_spatially_loaded", True)

            comp = actor.get_component_by_class(unreal.PCGComponent)
            comp.set_editor_property(
                "generation_trigger",
                unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND,
            )
            comp.set_editor_property("seed", seed)
            spawned_components.append((name, comp))

        for name, comp in spawned_components:
            comp.generate_local(True)
            unreal.log(f"[UnrealCycling] Generated {name}")
    finally:
        pcg_sub.set_graph_automatic_regeneration_paused(graph, False)

    level_sub.save_current_level()
    unreal.log("[UnrealCycling] Saved /Game/Maps/CyclingTestTrack with all 8 outer forest tiles.")


if __name__ == "__main__":
    build_outer_forest_tiles()
