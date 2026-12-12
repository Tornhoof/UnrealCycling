import unreal

# 1. Fix T_Alpine40km_RoadSDF compression_settings -> TC_MASKS & recompile M_Alpine40km_Landscape!
tex = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/T_Alpine40km_RoadSDF")
if tex:
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    unreal.log("[FixCheck] Fixed T_Alpine40km_RoadSDF -> TC_MASKS!")

mat = unreal.EditorAssetLibrary.load_asset("/Game/Materials/v2/M_Alpine40km_Landscape")
mel = unreal.MaterialEditingLibrary
for e in mel.get_material_expressions(mat):
    if e.get_name() == "MaterialExpressionTextureSample_23":
        e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        unreal.log("[FixCheck] Confirmed MaterialExpressionTextureSample_23 sampler_type = SAMPLERTYPE_MASKS")
mel.recompile_material(mat)
mat.modify()
unreal.EditorAssetLibrary.save_loaded_asset(mat)
unreal.log("[FixCheck] Recompiled & saved M_Alpine40km_Landscape!")

# 2. Inspect PCG_Alpine40km_Forest / Lakeside / Birch spawners and samplers
for gp in ["/Game/PCG/v2/PCG_Alpine40km_Forest", "/Game/PCG/v2/PCG_Alpine40km_Lakeside", "/Game/PCG/v2/PCG_Alpine40km_Birch"]:
    g = unreal.EditorAssetLibrary.load_asset(gp)
    unreal.log(f"[FixCheck] === {gp} ===")
    for n in g.nodes:
        s = n.get_settings()
        t = str(n.node_title)
        cls = s.get_class().get_name()
        extra = ""
        if "Sampler" in cls:
            try:
                extra = f" pts_per_sqm={s.get_editor_property('points_per_squared_meter')} looseness={s.get_editor_property('looseness')}"
            except Exception:
                pass
        elif "DensityFilter" in cls or "Filter" in cls:
            try:
                extra = f" lo={s.get_editor_property('lower_bound')} hi={s.get_editor_property('upper_bound')}"
            except Exception:
                pass
        elif "MatchAndSet" in cls:
            try:
                inst = s.get_editor_property("match_and_set_instance")
                entries = list(inst.get_editor_property("entries"))
                extra = f" entries={len(entries)}"
            except Exception:
                pass
        if any(k in t or k in cls for k in ("Sampler", "Spawn", "Pick_", "Density", "Diff_Understory", "Filter")):
            unreal.log(f"[FixCheck]   node='{t}' class={cls}{extra}")
