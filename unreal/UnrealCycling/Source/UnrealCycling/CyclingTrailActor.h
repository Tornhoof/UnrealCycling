// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CyclingTrailActor.generated.h"

class USplineComponent;
class UInstancedStaticMeshComponent;
class UMaterialInterface;

/**
 * Defines a closed-loop cycling trail via USplineComponent (also serves as the spline
 * driver for our Phase 2B PCG forest trail carving & foliage scatter graph).
 */
UCLASS(Blueprintable)
class UNREALCYCLING_API ACyclingTrailActor : public AActor
{
	GENERATED_BODY()

public:
	ACyclingTrailActor();

	virtual void OnConstruction(const FTransform& Transform) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Trail")
	TObjectPtr<USplineComponent> TrailSpline;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Trail")
	TObjectPtr<UInstancedStaticMeshComponent> RoadSurfaceInstances;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Trail")
	TObjectPtr<UInstancedStaticMeshComponent> RoadsideMarkerInstances;

	/** Width of the preview road ribbon in centimeters. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	float RoadWidthCm = 420.0f;

	/** Spacing between road ribbon instances along the spline in centimeters. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	float SegmentLengthCm = 250.0f;

	/** Toggle placeholder road tiles (can disable once a landscape spline or sculpted trail replaces them). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	bool bShowPlaceholderRoad = true;

	/** Toggle placeholder roadside guide posts (disable once trees/ferns/rocks line the trail). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	bool bShowRoadsideMarkers = true;

	/** Optional material applied to the road surface ribbon (e.g., 8K Megascans Forest Path). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	TObjectPtr<UMaterialInterface> RoadSurfaceMaterial;

	/** Builds an undulating ~650m closed demo loop with hills (+4%, +7.5%) and a fast descent (-5%). */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Cycling|Trail")
	void PopulateDemoHillLoop();

	/** Rebuilds placeholder road tiles and roadside distance posts along the spline. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Cycling|Trail")
	void RebuildRoadVisuals();

	UFUNCTION(BlueprintPure, Category = "Cycling|Trail")
	float GetTotalLengthCm() const;

	/** Samples world location, forward tangent, road grade (%), and horizontal curvature (rad/m) at DistanceCm. */
	void SampleAlongTrail(
		float DistanceCm,
		FVector& OutLocation,
		FVector& OutTangent,
		float& OutGradePercent,
		float& OutSignedCurvatureRadPerM) const;
};
