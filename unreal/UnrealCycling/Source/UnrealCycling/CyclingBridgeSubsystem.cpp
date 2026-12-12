// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingBridgeSubsystem.h"

#include "Common/UdpSocketBuilder.h"
#include "Common/UdpSocketReceiver.h"
#include "HAL/PlatformTime.h"
#include "Interfaces/IPv4/IPv4Address.h"
#include "Interfaces/IPv4/IPv4Endpoint.h"
#include "Serialization/ArrayReader.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

DEFINE_LOG_CATEGORY_STATIC(LogCyclingBridge, Log, All);

UCyclingBridgeSubsystem::UCyclingBridgeSubsystem() = default;
UCyclingBridgeSubsystem::~UCyclingBridgeSubsystem() = default;

void UCyclingBridgeSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	const FIPv4Endpoint LocalRxEndpoint(FIPv4Address::InternalLoopback, UnrealCyclingUdp::DefaultTelemetryRxPort);
	RxSocket = FUdpSocketBuilder(TEXT("UnrealCyclingTelemetryRx"))
		.AsNonBlocking()
		.AsReusable()
		.BoundToEndpoint(LocalRxEndpoint)
		.WithReceiveBufferSize(64 * 1024)
		.Build();

	if (RxSocket != nullptr)
	{
		UdpReceiver = MakeUnique<FUdpSocketReceiver>(
			RxSocket,
			FTimespan::FromMilliseconds(10),
			TEXT("UnrealCyclingUdpReceiver"));
		UdpReceiver->OnDataReceived().BindUObject(this, &UCyclingBridgeSubsystem::OnUdpDataReceived);
		UdpReceiver->Start();
		UE_LOG(LogCyclingBridge, Log, TEXT("Listening for bridge telemetry on 127.0.0.1:%d"), UnrealCyclingUdp::DefaultTelemetryRxPort);
	}
	else
	{
		UE_LOG(LogCyclingBridge, Warning, TEXT("Failed to bind UDP telemetry socket on 127.0.0.1:%d"), UnrealCyclingUdp::DefaultTelemetryRxPort);
	}

	ISocketSubsystem* SocketSubsystem = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	if (SocketSubsystem != nullptr)
	{
		TxSocket = FUdpSocketBuilder(TEXT("UnrealCyclingCommandTx"))
			.AsNonBlocking()
			.AsReusable()
			.WithSendBufferSize(16 * 1024)
			.Build();

		RemoteCommandAddr = SocketSubsystem->CreateInternetAddr();
		bool bIsValid = false;
		RemoteCommandAddr->SetIp(TEXT("127.0.0.1"), bIsValid);
		RemoteCommandAddr->SetPort(UnrealCyclingUdp::DefaultCommandTxPort);

		if (TxSocket != nullptr && bIsValid)
		{
			UE_LOG(LogCyclingBridge, Log, TEXT("Ready to stream simulation commands to 127.0.0.1:%d"), UnrealCyclingUdp::DefaultCommandTxPort);
		}
	}
}

void UCyclingBridgeSubsystem::Deinitialize()
{
	if (UdpReceiver.IsValid())
	{
		UdpReceiver->Stop();
		UdpReceiver.Reset();
	}

	ISocketSubsystem* SocketSubsystem = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	if (RxSocket != nullptr)
	{
		RxSocket->Close();
		if (SocketSubsystem != nullptr)
		{
			SocketSubsystem->DestroySocket(RxSocket);
		}
		RxSocket = nullptr;
	}

	if (TxSocket != nullptr)
	{
		TxSocket->Close();
		if (SocketSubsystem != nullptr)
		{
			SocketSubsystem->DestroySocket(TxSocket);
		}
		TxSocket = nullptr;
	}

	RemoteCommandAddr.Reset();
	Super::Deinitialize();
}

