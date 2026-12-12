# UnrealCycling UDP Protocol (`v1`)

Local loopback UDP protocol connecting the **.NET 11 BLE Bridge** (`bridge/`) and **Unreal Engine 5.9** (`unreal/`).

- **Transport:** Local UDP (`127.0.0.1`)
- **Byte Order:** Little-Endian
- **Alignment:** All fields are naturally aligned (no implicit struct padding on x64 C# or C++)
- **Default Ports:**
  - `9000`: Bridge → Unreal (`TelemetryPacket`, 40 bytes)
  - `9001`: Unreal → Bridge (`SimCommandPacket`, 32 bytes)

---

## 1. Bridge → Unreal: `TelemetryPacket` (40 bytes, UDP `:9000`)

Sent on every FTMS `0x2AD2` (Indoor Bike Data) notification (~1–4 Hz) plus a 1 Hz keep-alive heartbeat when connected/idle.

| Offset | Size | Type | Field | Description |
| :--- | :--- | :--- | :--- | :--- |
| `0` | 4 | `uint32` | `Magic` | `0x31544355` (ASCII `"UCT1"`) |
| `4` | 2 | `uint16` | `Version` | `1` |
| `6` | 2 | `uint16` | `Flags` | Bitmask (see below) |
| `8` | 8 | `double` | `TimestampSeconds` | Monotonic bridge clock (seconds) |
| `16` | 4 | `uint32` | `Sequence` | Monotonically increasing packet counter |
| `20` | 4 | `float` | `PowerWatts` | Instantaneous power (W) |
| `24` | 4 | `float` | `CadenceRpm` | Instantaneous cadence (RPM) |
| `28` | 4 | `float` | `TrainerSpeedKmh` | Trainer-reported wheel speed (km/h) |
| `32` | 4 | `float` | `HeartRateBpm` | Heart rate (BPM, `0` if unavailable) |
| `36` | 4 | `float` | `AppliedGradePercent` | Last road grade (%) applied to the trainer |

### `TelemetryFields` (`uint16`)
- `1 << 0` (`0x0001`): `Connected` — BLE link and FTMS session active
- `1 << 1` (`0x0002`): `HasPower` — `PowerWatts` valid
- `1 << 2` (`0x0004`): `HasCadence` — `CadenceRpm` valid
- `1 << 3` (`0x0008`): `HasSpeed` — `TrainerSpeedKmh` valid
- `1 << 4` (`0x0010`): `HasHeartRate` — `HeartRateBpm` valid
- `1 << 5` (`0x0020`): `ErgMode` — Trainer is currently in ERG target-power mode instead of Sim mode

---

## 2. Unreal → Bridge: `SimCommandPacket` (32 bytes, UDP `:9001`)

Sent by Unreal Engine as the bike moves along the trail spline. The bridge coalesces and rate-limits incoming packets before writing FTMS `0x2AD9` Control Point commands (~6–7 Hz max, skipping unchanged values).

| Offset | Size | Type | Field | Description |
| :--- | :--- | :--- | :--- | :--- |
| `0` | 4 | `uint32` | `Magic` | `0x31434355` (ASCII `"UCC1"`) |
| `4` | 2 | `uint16` | `Version` | `1` |
| `6` | 2 | `uint16` | `Mode` | `0` = Sim/Grade (`0x11`), `1` = ERG Watts (`0x05`), `2` = Pause (`0x08 0x02`), `3` = Resume (`0x07`) |
| `8` | 4 | `uint32` | `Sequence` | Monotonically increasing packet counter (older out-of-order packets ignored) |
| `12` | 4 | `float` | `GradePercent` | Road gradient in percent (e.g. `-10.0` to `+20.0`) |
| `16` | 4 | `float` | `WindSpeedMps` | Headwind (+) / tailwind (-) in m/s |
| `20` | 4 | `float` | `Crr` | Rolling resistance coefficient (`<= 0` uses default `0.0040`) |
| `24` | 4 | `float` | `Cw` | Wind resistance coefficient in kg/m (`<= 0` uses default `0.51`) |
| `28` | 4 | `float` | `TargetPowerWatts` | Target power in Watts (used when `Mode == 1`) |

---

## 3. Matching UE 5.9 C++ Structs

```cpp
#pragma pack(push, 1)
struct FCyclingTelemetryPacket
{
    uint32 Magic;
    uint16 Version;
    uint16 Flags;
    double TimestampSeconds;
    uint32 Sequence;
    float  PowerWatts;
    float  CadenceRpm;
    float  TrainerSpeedKmh;
    float  HeartRateBpm;
    float  AppliedGradePercent;
};

struct FCyclingSimCommandPacket
{
    uint32 Magic;
    uint16 Version;
    uint16 Mode;
    uint32 Sequence;
    float  GradePercent;
    float  WindSpeedMps;
    float  Crr;
    float  Cw;
    float  TargetPowerWatts;
};
#pragma pack(pop)

static_assert(sizeof(FCyclingTelemetryPacket) == 40, "Telemetry packet size mismatch");
static_assert(sizeof(FCyclingSimCommandPacket) == 32, "SimCommand packet size mismatch");
```
