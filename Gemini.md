# Project: UnrealCycling — Photorealistic Indoor Cycling Forest (UE 5.9 + FTMS smart trainer)

Agent/contributor context. Repository layout and cross-process invariants live in `AGENTS.md`; the UDP wire format is in `docs/udp-protocol.md`; third-party assets are listed in `FAB-ASSETS.md` and `THIRD-PARTY-LICENSES.txt`.

## Target Hardware
- **GPU:** NVIDIA RTX-class (developed on RTX 5090): Hardware Lumen, Nanite Foliage, DLSS 4.5 DLAA / MFG, optional DLSS 5 Neural Rendering.
- **Trainer:** Any Bluetooth LE trainer supporting FTMS (Fitness Machine Service, `0x1826`); developed against a Wahoo KICKR CORE.

## Architecture (2-Process Design)
1. **C# BLE-to-UDP bridge (`bridge/`, .NET 11 + CsWinRT 3.0 console app):**
   - Connects to the trainer via Windows BLE (`Windows.Devices.Bluetooth`) using FTMS.
   - Reads live power (W) and cadence and streams telemetry to Unreal over local UDP `:9000`.
   - Listens on local UDP `:9001` for grade/slope (%) from Unreal and writes Indoor Bike Simulation Parameters back to the trainer.
   - `--mock` runs without hardware.

2. **Unreal Engine 5.9 project (`unreal/UnrealCycling/`, C++ and PCG):**
   - **Map:** `/Game/Maps/AlpineForest40km` — 41.4 km European alpine forest circuit (gravel road driven by the `CyclingTrailLoop` spline), with landmarks (Waldsee lake and pier, Silver Birch Meadow, Adlerberg vista, Moss Gorge waterfall, Forsthütte, Nebelwald rain zone). `/Game/Maps/CyclingTestTrack` is the original v1 map and is kept untouched.
   - **Vegetation:** World Partition PCG tiles (`PCG_Alpine40km_Forest/Lakeside/Birch`) with a 3-tier *Waldmantel* forest edge. All skinned-mesh spawners are merged into a single `Spawn_Trees` per tile to stay under UE 5.9's `SkinningSceneExtension` bone-object-space buffer limit.
   - **Cycling core (C++):** UDP receiver subsystem, bike physics (power, mass, Crr, CdA, wind, grade — CLI-overridable), look-ahead camera, landmark hotkeys (`Home`, `1`–`9`, `0`, `End`), optional HDR10 capture via an external `ffmpeg`.

## Conventions and Gotchas
- Third-party Fab/Quixel/Ultra Dynamic Sky content is never committed (see `.gitignore`). Generated assets such as `Tree_Norway_Spruce_SunEdge_*` are rebuilt locally with `Scripts/build_sunedge_spruces.py`.
- Regenerate PCG tiles with `Scripts/regen_waldmantel_all.py`, in waves, with trail/clearing/creek mask actors loaded. Always load the overlapping Landscape proxies first.
- DLSS 5 Neural Rendering does not load in monolithic packaged builds, so use `UnrealEditor.exe -game` (see the `publish/` launchers, which are not committed).
- Before committing, make sure no editor re-save diffs land in `Content/__ExternalActors__/Maps/CyclingTestTrack/`.

## Status
- **Done:** BLE-to-UDP bridge, UE 5.9 cycling core, full 41.4 km forest with landmarks and rain zone, DLSS 4.5, optional DLSS 5 NR, sunlit-edge conifer *Waldmantel*, verified with a live trainer.
- **Next:** Subtle, audiobook-friendly soundscape (speed-reactive gravel/wind/freehub, 3D creek, mute hotkey).
