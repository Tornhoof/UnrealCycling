// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "AudioMixerBlueprintLibrary.h"
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "CyclingGameMode.generated.h"

UCLASS()
class UNREALCYCLING_API ACyclingGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ACyclingGameMode();

	virtual void StartPlay() override;

private:
	UFUNCTION()
	void OnAudioOutputDevicesObtained(const TArray<FAudioOutputDeviceInfo>& AvailableDevices);

	UFUNCTION()
	void OnAudioDeviceSwapCompleted(const FSwapAudioOutputResult& SwapResult);

	FString PendingAudioDeviceFilter;
};
