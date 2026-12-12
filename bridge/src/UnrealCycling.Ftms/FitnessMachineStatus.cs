using System;

namespace UnrealCycling.Ftms;

public enum FitnessMachineStatusCode : byte
{
    Reserved = 0x00,
    Reset = 0x01,
    StoppedOrPausedByUser = 0x02,
    StoppedBySafetyKey = 0x03,
    StartedOrResumedByUser = 0x04,
    TargetSpeedChanged = 0x05,
    TargetInclineChanged = 0x06,
    TargetResistanceLevelChanged = 0x07,
    TargetPowerChanged = 0x08,
    TargetHeartRateChanged = 0x09,
    IndoorBikeSimulationParametersChanged = 0x12,
    WheelCircumferenceChanged = 0x13,
    SpinDownStatus = 0x14,
    TargetedCadenceChanged = 0x15,
    ControlPermissionLost = 0xFF
}

public readonly record struct FitnessMachineStatus(FitnessMachineStatusCode Code, byte[] RawPayload)
{
    public static bool TryParse(ReadOnlySpan<byte> data, out FitnessMachineStatus status)
    {
        if (data.Length < 1)
        {
            status = default;
            return false;
        }

        status = new FitnessMachineStatus((FitnessMachineStatusCode)data[0], data.ToArray());
        return true;
    }
}
