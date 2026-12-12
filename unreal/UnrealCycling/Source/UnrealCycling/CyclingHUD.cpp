// Copyright UnrealCycling. All Rights Reserved.

#include "CyclingHUD.h"

#include "CanvasItem.h"
#include "CyclingBridgeSubsystem.h"
#include "CyclingRiderPawn.h"
#include "CyclingTrailActor.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/GameInstance.h"
#include "Fonts/SlateFontInfo.h"
#include "GameFramework/PlayerController.h"

FLinearColor ACyclingHUD::GetGradeColor(float GradePercent)
{
	if (GradePercent >= 3.5f)
	{
		return FLinearColor(1.0f, 0.36f, 0.24f, 1.0f); // Steep climb (3.5% - 5.0% max)
	}
	if (GradePercent >= 1.6f)
	{
		return FLinearColor(1.0f, 0.78f, 0.22f, 1.0f); // Moderate climb
	}
	if (GradePercent <= -0.8f)
	{
		return FLinearColor(0.35f, 0.78f, 1.0f, 1.0f); // Descent
	}
	return FLinearColor(0.35f, 0.92f, 0.55f, 1.0f); // Flat / gentle roller
}

void ACyclingHUD::DrawCrispText(const FString& Text, const FLinearColor& Color, float X, float Y, int32 FontSizePt, bool bBold)
{
	if (Canvas == nullptr || GEngine == nullptr || Text.IsEmpty())
	{
		return;
	}

	// Use UE's cooked runtime composite UFont (/Engine/EngineFonts/Roboto, backed by RobotoBold/RobotoRegular.ufont)
	// rasterized natively at FontSizePt so text is razor-sharp at 4K with zero missing Slate editor font paths.
	UFont* RobotoFont = GEngine->GetLargeFont();
	if (RobotoFont == nullptr)
	{
		return;
	}

	const FSlateFontInfo FontInfo(RobotoFont, FMath::Max(FontSizePt, 8), bBold ? FName(TEXT("Bold")) : FName(TEXT("Regular")));
	FCanvasTextItem TextItem(FVector2D(X, Y), FText::FromString(Text), FontInfo, Color);
	TextItem.EnableShadow(FLinearColor(0.0f, 0.0f, 0.0f, 0.55f * Color.A), FVector2D(1.0f, 1.0f));
	Canvas->DrawItem(TextItem);
}

void ACyclingHUD::DrawBorderRect(float X, float Y, float W, float H, const FLinearColor& BorderColor, float Thickness)
{
	DrawLine(X, Y, X + W, Y, BorderColor, Thickness);
	DrawLine(X + W, Y, X + W, Y + H, BorderColor, Thickness);
	DrawLine(X + W, Y + H, X, Y + H, BorderColor, Thickness);
	DrawLine(X, Y + H, X, Y, BorderColor, Thickness);
}

void ACyclingHUD::EnsureTrailCache(const ACyclingRiderPawn* Rider)
{
	if (Rider == nullptr || Rider->TrailActor == nullptr)
	{
		return;
	}

	const ACyclingTrailActor* Trail = Rider->TrailActor;
	if (CachedTrailActor.Get() == Trail && CachedMapNormPts.Num() > 0)
	{
		return;
	}

	const float TotalLenCm = Trail->GetTotalLengthCm();
	if (TotalLenCm <= 100.0f)
	{
		return;
	}

	constexpr int32 NumSamples = 600;
	TArray<FVector2D> RawXY;
	RawXY.Reserve(NumSamples);
	CachedElevMeters.Reset(NumSamples);
	CachedEffectiveGrades.Reset(NumSamples);

	double MinX = DBL_MAX, MaxX = -DBL_MAX;
	double MinY = DBL_MAX, MaxY = -DBL_MAX;
	float MinZ = FLT_MAX, MaxZ = -FLT_MAX;

	for (int32 i = 0; i < NumSamples; ++i)
	{
		const float DistCm = (static_cast<float>(i) / static_cast<float>(NumSamples)) * TotalLenCm;
		FVector Loc, Tan;
		float RawGrade = 0.0f, Curv = 0.0f;
		Trail->SampleAlongTrail(DistCm, Loc, Tan, RawGrade, Curv);

		RawXY.Add(FVector2D(Loc.X, Loc.Y));
		MinX = FMath::Min(MinX, Loc.X);
		MaxX = FMath::Max(MaxX, Loc.X);
		MinY = FMath::Min(MinY, Loc.Y);
		MaxY = FMath::Max(MaxY, Loc.Y);

		const float ElevM = static_cast<float>(Loc.Z) * 0.01f;
		CachedElevMeters.Add(ElevM);
		MinZ = FMath::Min(MinZ, ElevM);
		MaxZ = FMath::Max(MaxZ, ElevM);

		CachedEffectiveGrades.Add(Rider->ComputeEffectiveGrade(RawGrade));
	}

	// Normalize XY preserving true aspect ratio, centered in [0..1] x [0..1]
	const double SpanX = FMath::Max(MaxX - MinX, 1.0);
	const double SpanY = FMath::Max(MaxY - MinY, 1.0);
	const double MaxSpan = FMath::Max(SpanX, SpanY);
	const double OffX = (MaxSpan - SpanX) * 0.5;
	const double OffY = (MaxSpan - SpanY) * 0.5;

	CachedMapNormPts.Reset(NumSamples);
	for (const FVector2D& Pt : RawXY)
	{
		const float NX = static_cast<float>((Pt.X - MinX + OffX) / MaxSpan);
		const float NY = static_cast<float>((Pt.Y - MinY + OffY) / MaxSpan);
		CachedMapNormPts.Add(FVector2D(NX, NY));
	}

	CachedTotalLengthM = TotalLenCm * 0.01f;
	CachedMinElevM = MinZ;
	CachedMaxElevM = FMath::Max(MaxZ, MinZ + 5.0f);
	CachedTrailActor = Trail;
}

