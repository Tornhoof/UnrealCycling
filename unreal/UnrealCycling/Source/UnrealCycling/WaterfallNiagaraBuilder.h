#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WaterfallNiagaraBuilder.generated.h"

class UMaterialInterface;
class UNiagaraSystem;

UCLASS()
class UNREALCYCLING_API UWaterfallNiagaraBuilder : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Editor-only builder that enables MATUSAGE_NiagaraSprites on the 3 particle materials and creates
	 * 3 clean GPU Niagara systems (so each can be placed at its exact world elevation: cliff crest, plunge boulders, mist):
	 *   - <BasePackageDir>/NS_Waterfall_Cascade  (Cascade_Streams + Cascade_Droplets -> place at cliff crest!)
	 *   - <BasePackageDir>/NS_Waterfall_Spray    (Plunge_BounceSpray -> place at plunge boulders!)
	 *   - <BasePackageDir>/NS_Waterfall_Mist     (Plunge_Mist -> place at plunge pool!)
	 */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "UnrealCycling|VFX")
	static TArray<UNiagaraSystem*> BuildAlpineWaterfallSystems(
		const FString& BasePackageDir,
		UMaterialInterface* CoreMaterial,
		UMaterialInterface* SprayMaterial,
		UMaterialInterface* MistMaterial);
};
