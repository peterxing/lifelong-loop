#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LLBus.generated.h"

class ALLPerson;
class UAudioComponent;
class UPointLightComponent;
class USpotLightComponent;
class UTextRenderComponent;
struct FLLStopInfo;

/** The Lifelong Loop: a double-decker driven through the player's normal controls. */
UCLASS()
class LIFELONGLOOP_API ALLBus : public AActor
{
	GENERATED_BODY()

public:
	ALLBus();
	virtual void BeginPlay() override;
	virtual void Tick(float Delta) override;

	void Place(const FVector2D& P, const FVector2D& Dir);
	/** Controls, -1..1 and 0..1, set every frame by whoever is driving. */
	void Drive(float InThrottle, float InBrake, float InSteer) { Throttle = InThrottle; Brake = InBrake; Steer = InSteer; }
	void SetRoute(const TArray<FVector2D>& Points, const FLLStopInfo* Target);
	void ToggleDoors();
	void Horn();
	void Bell();
	void SetDisplay(const FString& Front);
	void SeatCaptain(const FString& Id);

	FVector2D MapPos() const { return Pos; }
	FVector2D MapDir() const { return LL_Dir(); }
	float SpeedKmh() const { return Speed * 3.6f; }
	bool DoorsOpen() const { return DoorGoal > 0.5f; }
	bool DoorsShut() const { return Door < 0.02f; }
	/** Metres still to go to the target stop, along the route. */
	float ToStop() const { return Remaining; }
	/** Where the front door is against the stop: x = metres past it, y = metres from the kerb line. */
	FVector2D StopOffset() const;
	bool InTheBox() const;
	int32 Indicator() const { return Blinker; }
	float RouteTurnAhead(float Look) const;
	const TArray<FVector2D>& GetRoute() const { return Route; }
	int32 RouteIndex() const { return Near; }
	/** Metres off the line of the route. */
	float OffRoute() const { return Off; }

	bool bSteerHelp = true;
	bool bLocked = false;
	int32 Bumps = 0, Jerks = 0, RedLights = 0;
	float TopSpeed = 17.f;

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<USceneComponent> Frame;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Shell;
	UPROPERTY() TObjectPtr<ALLPerson> Captain;

private:
	FVector2D LL_Dir() const { return FVector2D(FMath::Cos(Heading), FMath::Sin(Heading)); }
	void Step(float H);
	void Follow();
	void BuildParts();

	UPROPERTY() TMap<FString, TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> Beams;
	UPROPERTY() TObjectPtr<UPointLightComponent> Cabin;
	UPROPERTY() TArray<TObjectPtr<UTextRenderComponent>> Signs;
	UPROPERTY() TObjectPtr<UAudioComponent> EngineIdle;
	UPROPERTY() TObjectPtr<UAudioComponent> EngineRun;
	UPROPERTY() TObjectPtr<UAudioComponent> Ticking;

	TMap<FString, FVector> PartAt;
	TArray<FVector2D> Route;
	FVector2D Pos = FVector2D::ZeroVector, StopPos = FVector2D::ZeroVector, StopDir = FVector2D(1, 0);
	float StopHalf = 3;
	double Heading = 0;
	float Speed = 0, Throttle = 0, Brake = 0, Steer = 0, Wheel = 0, Spin = 0, Door = 0, DoorGoal = 0, Height = 0;
	float Pitch = 0, Roll = 0, Accel = 0, Lean = 0, Remaining = 0, Off = 0, LastRed = 1e6f, HitClock = 0, BlinkClock = 0;
	int32 Near = 0, Blinker = 0;
	bool bHasStop = false, bPlaced = false;
	float FrontAxle = 3.2f, RearAxle = -2.7f, DoorX = 4.6f;
};
