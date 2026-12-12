using System;
using System.Buffers.Binary;

namespace UnrealCycling.Ftms;

/// <summary>
/// Parsed FTMS Indoor Bike Data (characteristic 0x2AD2).
/// </summary>
public readonly record struct IndoorBikeData(
    ushort Flags,
    double? InstantaneousSpeedKmh,
    double? AverageSpeedKmh,
    double? InstantaneousCadenceRpm,
    double? AverageCadenceRpm,
    uint? TotalDistanceMeters,
    short? ResistanceLevel,
    short? InstantaneousPowerWatts,
    short? AveragePowerWatts,
    ushort? TotalEnergyKcal,
    byte? HeartRateBpm,
    double? MetabolicEquivalent,
    ushort? ElapsedTimeSeconds,
    ushort? RemainingTimeSeconds);

public static class IndoorBikeDataParser
{
    public static bool TryParse(ReadOnlySpan<byte> data, out IndoorBikeData result)
    {
        if (data.Length < 2)
        {
            result = default;
            return false;
        }

        ushort flags = BinaryPrimitives.ReadUInt16LittleEndian(data);
        int offset = 2;

        double? instantaneousSpeedKmh = null;
        double? averageSpeedKmh = null;
        double? instantaneousCadenceRpm = null;
        double? averageCadenceRpm = null;
        uint? totalDistanceMeters = null;
        short? resistanceLevel = null;
        short? instantaneousPowerWatts = null;
        short? averagePowerWatts = null;
        ushort? totalEnergyKcal = null;
        byte? heartRateBpm = null;
        double? metabolicEquivalent = null;
        ushort? elapsedTimeSeconds = null;
        ushort? remainingTimeSeconds = null;

        // Bit 0 (More Data) is inverted per FTMS spec: 0 => Instantaneous Speed IS present.
        if ((flags & (1 << 0)) == 0 && offset + 2 <= data.Length)
        {
            instantaneousSpeedKmh = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]) * 0.01;
            offset += 2;
        }

        // Bit 1: Average Speed (uint16, 0.01 km/h)
        if ((flags & (1 << 1)) != 0 && offset + 2 <= data.Length)
        {
            averageSpeedKmh = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]) * 0.01;
            offset += 2;
        }

        // Bit 2: Instantaneous Cadence (uint16, 0.5 rpm)
        if ((flags & (1 << 2)) != 0 && offset + 2 <= data.Length)
        {
            instantaneousCadenceRpm = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]) * 0.5;
            offset += 2;
        }

        // Bit 3: Average Cadence (uint16, 0.5 rpm)
        if ((flags & (1 << 3)) != 0 && offset + 2 <= data.Length)
        {
            averageCadenceRpm = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]) * 0.5;
            offset += 2;
        }

        // Bit 4: Total Distance (uint24 LE, 1 m)
        if ((flags & (1 << 4)) != 0 && offset + 3 <= data.Length)
        {
            totalDistanceMeters = (uint)(data[offset] | (data[offset + 1] << 8) | (data[offset + 2] << 16));
            offset += 3;
        }

        // Bit 5: Resistance Level (sint16, unitless)
        if ((flags & (1 << 5)) != 0 && offset + 2 <= data.Length)
        {
            resistanceLevel = BinaryPrimitives.ReadInt16LittleEndian(data[offset..]);
            offset += 2;
        }

        // Bit 6: Instantaneous Power (sint16, 1 W)
        if ((flags & (1 << 6)) != 0 && offset + 2 <= data.Length)
        {
            instantaneousPowerWatts = BinaryPrimitives.ReadInt16LittleEndian(data[offset..]);
            offset += 2;
        }

        // Bit 7: Average Power (sint16, 1 W)
        if ((flags & (1 << 7)) != 0 && offset + 2 <= data.Length)
        {
            averagePowerWatts = BinaryPrimitives.ReadInt16LittleEndian(data[offset..]);
            offset += 2;
        }

        // Bit 8: Expended Energy (Total uint16 + PerHour uint16 + PerMin uint8 = 5 bytes)
        if ((flags & (1 << 8)) != 0 && offset + 5 <= data.Length)
        {
            totalEnergyKcal = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]);
            offset += 5;
        }

        // Bit 9: Heart Rate (uint8, 1 bpm)
        if ((flags & (1 << 9)) != 0 && offset + 1 <= data.Length)
        {
            heartRateBpm = data[offset];
            offset += 1;
        }

        // Bit 10: Metabolic Equivalent (uint8, 0.1 MET)
        if ((flags & (1 << 10)) != 0 && offset + 1 <= data.Length)
        {
            metabolicEquivalent = data[offset] * 0.1;
            offset += 1;
        }

        // Bit 11: Elapsed Time (uint16, 1 s)
        if ((flags & (1 << 11)) != 0 && offset + 2 <= data.Length)
        {
            elapsedTimeSeconds = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]);
            offset += 2;
        }

        // Bit 12: Remaining Time (uint16, 1 s)
        if ((flags & (1 << 12)) != 0 && offset + 2 <= data.Length)
        {
            remainingTimeSeconds = BinaryPrimitives.ReadUInt16LittleEndian(data[offset..]);
        }

        result = new IndoorBikeData(
            flags,
            instantaneousSpeedKmh,
            averageSpeedKmh,
            instantaneousCadenceRpm,
            averageCadenceRpm,
            totalDistanceMeters,
            resistanceLevel,
            instantaneousPowerWatts,
            averagePowerWatts,
            totalEnergyKcal,
            heartRateBpm,
            metabolicEquivalent,
            elapsedTimeSeconds,
            remainingTimeSeconds);
        return true;
    }
}
