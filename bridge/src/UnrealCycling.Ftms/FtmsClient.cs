using System;
using System.Threading;
using System.Threading.Tasks;

namespace UnrealCycling.Ftms;

/// <summary>
/// High-level FTMS client managing handshake, serialized Control Point commands,
/// coalesced simulation-parameter streaming, and control-loss recovery.
/// </summary>
public sealed class FtmsClient : IAsyncDisposable
{
    private readonly IFtmsTransport _transport;
    private readonly TimeSpan _commandTimeout;
    private readonly TimeSpan _simMinInterval;
    private readonly SemaphoreSlim _controlLock = new(1, 1);
    private readonly SemaphoreSlim _simSignal = new(0, 1);
    private readonly Lock _stateLock = new();

    private CancellationTokenSource? _backgroundCts;
    private Task? _simPumpTask;
    private TaskCompletionSource<ControlPointResponse>? _pendingResponse;
    private ControlPointOpCode _pendingOpCode;

    private SimulationParameters _desiredSim = SimulationParameters.Flat;
    private SimulationParameters? _lastSentSim;
    private bool _hasPendingSim;
    private bool _ergMode;
    private short _ergTargetWatts;
    private bool _disposed;

    public FtmsClient(
        IFtmsTransport transport,
        TimeSpan? commandTimeout = null,
        TimeSpan? simMinInterval = null)
    {
        _transport = transport ?? throw new ArgumentNullException(nameof(transport));
        _commandTimeout = commandTimeout ?? TimeSpan.FromSeconds(5);
        _simMinInterval = simMinInterval ?? TimeSpan.FromMilliseconds(150);

        _transport.IndoorBikeDataReceived += OnRawBikeData;
        _transport.ControlPointIndicationReceived += OnRawControlPointIndication;
        _transport.StatusReceived += OnRawStatus;
        _transport.ConnectionLost += OnTransportConnectionLost;
    }

    public FitnessMachineFeatures? Features { get; private set; }
    public SupportedPowerRange? PowerRange { get; private set; }
    public bool IsConnected => _transport.IsConnected;
    public bool IsErgMode
    {
        get { lock (_stateLock) { return _ergMode; } }
    }

    public short ErgTargetWatts
    {
        get { lock (_stateLock) { return _ergTargetWatts; } }
    }

    public SimulationParameters CurrentSimulationParameters
    {
        get { lock (_stateLock) { return _desiredSim; } }
    }

    public event Action<IndoorBikeData, byte[]>? TelemetryReceived;
    public event Action<FitnessMachineStatus>? StatusChanged;
    public event Action<ControlPointResponse>? ControlResponseReceived;
    public event Action? ConnectionLost;

    public async Task InitializeAsync(CancellationToken cancellationToken)
    {
        byte[]? featureBytes = await _transport.ReadFeatureAsync(cancellationToken).ConfigureAwait(false);
        if (featureBytes is not null && FitnessMachineFeatures.TryParse(featureBytes, out FitnessMachineFeatures features))
        {
            Features = features;
        }

        byte[]? powerRangeBytes = await _transport.ReadSupportedPowerRangeAsync(cancellationToken).ConfigureAwait(false);
        if (powerRangeBytes is not null && SupportedPowerRange.TryParse(powerRangeBytes, out SupportedPowerRange range))
        {
            PowerRange = range;
        }

        // Subscribe to Control Point Indications (0x2AD9) and Telemetry/Status Notifications BEFORE writing.
        await _transport.SubscribeAsync(cancellationToken).ConfigureAwait(false);

        await AcquireControlAndStartAsync(cancellationToken).ConfigureAwait(false);

        _backgroundCts = new CancellationTokenSource();
        _simPumpTask = Task.Run(() => RunSimulationPumpAsync(_backgroundCts.Token), CancellationToken.None);

        // Apply initial flat grade (0.0%) immediately.
        await SendSimulationParametersCoreAsync(SimulationParameters.Flat, cancellationToken).ConfigureAwait(false);
    }

