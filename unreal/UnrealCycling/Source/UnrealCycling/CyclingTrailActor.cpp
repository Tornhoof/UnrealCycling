// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingTrailActor.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

ACyclingTrailActor::ACyclingTrailActor()
{
	PrimaryActorTick.bCanEverTick = false;

	TrailSpline = CreateDefaultSubobject<USplineComponent>(TEXT("TrailSpline"));
	RootComponent = TrailSpline;
	TrailSpline->SetClosedLoop(true);

	RoadSurfaceInstances = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RoadSurfaceInstances"));
	RoadSurfaceInstances->SetupAttachment(RootComponent);
	RoadSurfaceInstances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RoadSurfaceInstances->SetCastShadow(false);

	RoadsideMarkerInstances = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RoadsideMarkerInstances"));
	RoadsideMarkerInstances->SetupAttachment(RootComponent);
	RoadsideMarkerInstances->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneMesh(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (PlaneMesh.Succeeded())
	{
		RoadSurfaceInstances->SetStaticMesh(PlaneMesh.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylinderMesh.Succeeded())
	{
		RoadsideMarkerInstances->SetStaticMesh(CylinderMesh.Object);
	}

	PopulateDemoHillLoop();
}

void ACyclingTrailActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	RebuildRoadVisuals();
}

void ACyclingTrailActor::PopulateDemoHillLoop()
{
	if (TrailSpline == nullptr)
	{
		return;
	}

	// ~700m oval-ish undulating forest loop (centimeters).
	// Elevations produce ~0% flat -> +4.5% climb -> +7.5% steeper ramp -> summit -> -5% sweeping descent -> flat.
	const TArray<FVector> LocalPoints = {
		FVector(0.0,       0.0,     0.0),      // Start/finish flat
		FVector(7000.0,    0.0,     50.0),     // Gentle false flat (~+0.7%)
		FVector(14000.0,   2500.0,  380.0),    // Climb onset (~+4.5%)
		FVector(18500.0,   8500.0,  940.0),    // Punchy forest climb (~+7.5%)
		FVector(16500.0,  15000.0, 1280.0),    // Summit approach (~+5%)
		FVector(10000.0,  18500.0, 1320.0),    // Crest / brief flat
		FVector(2000.0,   16500.0,  920.0),    // Fast sweeping descent (~-4.8%)
		FVector(-4500.0,  11000.0,  460.0),    // Continuing descent (~-5.3%)
		FVector(-6500.0,   4500.0,  120.0),    // Bottom of valley (~-4.8%)
		FVector(-4000.0,   -600.0,   10.0)     // Return bend onto start straight
	};

	TrailSpline->ClearSplinePoints(false);
	for (const FVector& Pt : LocalPoints)
	{
		TrailSpline->AddSplinePoint(Pt, ESplineCoordinateSpace::Local, false);
	}

	TrailSpline->SetClosedLoop(true, false);
	TrailSpline->UpdateSpline();
	RebuildRoadVisuals();
}

void ACyclingTrailActor::RebuildRoadVisuals()
{
	if (RoadSurfaceInstances == nullptr || RoadsideMarkerInstances == nullptr || TrailSpline == nullptr)
	{
		return;
	}

	RoadSurfaceInstances->ClearInstances();
	RoadsideMarkerInstances->ClearInstances();
	RoadSurfaceInstances->SetCastShadow(false);

	// Ensure Plane mesh is always active even on existing placed level instances.
	if (UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
	{
		if (RoadSurfaceInstances->GetStaticMesh() != PlaneMesh)
		{
			RoadSurfaceInstances->SetStaticMesh(PlaneMesh);
		}
	}

	if (RoadSurfaceMaterial != nullptr)
	{
		RoadSurfaceInstances->SetMaterial(0, RoadSurfaceMaterial);
	}

	if (!bShowPlaceholderRoad)
	{
		return;
	}

	const float TotalLen = TrailSpline->GetSplineLength();
	if (TotalLen < 100.0f)
	{
		return;
	}

	const float StepCm = FMath::Max(SegmentLengthCm, 100.0f);
	const int32 NumRoadSegments = FMath::CeilToInt(TotalLen / StepCm);
	const float ScaleX = (StepCm * 1.18f) / 100.0f;
	const float ScaleY = RoadWidthCm / 100.0f;

	UWorld* World = GetWorld();
	const FTransform ActorToWorld = GetActorTransform();
	FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(RoadTerrainConform), false, this);

	TArray<FTransform> RoadTransforms;
	RoadTransforms.Reserve(NumRoadSegments);

	for (int32 i = 0; i < NumRoadSegments; ++i)
	{
		const float Dist = FMath::Fmod(i * StepCm, TotalLen);
		FVector WorldPos = TrailSpline->GetLocationAtDistanceAlongSpline(Dist, ESplineCoordinateSpace::World);
		const FVector WorldTangent = TrailSpline->GetTangentAtDistanceAlongSpline(Dist, ESplineCoordinateSpace::World).GetSafeNormal();
		FVector WorldRight = FVector::CrossProduct(FVector::UpVector, WorldTangent).GetSafeNormal();
		FVector WorldUp = FVector::CrossProduct(WorldTangent, WorldRight).GetSafeNormal();

		if (World != nullptr)
		{
			const float HalfProbe = RoadWidthCm * 0.36f;
			FHitResult HitC, HitL, HitR;
			const bool bHitC = World->LineTraceSingleByChannel(
				HitC, WorldPos + FVector(0.0, 0.0, 2000.0), WorldPos - FVector(0.0, 0.0, 2000.0), ECC_WorldStatic, TraceParams);
			const bool bHitL = World->LineTraceSingleByChannel(
				HitL, WorldPos - WorldRight * HalfProbe + FVector(0.0, 0.0, 2000.0), WorldPos - WorldRight * HalfProbe - FVector(0.0, 0.0, 2000.0), ECC_WorldStatic, TraceParams);
			const bool bHitR = World->LineTraceSingleByChannel(
				HitR, WorldPos + WorldRight * HalfProbe + FVector(0.0, 0.0, 2000.0), WorldPos + WorldRight * HalfProbe - FVector(0.0, 0.0, 2000.0), ECC_WorldStatic, TraceParams);

			if (bHitL && bHitR)
			{
				const FVector CrossVec = (HitR.ImpactPoint - HitL.ImpactPoint).GetSafeNormal();
				const FVector TerrainUp = FVector::CrossProduct(WorldTangent, CrossVec).GetSafeNormal();
				if (TerrainUp.Z > 0.5f)
				{
					WorldUp = TerrainUp;
					WorldRight = FVector::CrossProduct(WorldUp, WorldTangent).GetSafeNormal();
				}
				const double MidZ = 0.5 * (HitL.ImpactPoint.Z + HitR.ImpactPoint.Z);
				const double BaseZ = bHitC ? FMath::Max(static_cast<double>(HitC.ImpactPoint.Z), MidZ) : MidZ;
				WorldPos.Z = BaseZ + 4.5;
			}
			else if (bHitC)
			{
				WorldPos.Z = HitC.ImpactPoint.Z + 4.5;
			}
		}

		const FMatrix WorldBasis(WorldTangent, WorldRight, WorldUp, WorldPos);
		const FTransform WorldTransform(WorldBasis.Rotator(), WorldPos, FVector(ScaleX, ScaleY, 1.0f));
		RoadTransforms.Add(WorldTransform.GetRelativeTransform(ActorToWorld));
	}

	RoadSurfaceInstances->AddInstances(RoadTransforms, false);

	// Place roadside guide posts every 15 meters on both sides when enabled.
	if (!bShowRoadsideMarkers)
	{
		return;
	}

	const float PostSpacingCm = 1500.0f;
	const int32 NumPosts = FMath::CeilToInt(TotalLen / PostSpacingCm);
	const float LateralOffset = RoadWidthCm * 0.62f;

	for (int32 i = 0; i < NumPosts; ++i)
	{
		const float Dist = FMath::Fmod(i * PostSpacingCm, TotalLen);
		const FVector LocalPos = TrailSpline->GetLocationAtDistanceAlongSpline(Dist, ESplineCoordinateSpace::Local);
		const FVector Forward = TrailSpline->GetTangentAtDistanceAlongSpline(Dist, ESplineCoordinateSpace::Local).GetSafeNormal();
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Forward).GetSafeNormal();

		const FTransform LeftPost(FRotator::ZeroRotator, LocalPos - Right * LateralOffset + FVector(0.0, 0.0, 90.0), FVector(0.18, 0.18, 1.8));
		const FTransform RightPost(FRotator::ZeroRotator, LocalPos + Right * LateralOffset + FVector(0.0, 0.0, 90.0), FVector(0.18, 0.18, 1.8));
		RoadsideMarkerInstances->AddInstance(LeftPost);
		RoadsideMarkerInstances->AddInstance(RightPost);
	}
}

