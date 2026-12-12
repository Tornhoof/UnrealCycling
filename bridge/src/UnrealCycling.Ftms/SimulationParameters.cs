using System;

namespace UnrealCycling.Ftms;

/// <summary>
/// Physical road and aerodynamic parameters for FTMS Control Point opcode 0x11.
/// </summary>
public readonly record struct SimulationParameters(
    double WindSpeedMps,
    double GradePercent,
    double RollingResistanceCoefficient = SimulationParameters.DefaultCrr,
    double WindResistanceCoefficient = SimulationParameters.DefaultCw)
{
    public const double DefaultCrr = 0.0040;
    public const double DefaultCw = 0.51;

    public static readonly SimulationParameters Flat = new(0.0, 0.0, DefaultCrr, DefaultCw);

    public bool IsSignificantlyDifferentFrom(SimulationParameters other) =>
        Math.Abs(GradePercent - other.GradePercent) >= 0.05 ||
        Math.Abs(WindSpeedMps - other.WindSpeedMps) >= 0.05 ||
        Math.Abs(RollingResistanceCoefficient - other.RollingResistanceCoefficient) >= 0.0001 ||
        Math.Abs(WindResistanceCoefficient - other.WindResistanceCoefficient) >= 0.01;
}
