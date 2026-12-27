#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "LLAudio.generated.h"

class UAudioComponent;
class USoundBase;

/** Music that fades between pieces, a bed of ambience, effects by name, and wordless voices. */
UCLASS()
class LIFELONGLOOP_API ULLAudio : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	static ULLAudio* Get(const UObject* Context);
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Delta) override;
	virtual bool IsTickable() const override { return bReady; }
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(ULLAudio, STATGROUP_Tickables); }
	virtual UWorld* GetTickableGameObjectWorld() const override { return GetGameInstance()->GetWorld(); }

	void Music(const FString& Name, float Fade = 1.6f, float Volume = 1.f);
	void Ambience(const FString& Name, float Fade = 2.f, float Volume = 1.f);
	/** Four layers that play together; Level 0..4 says how many can be heard. */
	void Layers(bool bOn, float Level = 0);
	void Play(const FString& Name, float Volume = 1.f, float Pitch = 1.f);
	void PlayAt(const FString& Name, const FVector& Where, float Volume = 1.f, float Pitch = 1.f);
	/** One murmured syllable in a voice: child, teen, woman, man, elder or kaki. */
	void Blip(const FString& Voice, float Pitch = 1.f);
	UAudioComponent* Loop(const FString& Name, USceneComponent* On);
	USoundBase* Find(const FString& Name);
	void Duck(float To, float Seconds);
	void Refresh();

private:
	struct FTrack
	{
		TWeakObjectPtr<UAudioComponent> C;
		float Volume = 0, Goal = 0, Speed = 1, Base = 1;
		bool bStop = false, bMusic = true;
	};
	int32 Start(const FString& Name, float Fade, float Volume, bool bMusic);

	UPROPERTY() TMap<FString, TObjectPtr<USoundBase>> Cache;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Keep;
	TMap<FString, float> Levels;
	TArray<FTrack> Tracks;
	FString MusicName, AmbienceName;
	int32 LayerAt[4] = {INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE};
	float DuckNow = 1, DuckGoal = 1, DuckSpeed = 1;
	bool bReady = false;
};
