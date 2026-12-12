#include "WaterfallNiagaraBuilder.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraEditorUtilities.h"
#include "NiagaraEmitter.h"
#include "NiagaraGraph.h"
#include "NiagaraNodeOutput.h"
#include "NiagaraScript.h"
#include "NiagaraScriptSource.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemFactoryNew.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#include "ViewModels/Stack/NiagaraStackGraphUtilities.h"

namespace
{
	template <typename T>
	void SetRapidParamBySuffix(UNiagaraScript* Script, const FString& Suffix, const T& Value)
	{
		if (!Script) return;
		FNiagaraParameterStore& Store = Script->RapidIterationParameters;
		TArray<FNiagaraVariable> Vars;
		Store.GetParameters(Vars);
		for (const FNiagaraVariable& Var : Vars)
		{
			const FString Name = Var.GetName().ToString();
			if (Name.EndsWith(Suffix))
			{
				Store.SetParameterValue<T>(Value, Var, false);
			}
		}
	}

	void SetAllScriptsParamFloat(FVersionedNiagaraEmitterData* Data, const FString& Suffix, float Value)
	{
		if (!Data) return;
		SetRapidParamBySuffix<float>(Data->EmitterUpdateScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<float>(Data->SpawnScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<float>(Data->UpdateScriptProps.Script, Suffix, Value);
	}

	void SetAllScriptsParamVec2(FVersionedNiagaraEmitterData* Data, const FString& Suffix, const FVector2f& Value)
	{
		if (!Data) return;
		SetRapidParamBySuffix<FVector2f>(Data->EmitterUpdateScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FVector2f>(Data->SpawnScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FVector2f>(Data->UpdateScriptProps.Script, Suffix, Value);
	}

	void SetAllScriptsParamVec3(FVersionedNiagaraEmitterData* Data, const FString& Suffix, const FVector3f& Value)
	{
		if (!Data) return;
		SetRapidParamBySuffix<FVector3f>(Data->EmitterUpdateScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FVector3f>(Data->SpawnScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FVector3f>(Data->UpdateScriptProps.Script, Suffix, Value);
	}

	void SetAllScriptsParamColor(FVersionedNiagaraEmitterData* Data, const FString& Suffix, const FLinearColor& Value)
	{
		if (!Data) return;
		SetRapidParamBySuffix<FLinearColor>(Data->EmitterUpdateScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FLinearColor>(Data->SpawnScriptProps.Script, Suffix, Value);
		SetRapidParamBySuffix<FLinearColor>(Data->UpdateScriptProps.Script, Suffix, Value);
	}

	void AddUpdateModuleBeforeSolve(FVersionedNiagaraEmitterData* Data, const TCHAR* ModuleAssetPath, const FString& SuggestedName)
	{
		if (!Data) return;
		UNiagaraScript* ModuleScript = LoadObject<UNiagaraScript>(nullptr, ModuleAssetPath);
		UNiagaraScriptSource* Source = Cast<UNiagaraScriptSource>(Data->GraphSource);
		if (!ModuleScript || !Source || !Source->NodeGraph) return;

		UNiagaraNodeOutput* UpdateOutput = nullptr;
		for (UEdGraphNode* Node : Source->NodeGraph->Nodes)
		{
			if (UNiagaraNodeOutput* OutNode = Cast<UNiagaraNodeOutput>(Node))
			{
				if (OutNode->GetUsage() == ENiagaraScriptUsage::ParticleUpdateScript)
				{
					UpdateOutput = OutNode;
					break;
				}
			}
		}
		if (!UpdateOutput) return;

		FNiagaraStackGraphUtilities::AddScriptModuleToStack(ModuleScript, *UpdateOutput, 1, SuggestedName);
	}

	void EnsureMaterialSpriteUsage(UMaterialInterface* MatIface)
	{
		if (UMaterial* Mat = MatIface ? MatIface->GetMaterial() : nullptr)
		{
			bool bNeedsRecompile = false;
			if (Mat->bOutputTranslucentVelocity)
			{
				Mat->bOutputTranslucentVelocity = false;
				bNeedsRecompile = true;
			}
			Mat->SetMaterialUsage(bNeedsRecompile, MATUSAGE_NiagaraSprites);
			Mat->SetMaterialUsage(bNeedsRecompile, MATUSAGE_ParticleSprites);
			if (bNeedsRecompile)
			{
				Mat->PreEditChange(nullptr);
				Mat->PostEditChange();
			}
			Mat->MarkPackageDirty();
			UPackage* Pkg = Mat->GetOutermost();
			const FString FileName = FPackageName::LongPackageNameToFilename(Pkg->GetName(), FPackageName::GetAssetPackageExtension());
			FSavePackageArgs SaveArgs;
			SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
			UPackage::SavePackage(Pkg, Mat, *FileName, SaveArgs);
			UE_LOG(LogTemp, Log, TEXT("[WfNiagara] Enabled MATUSAGE_NiagaraSprites & saved %s"), *Pkg->GetName());
		}
	}

	struct FEmitterPreset
	{
		FName Name;
		float SpawnRate;
		float SphereRadius;
		FVector3f NonUniformScale;
		FVector3f ConeAxis;
		float ConeAngle;
		float SpeedMin;
		float SpeedMax;
		FVector3f Gravity;
		float Drag;
		float LifeMin;
		float LifeMax;
		float SizeMin;
		float SizeMax;
		FLinearColor Color;
		FVector3f ScaleRGB;
		UMaterialInterface* Material;
		bool bVelocityAligned;
		bool bAddCurlNoise;
		bool bAddCollision;
		bool bUseGPU;
		bool bStretchBySpeed;
		float CurlStrength;
		float CurlFreq;
		FVector2f SpeedScaleMin;
		FVector2f SpeedScaleMax;
		float SpeedThreshold;
	};

	UNiagaraSystem* CreateSystemWithPresets(
		UNiagaraEmitter* FountainTemplate,
		const FString& AssetPackagePath,
		const TArray<FEmitterPreset>& Presets)
	{
		const FString AssetName = FPackageName::GetLongPackageAssetName(AssetPackagePath);
		UPackage* Package = CreatePackage(*AssetPackagePath);
		Package->FullyLoad();

		if (UObject* Existing = StaticFindObject(nullptr, Package, *AssetName))
		{
			Existing->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
		}

		UFactory* Factory = NewObject<UNiagaraSystemFactoryNew>();
		UNiagaraSystem* System = Cast<UNiagaraSystem>(
			Factory->FactoryCreateNew(UNiagaraSystem::StaticClass(), Package, *AssetName, RF_Public | RF_Standalone, nullptr, GWarn));
		if (!System) return nullptr;

		System->bFixedBounds = true;
		System->SetFixedBounds(FBox(FVector(-2400.0, -2400.0, -2400.0), FVector(2400.0, 2400.0, 2400.0)));
		System->SetWarmupTime(2.5f);
		System->SetWarmupTickDelta(1.0f / 30.0f);

		const FGuid TemplateVersion = FountainTemplate->GetExposedVersion().VersionGuid;

		for (const FEmitterPreset& P : Presets)
		{
			const FGuid HandleId = FNiagaraEditorUtilities::AddEmitterToSystem(*System, *FountainTemplate, TemplateVersion, true);
			FNiagaraEmitterHandle* Handle = System->GetEmitterHandles().FindByPredicate(
				[&HandleId](const FNiagaraEmitterHandle& H) { return H.GetId() == HandleId; });
			if (!Handle) continue;

			Handle->SetName(P.Name, *System);
			FVersionedNiagaraEmitterData* Data = Handle->GetEmitterData();
			if (!Data) continue;

			Data->SimTarget = P.bUseGPU ? ENiagaraSimTarget::GPUComputeSim : ENiagaraSimTarget::CPUSim;
			Data->bLocalSpace = true;
			Data->CalculateBoundsMode = ENiagaraEmitterCalculateBoundMode::Fixed;
			Data->FixedBounds = FBox(FVector(-2200.0, -2200.0, -2200.0), FVector(2200.0, 2200.0, 2200.0));

			if (P.bAddCurlNoise)
			{
				AddUpdateModuleBeforeSolve(Data, TEXT("/Niagara/Modules/Update/Forces/CurlNoiseForce.CurlNoiseForce"), TEXT("CurlNoiseForce"));
			}
			if (P.bAddCollision)
			{
				AddUpdateModuleBeforeSolve(Data, TEXT("/Niagara/Modules/Collision/Collision.Collision"), TEXT("Collision"));
			}
			if (P.bStretchBySpeed)
			{
				AddUpdateModuleBeforeSolve(Data, TEXT("/Niagara/Modules/Update/Size/ScaleSpriteSizeBySpeed.ScaleSpriteSizeBySpeed"), TEXT("ScaleSpriteSizeBySpeed"));
			}

			for (UNiagaraRendererProperties* RP : Data->GetRenderers())
			{
				if (UNiagaraSpriteRendererProperties* SR = Cast<UNiagaraSpriteRendererProperties>(RP))
				{
					if (P.Material)
					{
						SR->Material = P.Material;
					}
					SR->Alignment = P.bVelocityAligned ? ENiagaraSpriteAlignment::VelocityAligned : ENiagaraSpriteAlignment::Unaligned;
					SR->FacingMode = ENiagaraSpriteFacingMode::FaceCamera;
					SR->bSortOnlyWhenTranslucent = true;
					SR->SortMode = ENiagaraSortMode::ViewDepth;
				}
			}

			System->RequestCompile(false);
			System->WaitForCompilationComplete();

			SetAllScriptsParamFloat(Data, TEXT(".SpawnRate.SpawnRate"), P.SpawnRate);
			SetAllScriptsParamFloat(Data, TEXT(".ShapeLocation.Sphere Radius"), P.SphereRadius);
			SetAllScriptsParamVec3(Data, TEXT(".ShapeLocation.Non Uniform Scale"), P.NonUniformScale);
			SetAllScriptsParamVec3(Data, TEXT(".AddVelocity.Cone Axis"), P.ConeAxis.GetSafeNormal());
			SetAllScriptsParamFloat(Data, TEXT(".AddVelocity.Cone Angle"), P.ConeAngle);
			SetAllScriptsParamFloat(Data, TEXT(".RandomRangeFloat.Minimum"), P.SpeedMin);
			SetAllScriptsParamFloat(Data, TEXT(".RandomRangeFloat.Maximum"), P.SpeedMax);
			SetAllScriptsParamVec3(Data, TEXT(".GravityForce.Gravity"), P.Gravity);
			SetAllScriptsParamFloat(Data, TEXT(".Drag.Drag"), P.Drag);
			SetAllScriptsParamFloat(Data, TEXT(".InitializeParticle.Lifetime Min"), P.LifeMin);
			SetAllScriptsParamFloat(Data, TEXT(".InitializeParticle.Lifetime Max"), P.LifeMax);
			SetAllScriptsParamFloat(Data, TEXT(".InitializeParticle.Uniform Sprite Size Min"), P.SizeMin);
			SetAllScriptsParamFloat(Data, TEXT(".InitializeParticle.Uniform Sprite Size Max"), P.SizeMax);
			SetAllScriptsParamColor(Data, TEXT(".InitializeParticle.Color"), P.Color);
			SetAllScriptsParamVec3(Data, TEXT(".ScaleColor.Scale RGB"), P.ScaleRGB);

			if (P.bAddCurlNoise)
			{
				SetAllScriptsParamFloat(Data, TEXT(".CurlNoiseForce.Noise Strength"), P.CurlStrength);
				SetAllScriptsParamFloat(Data, TEXT(".CurlNoiseForce.Noise Frequency"), P.CurlFreq);
			}
			if (P.bAddCollision)
			{
				SetAllScriptsParamFloat(Data, TEXT(".Collision.Restitution"), 0.25f);
				SetAllScriptsParamFloat(Data, TEXT(".Collision.Friction"), 0.14f);
			}
			if (P.bStretchBySpeed)
			{
				SetAllScriptsParamVec2(Data, TEXT(".ScaleSpriteSizeBySpeed.Min Scale Factor"), P.SpeedScaleMin);
				SetAllScriptsParamVec2(Data, TEXT(".ScaleSpriteSizeBySpeed.Max Scale Factor"), P.SpeedScaleMax);
				SetAllScriptsParamFloat(Data, TEXT(".ScaleSpriteSizeBySpeed.Velocity Threshold"), P.SpeedThreshold);
			}
		}

		System->MarkPackageDirty();
		System->RequestCompile(false);
		System->WaitForCompilationComplete();

		FAssetRegistryModule::AssetCreated(System);
		const FString FileName = FPackageName::LongPackageNameToFilename(AssetPackagePath, FPackageName::GetAssetPackageExtension());
		FSavePackageArgs SaveArgs;
		SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
		const bool bSaved = UPackage::SavePackage(Package, System, *FileName, SaveArgs);
		UE_LOG(LogTemp, Log, TEXT("[WfNiagara] Built & saved %s (saved=%d, emitters=%d)"), *AssetPackagePath, bSaved ? 1 : 0, System->GetNumEmitters());
		return System;
	}
}
#endif

TArray<UNiagaraSystem*> UWaterfallNiagaraBuilder::BuildAlpineWaterfallSystems(
	const FString& BasePackageDir,
	UMaterialInterface* CoreMaterial,
	UMaterialInterface* SprayMaterial,
	UMaterialInterface* MistMaterial)
{
	TArray<UNiagaraSystem*> Result;
#if WITH_EDITOR
	// 1. CRITICAL: Enable MATUSAGE_NiagaraSprites on all 3 materials so Niagara NEVER falls back to grey squares!
	EnsureMaterialSpriteUsage(CoreMaterial);
	EnsureMaterialSpriteUsage(SprayMaterial);
	EnsureMaterialSpriteUsage(MistMaterial);

	UNiagaraEmitter* FountainTemplate = LoadObject<UNiagaraEmitter>(
		nullptr,
		TEXT("/Niagara/DefaultAssets/Templates/Emitters/Fountain.Fountain"));
	if (!FountainTemplate)
	{
		UE_LOG(LogTemp, Error, TEXT("[WfNiagara] Failed to load Fountain emitter template!"));
		return Result;
	}

	// System 1: Main falling waterfall cascade (GPU, sleek braided velocity-stretched frothy ribbons + sparkling droplets!)
	// Fall time from 8.2m under -980cm/s^2 is sqrt(2*8.2/9.8) = 1.29s -> lifetime 1.24..1.42s lands cleanly in UE5 Water pond!
	// System 1: UPPER STREAM FEEDER — rushes horizontally over the topmost mossy rock channel into the crest lip so you clearly see where the water comes from!
	const TArray<FEmitterPreset> UpperCrestPresets = {
		{
			FName(TEXT("UpperCrest_Streams")),
			14000.0f,
			100.0f,
			FVector3f(0.65f, 1.30f, 0.14f),        // Embedded flush across the topmost rock channel
			FVector3f(1.0f, 0.0f, -0.10f),         // Rush forward (+X) over the topmost crest rock
			14.0f,
			175.0f, 290.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.06f,
			1.85f, 2.20f,                          // Flows over crest & joins the full fall all the way down into the pond!
			22.0f, 48.0f,
			FLinearColor(0.98f, 0.99f, 1.0f, 0.86f),
			FVector3f(1.0f, 1.0f, 1.0f),
			CoreMaterial,
			true, true, false, true, true,
			320.0f, 0.016f,
			FVector2f(0.85f, 1.35f), FVector2f(0.28f, 4.60f), 850.0f
		},
		{
			FName(TEXT("UpperCrest_Droplets")),
			9000.0f,
			100.0f,
			FVector3f(0.60f, 1.45f, 0.20f),
			FVector3f(1.0f, 0.0f, -0.05f),
			24.0f,
			185.0f, 340.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.12f,
			1.80f, 2.15f,
			4.5f, 12.0f,
			FLinearColor(0.99f, 1.0f, 1.0f, 0.95f),
			FVector3f(1.0f, 1.0f, 1.0f),
			SprayMaterial,
			true, true, false, true, true,
			420.0f, 0.022f,
			FVector2f(0.80f, 1.15f), FVector2f(0.32f, 3.50f), 800.0f
		}
	};

	// System 2: MAIN CASCADE — embedded FLUSH in the topmost rock lip, high-density & long-lived (2.05..2.35s) so it plunges FULL-STRENGTH INTO the UE5 Water pond!
	// Fall time for 10m is ~1.43s -> Lifetime 2.05..2.35s guarantees FULL 100% opacity & density all the way INTO & below the pond surface (ZERO 1m gap!)
	const TArray<FEmitterPreset> CascadePresets = {
		{
			FName(TEXT("Cascade_CoreStreams")),
			22000.0f,
			100.0f,
			FVector3f(0.45f, 1.45f, 0.20f),        // Embedded deep & flush into the topmost rock lip (ZERO 30cm gap!)
			FVector3f(1.0f, 0.0f, -0.18f),         // Launch outward (+X) & down off topmost mossy granite crest
			14.0f,
			155.0f, 275.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.05f,
			2.05f, 2.35f,                          // Long lifetime -> enters pond at ~0.65 normalized age (100% dense all the way into water!)
			22.0f, 50.0f,                          // Thick, braided silky liquid ribbons with lacy edges!
			FLinearColor(0.98f, 0.99f, 1.0f, 0.80f),
			FVector3f(1.0f, 1.0f, 1.0f),
			CoreMaterial,
			true, true, false, true, true,         // VelocityAligned + CurlNoise + GPU + StretchBySpeed!
			380.0f, 0.016f,
			FVector2f(0.85f, 1.35f), FVector2f(0.26f, 4.80f), 900.0f
		},
		{
			FName(TEXT("Cascade_FineDroplets")),
			22000.0f,
			100.0f,
			FVector3f(0.55f, 1.80f, 0.26f),
			FVector3f(1.0f, 0.0f, -0.08f),
			25.0f,
			175.0f, 345.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.11f,
			2.00f, 2.30f,
			5.0f, 13.5f,                           // Rich sparkling droplets plunging all the way into the pond!
			FLinearColor(0.99f, 1.0f, 1.0f, 0.96f),
			FVector3f(1.0f, 1.0f, 1.0f),
			SprayMaterial,
			true, true, false, true, true,         // VelocityAligned + CurlNoise + GPU + StretchBySpeed!
			450.0f, 0.022f,
			FVector2f(0.80f, 1.15f), FVector2f(0.32f, 3.60f), 850.0f
		}
	};

	// System 3: Secondary staggered sunlit side-veil spilling flush off the rocky shoulder all the way into the pond
	const TArray<FEmitterPreset> SideVeilPresets = {
		{
			FName(TEXT("SideVeil_Streams")),
			9500.0f,
			100.0f,
			FVector3f(0.35f, 0.78f, 0.18f),        // Embedded flush in rocky shoulder
			FVector3f(1.0f, 0.0f, -0.20f),
			17.0f,
			135.0f, 235.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.07f,
			1.95f, 2.25f,                          // Reaches all the way into the UE5 Water pond!
			18.0f, 40.0f,
			FLinearColor(0.97f, 0.99f, 1.0f, 0.76f),
			FVector3f(1.0f, 1.0f, 1.0f),
			CoreMaterial,
			true, true, false, true, true,
			330.0f, 0.018f,
			FVector2f(0.85f, 1.35f), FVector2f(0.26f, 4.40f), 850.0f
		}
	};

	// System 4: Tight plunge-pool impact (energetic CPU 3D rock-collision bounce spray + TIGHT 1.8m impact boil so rest of pond stays crystal-clear water!)
	const TArray<FEmitterPreset> SprayPresets = {
		{
			FName(TEXT("Plunge_BounceSpray")),
			6500.0f,
			100.0f,
			FVector3f(0.75f, 1.45f, 0.16f),
			FVector3f(0.35f, 0.0f, 1.0f),
			58.0f,
			250.0f, 600.0f,
			FVector3f(0.0f, 0.0f, -980.0f),
			0.24f,
			0.50f, 1.10f,
			4.5f, 11.5f,                           // Energetic sparkling droplets bursting off wet plunge boulders
			FLinearColor(0.98f, 0.99f, 1.0f, 0.96f),
			FVector3f(1.0f, 1.0f, 1.0f),
			SprayMaterial,
			true, false, true, false, true,        // CPU Sim + REAL 3D Rock Collision + Velocity Streak!
			0.0f, 0.0f,
			FVector2f(0.75f, 1.00f), FVector2f(0.38f, 2.70f), 600.0f
		},
		{
			FName(TEXT("Plunge_FoamChurn")),
			2200.0f,
			100.0f,
			FVector3f(0.55f, 1.05f, 0.05f),        // TIGHT impact boil right where cascade enters pond (keeps outer UE5 Water pond crystal-clear!)
			FVector3f(0.25f, 0.0f, 0.12f),
			82.0f,
			45.0f, 135.0f,
			FVector3f(0.0f, 0.0f, -45.0f),
			2.20f,
			0.55f, 1.05f,
			24.0f, 52.0f,
			FLinearColor(0.97f, 0.99f, 1.0f, 0.65f),
			FVector3f(1.0f, 1.0f, 1.0f),
			CoreMaterial,
			false, true, false, true, false,
			180.0f, 0.016f,
			FVector2f(1.0f, 1.0f), FVector2f(1.0f, 1.0f), 1000.0f
		}
	};

	// System 5: Light airy backlit plunge mist right at the impact zone (does NOT blanket the whole pond!)
	const TArray<FEmitterPreset> MistPresets = {
		{
			FName(TEXT("Plunge_Mist")),
			30.0f,
			100.0f,
			FVector3f(0.80f, 1.45f, 0.28f),
			FVector3f(0.45f, 0.0f, 0.85f),
			55.0f,
			38.0f, 95.0f,
			FVector3f(0.0f, 0.0f, 22.0f),
			1.05f,
			1.6f, 2.6f,
			115.0f, 200.0f,
			FLinearColor(0.94f, 0.97f, 1.0f, 0.42f),
			FVector3f(1.0f, 1.0f, 1.0f),
			MistMaterial,
			false, true, false, true, false,
			80.0f, 0.006f,
			FVector2f(1.0f, 1.0f), FVector2f(1.0f, 1.0f), 1000.0f
		}
	};

	Result.Add(CreateSystemWithPresets(FountainTemplate, BasePackageDir + TEXT("/NS_Waterfall_UpperCrest"), UpperCrestPresets));
	Result.Add(CreateSystemWithPresets(FountainTemplate, BasePackageDir + TEXT("/NS_Waterfall_Cascade"), CascadePresets));
	Result.Add(CreateSystemWithPresets(FountainTemplate, BasePackageDir + TEXT("/NS_Waterfall_SideVeil"), SideVeilPresets));
	Result.Add(CreateSystemWithPresets(FountainTemplate, BasePackageDir + TEXT("/NS_Waterfall_Spray"), SprayPresets));
	Result.Add(CreateSystemWithPresets(FountainTemplate, BasePackageDir + TEXT("/NS_Waterfall_Mist"), MistPresets));
#endif
	return Result;
}
