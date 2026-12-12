using System;
using System.Buffers.Binary;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;

namespace UnrealCycling.Bridge.Simulation;

/// <summary>
/// In-memory synthetic FTMS trainer for testing the bridge + UDP pipeline without physical hardware.
/// </summary>
internal sealed class MockTrainerTransport : IFtmsTransport
{
    private readonly CancellationTokenSource _cts = new();
    private Task? _telemetryLoop;
    private double _gradePercent;
    private bool _ergMode;
    private short _ergWatts = 180;
    private bool _paused;
    private bool _disposed;

    public string DeviceName => "Mock Wahoo KICKR (Sim)";
    public ulong BluetoothAddress => 0x0000_DEADBEEF_0001;
    public bool IsConnected => !_disposed;

    public event Action<byte[]>? IndoorBikeDataReceived;
    public event Action<byte[]>? ControlPointIndicationReceived;
    public event Action<byte[]>? StatusReceived;
    public event Action? ConnectionLost;

    public Task<byte[]?> ReadFeatureAsync(CancellationToken cancellationToken)
    {
        // Matches real Wahoo KICKR 0x2ACC bytes: 034000000C600000
        byte[] features = [0x03, 0x40, 0x00, 0x00, 0x0C, 0x60, 0x00, 0x00];
        return Task.FromResult<byte[]?>(features);
    }

    public Task<byte[]?> ReadSupportedPowerRangeAsync(CancellationToken cancellationToken)
    {
        byte[] range = new byte[6];
        BinaryPrimitives.WriteInt16LittleEndian(range.AsSpan(0, 2), 0);
        BinaryPrimitives.WriteInt16LittleEndian(range.AsSpan(2, 2), 2000);
        BinaryPrimitives.WriteUInt16LittleEndian(range.AsSpan(4, 2), 1);
        return Task.FromResult<byte[]?>(range);
    }

    public Task SubscribeAsync(CancellationToken cancellationToken)
    {
        _telemetryLoop = Task.Run(() => EmitLoopAsync(_cts.Token), CancellationToken.None);
        return Task.CompletedTask;
    }

    public Task<bool> WriteControlPointAsync(ReadOnlyMemory<byte> payload, CancellationToken cancellationToken)
    {
        ReadOnlySpan<byte> span = payload.Span;
        if (span.Length == 0)
        {
            return Task.FromResult(false);
        }

        byte op = span[0];
        switch ((ControlPointOpCode)op)
        {
            case ControlPointOpCode.SetIndoorBikeSimulationParameters when span.Length >= 7:
                _ergMode = false;
                _gradePercent = BinaryPrimitives.ReadInt16LittleEndian(span.Slice(3, 2)) * 0.01;
                StatusReceived?.Invoke([(byte)FitnessMachineStatusCode.IndoorBikeSimulationParametersChanged]);
                break;
            case ControlPointOpCode.SetTargetPower when span.Length >= 3:
                _ergMode = true;
                _ergWatts = BinaryPrimitives.ReadInt16LittleEndian(span.Slice(1, 2));
                StatusReceived?.Invoke([(byte)FitnessMachineStatusCode.TargetPowerChanged]);
                break;
            case ControlPointOpCode.StopOrPause when span.Length >= 2:
                _paused = true;
                StatusReceived?.Invoke([(byte)FitnessMachineStatusCode.StoppedOrPausedByUser]);
                break;
            case ControlPointOpCode.StartOrResume:
                _paused = false;
                StatusReceived?.Invoke([(byte)FitnessMachineStatusCode.StartedOrResumedByUser]);
                break;
        }

        byte[] indication = [(byte)ControlPointOpCode.ResponseCode, op, (byte)ControlPointResultCode.Success];
        Task.Run(() => ControlPointIndicationReceived?.Invoke(indication), CancellationToken.None);
        return Task.FromResult(true);
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        await _cts.CancelAsync().ConfigureAwait(false);
        if (_telemetryLoop is not null)
        {
            try { await _telemetryLoop.ConfigureAwait(false); }
            catch (OperationCanceledException) { }
        }

        _cts.Dispose();
        ConnectionLost?.Invoke();
    }

    private async Task EmitLoopAsync(CancellationToken cancellationToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMilliseconds(500));
        double phase = 0.0;
        while (await timer.WaitForNextTickAsync(cancellationToken).ConfigureAwait(false))
        {
            phase += 0.35;

            short watts;
            double cadenceRpm;
            double speedKmh;
            if (_paused)
            {
                watts = 0;
                cadenceRpm = 0.0;
                speedKmh = 0.0;
            }
            else
            {
                double wobble = Math.Sin(phase) * 6.0;
                watts = _ergMode
                    ? (short)Math.Clamp(Math.Round(_ergWatts + wobble * 0.5), 0, 2000)
                    : (short)Math.Clamp(Math.Round(190.0 + _gradePercent * 14.0 + wobble), 40, 1200);
                cadenceRpm = Math.Clamp(88.0 - _gradePercent * 1.4 + Math.Cos(phase) * 2.0, 50.0, 115.0);
                speedKmh = Math.Clamp(32.0 - _gradePercent * 2.1 + wobble * 0.1, 6.0, 65.0);
            }

            // Real Wahoo KICKR 0x2AD2 layout: Flags = 0x0044 (Speed + Cadence + Power), 8 bytes.
            byte[] frame = new byte[8];
            BinaryPrimitives.WriteUInt16LittleEndian(frame.AsSpan(0, 2), 0x0044);
            BinaryPrimitives.WriteUInt16LittleEndian(frame.AsSpan(2, 2), (ushort)Math.Round(speedKmh * 100.0));
            BinaryPrimitives.WriteUInt16LittleEndian(frame.AsSpan(4, 2), (ushort)Math.Round(cadenceRpm * 2.0));
            BinaryPrimitives.WriteInt16LittleEndian(frame.AsSpan(6, 2), watts);

            IndoorBikeDataReceived?.Invoke(frame);
        }
    }
}
