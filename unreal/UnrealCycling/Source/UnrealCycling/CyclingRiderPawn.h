// Copyright UnrealCycling. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "CyclingUdpProtocol.h"
#include "CyclingRiderPawn.generated.h"

class ACyclingTrailActor;
class UCameraComponent;
class UCyclingAudioComponent;
class USceneComponent;

USTRUCT(BlueprintType)
struct FCyclingLandmark
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Trail")
	float DistanceMeters = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Trail")
	FString Name;
};

/**
 * First-person cycling pawn driven by live KICKR watts (via UCyclingBridgeSubsystem),
 * a physical cycling speed model (gravity + rolling resistance + aerodynamic drag),
 * smooth spline tracking with realistic corner banking, and live road grade streaming
 * back to the smart trainer.
 */
UCLASS(Blueprintable)
class UNREALCYCLING_API ACyclingRiderPawn : public APawn
{
	GENERATED_BODY()

public:
	ACyclingRiderPawn();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Camera")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Camera")
	TObjectPtr<USceneComponent> CameraPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Camera")
	TObjectPtr<UCameraComponent> RiderCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cycling|Audio")
	TObjectPtr<UCyclingAudioComponent> CyclingAudio;

	/** Optional explicit trail reference; auto-finds the first ACyclingTrailActor in the level if left empty. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Trail")
	TObjectPtr<ACyclingTrailActor> TrailActor;

	/** Total rider + bike mass (kg). Overridable via -MassKg=<kg>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float TotalMassKg = 110.0f;

	/** Rolling resistance coefficient (0.0040 fast road/packed gravel, 0.0055-0.0065 loose gravel). Overridable via -Crr=<val>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float RollingResistanceCrr = 0.0040f;

	/** Effective aerodynamic drag area CdA (m^2; ~0.30-0.32 hoods, ~0.36 upright). Overridable via -CdA=<m2>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float DragAreaCdA = 0.32f;

	/** Air density (kg/m^3). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float AirDensityRho = 1.225f;

	/** Headwind (+) / tailwind (-) in m/s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float WindSpeedMps = 0.0f;

	/** Drivetrain efficiency (0.97 typical direct-drive trainer). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float DrivetrainEfficiency = 0.97f;

	/** Trainer difficulty / grade scaling factor (0.60 compresses ~8.4% climbs to ~5.0% while keeping rollers varied). Overridable via -GradeScale=<val>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float GradeScale = 0.60f;

	/** Maximum uphill grade (%) sent to bike physics & smart trainer (default 5.0%). Overridable via -MaxGrade=<pct>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float MaxGradePercent = 5.0f;

	/** Minimum downhill grade (%) sent to bike physics & smart trainer (default -6.0%). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Physics")
	float MinGradePercent = -6.0f;

	/** Converts raw spline grade (%) into the scaled & capped effective grade (%) felt on the KICKR. */
	UFUNCTION(BlueprintPure, Category = "Cycling|Physics")
	float ComputeEffectiveGrade(float RawGradePercent) const;

	/** Current position along the closed trail spline in centimeters. */
	UFUNCTION(BlueprintPure, Category = "Cycling|State")
	float GetDistanceAlongSplineCm() const { return DistanceAlongSplineCm; }

	/** Rider eye height above the trail surface (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Camera")
	float EyeHeightCm = 148.0f;

	/** Max camera lean angle in corners (degrees). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Camera")
	float MaxBankAngleDegrees = 18.0f;

	/** Keyboard fallback test power when holding W/Up without a live trainer (Watts). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Debug")
	float KeyboardTestPowerWatts = 220.0f;

	/** Automated flythrough speed when toggled with [F] in PIE (km/h; 248.3 km/h = 10 min for 41.4 km). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Debug")
	float FlythroughSpeedKmh = 248.3f;

	/** Simulated rider power when running with -SimMode / -SimPower=<W> or toggled with [M] (Watts). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Debug")
	float SimPowerWatts = 220.0f;

	/** Rate at which Unreal sends road grade packets to the UDP bridge (Hz). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cycling|Bridge")
	float GradeSendRateHz = 10.0f;

	/** Jump directly to a specific distance along the trail spline (meters). */
	UFUNCTION(BlueprintCallable, Category = "Cycling|Debug")
	void JumpToDistanceMeters(float TargetMeters, const FString& LandmarkLabel = TEXT(""));

	// Live read-only state for HUD / Blueprints
	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	FCyclingTelemetryState Telemetry;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float VirtualSpeedMps = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float VirtualSpeedKmh = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float EffectivePowerWatts = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float CurrentGradePercent = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float DistanceTraveledMeters = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	int32 CompletedLaps = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bFlythroughActive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bSimPowerActive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bShowHotkeysHelp = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bShowElevationProfile = true;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bShowMinimap = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bPaused = false;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bDlss5Enabled = true;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bDynamicTimeOfDay = true;

	/** Smoothly turns the rider's head toward scenic landmarks & crossing trails as you pass ([L] toggle). */
	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	bool bScenicHeadTurnEnabled = true;

	// Live session statistics (shown cleanly on [P] Pause)
	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Session")
	float SessionElapsedSeconds = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Session")
	float SessionAvgWatts = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Session")
	float SessionMaxWatts = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Session")
	float SessionAvgSpeedKmh = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Session")
	float SessionElevationGainMeters = 0.0f;

	/** Map-specific landmarks used by [1]-[9] hotkeys, [H] help legend, and Next-Landmark HUD pill. */
	UPROPERTY(BlueprintReadOnly, Category = "Cycling|Trail")
	TArray<FCyclingLandmark> RouteLandmarks;

	/** Returns the next upcoming landmark name and remaining distance in meters along the closed loop. */
	bool GetNextLandmark(FString& OutName, float& OutRemainingMeters) const;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	FString StatusBannerText;

	UPROPERTY(BlueprintReadOnly, Category = "Cycling|State")
	float StatusBannerTimeRemaining = 0.0f;

