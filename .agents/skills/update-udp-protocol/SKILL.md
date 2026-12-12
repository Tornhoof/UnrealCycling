---
name: update-udp-protocol
description: >-
  Procedure for adding fields or changing the binary UDP packet contract between
  the .NET 11 bridge and Unreal Engine 5.9 C++. Use whenever modifying TelemetryPacket
  (UDP :9000) or SimCommandPacket (UDP :9001).
---

# Update the Shared UDP Binary Protocol

## Rules
1. Keep every field **little-endian** and **naturally aligned** (8-byte `double`/`int64` at multiples of 8, 4-byte `float`/`uint32` at multiples of 4, 2-byte `uint16` at multiples of 2).
2. Bump `ProtocolVersion` if removing, reordering, or changing the meaning of existing fields; appending new fields requires updating `SizeBytes` and C++ `static_assert`.
3. Never use locale-dependent string formatting on the wire.

## Checklist
1. Update the spec table and C++ struct snippet in `docs/udp-protocol.md`.
2. Update `TelemetryPacket` / `SimCommandPacket` in `bridge/src/UnrealCycling.Ftms/UdpProtocol.cs`.
3. Update senders/receivers in `bridge/src/UnrealCycling.Bridge/Udp/UnrealUdpBridge.cs` and `bridge/tools/UnrealCycling.UdpSim/Program.cs`.
4. Add or update round-trip and malformed-packet tests in `bridge/tests/UnrealCycling.Ftms.Tests/UdpProtocolTests.cs`.
5. Update matching UE 5.9 C++ structs and `static_assert(sizeof(...) == ...)` under `unreal/UnrealCycling/Source/UnrealCycling/`.
6. Run `dotnet test bridge\UnrealCycling.Bridge.slnx` to verify all codecs and tests pass.