    public void UpdateSimulationParameters(SimulationParameters parameters)
    {
        lock (_stateLock)
        {
            bool switchingFromErg = _ergMode;
            _ergMode = false;
            _desiredSim = parameters;

            if (!switchingFromErg && _lastSentSim is { } last && !parameters.IsSignificantlyDifferentFrom(last))
            {
                return;
            }

            _hasPendingSim = true;
        }

        SignalSimPump();
    }

    public async Task<ControlPointResponse?> SetTargetPowerAsync(short watts, CancellationToken cancellationToken)
    {
        lock (_stateLock)
        {
            _ergMode = true;
            _ergTargetWatts = watts;
            _hasPendingSim = false;
            _lastSentSim = null;
        }

        byte[] payload = ControlPointProtocol.BuildSetTargetPower(watts);
        return await SendCommandWithAutoReacquireAsync(payload, cancellationToken).ConfigureAwait(false);
    }

    public async Task<ControlPointResponse?> PauseAsync(CancellationToken cancellationToken) =>
        await SendCommandWithAutoReacquireAsync(ControlPointProtocol.BuildStopOrPause(pause: true), cancellationToken)
            .ConfigureAwait(false);

    public async Task<ControlPointResponse?> ResumeAsync(CancellationToken cancellationToken) =>
        await SendCommandWithAutoReacquireAsync(ControlPointProtocol.BuildStartOrResume(), cancellationToken)
            .ConfigureAwait(false);

    public async Task<ControlPointResponse?> StopAsync(CancellationToken cancellationToken) =>
        await SendCommandDirectAsync(ControlPointProtocol.BuildStopOrPause(pause: false), cancellationToken)
            .ConfigureAwait(false);

    public async ValueTask DisposeAsync()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;

        if (_backgroundCts is not null)
        {
            await _backgroundCts.CancelAsync().ConfigureAwait(false);
            if (_simPumpTask is not null)
            {
                try
                {
                    await _simPumpTask.ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    // Expected on shutdown.
                }
            }

            _backgroundCts.Dispose();
        }

        _transport.IndoorBikeDataReceived -= OnRawBikeData;
        _transport.ControlPointIndicationReceived -= OnRawControlPointIndication;
        _transport.StatusReceived -= OnRawStatus;
        _transport.ConnectionLost -= OnTransportConnectionLost;

