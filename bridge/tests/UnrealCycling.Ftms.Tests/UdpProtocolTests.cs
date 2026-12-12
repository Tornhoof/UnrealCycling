using System;
using UnrealCycling.Ftms;
using Xunit;

namespace UnrealCycling.Ftms.Tests;

public sealed class UdpProtocolTests
{
    [Fact]
    public void TelemetryPacketRoundTripsExactly()
    {
        var original = new TelemetryPacket(
            TelemetryFields.Connected | TelemetryFields.HasPower | TelemetryFields.HasCadence | TelemetryFields.HasSpeed,
            TimestampSeconds: 123.456789,
            Sequence: 42,
            PowerWatts: 245.0f,
            CadenceRpm: 91.5f,
            TrainerSpeedKmh: 33.75f,
            HeartRateBpm: 158.0f,
            AppliedGradePercent: 6.5f);

        Span<byte> buffer = stackalloc byte[TelemetryPacket.SizeBytes];
        original.Write(buffer);

        bool ok = TelemetryPacket.TryRead(buffer, out TelemetryPacket decoded);

        Assert.True(ok);
        Assert.Equal(40, TelemetryPacket.SizeBytes);
        Assert.Equal(original, decoded);
    }

    [Fact]
    public void SimCommandPacketRoundTripsAndAppliesDefaultCoefficients()
    {
        var original = new SimCommandPacket(
            SimCommandMode.Simulation,
            Sequence: 7,
            GradePercent: 8.25f,
            WindSpeedMps: 1.5f,
            Crr: 0f,
            Cw: 0f,
            TargetPowerWatts: 0f);

        Span<byte> buffer = stackalloc byte[SimCommandPacket.SizeBytes];
        original.Write(buffer);

        bool ok = SimCommandPacket.TryRead(buffer, out SimCommandPacket decoded);

        Assert.True(ok);
        Assert.Equal(32, SimCommandPacket.SizeBytes);
        Assert.Equal(original, decoded);

        SimulationParameters sim = decoded.ToSimulationParameters();
        Assert.Equal(8.25, sim.GradePercent, precision: 2);
        Assert.Equal(1.5, sim.WindSpeedMps, precision: 2);
        Assert.Equal(SimulationParameters.DefaultCrr, sim.RollingResistanceCoefficient, precision: 4);
        Assert.Equal(SimulationParameters.DefaultCw, sim.WindResistanceCoefficient, precision: 2);
    }

    [Fact]
    public void RejectsInvalidMagicVersionOrMode()
    {
        byte[] bad = new byte[TelemetryPacket.SizeBytes];
        Assert.False(TelemetryPacket.TryRead(bad, out _));
        Assert.False(SimCommandPacket.TryRead(bad, out _));

        Span<byte> cmdBuf = stackalloc byte[SimCommandPacket.SizeBytes];
        new SimCommandPacket(SimCommandMode.Simulation, 1, 0f, 0f, 0f, 0f, 0f).Write(cmdBuf);
        cmdBuf[6] = 99; // invalid mode
        Assert.False(SimCommandPacket.TryRead(cmdBuf, out _));
    }
}
