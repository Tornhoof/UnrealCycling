// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingRiderPawn.h"

#include "Async/Async.h"
#include "Async/ParallelFor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "CyclingAudioComponent.h"
#include "CyclingBridgeSubsystem.h"
#include "CyclingTrailActor.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformProcess.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Math/Float16Color.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"
#include "UnrealClient.h"

ACyclingRiderPawn::ACyclingRiderPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessPlayer = EAutoReceiveInput::Player0;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	CameraPivot = CreateDefaultSubobject<USceneComponent>(TEXT("CameraPivot"));
	CameraPivot->SetupAttachment(RootScene);
	CameraPivot->SetRelativeLocation(FVector(0.0, 0.0, EyeHeightCm));

	RiderCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("RiderCamera"));
	RiderCamera->SetupAttachment(CameraPivot);
	RiderCamera->SetFieldOfView(82.0f);

	CyclingAudio = CreateDefaultSubobject<UCyclingAudioComponent>(TEXT("CyclingAudio"));
}

void ACyclingRiderPawn::BeginPlay()
{
	Super::BeginPlay();

	if (TrailActor == nullptr && GetWorld() != nullptr)
	{
		for (TActorIterator<ACyclingTrailActor> It(GetWorld()); It; ++It)
		{
			TrailActor = *It;
			break;
		}
	}

	// Discover Ultra Dynamic Sky actor for optional slow golden-morning -> golden-hour sun progression.
	if (GetWorld() != nullptr)
	{
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (AActor* Candidate = *It)
			{
				const FString ClassName = Candidate->GetClass()->GetName();
				if (ClassName.Contains(TEXT("Ultra_Dynamic_Sky"), ESearchCase::IgnoreCase))
				{
					UltraDynamicSkyActor = Candidate;
					break;
				}
			}
		}
	}

	PopulateRouteLandmarks();

	CameraPivot->SetRelativeLocation(FVector(0.0, 0.0, EyeHeightCm));

	// Parse standalone / PIE command-line simulation & physics options:
	//   -SimMode                -> Realistic physics simulation at SimPowerWatts (default 220W)
	//   -SimPower=<Watts>       -> Enables SimMode at the given watt target (e.g. -SimPower=250)
	//   -Flythrough             -> Constant-speed automated flythrough (default 248.3 km/h = 10 min)
	//   -SimSpeed=<Kmh>         -> Enables Flythrough at a custom speed in km/h (e.g. -SimSpeed=120)
	//   -StartKm=<Km>           -> Start at a specific kilometer along the 41.4 km circuit
	//   -MassKg=<Kg>            -> Rider + bike total mass in kg (default 110.0)
	//   -CdA=<m2>               -> Aerodynamic drag area in m^2 (default 0.32)
	//   -Crr=<Coeff>            -> Rolling resistance coefficient (default 0.0040)
	//   -WindMps=<m/s>          -> Headwind (+) / tailwind (-) in m/s (default 0.0)
	//   -Efficiency=<0.5..1.0>  -> Drivetrain efficiency (default 0.97)
	//   -GradeScale=<0.1..2.0>  -> Trainer difficulty / grade multiplier (default 0.60)
	//   -MaxGrade=<0.5..20.0>   -> Maximum uphill grade (%) felt on KICKR (default 5.0)
	const TCHAR* CmdLine = FCommandLine::Get();
	float ParsedMassKg = 0.0f;
	float ParsedCdA = 0.0f;
	float ParsedCrr = 0.0f;
	float ParsedWindMps = 0.0f;
	float ParsedEfficiency = 0.0f;
	float ParsedGradeScale = 0.0f;
	float ParsedMaxGrade = 0.0f;
	if (FParse::Value(CmdLine, TEXT("MassKg="), ParsedMassKg) && ParsedMassKg >= 30.0f)
	{
		TotalMassKg = FMath::Clamp(ParsedMassKg, 30.0f, 250.0f);
	}
	if (FParse::Value(CmdLine, TEXT("CdA="), ParsedCdA) && ParsedCdA > 0.05f)
	{
		DragAreaCdA = FMath::Clamp(ParsedCdA, 0.15f, 0.80f);
	}
	if (FParse::Value(CmdLine, TEXT("Crr="), ParsedCrr) && ParsedCrr >= 0.001f)
	{
		RollingResistanceCrr = FMath::Clamp(ParsedCrr, 0.001f, 0.030f);
	}
	if (FParse::Value(CmdLine, TEXT("WindMps="), ParsedWindMps))
	{
		WindSpeedMps = FMath::Clamp(ParsedWindMps, -25.0f, 25.0f);
	}
	if (FParse::Value(CmdLine, TEXT("Efficiency="), ParsedEfficiency) && ParsedEfficiency > 0.5f)
	{
		DrivetrainEfficiency = FMath::Clamp(ParsedEfficiency, 0.50f, 1.00f);
	}
	if (FParse::Value(CmdLine, TEXT("GradeScale="), ParsedGradeScale) && ParsedGradeScale > 0.05f)
	{
		GradeScale = FMath::Clamp(ParsedGradeScale, 0.10f, 2.00f);
	}
	if (FParse::Value(CmdLine, TEXT("MaxGrade="), ParsedMaxGrade) && ParsedMaxGrade > 0.1f)
	{
		MaxGradePercent = FMath::Clamp(ParsedMaxGrade, 0.5f, 20.0f);
	}
	float ParsedStopMeters = 0.0f;
	if (FParse::Value(CmdLine, TEXT("StopAfterMeters="), ParsedStopMeters) && ParsedStopMeters > 1.0f)
	{
		AutoStopAfterMeters = ParsedStopMeters;
	}
	bAutoStopAfterLap = FParse::Param(CmdLine, TEXT("StopAfterLap"));
	if (FParse::Param(CmdLine, TEXT("StaticSun")))
	{
		bDynamicTimeOfDay = false;
	}

	// Optional direct HDR10 MP4 pipe (-CaptureHDR10Out=<path.mp4> [-CaptureFFmpegPath=<ffmpeg.exe>] [-CaptureWarmup=<frames>])
	// OR frame-sequence capture (-CaptureFramesDir=<dir> [-CaptureEXR] [-CaptureWarmup=<frames>]).
	FParse::Value(CmdLine, TEXT("CaptureHDR10Out="), CaptureHDR10OutPath);
	FParse::Value(CmdLine, TEXT("CaptureFramesDir="), CaptureFramesDir);
	if (!CaptureHDR10OutPath.IsEmpty())
	{
		CaptureFFmpegPath = TEXT("ffmpeg");
		FParse::Value(CmdLine, TEXT("CaptureFFmpegPath="), CaptureFFmpegPath);
		CaptureWarmupFramesRemaining = 260;
		FParse::Value(CmdLine, TEXT("CaptureWarmup="), CaptureWarmupFramesRemaining);
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(CaptureHDR10OutPath), true);

		HDRScreenshotDelegateHandle = UGameViewportClient::OnHDRScreenshotCaptured().AddLambda(
			[this](int32 Width, int32 Height, const TArray<FLinearColor>& BitmapHDR)
			{
				if (Width <= 0 || Height <= 0 || BitmapHDR.Num() != Width * Height)
				{
					return;
				}

				// Lazy-spawn ffmpeg on frame 1 with exact viewport dimensions
				if (!FFmpegProcHandle.IsValid())
				{
					void* StdinRead = nullptr;
					void* StdinWrite = nullptr;
					if (!FPlatformProcess::CreatePipe(StdinRead, StdinWrite, /*bWritePipeLocal=*/ true))
					{
						UE_LOG(LogTemp, Error, TEXT("[CaptureHDR10] Failed to create stdin pipe for ffmpeg!"));
						return;
					}

					const FString FFmpegArgs = FString::Printf(
						TEXT("-y -loglevel error -f rawvideo -pix_fmt rgb48le -s %dx%d -r 60 -i pipe:0 ")
						TEXT("-vf \"zscale=min=gbr:rin=full:pin=bt2020:tin=smpte2084:m=bt2020nc:r=limited:p=bt2020:t=smpte2084,format=p010le\" ")
						TEXT("-c:v hevc_nvenc -profile:v main10 -pix_fmt p010le -preset p7 -tune hq ")
						TEXT("-rc vbr -cq 17 -maxrate 80M -bufsize 160M ")
						TEXT("-color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc -color_range tv ")
						TEXT("-tag:v hvc1 -movflags +faststart \"%s\""),
						Width, Height, *CaptureHDR10OutPath);

					FFmpegProcHandle = FPlatformProcess::CreateProc(
						*CaptureFFmpegPath,
						*FFmpegArgs,
						/*bLaunchDetached=*/ false,
						/*bLaunchHidden=*/ true,
						/*bLaunchReallyHidden=*/ true,
						nullptr,
						0,
						nullptr,
						/*PipeWriteChild=*/ nullptr,
						/*PipeReadChild=*/ StdinRead,
						/*PipeStdErrChild=*/ nullptr);

					// Close read end in parent immediately so EOF propagates cleanly when we close StdinWrite
					FPlatformProcess::ClosePipe(StdinRead, nullptr);

					if (!FFmpegProcHandle.IsValid())
					{
						FPlatformProcess::ClosePipe(nullptr, StdinWrite);
						UE_LOG(LogTemp, Error, TEXT("[CaptureHDR10] Failed to launch ffmpeg at '%s'!"), *CaptureFFmpegPath);
						return;
					}
					FFmpegStdinWrite = StdinWrite;
					FFmpegRgb48Buffer.SetNumUninitialized(Width * Height * 3);
					UE_LOG(LogTemp, Display, TEXT("[CaptureHDR10] Started direct HDR10 pipe (%dx%d @ 60fps -> %s)"), Width, Height, *CaptureHDR10OutPath);
				}

				if (FFmpegStdinWrite == nullptr)
				{
					return;
				}

				++FFmpegPipedFrames;
				const bool bLogStats = (FFmpegPipedFrames <= 3 || (FFmpegPipedFrames % 300) == 0);
				float PeakNits = 0.0f;
				float MinVal = FLT_MAX;

				// Parallel ITU-R BT.709 linear scRGB (1.0 = 80 nits) -> BT.2020 linear -> SMPTE ST.2084 PQ (16-bit rgb48le)
				const FLinearColor* SrcData = BitmapHDR.GetData();
				uint16* DstData = FFmpegRgb48Buffer.GetData();
				ParallelFor(Height, [Width, SrcData, DstData](int32 Y)
				{
					constexpr float M1 = 0.1593017578125f;
					constexpr float M2 = 78.84375f;
					constexpr float C1 = 0.8359375f;
					constexpr float C2 = 18.8515625f;
					constexpr float C3 = 18.6875f;
					constexpr float ScRgbToPqNorm = 80.0f / 10000.0f;

					const FLinearColor* RowSrc = SrcData + static_cast<int64>(Y) * Width;
					uint16* RowDst = DstData + static_cast<int64>(Y) * Width * 3;
					for (int32 X = 0; X < Width; ++X)
					{
						const float R709 = RowSrc[X].R;
						const float G709 = RowSrc[X].G;
						const float B709 = RowSrc[X].B;

						const float R2020 = FMath::Clamp((0.6274040f * R709 + 0.3292820f * G709 + 0.0433136f * B709) * ScRgbToPqNorm, 0.0f, 1.0f);
						const float G2020 = FMath::Clamp((0.0690970f * R709 + 0.9195400f * G709 + 0.0113612f * B709) * ScRgbToPqNorm, 0.0f, 1.0f);
						const float B2020 = FMath::Clamp((0.0163916f * R709 + 0.0880132f * G709 + 0.8955950f * B709) * ScRgbToPqNorm, 0.0f, 1.0f);

						auto EncodePQ16 = [](float L) -> uint16
						{
							if (L <= 0.0f) return 0;
							const float Lm1 = FMath::Pow(L, M1);
							const float Pq = FMath::Pow((C1 + C2 * Lm1) / (1.0f + C3 * Lm1), M2);
							return static_cast<uint16>(FMath::Clamp(FMath::RoundToInt(Pq * 65535.0f), 0, 65535));
						};

						RowDst[X * 3 + 0] = EncodePQ16(R2020);
						RowDst[X * 3 + 1] = EncodePQ16(G2020);
						RowDst[X * 3 + 2] = EncodePQ16(B2020);
					}
				});

				if (bLogStats)
				{
					const int32 TotalPx = Width * Height;
					for (int32 i = 0; i < TotalPx; i += 16)
					{
						const float Hi = FMath::Max3(SrcData[i].R, SrcData[i].G, SrcData[i].B) * 80.0f;
						const float Lo = FMath::Min3(SrcData[i].R, SrcData[i].G, SrcData[i].B);
						if (Hi > PeakNits) PeakNits = Hi;
						if (Lo < MinVal) MinVal = Lo;
					}
					UE_LOG(LogTemp, Display, TEXT("[CaptureHDR10] Piped frame %06d (%dx%d) | min_scRGB=%.4f peak~%.0f nits"),
						FFmpegPipedFrames, Width, Height, MinVal, PeakNits);
				}

				const uint8* RawBytes = reinterpret_cast<const uint8*>(FFmpegRgb48Buffer.GetData());
				const int64 TotalBytes = static_cast<int64>(FFmpegRgb48Buffer.Num()) * sizeof(uint16);
				int64 Offset = 0;
				while (Offset < TotalBytes)
				{
					const int32 Chunk = static_cast<int32>(FMath::Min<int64>(1024 * 1024, TotalBytes - Offset));
					int32 Written = 0;
					if (!FPlatformProcess::WritePipe(FFmpegStdinWrite, RawBytes + Offset, Chunk, &Written) || Written <= 0)
					{
						UE_LOG(LogTemp, Error, TEXT("[CaptureHDR10] Pipe write failed at frame %d (offset %lld/%lld)!"), FFmpegPipedFrames, Offset, TotalBytes);
						CloseCapturePipe();
						break;
					}
					Offset += Written;
				}
			});

		ScreenshotDelegateHandle = UGameViewportClient::OnScreenshotCaptured().AddLambda(
			[](int32 Width, int32 Height, const TArray<FColor>& Bitmap)
			{
				static int32 WarnCount = 0;
				if (++WarnCount <= 3)
				{
					UE_LOG(LogTemp, Error,
						TEXT("[CaptureHDR10] WARNING: Viewport fell back to 8-bit SDR (%dx%d)! Enable Windows HDR & r.HDR.EnableHDROutput 1."),
						Width, Height);
				}
			});
	}
	else if (!CaptureFramesDir.IsEmpty())
	{
		bCaptureEXR = FParse::Param(CmdLine, TEXT("CaptureEXR"));
		CaptureWarmupFramesRemaining = 60;
		FParse::Value(CmdLine, TEXT("CaptureWarmup="), CaptureWarmupFramesRemaining);
		IFileManager::Get().MakeDirectory(*CaptureFramesDir, true);
		CaptureInFlightTasks = MakeShared<TAtomic<int32>>(0);

		if (UGameViewportClient* GVC = GetWorld() != nullptr ? GetWorld()->GetGameViewport() : nullptr)
		{
			const FString OutDirCopy = CaptureFramesDir;
			TSharedPtr<TAtomic<int32>> FrameCounter = MakeShared<TAtomic<int32>>(0);
			TSharedPtr<TAtomic<int32>> InFlight = CaptureInFlightTasks;

			if (bCaptureEXR)
			{
				HDRScreenshotDelegateHandle = UGameViewportClient::OnHDRScreenshotCaptured().AddLambda(
					[OutDirCopy, FrameCounter, InFlight](int32 Width, int32 Height, const TArray<FLinearColor>& BitmapHDR)
					{
						// Backpressure: cap queued 4K EXR encodes so RAM stays bounded (<1 GB) across 30k+ frame runs
						while (InFlight->Load() >= 8)
						{
							FPlatformProcess::Sleep(0.005f);
						}

						const int32 Idx = ++(*FrameCounter);
						const int32 NumPixels = BitmapHDR.Num();
						TArray<FFloat16Color> HalfPixels;
						HalfPixels.SetNumUninitialized(NumPixels);

						float MaxChan = 0.0f;
						float MinChan = FLT_MAX;
						int32 Above1Count = 0;
						const bool bLogStats = (Idx <= 3 || (Idx % 300) == 0);

						for (int32 i = 0; i < NumPixels; ++i)
						{
							const FLinearColor& Src = BitmapHDR[i];
							if (bLogStats)
							{
								const float Peak = FMath::Max3(Src.R, Src.G, Src.B);
								const float Low = FMath::Min3(Src.R, Src.G, Src.B);
								if (Peak > MaxChan) MaxChan = Peak;
								if (Low < MinChan) MinChan = Low;
								if (Peak > 1.0f) ++Above1Count;
							}
							HalfPixels[i] = FFloat16Color(FLinearColor(Src.R, Src.G, Src.B, 1.0f));
						}

						if (bLogStats)
						{
							const float AbovePct = NumPixels > 0 ? (100.0f * Above1Count / static_cast<float>(NumPixels)) : 0.0f;
							UE_LOG(LogTemp, Display,
								TEXT("[CaptureEXR] Frame %06d (%dx%d) scRGB linear: min=%.4f max=%.3f (~%.0f nits @ 80nit/1.0), >1.0=%.2f%%"),
								Idx, Width, Height, MinChan, MaxChan, MaxChan * 80.0f, AbovePct);
						}

						const FString FilePath = FString::Printf(TEXT("%s/frame_%06d.exr"), *OutDirCopy, Idx);
						++(*InFlight);
						Async(EAsyncExecution::ThreadPool, [Width, Height, Pixels = MoveTemp(HalfPixels), FilePath, InFlight]()
						{
							IImageWrapperModule& ImgMod = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
							TSharedPtr<IImageWrapper> Wrapper = ImgMod.CreateImageWrapper(EImageFormat::EXR);
							if (Wrapper.IsValid() && Wrapper->SetRaw(Pixels.GetData(), static_cast<int64>(Pixels.Num()) * sizeof(FFloat16Color), Width, Height, ERGBFormat::RGBAF, 16))
							{
								const TArray64<uint8>& ExrBytes = Wrapper->GetCompressed(0);
								FFileHelper::SaveArrayToFile(ExrBytes, *FilePath);
							}
							--(*InFlight);
						});
					});

				// Diagnostic fallback if viewport swapchain is NOT in HDR mode (GetSceneHDREnabled() == false)
				ScreenshotDelegateHandle = UGameViewportClient::OnScreenshotCaptured().AddLambda(
					[FrameCounter](int32 Width, int32 Height, const TArray<FColor>& Bitmap)
					{
						const int32 Idx = ++(*FrameCounter);
						if (Idx <= 3)
						{
							UE_LOG(LogTemp, Error,
								TEXT("[CaptureEXR] WARNING: Frame %06d fell back to 8-bit SDR OnScreenshotCaptured (%dx%d)! Ensure r.HDR.EnableHDROutput 1 is active on an HDR display."),
								Idx, Width, Height);
						}
					});
			}
			else
			{
				ScreenshotDelegateHandle = GVC->OnScreenshotCaptured().AddLambda(
					[OutDirCopy, FrameCounter, InFlight](int32 Width, int32 Height, const TArray<FColor>& Bitmap)
					{
						while (InFlight->Load() >= 12)
						{
							FPlatformProcess::Sleep(0.005f);
						}
						const int32 Idx = ++(*FrameCounter);
						TArray<FColor> PixelsCopy = Bitmap;
						const FString FilePath = FString::Printf(TEXT("%s/frame_%06d.jpg"), *OutDirCopy, Idx);
						++(*InFlight);
						Async(EAsyncExecution::ThreadPool, [Width, Height, Pixels = MoveTemp(PixelsCopy), FilePath, InFlight]()
						{
							IImageWrapperModule& ImgMod = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
							TSharedPtr<IImageWrapper> Wrapper = ImgMod.CreateImageWrapper(EImageFormat::JPEG);
							if (Wrapper.IsValid() && Wrapper->SetRaw(Pixels.GetData(), Pixels.Num() * sizeof(FColor), Width, Height, ERGBFormat::BGRA, 8))
							{
								const TArray64<uint8>& JpegBytes = Wrapper->GetCompressed(95);
								FFileHelper::SaveArrayToFile(JpegBytes, *FilePath);
							}
							--(*InFlight);
						});
					});
			}
		}
	}

	if (CyclingAudio != nullptr)
	{
		float ParsedVolume = 0.0f;
		if (FParse::Value(CmdLine, TEXT("Volume="), ParsedVolume))
		{
			CyclingAudio->SetMasterVolume(ParsedVolume);
		}
		if (FParse::Param(CmdLine, TEXT("Mute")))
		{
			CyclingAudio->SetMuted(true);
		}
	}

	float ParsedPower = 0.0f;
	float ParsedSpeed = 0.0f;
	float ParsedStartKm = -1.0f;

	const bool bHasSimMode = FParse::Param(CmdLine, TEXT("SimMode"));
	const bool bHasFlythrough = FParse::Param(CmdLine, TEXT("Flythrough"));
	const bool bHasSimPower = FParse::Value(CmdLine, TEXT("SimPower="), ParsedPower);
	const bool bHasSimSpeed = FParse::Value(CmdLine, TEXT("SimSpeed="), ParsedSpeed);
	const bool bHasStartKm = FParse::Value(CmdLine, TEXT("StartKm="), ParsedStartKm);

	if (bHasStartKm && ParsedStartKm >= 0.0f)
	{
		JumpToDistanceMeters(ParsedStartKm * 1000.0f);
	}

	if (bHasFlythrough || bHasSimSpeed)
	{
		if (bHasSimSpeed && ParsedSpeed > 1.0f)
		{
			FlythroughSpeedKmh = FMath::Clamp(ParsedSpeed, 5.0f, 500.0f);
		}
		bFlythroughActive = true;
		bSimPowerActive = false;
		SetStatusBanner(FString::Printf(TEXT("FLYTHROUGH MODE  |  %.1f km/h  ([ / ] speed, [1-9] landmarks, [H] help)"), FlythroughSpeedKmh), 5.0f);
	}
	else if (bHasSimMode || bHasSimPower)
	{
		if (bHasSimPower && ParsedPower > 0.0f)
		{
			SimPowerWatts = FMath::Clamp(ParsedPower, 50.0f, 1500.0f);
		}
		bSimPowerActive = true;
		bFlythroughActive = false;
		SetStatusBanner(FString::Printf(TEXT("SIMULATION MODE  |  %.0f W physics  ([M] toggle, [1-9] landmarks, [H] help)"), SimPowerWatts), 5.0f);
	}

	if (!CaptureFramesDir.IsEmpty() || !CaptureHDR10OutPath.IsEmpty())
	{
		StatusBannerTimeRemaining = 0.0f;
	}
}