        _controlLock.Dispose();
        _simSignal.Dispose();
    }

    private async Task AcquireControlAndStartAsync(CancellationToken cancellationToken)
    {
        ControlPointResponse? req = await SendCommandDirectAsync(
            ControlPointProtocol.BuildRequestControl(),
            cancellationToken).ConfigureAwait(false);

        if (req is null || !req.Value.IsSuccess)
        {
            throw new InvalidOperationException(
                $"FTMS Request Control (0x00) failed: {(req.HasValue ? req.Value.ResultCode.ToString() : "Timed out / Write failed")}.");
        }

        await SendCommandDirectAsync(ControlPointProtocol.BuildStartOrResume(), cancellationToken).ConfigureAwait(false);
    }

    private async Task RunSimulationPumpAsync(CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            await _simSignal.WaitAsync(cancellationToken).ConfigureAwait(false);

            SimulationParameters? toSend = null;
            lock (_stateLock)
            {
                if (_hasPendingSim && !_ergMode)
                {
                    toSend = _desiredSim;
                    _hasPendingSim = false;
                }
            }

            if (toSend is { } sim && _transport.IsConnected)
            {
                try
                {
                    await SendSimulationParametersCoreAsync(sim, cancellationToken).ConfigureAwait(false);
                }
                catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
                {
                    break;
                }
                catch
                {
                    // Transport errors are surfaced via ConnectionLost; keep pump alive until cancelled.
                }

                if (_simMinInterval > TimeSpan.Zero)
                {
                    await Task.Delay(_simMinInterval, cancellationToken).ConfigureAwait(false);
                }
            }
        }
    }

    private async Task SendSimulationParametersCoreAsync(SimulationParameters parameters, CancellationToken cancellationToken)
    {
        byte[] payload = ControlPointProtocol.BuildSetSimulationParameters(parameters);
        ControlPointResponse? response = await SendCommandWithAutoReacquireAsync(payload, cancellationToken)
            .ConfigureAwait(false);

        if (response is { IsSuccess: true })
        {
            lock (_stateLock)
            {
                _lastSentSim = parameters;
            }
        }
    }

    private async Task<ControlPointResponse?> SendCommandWithAutoReacquireAsync(
        byte[] payload,
        CancellationToken cancellationToken)
    {
        ControlPointResponse? response = await SendCommandDirectAsync(payload, cancellationToken).ConfigureAwait(false);
        if (response is { ResultCode: ControlPointResultCode.ControlNotPermitted })
        {
            ControlPointResponse? req = await SendCommandDirectAsync(
                ControlPointProtocol.BuildRequestControl(),
                cancellationToken).ConfigureAwait(false);

            if (req is { IsSuccess: true })
            {
                await SendCommandDirectAsync(ControlPointProtocol.BuildStartOrResume(), cancellationToken)
                    .ConfigureAwait(false);
                response = await SendCommandDirectAsync(payload, cancellationToken).ConfigureAwait(false);
            }
        }

        return response;
    }

    private async Task<ControlPointResponse?> SendCommandDirectAsync(byte[] payload, CancellationToken cancellationToken)
    {
        if (payload.Length == 0)
        {
            throw new ArgumentException("Control Point payload must not be empty.", nameof(payload));
        }

        await _controlLock.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            var tcs = new TaskCompletionSource<ControlPointResponse>(TaskCreationOptions.RunContinuationsAsynchronously);
            _pendingOpCode = (ControlPointOpCode)payload[0];
            _pendingResponse = tcs;

            bool wrote = await _transport.WriteControlPointAsync(payload, cancellationToken).ConfigureAwait(false);
            if (!wrote)
            {
                return null;
            }

            using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeoutCts.CancelAfter(_commandTimeout);

            try
            {
                return await tcs.Task.WaitAsync(timeoutCts.Token).ConfigureAwait(false);
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                return null;
            }
        }
        finally
        {
            _pendingResponse = null;
            _controlLock.Release();
        }
    }

    private void OnRawBikeData(byte[] raw)
    {
        if (IndoorBikeDataParser.TryParse(raw, out IndoorBikeData parsed))
        {
            TelemetryReceived?.Invoke(parsed, raw);
        }
    }

    private void OnRawControlPointIndication(byte[] raw)
    {
        if (!ControlPointProtocol.TryParseResponse(raw, out ControlPointResponse response))
        {
            return;
        }

        ControlResponseReceived?.Invoke(response);

        TaskCompletionSource<ControlPointResponse>? pending = _pendingResponse;
        if (pending is not null && response.RequestOpCode == _pendingOpCode)
        {
            pending.TrySetResult(response);
        }
    }

    private void OnRawStatus(byte[] raw)
    {
        if (!FitnessMachineStatus.TryParse(raw, out FitnessMachineStatus status))
        {
            return;
        }

        StatusChanged?.Invoke(status);

        if (status.Code == FitnessMachineStatusCode.ControlPermissionLost)
        {
            lock (_stateLock)
            {
                _lastSentSim = null;
                if (!_ergMode)
                {
                    _hasPendingSim = true;
                }
            }

            SignalSimPump();
        }
    }

    private void OnTransportConnectionLost() => ConnectionLost?.Invoke();

    private void SignalSimPump()
    {
        if (_disposed)
        {
            return;
        }

        try
        {
            _simSignal.Release();
        }
        catch (SemaphoreFullException)
        {
            // Already signaled; latest value is stored in _desiredSim.
        }
        catch (ObjectDisposedException)
        {
            // Disposing concurrently.
        }
    }
}
