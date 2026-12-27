#include "LLProfile.h"

#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"

const TArray<TPair<FString, FString>>& ULLProfile::Rules()
{
	static const TArray<TPair<FString, FString>> R = {
		{TEXT("privacy"), TEXT("Look at no more than you need")}, {TEXT("human"), TEXT("A person decides")}, {TEXT("feedback"), TEXT("Hints, not answers")}, {TEXT("challenge"), TEXT("Just hard enough")},
		{TEXT("spacing"), TEXT("Come back to it later")}, {TEXT("belonging"), TEXT("People first")}, {TEXT("age"), TEXT("Right for this age")}, {TEXT("fairness"), TEXT("Reach everyone")}, {TEXT("honesty"), TEXT("Say what you're not sure of")}};
	return R;
}

FString ULLProfile::RuleName(const FString& Rule)
{
	for (const auto& R : Rules())
	{
		if (R.Key == Rule)
		{
			return R.Value;
		}
	}
	return Rule;
}

ULLProfile* ULLProfile::Get(const UObject* Context)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<ULLProfile>() : nullptr;
}

void ULLProfile::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	// Test runs start clean and never touch a real save.
	if (!FParse::Param(FCommandLine::Get(), TEXT("LLNoSave")))
	{
		Data = Cast<ULLSave>(UGameplayStatics::LoadGameFromSlot(Slot(), 0));
	}
	if (!Data)
	{
		Data = NewObject<ULLSave>(this);
	}
	for (const auto& R : Rules())
	{
		Data->Beliefs.FindOrAdd(R.Key);
	}
}

void ULLProfile::Save()
{
	if (!FParse::Param(FCommandLine::Get(), TEXT("LLNoSave")))
	{
		UGameplayStatics::SaveGameToSlot(Data, Slot(), 0);
	}
}

void ULLProfile::Forget()
{
	for (auto& B : Data->Beliefs)
	{
		B.Value = FLLBelief();
	}
	Save();
}

void ULLProfile::Answer(const FString& Rule, bool bRight, float Guess, const FString& Where)
{
	FLLBelief* B = Data->Beliefs.Find(Rule);
	if (!B)
	{
		return;
	}
	constexpr float Slip = 0.12f, Learn = 0.20f;
	const float P = B->Knows;
	const float Post = bRight ? P * (1 - Slip) / (P * (1 - Slip) + (1 - P) * Guess) : P * Slip / (P * Slip + (1 - P) * (1 - Guess));
	B->Knows = FMath::Clamp(Post + (1 - Post) * Learn, 0.03f, 0.98f);
	B->Tries++;
	B->Right += bRight;
	// Remembering after a gap earns a longer gap; forgetting brings it back sooner.
	B->Gap = bRight ? FMath::Min(B->Gap * (B->Since >= 1 ? 1.8f : 1.15f), 6.f) : 1.f;
	B->Since = 0;
	B->LastSeen = Where;
}

void ULLProfile::NextStop()
{
	for (auto& B : Data->Beliefs)
	{
		B.Value.Since++;
		if (B.Value.Since > B.Value.Gap)
		{
			B.Value.Knows = FMath::Max(0.08f, B.Value.Knows * 0.94f);
		}
	}
}

int32 ULLProfile::HintLevel(const FString& Rule) const
{
	if (!Data->bAdapt)
	{
		return 1;
	}
	const float P = Knows(Rule);
	return P < 0.42f ? 2 : P < 0.74f ? 1 : 0;
}

float ULLProfile::Knows(const FString& Rule) const
{
	const FLLBelief* B = Data->Beliefs.Find(Rule);
	return B ? B->Knows : 0.f;
}

FString ULLProfile::DueRule(const TArray<FString>& Choices) const
{
	FString Best;
	float Score = -1;
	for (const FString& C : Choices)
	{
		const FLLBelief* B = Data->Beliefs.Find(C);
		if (!B || !B->Tries)
		{
			continue;
		}
		const float S = B->Since / FMath::Max(B->Gap, 0.5f) + (1.f - B->Knows) * 0.9f;
		if (S > Score)
		{
			Score = S;
			Best = C;
		}
	}
	return Best;
}

void ULLProfile::Correct(const FString& Rule, bool bIKnowIt)
{
	if (FLLBelief* B = Data->Beliefs.Find(Rule))
	{
		B->Knows = bIKnowIt ? FMath::Max(B->Knows, 0.80f) : FMath::Min(B->Knows, 0.30f);
		Save();
	}
}

int32 ULLProfile::StarsFor(const FString& Id) const
{
	int32 N = 0;
	if (const FLLStageRecord* R = Data->Stages.Find(Id))
	{
		for (const auto& S : R->Stars)
		{
			N += S.Value;
		}
	}
	return N;
}

int32 ULLProfile::TotalStars() const
{
	int32 N = 0;
	for (const auto& S : Data->Stages)
	{
		N += StarsFor(S.Key) + S.Value.RideStars;
	}
	return N;
}
