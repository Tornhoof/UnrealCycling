# .NET 11 BLE-to-UDP Bridge Rules (`bridge/`)

## Coding & Project Conventions
- **No Implicit Usings:** `<ImplicitUsings>disable</ImplicitUsings>` is enforced in `bridge/Directory.Build.props`. Never enable implicit usings in any `.csproj`, and always write explicit `using` directives in every `.cs` file.
- **Strict Builds:** Keep `<Nullable>enable</Nullable>` and `<TreatWarningsAsErrors>true</TreatWarningsAsErrors>` clean with zero warnings (except `NETSDK1229` suppressed on CsWinRT 3.0 WinRT executables).
- **Pure Protocol Separation:** `src/UnrealCycling.Ftms` MUST remain pure `net11.0` with zero Windows/WinRT dependencies so all FTMS parsing, Control Point state machine logic, and UDP codecs stay fast and unit-testable.

## CsWinRT 3.0 on .NET 11
- Windows BLE projects target `net11.0-windows10.0.26100.1` (`<SupportedOSPlatformVersion>10.0.19041.0</SupportedOSPlatformVersion>`) with:
  - `<WindowsSdkPackageVersion>10.0.26100.88-preview</WindowsSdkPackageVersion>`
  - `<PackageReference Include="Microsoft.Windows.CsWinRT" Version="3.0.0-preview.261104.1" />`
- In CsWinRT 3.0, `IAsyncOperation<T>.GetAwaiter()` and `.AsTask()` live in `Windows.Foundation.WindowsRuntimeTaskExtensions` — always include `using Windows.Foundation;`.

## BLE & FTMS Hardware Rules
- Scope is **FTMS trainer (`0x1826`) only** for now; do not add extra BLE sensors (HR straps, secondary power meters) unless requested.
- Always discover GATT services/characteristics with `BluetoothCacheMode.Uncached` and set `GattSession.MaintainConnection = true`.
- Always subscribe to `0x2AD9` Control Point **Indications** (`Indicate`) *before* sending `0x00` (Request Control).
- Serialize all `0x2AD9` writes (one in-flight command awaiting its `0x80` indication at a time) and coalesce/rate-limit `0x11` Simulation Parameter writes (~150 ms minimum interval, skipping unchanged grades `< 0.05%`).
- Remember `0x2AD2` Indoor Bike Data **Bit 0 (`More Data`) is inverted**: `0` means Instantaneous Speed is present, `1` means omitted.
