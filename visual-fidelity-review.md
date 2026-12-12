# UnrealCycling — Rendering Configuration Notes (UE 5.9)

Notes on the rendering setup used during development (RTX 5090, 4K). The authoritative values live in
[`DefaultEngine.ini`](unreal/UnrealCycling/Config/DefaultEngine.ini) and [`DefaultGame.ini`](unreal/UnrealCycling/Config/DefaultGame.ini);
this file only explains *why* they are set the way they are.

## Pipeline
- Hardware Lumen + Virtual Shadow Maps + Substrate, Nanite foliage for the whole forest (millions of instances).
- Anti-aliasing via DLSS (DLAA); frame generation and DLSS 5 Neural Rendering are optional and toggled with CVars / launch flags.
- Motion blur is disabled (`r.MotionBlurQuality=0`) and anisotropy is 16x (`r.MaxAnisotropy=16`) to keep foliage and gravel sharp.

## Lumen / foliage noise
Dense forest under a canopy was noisy with default Lumen settings, so the following were raised (see `DefaultEngine.ini`):
- `r.Lumen.ScreenProbeGather.TracingOctahedronResolution=12`, `SpatialFilterNumPasses=3`, `Temporal.MaxFramesAccumulated=24`
- `r.Lumen.Reflections.Temporal.MaxFramesAccumulated=24`, `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage=0.08`
- `r.LumenScene.FarField=1`, `r.LumenScene.SurfaceCache.AtlasSize=8192`
- `r.Shadow.Virtual.SMRT.TexelDitherScaleDirectional=1.5` (lower dither = less shadow noise)

## Memory / streaming
- `r.Streaming.PoolSize=24000` with `r.Streaming.LimitPoolSizeToVRAM=1` (sized for a 32 GB GPU; lower it on smaller cards).
- `r.Nanite.Streaming.StreamingPoolSize=2048` (the engine clamps this to the GPU's max buffer size).

## Known engine limit: skinned-mesh buffer
UE 5.9's `SkinningSceneExtension` stores bone object-space data in a buffer addressed with 22 bits. Every unique
skinned mesh per PCG component consumes part of it regardless of instance count, so PCG tiles must not spawn the same
skeletal mesh through several spawners. The v2 graphs merge all skinned-mesh picks into a single `Spawn_Trees` per tile
(see `Scripts/upgrade_pcg_waldmantel.py`). Exceeding the limit crashes with
`Assertion failed: ObjectSpaceBufferOffset == INDEX_NONE || ObjectSpaceBufferOffset <= (1 << 22) - 1`.

## HDR / DLSS 5
- HDR output is only enabled by the `publish/` launchers for HDR displays; development is done in SDR.
- DLSS 5 Neural Rendering needs `UnrealEditor.exe -game` (it does not load in monolithic packaged builds).
