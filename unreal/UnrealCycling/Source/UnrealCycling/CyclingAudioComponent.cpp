// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingAudioComponent.h"

#include "Components/AudioComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/ConstructorHelpers.h"

namespace CyclingAudioConst
{
	constexpr int32 SampleRate = 44100;
	constexpr int32 NumChannels = 2;
	constexpr int32 ChunkFrames = 1024;
	constexpr int32 TargetQueuedBytes = SampleRate * NumChannels * sizeof(int16) / 10; // ~100ms lookahead buffer

	// World-space landmarks matching /Game/Maps/CyclingTestTrack
	const FVector2D CreekBridgeXY(9340.0, 10280.0);
	constexpr float CreekMaxDistCm = 6200.0f; // 62m audible radius around wooden creek bridge

	// NW rain zone volume bounds matching UDW_RainZone_Nebelwald
	const FVector2D RainMinXY(-95571.0, -18462.0);
	const FVector2D RainMaxXY(-53069.0, 24036.0);
	constexpr float RainFadeCm = 6000.0f; // 60m smooth fade margin
}

UCyclingAudioComponent::UCyclingAudioComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	// Hard-reference studio UDS nature audio assets so Unreal's Cooker automatically includes them in Shipping builds.
	static ConstructorHelpers::FObjectFinder<USoundBase> WindAsset(
		TEXT("/Game/UltraDynamicSky/Sound/Environment/Forest_Example/Waves/TreeWind/TreeWind_Light.TreeWind_Light"));
	if (WindAsset.Succeeded())
	{
		ForestWindSound = WindAsset.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> BirdsAsset(
		TEXT("/Game/UltraDynamicSky/Sound/Environment/Forest_Example/Sources/Forest_Birds.Forest_Birds"));
	if (BirdsAsset.Succeeded())
	{
		ForestBirdsSound = BirdsAsset.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> CreekAsset(
		TEXT("/Game/UltraDynamicSky/Sound/Puddles/Water_Movement.Water_Movement"));
	if (CreekAsset.Succeeded())
	{
		CreekWaterSound = CreekAsset.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> RainAsset(
		TEXT("/Game/UltraDynamicSky/Sound/Rain/CloseRainLoop.CloseRainLoop"));
	if (RainAsset.Succeeded())
	{
		RainLoopSound = RainAsset.Object;
	}
}

void UCyclingAudioComponent::BeginPlay()
{
	Super::BeginPlay();

	AActor* Owner = GetOwner();
	if (Owner == nullptr)
	{
		return;
	}

	DiscoverWorldAudioZones();

	auto CreateLoopingComp = [&](USoundBase* Sound, const TCHAR* CompName, float InitialVol) -> UAudioComponent*
	{
		if (Sound == nullptr)
		{
			return nullptr;
		}
		UAudioComponent* Comp = NewObject<UAudioComponent>(Owner, CompName);
		if (Comp == nullptr)
		{
			return nullptr;
		}
		Comp->bAutoActivate = false;
		Comp->bAutoDestroy = false;
		Comp->bAllowSpatialization = false;
		Comp->bIsUISound = false;
		Comp->SetSound(Sound);
		Comp->SetVolumeMultiplier(FMath::Max(InitialVol, 0.0001f));
		Comp->AttachToComponent(Owner->GetRootComponent(), FAttachmentTransformRules::KeepRelativeTransform);
		Comp->RegisterComponent();
		Comp->Play();
		return Comp;
	};

	const float EffMaster = bMuted ? 0.0f : MasterVolume;
	ForestWindComp = CreateLoopingComp(ForestWindSound, TEXT("Audio_ForestWind"), 0.22f * EffMaster);
	ForestBirdsComp = CreateLoopingComp(ForestBirdsSound, TEXT("Audio_ForestBirds"), 0.20f * EffMaster);
	CreekWaterComp = CreateLoopingComp(CreekWaterSound, TEXT("Audio_CreekWater"), 0.0001f);
	RainLoopComp = CreateLoopingComp(RainLoopSound, TEXT("Audio_RainLoop"), 0.0001f);

	// Real-time stereo procedural sound wave for speed-reactive gravel, wind rush, and freehub coasting clicks.
	BikeSynthWave = NewObject<USoundWaveProcedural>(this, TEXT("BikeSynthProceduralWave"));
	if (BikeSynthWave != nullptr)
	{
		BikeSynthWave->SetSampleRate(CyclingAudioConst::SampleRate);
		BikeSynthWave->NumChannels = CyclingAudioConst::NumChannels;
		BikeSynthWave->Duration = INDEFINITELY_LOOPING_DURATION;
		BikeSynthWave->SoundGroup = SOUNDGROUP_Effects;
		BikeSynthWave->bLooping = false;
		BikeSynthWave->bProcedural = true;

		ScratchPcm.SetNumUninitialized(CyclingAudioConst::ChunkFrames * CyclingAudioConst::NumChannels);

		// Prime 2 silent chunks so playback starts glitch-free.
		FMemory::Memzero(ScratchPcm.GetData(), ScratchPcm.Num() * sizeof(int16));
		BikeSynthWave->QueueAudio(reinterpret_cast<const uint8*>(ScratchPcm.GetData()), ScratchPcm.Num() * sizeof(int16));
		BikeSynthWave->QueueAudio(reinterpret_cast<const uint8*>(ScratchPcm.GetData()), ScratchPcm.Num() * sizeof(int16));

		BikeSynthComp = CreateLoopingComp(BikeSynthWave, TEXT("Audio_BikeProcedural"), FMath::Max(EffMaster, 0.0001f));
	}
}

void UCyclingAudioComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	for (UAudioComponent* Comp : { ForestWindComp, ForestBirdsComp, CreekWaterComp, RainLoopComp, BikeSynthComp })
	{
		if (Comp != nullptr)
		{
			Comp->Stop();
		}
	}
	Super::EndPlay(EndPlayReason);
}

void UCyclingAudioComponent::SetMuted(bool bNewMuted)
{
	bMuted = bNewMuted;
}

void UCyclingAudioComponent::ToggleMute()
{
	bMuted = !bMuted;
}

void UCyclingAudioComponent::SetMasterVolume(float NewVolume)
{
	MasterVolume = FMath::Clamp(NewVolume, 0.0f, 1.0f);
	if (MasterVolume > 0.001f)
	{
		bMuted = false;
	}
}

float UCyclingAudioComponent::StepMasterVolume(int32 Direction)
{
	static const float Presets[] = { 0.0f, 0.15f, 0.35f, 0.60f, 0.85f, 1.0f };
	constexpr int32 Count = UE_ARRAY_COUNT(Presets);

	const float Current = bMuted ? 0.0f : MasterVolume;
	int32 BestIdx = 0;
	float BestDist = FLT_MAX;
	for (int32 i = 0; i < Count; ++i)
	{
		const float D = FMath::Abs(Current - Presets[i]);
		if (D < BestDist)
		{
			BestDist = D;
			BestIdx = i;
		}
	}

	const int32 NextIdx = FMath::Clamp(BestIdx + Direction, 0, Count - 1);
	MasterVolume = Presets[NextIdx];
	bMuted = (MasterVolume <= 0.001f);
	return MasterVolume;
}

void UCyclingAudioComponent::DiscoverWorldAudioZones()
{
	WaterZones.Reset();
	WaterfallZones.Reset();
	RainZones.Reset();

	UWorld* World = GetWorld();
	if (World != nullptr)
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			const AActor* Actor = *It;
			if (Actor == nullptr)
			{
				continue;
			}

			const bool bIsWater = Actor->ActorHasTag(FName(TEXT("WaterAudioZone")));
			const bool bIsWaterfall = Actor->ActorHasTag(FName(TEXT("WaterfallAudioZone")));
			const bool bIsRain = Actor->ActorHasTag(FName(TEXT("RainAudioZone")));
			if (!bIsWater && !bIsWaterfall && !bIsRain)
			{
				continue;
			}

			FVector Origin, Extent;
			Actor->GetActorBounds(false, Origin, Extent);
			if (Extent.X < 100.0 && Extent.Y < 100.0)
			{
				Origin = Actor->GetActorLocation();
				Extent = FVector(1000.0, 1000.0, 500.0);
			}

			FAudioZoneBox Box;
			Box.MinXY = FVector2D(Origin.X - Extent.X, Origin.Y - Extent.Y);
			Box.MaxXY = FVector2D(Origin.X + Extent.X, Origin.Y + Extent.Y);

			if (bIsWaterfall)
			{
				Box.FadeCm = 13000.0f; // 130m rushing waterfall reach
				Box.GainScale = 1.35f;
				WaterfallZones.Add(Box);
			}
			else if (bIsWater)
			{
				Box.FadeCm = 7000.0f; // 70m creek / shoreline lapping reach
				Box.GainScale = 1.0f;
				WaterZones.Add(Box);
			}
			else if (bIsRain)
			{
				Box.FadeCm = 6500.0f;
				Box.GainScale = 1.0f;
				RainZones.Add(Box);
			}
		}
	}

	// Fallback to v1 /Game/Maps/CyclingTestTrack landmarks when no tagged zones exist in the level.
	if (WaterZones.IsEmpty() && WaterfallZones.IsEmpty())
	{
		FAudioZoneBox V1Creek;
		V1Creek.MinXY = CyclingAudioConst::CreekBridgeXY;
		V1Creek.MaxXY = CyclingAudioConst::CreekBridgeXY;
		V1Creek.FadeCm = CyclingAudioConst::CreekMaxDistCm;
		WaterZones.Add(V1Creek);
	}
	if (RainZones.IsEmpty())
	{
		FAudioZoneBox V1Rain;
		V1Rain.MinXY = CyclingAudioConst::RainMinXY;
		V1Rain.MaxXY = CyclingAudioConst::RainMaxXY;
		V1Rain.FadeCm = CyclingAudioConst::RainFadeCm;
		RainZones.Add(V1Rain);
	}
}