private:
	struct FScenicLookTarget
	{
		float CenterMeters = 0.0f;
		float HalfWindowMeters = 120.0f;
		FVector TargetWorldCm = FVector::ZeroVector;
		float MaxYawDeg = 36.0f;
		float MaxPitchDeg = 8.0f;
	};

	void PopulateRouteLandmarks();
	void UpdateDynamicTimeOfDay(float DeltaSeconds);
	void UpdateScenicHeadTurn(float DeltaSeconds, const FVector& RiderPosCm, const FRotator& BikeRot);
	void HandleDebugHotkeys(const APlayerController* PC);
	void SetStatusBanner(const FString& Message, float DurationSeconds = 3.0f);
	void CloseCapturePipe();

	TArray<FScenicLookTarget> ScenicLookTargets;
	float SmoothedHeadYawDeg = 0.0f;
	float SmoothedHeadPitchDeg = 0.0f;
	bool bHeadTurnInitialized = false;

	float DistanceAlongSplineCm = 0.0f;
	float SmoothedBankDegrees = 0.0f;
	float CadencePhaseRad = 0.0f;
	float TimeSinceLastGradeSend = 0.0f;
	double SessionWattSeconds = 0.0;
	float LastSampledElevMeters = 0.0f;
	bool bHasSampledElev = false;
	TWeakObjectPtr<AActor> UltraDynamicSkyActor;
	float AutoStopAfterMeters = 0.0f;
	bool bAutoStopAfterLap = false;
	FString CaptureFramesDir;
	FString CaptureHDR10OutPath;
	FString CaptureFFmpegPath;
	bool bCaptureEXR = false;
	int32 CaptureWarmupFramesRemaining = 0;
	int32 CaptureFrameIndex = 0;
	FDelegateHandle ScreenshotDelegateHandle;
	FDelegateHandle HDRScreenshotDelegateHandle;
	TSharedPtr<TAtomic<int32>> CaptureInFlightTasks;
	FProcHandle FFmpegProcHandle;
	void* FFmpegStdinWrite = nullptr;
	int32 FFmpegPipedFrames = 0;
	TArray<uint16> FFmpegRgb48Buffer;
	FRotator SmoothedRotation = FRotator::ZeroRotator;
	bool bInitializedTransform = false;
};
