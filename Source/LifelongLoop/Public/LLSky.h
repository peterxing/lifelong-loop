#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LLSky.generated.h"

class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UMaterialParameterCollection;
class UPostProcessComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ELLWeather : uint8 { Clear, Cloudy, Rain };

/** The sun over Singapore (1.35 N, 103.8 E), the weather, and the camera's exposure and colour. */
UCLASS()
class LIFELONGLOOP_API ALLSky : public AActor
{
	GENERATED_BODY()

public:
	ALLSky();
	virtual void BeginPlay() override;
	virtual void Tick(float Delta) override;
#if WITH_EDITOR
	virtual void OnConstruction(const FTransform& T) override;
#endif

	static ALLSky* Get(const UObject* Context);
	static float NightAmount(const UObject* Context);
	/** 1 once people would turn the lights on: from late afternoon, or sooner under heavy cloud. */
	static float LampAmount(const UObject* Context);

	void SetHour(float NewHour, float Seconds = 0.f);
	void SetWeather(ELLWeather NewWeather, float Seconds = 4.f);
	void SetFocus(float Metres, float Strength);
	float GetHour() const { return Hour; }
	float GetNight() const { return Night; }
	ELLWeather GetWeather() const { return Weather; }

	/** Real minutes for a full day, or 0 to hold the clock still. */
	UPROPERTY(EditAnywhere, Category = "Sky") float DayMinutes = 0.f;
	UPROPERTY(EditAnywhere, Category = "Sky", meta = (ClampMin = 0, ClampMax = 24)) float Hour = 16.6f;

	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<UPostProcessComponent> Post;

private:
	void Apply();

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<UDirectionalLightComponent> Sun;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<UDirectionalLightComponent> Moon;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<USkyAtmosphereComponent> Air;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<USkyLightComponent> SkyLight;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY(VisibleAnywhere, Category = "Sky") TObjectPtr<UStaticMeshComponent> Dome;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Dials;

	ELLWeather Weather = ELLWeather::Clear;
	float FromHour = 0, ToHour = -1, HourTime = 0, HourSpan = 0;
	float Wet = 0, Grey = 0, Night = 0, Dusk = 0;
	float WetGoal = 0, GreyGoal = 0, WeatherSpeed = 0.25f;
	float Since = 0;
};
