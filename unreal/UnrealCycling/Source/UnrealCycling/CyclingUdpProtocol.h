// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "CyclingUdpProtocol.generated.h"

namespace UnrealCyclingUdp
{
	constexpr uint32 TelemetryMagic = 0x31544355u;  // "UCT1"
	constexpr uint32 SimCommandMagic = 0x31434355u; // "UCC1"
	constexpr uint16 ProtocolVersion = 1;
	constexpr int32 DefaultTelemetryRxPort = 9000;
	constexpr int32 DefaultCommandTxPort = 9001;

	namespace TelemetryFields
	{
		constexpr uint16 None = 0;
		constexpr uint16 Connected = 1 << 0;
		constexpr uint16 HasPower = 1 << 1;
		constexpr uint16 HasCadence = 1 << 2;
		constexpr uint16 HasSpeed = 1 << 3;
		constexpr uint16 HasHeartRate = 1 << 4;
		constexpr uint16 ErgMode = 1 << 5;
	}

	enum class ESimCommandMode : uint16
	{
		Simulation = 0,
		ErgPower = 1,
		Pause = 2,
		Resume = 3
	};

#pragma pack(push, 1)
	struct FCyclingTelemetryPacket
	{
		uint32 Magic = TelemetryMagic;
		uint16 Version = ProtocolVersion;
		uint16 Flags = 0;
		double TimestampSeconds = 0.0;
		uint32 Sequence = 0;
		float PowerWatts = 0.0f;
		float CadenceRpm = 0.0f;
		float TrainerSpeedKmh = 0.0f;
		float HeartRateBpm = 0.0f;
		float AppliedGradePercent = 0.0f;
	};

	struct FCyclingSimCommandPacket
	{
		uint32 Magic = SimCommandMagic;
		uint16 Version = ProtocolVersion;
		uint16 Mode = 0;
		uint32 Sequence = 0;
		float GradePercent = 0.0f;
		float WindSpeedMps = 0.0f;
		float Crr = 0.0040f;
		float Cw = 0.51f;
		float TargetPowerWatts = 0.0f;
	};
#pragma pack(pop)

	static_assert(sizeof(FCyclingTelemetryPacket) == 40, "FCyclingTelemetryPacket size must match docs/udp-protocol.md (40 bytes)");
	static_assert(sizeof(FCyclingSimCommandPacket) == 32, "FCyclingSimCommandPacket size must match docs/udp-protocol.md (32 bytes)");
}

USTRUCT(BlueprintType)
struct UNREALCYCLING_API FCyclingTelemetryState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	bool bBridgeAlive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	bool bTrainerConnected = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	bool bErgMode = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	float PowerWatts = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	float CadenceRpm = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	float TrainerSpeedKmh = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	float HeartRateBpm = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	float AppliedGradePercent = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	int64 Sequence = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Telemetry")
	double LastReceivePlatformSeconds = 0.0;
};