float UCyclingAudioComponent::ComputeBoxDistanceFactor(const FVector& WorldLocation, const FAudioZoneBox& Box)
{
	const double Dx = FMath::Max3(Box.MinXY.X - WorldLocation.X, 0.0, WorldLocation.X - Box.MaxXY.X);
	const double Dy = FMath::Max3(Box.MinXY.Y - WorldLocation.Y, 0.0, WorldLocation.Y - Box.MaxXY.Y);
	const float DistOutside = static_cast<float>(FMath::Sqrt(Dx * Dx + Dy * Dy));
	if (DistOutside <= 0.0f)
	{
		return 1.0f;
	}
	if (DistOutside >= Box.FadeCm)
	{
		return 0.0f;
	}
	const float T = 1.0f - (DistOutside / Box.FadeCm);
	return T * T * (3.0f - 2.0f * T);
}

float UCyclingAudioComponent::ComputeRainZoneFactor(const FVector& WorldLocation) const
{
	float Best = 0.0f;
	for (const FAudioZoneBox& Box : RainZones)
	{
		Best = FMath::Max(Best, ComputeBoxDistanceFactor(WorldLocation, Box));
	}
	return Best;
}

float UCyclingAudioComponent::ComputeWaterZoneFactor(const FVector& WorldLocation, bool& OutIsWaterfall) const
{
	OutIsWaterfall = false;
	float Best = 0.0f;

	for (const FAudioZoneBox& Box : WaterZones)
	{
		Best = FMath::Max(Best, ComputeBoxDistanceFactor(WorldLocation, Box) * Box.GainScale);
	}
	for (const FAudioZoneBox& Box : WaterfallZones)
	{
		const float WF = ComputeBoxDistanceFactor(WorldLocation, Box) * Box.GainScale;
		if (WF > Best)
		{
			Best = WF;
			OutIsWaterfall = (WF > 0.05f);
		}
	}
	return FMath::Clamp(Best, 0.0f, 1.35f);
}

