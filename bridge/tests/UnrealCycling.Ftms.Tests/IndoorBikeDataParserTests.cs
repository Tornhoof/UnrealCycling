using System;
using System.Buffers.Binary;
using UnrealCycling.Ftms;
using Xunit;

namespace UnrealCycling.Ftms.Tests;

public sealed class IndoorBikeDataParserTests
{
    [Fact]
    public void ParsesRealWahooKickrIdleFrame()
    {
        // Real packet captured from Wahoo KICKR 76DE: Flags=0x0044 (Speed + Cadence + Power)
        byte[] raw = Convert.FromHexString("4400000000000000");

        bool ok = IndoorBikeDataParser.TryParse(raw, out IndoorBikeData data);

        Assert.True(ok);
        Assert.Equal((ushort)0x0044, data.Flags);
        Assert.Equal(0.0, data.InstantaneousSpeedKmh);
        Assert.Equal(0.0, data.InstantaneousCadenceRpm);
        Assert.Equal((short)0, data.InstantaneousPowerWatts);
        Assert.Null(data.HeartRateBpm);
        Assert.Null(data.TotalDistanceMeters);
    }

    [Fact]
    public void ParsesSpeedCadenceAndPowerWithCorrectScaling()
    {
        byte[] raw = new byte[8];
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(0, 2), 0x0044); // Speed (bit 0 = 0), Cadence (bit 2), Power (bit 6)
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(2, 2), 3425);   // 34.25 km/h
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(4, 2), 183);    // 91.5 rpm
        BinaryPrimitives.WriteInt16LittleEndian(raw.AsSpan(6, 2), 265);     // 265 W

        bool ok = IndoorBikeDataParser.TryParse(raw, out IndoorBikeData data);

        Assert.True(ok);
        Assert.Equal(34.25, data.InstantaneousSpeedKmh!.Value, precision: 2);
        Assert.Equal(91.5, data.InstantaneousCadenceRpm!.Value, precision: 2);
        Assert.Equal((short)265, data.InstantaneousPowerWatts);
    }

    [Fact]
    public void RespectsInvertedMoreDataBitWhenSpeedIsOmitted()
    {
        // Bit 0 = 1 => Instantaneous Speed is NOT present; Bit 6 = 1 => Power IS present
        byte[] raw = new byte[4];
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(0, 2), 0x0041);
        BinaryPrimitives.WriteInt16LittleEndian(raw.AsSpan(2, 2), 175);

        bool ok = IndoorBikeDataParser.TryParse(raw, out IndoorBikeData data);

        Assert.True(ok);
        Assert.Null(data.InstantaneousSpeedKmh);
        Assert.Equal((short)175, data.InstantaneousPowerWatts);
    }

    [Fact]
    public void ParsesDistanceResistancePowerEnergyAndHeartRate()
    {
        // Flags: Speed (bit0=0), Distance (bit4), Resistance (bit5), Power (bit6), Energy (bit8), HR (bit9)
        ushort flags = (1 << 4) | (1 << 5) | (1 << 6) | (1 << 8) | (1 << 9);
        byte[] raw = new byte[2 + 2 + 3 + 2 + 2 + 5 + 1];
        int offset = 0;
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(offset, 2), flags); offset += 2;
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(offset, 2), 2800); offset += 2; // 28.00 km/h
        // 24-bit distance: 0x010203 = 66051 m
        raw[offset++] = 0x03;
        raw[offset++] = 0x02;
        raw[offset++] = 0x01;
        BinaryPrimitives.WriteInt16LittleEndian(raw.AsSpan(offset, 2), 45); offset += 2;    // Resistance
        BinaryPrimitives.WriteInt16LittleEndian(raw.AsSpan(offset, 2), 210); offset += 2;   // Power
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(offset, 2), 350); offset += 2;  // Total kcal
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(offset, 2), 600); offset += 2;  // kcal/hr
        raw[offset++] = 10;                                                                  // kcal/min
        raw[offset] = 152;                                                                   // HR bpm

        bool ok = IndoorBikeDataParser.TryParse(raw, out IndoorBikeData data);

        Assert.True(ok);
        Assert.Equal(28.0, data.InstantaneousSpeedKmh!.Value, precision: 2);
        Assert.Equal((uint)66051, data.TotalDistanceMeters);
        Assert.Equal((short)45, data.ResistanceLevel);
        Assert.Equal((short)210, data.InstantaneousPowerWatts);
        Assert.Equal((ushort)350, data.TotalEnergyKcal);
        Assert.Equal((byte)152, data.HeartRateBpm);
    }

    [Fact]
    public void RejectsTooShortBufferAndHandlesTruncatedOptionalFieldsSafely()
    {
        Assert.False(IndoorBikeDataParser.TryParse([0x44], out _));

        // Claims speed + cadence + power, but only includes flags + speed
        byte[] truncated = [0x44, 0x00, 0xE8, 0x03];
        bool ok = IndoorBikeDataParser.TryParse(truncated, out IndoorBikeData data);

        Assert.True(ok);
        Assert.Equal(10.0, data.InstantaneousSpeedKmh!.Value, precision: 2);
        Assert.Null(data.InstantaneousCadenceRpm);
        Assert.Null(data.InstantaneousPowerWatts);
    }

    [Fact]
    public void ParsesRealWahooKickrFeaturesBytes()
    {
        byte[] raw = Convert.FromHexString("034000000C600000");

        bool ok = FitnessMachineFeatures.TryParse(raw, out FitnessMachineFeatures features);

        Assert.True(ok);
        Assert.True(features.SupportsCadence);
        Assert.True(features.SupportsPower);
        Assert.True(features.SupportsErgPower);
        Assert.True(features.SupportsSimulation);
    }
}
