using System;
using System.Buffers.Binary;
using UnrealCycling.Ftms;
using Xunit;

namespace UnrealCycling.Ftms.Tests;

public sealed class ControlPointProtocolTests
{
    [Fact]
    public void BuildsSimulationParametersPacketWithExactScaling()
    {
        var sim = new SimulationParameters(
            WindSpeedMps: -2.5,
            GradePercent: 7.25,
            RollingResistanceCoefficient: 0.0040,
            WindResistanceCoefficient: 0.51);

        byte[] bytes = ControlPointProtocol.BuildSetSimulationParameters(sim);

        Assert.Equal(7, bytes.Length);
        Assert.Equal(0x11, bytes[0]);
        Assert.Equal((short)-2500, BinaryPrimitives.ReadInt16LittleEndian(bytes.AsSpan(1, 2)));
        Assert.Equal((short)725, BinaryPrimitives.ReadInt16LittleEndian(bytes.AsSpan(3, 2)));
        Assert.Equal((byte)40, bytes[5]);
        Assert.Equal((byte)51, bytes[6]);
    }

    [Fact]
    public void ClampsOutOfRangeSimulationParameters()
    {
        var extreme = new SimulationParameters(
            WindSpeedMps: 999.0,
            GradePercent: -500.0,
            RollingResistanceCoefficient: 1.0,
            WindResistanceCoefficient: 10.0);

        byte[] bytes = ControlPointProtocol.BuildSetSimulationParameters(extreme);

        Assert.Equal(short.MaxValue, BinaryPrimitives.ReadInt16LittleEndian(bytes.AsSpan(1, 2)));
        Assert.Equal((short)-20000, BinaryPrimitives.ReadInt16LittleEndian(bytes.AsSpan(3, 2)));
        Assert.Equal(byte.MaxValue, bytes[5]);
        Assert.Equal(byte.MaxValue, bytes[6]);
    }

    [Fact]
    public void BuildsTargetPowerAndSessionCommands()
    {
        byte[] erg = ControlPointProtocol.BuildSetTargetPower(235);
        Assert.Equal([0x05, 0xEB, 0x00], erg);

        Assert.Equal([0x00], ControlPointProtocol.BuildRequestControl());
        Assert.Equal([0x07], ControlPointProtocol.BuildStartOrResume());
        Assert.Equal([0x08, 0x01], ControlPointProtocol.BuildStopOrPause(pause: false));
        Assert.Equal([0x08, 0x02], ControlPointProtocol.BuildStopOrPause(pause: true));
    }

    [Fact]
    public void ParsesControlPointResponseIndication()
    {
        bool ok = ControlPointProtocol.TryParseResponse([0x80, 0x11, 0x01], out ControlPointResponse response);

        Assert.True(ok);
        Assert.Equal(ControlPointOpCode.SetIndoorBikeSimulationParameters, response.RequestOpCode);
        Assert.Equal(ControlPointResultCode.Success, response.ResultCode);
        Assert.True(response.IsSuccess);

        Assert.False(ControlPointProtocol.TryParseResponse([0x7F, 0x11, 0x01], out _));
        Assert.False(ControlPointProtocol.TryParseResponse([0x80, 0x11], out _));
    }
}
