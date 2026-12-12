// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CyclingAudioComponent.generated.h"

class UAudioComponent;
class USoundBase;
class USoundWaveProcedural;

/**
 * Subtle, audiobook-friendly European forest & cycling soundscape.
 * Layers studio Ultra Dynamic Sky nature audio (pine breeze, woodland birds, 3D creek at the bridge,
 * localized NW rain shower) with real-time procedural stereo bike audio (warm crushed-gravel tire roll,
 * gentle descent wind rush, and 36-tooth freehub coasting ratchet).
 */
UCLASS(ClassGroup = (Cycling), meta = (BlueprintSpawnableComponent))
class UNREALCYCLING_API UCyclingAudioComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UCyclingAudioComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Call each frame from ACyclingRiderPawn::Tick with live rider telemetry & world position. */
	void UpdateAudio(
		float DeltaSeconds,
		const FVector& RiderWorldLocation,
		float SpeedMps,
		float PowerWatts,
		bool bFlythroughActive);

	/** Master volume (0.0 .. 1.0). Default 0.35 sits gently under audiobooks/podcasts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Audio", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float MasterVolume = 0.35f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Audio")
	bool bMuted = false;

	UFUNCTION(BlueprintCallable, Category = "Cycling|Audio")
	void SetMuted(bool bNewMuted);

	UFUNCTION(BlueprintCallable, Category = "Cycling|Audio")
	void ToggleMute();

	UFUNCTION(BlueprintCallable, Category = "Cycling|Audio")
	void SetMasterVolume(float NewVolume);

	/** Step MasterVolume up (+1) or down (-1) through clean presets (0%, 15%, 35%, 60%, 85%, 100%). */
	UFUNCTION(BlueprintCallable, Category = "Cycling|Audio")
	float StepMasterVolume(int32 Direction);

private:
	struct FAudioZoneBox
	{
		FVector2D MinXY = FVector2D::ZeroVector;
		FVector2D MaxXY = FVector2D::ZeroVector;
		float FadeCm = 6000.0f;
		float GainScale = 1.0f;
	};

	void DiscoverWorldAudioZones();
	void GenerateBikeAudioChunk(float SpeedMps, float PowerWatts, bool bFlythroughActive, float RainFactor);
	float ComputeRainZoneFactor(const FVector& WorldLocation) const;
	float ComputeWaterZoneFactor(const FVector& WorldLocation, bool& OutIsWaterfall) const;
	static float ComputeBoxDistanceFactor(const FVector& WorldLocation, const FAudioZoneBox& Box);

	TArray<FAudioZoneBox> WaterZones;
	TArray<FAudioZoneBox> WaterfallZones;
	TArray<FAudioZoneBox> RainZones;

	// Studio UDS sound assets (referenced via ConstructorHelpers so Cooker always stages them).
	UPROPERTY()
	TObjectPtr<USoundBase> ForestWindSound;

	UPROPERTY()
	TObjectPtr<USoundBase> ForestBirdsSound;

	UPROPERTY()
	TObjectPtr<USoundBase> CreekWaterSound;

	UPROPERTY()
	TObjectPtr<USoundBase> RainLoopSound;

	// Active runtime audio components attached to owner.
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> ForestWindComp;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> ForestBirdsComp;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> CreekWaterComp;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> RainLoopComp;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> BikeSynthComp;

	UPROPERTY(Transient)
	TObjectPtr<USoundWaveProcedural> BikeSynthWave;

	// Smoothed envelope & DSP state for real-time stereo bike synthesis (44.1 kHz).
	float SmoothedSpeedMps = 0.0f;
	float SmoothedCoastFactor = 0.0f;
	float SmoothedRainFactor = 0.0f;
	float SmoothedCreekFactor = 0.0f;

	uint32 RngState = 0x9E3779B9u;
	float GravelLpL = 0.0f;
	float GravelLpR = 0.0f;
	float GravelHpL = 0.0f;
	float GravelHpR = 0.0f;
	float WindLpL = 0.0f;
	float WindLpR = 0.0f;
	float PebbleEnvL = 0.0f;
	float PebbleEnvR = 0.0f;
	float FreehubPhase = 0.0f;
	float FreehubEnv = 0.0f;
	float FreehubOscPhase = 0.0f;

	TArray<int16> ScratchPcm;
};
