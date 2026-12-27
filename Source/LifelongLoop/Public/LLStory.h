#pragma once

#include "CoreMinimal.h"
#include "LLLoopSim.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LLStory.generated.h"

class FJsonObject;

struct FLLLine
{
	FString By, Face, Say;
};

struct FLLOption
{
	FString Say, Why, Rule;
	bool bGood = false;
	FLLEffect Fx;
};

struct FLLPick
{
	FString Ask;
	TArray<FLLOption> Options;
	int32 GoodAt() const { return Options.IndexOfByPredicate([](const FLLOption& O) { return O.bGood; }); }
};

/** One moment where teaching, learning or wellbeing could be better. */
struct FLLOpportunity
{
	FString Id, Stage, Kind, Title, Set, Goal, Unit, ProofText, ProofSource, ProofUrl, Safety, Win, Lose;
	TArray<FString> Who;
	TArray<FLLLine> Lines;
	FLLPick Notice;
	FLLPick Picks[3];  // sense, act, hand back
	FLLGroup Group;
};

struct FLLStageInfo
{
	FString Id, Name, Age, Title, Place;
	TArray<FLLLine> Ride, Arrive, Leave;
	FString RecallRule;
	FLLPick Recall;
	// Where it is on the map.
	FString FromStop, ToStop, Music, Ambience, Weather;
	FVector2D Anchor = FVector2D::ZeroVector, Facing = FVector2D(0, 1);
	float Hour = 9;
	TArray<FString> Crowd;
};

struct FLLFact
{
	FString Id, Title, Text, Source, Url, Published;
	TArray<FString> For;
};

struct FLLStep
{
	FString Text, Url;
};

struct FLLGuideStage
{
	FString Id, Name, Ages;
	TArray<FLLFact> Facts;
	TArray<FLLStep> Checklist;
	TArray<FString> Changes;
};

struct FLLHelp
{
	FString Name, Contact, Who, Url;
};

/** Everything written: the story, the choices and their evidence, and the guide for families. */
UCLASS()
class LIFELONGLOOP_API ULLStory : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	static ULLStory* Get(const UObject* Context);

	const FLLStageInfo* Stage(const FString& Id) const;
	int32 StageIndex(const FString& Id) const;
	TArray<const FLLOpportunity*> For(const FString& StageId) const;
	const FLLOpportunity* Opportunity(const FString& Id) const;
	const FLLGuideStage* Guide(const FString& Id) const;
	/** A hint from Kaki: strength 2 explains, 1 only asks. */
	FString Tip(const FString& Rule, int32 Strength, int32 Salt = 0) const;
	static FString NameOf(const FString& PersonId);
	/** Which wordless voice someone murmurs in, and how high. */
	static FString VoiceOf(const FString& PersonId, float& Pitch);

	TArray<FLLStageInfo> Stages;
	TArray<FLLOpportunity> Opportunities;
	TArray<FLLGuideStage> GuideStages;
	TArray<FLLHelp> Help;
	TArray<FLLLine> Finale;
	TMap<FString, FString> CheckLines;
	TArray<FString> DepotLines;
	FString GuideDate;

private:
	struct FTip { FString Rule, Strong, Light; };
	TArray<FTip> Tips;
	static void ReadLines(const TSharedPtr<FJsonObject>& O, const TCHAR* Field, TArray<FLLLine>& Out);
	static void ReadPick(const TSharedPtr<FJsonObject>& O, const TCHAR* Field, FLLPick& Out);
};