void ACyclingHUD::DrawMinimapCard(
	const ACyclingRiderPawn* Rider,
	float X, float Y, float W, float H,
	float UiScale)
{
	if (CachedMapNormPts.Num() < 2 || CachedTotalLengthM <= 1.0f)
	{
		return;
	}

	DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.74f), X, Y, W, H);
	DrawBorderRect(X, Y, W, H, FLinearColor(0.55f, 0.65f, 0.78f, 0.42f), 1.0f);

	const int32 HeaderPt = FMath::RoundToInt(10.0f * UiScale);
	const float HeaderH = 22.0f * UiScale;
	const float CurrentKm = FMath::Fmod(Rider->GetDistanceAlongSplineCm() * 0.00001f, CachedTotalLengthM * 0.001f);
	DrawCrispText(TEXT("ROUTE"), FLinearColor(0.68f, 0.74f, 0.82f, 1.0f), X + 10.0f * UiScale, Y + 5.0f * UiScale, HeaderPt, true);
	DrawCrispText(
		FString::Printf(TEXT("%.1f / %.1f km"), CurrentKm, CachedTotalLengthM * 0.001f),
		FLinearColor(0.88f, 0.92f, 0.98f, 1.0f),
		X + W - 96.0f * UiScale,
		Y + 5.0f * UiScale,
		HeaderPt,
		false);

	const float Pad = 12.0f * UiScale;
	const float PlotX = X + Pad;
	const float PlotY = Y + HeaderH + 4.0f * UiScale;
	const float PlotW = W - Pad * 2.0f;
	const float PlotH = H - HeaderH - Pad - 4.0f * UiScale;
	const float MapSize = FMath::Min(PlotW, PlotH);
	const float MapLeft = PlotX + (PlotW - MapSize) * 0.5f;
	const float MapTop = PlotY + (PlotH - MapSize) * 0.5f;

	auto ToScreen = [&](const FVector2D& NormPt) -> FVector2D
	{
		return FVector2D(MapLeft + NormPt.X * MapSize, MapTop + NormPt.Y * MapSize);
	};

	const int32 N = CachedMapNormPts.Num();
	const FLinearColor LoopColor(0.75f, 0.80f, 0.88f, 0.42f);
	for (int32 i = 0; i < N; ++i)
	{
		const FVector2D A = ToScreen(CachedMapNormPts[i]);
		const FVector2D B = ToScreen(CachedMapNormPts[(i + 1) % N]);
		DrawLine(A.X, A.Y, B.X, B.Y, LoopColor, 1.5f * UiScale);
	}

	// Highlight upcoming ~2.5 km ahead of the rider in bright cyan
	const float RiderFrac = FMath::Clamp(
		FMath::Fmod(Rider->GetDistanceAlongSplineCm() * 0.01f, CachedTotalLengthM) / CachedTotalLengthM,
		0.0f, 1.0f);
	const int32 StartIdx = FMath::FloorToInt(RiderFrac * N) % N;
	const int32 AheadSteps = FMath::Clamp(FMath::RoundToInt((2500.0f / CachedTotalLengthM) * N), 4, N / 4);
	const FLinearColor AheadColor(0.28f, 0.88f, 1.0f, 0.95f);

	for (int32 s = 0; s < AheadSteps; ++s)
	{
		const int32 i0 = (StartIdx + s) % N;
		const int32 i1 = (StartIdx + s + 1) % N;
		const FVector2D A = ToScreen(CachedMapNormPts[i0]);
		const FVector2D B = ToScreen(CachedMapNormPts[i1]);
		DrawLine(A.X, A.Y, B.X, B.Y, AheadColor, 2.5f * UiScale);
	}

	// Interpolated rider position & heading tick
	const float ExactIdx = RiderFrac * N;
	const int32 Idx0 = FMath::FloorToInt(ExactIdx) % N;
	const int32 Idx1 = (Idx0 + 1) % N;
	const float Alpha = ExactIdx - FMath::FloorToFloat(ExactIdx);
	const FVector2D RiderPos = ToScreen(FMath::Lerp(CachedMapNormPts[Idx0], CachedMapNormPts[Idx1], Alpha));
	const FVector2D NextPos = ToScreen(CachedMapNormPts[(Idx0 + 3) % N]);
	FVector2D Dir = (NextPos - RiderPos);
	if (Dir.SizeSquared() > 0.01f)
	{
		Dir.Normalize();
		const FVector2D Tip = RiderPos + Dir * (9.0f * UiScale);
		DrawLine(RiderPos.X, RiderPos.Y, Tip.X, Tip.Y, FLinearColor(1.0f, 0.92f, 0.30f, 1.0f), 2.5f * UiScale);
	}

	// Glowing rider marker (outer ring + bright center dot)
	const float OuterR = 5.5f * UiScale;
	const float InnerR = 3.2f * UiScale;
	DrawRect(FLinearColor(0.15f, 0.85f, 1.0f, 0.85f), RiderPos.X - OuterR, RiderPos.Y - OuterR, OuterR * 2.0f, OuterR * 2.0f);
	DrawRect(FLinearColor::White, RiderPos.X - InnerR, RiderPos.Y - InnerR, InnerR * 2.0f, InnerR * 2.0f);
}