void ACyclingRiderPawn::CloseCapturePipe()
{
	if (FFmpegStdinWrite != nullptr)
	{
		FPlatformProcess::ClosePipe(nullptr, FFmpegStdinWrite);
		FFmpegStdinWrite = nullptr;
	}
	if (FFmpegProcHandle.IsValid())
	{
		UE_LOG(LogTemp, Display, TEXT("[CaptureHDR10] Closing pipe and waiting for ffmpeg to finalize (%d frames)..."), FFmpegPipedFrames);
		FPlatformProcess::WaitForProc(FFmpegProcHandle);
		int32 RetCode = -1;
		FPlatformProcess::GetProcReturnCode(FFmpegProcHandle, &RetCode);
		FPlatformProcess::CloseProc(FFmpegProcHandle);
		UE_LOG(LogTemp, Display, TEXT("[CaptureHDR10] ffmpeg finalized %d frames (exit code %d) -> %s"), FFmpegPipedFrames, RetCode, *CaptureHDR10OutPath);
	}
	FFmpegRgb48Buffer.Empty();
}

void ACyclingRiderPawn::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (ScreenshotDelegateHandle.IsValid())
	{
		UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotDelegateHandle);
		ScreenshotDelegateHandle.Reset();
	}
	if (HDRScreenshotDelegateHandle.IsValid())
	{
		UGameViewportClient::OnHDRScreenshotCaptured().Remove(HDRScreenshotDelegateHandle);
		HDRScreenshotDelegateHandle.Reset();
	}
	if (CaptureInFlightTasks.IsValid())
	{
		const double WaitStart = FPlatformTime::Seconds();
		while (CaptureInFlightTasks->Load() > 0 && (FPlatformTime::Seconds() - WaitStart) < 20.0)
		{
			FPlatformProcess::Sleep(0.01f);
		}
	}
	CloseCapturePipe();
	Super::EndPlay(EndPlayReason);
}

void ACyclingRiderPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.001f, 0.1f);

	UCyclingBridgeSubsystem* Bridge = GetGameInstance() != nullptr
		? GetGameInstance()->GetSubsystem<UCyclingBridgeSubsystem>()
		: nullptr;

	if (Bridge != nullptr)
	{
		Telemetry = Bridge->GetLatestTelemetry();
	}

	// Determine effective power: prefer live KICKR/bridge telemetry, fallback to SimMode or W/Up test key.
	float InputPower = Telemetry.bBridgeAlive ? FMath::Max(0.0f, Telemetry.PowerWatts) : 0.0f;
	if (bSimPowerActive)
	{
		InputPower = FMath::Max(InputPower, SimPowerWatts);
	}
	bool bBraking = false;

	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		HandleDebugHotkeys(PC);

		if (PC->IsInputKeyDown(EKeys::W) || PC->IsInputKeyDown(EKeys::Up))
		{
			InputPower = FMath::Max(InputPower, KeyboardTestPowerWatts);
		}
		if (PC->IsInputKeyDown(EKeys::S) || PC->IsInputKeyDown(EKeys::SpaceBar))
		{
			bBraking = true;
			bFlythroughActive = false;
			bSimPowerActive = false;
		}
	}

	if (StatusBannerTimeRemaining > 0.0f)
	{
		StatusBannerTimeRemaining = FMath::Max(0.0f, StatusBannerTimeRemaining - ClampedDt);
	}

	if (bPaused)
	{
		if (CyclingAudio != nullptr)
		{
			CyclingAudio->UpdateAudio(ClampedDt, GetActorLocation(), 0.0f, 0.0f, true);
		}
		TimeSinceLastGradeSend += ClampedDt;
		const float SendInterval = 1.0f / FMath::Max(GradeSendRateHz, 1.0f);
		if (Bridge != nullptr && TimeSinceLastGradeSend >= SendInterval)
		{
			TimeSinceLastGradeSend = 0.0f;
			const float Cw = 0.5f * AirDensityRho * DragAreaCdA;
			Bridge->SendSimulationParameters(0.0f, 0.0f, RollingResistanceCrr, Cw);
		}
		return;
	}

	// Hold rider at start while warmup frames settle World Partition / Nanite / Lumen before capturing.
	// Snap pawn to the trail start pose immediately so World Partition streams the actual Trailhead tiles during warmup!
	if ((!CaptureFramesDir.IsEmpty() || !CaptureHDR10OutPath.IsEmpty()) && CaptureWarmupFramesRemaining > 0)
	{
		if (!bInitializedTransform && TrailActor != nullptr)
		{
			FVector StartLoc, StartTan;
			float StartGrade = 0.0f, StartCurv = 0.0f;
			TrailActor->SampleAlongTrail(DistanceAlongSplineCm, StartLoc, StartTan, StartGrade, StartCurv);
			FRotator StartRot = StartTan.Rotation();
			StartRot.Pitch = FMath::Clamp(StartRot.Pitch - 2.0f, -14.0f, 12.0f);
			StartRot.Roll = 0.0f;
			SmoothedRotation = StartRot;
			bInitializedTransform = true;
			SetActorLocationAndRotation(StartLoc, StartRot);
		}
		--CaptureWarmupFramesRemaining;
		return;
	}

	EffectivePowerWatts = InputPower;

	// Sample current trail geometry & grade.
	FVector TrailLocation = GetActorLocation();
	FVector TrailTangent = GetActorForwardVector();
	float GradePercent = 0.0f;
	float CurvatureRadPerM = 0.0f;

	if (TrailActor != nullptr)
	{
		TrailActor->SampleAlongTrail(
			DistanceAlongSplineCm,
			TrailLocation,
			TrailTangent,
			GradePercent,
			CurvatureRadPerM);
	}

	GradePercent = ComputeEffectiveGrade(GradePercent);
	CurrentGradePercent = GradePercent;

	// Measure upcoming peak curvature (+12m and +28m ahead) so tight hairpins slow gracefully with zero whiplash.
	float PeakUpcomingCurvature = FMath::Abs(CurvatureRadPerM);
	if (TrailActor != nullptr)
	{
		FVector ProbeLoc, ProbeTan;
		float ProbeGrade = 0.0f;
		float ProbeCurv12 = 0.0f;
		float ProbeCurv28 = 0.0f;
		TrailActor->SampleAlongTrail(DistanceAlongSplineCm + 1200.0f, ProbeLoc, ProbeTan, ProbeGrade, ProbeCurv12);
		TrailActor->SampleAlongTrail(DistanceAlongSplineCm + 2800.0f, ProbeLoc, ProbeTan, ProbeGrade, ProbeCurv28);
		PeakUpcomingCurvature = FMath::Max3(PeakUpcomingCurvature, FMath::Abs(ProbeCurv12), FMath::Abs(ProbeCurv28));
	}

	if (bFlythroughActive)
	{
		float TargetFlyMps = FMath::Clamp(FlythroughSpeedKmh / 3.6f, 5.0f, 150.0f);
		// Gently ease speed through tight hairpins (e.g. spiral turnaround at km 20.6) so the camera glides smoothly.
		if (PeakUpcomingCurvature > 0.012f)
		{
			const float SafeCornerMps = FMath::Sqrt(3.8f / PeakUpcomingCurvature);
			TargetFlyMps = FMath::Min(TargetFlyMps, FMath::Max(SafeCornerMps, 12.0f));
		}
		VirtualSpeedMps = FMath::FInterpTo(VirtualSpeedMps, TargetFlyMps, ClampedDt, 3.0f);
	}
	else
	{
		// Physical cycling speed integration (Martin et al. power-balance model).
		constexpr float Gravity = 9.80665f;
		const float SlopeRad = FMath::Atan(GradePercent * 0.01f);
		const float SinSlope = FMath::Sin(SlopeRad);
		const float CosSlope = FMath::Cos(SlopeRad);

		const float Mass = FMath::Max(TotalMassKg, 30.0f);
		const float GravityForce = Mass * Gravity * SinSlope;
		const float RollingForce = RollingResistanceCrr * Mass * Gravity * CosSlope;
		const float ApparentWind = VirtualSpeedMps + WindSpeedMps;
		const float AeroForce = 0.5f * AirDensityRho * DragAreaCdA * ApparentWind * FMath::Abs(ApparentWind);

		// Smooth low-speed drive force cap so starting from 0 m/s feels realistic without division by zero.
		const float DriveForce = (EffectivePowerWatts > 0.5f)
			? (DrivetrainEfficiency * EffectivePowerWatts) / FMath::Max(VirtualSpeedMps, 1.8f)
			: 0.0f;

		// Natural gravel cornering moderation on tight hairpins (~0.38g lateral grip limit).
		float CornerBrakeForce = 0.0f;
		if (PeakUpcomingCurvature > 0.025f)
		{
			const float SafeGravelMps = FMath::Max(FMath::Sqrt(3.7f / PeakUpcomingCurvature), 4.5f);
			if (VirtualSpeedMps > SafeGravelMps)
			{
				CornerBrakeForce = Mass * FMath::Min((VirtualSpeedMps - SafeGravelMps) * 1.8f, 4.5f);
			}
		}

		const float BrakeForce = (bBraking ? (Mass * 5.0f) : 0.0f) + CornerBrakeForce;
		const float NetForce = DriveForce - GravityForce - RollingForce - AeroForce - BrakeForce;
		const float AccelMps2 = NetForce / Mass;

		VirtualSpeedMps = FMath::Clamp(VirtualSpeedMps + AccelMps2 * ClampedDt, 0.0f, 28.0f);
		if (VirtualSpeedMps < 0.08f && EffectivePowerWatts < 1.0f && GradePercent >= 0.0f)
		{
			VirtualSpeedMps = 0.0f;
		}
	}

	VirtualSpeedKmh = VirtualSpeedMps * 3.6f;

	// Advance along the trail spline.
	const float DeltaMeters = VirtualSpeedMps * ClampedDt;
	DistanceTraveledMeters += DeltaMeters;

	// Track real riding session stats (excluding automated flythrough).
	if (!bFlythroughActive && (VirtualSpeedMps > 0.3f || EffectivePowerWatts > 5.0f))
	{
		SessionElapsedSeconds += ClampedDt;
		SessionWattSeconds += static_cast<double>(EffectivePowerWatts) * static_cast<double>(ClampedDt);
		SessionAvgWatts = static_cast<float>(SessionWattSeconds / FMath::Max(static_cast<double>(SessionElapsedSeconds), 1.0));
		SessionMaxWatts = FMath::Max(SessionMaxWatts, EffectivePowerWatts);
		SessionAvgSpeedKmh = (DistanceTraveledMeters / FMath::Max(SessionElapsedSeconds, 1.0f)) * 3.6f;

		const float CurElevM = static_cast<float>(TrailLocation.Z) * 0.01f;
		if (bHasSampledElev && CurElevM > LastSampledElevMeters)
		{
			const float Dz = CurElevM - LastSampledElevMeters;
			if (Dz < 5.0f) // ignore instant landmark jumps
			{
				SessionElevationGainMeters += Dz;
			}
		}
		LastSampledElevMeters = CurElevM;
		bHasSampledElev = true;
	}

	if (bDynamicTimeOfDay && !bFlythroughActive)
	{
		UpdateDynamicTimeOfDay(ClampedDt);
	}

	if ((AutoStopAfterMeters > 0.0f && DistanceTraveledMeters >= AutoStopAfterMeters) ||
		(bAutoStopAfterLap && CompletedLaps >= 1))
	{
		if (CaptureInFlightTasks.IsValid())
		{
			const double WaitStart = FPlatformTime::Seconds();
			while (CaptureInFlightTasks->Load() > 0 && (FPlatformTime::Seconds() - WaitStart) < 20.0)
			{
				FPlatformProcess::Sleep(0.01f);
			}
		}
		CloseCapturePipe();
		if (APlayerController* PCQuit = Cast<APlayerController>(GetController()))
		{
			UKismetSystemLibrary::QuitGame(GetWorld(), PCQuit, EQuitPreference::Quit, false);
		}
		else
		{
			FPlatformMisc::RequestExit(false);
		}
		return;
	}

	if (TrailActor != nullptr)
	{
		const float TotalLenCm = TrailActor->GetTotalLengthCm();
		if (TotalLenCm > 1.0f)
		{
			DistanceAlongSplineCm += DeltaMeters * 100.0f;
			while (DistanceAlongSplineCm >= TotalLenCm)
			{
				DistanceAlongSplineCm -= TotalLenCm;
				CompletedLaps++;
			}
		}

		// Re-sample at the new position for exact frame-accurate camera placement.
		TrailActor->SampleAlongTrail(
			DistanceAlongSplineCm,
			TrailLocation,
			TrailTangent,
			GradePercent,
			CurvatureRadPerM);
		CurrentGradePercent = ComputeEffectiveGrade(GradePercent);

		// Speed-adaptive human look-ahead gaze (12m..26m ahead) so the camera naturally leads into curves with zero whiplash.
		const float LookAheadCm = FMath::Clamp(VirtualSpeedMps * 125.0f, 1200.0f, 2600.0f);
		FVector MidLoc, MidTan, FarLoc, FarTan;
		float TmpGrade = 0.0f, MidCurv = 0.0f, FarCurv = 0.0f;
		TrailActor->SampleAlongTrail(DistanceAlongSplineCm + LookAheadCm * 0.45f, MidLoc, MidTan, TmpGrade, MidCurv);
		TrailActor->SampleAlongTrail(DistanceAlongSplineCm + LookAheadCm, FarLoc, FarTan, TmpGrade, FarCurv);

		const FVector DirMid = (MidLoc - TrailLocation).GetSafeNormal();
		const FVector DirFar = (FarLoc - TrailLocation).GetSafeNormal();
		FVector GazeDir = (DirMid * 0.40f + DirFar * 0.60f).GetSafeNormal();
		if (GazeDir.IsNearlyZero())
		{
			GazeDir = TrailTangent;
		}

		// Smooth averaged curvature & gentle lean angle so horizon banking never snaps sideways in hairpins.
		constexpr float BankGravity = 9.80665f;
		const float AvgCurv = (CurvatureRadPerM * 0.4f + MidCurv * 0.4f + FarCurv * 0.2f);
		const float EffectiveBankMax = bFlythroughActive ? 5.0f : FMath::Min(MaxBankAngleDegrees, 11.0f);
		const float BankSpeed = FMath::Min(VirtualSpeedMps, bFlythroughActive ? 11.0f : 14.0f);
		const float TargetBankRad = FMath::Atan((BankSpeed * BankSpeed * AvgCurv) / BankGravity);
		const float TargetBankDeg = FMath::Clamp(
			FMath::RadiansToDegrees(TargetBankRad),
			-EffectiveBankMax,
			EffectiveBankMax);
		SmoothedBankDegrees = FMath::FInterpTo(SmoothedBankDegrees, TargetBankDeg, ClampedDt, 2.2f);

		FRotator TargetRot = GazeDir.Rotation();
		TargetRot.Pitch = FMath::Clamp(TargetRot.Pitch - 2.0f, -14.0f, 12.0f);
		TargetRot.Roll = SmoothedBankDegrees;

		if (!bInitializedTransform)
		{
			SmoothedRotation = TargetRot;
			bInitializedTransform = true;
		}
		else
		{
			// Shortest-arc quaternion slerp with an angular-velocity cap (prevents +-180 deg wrap spikes & hairpin whiplash).
			const FQuat CurQ = SmoothedRotation.Quaternion();
			FQuat TgtQ = TargetRot.Quaternion();
			if ((CurQ | TgtQ) < 0.0f)
			{
				TgtQ = -TgtQ;
			}
			const float AngleRad = CurQ.AngularDistance(TgtQ);
			if (AngleRad > KINDA_SMALL_NUMBER)
			{
				const float Stiffness = bFlythroughActive ? 4.2f : 3.4f;
				const float ExpAlpha = 1.0f - FMath::Exp(-Stiffness * ClampedDt);
				const float MaxStepRad = FMath::DegreesToRadians(bFlythroughActive ? 68.0f : 52.0f) * ClampedDt;
				const float MaxAlpha = FMath::Clamp(MaxStepRad / AngleRad, 0.0f, 1.0f);
				const float FinalAlpha = FMath::Min(ExpAlpha, MaxAlpha);
				SmoothedRotation = FQuat::Slerp(CurQ, TgtQ, FinalAlpha).Rotator();
			}
		}

		SetActorLocationAndRotation(TrailLocation, SmoothedRotation);

		// Gentle automatic head-turn glance toward scenic landmarks & crossing forest paths ([L] toggle).
		UpdateScenicHeadTurn(ClampedDt, TrailLocation + FVector(0.0, 0.0, EyeHeightCm), SmoothedRotation);

		// Subtle cadence breathing/sway when pedaling so the camera feels alive on the bike.
		const float EffectiveCadence = bFlythroughActive
			? 0.0f
			: (Telemetry.bBridgeAlive ? Telemetry.CadenceRpm : (EffectivePowerWatts > 10.0f ? 85.0f : 0.0f));
		if (EffectiveCadence > 5.0f && VirtualSpeedMps > 0.5f)
		{
			CadencePhaseRad += (EffectiveCadence / 60.0f) * UE_TWO_PI * ClampedDt;
			const float SwayY = FMath::Sin(CadencePhaseRad) * 1.8f;
			const float BobZ = FMath::Abs(FMath::Cos(CadencePhaseRad)) * 1.1f;
			CameraPivot->SetRelativeLocation(FVector(0.0, SwayY, EyeHeightCm + BobZ));
		}
		else
		{
			const float TargetZ = bFlythroughActive ? (EyeHeightCm + 37.0f) : EyeHeightCm;
			const FVector CurrentPivot = CameraPivot->GetRelativeLocation();
			CameraPivot->SetRelativeLocation(FMath::VInterpTo(CurrentPivot, FVector(0.0, 0.0, TargetZ), ClampedDt, 5.0f));
		}
	}

	// Update subtle speed-reactive bike & forest soundscape.
	if (CyclingAudio != nullptr)
	{
		CyclingAudio->UpdateAudio(ClampedDt, GetActorLocation(), VirtualSpeedMps, EffectivePowerWatts, bFlythroughActive);
	}

	// Capture this frame's full viewport (including 4K vector HUD) when -CaptureFramesDir= or -CaptureHDR10Out= is active
	if ((!CaptureFramesDir.IsEmpty() || !CaptureHDR10OutPath.IsEmpty()) && CaptureWarmupFramesRemaining <= 0)
	{
		FScreenshotRequest::RequestScreenshot(true);
	}

	// Stream road grade to the .NET 11 BLE bridge at GradeSendRateHz.
	TimeSinceLastGradeSend += ClampedDt;
	const float SendInterval = 1.0f / FMath::Max(GradeSendRateHz, 1.0f);
	if (Bridge != nullptr && TimeSinceLastGradeSend >= SendInterval)
	{
		TimeSinceLastGradeSend = 0.0f;
		// FTMS Cw = 0.5 * rho * CdA (typical ~0.51 kg/m)
		const float Cw = 0.5f * AirDensityRho * DragAreaCdA;
		Bridge->SendSimulationParameters(CurrentGradePercent, WindSpeedMps, RollingResistanceCrr, Cw);
	}
}

