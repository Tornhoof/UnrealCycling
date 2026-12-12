import unreal

def main():
    for cls in (unreal.WaterZone, unreal.WaterBodyLake, unreal.WaterBodyLakeComponent, unreal.WaterBodyRiver, unreal.WaterBodyRiverComponent, unreal.Landscape):
        props = [m for m in dir(cls) if not m.startswith("_")]
        interesting = [p for p in props if any(k in p.lower() for k in ("water", "spline", "extent", "zone", "affect", "landscape", "material", "wave", "nanite", "lod", "foam", "depth", "mesh", "channel", "collision", "width"))]
        unreal.log(f"[WaterAPI] {cls.__name__}: {interesting[:45]}")

    # Also check available UDS weather presets for Nebelwald Overlook Fog!
    presets = unreal.EditorAssetLibrary.list_assets("/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets", recursive=True)
    unreal.log(f"[WaterAPI] UDS Weather Presets: {presets}")

if __name__ == "__main__":
    main()