float ACyclingTrailActor::GetTotalLengthCm() const
{
	return TrailSpline != nullptr ? TrailSpline->GetSplineLength() : 0.0f;
}

void ACyclingTrailActor::SampleAlongTrail(
	float DistanceCm,
	FVector& OutLocation,
	FVector& OutTangent,
	float& OutGradePercent,
	float& OutSignedCurvatureRadPerM) const
{
	if (TrailSpline == nullptr || TrailSpline->GetSplineLength() < 1.0f)
	{
		OutLocation = GetActorLocation();
		OutTangent = FVector::ForwardVector;
		OutGradePercent = 0.0f;
		OutSignedCurvatureRadPerM = 0.0f;
		return;
	}

	const float TotalLen = TrailSpline->GetSplineLength();
	float WrappedDist = FMath::Fmod(DistanceCm, TotalLen);
	if (WrappedDist < 0.0f)
	{
		WrappedDist += TotalLen;
	}

	OutLocation = TrailSpline->GetLocationAtDistanceAlongSpline(WrappedDist, ESplineCoordinateSpace::World);
	OutTangent = TrailSpline->GetTangentAtDistanceAlongSpline(WrappedDist, ESplineCoordinateSpace::World).GetSafeNormal();

	const float Horizontal = FMath::Sqrt(OutTangent.X * OutTangent.X + OutTangent.Y * OutTangent.Y);
	OutGradePercent = FMath::Clamp((OutTangent.Z / FMath::Max(Horizontal, 0.01f)) * 100.0f, -20.0f, 25.0f);

	// Estimate horizontal curvature over a 4-meter lookahead for smooth corner banking.
	constexpr float LookaheadCm = 400.0f;
	const float AheadDist = FMath::Fmod(WrappedDist + LookaheadCm, TotalLen);
	const FVector AheadTangent = TrailSpline->GetTangentAtDistanceAlongSpline(AheadDist, ESplineCoordinateSpace::World).GetSafeNormal();

	const FVector2D DirNow = FVector2D(OutTangent.X, OutTangent.Y).GetSafeNormal();
	const FVector2D DirAhead = FVector2D(AheadTangent.X, AheadTangent.Y).GetSafeNormal();
	const float CrossZ = DirNow.X * DirAhead.Y - DirNow.Y * DirAhead.X;
	const float DotXY = FMath::Clamp(FVector2D::DotProduct(DirNow, DirAhead), -1.0f, 1.0f);
	const float DeltaYawRad = FMath::Atan2(CrossZ, DotXY);

	OutSignedCurvatureRadPerM = DeltaYawRad / (LookaheadCm / 100.0f);
}