void ACyclingRiderPawn::PopulateRouteLandmarks()
{
	RouteLandmarks.Reset();
	const FString MapName = GetWorld() != nullptr ? GetWorld()->GetMapName() : FString();

	if (MapName.Contains(TEXT("AlpineForest"), ESearchCase::IgnoreCase))
	{
		// 12 layout-safe landmarks (Home, 1-9, 0, End — works identically on DE QWERTZ & US keyboards!)
		RouteLandmarks = {
			{ 0.0f,     TEXT("FOREST TRAILHEAD") },
			{ 1958.0f,  TEXT("MOSS CREEK BRIDGE") },
			{ 6720.0f,  TEXT("WALDSEE TIMBER PIER") },
			{ 6920.0f,  TEXT("WALDSEE PICNIC COVE") },
			{ 8115.0f,  TEXT("WALDSEE TIMBER JETTY") },
			{ 15790.0f, TEXT("SILVER BIRCH MEADOW") },
			{ 19105.0f, TEXT("MEADOW BROOK CROSSING") },
			{ 19950.0f, TEXT("ADLERBERG MOUNTAIN VISTA") },
			{ 23242.0f, TEXT("MOSS GORGE WATERFALL") },
			{ 28971.0f, TEXT("NEBELWALD OVERLOOK (52m)") },
			{ 29950.0f, TEXT("NEBELWALD RAIN ZONE") },
			{ 34667.0f, TEXT("FORSTHÜTTE FOREST CABIN") },
		};

		// Gentle head-turn targets for v2 AlpineForest40km (smoothly glance at lakes, pier, picnic cove, waterfall, mountain & cabin)
		ScenicLookTargets = {
			// Waldsee Timber Pier & Wooden Boat (6.72 km) -> glance straight down the 8K Quixel pier into the lake
			{  6720.0f, 120.0f, FVector(220000.0, -105000.0,   200.0), 40.0f,  2.0f },
			// Waldsee East Cove & Timber Jetty (8.12 km) -> glance across timber jetty & sparkling water toward Adlerberg
			{  8120.0f, 140.0f, FVector(220000.0, -105000.0,   900.0), 36.0f,  3.0f },
			// Silver Birch Meadow (15.79 km) -> glance across sunny meadow & white-barked birch treeline
			{ 15790.0f, 140.0f, FVector(-25000.0,   20000.0, 12000.0), 36.0f,  5.0f },
			// Adlerberg Mountain Vista (19.95 km) -> glance up at the 635m glaciated 3-horn Alpine massif
			{ 19950.0f, 150.0f, FVector(-25000.0,   20000.0, 34000.0), 42.0f,  8.0f },
			// Moss Gorge Waterfall (23.24 km) -> glance at mossy granite cliff & Niagara waterfall
			{ 23230.0f, 110.0f, FVector(-133000.0, 338000.0,  3400.0), 36.0f,  9.0f },
			// Nebelwald Overlook (28.97 km) -> sweeping panoramic glance down the reopened valley corridor toward Tannensee
			{ 28971.0f, 160.0f, FVector(-310000.0, 132000.0,  3600.0), 42.0f,  4.0f },
			// Forsthütte Forest Cabin (34.66 km) -> glance at dark-timber cabin tucked into dappled pine woods
			{ 34650.0f, 140.0f, FVector(-329870.0, -185050.0, 1650.0), 40.0f,  4.0f },
		};
	}
	else
	{
		ScenicLookTargets.Reset();
		RouteLandmarks = {
			{ 0.0f,     TEXT("FOREST TRACK START") },
			{ 82.0f,    TEXT("CREEK BRIDGE") },
			{ 5365.0f,  TEXT("SUNNY MEADOW") },
			{ 13465.0f, TEXT("SOUTH MEADOW") },
			{ 16965.0f, TEXT("CLIFF OVERLOOK (50m)") },
			{ 18015.0f, TEXT("SUMMIT OVERLOOK (72m)") },
			{ 18415.0f, TEXT("EASTERN RIDGE (62m)") },
			{ 20600.0f, TEXT("RAIN ZONE") },
			{ 31465.0f, TEXT("VALLEY MEADOW") },
		};
	}
}

