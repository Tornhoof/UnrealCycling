using System;
using System.Buffers.Binary;

namespace UnrealCycling.Ftms;

[Flags]
public enum TelemetryFields : ushort
{
    None = 0,
    Connected = 1 << 0,
    HasPower = 1 << 1,
    HasCadence = 1 << 2,
    HasSpeed = 1 << 3,
    HasHeartRate = 1 << 4,
    ErgMode = 1 << 5
}

public enum SimCommandMode : ushort
{
    Simulation = 0,
    ErgPower = 1,
    Pause = 2,
    Resume = 3
}

/// <summary>
/// 40-byte little-endian telemetry packet sent from Bridge -> Unreal (default UDP :9000).
/// </summary>
public readonly record struct TelemetryPacket(
    TelemetryFields Flags,
    double TimestampSeconds,
    uint Sequence,
    float PowerWatts,
    float CadenceRpm,
    float TrainerSpeedKmh,
    float HeartRateBpm,
    float AppliedGradePercent)
{
    public const uint Magic = 0x31544355; // "UCT1"
    public const ushort ProtocolVersion = 1;
    public const int SizeBytes = 40;

    public void Write(Span<byte> destination)
    {
        if (destination.Length < SizeBytes)
        {
            throw new ArgumentException($"Destination span must be at least {SizeBytes} bytes.", nameof(destination));
        }

        BinaryPrimitives.WriteUInt32LittleEndian(destination[0..4], Magic);
        BinaryPrimitives.WriteUInt16LittleEndian(destination[4..6], ProtocolVersion);
        BinaryPrimitives.WriteUInt16LittleEndian(destination[6..8], (ushort)Flags);
        BinaryPrimitives.WriteDoubleLittleEndian(destination[8..16], TimestampSeconds);
        BinaryPrimitives.WriteUInt32LittleEndian(destination[16..20], Sequence);
        BinaryPrimitives.WriteSingleLittleEndian(destination[20..24], PowerWatts);
        BinaryPrimitives.WriteSingleLittleEndian(destination[24..28], CadenceRpm);
        BinaryPrimitives.WriteSingleLittleEndian(destination[28..32], TrainerSpeedKmh);
        BinaryPrimitives.WriteSingleLittleEndian(destination[32..36], HeartRateBpm);
        BinaryPrimitives.WriteSingleLittleEndian(destination[36..40], AppliedGradePercent);
    }

    public static bool TryRead(ReadOnlySpan<byte> source, out TelemetryPacket packet)
    {
        if (source.Length < SizeBytes)
        {
            packet = default;
            return false;
        }

        uint magic = BinaryPrimitives.ReadUInt32LittleEndian(source[0..4]);
        ushort version = BinaryPrimitives.ReadUInt16LittleEndian(source[4..6]);
        if (magic != Magic || version != ProtocolVersion)
        {
            packet = default;
            return false;
        }

        TelemetryFields flags = (TelemetryFields)BinaryPrimitives.ReadUInt16LittleEndian(source[6..8]);
        double timestamp = BinaryPrimitives.ReadDoubleLittleEndian(source[8..16]);
        uint sequence = BinaryPrimitives.ReadUInt32LittleEndian(source[16..20]);
        float power = BinaryPrimitives.ReadSingleLittleEndian(source[20..24]);
        float cadence = BinaryPrimitives.ReadSingleLittleEndian(source[24..28]);
        float speed = BinaryPrimitives.ReadSingleLittleEndian(source[28..32]);
        float hr = BinaryPrimitives.ReadSingleLittleEndian(source[32..36]);
        float grade = BinaryPrimitives.ReadSingleLittleEndian(source[36..40]);

        packet = new TelemetryPacket(flags, timestamp, sequence, power, cadence, speed, hr, grade);
        return true;
    }
}

/// <summary>
/// 32-byte little-endian command packet sent from Unreal -> Bridge (default UDP :9001).
/// </summary>
public readonly record struct SimCommandPacket(
    SimCommandMode Mode,
    uint Sequence,
    float GradePercent,
    float WindSpeedMps,
    float Crr,
    float Cw,
    float TargetPowerWatts)
{
    public const uint Magic = 0x31434355; // "UCC1"
    public const ushort ProtocolVersion = 1;
    public const int SizeBytes = 32;

    public SimulationParameters ToSimulationParameters() =>
        new(
            WindSpeedMps,
            GradePercent,
            Crr > 0f ? Crr : SimulationParameters.DefaultCrr,
            Cw > 0f ? Cw : SimulationParameters.DefaultCw);

    public void Write(Span<byte> destination)
    {
        if (destination.Length < SizeBytes)
        {
            throw new ArgumentException($"Destination span must be at least {SizeBytes} bytes.", nameof(destination));
        }

        BinaryPrimitives.WriteUInt32LittleEndian(destination[0..4], Magic);
        BinaryPrimitives.WriteUInt16LittleEndian(destination[4..6], ProtocolVersion);
        BinaryPrimitives.WriteUInt16LittleEndian(destination[6..8], (ushort)Mode);
        BinaryPrimitives.WriteUInt32LittleEndian(destination[8..12], Sequence);
        BinaryPrimitives.WriteSingleLittleEndian(destination[12..16], GradePercent);
        BinaryPrimitives.WriteSingleLittleEndian(destination[16..20], WindSpeedMps);
        BinaryPrimitives.WriteSingleLittleEndian(destination[20..24], Crr);
        BinaryPrimitives.WriteSingleLittleEndian(destination[24..28], Cw);
        BinaryPrimitives.WriteSingleLittleEndian(destination[28..32], TargetPowerWatts);
    }

    public static bool TryRead(ReadOnlySpan<byte> source, out SimCommandPacket packet)
    {
        if (source.Length < SizeBytes)
        {
            packet = default;
            return false;
        }

        uint magic = BinaryPrimitives.ReadUInt32LittleEndian(source[0..4]);
        ushort version = BinaryPrimitives.ReadUInt16LittleEndian(source[4..6]);
        if (magic != Magic || version != ProtocolVersion)
        {
            packet = default;
            return false;
        }

        ushort rawMode = BinaryPrimitives.ReadUInt16LittleEndian(source[6..8]);
        if (rawMode > (ushort)SimCommandMode.Resume)
        {
            packet = default;
            return false;
        }

        uint sequence = BinaryPrimitives.ReadUInt32LittleEndian(source[8..12]);
        float grade = BinaryPrimitives.ReadSingleLittleEndian(source[12..16]);
        float wind = BinaryPrimitives.ReadSingleLittleEndian(source[16..20]);
        float crr = BinaryPrimitives.ReadSingleLittleEndian(source[20..24]);
        float cw = BinaryPrimitives.ReadSingleLittleEndian(source[24..28]);
        float targetPower = BinaryPrimitives.ReadSingleLittleEndian(source[28..32]);

        packet = new SimCommandPacket((SimCommandMode)rawMode, sequence, grade, wind, crr, cw, targetPower);
        return true;
    }
}
