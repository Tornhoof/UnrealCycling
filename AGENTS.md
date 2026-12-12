# UnrealCycling Workspace Rules

## Repository Layout
- `bridge/` — **.NET 11** BLE-to-UDP bridge solution (`UnrealCycling.Bridge.slnx`), pure FTMS library (`src/UnrealCycling.Ftms`), Windows CsWinRT 3.0 bridge (`src/UnrealCycling.Bridge`), UDP test simulator (`tools/UnrealCycling.UdpSim`), and xUnit tests (`tests/UnrealCycling.Ftms.Tests`).
- `unreal/` — **Unreal Engine 5.9** (Preview 2+, with built-in Unreal MCP) C++ & PCG cycling environment project (short path preserved for Windows `MAX_PATH`).
- `docs/` — Cross-process contracts and design docs (source of truth for UDP wire format: `docs/udp-protocol.md`).
- `spikes/` — Standalone hardware/API spikes (e.g., `spikes/KickrSpike`); keep intact for quick low-level verification.

## Cross-Process Invariants
- `docs/udp-protocol.md` is the canonical contract between `bridge/` (C#) and `unreal/` (UE 5.9 C++).
- Any change to `TelemetryPacket` (UDP `:9000`) or `SimCommandPacket` (UDP `:9001`) MUST keep all fields naturally aligned, little-endian, and updated simultaneously in `docs/udp-protocol.md`, `bridge/src/UnrealCycling.Ftms/UdpProtocol.cs`, unit tests, and UE5 C++ structs.
- Never commit build outputs or multi-GB third-party Fab/Megascans/Ultra Dynamic Sky assets.
