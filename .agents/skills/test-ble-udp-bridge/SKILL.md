---
name: test-ble-udp-bridge
description: >-
  Build, unit-test, and run end-to-end BLE-to-UDP verification for the .NET 11
  UnrealCycling bridge using UnrealCycling.Ftms.Tests, UnrealCycling.Bridge (--mock or live KICKR),
  and the scripted UnrealCycling.UdpSim fake Unreal client. Use when validating bridge changes,
  testing UDP packet flow, or verifying live Wahoo KICKR communication.
---

# Test the .NET 11 BLE-to-UDP Bridge

## 1. Build & Run Unit Tests
From the repository root:

```powershell
dotnet test bridge\UnrealCycling.Bridge.slnx -c Release
```

Verify 0 build errors, 0 warnings, and all xUnit tests in `UnrealCycling.Ftms.Tests` passing.

## 2. Offline End-to-End UDP Loopback Test (No Trainer Required)
Run the bridge in `--mock` mode alongside `UnrealCycling.UdpSim` using the short `quick` profile:

- **Terminal 1 (Bridge in mock mode):**
  ```powershell
  dotnet run --project bridge\src\UnrealCycling.Bridge -- --mock
  ```
- **Terminal 2 (UDP simulator sending scripted grade packets):**
  ```powershell
  dotnet run --project bridge\tools\UnrealCycling.UdpSim -- --profile quick
  ```

### Validation Checklist
- `UnrealCycling.UdpSim` prints `[RX #...]` telemetry lines showing live Power, Cadence, Speed, and `AppliedGrade` tracking each scripted step (`0%` → `+6%` → `-2%` → `0%`).
- `UnrealCycling.Bridge` prints `[UDP <-]` received command packets and coalesced `[FTMS <-] Op=SetIndoorBikeSimulationParameters => Success` responses.
- Both processes exit cleanly with `Ctrl+C` (or automatic completion for `UdpSim`).

## 3. Live Wahoo KICKR Verification
Ensure the Wahoo KICKR is powered on and disconnected from phone apps (Wahoo / Zwift):

- **Quick 5-second GATT handshake probe:**
  ```powershell
  dotnet run --project bridge\src\UnrealCycling.Bridge -- --probe
  ```
- **Full interactive ride with scripted forest climb profile via UDP:**
  - Terminal 1: `dotnet run --project bridge\src\UnrealCycling.Bridge`
  - Terminal 2: `dotnet run --project bridge\tools\UnrealCycling.UdpSim -- --profile forest` (or `--profile erg` for ERG intervals)
