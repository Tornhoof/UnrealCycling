using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Foundation;
using Windows.Storage.Streams;

namespace UnrealCycling.Bridge.Ble;

/// <summary>
/// Windows Runtime (CsWinRT 3.0) BLE GATT transport implementing <see cref="IFtmsTransport"/>.
/// </summary>
internal sealed class WinRtFtmsTransport : IFtmsTransport
{
    private readonly BluetoothLEDevice _device;
    private readonly GattSession _session;
    private readonly GattDeviceService _ftmsService;
    private readonly GattCharacteristic? _featureChar;
    private readonly GattCharacteristic? _powerRangeChar;
    private readonly GattCharacteristic? _bikeDataChar;
    private readonly GattCharacteristic? _controlPointChar;
    private readonly GattCharacteristic? _statusChar;
    private bool _subscribed;
    private bool _disposed;

    private WinRtFtmsTransport(
        BluetoothLEDevice device,
        GattSession session,
        GattDeviceService ftmsService,
        GattCharacteristic? featureChar,
        GattCharacteristic? powerRangeChar,
        GattCharacteristic? bikeDataChar,
        GattCharacteristic? controlPointChar,
        GattCharacteristic? statusChar,
        IReadOnlyList<string> discoveredCharacteristicDescriptions)
    {
        _device = device;
        _session = session;
        _ftmsService = ftmsService;
        _featureChar = featureChar;
        _powerRangeChar = powerRangeChar;
        _bikeDataChar = bikeDataChar;
        _controlPointChar = controlPointChar;
        _statusChar = statusChar;
        DiscoveredCharacteristics = discoveredCharacteristicDescriptions;

        _device.ConnectionStatusChanged += OnConnectionStatusChanged;
    }

    public string DeviceName => string.IsNullOrWhiteSpace(_device.Name)
        ? BleTrainerScanner.FormatMac(_device.BluetoothAddress)
        : _device.Name;

    public ulong BluetoothAddress => _device.BluetoothAddress;
    public bool IsConnected => !_disposed && _device.ConnectionStatus == BluetoothConnectionStatus.Connected;
    public IReadOnlyList<string> DiscoveredCharacteristics { get; }

    public event Action<byte[]>? IndoorBikeDataReceived;
    public event Action<byte[]>? ControlPointIndicationReceived;
    public event Action<byte[]>? StatusReceived;
    public event Action? ConnectionLost;

    public static async Task<WinRtFtmsTransport> ConnectAsync(ulong bluetoothAddress, CancellationToken cancellationToken)
    {
        BluetoothLEDevice? device = await BluetoothLEDevice.FromBluetoothAddressAsync(bluetoothAddress)
            .AsTask(cancellationToken)
            .ConfigureAwait(false);

        if (device is null)
        {
            throw new InvalidOperationException(
                $"Could not open BLE device at address {BleTrainerScanner.FormatMac(bluetoothAddress)}.");
        }

        GattSession? session = null;
        GattDeviceService? ftmsService = null;
        try
        {
            session = await GattSession.FromDeviceIdAsync(device.BluetoothDeviceId)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);
            session.MaintainConnection = true;

            GattDeviceServicesResult servicesResult = await device
                .GetGattServicesForUuidAsync(FtmsUuids.FitnessMachineService, BluetoothCacheMode.Uncached)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);

            if (servicesResult.Status != GattCommunicationStatus.Success || servicesResult.Services.Count == 0)
            {
                throw new InvalidOperationException(
                    $"FTMS service (0x1826) not available on '{device.Name}' (Status={servicesResult.Status}).");
            }