void UCyclingAudioComponent::UpdateAudio(
	float DeltaSeconds,
	const FVector& RiderWorldLocation,
	float SpeedMps,
	float PowerWatts,
	bool bFlythroughActive)
{
	const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.001f, 0.1f);
	const float TargetRain = ComputeRainZoneFactor(RiderWorldLocation);
	bool bNearWaterfall = false;
	const float TargetCreek = ComputeWaterZoneFactor(RiderWorldLocation, bNearWaterfall);

	SmoothedRainFactor = FMath::FInterpTo(SmoothedRainFactor, TargetRain, ClampedDt, 1.5f);
	SmoothedCreekFactor = FMath::FInterpTo(SmoothedCreekFactor, TargetCreek, ClampedDt, 3.0f);
	SmoothedSpeedMps = FMath::FInterpTo(SmoothedSpeedMps, FMath::Max(SpeedMps, 0.0f), ClampedDt, 5.0f);

	// Coasting freehub engages smoothly when rolling > 2.5 m/s (~9 km/h) with < 15 W input (not in flythrough).
	const float TargetCoast = (!bFlythroughActive && SmoothedSpeedMps > 2.5f && PowerWatts < 15.0f) ? 1.0f : 0.0f;
	SmoothedCoastFactor = FMath::FInterpTo(SmoothedCoastFactor, TargetCoast, ClampedDt, 8.0f);

	const float EffMaster = bMuted ? 0.0f : MasterVolume;

	// Ensure looping studio ambience layers stay active & softly mixed underneath audiobooks.
	auto ApplyMix = [&](UAudioComponent* Comp, float TargetGain, float Pitch = 1.0f)
	{
		if (Comp == nullptr)
		{
			return;
		}
		if (!Comp->IsPlaying() && TargetGain > 0.002f)
		{
			Comp->Play();
		}
		Comp->SetVolumeMultiplier(FMath::Max(TargetGain, 0.0001f));
		Comp->SetPitchMultiplier(Pitch);
	};

	// Pine breeze gently rises slightly in the rain zone.
	ApplyMix(ForestWindComp, EffMaster * (0.22f + 0.14f * SmoothedRainFactor));

	// Woodland birds sing gently in sunshine and naturally duck away during rain.
	ApplyMix(ForestBirdsComp, EffMaster * 0.22f * (1.0f - 0.85f * SmoothedRainFactor));

	// 3D creeks, lakefront lapping, and deeper rushing waterfall cascade.
	ApplyMix(CreekWaterComp, EffMaster * 0.42f * SmoothedCreekFactor, bNearWaterfall ? 0.80f : 1.0f);

	// Subtle rain patter inside any localized rain zone.
	ApplyMix(RainLoopComp, EffMaster * 0.34f * SmoothedRainFactor);

	// Keep procedural bike audio buffer topped up (~100 ms lookahead).
	if (BikeSynthComp != nullptr && BikeSynthWave != nullptr)
	{
		ApplyMix(BikeSynthComp, EffMaster);

		int32 SafetyChunks = 0;
		while (BikeSynthWave->GetAvailableAudioByteCount() < CyclingAudioConst::TargetQueuedBytes && SafetyChunks < 4)
		{
			GenerateBikeAudioChunk(SmoothedSpeedMps, PowerWatts, bFlythroughActive, SmoothedRainFactor);
			++SafetyChunks;
		}
	}
}

