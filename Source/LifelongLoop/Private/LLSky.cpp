#include "LLSky.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"

ALLSky::ALLSky()
{
	PrimaryActorTick.bCanEverTick = true;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(Root);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->SetAtmosphereSunLight(true);
	Sun->SetAtmosphereSunLightIndex(0);
	Sun->LightSourceAngle = 0.9f;
	Sun->DynamicShadowDistanceMovableLight = 60000;
	Sun->bCastCloudShadows = false;

	Moon = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Moon"));
	Moon->SetupAttachment(Root);
	Moon->SetMobility(EComponentMobility::Movable);
	Moon->SetAtmosphereSunLight(true);
	Moon->SetAtmosphereSunLightIndex(1);
	Moon->SetLightColor(FLinearColor(0.62f, 0.74f, 1.f));
	Moon->SetCastShadows(false);
	Moon->SetRelativeRotation(FRotator(-52, 140, 0));
	Moon->ForwardShadingPriority = -1;

	Air = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Air"));
	Air->SetupAttachment(Root);
	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(Root);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;
	SkyLight->bLowerHemisphereIsBlack = false;
	SkyLight->LowerHemisphereColor = FLinearColor(0.10f, 0.12f, 0.09f);

	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Root);
	Fog->SetFogDensity(0.0022f);
	Fog->SetFogHeightFalloff(0.045f);
	Fog->SetFogMaxOpacity(0.94f);
	Fog->SetStartDistance(4000);
	Fog->SecondFogData.FogDensity = 0.00034f;
	Fog->SecondFogData.FogHeightFalloff = 0.008f;

	Dome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Dome"));
	Dome->SetupAttachment(Root);
	Dome->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Dome->SetCastShadow(false);
	Dome->SetWorldScale3D(FVector(200000));
	Dome->bAffectDistanceFieldLighting = false;
	Dome->bAffectDynamicIndirectLighting = false;

	Post = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Post"));
	Post->SetupAttachment(Root);
	Post->bUnbound = true;
	FPostProcessSettings& P = Post->Settings;
	P.bOverride_AutoExposureMethod = true;
	P.AutoExposureMethod = AEM_Histogram;
	P.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	P.AutoExposureApplyPhysicalCameraExposure = false;
	P.bOverride_AutoExposureBias = true;
	P.AutoExposureBias = 0.f;
	P.bOverride_AutoExposureMinBrightness = true;
	P.bOverride_AutoExposureMaxBrightness = true;
	P.bOverride_AutoExposureSpeedUp = true;
	P.AutoExposureSpeedUp = 2.2f;
	P.bOverride_AutoExposureSpeedDown = true;
	P.AutoExposureSpeedDown = 1.4f;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = 0.45f;
	P.bOverride_VignetteIntensity = true;
	P.VignetteIntensity = 0.22f;
	P.bOverride_MotionBlurAmount = true;
	P.MotionBlurAmount = 0.f;
	P.bOverride_ColorSaturation = true;
	P.ColorSaturation = FVector4(1.09, 1.09, 1.09, 1);
	P.bOverride_ColorContrast = true;
	P.ColorContrast = FVector4(1.05, 1.05, 1.05, 1);
	P.bOverride_ColorGammaShadows = true;
	P.ColorGammaShadows = FVector4(0.985, 1.0, 1.02, 1);
	P.bOverride_ColorGainHighlights = true;
	P.ColorGainHighlights = FVector4(1.03, 1.0, 0.965, 1);
	P.bOverride_AmbientOcclusionIntensity = true;
	P.AmbientOcclusionIntensity = 0.65f;
	P.bOverride_AmbientOcclusionRadius = true;
	P.AmbientOcclusionRadius = 140.f;
	// Mirror-smooth things only: on the far sea, screen reflections smear whole islands into the sky.
	P.bOverride_ScreenSpaceReflectionMaxRoughness = true;
	P.ScreenSpaceReflectionMaxRoughness = 0.14f;
}

