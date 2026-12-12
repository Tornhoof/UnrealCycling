// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Common/UdpSocketReceiver.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "CyclingUdpProtocol.h"
#include "CyclingBridgeSubsystem.generated.h"

class FSocket;
class FInternetAddr;

/**
 * Manages non-blocking local UDP communication with the .NET 11 BLE-to-UDP bridge.
 * Receives 40-byte telemetry packets on 127.0.0.1:9000 and sends 32-byte simulation
 * commands to 127.0.0.1:9001.
 */
UCLASS()
class UNREALCYCLING_API UCyclingBridgeSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	UCyclingBridgeSubsystem();
	virtual ~UCyclingBridgeSubsystem() override;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	UFUNCTION(BlueprintCallable, Category = "Cycling|Bridge")
	FCyclingTelemetryState GetLatestTelemetry() const;

	UFUNCTION(BlueprintCallable, Category = "Cycling|Bridge")
	void SendSimulationParameters(
		float GradePercent,
		float WindSpeedMps = 0.0f,
		float Crr = 0.0040f,
		float Cw = 0.51f);

	UFUNCTION(BlueprintCallable, Category = "Cycling|Bridge")
	void SendTargetPowerWatts(float TargetPowerWatts);

	UFUNCTION(BlueprintPure, Category = "Cycling|Bridge")
	int64 GetPacketsReceivedCount() const { return PacketsReceivedCount.Load(); }

	UFUNCTION(BlueprintPure, Category = "Cycling|Bridge")
	int64 GetPacketsSentCount() const { return PacketsSentCount.Load(); }

private:
	void OnUdpDataReceived(const TSharedPtr<FArrayReader, ESPMode::ThreadSafe>& Data, const FIPv4Endpoint& Endpoint);
	void SendCommandPacket(const UnrealCyclingUdp::FCyclingSimCommandPacket& Packet);

	FSocket* RxSocket = nullptr;
	FSocket* TxSocket = nullptr;
	TUniquePtr<FUdpSocketReceiver> UdpReceiver;
	TSharedPtr<FInternetAddr> RemoteCommandAddr;

	mutable FCriticalSection TelemetryLock;
	UnrealCyclingUdp::FCyclingTelemetryPacket LatestPacket;
	bool bHasReceivedAnyPacket = false;
	double LastReceivePlatformSeconds = 0.0;

	uint32 TxSequence = 0;
	TAtomic<int64> PacketsReceivedCount{ 0 };
	TAtomic<int64> PacketsSentCount{ 0 };
};