void UCyclingAudioComponent::GenerateBikeAudioChunk(
	float SpeedMps,
	float PowerWatts,
	bool bFlythroughActive,
	float RainFactor)
{
	if (BikeSynthWave == nullptr)
	{
		return;
	}

	// Cap acoustic speed during 248 km/h Flythrough so it feels like a brisk scenic breeze instead of a jet engine.
	const float AcousticSpeed = bFlythroughActive ? FMath::Min(SpeedMps, 12.5f) : FMath::Min(SpeedMps, 22.0f);

	// 1. Crushed-gravel tire roll level & tone (warm earthy band, zero harsh high-end sibilance).
	const float SpeedNorm = FMath::Clamp(AcousticSpeed / 12.0f, 0.0f, 1.5f);
	const float GravelGain = (AcousticSpeed > 0.25f)
		? FMath::Clamp(0.05f + 0.22f * SpeedNorm, 0.0f, 0.30f) * (1.0f + 0.15f * RainFactor)
		: 0.0f;
	const float GravelLpAlpha = FMath::Clamp(0.06f + 0.10f * SpeedNorm, 0.05f, 0.22f); // ~400..1400 Hz warm lowpass
	const float PebbleProb = (AcousticSpeed > 0.3f) ? FMath::Clamp(AcousticSpeed * 0.00018f, 0.0f, 0.0035f) : 0.0f;

	// 2. Aerodynamic wind rush past ears (gentle low rumble, rises above ~22 km/h on fast descents).
	const float WindExcess = FMath::Max(0.0f, AcousticSpeed - 6.0f);
	const float WindGain = FMath::Clamp(WindExcess * WindExcess * 0.0022f, 0.0f, 0.24f);
	constexpr float WindLpAlpha = 0.032f; // Soft warm <250 Hz air rush

	// 3. 36-tooth bicycle freehub ratchet click rate (wheel circumference ~2.12m).
	const float ClickRateHz = FMath::Clamp((AcousticSpeed / 2.12f) * 36.0f, 35.0f, 260.0f);
	const float PhaseStep = ClickRateHz / static_cast<float>(CyclingAudioConst::SampleRate);
	const float FreehubGain = SmoothedCoastFactor * 0.16f;
	constexpr float FreehubOscStep = 2.0f * PI * 2450.0f / static_cast<float>(CyclingAudioConst::SampleRate);

	auto NextRandSigned = [&]() -> float
	{
		// Fast xorshift32 white noise in [-1, 1]
		uint32 X = RngState;
		X ^= X << 13;
		X ^= X >> 17;
		X ^= X << 5;
		RngState = X;
		return (static_cast<float>(X & 0x00FFFFFFu) * (1.0f / 8388608.0f)) - 1.0f;
	};

	int16* OutPtr = ScratchPcm.GetData();
	for (int32 i = 0; i < CyclingAudioConst::ChunkFrames; ++i)
	{
		const float WhiteL = NextRandSigned();
		const float WhiteR = NextRandSigned();

		// Warm crushed-gravel band-pass (lowpass - very slow highpass to remove DC rumble)
		GravelLpL += GravelLpAlpha * (WhiteL - GravelLpL);
		GravelLpR += GravelLpAlpha * (WhiteR - GravelLpR);
		GravelHpL += 0.008f * (GravelLpL - GravelHpL);
		GravelHpR += 0.008f * (GravelLpR - GravelHpR);
		float GravelL = GravelLpL - GravelHpL;
		float GravelR = GravelLpR - GravelHpR;

		// Occasional subtle micro-pebble crunch pops
		if (PebbleProb > 0.0f)
		{
			if (FMath::Abs(WhiteL) > (1.0f - PebbleProb))
			{
				PebbleEnvL = 0.55f;
			}
			if (FMath::Abs(WhiteR) > (1.0f - PebbleProb))
			{
				PebbleEnvR = 0.55f;
			}
		}
		PebbleEnvL *= 0.992f;
		PebbleEnvR *= 0.992f;
		GravelL = (GravelL * (1.0f + PebbleEnvL)) * GravelGain;
		GravelR = (GravelR * (1.0f + PebbleEnvR)) * GravelGain;

		// Soft aerodynamic descent wind rush
		WindLpL += WindLpAlpha * (WhiteL - WindLpL);
		WindLpR += WindLpAlpha * (WhiteR - WindLpR);
		const float WindL = WindLpL * WindGain;
		const float WindR = WindLpR * WindGain;

		// Authentic subtle 36T freehub coasting click
		float HubSample = 0.0f;
		if (FreehubGain > 0.001f)
		{
			FreehubPhase += PhaseStep;
			if (FreehubPhase >= 1.0f)
			{
				FreehubPhase -= 1.0f;
				FreehubEnv = 1.0f;
			}
			FreehubOscPhase += FreehubOscStep;
			if (FreehubOscPhase > 2.0f * PI)
			{
				FreehubOscPhase -= 2.0f * PI;
			}
			// Crisp damped metallic pawl ping (~2.45 kHz + faint 2nd harmonic)
			HubSample = (FMath::Sin(FreehubOscPhase) * 0.75f + FMath::Sin(FreehubOscPhase * 1.92f) * 0.25f) * FreehubEnv * FreehubGain;
			FreehubEnv *= 0.972f;
		}

		const float MixL = FMath::Clamp(GravelL + WindL + HubSample, -0.95f, 0.95f);
		const float MixR = FMath::Clamp(GravelR + WindR + HubSample, -0.95f, 0.95f);

		OutPtr[i * 2 + 0] = static_cast<int16>(MixL * 32767.0f);
		OutPtr[i * 2 + 1] = static_cast<int16>(MixR * 32767.0f);
	}

	BikeSynthWave->QueueAudio(
		reinterpret_cast<const uint8*>(ScratchPcm.GetData()),
		ScratchPcm.Num() * sizeof(int16));
}