void ACyclingHUD::DrawElevationCard(
	const ACyclingRiderPawn* Rider,
	float X, float Y, float W, float H,
	float UiScale)
{
	const int32 N = CachedElevMeters.Num();
	if (N < 2 || CachedTotalLengthM <= 1.0f)
	{
		return;
	}

	DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.74f), X, Y, W, H);
	DrawBorderRect(X, Y, W, H, FLinearColor(0.55f, 0.65f, 0.78f, 0.42f), 1.0f);

	// Rolling window: -300 m behind to +2700 m ahead (3.0 km total) for gear-shifting visibility
	constexpr float BehindM = 300.0f;
	constexpr float AheadM = 2700.0f;
	constexpr float WindowM = BehindM + AheadM;

	const float RiderDistM = FMath::Fmod(Rider->GetDistanceAlongSplineCm() * 0.01f, CachedTotalLengthM);

	auto SampleProfile = [&](float DistM, float& OutElevM, float& OutGradePct)
	{
		float Wrapped = FMath::Fmod(DistM, CachedTotalLengthM);
		if (Wrapped < 0.0f)
		{
			Wrapped += CachedTotalLengthM;
		}
		const float FIdx = (Wrapped / CachedTotalLengthM) * N;
		const int32 I0 = FMath::FloorToInt(FIdx) % N;
		const int32 I1 = (I0 + 1) % N;
		const float A = FIdx - FMath::FloorToFloat(FIdx);
		OutElevM = FMath::Lerp(CachedElevMeters[I0], CachedElevMeters[I1], A);
		OutGradePct = FMath::Lerp(CachedEffectiveGrades[I0], CachedEffectiveGrades[I1], A);
	};

	// Compute current elevation & peak upcoming grade in next 600 m (for gear-shift cue)
	float CurrentElevM = 0.0f, DummyG = 0.0f;
	SampleProfile(RiderDistM, CurrentElevM, DummyG);

	float PeakAheadGrade = 0.0f;
	for (int32 k = 1; k <= 12; ++k)
	{
		float E = 0.0f, G = 0.0f;
		SampleProfile(RiderDistM + k * 50.0f, E, G);
		if (FMath::Abs(G) > FMath::Abs(PeakAheadGrade))
		{
			PeakAheadGrade = G;
		}
	}

	const int32 HeaderPt = FMath::RoundToInt(10.0f * UiScale);
	const int32 TickPt = FMath::RoundToInt(9.0f * UiScale);
	const float HeaderH = 22.0f * UiScale;
	const float FooterH = 18.0f * UiScale;
	DrawCrispText(TEXT("ELEVATION"), FLinearColor(0.68f, 0.74f, 0.82f, 1.0f), X + 10.0f * UiScale, Y + 5.0f * UiScale, HeaderPt, true);
	DrawCrispText(
		FString::Printf(TEXT("Next 600m: %+.1f%%"), PeakAheadGrade),
		GetGradeColor(PeakAheadGrade),
		X + W - 118.0f * UiScale,
		Y + 5.0f * UiScale,
		HeaderPt,
		true);

	const float PadX = 10.0f * UiScale;
	const float PlotX = X + PadX;
	const float PlotY = Y + HeaderH + 6.0f * UiScale;
	const float PlotW = W - PadX * 2.0f;
	const float PlotH = H - HeaderH - FooterH - 8.0f * UiScale;
	const float PlotBottom = PlotY + PlotH;

	const float ElevMin = CachedMinElevM - 2.0f;
	const float ElevSpan = FMath::Max(CachedMaxElevM - CachedMinElevM + 8.0f, 15.0f);

	const int32 NumCols = FMath::Clamp(FMath::RoundToInt(PlotW / 2.0f), 60, 220);
	const float ColW = PlotW / static_cast<float>(NumCols);
	FVector2D PrevTopPt(PlotX, PlotBottom);

	for (int32 c = 0; c < NumCols; ++c)
	{
		const float Frac = (static_cast<float>(c) + 0.5f) / static_cast<float>(NumCols);
		const float SampleDistM = RiderDistM - BehindM + Frac * WindowM;
		float ElevM = 0.0f, GradePct = 0.0f;
		SampleProfile(SampleDistM, ElevM, GradePct);

		const float NormH = FMath::Clamp((ElevM - ElevMin) / ElevSpan, 0.04f, 1.0f);
		const float TopY = PlotBottom - NormH * PlotH;
		const float SliceX = PlotX + c * ColW;

		FLinearColor FillCol = GetGradeColor(GradePct);
		FillCol.A = (Frac < (BehindM / WindowM)) ? 0.22f : 0.48f;
		DrawRect(FillCol, SliceX, TopY, ColW + 0.5f, PlotBottom - TopY);

		const FVector2D CurTopPt(SliceX + ColW * 0.5f, TopY);
		if (c > 0)
		{
			const FLinearColor LineCol = (Frac < (BehindM / WindowM))
				? FLinearColor(0.75f, 0.80f, 0.86f, 0.55f)
				: FLinearColor(0.95f, 0.98f, 1.0f, 0.95f);
			DrawLine(PrevTopPt.X, PrevTopPt.Y, CurTopPt.X, CurTopPt.Y, LineCol, 1.8f * UiScale);
		}
		PrevTopPt = CurTopPt;
	}

	// Distance ticks (+1km, +2km)
	for (const float TickAheadM : { 1000.0f, 2000.0f })
	{
		const float TickX = PlotX + ((BehindM + TickAheadM) / WindowM) * PlotW;
		DrawLine(TickX, PlotY, TickX, PlotBottom, FLinearColor(1.0f, 1.0f, 1.0f, 0.16f), 1.0f);
		DrawCrispText(
			FString::Printf(TEXT("+%.0fkm"), TickAheadM * 0.001f),
			FLinearColor(0.65f, 0.72f, 0.80f, 0.85f),
			TickX - 14.0f * UiScale,
			PlotBottom + 2.0f * UiScale,
			TickPt,
			false);
	}

	// Rider vertical position line + glowing dot at YOU (x = BehindM / WindowM)
	const float YouX = PlotX + (BehindM / WindowM) * PlotW;
	const float YouNormH = FMath::Clamp((CurrentElevM - ElevMin) / ElevSpan, 0.04f, 1.0f);
	const float YouY = PlotBottom - YouNormH * PlotH;

	DrawLine(YouX, PlotY, YouX, PlotBottom, FLinearColor(1.0f, 1.0f, 1.0f, 0.75f), 1.5f * UiScale);
	const float DotR = 4.0f * UiScale;
	DrawRect(FLinearColor(0.15f, 0.85f, 1.0f, 0.95f), YouX - DotR, YouY - DotR, DotR * 2.0f, DotR * 2.0f);
	DrawRect(FLinearColor::White, YouX - DotR * 0.55f, YouY - DotR * 0.55f, DotR * 1.1f, DotR * 1.1f);

	DrawCrispText(
		FString::Printf(TEXT("YOU (%.0fm)"), CurrentElevM - CachedMinElevM),
		FLinearColor(0.92f, 0.96f, 1.0f, 0.95f),
		PlotX,
		PlotBottom + 2.0f * UiScale,
		TickPt,
		true);
}

