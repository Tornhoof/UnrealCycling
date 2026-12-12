using System;
using System.Buffers.Binary;

namespace UnrealCycling.Ftms;

[Flags]
public enum MachineFeatures : uint
{
    None = 0,
    AverageSpeedSupported = 1u << 0,
    CadenceSupported = 1u << 1,
    TotalDistanceSupported = 1u << 2,
    InclinationSupported = 1u << 3,
    ElevationGainSupported = 1u << 4,
    PaceSupported = 1u << 5,
    StepCountSupported = 1u << 6,
    ResistanceLevelSupported = 1u << 7,
    StrideCountSupported = 1u << 8,
    ExpendedEnergySupported = 1u << 9,
    HeartRateMeasurementSupported = 1u << 10,
    MetabolicEquivalentSupported = 1u << 11,
    ElapsedTimeSupported = 1u << 12,
    RemainingTimeSupported = 1u << 13,
    PowerMeasurementSupported = 1u << 14,
    ForceOnBeltAndPowerOutputSupported = 1u << 15,
    UserDataRetentionSupported = 1u << 16
}

[Flags]
public enum TargetSettingFeatures : uint
{
    None = 0,
    SpeedTargetSettingSupported = 1u << 0,
    InclinationTargetSettingSupported = 1u << 1,
    ResistanceTargetSettingSupported = 1u << 2,
    PowerTargetSettingSupported = 1u << 3,
    HeartRateTargetSettingSupported = 1u << 4,
    TargetedExpendedEnergyConfigSupported = 1u << 5,
    TargetedStepNumberConfigSupported = 1u << 6,
    TargetedStrideNumberConfigSupported = 1u << 7,
    TargetedDistanceConfigSupported = 1u << 8,
    TargetedTrainingTimeConfigSupported = 1u << 9,
    TargetedTimeInTwoHrZonesConfigSupported = 1u << 10,
    TargetedTimeInThreeHrZonesConfigSupported = 1u << 11,
    TargetedTimeInFiveHrZonesConfigSupported = 1u << 12,
    IndoorBikeSimulationParametersSupported = 1u << 13,
    WheelCircumferenceConfigSupported = 1u << 14,
    SpinDownControlSupported = 1u << 15,
    TargetedCadenceConfigSupported = 1u << 16
}

public readonly record struct FitnessMachineFeatures(
    MachineFeatures MachineFeatures,
    TargetSettingFeatures TargetSettingFeatures)
{
    public bool SupportsCadence => MachineFeatures.HasFlag(MachineFeatures.CadenceSupported);
    public bool SupportsPower => MachineFeatures.HasFlag(MachineFeatures.PowerMeasurementSupported);
    public bool SupportsErgPower => TargetSettingFeatures.HasFlag(TargetSettingFeatures.PowerTargetSettingSupported);
    public bool SupportsSimulation => TargetSettingFeatures.HasFlag(TargetSettingFeatures.IndoorBikeSimulationParametersSupported);

    public static bool TryParse(ReadOnlySpan<byte> data, out FitnessMachineFeatures features)
    {
        if (data.Length < 8)
        {
            features = default;
            return false;
        }

        uint machine = BinaryPrimitives.ReadUInt32LittleEndian(data[0..4]);
        uint target = BinaryPrimitives.ReadUInt32LittleEndian(data[4..8]);
        features = new FitnessMachineFeatures((MachineFeatures)machine, (TargetSettingFeatures)target);
        return true;
    }
}

public readonly record struct SupportedPowerRange(short MinimumWatts, short MaximumWatts, ushort MinimumIncrementWatts)
{
    public static bool TryParse(ReadOnlySpan<byte> data, out SupportedPowerRange range)
    {
        if (data.Length < 6)
        {
            range = default;
            return false;
        }

        short min = BinaryPrimitives.ReadInt16LittleEndian(data[0..2]);
        short max = BinaryPrimitives.ReadInt16LittleEndian(data[2..4]);
        ushort inc = BinaryPrimitives.ReadUInt16LittleEndian(data[4..6]);
        range = new SupportedPowerRange(min, max, inc);
        return true;
    }
}
