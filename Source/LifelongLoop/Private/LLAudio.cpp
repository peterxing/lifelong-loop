#include "LLAudio.h"

#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "LLProfile.h"
#include "LLWorld.h"
#include "Sound/SoundBase.h"

ULLAudio* ULLAudio::Get(const UObject* Context)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<ULLAudio>() : nullptr;
}

void ULLAudio::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Collection.InitializeDependency<ULLProfile>();
	// The composer's suggested volume for each sound.
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("Data/audio.json"));
	if (V.IsValid() && V->TryGetArray(List))
	{
		for (const TSharedPtr<FJsonValue>& E : *List)
		{
			const TSharedPtr<FJsonObject>& O = E->AsObject();
			FString N;
			double Vol = 1;
			if (O->TryGetStringField(TEXT("name"), N) && O->TryGetNumberField(TEXT("volume"), Vol))
			{
				Levels.Add(N, float(Vol));
			}
		}
	}
	bReady = true;
}

void ULLAudio::Deinitialize()
{
	bReady = false;
	Tracks.Reset();
	Super::Deinitialize();
}

USoundBase* ULLAudio::Find(const FString& Name)
{
	if (TObjectPtr<USoundBase>* S = Cache.Find(Name))
	{
		return *S;
	}
	USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Cache.Add(Name, S);
	return S;
}

int32 ULLAudio::Start(const FString& Name, float Fade, float Volume, bool bMusic)
{
	USoundBase* S = Find(Name);
	UWorld* W = GetGameInstance()->GetWorld();
	if (!S || !W)
	{
		return INDEX_NONE;
	}
	UAudioComponent* C = UGameplayStatics::CreateSound2D(W, S, 0.001f, 1.f, 0.f, nullptr, true, false);
	if (!C)
	{
		return INDEX_NONE;
	}
	C->bIsUISound = true;
	C->Play();
	Keep.Add(C);
	FTrack T;
	T.C = C;
	T.Base = Volume * Levels.FindRef(Name, 1.f);
	T.Goal = 1;
	T.Speed = Fade > 0 ? 1.f / Fade : 100.f;
	T.bMusic = bMusic;
	return Tracks.Add(T);
}

void ULLAudio::Music(const FString& Name, float Fade, float Volume)
{
	if (Name == MusicName)
	{
		return;
	}
	MusicName = Name;
	for (FTrack& T : Tracks)
	{
		if (T.bMusic && !T.bStop)
		{
			T.Goal = 0;
			T.bStop = true;
			T.Speed = Fade > 0 ? 1.f / Fade : 100.f;
		}
	}
	for (int32& L : LayerAt)
	{
		L = INDEX_NONE;
	}
	if (!Name.IsEmpty())
	{
		Start(Name, Fade, Volume, true);
	}
}

void ULLAudio::Ambience(const FString& Name, float Fade, float Volume)
{
	if (Name == AmbienceName)
	{
		return;
	}
	AmbienceName = Name;
	for (FTrack& T : Tracks)
	{
		if (!T.bMusic && !T.bStop)
		{
			T.Goal = 0;
			T.bStop = true;
			T.Speed = Fade > 0 ? 1.f / Fade : 100.f;
		}
	}
	if (!Name.IsEmpty())
	{
		Start(Name, Fade, Volume, false);
	}
}

void ULLAudio::Layers(bool bOn, float Level)
{
	if (bOn && LayerAt[0] == INDEX_NONE)
	{
		Music(FString(), 0.8f);
		MusicName = TEXT("layers");
		for (int32 I = 0; I < 4; ++I)
		{
			LayerAt[I] = Start(FString::Printf(TEXT("mus_loop_sim_%d"), I + 1), 0.4f, 1.f, true);
			if (LayerAt[I] != INDEX_NONE)
			{
				Tracks[LayerAt[I]].Goal = 0;
			}
		}
	}
	for (int32 I = 0; I < 4; ++I)
	{
		if (Tracks.IsValidIndex(LayerAt[I]) && !Tracks[LayerAt[I]].bStop)
		{
			Tracks[LayerAt[I]].Goal = FMath::Clamp(Level - I, 0.f, 1.f);
			Tracks[LayerAt[I]].Speed = 0.7f;
		}
	}
	if (!bOn)
	{
		Music(FString(), 1.2f);
	}
}

