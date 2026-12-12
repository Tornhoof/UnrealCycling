// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingGameMode.h"

#include "CyclingHUD.h"
#include "CyclingRiderPawn.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GenericPlatform/GenericApplication.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealEngine.h"
#include "Widgets/SWindow.h"

ACyclingGameMode::ACyclingGameMode()
{
	DefaultPawnClass = ACyclingRiderPawn::StaticClass();
	HUDClass = ACyclingHUD::StaticClass();
}

void ACyclingGameMode::StartPlay()
{
	Super::StartPlay();

	// Optional -Monitor=<index> (0-based, e.g. -Monitor=1 for 2nd display / OLED) in standalone game builds.
	UWorld* World = GetWorld();
	if (!World || World->WorldType != EWorldType::Game || !GEngine || !GEngine->GameViewport)
	{
		return;
	}

	int32 MonitorIdx = -1;
	if (FParse::Value(FCommandLine::Get(), TEXT("Monitor="), MonitorIdx) && MonitorIdx >= 0)
	{
		FDisplayMetrics DisplayMetrics;
		FDisplayMetrics::RebuildDisplayMetrics(DisplayMetrics);

		if (DisplayMetrics.MonitorInfo.IsValidIndex(MonitorIdx))
		{
			const FMonitorInfo& Info = DisplayMetrics.MonitorInfo[MonitorIdx];
			int32 MonW = Info.DisplayRect.Right - Info.DisplayRect.Left;
			int32 MonH = Info.DisplayRect.Bottom - Info.DisplayRect.Top;
			if (MonW <= 0 || MonH <= 0)
			{
				MonW = Info.NativeWidth;
				MonH = Info.NativeHeight;
			}

			if (TSharedPtr<SWindow> Window = GEngine->GameViewport->GetWindow())
			{
				Window->SetWindowMode(EWindowMode::Windowed);
				Window->MoveWindowTo(FVector2D(static_cast<float>(Info.DisplayRect.Left), static_cast<float>(Info.DisplayRect.Top)));
				Window->Resize(FVector2D(static_cast<float>(MonW), static_cast<float>(MonH)));
				Window->SetWindowMode(EWindowMode::WindowedFullscreen);
			}

			FSystemResolution::SetMonitorIndex(MonitorIdx);
			FSystemResolution::RequestResolutionChange(MonW, MonH, EWindowMode::WindowedFullscreen);

			UE_LOG(LogTemp, Log, TEXT("[UnrealCycling] -Monitor=%d -> '%s' (%dx%d at %d,%d)"),
				MonitorIdx, *Info.Name, MonW, MonH, Info.DisplayRect.Left, Info.DisplayRect.Top);
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("[UnrealCycling] -Monitor=%d out of range (found %d monitor(s))."),
				MonitorIdx, DisplayMetrics.MonitorInfo.Num());
		}
	}

	// Optional -AudioDevice="<substring>" (e.g. -AudioDevice="AV Receiver") to route audio without changing Windows default.
	if (FParse::Value(FCommandLine::Get(), TEXT("AudioDevice="), PendingAudioDeviceFilter) && !PendingAudioDeviceFilter.IsEmpty())
	{
		FOnAudioOutputDevicesObtained OnObtained;
		OnObtained.BindUFunction(this, FName(TEXT("OnAudioOutputDevicesObtained")));
		UAudioMixerBlueprintLibrary::GetAvailableAudioOutputDevices(this, OnObtained);
	}
}

void ACyclingGameMode::OnAudioOutputDevicesObtained(const TArray<FAudioOutputDeviceInfo>& AvailableDevices)
{
	if (PendingAudioDeviceFilter.IsEmpty())
	{
		return;
	}

	for (const FAudioOutputDeviceInfo& Dev : AvailableDevices)
	{
		if (Dev.Name.Contains(PendingAudioDeviceFilter, ESearchCase::IgnoreCase))
		{
			UE_LOG(LogTemp, Log, TEXT("[UnrealCycling] -AudioDevice='%s' matched '%s' (Id=%s) — swapping output."),
				*PendingAudioDeviceFilter, *Dev.Name, *Dev.DeviceId);
			FOnCompletedDeviceSwap OnSwapped;
			OnSwapped.BindUFunction(this, FName(TEXT("OnAudioDeviceSwapCompleted")));
			UAudioMixerBlueprintLibrary::SwapAudioOutputDevice(this, Dev.DeviceId, OnSwapped);
			return;
		}
	}

	UE_LOG(LogTemp, Warning, TEXT("[UnrealCycling] -AudioDevice='%s' did not match any of %d available output device(s)."),
		*PendingAudioDeviceFilter, AvailableDevices.Num());
}

void ACyclingGameMode::OnAudioDeviceSwapCompleted(const FSwapAudioOutputResult& SwapResult)
{
	UE_LOG(LogTemp, Log, TEXT("[UnrealCycling] Audio device swap result=%d (Current='%s', Requested='%s')"),
		static_cast<int32>(SwapResult.Result), *SwapResult.CurrentDeviceId, *SwapResult.RequestedDeviceId);
}
