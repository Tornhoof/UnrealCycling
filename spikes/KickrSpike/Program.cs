using System;
using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.Advertisement;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Foundation;
using Windows.Storage.Streams;

namespace KickrSpike;

internal static class Program
{
    private static readonly Guid FtmsServiceUuid = BluetoothUuid(0x1826);
    private static readonly Guid FeatureCharUuid = BluetoothUuid(0x2ACC);
    private static readonly Guid IndoorBikeDataCharUuid = BluetoothUuid(0x2AD2);
    private static readonly Guid ControlPointCharUuid = BluetoothUuid(0x2AD9);
    private static readonly Guid StatusCharUuid = BluetoothUuid(0x2ADA);

    private static readonly SemaphoreSlim ControlLock = new(1, 1);
    private static TaskCompletionSource<byte[]>? _pendingControlResponse;
    private static double _currentGradePercent;
    private static bool _ergMode;
    private static short _ergWatts = 150;

    private static async Task<int> Main(string[] args)
    {
        bool scanAll = args.Any(a => a.Equals("--all", StringComparison.OrdinalIgnoreCase));
        bool probeOnly = args.Any(a => a.Equals("--probe", StringComparison.OrdinalIgnoreCase));
        ulong? explicitAddress = ParseAddressArg(args);

        using var cts = new CancellationTokenSource();
        Console.CancelKeyPress += (_, e) =>
        {
            e.Cancel = true;
            cts.Cancel();
        };

        Console.WriteLine("=== Wahoo KICKR .NET 11 (CsWinRT 3.0) BLE FTMS Spike ===");

        if (scanAll)
        {
            await ScanAllDevicesAsync(TimeSpan.FromSeconds(10), cts.Token);
            return 0;
        }

        ulong targetAddress;
        string targetName;
        if (explicitAddress is { } addr)
        {
            targetAddress = addr;
            targetName = FormatMac(addr);
            Console.WriteLine($"Using explicit BLE address: {targetName}");
        }
        else
        {
            var found = await FindTrainerAsync(TimeSpan.FromSeconds(20), cts.Token);
            if (found is null)
            {
                Console.WriteLine("No FTMS / Wahoo KICKR device found within 20 seconds.");
                Console.WriteLine("Tip: Make sure the KICKR is powered on, not connected to another app, or run with --all to inspect nearby BLE devices.");
                return 1;
            }

            targetAddress = found.Address;
            targetName = string.IsNullOrWhiteSpace(found.Name) ? FormatMac(found.Address) : found.Name;
        }

        Console.WriteLine($"\nConnecting to {targetName} ({FormatMac(targetAddress)})...");

        using var device = await BluetoothLEDevice.FromBluetoothAddressAsync(targetAddress);
        if (device is null)
        {
            Console.WriteLine("ERROR: BluetoothLEDevice.FromBluetoothAddressAsync returned null.");
            Console.WriteLine("Tip: Ensure Windows Bluetooth is enabled and the device is advertising.");
            return 1;
        }

        device.ConnectionStatusChanged += (sender, _) =>
        {
            Console.WriteLine($"\n[BLE] ConnectionStatusChanged: {sender.ConnectionStatus}");
        };

        using var session = await GattSession.FromDeviceIdAsync(device.BluetoothDeviceId);
        session.MaintainConnection = true;
        Console.WriteLine($"[BLE] Connected (Name='{device.Name}', Status={device.ConnectionStatus}, MaintainConnection={session.MaintainConnection})");

        var servicesResult = await device.GetGattServicesForUuidAsync(FtmsServiceUuid, BluetoothCacheMode.Uncached);
        if (servicesResult.Status != GattCommunicationStatus.Success || servicesResult.Services.Count == 0)
        {
            Console.WriteLine($"ERROR: Could not find FTMS service 0x1826 (Status={servicesResult.Status}). Listing all services:");
            var allServices = await device.GetGattServicesAsync(BluetoothCacheMode.Uncached);
            foreach (var svc in allServices.Services)
            {
                Console.WriteLine($"  Service: {svc.Uuid}");
                svc.Dispose();
            }
            return 1;
        }

        using var ftmsService = servicesResult.Services[0];
        var charsResult = await ftmsService.GetCharacteristicsAsync(BluetoothCacheMode.Uncached);
        if (charsResult.Status != GattCommunicationStatus.Success)
        {
            Console.WriteLine($"ERROR: Failed to enumerate FTMS characteristics (Status={charsResult.Status}).");
            return 1;
        }

        Console.WriteLine("\nDiscovered FTMS (0x1826) characteristics:");
        GattCharacteristic? featureChar = null;
        GattCharacteristic? bikeDataChar = null;
        GattCharacteristic? controlPointChar = null;
        GattCharacteristic? statusChar = null;

        foreach (var ch in charsResult.Characteristics)
        {
            Console.WriteLine($"  {ch.Uuid}  [{DescribeChar(ch.Uuid)}]  Props={ch.CharacteristicProperties}");
            if (ch.Uuid == FeatureCharUuid) featureChar = ch;
            else if (ch.Uuid == IndoorBikeDataCharUuid) bikeDataChar = ch;
            else if (ch.Uuid == ControlPointCharUuid) controlPointChar = ch;
            else if (ch.Uuid == StatusCharUuid) statusChar = ch;
        }

        if (featureChar is not null)
        {
            var read = await featureChar.ReadValueAsync(BluetoothCacheMode.Uncached);
            if (read.Status == GattCommunicationStatus.Success)
            {
                byte[] featureBytes = ReadBufferBytes(read.Value);
                Console.WriteLine($"\n[0x2ACC] Features raw: {Convert.ToHexString(featureBytes)}");
                if (featureBytes.Length >= 8)
                {
                    uint machineFeatures = BinaryPrimitives.ReadUInt32LittleEndian(featureBytes.AsSpan(0, 4));
                    uint targetFeatures = BinaryPrimitives.ReadUInt32LittleEndian(featureBytes.AsSpan(4, 4));
                    Console.WriteLine($"  MachineFeatures=0x{machineFeatures:X8} (Cadence={(machineFeatures & (1u << 1)) != 0}, Power={(machineFeatures & (1u << 14)) != 0})");
                    Console.WriteLine($"  TargetFeatures =0x{targetFeatures:X8} (ERG={(targetFeatures & (1u << 3)) != 0}, Sim={(targetFeatures & (1u << 13)) != 0})");
                }
            }
        }

        if (controlPointChar is not null)
        {
            controlPointChar.ValueChanged += OnControlPointIndication;
            var cccdStatus = await controlPointChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                GattClientCharacteristicConfigurationDescriptorValue.Indicate);
            Console.WriteLine($"[0x2AD9] Subscribe Indicate: {cccdStatus}");
        }
        else
        {
            Console.WriteLine("WARNING: Control Point (0x2AD9) not found; resistance control disabled.");
        }