void ACyclingHUD::DrawHUD()
{
	Super::DrawHUD();

	if (Canvas == nullptr || GEngine == nullptr)
	{
		return;
	}

	const APlayerController* PC = GetOwningPlayerController();
	const ACyclingRiderPawn* Rider = PC != nullptr ? Cast<ACyclingRiderPawn>(PC->GetPawn()) : nullptr;
	if (Rider == nullptr)
	{
		return;
	}

	EnsureTrailCache(Rider);

	const UCyclingBridgeSubsystem* Bridge = GetGameInstance() != nullptr
		? GetGameInstance()->GetSubsystem<UCyclingBridgeSubsystem>()
		: nullptr;

	// Resolution-aware UI scale (1.0 at ~1150p, ~1.55 at 4K 2160p) with native TrueType vector fonts
	const float UiScale = FMath::Clamp(Canvas->SizeY / 1150.0f, 0.85f, 1.55f);
	const int32 LabelPt = FMath::RoundToInt(10.5f * UiScale);
	const int32 ValuePt = FMath::RoundToInt(21.0f * UiScale);
	const int32 PillPt = FMath::RoundToInt(10.5f * UiScale);

	// Bottom-center cycling computer bar (crisp TrueType vector typography, wide columns for 3-digit flythrough speeds)
	const float PanelW = 880.0f * UiScale;
	const float PanelH = 96.0f * UiScale;
	const float PanelX = (Canvas->SizeX - PanelW) * 0.5f;
	const float PanelY = Canvas->SizeY - PanelH - 26.0f * UiScale;

	DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.78f), PanelX, PanelY, PanelW, PanelH);
	DrawBorderRect(PanelX, PanelY, PanelW, PanelH, FLinearColor(0.55f, 0.65f, 0.78f, 0.32f), 1.0f);

	const float Grade = Rider->CurrentGradePercent;
	const FLinearColor GradeColor = GetGradeColor(Grade);

	auto DrawMetric = [&](float ColIndex, const FString& Label, const FString& Value, const FLinearColor& ValueColor)
	{
		const float ColW = PanelW / 5.0f;
		const float X = PanelX + ColIndex * ColW + 18.0f * UiScale;
		DrawCrispText(Label, FLinearColor(0.68f, 0.73f, 0.80f, 1.0f), X, PanelY + 12.0f * UiScale, LabelPt, true);
		DrawCrispText(Value, ValueColor, X, PanelY + 34.0f * UiScale, ValuePt, true);
	};

	DrawMetric(0.0f, TEXT("POWER"), FString::Printf(TEXT("%d W"), FMath::RoundToInt(Rider->EffectivePowerWatts)), FLinearColor::White);
	DrawMetric(1.0f, TEXT("CADENCE"), FString::Printf(TEXT("%.0f rpm"), Rider->Telemetry.CadenceRpm), FLinearColor(0.65f, 0.88f, 1.0f, 1.0f));
	DrawMetric(2.0f, TEXT("SPEED"), FString::Printf(TEXT("%.1f km/h"), Rider->VirtualSpeedKmh), FLinearColor::White);
	DrawMetric(3.0f, TEXT("GRADE"), FString::Printf(TEXT("%+.1f %%"), Grade), GradeColor);
	DrawMetric(4.0f, TEXT("DISTANCE"), FString::Printf(TEXT("%.2f km"), Rider->DistanceTraveledMeters * 0.001f), FLinearColor(0.85f, 0.90f, 0.95f, 1.0f));

	// Top-left bridge status pill
	const float StatusW = 420.0f * UiScale;
	const float StatusH = 34.0f * UiScale;
	const float Margin = 20.0f * UiScale;
	DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.72f), Margin, Margin, StatusW, StatusH);
	DrawBorderRect(Margin, Margin, StatusW, StatusH, FLinearColor(0.55f, 0.65f, 0.78f, 0.36f), 1.0f);

	FString StatusText;
	FLinearColor StatusColor;
	if (Rider->Telemetry.bTrainerConnected)
	{
		StatusText = FString::Printf(
			TEXT("KICKR LIVE  |  Applied: %+.1f%%  |  UDP rx:%lld tx:%lld"),
			Rider->Telemetry.AppliedGradePercent,
			Bridge != nullptr ? Bridge->GetPacketsReceivedCount() : 0ll,
			Bridge != nullptr ? Bridge->GetPacketsSentCount() : 0ll);
		StatusColor = FLinearColor(0.30f, 0.95f, 0.50f, 1.0f);
	}
	else if (Rider->Telemetry.bBridgeAlive)
	{
		StatusText = TEXT("BRIDGE CONNECTED  |  WAITING FOR KICKR...");
		StatusColor = FLinearColor(1.0f, 0.82f, 0.25f, 1.0f);
	}
	else if (Rider->bSimPowerActive)
	{
		StatusText = FString::Printf(TEXT("SIM MODE (%.0f W)  |  [ / ] +-25W  |  [M] Off"), Rider->SimPowerWatts);
		StatusColor = FLinearColor(0.35f, 0.90f, 1.0f, 1.0f);
	}
	else if (Rider->bFlythroughActive)
	{
		StatusText = FString::Printf(TEXT("FLYTHROUGH (%.0f km/h)  |  [ / ] Speed  |  [F] Off"), Rider->FlythroughSpeedKmh);
		StatusColor = FLinearColor(0.45f, 0.92f, 1.0f, 1.0f);
	}
	else
	{
		StatusText = TEXT("BRIDGE OFFLINE (:9000)  |  [W] Ride  |  [M] Sim  |  [F] Fly");
		StatusColor = FLinearColor(1.0f, 0.55f, 0.35f, 1.0f);
	}

	DrawCrispText(StatusText, StatusColor, Margin + 12.0f * UiScale, Margin + 8.0f * UiScale, PillPt, true);

	// Compact Next-Landmark distance pill tucked neatly under top-left status bar
	const float LeftSubY = Margin + StatusH + 8.0f * UiScale;
	FString NextLmName;
	float NextLmMeters = 0.0f;
	if (Rider->GetNextLandmark(NextLmName, NextLmMeters))
	{
		const FString DistStr = (NextLmMeters < 1000.0f)
			? FString::Printf(TEXT("%d m"), FMath::RoundToInt(NextLmMeters))
			: FString::Printf(TEXT("%.2f km"), NextLmMeters * 0.001f);
		const FString NextText = FString::Printf(TEXT("NEXT: %s  —  %s"), *NextLmName, *DistStr);
		const float NextW = FMath::Max(320.0f * UiScale, static_cast<float>(NextText.Len()) * (static_cast<float>(PillPt) * 0.88f) + 48.0f * UiScale);
		const float NextH = 30.0f * UiScale;
		DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.70f), Margin, LeftSubY, NextW, NextH);
		DrawBorderRect(Margin, LeftSubY, NextW, NextH, FLinearColor(0.55f, 0.65f, 0.78f, 0.34f), 1.0f);
		DrawCrispText(NextText, FLinearColor(0.84f, 0.92f, 1.0f, 1.0f), Margin + 12.0f * UiScale, LeftSubY + 6.0f * UiScale, PillPt, false);
	}

	// Top-right compact hotkeys hint pill
	const bool bExtendedLm = Rider->RouteLandmarks.Num() > 9;
	const TCHAR* LmKeyHint = bExtendedLm ? TEXT("[Home/1-0/End]") : TEXT("[1-9]");
	const FString HintText = Rider->bFlythroughActive
		? FString::Printf(TEXT("FLYTHROUGH %.0f km/h  |  %s Landmarks  [G] Map  [F] Stop  [H] Help"), Rider->FlythroughSpeedKmh, LmKeyHint)
		: FString::Printf(TEXT("%s Landmarks  |  [G] Map  |  [M] Sim  |  [F] Fly  |  [H] Help"), LmKeyHint);
	const float HintW = (Rider->bFlythroughActive ? (bExtendedLm ? 560.0f : 495.0f) : (bExtendedLm ? 505.0f : 440.0f)) * UiScale;
	const float HintX = Canvas->SizeX - HintW - Margin;
	DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.72f), HintX, Margin, HintW, StatusH);
	DrawBorderRect(HintX, Margin, HintW, StatusH, FLinearColor(0.55f, 0.65f, 0.78f, 0.36f), 1.0f);
	DrawCrispText(
		HintText,
		Rider->bFlythroughActive ? FLinearColor(0.45f, 0.92f, 1.0f, 1.0f) : FLinearColor(0.75f, 0.80f, 0.86f, 1.0f),
		HintX + 12.0f * UiScale,
		Margin + 8.0f * UiScale,
		PillPt,
		false);

	// Expandable landmark legend when [H] is toggled; otherwise show Elevation Profile (+ optional Minimap)
	const float RightTopY = Margin + StatusH + 10.0f * UiScale;
	if (Rider->bShowHotkeysHelp)
	{
		TArray<FString> HelpLines;
		if (bExtendedLm)
		{
			static const TCHAR* ExtLabels[] = {
				TEXT("Home"), TEXT("1"), TEXT("2"), TEXT("3"), TEXT("4"), TEXT("5"),
				TEXT("6"), TEXT("7"), TEXT("8"), TEXT("9"), TEXT("0"), TEXT("End")
			};
			const int32 MaxLm = FMath::Min(Rider->RouteLandmarks.Num(), static_cast<int32>(UE_ARRAY_COUNT(ExtLabels)));
			for (int32 i = 0; i < MaxLm; ++i)
			{
				HelpLines.Add(FString::Printf(TEXT("%s : %s (%.2f km)"),
					ExtLabels[i], *Rider->RouteLandmarks[i].Name, Rider->RouteLandmarks[i].DistanceMeters * 0.001f));
			}
		}
		else
		{
			for (int32 i = 0; i < Rider->RouteLandmarks.Num() && i < 9; ++i)
			{
				HelpLines.Add(FString::Printf(TEXT("%d : %s (%.2f km)"),
					i + 1, *Rider->RouteLandmarks[i].Name, Rider->RouteLandmarks[i].DistanceMeters * 0.001f));
			}
		}
		HelpLines.Add(TEXT("PgUp/PgDn : +-1 km  (+Shift: +-5 km)"));
		HelpLines.Add(TEXT("G : Cycle Elevation / Minimap / Hidden"));
		HelpLines.Add(TEXT("P : Pause + Stats   T : Dynamic Sun"));
		HelpLines.Add(TEXT("V : Toggle DLSS 5 NR   M : Sim   F : Fly"));
		HelpLines.Add(TEXT("[ / ] : Speed/Watts   N : Mute  ,/. Vol"));
		HelpLines.Add(TEXT("Esc : Quit standalone app"));

		const float HelpW = 370.0f * UiScale;
		const float HelpH = (20.0f + HelpLines.Num() * 21.0f) * UiScale;
		const float HelpX = Canvas->SizeX - HelpW - Margin;
		DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.84f), HelpX, RightTopY, HelpW, HelpH);
		DrawBorderRect(HelpX, RightTopY, HelpW, HelpH, FLinearColor(0.55f, 0.65f, 0.78f, 0.42f), 1.0f);
		for (int32 i = 0; i < HelpLines.Num(); ++i)
		{
			DrawCrispText(HelpLines[i], FLinearColor(0.88f, 0.92f, 0.96f, 1.0f), HelpX + 14.0f * UiScale, RightTopY + (10.0f + i * 21.0f) * UiScale, PillPt, false);
		}
	}
	else if (Rider->bShowElevationProfile || Rider->bShowMinimap)
	{
		const float CardW = 260.0f * UiScale;
		const float MapH = 172.0f * UiScale;
		const float ElevH = 124.0f * UiScale;
		const float Gap = 10.0f * UiScale;
		const float CardX = Canvas->SizeX - CardW - Margin;
		float CurY = RightTopY;

		if (Rider->bShowElevationProfile)
		{
			DrawElevationCard(Rider, CardX, CurY, CardW, ElevH, UiScale);
			CurY += ElevH + Gap;
		}
		if (Rider->bShowMinimap)
		{
			DrawMinimapCard(Rider, CardX, CurY, CardW, MapH, UiScale);
		}
	}

	// Centered PAUSED + Session Stats summary card when paused with [P]
	if (Rider->bPaused)
	{
		const int32 TotalSec = FMath::RoundToInt(Rider->SessionElapsedSeconds);
		const int32 Hrs = TotalSec / 3600;
		const int32 Mins = (TotalSec % 3600) / 60;
		const int32 Secs = TotalSec % 60;
		const FString TimeStr = (Hrs > 0)
			? FString::Printf(TEXT("%d:%02d:%02d"), Hrs, Mins, Secs)
			: FString::Printf(TEXT("%02d:%02d"), Mins, Secs);

		const float PauseW = 540.0f * UiScale;
		const float PauseH = 148.0f * UiScale;
		const float PauseX = (Canvas->SizeX - PauseW) * 0.5f;
		const float PauseY = (Canvas->SizeY - PauseH) * 0.42f;
		DrawRect(FLinearColor(0.03f, 0.04f, 0.06f, 0.88f), PauseX, PauseY, PauseW, PauseH);
		DrawBorderRect(PauseX, PauseY, PauseW, PauseH, FLinearColor(0.45f, 0.88f, 1.0f, 0.80f), 1.5f);

		DrawCrispText(TEXT("RIDE PAUSED"), FLinearColor::White, PauseX + 20.0f * UiScale, PauseY + 12.0f * UiScale, FMath::RoundToInt(18.0f * UiScale), true);
		DrawCrispText(TEXT("Press [P] to resume"), FLinearColor(0.65f, 0.86f, 1.0f, 1.0f), PauseX + PauseW - 155.0f * UiScale, PauseY + 18.0f * UiScale, PillPt, false);

		DrawLine(PauseX + 18.0f * UiScale, PauseY + 46.0f * UiScale, PauseX + PauseW - 18.0f * UiScale, PauseY + 46.0f * UiScale, FLinearColor(0.55f, 0.65f, 0.78f, 0.30f), 1.0f);

		const FString Row1 = FString::Printf(
			TEXT("TIME: %s    |    DISTANCE: %.2f km    |    CLIMB: +%d m"),
			*TimeStr,
			Rider->DistanceTraveledMeters * 0.001f,
			FMath::RoundToInt(Rider->SessionElevationGainMeters));
		const FString Row2 = FString::Printf(
			TEXT("AVG POWER: %d W    |    MAX: %d W    |    AVG SPEED: %.1f km/h"),
			FMath::RoundToInt(Rider->SessionAvgWatts),
			FMath::RoundToInt(Rider->SessionMaxWatts),
			Rider->SessionAvgSpeedKmh);

		DrawCrispText(Row1, FLinearColor(0.92f, 0.96f, 1.0f, 1.0f), PauseX + 20.0f * UiScale, PauseY + 62.0f * UiScale, FMath::RoundToInt(12.0f * UiScale), true);
		DrawCrispText(Row2, FLinearColor(0.75f, 0.86f, 0.96f, 1.0f), PauseX + 20.0f * UiScale, PauseY + 96.0f * UiScale, FMath::RoundToInt(12.0f * UiScale), false);
	}

	// Center-top transient toast banner when jumping or toggling modes (auto-sized to text width)
	if (Rider->StatusBannerTimeRemaining > 0.0f && !Rider->StatusBannerText.IsEmpty())
	{
		const float Alpha = FMath::Clamp(Rider->StatusBannerTimeRemaining / 0.6f, 0.0f, 1.0f);
		const int32 BannerPt = FMath::RoundToInt(13.0f * UiScale);
		const float EstTextW = static_cast<float>(Rider->StatusBannerText.Len()) * (static_cast<float>(BannerPt) * 0.72f);
		const float BannerW = FMath::Clamp(EstTextW + 44.0f * UiScale, 360.0f * UiScale, Canvas->SizeX * 0.85f);
		const float BannerH = 42.0f * UiScale;
		const float BannerX = (Canvas->SizeX - BannerW) * 0.5f;
		const float BannerY = RightTopY;
		DrawRect(FLinearColor(0.04f, 0.06f, 0.09f, 0.84f * Alpha), BannerX, BannerY, BannerW, BannerH);
		DrawBorderRect(BannerX, BannerY, BannerW, BannerH, FLinearColor(0.55f, 0.65f, 0.78f, 0.35f * Alpha), 1.0f);
		DrawCrispText(Rider->StatusBannerText, FLinearColor(0.95f, 0.98f, 1.0f, Alpha), BannerX + 20.0f * UiScale, BannerY + 10.0f * UiScale, BannerPt, true);
	}
}
