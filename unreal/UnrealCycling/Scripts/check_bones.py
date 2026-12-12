import unreal

lib = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# 1. Check bone counts of all newly added Megaplant SkeletalMeshes!
paths = [
    "/Game/Megaplant_Library/Tree_English_Oak/Tree_English_Oak_Forest_01/Tree_English_Oak_Forest_01_A",
    "/Game/Megaplant_Library/Tree_Hornbeam/Tree_Hornbeam_01/Tree_Hornbeam_01_A",
    "/Game/Megaplant_Library/Tree_Rowan/Tree_Rowan_01/Tree_Rowan_01_A",
    "/Game/Megaplant_Library/Tree_Dead_Pine/Tree_Dead_Pine_01/Tree_Dead_Pine_A",
    "/Game/Megaplant_Library/Tree_European_Aspen/Tree_European_Aspen_01/Tree_European_Aspen_01_A",
    "/Game/Megaplant_Library/Tree_Black_Alder/Tree_Black_Alder_01/Tree_Black_Alder_01_A",
    "/Game/Megaplant_Library/Tree_Goat_Willow/Tree_Goat_Willow_01/Tree_Goat_Willow_01_A",
    "/Game/Megaplant_Library/Tree_Black_Poplar/Tree_Black_Poplar_01/Tree_Black_Poplar_01_A",
    "/Game/Megaplant_Library/Tree_Elder/Tree_Elder_01/Tree_Elder_01_A",
    "/Game/Megaplant_Library/Shrub_Beach_Rose/Shrub_Beach_Rose_01/Shrub_Beach_Rose_01_A",
    "/Game/Megaplant_Library/Plant_Dandelion/Plant_Dandelion_01/Plant_Dandelion_01_A",
    "/Game/Megaplant_Library/Plant_Small_Balsam/Plant_Small_Balsam_01/Plant_Small_Balsam_01_A",
    "/Game/Megaplant_Library/Plant_Bulrush/Plant_Bulrush_01/Plant_Common_Bulrush_01_A",
    "/Game/Megaplant_Library/Plant_Dry_Common_Reeds/Plant_Dry_Common_Reeds_01/Plant_Dry_Common_Reed_A",
    "/Game/Megaplant_Library/Tree_Baltic_Pine/Tree_Baltic_Pine_01/Tree_Baltic_Pine_01_A",
    "/Game/Megaplant_Library/Tree_Norway_Spruce/Tree_Norway_Spruce_01/Tree_Norway_Spruce_01_A",
    "/Game/Megaplant_Library/Tree_Silver_Birch/Tree_Silver_Birch_01/Tree_Silver_Birch_01_A",
]
for p in paths:
    skm = unreal.EditorAssetLibrary.load_asset(p)
    if skm:
        skel = skm.get_editor_property("skeleton")
        # Try getting bone count via ref skeleton or num bones
        nb = skm.get_num_bones() if hasattr(skm, "get_num_bones") else -1
        unreal.log(f"[BoneCheck] {p.split('/')[-1]}: bones={nb}")