        if (statusChar is not null)
        {
            statusChar.ValueChanged += OnStatusNotification;
            var statusCccd = await statusChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                GattClientCharacteristicConfigurationDescriptorValue.Notify);
            Console.WriteLine($"[0x2ADA] Subscribe Notify:   {statusCccd}");
        }

        if (bikeDataChar is not null)
        {
            bikeDataChar.ValueChanged += OnIndoorBikeData;
            var dataCccd = await bikeDataChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                GattClientCharacteristicConfigurationDescriptorValue.Notify);
            Console.WriteLine($"[0x2AD2] Subscribe Notify:   {dataCccd}");
        }
        else
        {
            Console.WriteLine("ERROR: Indoor Bike Data (0x2AD2) characteristic not found!");
        }

        if (controlPointChar is not null)
        {
            Console.WriteLine("\nPerforming FTMS Control Point handshake...");
            await SendControlCommandAsync(controlPointChar, [0x00], "Request Control", cts.Token);
            await SendControlCommandAsync(controlPointChar, [0x07], "Start/Resume", cts.Token);
            await SendSimGradeAsync(controlPointChar, 0.0, cts.Token);
        }

        Console.WriteLine("\n=== LIVE TELEMETRY & CONTROLS ===");
        Console.WriteLine("  [Up / Down]    Grade +2.0% / -2.0%");
        Console.WriteLine("  [Right / Left] Grade +0.5% / -0.5%");
        Console.WriteLine("  [0]            Flat (0.0% grade)");
        Console.WriteLine("  [E]            Toggle ERG test (150W -> 200W -> Sim mode)");
        Console.WriteLine("  [Q / Ctrl+C]   Stop & disconnect\n");

        try
        {
            if (probeOnly)
            {
                Console.WriteLine("[Probe] Listening for 5 seconds of live 0x2AD2 telemetry...");
                await Task.Delay(TimeSpan.FromSeconds(5), cts.Token);
            }
            else
            {
                while (!cts.Token.IsCancellationRequested)
                {
                    if (Console.IsInputRedirected || !Console.KeyAvailable)
                    {
                        await Task.Delay(50, cts.Token);
                        continue;
                    }

                    var key = Console.ReadKey(intercept: true).Key;
                    if (key is ConsoleKey.Q or ConsoleKey.Escape)
                    {
                        break;
                    }

                    if (controlPointChar is null)
                    {
                        continue;
                    }

                    switch (key)
                    {
                        case ConsoleKey.UpArrow:
                            _ergMode = false;
                            await SendSimGradeAsync(controlPointChar, Math.Clamp(_currentGradePercent + 2.0, -10.0, 20.0), cts.Token);
                            break;
                        case ConsoleKey.DownArrow:
                            _ergMode = false;
                            await SendSimGradeAsync(controlPointChar, Math.Clamp(_currentGradePercent - 2.0, -10.0, 20.0), cts.Token);
                            break;
                        case ConsoleKey.RightArrow:
                            _ergMode = false;
                            await SendSimGradeAsync(controlPointChar, Math.Clamp(_currentGradePercent + 0.5, -10.0, 20.0), cts.Token);
                            break;
                        case ConsoleKey.LeftArrow:
                            _ergMode = false;
                            await SendSimGradeAsync(controlPointChar, Math.Clamp(_currentGradePercent - 0.5, -10.0, 20.0), cts.Token);
                            break;
                        case ConsoleKey.D0 or ConsoleKey.NumPad0:
                            _ergMode = false;
                            await SendSimGradeAsync(controlPointChar, 0.0, cts.Token);
                            break;
                        case ConsoleKey.E:
                            if (!_ergMode)
                            {
                                _ergMode = true;
                                _ergWatts = 150;
                                await SendErgPowerAsync(controlPointChar, _ergWatts, cts.Token);
                            }
                            else if (_ergWatts == 150)
                            {
                                _ergWatts = 200;
                                await SendErgPowerAsync(controlPointChar, _ergWatts, cts.Token);
                            }
                            else
                            {
                                _ergMode = false;
                                await SendSimGradeAsync(controlPointChar, _currentGradePercent, cts.Token);
                            }
                            break;
                    }
                }
            }
        }
        catch (OperationCanceledException)
        {
            // Normal exit via Ctrl+C
        }

        Console.WriteLine("\nCleaning up and disconnecting...");
        if (controlPointChar is not null)
        {
            try
            {
                await SendControlCommandAsync(controlPointChar, [0x08, 0x01], "Stop", CancellationToken.None);
                await controlPointChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                    GattClientCharacteristicConfigurationDescriptorValue.None);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[Cleanup] Control Point cleanup note: {ex.Message}");
            }
            controlPointChar.ValueChanged -= OnControlPointIndication;
        }

        if (bikeDataChar is not null)
        {
            bikeDataChar.ValueChanged -= OnIndoorBikeData;
            try
            {
                await bikeDataChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                    GattClientCharacteristicConfigurationDescriptorValue.None);
            }
            catch { }
        }

        if (statusChar is not null)
        {
            statusChar.ValueChanged -= OnStatusNotification;
            try
            {
                await statusChar.WriteClientCharacteristicConfigurationDescriptorAsync(
                    GattClientCharacteristicConfigurationDescriptorValue.None);
            }
            catch { }
        }

        session.MaintainConnection = false;
        Console.WriteLine("Disconnected cleanly.");
        return 0;
    }

    private static async Task ScanAllDevicesAsync(TimeSpan duration, CancellationToken ct)
    {
        Console.WriteLine($"Scanning ALL nearby BLE devices for {duration.TotalSeconds:0}s (Ctrl+C to stop)...\n");
        var seen = new ConcurrentDictionary<ulong, DiscoveredDevice>();
        var watcher = new BluetoothLEAdvertisementWatcher { ScanningMode = BluetoothLEScanningMode.Active };

        watcher.Received += (_, args) =>
        {
            var dev = seen.AddOrUpdate(
                args.BluetoothAddress,
                addr => new DiscoveredDevice(addr, args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids),
                (_, existing) => existing.Merge(args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids));

            if (dev.ShouldLog())
            {
                string uuids = dev.ServiceUuids.Count > 0
                    ? string.Join(", ", dev.ServiceUuids.Select(u => u.ToString()[4..8].ToUpperInvariant()))
                    : "-";
                string name = string.IsNullOrWhiteSpace(dev.Name) ? "(unnamed)" : dev.Name;
                string ftmsTag = dev.HasFtms ? " [FTMS 0x1826]" : "";
                Console.WriteLine($"  {FormatMac(dev.Address)}  RSSI={dev.Rssi,4} dBm  Name='{name}'  Services=[{uuids}]{ftmsTag}");
            }
        };

        watcher.Start();
        try
        {
            await Task.Delay(duration, ct);
        }
        catch (OperationCanceledException) { }
        finally
        {
            watcher.Stop();
        }
    }

    private static async Task<DiscoveredDevice?> FindTrainerAsync(TimeSpan timeout, CancellationToken ct)
    {
        Console.WriteLine($"Scanning for Wahoo KICKR / FTMS (0x1826) trainer (timeout {timeout.TotalSeconds:0}s)...");
        var seen = new ConcurrentDictionary<ulong, DiscoveredDevice>();
        var tcs = new TaskCompletionSource<DiscoveredDevice?>(TaskCreationOptions.RunContinuationsAsynchronously);

        var watcher = new BluetoothLEAdvertisementWatcher { ScanningMode = BluetoothLEScanningMode.Active };
        watcher.Received += (_, args) =>
        {
            var dev = seen.AddOrUpdate(
                args.BluetoothAddress,
                addr => new DiscoveredDevice(addr, args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids),
                (_, existing) => existing.Merge(args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids));

            bool nameMatches = !string.IsNullOrWhiteSpace(dev.Name) &&
                (dev.Name.Contains("KICKR", StringComparison.OrdinalIgnoreCase) ||
                 dev.Name.Contains("WAHOO", StringComparison.OrdinalIgnoreCase));

            if (dev.HasFtms || nameMatches)
            {
                Console.WriteLine($"  Found candidate: '{dev.Name}' ({FormatMac(dev.Address)}) RSSI={dev.Rssi} dBm FTMS={dev.HasFtms}");
                tcs.TrySetResult(dev);
            }
        };

        using var reg = ct.Register(() => tcs.TrySetResult(null));
        watcher.Start();
        try
        {
            var completed = await Task.WhenAny(tcs.Task, Task.Delay(timeout, ct));
            return completed == tcs.Task ? await tcs.Task : null;
        }
        catch (OperationCanceledException)
        {
            return null;
        }
        finally
        {
            watcher.Stop();
        }
    }

    private static void OnIndoorBikeData(GattCharacteristic sender, GattValueChangedEventArgs args)
    {
        byte[] data = ReadBufferBytes(args.CharacteristicValue);
        if (data.Length < 2)
        {
            return;
        }

        ReadOnlySpan<byte> span = data;
        ushort flags = BinaryPrimitives.ReadUInt16LittleEndian(span);
        int offset = 2;

        double? speedKmh = null;
        double? cadenceRpm = null;
        short? powerWatts = null;
        short? resistance = null;
        uint? distanceMeters = null;
        byte? heartRate = null;

        if ((flags & (1 << 0)) == 0 && offset + 2 <= span.Length)
        {
            speedKmh = BinaryPrimitives.ReadUInt16LittleEndian(span[offset..]) * 0.01;
            offset += 2;
        }

        if ((flags & (1 << 1)) != 0 && offset + 2 <= span.Length) offset += 2;

        if ((flags & (1 << 2)) != 0 && offset + 2 <= span.Length)
        {
            cadenceRpm = BinaryPrimitives.ReadUInt16LittleEndian(span[offset..]) * 0.5;
            offset += 2;
        }

        if ((flags & (1 << 3)) != 0 && offset + 2 <= span.Length) offset += 2;

        if ((flags & (1 << 4)) != 0 && offset + 3 <= span.Length)
        {
            distanceMeters = (uint)(span[offset] | (span[offset + 1] << 8) | (span[offset + 2] << 16));
            offset += 3;
        }

        if ((flags & (1 << 5)) != 0 && offset + 2 <= span.Length)
        {
            resistance = BinaryPrimitives.ReadInt16LittleEndian(span[offset..]);
            offset += 2;
        }

        if ((flags & (1 << 6)) != 0 && offset + 2 <= span.Length)
        {
            powerWatts = BinaryPrimitives.ReadInt16LittleEndian(span[offset..]);
            offset += 2;
        }

        if ((flags & (1 << 7)) != 0 && offset + 2 <= span.Length) offset += 2;
        if ((flags & (1 << 8)) != 0 && offset + 5 <= span.Length) offset += 5;

        if ((flags & (1 << 9)) != 0 && offset + 1 <= span.Length)
        {
            heartRate = span[offset];
        }

        string modeText = _ergMode ? $"ERG {_ergWatts}W" : $"Grade {_currentGradePercent:+0.0;-0.0;0.0}%";
        string pwr = powerWatts.HasValue ? $"{powerWatts.Value,4} W" : "   - W";
        string cad = cadenceRpm.HasValue ? $"{cadenceRpm.Value,5:0.0} rpm" : "    - rpm";
        string spd = speedKmh.HasValue ? $"{speedKmh.Value,5:0.0} km/h" : "    - km/h";
        string extra = "";
        if (resistance.HasValue) extra += $" Res={resistance.Value}";
        if (distanceMeters.HasValue) extra += $" Dist={distanceMeters.Value}m";
        if (heartRate.HasValue) extra += $" HR={heartRate.Value}";

        Console.WriteLine($"[{DateTime.Now:HH:mm:ss.fff}] {pwr} | {cad} | {spd} | {modeText,-12}{extra}  (raw: {Convert.ToHexString(data)})");
    }

    private static void OnControlPointIndication(GattCharacteristic sender, GattValueChangedEventArgs args)
    {
        byte[] data = ReadBufferBytes(args.CharacteristicValue);
        if (data.Length >= 3 && data[0] == 0x80)
        {
            string resultName = data[2] switch
            {
                0x01 => "Success",
                0x02 => "OpCodeNotSupported",
                0x03 => "InvalidParameter",
                0x04 => "OperationFailed",
                0x05 => "ControlNotPermitted",
                _ => $"Unknown(0x{data[2]:X2})"
            };
            Console.WriteLine($"[0x2AD9 <-] Response to Op=0x{data[1]:X2}: {resultName} (0x{data[2]:X2})");
        }
        else
        {
            Console.WriteLine($"[0x2AD9 <-] Raw indication: {Convert.ToHexString(data)}");
        }

        _pendingControlResponse?.TrySetResult(data);
    }

    private static void OnStatusNotification(GattCharacteristic sender, GattValueChangedEventArgs args)
    {
        byte[] data = ReadBufferBytes(args.CharacteristicValue);
        if (data.Length == 0) return;

        string desc = data[0] switch
        {
            0x01 => "Reset",
            0x02 => "Stopped or Paused by User",
            0x04 => "Started or Resumed by User",
            0x08 => "Target Power Changed",
            0x12 => "Indoor Bike Simulation Parameters Changed",
            0xFF => "Control Permission Lost!",
            _ => $"Status 0x{data[0]:X2}"
        };
        Console.WriteLine($"[0x2ADA <-] {desc} (raw: {Convert.ToHexString(data)})");
    }

    private static async Task SendSimGradeAsync(GattCharacteristic controlPoint, double gradePercent, CancellationToken ct)
    {
        _currentGradePercent = gradePercent;
        short windRaw = 0;
        short gradeRaw = (short)Math.Clamp(Math.Round(gradePercent * 100.0), short.MinValue, short.MaxValue);
        byte crrRaw = 40;
        byte cwRaw = 51;

        byte[] payload = new byte[7];
        payload[0] = 0x11;
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(1, 2), windRaw);
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(3, 2), gradeRaw);
        payload[5] = crrRaw;
        payload[6] = cwRaw;

        await SendControlCommandAsync(controlPoint, payload, $"Set Sim Grade={gradePercent:+0.0;-0.0;0.0}%", ct);
    }

    private static async Task SendErgPowerAsync(GattCharacteristic controlPoint, short watts, CancellationToken ct)
    {
        byte[] payload = new byte[3];
        payload[0] = 0x05;
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(1, 2), watts);

        await SendControlCommandAsync(controlPoint, payload, $"Set ERG Target={watts}W", ct);
    }

    private static async Task SendControlCommandAsync(GattCharacteristic controlPoint, byte[] payload, string label, CancellationToken ct)
    {
        await ControlLock.WaitAsync(ct);
        try
        {
            var tcs = new TaskCompletionSource<byte[]>(TaskCreationOptions.RunContinuationsAsynchronously);
            _pendingControlResponse = tcs;

            using var writer = new DataWriter();
            writer.WriteBytes(payload);
            IBuffer buffer = writer.DetachBuffer();

            Console.WriteLine($"[0x2AD9 ->] {label} ({Convert.ToHexString(payload)})");
            var writeResult = await controlPoint.WriteValueWithResultAsync(buffer, GattWriteOption.WriteWithResponse);
            if (writeResult.Status != GattCommunicationStatus.Success)
            {
                Console.WriteLine($"[0x2AD9 !!] Write failed: Status={writeResult.Status}, ProtocolError={writeResult.ProtocolError}");
                return;
            }

            var completed = await Task.WhenAny(tcs.Task, Task.Delay(TimeSpan.FromSeconds(5), ct));
            if (completed != tcs.Task)
            {
                Console.WriteLine($"[0x2AD9 !!] Timed out waiting for indication on '{label}'.");
            }
        }
        finally
        {
            _pendingControlResponse = null;
            ControlLock.Release();
        }
    }

    private static byte[] ReadBufferBytes(IBuffer buffer)
    {
        if (buffer.Length == 0) return [];
        byte[] bytes = new byte[buffer.Length];
        using var reader = DataReader.FromBuffer(buffer);
        reader.ReadBytes(bytes);
        return bytes;
    }

    private static Guid BluetoothUuid(ushort shortId) =>
        new(shortId, 0x0000, 0x1000, 0x80, 0x00, 0x00, 0x80, 0x5F, 0x9B, 0x34, 0xFB);

    private static string DescribeChar(Guid uuid)
    {
        if (uuid == FeatureCharUuid) return "0x2ACC Feature";
        if (uuid == IndoorBikeDataCharUuid) return "0x2AD2 Indoor Bike Data";
        if (uuid == ControlPointCharUuid) return "0x2AD9 Control Point";
        if (uuid == StatusCharUuid) return "0x2ADA Status";
        if (uuid == BluetoothUuid(0x2AD3)) return "0x2AD3 Training Status";
        if (uuid == BluetoothUuid(0x2AD5)) return "0x2AD5 Supported Inclination Range";
        if (uuid == BluetoothUuid(0x2AD6)) return "0x2AD6 Supported Resistance Range";
        if (uuid == BluetoothUuid(0x2AD8)) return "0x2AD8 Supported Power Range";
        return "Other";
    }

    private static string FormatMac(ulong address)
    {
        Span<byte> bytes = stackalloc byte[8];
        BinaryPrimitives.WriteUInt64BigEndian(bytes, address);
        return $"{bytes[2]:X2}:{bytes[3]:X2}:{bytes[4]:X2}:{bytes[5]:X2}:{bytes[6]:X2}:{bytes[7]:X2}";
    }

    private static ulong? ParseAddressArg(string[] args)
    {
        for (int i = 0; i < args.Length - 1; i++)
        {
            if (args[i].Equals("--address", StringComparison.OrdinalIgnoreCase))
            {
                string cleaned = args[i + 1].Replace(":", "", StringComparison.Ordinal).Replace("-", "", StringComparison.Ordinal);
                if (ulong.TryParse(cleaned, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out ulong value))
                {
                    return value;
                }
            }
        }
        return null;
    }

    private sealed class DiscoveredDevice
    {
        private bool _loggedOnce;
        private int _lastLoggedSignature;

        public ulong Address { get; }
        public string Name { get; private set; }
        public short Rssi { get; private set; }
        public HashSet<Guid> ServiceUuids { get; } = [];
        public bool HasFtms => ServiceUuids.Contains(FtmsServiceUuid);

        public DiscoveredDevice(ulong address, string name, short rssi, IList<Guid> uuids)
        {
            Address = address;
            Name = name;
            Rssi = rssi;
            foreach (var u in uuids) ServiceUuids.Add(u);
        }

        public DiscoveredDevice Merge(string name, short rssi, IList<Guid> uuids)
        {
            if (!string.IsNullOrWhiteSpace(name)) Name = name;
            Rssi = rssi;
            foreach (var u in uuids) ServiceUuids.Add(u);
            return this;
        }

        public bool ShouldLog()
        {
            int sig = HashCode.Combine(Name, ServiceUuids.Count);
            if (!_loggedOnce || sig != _lastLoggedSignature)
            {
                _loggedOnce = true;
                _lastLoggedSignature = sig;
                return true;
            }
            return false;
        }
    }
}