bool ACyclingRiderPawn::GetNextLandmark(FString& OutName, float& OutRemainingMeters) const
{
	if (RouteLandmarks.IsEmpty() || TrailActor == nullptr)
	{
		return false;
	}
	const float TotalLenM = TrailActor->GetTotalLengthCm() * 0.01f;
	if (TotalLenM <= 10.0f)
	{
		return false;
	}

	float CurM = FMath::Fmod(DistanceAlongSplineCm * 0.01f, TotalLenM);
	if (CurM < 0.0f)
	{
		CurM += TotalLenM;
	}

	float BestRem = FLT_MAX;
	const FCyclingLandmark* BestLm = nullptr;
	for (const FCyclingLandmark& Lm : RouteLandmarks)
	{
		float Delta = Lm.DistanceMeters - CurM;
		if (Delta <= 35.0f)
		{
			Delta += TotalLenM;
		}
		if (Delta < BestRem)
		{
			BestRem = Delta;
			BestLm = &Lm;
		}
	}

	if (BestLm == nullptr)
	{
		return false;
	}

	OutName = BestLm->Name;
	OutRemainingMeters = BestRem;
	return true;
}

void ACyclingRiderPawn::UpdateScenicHeadTurn(float DeltaSeconds, const FVector& RiderPosCm, const FRotator& BikeRot)
{
	if (CameraPivot == nullptr)
	{
		return;
	}

	float GoalYaw = 0.0f;
	float GoalPitch = 0.0f;

	if (bScenicHeadTurnEnabled && !ScenicLookTargets.IsEmpty() && TrailActor != nullptr)
	{
		const float TotalLenM = TrailActor->GetTotalLengthCm() * 0.01f;
		if (TotalLenM > 10.0f)
		{
			float CurM = FMath::Fmod(DistanceAlongSplineCm * 0.01f, TotalLenM);
			if (CurM < 0.0f)
			{
				CurM += TotalLenM;
			}

			for (const FScenicLookTarget& Target : ScenicLookTargets)
			{
				float DeltaM = FMath::Abs(CurM - Target.CenterMeters);
				DeltaM = FMath::Min(DeltaM, TotalLenM - DeltaM);
				if (DeltaM < Target.HalfWindowMeters)
				{
					// Smooth C2 cosine bell curve: 0 at edge, 1 at center
					const float U = DeltaM / FMath::Max(Target.HalfWindowMeters, 1.0f);
					const float Weight = 0.5f * (1.0f + FMath::Cos(PI * U));

					const FVector ToTarget = (Target.TargetWorldCm - RiderPosCm).GetSafeNormal();
					const FRotator LookWorldRot = ToTarget.Rotation();
					const float RelYaw = FRotator::NormalizeAxis(LookWorldRot.Yaw - BikeRot.Yaw);
					const float RelPitch = FRotator::NormalizeAxis(LookWorldRot.Pitch - BikeRot.Pitch);

					GoalYaw = FMath::Clamp(RelYaw, -Target.MaxYawDeg, Target.MaxYawDeg) * Weight;
					GoalPitch = FMath::Clamp(RelPitch, -4.0f, Target.MaxPitchDeg) * Weight;
					break;
				}
			}
		}
	}

	// Silky slow head turn (feels like naturally looking over while pedaling, never jerky)
	const float InterpSpeed = bFlythroughActive ? 2.5f : 1.15f;
	if (!bHeadTurnInitialized)
	{
		SmoothedHeadYawDeg = GoalYaw;
		SmoothedHeadPitchDeg = GoalPitch;
		bHeadTurnInitialized = true;
	}
	else
	{
		SmoothedHeadYawDeg = FMath::FInterpTo(SmoothedHeadYawDeg, GoalYaw, DeltaSeconds, InterpSpeed);
		SmoothedHeadPitchDeg = FMath::FInterpTo(SmoothedHeadPitchDeg, GoalPitch, DeltaSeconds, InterpSpeed);
	}
	CameraPivot->SetRelativeRotation(FRotator(SmoothedHeadPitchDeg, SmoothedHeadYawDeg, 0.0f));
}

