using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;
using Xunit;

namespace UnrealCycling.Ftms.Tests;

public sealed class FtmsClientTests
{
    [Fact]
    public async Task InitializeSubscribesBeforeHandshakeAndSendsFlatSim()
    {
        var transport = new FakeFtmsTransport();
        await using var client = new FtmsClient(transport, simMinInterval: TimeSpan.FromMilliseconds(10));

        await client.InitializeAsync(CancellationToken.None);

        Assert.True(transport.SubscribedBeforeFirstWrite);
        Assert.Equal(3, transport.WrittenPayloads.Count);
        Assert.Equal((byte)ControlPointOpCode.RequestControl, transport.WrittenPayloads[0][0]);
        Assert.Equal((byte)ControlPointOpCode.StartOrResume, transport.WrittenPayloads[1][0]);
        Assert.Equal((byte)ControlPointOpCode.SetIndoorBikeSimulationParameters, transport.WrittenPayloads[2][0]);
        Assert.NotNull(client.Features);
        Assert.True(client.Features!.Value.SupportsSimulation);
    }

    [Fact]
    public async Task CoalescesRapidSimulationUpdatesAndSkipsUnchangedGrades()
    {
        var transport = new FakeFtmsTransport();
        await using var client = new FtmsClient(transport, simMinInterval: TimeSpan.FromMilliseconds(30));
        await client.InitializeAsync(CancellationToken.None);

        int baselineCount = transport.WrittenPayloads.Count;

        // Burst of 50 rapid updates simulating Unreal's 60 Hz tick
        for (int i = 1; i <= 50; i++)
        {
            client.UpdateSimulationParameters(new SimulationParameters(0.0, i * 0.1));
        }

        await Task.Delay(120);

        int simWrites = transport.WrittenPayloads.Skip(baselineCount)
            .Count(p => p[0] == (byte)ControlPointOpCode.SetIndoorBikeSimulationParameters);

        Assert.InRange(simWrites, 1, 3);
        Assert.Equal(5.0, client.CurrentSimulationParameters.GradePercent, precision: 2);

        // Tiny delta (< 0.05%) should be ignored
        int countAfterBurst = transport.WrittenPayloads.Count;
        client.UpdateSimulationParameters(new SimulationParameters(0.0, 5.01));
        await Task.Delay(80);
        Assert.Equal(countAfterBurst, transport.WrittenPayloads.Count);
    }

    [Fact]
    public async Task ReacquiresControlAutomaticallyWhenControlNotPermitted()
    {
        var transport = new FakeFtmsTransport();
        await using var client = new FtmsClient(transport, simMinInterval: TimeSpan.FromMilliseconds(10));
        await client.InitializeAsync(CancellationToken.None);

        transport.FailNextCommandWithControlNotPermitted = true;

        ControlPointResponse? response = await client.SetTargetPowerAsync(200, CancellationToken.None);

        Assert.NotNull(response);
        Assert.True(response!.Value.IsSuccess);
        Assert.True(client.IsErgMode);
        Assert.Equal((short)200, client.ErgTargetWatts);

        // Expect: SetTargetPower (rejected 0x05) -> RequestControl -> StartOrResume -> SetTargetPower (success)
        byte[] lastFourOps = transport.WrittenPayloads.TakeLast(4).Select(p => p[0]).ToArray();
        Assert.Equal(
            [
                (byte)ControlPointOpCode.SetTargetPower,
                (byte)ControlPointOpCode.RequestControl,
                (byte)ControlPointOpCode.StartOrResume,
                (byte)ControlPointOpCode.SetTargetPower
            ],
            lastFourOps);
    }

    private sealed class FakeFtmsTransport : IFtmsTransport
    {
        private bool _subscribed;

        public string DeviceName => "Fake KICKR";
        public ulong BluetoothAddress => 0x112233445566;
        public bool IsConnected => true;
        public bool SubscribedBeforeFirstWrite { get; private set; } = true;
        public bool FailNextCommandWithControlNotPermitted { get; set; }
        public List<byte[]> WrittenPayloads { get; } = [];

        public event Action<byte[]>? IndoorBikeDataReceived;
        public event Action<byte[]>? ControlPointIndicationReceived;
        public event Action<byte[]>? StatusReceived;
        public event Action? ConnectionLost;

        public Task<byte[]?> ReadFeatureAsync(CancellationToken cancellationToken) =>
            Task.FromResult<byte[]?>([0x03, 0x40, 0x00, 0x00, 0x0C, 0x60, 0x00, 0x00]);

        public Task<byte[]?> ReadSupportedPowerRangeAsync(CancellationToken cancellationToken) =>
            Task.FromResult<byte[]?>(null);

        public Task SubscribeAsync(CancellationToken cancellationToken)
        {
            _subscribed = true;
            return Task.CompletedTask;
        }

        public Task<bool> WriteControlPointAsync(ReadOnlyMemory<byte> payload, CancellationToken cancellationToken)
        {
            if (!_subscribed)
            {
                SubscribedBeforeFirstWrite = false;
            }

            byte[] copy = payload.ToArray();
            WrittenPayloads.Add(copy);

            byte op = copy[0];
            ControlPointResultCode result = ControlPointResultCode.Success;
            if (FailNextCommandWithControlNotPermitted && op != (byte)ControlPointOpCode.RequestControl)
            {
                FailNextCommandWithControlNotPermitted = false;
                result = ControlPointResultCode.ControlNotPermitted;
            }

            byte[] indication = [(byte)ControlPointOpCode.ResponseCode, op, (byte)result];
            ControlPointIndicationReceived?.Invoke(indication);
            return Task.FromResult(true);
        }

        public ValueTask DisposeAsync()
        {
            _ = IndoorBikeDataReceived;
            _ = StatusReceived;
            _ = ConnectionLost;
            return ValueTask.CompletedTask;
        }
    }
}
