// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "CyclingHUD.generated.h"

class ACyclingRiderPawn;
class ACyclingTrailActor;

/**
 * Clean cycling-computer HUD overlay displaying live Watts, Cadence, Virtual Speed,
 * Road Grade, Distance, BLE/UDP bridge status, compact route minimap, and rolling
 * upcoming elevation profile.
 */
UCLASS()
class UNREALCYCLING_API ACyclingHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void EnsureTrailCache(const ACyclingRiderPawn* Rider);
	void DrawCrispText(const FString& Text, const FLinearColor& Color, float X, float Y, int32 FontSizePt, bool bBold = false);
	void DrawMinimapCard(const ACyclingRiderPawn* Rider, float X, float Y, float W, float H, float UiScale);
	void DrawElevationCard(const ACyclingRiderPawn* Rider, float X, float Y, float W, float H, float UiScale);
	void DrawBorderRect(float X, float Y, float W, float H, const FLinearColor& BorderColor, float Thickness = 1.0f);
	static FLinearColor GetGradeColor(float GradePercent);

	TWeakObjectPtr<const ACyclingTrailActor> CachedTrailActor;
	TArray<FVector2D> CachedMapNormPts;
	TArray<float> CachedElevMeters;
	TArray<float> CachedEffectiveGrades;
	float CachedTotalLengthM = 0.0f;
	float CachedMinElevM = 0.0f;
	float CachedMaxElevM = 1.0f;
};