FCyclingTelemetryState UCyclingBridgeSubsystem::GetLatestTelemetry() const
{
	FCyclingTelemetryState State;

	UnrealCyclingUdp::FCyclingTelemetryPacket PacketCopy;
	bool bHasPacket = false;
	double LastTime = 0.0;
	{
		FScopeLock Lock(&TelemetryLock);
		PacketCopy = LatestPacket;
		bHasPacket = bHasReceivedAnyPacket;
		LastTime = LastReceivePlatformSeconds;
	}

	const double Now = FPlatformTime::Seconds();
	const bool bAlive = bHasPacket && ((Now - LastTime) <= 3.0);

	State.bBridgeAlive = bAlive;
	State.bTrainerConnected = bAlive && ((PacketCopy.Flags & UnrealCyclingUdp::TelemetryFields::Connected) != 0);
	State.bErgMode = bAlive && ((PacketCopy.Flags & UnrealCyclingUdp::TelemetryFields::ErgMode) != 0);
	State.PowerWatts = bAlive ? PacketCopy.PowerWatts : 0.0f;
	State.CadenceRpm = bAlive ? PacketCopy.CadenceRpm : 0.0f;
	State.TrainerSpeedKmh = bAlive ? PacketCopy.TrainerSpeedKmh : 0.0f;
	State.HeartRateBpm = bAlive ? PacketCopy.HeartRateBpm : 0.0f;
	State.AppliedGradePercent = bAlive ? PacketCopy.AppliedGradePercent : 0.0f;
	State.Sequence = static_cast<int64>(PacketCopy.Sequence);
	State.LastReceivePlatformSeconds = LastTime;

	return State;
}

void UCyclingBridgeSubsystem::SendSimulationParameters(
	float GradePercent,
	float WindSpeedMps,
	float Crr,
	float Cw)
{
	UnrealCyclingUdp::FCyclingSimCommandPacket Packet;
	Packet.Magic = UnrealCyclingUdp::SimCommandMagic;
	Packet.Version = UnrealCyclingUdp::ProtocolVersion;
	Packet.Mode = static_cast<uint16>(UnrealCyclingUdp::ESimCommandMode::Simulation);
	Packet.Sequence = ++TxSequence;
	Packet.GradePercent = GradePercent;
	Packet.WindSpeedMps = WindSpeedMps;
	Packet.Crr = Crr;
	Packet.Cw = Cw;
	Packet.TargetPowerWatts = 0.0f;

	SendCommandPacket(Packet);
}

void UCyclingBridgeSubsystem::SendTargetPowerWatts(float TargetPowerWatts)
{
	UnrealCyclingUdp::FCyclingSimCommandPacket Packet;
	Packet.Magic = UnrealCyclingUdp::SimCommandMagic;
	Packet.Version = UnrealCyclingUdp::ProtocolVersion;
	Packet.Mode = static_cast<uint16>(UnrealCyclingUdp::ESimCommandMode::ErgPower);
	Packet.Sequence = ++TxSequence;
	Packet.TargetPowerWatts = TargetPowerWatts;

	SendCommandPacket(Packet);
}

void UCyclingBridgeSubsystem::OnUdpDataReceived(
	const TSharedPtr<FArrayReader, ESPMode::ThreadSafe>& Data,
	const FIPv4Endpoint& Endpoint)
{
	if (!Data.IsValid() || Data->Num() < static_cast<int32>(sizeof(UnrealCyclingUdp::FCyclingTelemetryPacket)))
	{
		return;
	}

	UnrealCyclingUdp::FCyclingTelemetryPacket Incoming;
	FMemory::Memcpy(&Incoming, Data->GetData(), sizeof(UnrealCyclingUdp::FCyclingTelemetryPacket));

	if (Incoming.Magic != UnrealCyclingUdp::TelemetryMagic || Incoming.Version != UnrealCyclingUdp::ProtocolVersion)
	{
		return;
	}

	{
		FScopeLock Lock(&TelemetryLock);
		LatestPacket = Incoming;
		bHasReceivedAnyPacket = true;
		LastReceivePlatformSeconds = FPlatformTime::Seconds();
	}

	PacketsReceivedCount.IncrementExchange();
}

void UCyclingBridgeSubsystem::SendCommandPacket(const UnrealCyclingUdp::FCyclingSimCommandPacket& Packet)
{
	if (TxSocket == nullptr || !RemoteCommandAddr.IsValid())
	{
		return;
	}

	int32 BytesSent = 0;
	const bool bOk = TxSocket->SendTo(
		reinterpret_cast<const uint8*>(&Packet),
		sizeof(UnrealCyclingUdp::FCyclingSimCommandPacket),
		BytesSent,
		*RemoteCommandAddr);

	if (bOk && BytesSent == static_cast<int32>(sizeof(UnrealCyclingUdp::FCyclingSimCommandPacket)))
	{
		PacketsSentCount.IncrementExchange();
	}
}
