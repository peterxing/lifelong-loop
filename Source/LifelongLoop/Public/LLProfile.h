#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LLProfile.generated.h"

/** What Kaki believes about one idea the player is learning. */
USTRUCT()
struct FLLBelief
{
	GENERATED_BODY()
	UPROPERTY() float Knows = 0.32f;
	UPROPERTY() int32 Tries = 0;
	UPROPERTY() int32 Right = 0;
	/** How many stops ago this idea last came up. */
	UPROPERTY() int32 Since = 0;
	/** Stops until it's worth asking again; grows each time it's remembered. */
	UPROPERTY() float Gap = 1.f;
	UPROPERTY() FString LastSeen;
};

USTRUCT()
struct FLLStageRecord
{
	GENERATED_BODY()
	UPROPERTY() bool bVisited = false;
	UPROPERTY() bool bFinished = false;
	UPROPERTY() int32 RideStars = 0;
	UPROPERTY() TMap<FString, int32> Stars;  // opportunity id -> 0..3
};

UCLASS()
class ULLSave : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY() int32 Version = 1;
	UPROPERTY() TMap<FString, FLLStageRecord> Stages;
	UPROPERTY() TMap<FString, FLLBelief> Beliefs;
	UPROPERTY() TSet<FString> Ticked;  // onboarding checklist lines
	UPROPERTY() FString Role;
	UPROPERTY() bool bCaptainB = false;
	UPROPERTY() bool bAdapt = true;
	UPROPERTY() bool bSeenHelp = false;
	UPROPERTY() bool bFinale = false;
	UPROPERTY() float Learning = 0;  // running totals across every loop, for the last page
	UPROPERTY() float Hours = 0;
	UPROPERTY() float Wellbeing = 0;
	UPROPERTY() int32 PeopleHelped = 0;

	UPROPERTY() float Music = 0.7f;
	UPROPERTY() float Effects = 0.9f;
	UPROPERTY() float TextSize = 1.f;
	UPROPERTY() bool bCalmMotion = false;
	UPROPERTY() bool bSteerHelp = true;
	UPROPERTY() int32 Quality = -1;  // -1 = choose for this computer
};

/**
 * The player's saved progress, and Kaki's model of the player.
 *
 * It's the same loop the game teaches: every answer updates what Kaki believes, and that decides how
 * strongly it hints, which idea it asks about next and when. The player can see it, correct it or
 * switch it off. Nothing leaves this computer.
 */
UCLASS()
class LIFELONGLOOP_API ULLProfile : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	static ULLProfile* Get(const UObject* Context);
	void Save();
	void Forget();

	/** Sense + understand: one answer about one idea. Guess is the chance of getting it right by luck. */
	void Answer(const FString& Rule, bool bRight, float Guess = 0.34f, const FString& Where = FString());
	void NextStop();
	/** Act: 2 = explain the idea first, 1 = ask a pointing question, 0 = stay quiet. */
	int32 HintLevel(const FString& Rule) const;
	/** The idea most worth bringing back now. */
	FString DueRule(const TArray<FString>& Choices) const;
	/** Adjust: the player says Kaki has it wrong. */
	void Correct(const FString& Rule, bool bIKnowIt);
	float Knows(const FString& Rule) const;

	int32 StarsFor(const FString& Stage) const;
	int32 TotalStars() const;
	FLLStageRecord& Stage(const FString& Id) { return Data->Stages.FindOrAdd(Id); }

	static const TArray<TPair<FString, FString>>& Rules();
	static FString RuleName(const FString& Rule);

	UPROPERTY() TObjectPtr<ULLSave> Data;

private:
	static const TCHAR* Slot() { return TEXT("LifelongLoop"); }
};
