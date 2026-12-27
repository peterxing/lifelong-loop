#include "LLHarness.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "LLCity.h"
#include "LLSky.h"
#include "LLWorld.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLHarness, Log, All);

bool ULLHarness::IsShooting()
{
	FString S;
	return FParse::Value(FCommandLine::Get(), TEXT("LLShots="), S);
}

FString ULLHarness::Folder()
{
	FString Out;
	if (!FParse::Value(FCommandLine::Get(), TEXT("LLOut="), Out))
	{
		Out = FPaths::ProjectSavedDir() / TEXT("Shots");
	}
	return Out;
}

void ULLHarness::Snap(const FString& Name, bool bWithUI)
{
	const FString File = Folder() / Name + TEXT(".png");
	IFileManager::Get().MakeDirectory(*Folder(), true);
	IFileManager::Get().Delete(*File);
	FScreenshotRequest::RequestScreenshot(File, bWithUI, false);
}

void ULLHarness::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString File, Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("LLShots="), File) || !FFileHelper::LoadFileToString(Text, *File))
	{
		return;
	}
	TArray<TSharedPtr<FJsonValue>> List;
	FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), List);
	for (const TSharedPtr<FJsonValue>& V : List)
	{
		const TSharedPtr<FJsonObject>& O = V->AsObject();
		FShot& S = Shots.AddDefaulted_GetRef();
		S.Name = O->GetStringField(TEXT("name"));
		const TArray<TSharedPtr<FJsonValue>>& C = O->GetArrayField(TEXT("cam"));
		const TArray<TSharedPtr<FJsonValue>>& L = O->GetArrayField(TEXT("look"));
		S.Cam = FVector(C[0]->AsNumber(), C[1]->AsNumber(), C[2]->AsNumber());
		S.Look = FVector(L[0]->AsNumber(), L[1]->AsNumber(), L[2]->AsNumber());
		O->TryGetNumberField(TEXT("hour"), S.Hour);
		O->TryGetNumberField(TEXT("fov"), S.Fov);
		O->TryGetNumberField(TEXT("wait"), S.Wait);
		O->TryGetNumberField(TEXT("focus"), S.Focus);
		O->TryGetNumberField(TEXT("within"), S.Within);
		O->TryGetStringField(TEXT("weather"), S.Weather);
	}
	bActive = Shots.Num() > 0;
	UE_LOG(LogLLHarness, Display, TEXT("LL harness: %d shots"), Shots.Num());
}

void ULLHarness::Begin(const FShot& S)
{
	UWorld* W = GetGameInstance()->GetWorld();
	ULLWorld* M = GetGameInstance()->GetSubsystem<ULLWorld>();
	auto Place = [&](const FVector& V) { return LL::ToUE(V.X, V.Y, V.Z + (M ? M->Ground(V.X, V.Y) : 0.f)); };
	const FVector Eye = Place(S.Cam), At = Place(S.Look);
	if (!Camera)
	{
		Camera = W->SpawnActor<ACameraActor>();
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	Camera->SetActorLocationAndRotation(Eye, (At - Eye).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(S.Fov);
	if (APlayerController* PC = W->GetFirstPlayerController())
	{
		PC->SetViewTarget(Camera);
	}
	if (ALLSky* Sky = ALLSky::Get(W))
	{
		if (S.Hour >= 0)
		{
			Sky->SetHour(S.Hour);
		}
		Sky->SetWeather(S.Weather == TEXT("rain") ? ELLWeather::Rain : S.Weather == TEXT("cloudy") ? ELLWeather::Cloudy : ELLWeather::Clear, 0);
		Sky->SetFocus(S.Focus > 0 ? S.Focus : FVector::Dist(Eye, At) / 100.f, S.Focus > 0 ? 0.8f : 0.f);
	}
}

void ULLHarness::Tick(float Delta)
{
	UWorld* W = GetGameInstance()->GetWorld();
	if (!W || !W->HasBegunPlay() || !W->GetFirstPlayerController())
	{
		return;
	}
	Clock += Delta;
	if (Stage == 0)
	{
		if (Clock < (Index < 0 ? 2.f : 0.f))
		{
			return;
		}
		if (++Index >= Shots.Num())
		{
			UE_LOG(LogLLHarness, Display, TEXT("LL harness: finished"));
			bActive = false;
			FPlatformMisc::RequestExit(false);
			return;
		}
		Begin(Shots[Index]);
		Stage = 1;
		Clock = 0;
		Arriving = 0;
		FrameSum = 0;
		FrameCount = 0;
	}
	else if (Stage == 1)
	{
		// The shutter waits for everything in view, up to four minutes.
		const ALLCity* City = ALLCity::Get(W);
		if (City && Clock > 0.2f && (Arriving += Delta) < 240 && City->Ready(LL::ToMap(Camera->GetActorLocation()), Shots[Index].Within) < 1)
		{
			Clock = 0.2f;
			return;
		}
		if (Clock > Shots[Index].Wait * 0.5f)
		{
			FrameSum += Delta;
			++FrameCount;
		}
		if (Clock >= Shots[Index].Wait)
		{
			UE_LOG(LogLLHarness, Display, TEXT("LL shot %s: %.1f ms a frame"), *Shots[Index].Name, 1000.0 * FrameSum / FMath::Max(1, FrameCount));
			Snap(Shots[Index].Name, false);
			if (FParse::Param(FCommandLine::Get(), TEXT("LLGpu")))
			{
				GEngine->Exec(W, TEXT("ProfileGPU"));
			}
			Stage = 2;
			Clock = 0;
		}
	}
	else if (Clock > 0.6f)
	{
		Stage = 0;
		Clock = 0;
	}
}
