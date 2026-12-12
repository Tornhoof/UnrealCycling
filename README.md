# UnrealCycling
[YouTube Render](https://youtu.be/fo7abJGJf-k)

Photorealistic indoor cycling simulator combining **Unreal Engine 5.9** (Hardware Lumen, Nanite Foliage, World Partition, PCG, Procedural Vegetation Editor, DLSS 4.5 / optional DLSS 5 NR) with a **.NET 11 Bluetooth LE (FTMS) bridge** for smart trainers such as the **Wahoo KICKR CORE**.

## Architecture (2-Process Design)

1. **`bridge/` — .NET 11 BLE-to-UDP Bridge (C# + CsWinRT 3.0)**
   - Connects to any standard Bluetooth LE **FTMS (Fitness Machine Service, `0x1826`)** smart trainer via Windows BLE (`Windows.Devices.Bluetooth`).
   - Streams live power (Watts) and cadence (RPM) to Unreal Engine over local UDP (`127.0.0.1:9000`).
   - Receives real-time road slope/grade (%) from Unreal Engine over local UDP (`127.0.0.1:9001`) and writes Indoor Bike Simulation Parameters back to the trainer.
   - Includes a pure FTMS library (`UnrealCycling.Ftms`), xUnit test suite (`UnrealCycling.Ftms.Tests`), and a mock UDP simulator (`UnrealCycling.UdpSim`).
   - Canonical wire format: [`docs/udp-protocol.md`](docs/udp-protocol.md).

2. **`unreal/UnrealCycling/` — Unreal Engine 5.9 Cycling World (C++ & PCG)**
   - **41.4 km European Alpine Forest Circuit** (`/Game/Maps/AlpineForest40km`) featuring a graded gravel forest road, 3-tier European *Waldmantel* (sunlit full-skirted conifer & shrub forest edge), Waldsee alpine lake with timber pier & jetty, Silver Birch Meadow, Adlerberg twin snow-capped peaks vista, Moss Gorge waterfall, Forsthütte shelter, and localized Nebelwald rain zone.
   - **C++ Cycling Core (`Source/UnrealCycling/`):** Local UDP receiver subsystem, physical power-balance bike model (Watts, mass, `Crr`, `CdA`, wind, grade — CLI-overridable), smooth look-ahead quaternion camera, keyboard landmark teleport (`Home`, `1`–`9`, `0`, `End`), and optional direct HDR10 FFmpeg capture pipe (`-CaptureHDR10Out`).

## Prerequisites

- **Windows 11** with Bluetooth LE adapter (for live smart trainer) or `--mock` mode for desktop testing.
- **.NET 11 SDK** (for `bridge/`).
- **Unreal Engine 5.9** (with Visual Studio 2022/2026 C++ toolchain).
- **Third-Party Fab & Quixel Assets** — not redistributed in this repository. See **[`FAB-ASSETS.md`](FAB-ASSETS.md)** for the full list of Fab/Quixel links and local PCG rebuild steps.

## Quick Start

### 1. Build & Test the .NET 11 BLE-to-UDP Bridge
```powershell
dotnet test bridge/UnrealCycling.Bridge.slnx
dotnet run --project bridge/src/UnrealCycling.Bridge -- --mock
```
*(Omit `--mock` to auto-discover and connect to a live FTMS smart trainer.)*

### 2. Install Fab Assets & Open the Unreal Project
1. Install the Fab / Quixel packs listed in [`FAB-ASSETS.md`](FAB-ASSETS.md).
2. Open `unreal/UnrealCycling/UnrealCycling.uproject` in Unreal Engine 5.9 (if you do not have the optional `DLSS5ForUE5` plugin installed, disable `"DLSS5ForUE5"` in `UnrealCycling.uproject`).
3. Run `unreal/UnrealCycling/Scripts/build_sunedge_spruces.py` and `unreal/UnrealCycling/Scripts/regen_waldmantel_all.py` to populate local World Partition PCG tiles.

## License & Third-Party Notices

### What is MIT-licensed (see [`LICENSE`](LICENSE))
All original work by the author in this repository:
- **C# / .NET sources:** everything under `bridge/` (BLE bridge, FTMS library, UDP simulator, xUnit tests) and `spikes/KickrSpike/`.
- **Unreal C++ sources:** everything under `unreal/UnrealCycling/Source/` (cycling core, UDP bridge subsystem, HUD, audio component, trail actor, waterfall builder).
- **Editor automation scripts:** `unreal/UnrealCycling/Scripts/` (Python) and the world manifest `alpine_40km_manifest.json`.
- **Documentation and config:** `docs/`, `README.md`, `AGENTS.md`, `Gemini.md`, `.agents/`, and the project config under `unreal/UnrealCycling/Config/`.
- **Original Unreal content authored for this project** (maps, PCG graphs, materials, material instances, Niagara systems, meshes and textures under `unreal/UnrealCycling/Content/`). These are Unreal binary assets that *reference* third-party assets by path but do not contain their source data.

### What is NOT covered by the MIT license
- **Unreal Engine** and engine-provided content: governed by the [Unreal Engine EULA](https://www.unrealengine.com/en-US/eula/unreal).
- **Fab / Quixel Megascans / Quixel Megaplants / Ultra Dynamic Sky / other Fab packs:** governed by the [Fab Standard License](https://www.fab.com/eula). They are **not included** in this repository (see `.gitignore`); you must obtain them yourself. Full list with links: [`FAB-ASSETS.md`](FAB-ASSETS.md).
- **Water Materials / Wooden House:** governed by the [CC-BY 4.0 License](https://creativecommons.org/licenses/by/4.0/). They are **not included** in this repository (see `.gitignore`); you must obtain them yourself. Full list with links: [`FAB-ASSETS.md`](FAB-ASSETS.md).
- **NVIDIA DLSS / Streamline** plugins and SDKs: governed by NVIDIA's licenses; not included.
- **NuGet / .NET dependencies:** their own open-source licenses (MIT / Apache-2.0).

Details and attributions: [`THIRD-PARTY-LICENSES.txt`](THIRD-PARTY-LICENSES.txt) and [`FAB-ASSETS.md`](FAB-ASSETS.md).

> The map and PCG assets in this repo only work after you install the Fab packs listed in `FAB-ASSETS.md`.