void ACyclingRiderPawn::UpdateDynamicTimeOfDay(float DeltaSeconds)
{
	AActor* Uds = UltraDynamicSkyActor.Get();
	if (Uds == nullptr)
	{
		return;
	}

	// Gently progress sunlight from golden morning (950 = 09:30) through midday to warm golden hour (1750 = 17:30) over ~75 min.
	// Note: Ultra Dynamic Sky uses a 0..2400 scale for TimeOfDay.
	FProperty* TodProp = Uds->GetClass()->FindPropertyByName(FName(TEXT("TimeOfDay")));
	if (TodProp == nullptr)
	{
		TodProp = Uds->GetClass()->FindPropertyByName(FName(TEXT("Time of Day")));
	}
	if (TodProp == nullptr)
	{
		return;
	}

	// ~800 UDS units (~8 hours) over 75 min — slow, natural, never distracting
	constexpr double UnitsPerSecond = 800.0 / (75.0 * 60.0);
	constexpr double MorningStart = 900.0;
	constexpr double GoldenEnd = 1760.0;
	if (FDoubleProperty* DoubleProp = CastField<FDoubleProperty>(TodProp))
	{
		double Cur = DoubleProp->GetPropertyValue_InContainer(Uds);
		if (Cur < MorningStart || Cur > GoldenEnd)
		{
			Cur = MorningStart;
		}
		Cur += UnitsPerSecond * static_cast<double>(DeltaSeconds);
		if (Cur > GoldenEnd)
		{
			Cur = MorningStart;
		}
		DoubleProp->SetPropertyValue_InContainer(Uds, Cur);
	}
	else if (FFloatProperty* FloatProp = CastField<FFloatProperty>(TodProp))
	{
		float Cur = FloatProp->GetPropertyValue_InContainer(Uds);
		if (Cur < static_cast<float>(MorningStart) || Cur > static_cast<float>(GoldenEnd))
		{
			Cur = static_cast<float>(MorningStart);
		}
		Cur += static_cast<float>(UnitsPerSecond * static_cast<double>(DeltaSeconds));
		if (Cur > static_cast<float>(GoldenEnd))
		{
			Cur = static_cast<float>(MorningStart);
		}
		FloatProp->SetPropertyValue_InContainer(Uds, Cur);
	}
}

