using System;
using System.Buffers.Binary;

namespace UnrealCycling.Ftms;

public enum ControlPointOpCode : byte
{
    RequestControl = 0x00,
    Reset = 0x01,
    SetTargetResistanceLevel = 0x04,
    SetTargetPower = 0x05,
    StartOrResume = 0x07,
    StopOrPause = 0x08,
    SetIndoorBikeSimulationParameters = 0x11,
    ResponseCode = 0x80
}

public enum ControlPointResultCode : byte
{
    Success = 0x01,
    OpCodeNotSupported = 0x02,
    InvalidParameter = 0x03,
    OperationFailed = 0x04,
    ControlNotPermitted = 0x05
}

public readonly record struct ControlPointResponse(
    ControlPointOpCode RequestOpCode,
    ControlPointResultCode ResultCode)
{
    public bool IsSuccess => ResultCode == ControlPointResultCode.Success;
}

public static class ControlPointProtocol
{
    public static byte[] BuildRequestControl() => [(byte)ControlPointOpCode.RequestControl];

    public static byte[] BuildReset() => [(byte)ControlPointOpCode.Reset];

    public static byte[] BuildStartOrResume() => [(byte)ControlPointOpCode.StartOrResume];

    public static byte[] BuildStopOrPause(bool pause) =>
        [(byte)ControlPointOpCode.StopOrPause, (byte)(pause ? 0x02 : 0x01)];

    public static byte[] BuildSetTargetPower(short watts)
    {
        byte[] payload = new byte[3];
        payload[0] = (byte)ControlPointOpCode.SetTargetPower;
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(1, 2), watts);
        return payload;
    }

    public static byte[] BuildSetSimulationParameters(SimulationParameters parameters)
    {
        // Wind Speed: sint16, resolution 0.001 m/s
        short windRaw = (short)Math.Clamp(
            Math.Round(parameters.WindSpeedMps * 1000.0),
            short.MinValue,
            short.MaxValue);

        // Grade: sint16, resolution 0.01%, valid FTMS range [-200.00%, +200.00%]
        double clampedGrade = Math.Clamp(parameters.GradePercent, -200.0, 200.0);
        short gradeRaw = (short)Math.Clamp(
            Math.Round(clampedGrade * 100.0),
            short.MinValue,
            short.MaxValue);

        // Crr: uint8, resolution 0.0001, range [0, 0.0255]
        double crr = parameters.RollingResistanceCoefficient > 0.0
            ? parameters.RollingResistanceCoefficient
            : SimulationParameters.DefaultCrr;
        byte crrRaw = (byte)Math.Clamp(Math.Round(crr * 10000.0), byte.MinValue, byte.MaxValue);

        // Cw: uint8, resolution 0.01 kg/m, range [0, 2.55]
        double cw = parameters.WindResistanceCoefficient > 0.0
            ? parameters.WindResistanceCoefficient
            : SimulationParameters.DefaultCw;
        byte cwRaw = (byte)Math.Clamp(Math.Round(cw * 100.0), byte.MinValue, byte.MaxValue);

        byte[] payload = new byte[7];
        payload[0] = (byte)ControlPointOpCode.SetIndoorBikeSimulationParameters;
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(1, 2), windRaw);
        BinaryPrimitives.WriteInt16LittleEndian(payload.AsSpan(3, 2), gradeRaw);
        payload[5] = crrRaw;
        payload[6] = cwRaw;
        return payload;
    }

    public static bool TryParseResponse(ReadOnlySpan<byte> data, out ControlPointResponse response)
    {
        if (data.Length < 3 || data[0] != (byte)ControlPointOpCode.ResponseCode)
        {
            response = default;
            return false;
        }

        response = new ControlPointResponse(
            (ControlPointOpCode)data[1],
            (ControlPointResultCode)data[2]);
        return true;
    }
}
