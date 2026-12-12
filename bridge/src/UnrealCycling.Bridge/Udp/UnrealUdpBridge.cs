using System;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;

namespace UnrealCycling.Bridge.Udp;

/// <summary>
/// Streams FTMS telemetry over local UDP (default :9000) to Unreal Engine and receives
/// simulation/ERG commands over local UDP (default :9001).
/// </summary>
internal sealed class UnrealUdpBridge : IAsyncDisposable
{
    private readonly IPEndPoint _targetEndPoint;
    private readonly UdpClient _txClient;
    private readonly UdpClient _rxClient;
    private readonly Stopwatch _clock = Stopwatch.StartNew();
    private readonly CancellationTokenSource _cts = new();
    private readonly Lock _telemetryLock = new();

    private FtmsClient? _client;
    private Task? _rxTask;
    private Task? _heartbeatTask;

    private uint _txSequence;
    private uint? _lastRxSequence;
    private long _packetsSent;
    private long _packetsReceived;
    private IndoorBikeData _lastBikeData;
    private bool _hasBikeData;
    private bool _disposed;

    public UnrealUdpBridge(string host, int txPort, int rxPort)
    {
        IPAddress ip = IPAddress.Parse(host);
        _targetEndPoint = new IPEndPoint(ip, txPort);
        _txClient = new UdpClient();
        _rxClient = new UdpClient(new IPEndPoint(ip, rxPort));
    }

    public long PacketsSent => Interlocked.Read(ref _packetsSent);
    public long PacketsReceived => Interlocked.Read(ref _packetsReceived);
    public event Action<SimCommandPacket>? CommandReceived;

    public void Start()
    {
        _rxTask = Task.Run(() => ReceiveLoopAsync(_cts.Token), CancellationToken.None);
        _heartbeatTask = Task.Run(() => HeartbeatLoopAsync(_cts.Token), CancellationToken.None);
    }

    public void AttachClient(FtmsClient? client)
    {
        lock (_telemetryLock)
        {
            if (_client is not null)
            {
                _client.TelemetryReceived -= OnTelemetryReceived;
            }

            _client = client;
            _hasBikeData = false;

            if (_client is not null)
            {
                _client.TelemetryReceived += OnTelemetryReceived;
            }
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        AttachClient(null);

        await _cts.CancelAsync().ConfigureAwait(false);
        _rxClient.Close();

        if (_rxTask is not null)
        {
            try { await _rxTask.ConfigureAwait(false); }
            catch (OperationCanceledException) { }
            catch (ObjectDisposedException) { }
            catch (SocketException) { }
        }

        if (_heartbeatTask is not null)
        {
            try { await _heartbeatTask.ConfigureAwait(false); }
            catch (OperationCanceledException) { }
        }

        _rxClient.Dispose();
        _txClient.Dispose();
        _cts.Dispose();
    }

    private void OnTelemetryReceived(IndoorBikeData data, byte[] raw)
    {
        FtmsClient? client;
        lock (_telemetryLock)
        {
            _lastBikeData = data;
            _hasBikeData = true;
            client = _client;
        }

        SendTelemetrySnapshot(client, data, hasData: true);
    }

    private async Task HeartbeatLoopAsync(CancellationToken cancellationToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(1));
        while (await timer.WaitForNextTickAsync(cancellationToken).ConfigureAwait(false))
        {
            FtmsClient? client;
            IndoorBikeData snapshot;
            bool hasData;
            lock (_telemetryLock)
            {
                client = _client;
                snapshot = _lastBikeData;
                hasData = _hasBikeData;
            }

            SendTelemetrySnapshot(client, snapshot, hasData);
        }
    }

    private void SendTelemetrySnapshot(FtmsClient? client, IndoorBikeData data, bool hasData)
    {
        if (_disposed)
        {
            return;
        }

        TelemetryFields flags = TelemetryFields.None;
        if (client is { IsConnected: true })
        {
            flags |= TelemetryFields.Connected;
        }

        if (client is { IsErgMode: true })
        {
            flags |= TelemetryFields.ErgMode;
        }

        if (hasData)
        {
            if (data.InstantaneousPowerWatts.HasValue) flags |= TelemetryFields.HasPower;
            if (data.InstantaneousCadenceRpm.HasValue) flags |= TelemetryFields.HasCadence;
            if (data.InstantaneousSpeedKmh.HasValue) flags |= TelemetryFields.HasSpeed;
            if (data.HeartRateBpm.HasValue) flags |= TelemetryFields.HasHeartRate;
        }

        float appliedGrade = client is not null ? (float)client.CurrentSimulationParameters.GradePercent : 0f;
        uint seq = Interlocked.Increment(ref _txSequence);

        var packet = new TelemetryPacket(
            flags,
            _clock.Elapsed.TotalSeconds,
            seq,
            hasData ? data.InstantaneousPowerWatts ?? 0f : 0f,
            hasData ? (float)(data.InstantaneousCadenceRpm ?? 0.0) : 0f,
            hasData ? (float)(data.InstantaneousSpeedKmh ?? 0.0) : 0f,
            hasData ? data.HeartRateBpm ?? 0f : 0f,
            appliedGrade);

        byte[] buffer = new byte[TelemetryPacket.SizeBytes];
        packet.Write(buffer);

        try
        {
            _txClient.Send(buffer, buffer.Length, _targetEndPoint);
            Interlocked.Increment(ref _packetsSent);
        }
        catch (SocketException)
        {
            // Ignore ICMP port-unreachable when Unreal isn't listening yet.
        }
        catch (ObjectDisposedException)
        {
            // Shutting down.
        }
    }

    private async Task ReceiveLoopAsync(CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            UdpReceiveResult result = await _rxClient.ReceiveAsync(cancellationToken).ConfigureAwait(false);
            if (!SimCommandPacket.TryRead(result.Buffer, out SimCommandPacket command))
            {
                continue;
            }

            // Accept sequence 0 (fresh sender restart) or monotonically newer sequences.
            if (command.Sequence != 0 && _lastRxSequence is { } last && command.Sequence <= last)
            {
                continue;
            }

            _lastRxSequence = command.Sequence;
            Interlocked.Increment(ref _packetsReceived);
            CommandReceived?.Invoke(command);

            FtmsClient? client;
            lock (_telemetryLock)
            {
                client = _client;
            }

            if (client is null || !client.IsConnected)
            {
                continue;
            }

            try
            {
                switch (command.Mode)
                {
                    case SimCommandMode.Simulation:
                        client.UpdateSimulationParameters(command.ToSimulationParameters());
                        break;
                    case SimCommandMode.ErgPower:
                        short watts = (short)Math.Clamp(Math.Round(command.TargetPowerWatts), 0, 2000);
                        await client.SetTargetPowerAsync(watts, cancellationToken).ConfigureAwait(false);
                        break;
                    case SimCommandMode.Pause:
                        await client.PauseAsync(cancellationToken).ConfigureAwait(false);
                        break;
                    case SimCommandMode.Resume:
                        await client.ResumeAsync(cancellationToken).ConfigureAwait(false);
                        break;
                }
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                break;
            }
            catch
            {
                // Keep receiving commands even if a single write fails.
            }
        }
    }
}