float ACyclingRiderPawn::ComputeEffectiveGrade(float RawGradePercent) const
{
	return FMath::Clamp(RawGradePercent * GradeScale, MinGradePercent, MaxGradePercent);
}

void ACyclingRiderPawn::SetStatusBanner(const FString& Message, float DurationSeconds)
{
	StatusBannerText = Message;
	StatusBannerTimeRemaining = DurationSeconds;
}

void ACyclingRiderPawn::JumpToDistanceMeters(float TargetMeters, const FString& LandmarkLabel)
{
	if (TrailActor == nullptr)
	{
		return;
	}

	const float TotalLenCm = TrailActor->GetTotalLengthCm();
	if (TotalLenCm <= 1.0f)
	{
		return;
	}

	float TargetCm = FMath::Fmod(TargetMeters * 100.0f, TotalLenCm);
	if (TargetCm < 0.0f)
	{
		TargetCm += TotalLenCm;
	}

	DistanceAlongSplineCm = TargetCm;
	DistanceTraveledMeters = TargetCm * 0.01f;
	bInitializedTransform = false;
	bHeadTurnInitialized = false;
	SmoothedBankDegrees = 0.0f;

	FVector Loc;
	FVector Tan;
	float Grade = 0.0f;
	float Curv = 0.0f;
	TrailActor->SampleAlongTrail(DistanceAlongSplineCm, Loc, Tan, Grade, Curv);
	CurrentGradePercent = ComputeEffectiveGrade(Grade);
	SmoothedRotation = Tan.Rotation();
	bInitializedTransform = true;
	SetActorLocationAndRotation(Loc, SmoothedRotation);

	const FString Label = LandmarkLabel.IsEmpty()
		? FString::Printf(TEXT("JUMP -> %.2f km"), DistanceTraveledMeters * 0.001f)
		: FString::Printf(TEXT("JUMP -> %s (%.2f km)"), *LandmarkLabel, DistanceTraveledMeters * 0.001f);
	SetStatusBanner(Label, 3.0f);
}

