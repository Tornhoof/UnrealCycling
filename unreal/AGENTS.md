# Unreal Engine 5.9 Project Rules (`unreal/`)

## Target Platform & Rendering
- **Engine:** Unreal Engine 5.9 (Preview 2+ → 5.9.0) C++ & Blueprints with Visual Studio 2026 (MSVC v14.50+, Windows 11 SDK `10.0.26100`).
- **Editor AI Workflow:** Built-in **Unreal MCP** server enabled (level, Blueprint, rendering, and Fab toolsets).
- **Hardware Target:** NVIDIA RTX 5090 — Hardware Lumen (Lumen World Cache), Nanite Foliage, Ultra Dynamic Sky & Weather, TSR during 5.9 Preview (switch to DLSS 4.5+ Ray Reconstruction once NVIDIA ships certified 5.9 binaries).
- **Environment Architecture:** `USplineComponent`-driven PCG graph carving the forest trail and scattering European forest foliage/rocks around it.

## Cycling Core & UDP Integration
- Follow `../docs/udp-protocol.md` strictly for local UDP loopback:
  - Receive 40-byte `FCyclingTelemetryPacket` on `127.0.0.1:9000` (`Magic = 0x31544355`, `Version = 1`).
  - Send 32-byte `FCyclingSimCommandPacket` to `127.0.0.1:9001` (`Magic = 0x31434355`, `Version = 1`).
- Use `#pragma pack(push, 1)` + `static_assert(sizeof(...) == ...)` for both packet structs, and never block the Game Thread on socket I/O (`FUdpSocketReceiver` / thread-safe latest-packet handoff).
- Validate cycling integration offline against `bridge/src/UnrealCycling.Bridge --mock` before testing with the physical Wahoo KICKR.

## Project Location
- UE 5.9 project root: `unreal/UnrealCycling/UnrealCycling.uproject` (C++ module: `unreal/UnrealCycling/Source/UnrealCycling/`).

## Asset & Git Hygiene
- Keep `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, generated `.sln`/`.slnx`, and local Fab/Megascans/Ultra Dynamic Sky packs out of git (see root `.gitignore`).
