#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "LLHarness.generated.h"

class ACameraActor;

/**
 * A robot for testing without anyone at the keyboard.
 *
 *   -LLShots=<file.json>   take pictures from given places, then quit
 *   -LLRobot=<name>        play the game through its normal controls (see ALLDirector), then quit
 *
 * A shot: {"name": "punggol", "cam": [x, y, z], "look": [x, y, z], "hour": 16.5, "fov": 60, "weather": "rain", "wait": 4}
 * Positions are map metres; z is metres above the ground at that point. The picture waits until the city
 * "within" that many metres (5000 unless given) has arrived.
 */
UCLASS()
class LIFELONGLOOP_API ULLHarness : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float Delta) override;
	virtual bool IsTickable() const override { return bActive; }
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(ULLHarness, STATGROUP_Tickables); }
	virtual UWorld* GetTickableGameObjectWorld() const override { return GetGameInstance()->GetWorld(); }

	static bool IsShooting();
	/** Saves a picture of the screen, with or without the interface. */
	static void Snap(const FString& Name, bool bWithUI);
	static FString Folder();

private:
	struct FShot
	{
		FString Name, Weather;
		FVector Cam = FVector::ZeroVector, Look = FVector::ZeroVector;
		float Hour = -1, Fov = 60, Wait = 3, Focus = 0, Within = 5000;
	};
	void Begin(const FShot& S);

	TArray<FShot> Shots;
	bool bActive = false;
	int32 Index = -1, Stage = 0;
	float Clock = 0, Arriving = 0;
	double FrameSum = 0;
	int32 FrameCount = 0;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
};
