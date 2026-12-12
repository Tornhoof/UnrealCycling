using System;
using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;
using Windows.Devices.Bluetooth.Advertisement;

namespace UnrealCycling.Bridge.Ble;

internal readonly record struct DiscoveredTrainer(
    ulong Address,
    string Name,
    short Rssi,
    bool AdvertisesFtms,
    IReadOnlyCollection<Guid> ServiceUuids);

internal static class BleTrainerScanner
{
    public static string FormatMac(ulong address)
    {
        Span<byte> bytes = stackalloc byte[8];
        BinaryPrimitives.WriteUInt64BigEndian(bytes, address);
        return $"{bytes[2]:X2}:{bytes[3]:X2}:{bytes[4]:X2}:{bytes[5]:X2}:{bytes[6]:X2}:{bytes[7]:X2}";
    }

    public static bool TryParseMac(string input, out ulong address)
    {
        string cleaned = input.Replace(":", "", StringComparison.Ordinal).Replace("-", "", StringComparison.Ordinal);
        return ulong.TryParse(cleaned, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out address);
    }

    public static async Task<IReadOnlyList<DiscoveredTrainer>> ScanAsync(
        TimeSpan duration,
        bool includeAllDevices,
        Action<DiscoveredTrainer>? onDiscovered,
        CancellationToken cancellationToken)
    {
        var seen = new ConcurrentDictionary<ulong, MutableDevice>();
        var watcher = new BluetoothLEAdvertisementWatcher { ScanningMode = BluetoothLEScanningMode.Active };

        watcher.Received += (_, args) =>
        {
            MutableDevice dev = seen.AddOrUpdate(
                args.BluetoothAddress,
                addr => new MutableDevice(addr, args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids),
                (_, existing) => existing.Merge(args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids));

            DiscoveredTrainer snapshot = dev.Snapshot();
            if (!includeAllDevices && !IsTrainerCandidate(snapshot, nameFilter: null))
            {
                return;
            }

            if (dev.ShouldReport())
            {
                onDiscovered?.Invoke(snapshot);
            }
        };

        watcher.Start();
        try
        {
            await Task.Delay(duration, cancellationToken).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            // Normal cancellation.
        }
        finally
        {
            watcher.Stop();
        }

        return seen.Values
            .Select(d => d.Snapshot())
            .Where(d => includeAllDevices || IsTrainerCandidate(d, nameFilter: null))
            .OrderByDescending(d => d.AdvertisesFtms)
            .ThenByDescending(d => d.Rssi)
            .ToList();
    }

    public static async Task<DiscoveredTrainer?> FindFirstTrainerAsync(
        TimeSpan timeout,
        string? nameFilter,
        CancellationToken cancellationToken)
    {
        var seen = new ConcurrentDictionary<ulong, MutableDevice>();
        var tcs = new TaskCompletionSource<DiscoveredTrainer?>(TaskCreationOptions.RunContinuationsAsynchronously);
        var watcher = new BluetoothLEAdvertisementWatcher { ScanningMode = BluetoothLEScanningMode.Active };

        watcher.Received += (_, args) =>
        {
            MutableDevice dev = seen.AddOrUpdate(
                args.BluetoothAddress,
                addr => new MutableDevice(addr, args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids),
                (_, existing) => existing.Merge(args.Advertisement.LocalName, args.RawSignalStrengthInDBm, args.Advertisement.ServiceUuids));

            DiscoveredTrainer snapshot = dev.Snapshot();
            if (IsTrainerCandidate(snapshot, nameFilter))
            {
                tcs.TrySetResult(snapshot);
            }
        };

        using CancellationTokenRegistration reg = cancellationToken.Register(() => tcs.TrySetResult(null));
        watcher.Start();
        try
        {
            Task completed = await Task.WhenAny(tcs.Task, Task.Delay(timeout, cancellationToken)).ConfigureAwait(false);
            return completed == tcs.Task ? await tcs.Task.ConfigureAwait(false) : null;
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

    private static bool IsTrainerCandidate(DiscoveredTrainer device, string? nameFilter)
    {
        if (!string.IsNullOrWhiteSpace(nameFilter))
        {
            return device.Name.Contains(nameFilter, StringComparison.OrdinalIgnoreCase);
        }

        if (device.AdvertisesFtms)
        {
            return true;
        }

        return !string.IsNullOrWhiteSpace(device.Name) &&
               (device.Name.Contains("KICKR", StringComparison.OrdinalIgnoreCase) ||
                device.Name.Contains("WAHOO", StringComparison.OrdinalIgnoreCase));
    }

    private sealed class MutableDevice
    {
        private readonly Lock _sync = new();
        private readonly HashSet<Guid> _serviceUuids = [];
        private string _name;
        private short _rssi;
        private bool _reportedOnce;
        private int _lastSignature;

        public ulong Address { get; }

        public MutableDevice(ulong address, string name, short rssi, IList<Guid> uuids)
        {
            Address = address;
            _name = name ?? string.Empty;
            _rssi = rssi;
            foreach (Guid u in uuids)
            {
                _serviceUuids.Add(u);
            }
        }

        public MutableDevice Merge(string name, short rssi, IList<Guid> uuids)
        {
            lock (_sync)
            {
                if (!string.IsNullOrWhiteSpace(name))
                {
                    _name = name;
                }

                _rssi = rssi;
                foreach (Guid u in uuids)
                {
                    _serviceUuids.Add(u);
                }
            }

            return this;
        }

        public DiscoveredTrainer Snapshot()
        {
            lock (_sync)
            {
                Guid[] uuids = _serviceUuids.ToArray();
                bool hasFtms = _serviceUuids.Contains(FtmsUuids.FitnessMachineService);
                return new DiscoveredTrainer(Address, _name, _rssi, hasFtms, uuids);
            }
        }

        public bool ShouldReport()
        {
            lock (_sync)
            {
                int sig = HashCode.Combine(_name, _serviceUuids.Count);
                if (!_reportedOnce || sig != _lastSignature)
                {
                    _reportedOnce = true;
                    _lastSignature = sig;
                    return true;
                }

                return false;
            }
        }
    }
}
