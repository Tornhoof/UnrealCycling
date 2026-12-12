using System;
using System.Threading;
using System.Threading.Tasks;

namespace UnrealCycling.Ftms;

/// <summary>
/// Abstraction over the underlying BLE GATT transport for testability.
/// </summary>
public interface IFtmsTransport : IAsyncDisposable
{
    string DeviceName { get; }
    ulong BluetoothAddress { get; }
    bool IsConnected { get; }

    event Action<byte[]>? IndoorBikeDataReceived;
    event Action<byte[]>? ControlPointIndicationReceived;
    event Action<byte[]>? StatusReceived;
    event Action? ConnectionLost;

    Task<byte[]?> ReadFeatureAsync(CancellationToken cancellationToken);
    Task<byte[]?> ReadSupportedPowerRangeAsync(CancellationToken cancellationToken);
    Task SubscribeAsync(CancellationToken cancellationToken);
    Task<bool> WriteControlPointAsync(ReadOnlyMemory<byte> payload, CancellationToken cancellationToken);
}