void ULLAudio::Play(const FString& Name, float Volume, float Pitch)
{
	const ULLProfile* P = GetGameInstance()->GetSubsystem<ULLProfile>();
	if (USoundBase* S = Find(Name))
	{
		UGameplayStatics::PlaySound2D(GetGameInstance()->GetWorld(), S, Volume * Levels.FindRef(Name, 1.f) * (P ? P->Data->Effects : 1.f), Pitch, 0.f, nullptr, nullptr, true);
	}
}

void ULLAudio::PlayAt(const FString& Name, const FVector& Where, float Volume, float Pitch)
{
	const ULLProfile* P = GetGameInstance()->GetSubsystem<ULLProfile>();
	UWorld* W = GetGameInstance()->GetWorld();
	const APlayerController* PC = W ? W->GetFirstPlayerController() : nullptr;
	if (USoundBase* S = Find(Name))
	{
		FVector Eye = Where;
		FRotator R;
		if (PC)
		{
			PC->GetPlayerViewPoint(Eye, R);
		}
		const float Near = 1.f - FMath::SmoothStep(400.f, 6000.f, float(FVector::Dist(Eye, Where)));
		if (Near > 0.01f)
		{
			UGameplayStatics::PlaySound2D(W, S, Near * Volume * Levels.FindRef(Name, 1.f) * (P ? P->Data->Effects : 1.f), Pitch);
		}
	}
}

void ULLAudio::Blip(const FString& Voice, float Pitch)
{
	Play(FString::Printf(TEXT("blip_%s_%02d"), *Voice, FMath::RandRange(0, 11)), 0.5f, Pitch * FMath::FRandRange(0.94f, 1.06f));
}

UAudioComponent* ULLAudio::Loop(const FString& Name, USceneComponent* On)
{
	USoundBase* S = Find(Name);
	return S ? UGameplayStatics::SpawnSoundAttached(S, On, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, false, 0.001f, 1.f, 0.f, nullptr, nullptr, false) : nullptr;
}

void ULLAudio::Duck(float To, float Seconds)
{
	DuckGoal = To;
	DuckSpeed = 1.f / FMath::Max(Seconds, 0.05f);
}

void ULLAudio::Refresh()
{
	for (FTrack& T : Tracks)
	{
		T.Volume -= 0.0001f;
	}
}

void ULLAudio::Tick(float Delta)
{
	const ULLProfile* P = GetGameInstance()->GetSubsystem<ULLProfile>();
	const float Music = P ? P->Data->Music : 1.f, Fx = P ? P->Data->Effects : 1.f;
	DuckNow = FMath::FInterpConstantTo(DuckNow, DuckGoal, Delta, DuckSpeed);
	for (int32 I = Tracks.Num() - 1; I >= 0; --I)
	{
		FTrack& T = Tracks[I];
		T.Volume = FMath::FInterpConstantTo(T.Volume, T.Goal, Delta, T.Speed);
		if (UAudioComponent* C = T.C.Get())
		{
			C->SetVolumeMultiplier(FMath::Max(0.0001f, T.Volume * T.Base * (T.bMusic ? Music * DuckNow : Fx)));
			if (T.bStop && T.Volume <= 0.001f)
			{
				C->Stop();
				C->DestroyComponent();
				Keep.Remove(C);
				T.C = nullptr;
			}
		}
	}
	// Only drop finished tracks from the end, so the layer indexes stay true.
	while (Tracks.Num() && !Tracks.Last().C.IsValid())
	{
		Tracks.Pop();
	}
}
