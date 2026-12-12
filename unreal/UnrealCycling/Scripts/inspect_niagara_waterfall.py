import unreal

paths = [
    "/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_Flip_Hose",
    "/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_FLIP_Coupled",
    "/NiagaraFluids/Templates/Liquid/2D/Systems/ShallowWater/Grid2D_SW_Pool",
    "/Niagara/DefaultAssets/Templates/Systems/FountainLightweight",
    "/Game/WaterMaterials/Particles/P_Waterfall_Foam",
    "/Game/WaterMaterials/Particles/P_Water_Splashes",
    "/Game/WaterMaterials/Materials/MIC_Lake_Waterfall",
    "/Game/WaterMaterials/Materials/MIC_Waterfall_Arc",
    "/Game/UltraDynamicSky/Particles/Puddle_Splash",
]

for p in paths:
    a = unreal.EditorAssetLibrary.load_asset(p)
    if not a:
        unreal.log_warning(f"[NiagInsp] NOT FOUND: {p}")
        continue
    cls = a.get_class().get_name()
    unreal.log(f"[NiagInsp] LOADED {p} ({cls})")
    if cls == "NiagaraSystem":
        # Inspect user parameters via exposed_parameters or system API
        for fn in ("get_exposed_parameters", "get_user_parameters"):
            if hasattr(a, fn):
                unreal.log(f"[NiagInsp]   has {fn}")
        try:
            # Spawn a temporary NiagaraActor or inspect NiagaraPythonScript / System properties
            for prop in ("warmup_time", "warmup_tick_count", "warmup_tick_delta", "fixed_bounds"):
                try:
                    unreal.log(f"[NiagInsp]   {prop}={a.get_editor_property(prop)}")
                except Exception:
                    pass
        except Exception:
            pass
    elif cls == "ParticleSystem":
        for prop in ("warmup_time", "warmup_tick_rate", "emitters", "b_use_fixed_relative_bounding_box", "fixed_relative_bounding_box"):
            try:
                val = a.get_editor_property(prop)
                unreal.log(f"[NiagInsp]   PS.{prop}={val}")
            except Exception:
                pass
    elif cls == "MaterialInstanceConstant":
        for prop in ("parent", "scalar_parameter_values", "vector_parameter_values"):
            try:
                val = a.get_editor_property(prop)
                unreal.log(f"[NiagInsp]   MIC.{prop}={val}")
            except Exception:
                pass