            ftmsService = servicesResult.Services[0];
            GattCharacteristicsResult charsResult = await ftmsService
                .GetCharacteristicsAsync(BluetoothCacheMode.Uncached)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);

            if (charsResult.Status != GattCommunicationStatus.Success)
            {
                throw new InvalidOperationException(
                    $"Failed to enumerate FTMS characteristics (Status={charsResult.Status}).");
            }

            GattCharacteristic? featureChar = null;
            GattCharacteristic? powerRangeChar = null;
            GattCharacteristic? bikeDataChar = null;
            GattCharacteristic? controlPointChar = null;
            GattCharacteristic? statusChar = null;
            var descriptions = new List<string>(charsResult.Characteristics.Count);

            foreach (GattCharacteristic ch in charsResult.Characteristics)
            {
                descriptions.Add($"{FtmsUuids.Describe(ch.Uuid)} ({ch.CharacteristicProperties})");
                if (ch.Uuid == FtmsUuids.FitnessMachineFeature) featureChar = ch;
                else if (ch.Uuid == FtmsUuids.SupportedPowerRange) powerRangeChar = ch;
                else if (ch.Uuid == FtmsUuids.IndoorBikeData) bikeDataChar = ch;
                else if (ch.Uuid == FtmsUuids.FitnessMachineControlPoint) controlPointChar = ch;
                else if (ch.Uuid == FtmsUuids.FitnessMachineStatus) statusChar = ch;
            }

            if (bikeDataChar is null)
            {
                throw new InvalidOperationException("FTMS Indoor Bike Data characteristic (0x2AD2) was not found.");
            }

            if (controlPointChar is null)
            {
                throw new InvalidOperationException("FTMS Control Point characteristic (0x2AD9) was not found.");
            }

            return new WinRtFtmsTransport(
                device,
                session,
                ftmsService,
                featureChar,
                powerRangeChar,
                bikeDataChar,
                controlPointChar,
                statusChar,
                descriptions);
        }
        catch
        {
            ftmsService?.Dispose();
            if (session is not null)
            {
                session.MaintainConnection = false;
                session.Dispose();
            }

            device.Dispose();
            throw;
        }
    }

    public async Task<byte[]?> ReadFeatureAsync(CancellationToken cancellationToken) =>
        await ReadCharacteristicAsync(_featureChar, cancellationToken).ConfigureAwait(false);

    public async Task<byte[]?> ReadSupportedPowerRangeAsync(CancellationToken cancellationToken) =>
        await ReadCharacteristicAsync(_powerRangeChar, cancellationToken).ConfigureAwait(false);

    public async Task SubscribeAsync(CancellationToken cancellationToken)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);

        // 1. Control Point Indications FIRST (required by FTMS before sending Request Control).
        if (_controlPointChar is not null)
        {
            _controlPointChar.ValueChanged += OnControlPointValueChanged;
            GattCommunicationStatus status = await _controlPointChar
                .WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.Indicate)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);

            if (status != GattCommunicationStatus.Success)
            {
                throw new InvalidOperationException($"Failed to subscribe to Control Point (0x2AD9) indications: {status}.");
            }
        }

        // 2. Fitness Machine Status notifications (optional on some trainers).
        if (_statusChar is not null)
        {
            _statusChar.ValueChanged += OnStatusValueChanged;
            await _statusChar
                .WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.Notify)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);
        }

        // 3. Indoor Bike Data notifications.
        if (_bikeDataChar is not null)
        {
            _bikeDataChar.ValueChanged += OnBikeDataValueChanged;
            GattCommunicationStatus status = await _bikeDataChar
                .WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.Notify)
                .AsTask(cancellationToken)
                .ConfigureAwait(false);

            if (status != GattCommunicationStatus.Success)
            {
                throw new InvalidOperationException($"Failed to subscribe to Indoor Bike Data (0x2AD2) notifications: {status}.");
            }
        }

        _subscribed = true;
    }

    public async Task<bool> WriteControlPointAsync(ReadOnlyMemory<byte> payload, CancellationToken cancellationToken)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (_controlPointChar is null)
        {
            return false;
        }

        using var writer = new DataWriter();
        writer.WriteBytes(payload.ToArray());
        IBuffer buffer = writer.DetachBuffer();

        GattWriteResult result = await _controlPointChar
            .WriteValueWithResultAsync(buffer, GattWriteOption.WriteWithResponse)
            .AsTask(cancellationToken)
            .ConfigureAwait(false);

        return result.Status == GattCommunicationStatus.Success;
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _device.ConnectionStatusChanged -= OnConnectionStatusChanged;

        if (_subscribed)
        {
            if (_bikeDataChar is not null)
            {
                _bikeDataChar.ValueChanged -= OnBikeDataValueChanged;
                await TryClearCccdAsync(_bikeDataChar).ConfigureAwait(false);
            }

            if (_statusChar is not null)
            {
                _statusChar.ValueChanged -= OnStatusValueChanged;
                await TryClearCccdAsync(_statusChar).ConfigureAwait(false);
            }

            if (_controlPointChar is not null)
            {
                _controlPointChar.ValueChanged -= OnControlPointValueChanged;
                await TryClearCccdAsync(_controlPointChar).ConfigureAwait(false);
            }
        }

        _session.MaintainConnection = false;
        _ftmsService.Dispose();
        _session.Dispose();
        _device.Dispose();
    }

    private static async Task<byte[]?> ReadCharacteristicAsync(
        GattCharacteristic? characteristic,
        CancellationToken cancellationToken)
    {
        if (characteristic is null)
        {
            return null;
        }

        GattReadResult result = await characteristic
            .ReadValueAsync(BluetoothCacheMode.Uncached)
            .AsTask(cancellationToken)
            .ConfigureAwait(false);

        return result.Status == GattCommunicationStatus.Success ? ReadBufferBytes(result.Value) : null;
    }

    private static async Task TryClearCccdAsync(GattCharacteristic characteristic)
    {
        try
        {
            await characteristic
                .WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.None)
                .AsTask()
                .ConfigureAwait(false);
        }
        catch
        {
            // Ignore GATT errors during teardown if link already dropped.
        }
    }

    private void OnBikeDataValueChanged(GattCharacteristic sender, GattValueChangedEventArgs args) =>
        IndoorBikeDataReceived?.Invoke(ReadBufferBytes(args.CharacteristicValue));

    private void OnControlPointValueChanged(GattCharacteristic sender, GattValueChangedEventArgs args) =>
        ControlPointIndicationReceived?.Invoke(ReadBufferBytes(args.CharacteristicValue));

    private void OnStatusValueChanged(GattCharacteristic sender, GattValueChangedEventArgs args) =>
        StatusReceived?.Invoke(ReadBufferBytes(args.CharacteristicValue));

    private void OnConnectionStatusChanged(BluetoothLEDevice sender, object args)
    {
        if (sender.ConnectionStatus == BluetoothConnectionStatus.Disconnected && !_disposed)
        {
            ConnectionLost?.Invoke();
        }
    }

    private static byte[] ReadBufferBytes(IBuffer buffer)
    {
        if (buffer.Length == 0)
        {
            return [];
        }

        byte[] bytes = new byte[buffer.Length];
        using DataReader reader = DataReader.FromBuffer(buffer);
        reader.ReadBytes(bytes);
        return bytes;
    }
}
