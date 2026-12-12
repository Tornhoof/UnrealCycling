using System;

namespace UnrealCycling.Ftms;

/// <summary>
/// Standard Bluetooth SIG Fitness Machine Service (FTMS) GATT UUIDs.
/// </summary>
public static class FtmsUuids
{
    public static readonly Guid FitnessMachineService = FromShortId(0x1826);

    public static readonly Guid FitnessMachineFeature = FromShortId(0x2ACC);
    public static readonly Guid IndoorBikeData = FromShortId(0x2AD2);
    public static readonly Guid TrainingStatus = FromShortId(0x2AD3);
    public static readonly Guid SupportedInclinationRange = FromShortId(0x2AD5);
    public static readonly Guid SupportedResistanceLevelRange = FromShortId(0x2AD6);
    public static readonly Guid SupportedPowerRange = FromShortId(0x2AD8);
    public static readonly Guid FitnessMachineControlPoint = FromShortId(0x2AD9);
    public static readonly Guid FitnessMachineStatus = FromShortId(0x2ADA);

    public static Guid FromShortId(ushort shortId) =>
        new(shortId, 0x0000, 0x1000, 0x80, 0x00, 0x00, 0x80, 0x5F, 0x9B, 0x34, 0xFB);

    public static string Describe(Guid uuid)
    {
        if (uuid == FitnessMachineService) return "0x1826 Fitness Machine Service";
        if (uuid == FitnessMachineFeature) return "0x2ACC Fitness Machine Feature";
        if (uuid == IndoorBikeData) return "0x2AD2 Indoor Bike Data";
        if (uuid == TrainingStatus) return "0x2AD3 Training Status";
        if (uuid == SupportedInclinationRange) return "0x2AD5 Supported Inclination Range";
        if (uuid == SupportedResistanceLevelRange) return "0x2AD6 Supported Resistance Level Range";
        if (uuid == SupportedPowerRange) return "0x2AD8 Supported Power Range";
        if (uuid == FitnessMachineControlPoint) return "0x2AD9 Fitness Machine Control Point";
        if (uuid == FitnessMachineStatus) return "0x2ADA Fitness Machine Status";
        return uuid.ToString();
    }
}