ALLSky* ALLSky::Get(const UObject* Context)
{
	UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (W)
	{
		for (TActorIterator<ALLSky> It(W); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

float ALLSky::NightAmount(const UObject* Context)
{
	const ALLSky* S = Get(Context);
	return S ? S->Night : 0.f;
}

float ALLSky::LampAmount(const UObject* Context)
{
	const ALLSky* S = Get(Context);
	return S ? FMath::Max(S->Dusk, S->Grey * 0.35f) : 0.f;
}

void ALLSky::BeginPlay()
{
	Super::BeginPlay();
	Dials = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_City.MPC_City"));
	Dome->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	Dome->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Sky.M_Sky")));
	Apply();
}

#if WITH_EDITOR
void ALLSky::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	Apply();
}
#endif

void ALLSky::SetHour(float NewHour, float Seconds)
{
	if (Seconds <= 0.f)
	{
		Hour = FMath::Fmod(NewHour + 24.f, 24.f);
		ToHour = -1;
		Apply();
		return;
	}
	FromHour = Hour;
	ToHour = NewHour < Hour ? NewHour + 24.f : NewHour;
	HourTime = 0;
	HourSpan = Seconds;
}

void ALLSky::SetWeather(ELLWeather NewWeather, float Seconds)
{
	Weather = NewWeather;
	WetGoal = NewWeather == ELLWeather::Rain ? 1.f : 0.f;
	GreyGoal = NewWeather == ELLWeather::Rain ? 1.f : NewWeather == ELLWeather::Cloudy ? 0.55f : 0.f;
	WeatherSpeed = Seconds > 0 ? 1.f / Seconds : 1000.f;
	if (Seconds <= 0)
	{
		Wet = WetGoal;
		Grey = GreyGoal;
		Apply();
	}
}

void ALLSky::SetFocus(float Metres, float Strength)
{
	FPostProcessSettings& P = Post->Settings;
	const bool bOn = Strength > 0.01f;
	P.bOverride_DepthOfFieldFocalDistance = bOn;
	P.bOverride_DepthOfFieldFstop = bOn;
	P.bOverride_DepthOfFieldSensorWidth = bOn;
	P.DepthOfFieldFocalDistance = bOn ? Metres * 100.f : 0.f;
	P.DepthOfFieldFstop = FMath::Lerp(16.f, 1.8f, FMath::Clamp(Strength, 0.f, 1.f));
	P.DepthOfFieldSensorWidth = 24.9f;
}

void ALLSky::Apply()
{
	// Where the sun really stands over Singapore in late December. Solar noon is at about 1.05 pm.
	const float Lat = FMath::DegreesToRadians(1.352f), Dec = FMath::DegreesToRadians(-23.3f);
	const float HA = FMath::DegreesToRadians((Hour - 13.08f) * 15.f);
	const float SinEl = FMath::Sin(Lat) * FMath::Sin(Dec) + FMath::Cos(Lat) * FMath::Cos(Dec) * FMath::Cos(HA);
	const float El = FMath::Asin(FMath::Clamp(SinEl, -1.f, 1.f));
	const float Az = FMath::Atan2(-FMath::Sin(HA), FMath::Tan(Dec) * FMath::Cos(Lat) - FMath::Sin(Lat) * FMath::Cos(HA));
	const FVector ToSun(FMath::Cos(El) * FMath::Sin(Az), -FMath::Cos(El) * FMath::Cos(Az), FMath::Sin(El));
	Sun->SetWorldRotation((-ToSun).Rotation());

	const float Deg = FMath::RadiansToDegrees(El);
	const float Up = FMath::SmoothStep(-2.f, 9.f, Deg), High = FMath::SmoothStep(4.f, 34.f, Deg);
	Night = 1.f - FMath::SmoothStep(-7.f, 5.f, Deg);
	Dusk = 1.f - FMath::SmoothStep(1.f, 14.f, Deg);
	Sun->SetIntensity(FMath::Lerp(0.f, 7.6f, Up) * FMath::Lerp(1.f, 0.14f, Grey));
	Sun->SetVisibility(Up > 0.001f);
	Sun->SetTemperature(FMath::Lerp(4300.f, 5900.f, High));
	Sun->SetUseTemperature(true);
	// With the sun on the horizon, every building to the west reaches into view. Drawing those shadows cost more than
	// the rest of the picture together, for light that's hardly there.
	Sun->SetCastShadows(Deg > 2.5f);
	Sun->SetDynamicShadowDistanceMovableLight(FMath::Lerp(22000.f, 60000.f, FMath::SmoothStep(3.f, 16.f, Deg)));
	Moon->SetIntensity(0.34f * Night * FMath::Lerp(1.f, 0.4f, Grey));
	Moon->SetVisibility(Night > 0.02f);
	// The sky light also stands in for light bounced off sunlit walls and ground.
	SkyLight->SetIntensity(FMath::Lerp(1.65f, 2.1f, Night) * FMath::Lerp(1.f, 1.35f, Grey));
	SkyLight->SetLightColor(FLinearColor(FMath::Lerp(1.f, 0.82f, Night), FMath::Lerp(1.f, 0.9f, Night), 1.f));
	Fog->SetFogDensity(FMath::Lerp(0.0022f, 0.015f, Grey * Grey));
	// Tropical haze: pale blue by day, a soft mauve when the sun is low and gold only towards it, deep blue at night.
	const FLinearColor Noon(0.42f, 0.57f, 0.76f), Low(0.47f, 0.45f, 0.50f), Dark(0.012f, 0.018f, 0.036f), Dull(0.34f, 0.37f, 0.40f);
	const FLinearColor Haze = FMath::Lerp(FMath::Lerp(Low, Noon, High), Dull, Grey);
	Fog->SetFogInscatteringColor(FMath::Lerp(Haze * FMath::Max(Up, 0.10f), Dark, Night));
	Fog->SetDirectionalInscatteringColor(FLinearColor(0.95f, 0.52f, 0.24f) * (Up * (1.f - High) * (1.f - Grey) * 0.9f));
	Fog->SetDirectionalInscatteringExponent(7.f);
	Fog->SetDirectionalInscatteringStartDistance(20000.f);
	Air->SetMieScatteringScale(FMath::Lerp(0.0045f, 0.022f, Grey));
	Air->SetRayleighScatteringScale(0.0331f);
	Air->SetSkyLuminanceFactor(FLinearColor(1.25f, 1.32f, 1.45f));

	FPostProcessSettings& P = Post->Settings;
	// What the exposure should be for this time of day; the camera may drift a little either side to suit the view.
	const float Right = FMath::Lerp(FMath::Lerp(-0.10f, 0.75f, Grey), 2.45f, FMath::Pow(Night, 1.4f)) + 0.75f * (1.f - FMath::SmoothStep(0.f, 25.f, Deg)) * (1 - Night) + 0.6f * Dusk * Grey;
	const float Room = FMath::Lerp(0.95f, 0.35f, Night);
	P.AutoExposureMinBrightness = 0.526f - Right - Room;
	P.AutoExposureMaxBrightness = 0.526f - Right + Room * 0.7f;
	P.BloomIntensity = FMath::Lerp(0.40f, 0.85f, Night);
	P.ColorSaturation = FVector4(1.09, 1.09, 1.09, 1) * FMath::Lerp(1.0, 0.9, double(Grey));

	if (Dials && GetWorld())
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Dials, TEXT("Night"), Night);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Dials, TEXT("Wet"), Wet);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Dials, TEXT("Wind"), FMath::Lerp(0.55f, 1.3f, Grey));
		UKismetMaterialLibrary::SetScalarParameterValue(this, Dials, TEXT("Cover"), FMath::Lerp(0.16f, 1.0f, Grey));
	}
}

void ALLSky::Tick(float Delta)
{
	Super::Tick(Delta);
	bool bChange = false;
	if (ToHour >= 0)
	{
		HourTime += Delta;
		const float T = FMath::Clamp(HourTime / HourSpan, 0.f, 1.f);
		Hour = FMath::Fmod(FMath::Lerp(FromHour, ToHour, T * T * (3 - 2 * T)), 24.f);
		if (T >= 1.f)
		{
			ToHour = -1;
		}
		bChange = true;
	}
	else if (DayMinutes > 0)
	{
		Hour = FMath::Fmod(Hour + Delta * 24.f / (DayMinutes * 60.f), 24.f);
		bChange = true;
	}
	if (Wet != WetGoal || Grey != GreyGoal)
	{
		Wet = FMath::FInterpConstantTo(Wet, WetGoal, Delta, WeatherSpeed);
		Grey = FMath::FInterpConstantTo(Grey, GreyGoal, Delta, WeatherSpeed);
		bChange = true;
	}
	if (bChange)
	{
		Apply();
	}
}