void ACyclingRiderPawn::HandleDebugHotkeys(const APlayerController* PC)
{
	if (PC == nullptr)
	{
		return;
	}

	// Instant landmark bookmarks:
	// - Extended maps (>9 landmarks, e.g. AlpineForest40km): [Home], [1]-[9], [0], [End]
	// - Classic maps (<=9 landmarks, e.g. CyclingTestTrack): [1]-[9]
	if (RouteLandmarks.Num() > 9)
	{
		static const FKey ExtendedKeys[] = {
			EKeys::Home,
			EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five,
			EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine, EKeys::Zero,
			EKeys::End
		};
		const int32 NumLm = FMath::Min(RouteLandmarks.Num(), static_cast<int32>(UE_ARRAY_COUNT(ExtendedKeys)));
		for (int32 i = 0; i < NumLm; ++i)
		{
			if (PC->WasInputKeyJustPressed(ExtendedKeys[i]))
			{
				JumpToDistanceMeters(RouteLandmarks[i].DistanceMeters, RouteLandmarks[i].Name);
				return;
			}
		}
	}
	else
	{
		static const FKey DigitKeys[] = {
			EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five,
			EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine
		};

		const int32 NumLm = FMath::Min(RouteLandmarks.Num(), static_cast<int32>(UE_ARRAY_COUNT(DigitKeys)));
		for (int32 i = 0; i < NumLm; ++i)
		{
			if (PC->WasInputKeyJustPressed(DigitKeys[i]))
			{
				JumpToDistanceMeters(RouteLandmarks[i].DistanceMeters, RouteLandmarks[i].Name);
				return;
			}
		}
	}

	// [PageUp] / [PageDown]: Jump +-1 km (hold Shift for +-5 km)
	const bool bShift = PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift);
	const float StepMeters = bShift ? 5000.0f : 1000.0f;
	if (PC->WasInputKeyJustPressed(EKeys::PageUp))
	{
		JumpToDistanceMeters(DistanceAlongSplineCm * 0.01f + StepMeters);
		return;
	}
	if (PC->WasInputKeyJustPressed(EKeys::PageDown))
	{
		JumpToDistanceMeters(DistanceAlongSplineCm * 0.01f - StepMeters);
		return;
	}

	// [F]: Toggle automated fast flythrough (default 248.3 km/h = 10 min full 41.4 km loop)
	if (PC->WasInputKeyJustPressed(EKeys::F))
	{
		bFlythroughActive = !bFlythroughActive;
		if (bFlythroughActive)
		{
			bSimPowerActive = false;
			SetStatusBanner(FString::Printf(TEXT("FLYTHROUGH ON  |  %.0f km/h  ([ / ] speed, F/Space stop)"), FlythroughSpeedKmh), 3.5f);
		}
		else
		{
			VirtualSpeedMps = FMath::Min(VirtualSpeedMps, 12.0f);
			SetStatusBanner(TEXT("FLYTHROUGH OFF  |  NORMAL RIDE PHYSICS"), 2.5f);
		}
		return;
	}

	// [M]: Toggle realistic physics simulation mode (constant SimPowerWatts without trainer)
	if (PC->WasInputKeyJustPressed(EKeys::M))
	{
		bSimPowerActive = !bSimPowerActive;
		if (bSimPowerActive)
		{
			bFlythroughActive = false;
			SetStatusBanner(FString::Printf(TEXT("SIM MODE ON  |  %.0f W realistic physics  ([ / ] power, M/Space stop)"), SimPowerWatts), 3.5f);
		}
		else
		{
			SetStatusBanner(TEXT("SIM MODE OFF"), 2.5f);
		}
		return;
	}

	// [ / ] or - / = : Step flythrough speed presets OR adjust SimPowerWatts when in SimMode
	static const float SpeedPresetsKmh[] = { 35.0f, 70.0f, 125.0f, 248.3f, 400.0f };
	constexpr int32 NumPresets = UE_ARRAY_COUNT(SpeedPresetsKmh);

	const bool bFaster = PC->WasInputKeyJustPressed(EKeys::RightBracket) || PC->WasInputKeyJustPressed(EKeys::Equals) || PC->WasInputKeyJustPressed(EKeys::Add);
	const bool bSlower = PC->WasInputKeyJustPressed(EKeys::LeftBracket) || PC->WasInputKeyJustPressed(EKeys::Hyphen) || PC->WasInputKeyJustPressed(EKeys::Subtract);
	if (bFaster || bSlower)
	{
		if (bSimPowerActive)
		{
			SimPowerWatts = FMath::Clamp(SimPowerWatts + (bFaster ? 25.0f : -25.0f), 100.0f, 600.0f);
			SetStatusBanner(FString::Printf(TEXT("SIM POWER -> %.0f W"), SimPowerWatts), 2.5f);
			return;
		}
		int32 BestIdx = 0;
		float BestDist = FLT_MAX;
		for (int32 i = 0; i < NumPresets; ++i)
		{
			const float D = FMath::Abs(FlythroughSpeedKmh - SpeedPresetsKmh[i]);
			if (D < BestDist)
			{
				BestDist = D;
				BestIdx = i;
			}
		}
		const int32 NextIdx = FMath::Clamp(BestIdx + (bFaster ? 1 : -1), 0, NumPresets - 1);
		FlythroughSpeedKmh = SpeedPresetsKmh[NextIdx];
		bFlythroughActive = true;
		SetStatusBanner(FString::Printf(TEXT("FLYTHROUGH SPEED -> %.0f km/h"), FlythroughSpeedKmh), 2.5f);
		return;
	}

	// [N]: Toggle audio mute (handy when listening to audiobooks/podcasts)
	if (CyclingAudio != nullptr && PC->WasInputKeyJustPressed(EKeys::N))
	{
		CyclingAudio->ToggleMute();
		SetStatusBanner(
			CyclingAudio->bMuted
				? TEXT("AUDIO MUTED  ([N] unmute)")
				: FString::Printf(TEXT("AUDIO ON (%d%%)  ([, / .] volume, [N] mute)"), FMath::RoundToInt(CyclingAudio->MasterVolume * 100.0f)),
			2.5f);
		return;
	}

	// [, / .]: Step master audio volume down / up (0%, 15%, 35%, 60%, 85%, 100%)
	if (CyclingAudio != nullptr && (PC->WasInputKeyJustPressed(EKeys::Comma) || PC->WasInputKeyJustPressed(EKeys::Period)))
	{
		const int32 Dir = PC->WasInputKeyJustPressed(EKeys::Period) ? 1 : -1;
		const float NewVol = CyclingAudio->StepMasterVolume(Dir);
		SetStatusBanner(
			NewVol <= 0.001f
				? TEXT("AUDIO VOLUME -> MUTED (0%)")
				: FString::Printf(TEXT("AUDIO VOLUME -> %d%%"), FMath::RoundToInt(NewVol * 100.0f)),
			2.0f);
		return;
	}

	// [T]: Toggle slow dynamic Time-of-Day sun progression
	if (PC->WasInputKeyJustPressed(EKeys::T))
	{
		bDynamicTimeOfDay = !bDynamicTimeOfDay;
		SetStatusBanner(bDynamicTimeOfDay ? TEXT("DYNAMIC SUN PROGRESSION: ON  ([T] toggle)") : TEXT("DYNAMIC SUN PROGRESSION: PAUSED  ([T] toggle)"), 2.5f);
		return;
	}

	// [L]: Toggle gentle automatic scenic head-turn glances
	if (PC->WasInputKeyJustPressed(EKeys::L))
	{
		bScenicHeadTurnEnabled = !bScenicHeadTurnEnabled;
		SetStatusBanner(bScenicHeadTurnEnabled ? TEXT("SCENIC HEAD-TURN GLANCES: ON  ([L] toggle)") : TEXT("SCENIC HEAD-TURN GLANCES: OFF  ([L] toggle)"), 2.5f);
		return;
	}

	// [P]: Toggle pause (freezes ride, softens audio, sets KICKR grade to 0%)
	if (PC->WasInputKeyJustPressed(EKeys::P))
	{
		bPaused = !bPaused;
		SetStatusBanner(bPaused ? TEXT("PAUSED  ([P] resume)") : TEXT("RESUMED"), 2.0f);
		return;
	}

	// [V]: Toggle DLSS 5 Neural Rendering on/off live for A/B comparison (uses ECVF_SetByConsole to override NR recovery/INI)
	if (PC->WasInputKeyJustPressed(EKeys::V))
	{
		if (IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DLSS5.Enable")))
		{
			const bool bWantEnable = (CVar->GetInt() == 0);
			CVar->Set(bWantEnable ? 1 : 0, ECVF_SetByConsole);
			if (bWantEnable)
			{
				if (IConsoleVariable* Guides = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DLSS5.EnableSceneGuides")))
				{
					Guides->Set(1, ECVF_SetByConsole);
				}
				if (IConsoleVariable* Feed = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DLSS5.FeedSceneGuides")))
				{
					Feed->Set(1, ECVF_SetByConsole);
				}
			}
			bDlss5Enabled = (CVar->GetInt() != 0);
			SetStatusBanner(
				bDlss5Enabled ? TEXT("DLSS 5 NEURAL RENDERING: ON  ([V] toggle)") : TEXT("DLSS 5 NEURAL RENDERING: OFF  ([V] toggle)"),
				2.5f);
		}
		else
		{
			SetStatusBanner(TEXT("DLSS 5 CVar (r.DLSS5.Enable) not available"), 2.5f);
		}
		return;
	}

	// [G]: Cycle HUD overlay: Elevation only (default) -> Elevation + Minimap -> Hidden
	if (PC->WasInputKeyJustPressed(EKeys::G))
	{
		if (bShowElevationProfile && !bShowMinimap)
		{
			bShowMinimap = true;
			SetStatusBanner(TEXT("ELEVATION + MINIMAP ON"), 2.0f);
		}
		else if (bShowElevationProfile && bShowMinimap)
		{
			bShowElevationProfile = false;
			bShowMinimap = false;
			SetStatusBanner(TEXT("ELEVATION & MINIMAP HIDDEN  ([G] show)"), 2.0f);
		}
		else
		{
			bShowElevationProfile = true;
			bShowMinimap = false;
			SetStatusBanner(TEXT("ELEVATION PROFILE ON"), 2.0f);
		}
		return;
	}

	// [H]: Toggle hotkey help overlay
	if (PC->WasInputKeyJustPressed(EKeys::H))
	{
		bShowHotkeysHelp = !bShowHotkeysHelp;
		return;
	}

	// [Esc]: Clean exit in standalone packaged build only (never intercepts PIE Esc)
	if (!GIsEditor && PC->WasInputKeyJustPressed(EKeys::Escape))
	{
		UKismetSystemLibrary::QuitGame(GetWorld(), const_cast<APlayerController*>(PC), EQuitPreference::Quit, false);
	}
}
