#include "LLDirector.h"

#include "Camera/CameraActor.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/App.h"
#include "LLAudio.h"
#include "LLBus.h"
#include "LLCity.h"
#include "LLHarness.h"
#include "LLPerson.h"
#include "LLProfile.h"
#include "LLSky.h"
#include "LLTraffic.h"
#include "LLUI.h"
#include "Misc/CommandLine.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLDirector, Log, All);

namespace
{
	/** How high the plaza's floor stands above the ground under it, in metres. Kerbs and footpaths are 0.12. */
	constexpr float PlazaUp = 0.20f;

	struct FTitleShot { FVector A, B, LookA, LookB; float Hour, Seconds, Fov; };
	// Map metres; heights above the ground at that point.
	const FTitleShot TitleShots[] = {
		{{2250, -8560, 95}, {2360, -8700, 62}, {3040, -9170, 92}, {3040, -9150, 96}, 17.2f, 17, 50},
		{{7650, 3350, 190}, {8250, 3900, 120}, {8900, 4700, 10}, {9000, 4750, 10}, 8.7f, 16, 55},
		{{17130, -1100, 135}, {17230, -960, 95}, {17407, -712, 28}, {17407, -712, 25}, 15.4f, 15, 58},
		{{850, -4150, 170}, {1250, -3750, 120}, {1650, -3350, 20}, {1700, -3300, 20}, 17.1f, 16, 55},
		{{3950, -9950, 150}, {3780, -9600, 95}, {3407, -9370, 30}, {3380, -9330, 30}, 19.35f, 16, 52},
		{{-5450, -7900, 170}, {-5250, -7760, 120}, {-5000, -7400, 60}, {-4950, -7350, 60}, 17.9f, 15, 52}};

	int32 AgeAt(const FString& Stage)
	{
		static const TMap<FString, int32> A = {{TEXT("preschool"), 5}, {TEXT("primary"), 10}, {TEXT("secondary"), 15}, {TEXT("jc"), 18}, {TEXT("polytechnic"), 18}, {TEXT("ite"), 18}, {TEXT("university"), 21}, {TEXT("research"), 30}, {TEXT("alumni"), 30}, {TEXT("adult"), 42}, {TEXT("finale"), 42}};
		return A.FindRef(Stage);
	}

	FString WithAge(const FString& Id, const FString& Stage)
	{
		for (const TCHAR* F : {TEXT("nur_aisyah"), TEXT("wei_jie"), TEXT("priya"), TEXT("daniel")})
		{
			if (Id == F)
			{
				return FString::Printf(TEXT("%s_%d"), F, AgeAt(Stage));
			}
		}
		return Id == TEXT("xin_yi") ? FString(TEXT("xin_yi_5")) : Id;
	}

	void CVar(const TCHAR* Name, float V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			// Anything lower is overruled by the project's own settings.
			C->Set(V, ECVF_SetByCode);
		}
		else
		{
			UE_LOG(LogLLDirector, Warning, TEXT("LL there is no setting called %s"), Name);
		}
	}

	float EaseInOut(float T) { return T * T * (3 - 2 * T); }

	/** Where the furniture and people go in one opportunity's room. */
	TSharedPtr<FJsonObject> RoomPlan(const FString& Id)
	{
		static TSharedPtr<FJsonValue> Book = LL::ReadJson(TEXT("Data/rooms.json"));
		const TSharedPtr<FJsonObject>*Root = nullptr, *Me = nullptr;
		return Book.IsValid() && Book->TryGetObject(Root) && (*Root)->TryGetObjectField(Id, Me) ? *Me : TSharedPtr<FJsonObject>();
	}
}

// ------------------------------------------------------------------ set-up

ALLDirector::ALLDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
}

ALLDirector* ALLDirector::Get(const UObject* Context)
{
	UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (W)
	{
		for (TActorIterator<ALLDirector> It(W); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

FString ALLDirector::CaptainId() const
{
	const ULLProfile* P = ULLProfile::Get(this);
	return P && P->Data->bCaptainB ? TEXT("captain_b") : TEXT("captain_a");
}

void ALLDirector::BeginPlay()
{
	Super::BeginPlay();
	GAreScreenMessagesEnabled = false;
	const ULLProfile* P = ULLProfile::Get(this);
	ApplyQuality(P ? P->Data->Quality : -1);
	WarmLandmarks();
	Bus = GetWorld()->SpawnActor<ALLBus>();
	Bus->SetActorHiddenInGame(true);
	Bus->bLocked = true;
	Traffic = GetWorld()->SpawnActor<ALLTraffic>();
	You = GetWorld()->SpawnActor<ALLPerson>();
	You->Setup(CaptainId());
	You->SetActorHiddenInGame(true);
	Kaki = GetWorld()->SpawnActor<ALLPerson>();
	Kaki->RestClip = TEXT("hover");
	Kaki->Setup(TEXT("kaki"));
	Kaki->SetActorHiddenInGame(true);
	FParse::Value(FCommandLine::Get(), TEXT("LLRobot="), RobotPlan, false);
	if (FParse::Param(FCommandLine::Get(), TEXT("LLSimTest")))
	{
		TestSimulation();
	}
	if (!ULLHarness::IsShooting())
	{
		LLUI::Attach(this);
		Go(ELLMode::Title);
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_title"), 2.5f);
		}
	}
	else
	{
		FadeNow = 0;
	}
}

void ALLDirector::WarmLandmarks()
{
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("Data/landmarks.json")), PV = LL::ReadJson(TEXT("Data/parts.json"));
	const TSharedPtr<FJsonObject>* Book = nullptr;
	if (PV.IsValid())
	{
		PV->TryGetObject(Book);
	}
	const ULLWorld* W = ULLWorld::Get(this);
	if (!V.IsValid() || !V->TryGetArray(List) || !W)
	{
		return;
	}
	for (const TSharedPtr<FJsonValue>& E : *List)
	{
		const TSharedPtr<FJsonObject>& O = E->AsObject();
		const FString File = O->GetStringField(TEXT("file"));
		const FString Base = FPaths::GetBaseFilename(File).Replace(TEXT("SM_"), TEXT(""));
		const TArray<TSharedPtr<FJsonValue>>* Axis = nullptr;
		if (O->TryGetArrayField(TEXT("wheel_axis"), Axis) && Axis->Num() == 3)
		{
			WheelAxis = FVector((*Axis)[0]->AsNumber(), -(*Axis)[1]->AsNumber(), (*Axis)[2]->AsNumber()).GetSafeNormal();
		}
		UStaticMesh* M = ALLCity::Kit(TEXT("landmarks"), Base, true);
		const TArray<TSharedPtr<FJsonValue>>& A = O->GetArrayField(TEXT("origin"));
		if (!M)
		{
			continue;
		}
		const double X = A[0]->AsNumber(), Y = A[1]->AsNumber();
		const FVector At = LL::ToUE(X, Y, W->Ground(X, Y));
		auto Add = [&](UStaticMesh* Mesh, const FVector& Where)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
			C->SetupAttachment(Root);
			C->SetStaticMesh(Mesh);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetWorldLocation(Where);
			C->RegisterComponent();
			Marks.Add(C);
			return C;
		};
		Add(M, At);
		const TSharedPtr<FJsonObject>*Me = nullptr, *Parts = nullptr;
		if (Book && (*Book)->TryGetObjectField(TEXT("SM_") + Base, Me) && (*Me)->TryGetObjectField(TEXT("parts"), Parts))
		{
			for (const auto& Q : (*Parts)->Values)
			{
				const TArray<TSharedPtr<FJsonValue>>& T = Q.Value->AsArray();
				if (UStaticMesh* PM = ALLCity::Kit(TEXT("landmarks"), Base + TEXT("__") + FString(Q.Key), true))
				{
					UStaticMeshComponent* C = Add(PM, At + FVector(T[0]->AsNumber() * 100, -T[1]->AsNumber() * 100, T[2]->AsNumber() * 100));
					if (FString(Q.Key) == TEXT("wheel"))
					{
						Wheel = C;
					}
				}
			}
		}
	}
	UE_LOG(LogLLDirector, Display, TEXT("LL landmarks: %d pieces"), Marks.Num());
}

void ALLDirector::ApplyQuality(int32 Level)
{
	const bool bAuto = Level < 0;
	if (bAuto)
	{
		// Integrated graphics start low, everything else starts high; players can change it.
		const FString G = FPlatformMisc::GetPrimaryGPUBrand();
		const bool bSmall = (G.Contains(TEXT("Intel")) && !G.Contains(TEXT("Arc(TM) A")) && !G.Contains(TEXT("Arc(TM) B"))) || G.Contains(TEXT("Radeon(TM) Graphics")) || G.Contains(TEXT("Microsoft Basic"));
		Level = bSmall ? 1 : 2;
	}
	FString Forced;
	if (FParse::Value(FCommandLine::Get(), TEXT("LLQuality="), Forced))
	{
		Level = FCString::Atoi(*Forced);
	}
	Level = FMath::Clamp(Level, 0, 3);
	CVar(TEXT("r.DynamicGlobalIlluminationMethod"), Level >= 3 ? 2 : 0);
	CVar(TEXT("r.ReflectionMethod"), Level >= 1 ? 2 : 0);
	CVar(TEXT("r.ScreenPercentage"), Level == 0 ? 50 : Level == 1 ? 64 : Level == 2 ? 77 : 100);
	// The temporal upscaler gives the sharpest picture, but it alone can take half a frame on a laptop's graphics.
	CVar(TEXT("r.AntiAliasingMethod"), Level >= 2 ? 4 : 2);
	CVar(TEXT("r.TemporalAA.Upsampling"), 1);
	CVar(TEXT("r.TemporalAA.Quality"), Level == 0 ? 1 : 2);
	CVar(TEXT("r.TSR.History.ScreenPercentage"), Level >= 3 ? 200 : 100);
	CVar(TEXT("r.TSR.ShadingRejection.Flickering"), Level >= 3 ? 1 : 0);
	CVar(TEXT("r.Tonemapper.Sharpen"), Level >= 2 ? 0.f : 0.55f);
	CVar(TEXT("r.Shadow.Virtual.Enable"), Level >= 2 ? 1 : 0);
	CVar(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"), Level >= 3 ? -0.5f : 0.5f);
	CVar(TEXT("r.Shadow.CSM.MaxCascades"), Level == 0 ? 2 : 3);
	CVar(TEXT("r.Shadow.DistanceScale"), Level == 0 ? 0.5f : Level == 1 ? 0.8f : 1.f);
	CVar(TEXT("r.Shadow.MaxResolution"), Level == 0 ? 1024 : 2048);
	CVar(TEXT("r.Shadow.MaxCSMResolution"), Level == 0 ? 1024 : 2048);
	CVar(TEXT("r.Shadow.NaniteLODBias"), Level == 0 ? 4.f : Level == 1 ? 3.f : Level == 2 ? 1.5f : 1.f);
	CVar(TEXT("r.VolumetricCloud"), 0);
	CVar(TEXT("r.VolumetricFog"), Level >= 3 ? 1 : 0);
	CVar(TEXT("r.TranslucencyLightingVolume.Dim"), Level >= 2 ? 48 : 24);
	CVar(TEXT("r.AmbientOcclusionLevels"), Level == 0 ? 0 : -1);
	CVar(TEXT("r.SSR.Quality"), Level == 1 ? 1 : 2);
	CVar(TEXT("r.BloomQuality"), Level == 0 ? 2 : 5);
	CVar(TEXT("r.DepthOfFieldQuality"), Level == 0 ? 0 : Level == 1 ? 1 : 2);
	CVar(TEXT("r.Nanite.MaxPixelsPerEdge"), Level == 0 ? 3.f : Level == 1 ? 2.f : 1.f);
	CVar(TEXT("r.SkyLight.RealTimeReflectionCapture.TimeSlice"), 1);
	CVar(TEXT("r.Streaming.PoolSize"), Level <= 1 ? 700 : 2000);
	CVar(TEXT("r.Nanite.Streaming.StreamingPoolSize"), Level <= 1 ? 256 : 512);
	CVar(TEXT("foliage.DensityScale"), Level == 0 ? 0.35f : Level == 1 ? 0.6f : 1.f);
	if (ALLCity* C = ALLCity::Get(this))
	{
		C->SetDetail(Level == 0 ? 9000 : Level == 1 ? 14000 : 1e9, Level == 0 ? 0.45f : Level == 1 ? 0.75f : 1.f);
	}
	UE_LOG(LogLLDirector, Display, TEXT("LL quality %d on %s"), Level, *FPlatformMisc::GetPrimaryGPUBrand());
}

// ------------------------------------------------------------------ small helpers

const FLLStageInfo* ALLDirector::Stage() const
{
	const ULLStory* S = ULLStory::Get(this);
	return S ? S->Stage(StageId) : nullptr;
}

void ALLDirector::Go(ELLMode M)
{
	Mode = M;
	ModeTime = 0;
	In.bUse = false;  // the press that got us here isn't also the first press on the next screen
	if (M != ELLMode::Talk && M != ELLMode::Finale)
	{
		for (ALLPerson* P : Cast)
		{
			P->Talk(false);
		}
	}
	UE_LOG(LogLLDirector, Verbose, TEXT("LL mode %d"), int32(M));
}

void ALLDirector::Fade(TFunction<void()> InMiddle, float Seconds)
{
	if (Middle)
	{
		return;  // already between scenes
	}
	Middle = MoveTemp(InMiddle);
	FadeGoal = 1;
	FadeSpeed = 1.f / FMath::Max(Seconds, 0.05f);
}

void ALLDirector::Toast(const FString& Text, float Seconds, bool bKaki)
{
	if (Text.IsEmpty() || (Toasts.Num() && Toasts.Last().Text == Text))
	{
		return;
	}
	Toasts.Add({Text, Seconds, bKaki});
	if (Toasts.Num() > 2)
	{
		Toasts.RemoveAt(0);
	}
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(bKaki ? TEXT("notice_ping") : TEXT("ui_open"), 0.6f);
	}
}

FVector2D ALLDirector::PlayerPos() const
{
	if (Mode == ELLMode::Ride || (Mode == ELLMode::Explore && Travel == ELLTravel::Drive))
	{
		return Bus->MapPos();
	}
	if (Mode == ELLMode::Explore && Travel == ELLTravel::Fly)
	{
		return LL::ToMap(DroneAt);
	}
	return Mode == ELLMode::Title ? LL::ToMap(View.At) : LL::ToMap(You->GetActorLocation());
}

FVector2D ALLDirector::PlayerDir() const
{
	return Mode == ELLMode::Ride || (Mode == ELLMode::Explore && Travel == ELLTravel::Drive) ? Bus->MapDir() : LL::DirOf(View.Turn.Yaw);
}

float ALLDirector::Altitude() const
{
	const ULLWorld* W = ULLWorld::Get(this);
	const FVector2D P = LL::ToMap(View.At);
	return View.At.Z / 100.f - (W ? W->Ground(P.X, P.Y) : 0.f);
}

FString ALLDirector::PlaceName(const FVector2D& P) const
{
	const ULLWorld* W = ULLWorld::Get(this);
	if (!W)
	{
		return FString();
	}
	const FLLPlace* Best = nullptr;
	double D = 2600.0 * 2600.0;
	for (const FLLPlace& L : W->Places)
	{
		if (L.Stage == TEXT("town"))
		{
			const double E = FVector2D::DistSquared(L.Pos, P);
			if (E < D)
			{
				D = E;
				Best = &L;
			}
		}
	}
	return Best ? Best->Name : FString(TEXT("Singapore"));
}

void ALLDirector::Open(ELLPanel P)
{
	if (Panel == P)
	{
		return;
	}
	Panel = P;
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(P == ELLPanel::None ? TEXT("ui_close") : TEXT("ui_open"));
		A->Duck(P == ELLPanel::None ? 1.f : 0.55f, 0.6f);
	}
	if (P == ELLPanel::None)
	{
		if (ULLProfile* Pr = ULLProfile::Get(this))
		{
			Pr->Save();
		}
	}
}

void ALLDirector::Quit()
{
	if (ULLProfile* P = ULLProfile::Get(this))
	{
		P->Save();
	}
	FPlatformMisc::RequestExit(false);
}

void ALLDirector::SetHour(float H)
{
	if (ALLSky* S = ALLSky::Get(this))
	{
		S->SetHour(H);
	}
}

void ALLDirector::SetRain(bool bRain)
{
	if (ALLSky* S = ALLSky::Get(this))
	{
		S->SetWeather(bRain ? ELLWeather::Rain : ELLWeather::Clear, 3);
	}
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Ambience(bRain ? TEXT("amb_rain") : TEXT("amb_estate_day"));
	}
}

// ------------------------------------------------------------------ journey

void ALLDirector::GoTitle()
{
	Panel = ELLPanel::None;
	Fade([this]()
	{
		ClearStage();
		StageId.Reset();
		Bus->SetActorHiddenInGame(true);
		Bus->bLocked = true;
		You->SetActorHiddenInGame(true);
		Kaki->SetActorHiddenInGame(true);
		Traffic->SetCount(0);
		TitleShot = 0;
		TitleClock = 0;
		RideLine.Reset();
		if (ALLSky* S = ALLSky::Get(this))
		{
			S->SetWeather(ELLWeather::Clear, 0);
		}
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_title"));
			A->Ambience(FString());
		}
		Go(ELLMode::Title);
		bJump = true;
	});
}

void ALLDirector::StartJourney()
{
	const ULLStory* S = ULLStory::Get(this);
	if (S && S->Stages.Num())
	{
		RideTo(S->Stages[0].Id);
	}
}

void ALLDirector::ContinueJourney()
{
	const ULLStory* S = ULLStory::Get(this);
	const ULLProfile* P = ULLProfile::Get(this);
	for (const FLLStageInfo& I : S->Stages)
	{
		const FLLStageRecord* R = P->Data->Stages.Find(I.Id);
		if (!R || !R->bFinished)
		{
			RideTo(I.Id);
			return;
		}
	}
	StartJourney();
}

void ALLDirector::RideTo(const FString& Id)
{
	const ULLStory* Story = ULLStory::Get(this);
	const ULLWorld* W = ULLWorld::Get(this);
	const FLLStageInfo* S = Story ? Story->Stage(Id) : nullptr;
	if (!S || !W)
	{
		return;
	}
	Panel = ELLPanel::None;
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("bell_bus"));
	}
	Fade([this, S, W, Id]()
	{
		ClearStage();
		StageId = Id;
		const FLLStopInfo *From = W->FindStop(S->FromStop), *To = W->FindStop(S->ToStop);
		TArray<FVector2D> Way;
		if (!From || !To || !W->Route(*From, *To, Way))
		{
			UE_LOG(LogLLDirector, Warning, TEXT("LL no route to %s; going straight there"), *Id);
			EnterStage(Id);
			return;
		}
		Bus->SetActorHiddenInGame(false);
		Bus->bLocked = false;
		Bus->Place(Way[0], (Way[FMath::Min(4, Way.Num() - 1)] - Way[0]).GetSafeNormal());
		Bus->SetRoute(Way, To);
		Bus->SetDisplay(FString::Printf(TEXT("LL  %s"), *S->Name));
		Bus->SeatCaptain(CaptainId());
		const ULLProfile* P = ULLProfile::Get(this);
		Bus->bSteerHelp = P->Data->bSteerHelp;
		You->SetActorHiddenInGame(true);
		Kaki->SetActorHiddenInGame(true);
		Traffic->SetFocus(Way[0]);
		Traffic->SetObstacle(Bus->MapPos(), Bus->MapDir(), true);
		Traffic->SetCount(26);
		if (ALLSky* Sky = ALLSky::Get(this))
		{
			Sky->SetHour(FMath::Max(0.f, S->Hour - 0.4f));
			Sky->SetWeather(S->Weather == TEXT("rain") ? ELLWeather::Rain : S->Weather == TEXT("cloudy") ? ELLWeather::Cloudy : ELLWeather::Clear, 0);
			Sky->SetFocus(0, 0);
		}
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_ride"));
			A->Ambience(S->Weather == TEXT("rain") ? TEXT("amb_rain") : TEXT("amb_bus_interior"), 2.f, 0.7f);
		}
		RideStart = FMath::Max(1.f, Bus->ToStop());
		RideLineAt = 0;
		RideLineClock = 2.5f;
		RideLine.Reset();
		HelpClock = 3.f;
		DoorClock = 0;
		RideStars = 0;
		bAtStop = bRideDone = bToldRed = bToldBump = false;
		CamYaw = CamPitch = 0;
		CamHold = 0;
		Go(ELLMode::Ride);
		bJump = true;
	});
}

void ALLDirector::SkipRide()
{
	if (Mode == ELLMode::Ride && !bRideDone)
	{
		bRideDone = true;
		EnterStage(StageId);
	}
}

void ALLDirector::EnterStage(const FString& Id, bool bQuiet)
{
	auto Arrive = [this, Id, bQuiet]()
	{
		StageId = Id;
		const FLLStageInfo* S = Stage();
		if (!S)
		{
			return;
		}
		ClearStage();
		if (ALLSky* Sky = ALLSky::Get(this))
		{
			Sky->SetHour(S->Hour);
			Sky->SetWeather(S->Weather == TEXT("rain") ? ELLWeather::Cloudy : S->Weather == TEXT("cloudy") ? ELLWeather::Cloudy : ELLWeather::Clear, 0);
		}
		BuildStage();
		if (ULLProfile* P = ULLProfile::Get(this))
		{
			P->Stage(Id).bVisited = true;
			P->Save();
		}
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(S->Music);
			A->Ambience(S->Ambience);
		}
		RideLine.Reset();
		bJump = true;
		if (bQuiet || !S->Arrive.Num())
		{
			Go(ELLMode::Walk);
		}
		else
		{
			Say(S->Arrive, EThen::Walk);
		}
	};
	if (Middle)
	{
		Arrive();
	}
	else
	{
		Fade(Arrive);
	}
}

// ------------------------------------------------------------------ the stage

void ALLDirector::ClearStage()
{
	if (ULLWorld* W = ULLWorld::Get(this))
	{
		W->SetPlaza(FVector2D::ZeroVector, 0, 0);
	}
	for (UStaticMeshComponent* C : Scenery)
	{
		if (C)
		{
			C->DestroyComponent();
		}
	}
	Scenery.Reset();
	Fans.Reset();
	for (UPointLightComponent* L : Lamps)
	{
		if (L)
		{
			L->DestroyComponent();
		}
	}
	Lamps.Reset();
	for (ALLPerson* P : Cast)
	{
		if (P)
		{
			P->Destroy();
		}
	}
	Cast.Reset();
	for (ALLPerson* P : Crowd)
	{
		if (P)
		{
			P->Destroy();
		}
	}
	Crowd.Reset();
	Rooms.Reset();
	Room = NearRoom = INDEX_NONE;
	Lines.Reset();
	LineAt = INDEX_NONE;
	bStageBuilt = false;
}

UStaticMeshComponent* ALLDirector::Put(const FString& Category, const FString& Name, const FVector2D& P, float Z, float Yaw, float Scale)
{
	UStaticMesh* M = ALLCity::Kit(Category, Name);
	if (!M)
	{
		return nullptr;
	}
	const FRotator Turn(0, Yaw, 0);
	auto Add = [&](UStaticMesh* Mesh, const FVector& Off)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetupAttachment(Root);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetWorldLocationAndRotation(LL::ToUE(P, Z) + Turn.RotateVector(Off * Scale), Turn);
		C->SetWorldScale3D(FVector(Scale));
		C->RegisterComponent();
		Scenery.Add(C);
		return C;
	};
	UStaticMeshComponent* Main = Add(M, FVector::ZeroVector);
	for (const auto& Part : ALLCity::PartsOf(Name))
	{
		if (UStaticMesh* PM = ALLCity::Kit(Category, Name + TEXT("__") + Part.Key, true))
		{
			UStaticMeshComponent* C = Add(PM, Part.Value);
			if (Part.Key.StartsWith(TEXT("fan")))
			{
				Fans.Add(C);
			}
		}
	}
	return Main;
}

void ALLDirector::Footing(const TCHAR* Shape, const FVector& Mid, const FQuat& Turn, const FVector& Metres)
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Shape, Shape));
	UMaterialInterface* Paint = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/Kit/MI_LL_Paint.MI_LL_Paint"));
	if (!M || !Paint)
	{
		return;
	}
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetupAttachment(Root);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetWorldLocationAndRotation(Mid, Turn);
	C->SetWorldScale3D(Metres);  // the shapes are a metre across
	C->RegisterComponent();
	C->CreateDynamicMaterialInstance(0, Paint)->SetVectorParameterValue(TEXT("Tint"), FLinearColor::FromSRGBColor(FColor(168, 160, 145)));
	Scenery.Add(C);
}

ALLPerson* ALLDirector::Person(const FString& RawId)
{
	const FString Id = WithAge(RawId, StageId);
	if (Id == TEXT("captain"))
	{
		return You;
	}
	if (Id == TEXT("kaki"))
	{
		return Kaki;
	}
	for (ALLPerson* P : Cast)
	{
		if (P->GetId() == Id)
		{
			return P;
		}
	}
	ALLPerson* P = GetWorld()->SpawnActor<ALLPerson>();
	P->Setup(Id);
	Cast.Add(P);
	return P;
}

ALLPerson* ALLDirector::Speaker(const FString& By) const
{
	if (By == TEXT("captain"))
	{
		return You;
	}
	if (By == TEXT("kaki"))
	{
		return Kaki;
	}
	const FString Id = WithAge(By, StageId);
	if (Rooms.IsValidIndex(Room))
	{
		for (const auto& P : Rooms[Room].People)
		{
			if (P.IsValid() && (P->GetId() == Id || ULLStory::NameOf(P->GetId()) == ULLStory::NameOf(By)))
			{
				return P.Get();
			}
		}
	}
	for (ALLPerson* P : Cast)
	{
		if (P->GetId() == Id)
		{
			return P;
		}
	}
	return nullptr;
}

void ALLDirector::PlaceProps(const FLLRoom& R)
{
	// Room space: x to the right as you look in, y into the room; a turn of 0 faces out. tools/stage_rooms.py writes it.
	const TSharedPtr<FJsonObject> Me = RoomPlan(R.What->Id);
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (!Me.IsValid() || !Me->TryGetArrayField(TEXT("props"), List))
	{
		return;
	}
	const FVector2D Left = LL::LeftOf(R.Out);
	const float G = R.Base;
	for (const TSharedPtr<FJsonValue>& E : *List)
	{
		// [category/name, x, y, turn, scale, lift]
		const TArray<TSharedPtr<FJsonValue>>& A = E->AsArray();
		FString Category, Name;
		A[0]->AsString().Split(TEXT("/"), &Category, &Name);
		Put(Category, Name, R.Mid + Left * A[1]->AsNumber() - R.Out * A[2]->AsNumber(), G + R.Floor + A[5]->AsNumber(), LL::YawOf(R.Out) - 90.f - A[3]->AsNumber(), A[4]->AsNumber());
	}
}

void ALLDirector::AddLamp(const FVector& At, float Reach, float Power)
{
	UPointLightComponent* L = NewObject<UPointLightComponent>(this);
	L->SetupAttachment(Root);
	L->SetMobility(EComponentMobility::Movable);
	L->SetIntensityUnits(ELightUnits::Unitless);
	L->SetIntensity(Power * (0.11f + 0.89f * ALLSky::LampAmount(this)));  // a little even by day: many rooms stand in the shade of the flats
	L->SetAttenuationRadius(Reach);
	L->SetLightColor(FLinearColor(1.f, 0.83f, 0.62f));
	L->SetSourceRadius(30);
	L->SetSoftSourceRadius(60);
	L->SetCastShadows(false);
	L->SetWorldLocation(At);
	L->RegisterComponent();
	Lamps.Add(L);
}

void ALLDirector::BuildStage()
{
	const FLLStageInfo* S = Stage();
	const ULLStory* Story = ULLStory::Get(this);
	ULLWorld* W = ULLWorld::Get(this);
	if (!S || !W)
	{
		return;
	}
	const FVector2D C = S->Anchor, F = S->Facing;
	// High enough to cover any footpath that crosses the spot, and laid to the slope of the ground.
	W->SetPlaza(C, 12, PlazaUp);
	const float G = W->Floor(C.X, C.Y);
	const FVector Up = W->PlazaNormal();
	const FQuat Slope = FQuat::FindBetweenNormals(FVector::UpVector, Up);
	if (UStaticMeshComponent* Disc = Put(TEXT("street"), TEXT("Plaza_24m"), C, G - 0.06f, LL::YawOf(F) - 90.f))
	{
		Disc->SetWorldRotation(Slope * Disc->GetComponentQuat());
		Footing(TEXT("Cylinder"), LL::ToUE(C, G) - Up * 53, Slope, FVector(23.95, 23.95, 1));
	}
	for (float Side : {-6.f, 6.f})
	{
		AddLamp(LL::ToUE(C + F * 7.5 + LL::LeftOf(F) * Side, G + 5.2f), 2000, 5200);
	}

	const TArray<const FLLOpportunity*> What = Story->For(S->Id);
	const int32 N = What.Num();
	for (int32 I = 0; I < N; ++I)
	{
		FLLRoom R;
		R.What = What[I];
		// Rooms stand in an arc behind the plaza, open towards its centre.
		const float Span = N >= 4 ? 210.f : 152.f;
		const float Turn = FMath::DegreesToRadians(180.f - Span * 0.5f + Span * (N > 1 ? I / float(N - 1) : 0.5f));
		const FVector2D Dir(F.X * FMath::Cos(Turn) - F.Y * FMath::Sin(Turn), F.X * FMath::Sin(Turn) + F.Y * FMath::Cos(Turn));
		R.Mid = C + Dir * (N >= 4 ? 10.8 : 10.2);
		R.Out = -Dir;
		// The room stands on the plaza, so its own floor is a step above it. A footing fills the gap where the ground falls away behind.
		R.Base = W->Floor(R.Mid.X, R.Mid.Y) - 0.02f;
		Put(TEXT("sets"), R.What->Set.Replace(TEXT("SM_"), TEXT("")), R.Mid, R.Base, LL::YawOf(R.Out) - 90.f);
		Footing(TEXT("Cube"), LL::ToUE(R.Mid - R.Out * 0.03, R.Base - 0.43f), FRotator(0, LL::YawOf(R.Out) - 90.f, 0).Quaternion(), FVector(7.76, 5.70, 0.9));
		AddLamp(LL::ToUE(R.Mid + R.Out * 0.9, R.Base + R.Floor + 2.7f), 950, 1500);
		PlaceProps(R);
		const FVector2D Left = LL::LeftOf(R.Out);
		const TArray<TSharedPtr<FJsonValue>>* Spots = nullptr;
		const TSharedPtr<FJsonObject> Plan = RoomPlan(R.What->Id);
		if (Plan.IsValid())
		{
			Plan->TryGetArrayField(TEXT("people"), Spots);
		}
		const int32 K = R.What->Who.Num();
		for (int32 J = 0; J < K; ++J)
		{
			ALLPerson* P = GetWorld()->SpawnActor<ALLPerson>();
			P->Setup(WithAge(R.What->Who[J], S->Id));
			Cast.Add(P);
			// [x, y, turn, clip, seat height or -1 to stand]
			double X = (J - (K - 1) * 0.5) * 1.1, Y = 0, Spin = 0, Seat = -1;
			FString Clip = TEXT("idle");
			if (Spots && Spots->IsValidIndex(J))
			{
				const TArray<TSharedPtr<FJsonValue>>& A = (*Spots)[J]->AsArray();
				X = A[0]->AsNumber();
				Y = A[1]->AsNumber();
				Spin = FMath::DegreesToRadians(A[2]->AsNumber());
				Clip = A[3]->AsString();
				Seat = A[4]->AsNumber();
			}
			const FVector2D At = R.Mid + Left * X - R.Out * Y, Look = Left * FMath::Sin(Spin) + R.Out * FMath::Cos(Spin);
			const float FloorZ = R.Base + R.Floor - W->Floor(At.X, At.Y);
			if (Seat >= 0)
			{
				P->Sit(At, Look, Clip, Seat, FloorZ);
			}
			else
			{
				P->Stand(At, Look, FloorZ);
				P->Play(Clip);
			}
			for (const FLLLine& L : R.What->Lines)
			{
				if (WithAge(L.By, S->Id) == P->GetId())
				{
					P->SetFace(ALLPerson::FaceOf(L.Face));
					if (Clip == TEXT("idle"))
					{
						P->Play(L.Face == TEXT("worried") ? TEXT("worried") : L.Face == TEXT("thinking") ? TEXT("think") : TEXT("idle"));
					}
					break;
				}
			}
			R.People.Add(P);
		}
		for (int32 J = 0; J < R.People.Num(); ++J)
		{
			// Glance at someone else in the room.
			R.People[J]->LookAt(R.People.Num() > 1 ? R.People[(J + 1) % R.People.Num()].Get() : nullptr);
		}
		Rooms.Add(R);
	}

	// Everyday people around the plaza: a few this stop calls for, then a different handful of townspeople at each.
	TArray<FString> Folk = S->Crowd;
	TArray<FString> Town = ALLPerson::InGroup(TEXT("crowd"));
	Town.Sort();
	for (int32 I = 0; I < FMath::Min(4, Town.Num()); ++I)
	{
		Folk.AddUnique(Town[(Story->StageIndex(S->Id) * 3 + I) % Town.Num()]);
	}
	for (int32 I = 0; I < Folk.Num(); ++I)
	{
		ALLPerson* P = GetWorld()->SpawnActor<ALLPerson>();
		if (!P->Setup(Folk[I]))
		{
			P->Destroy();
			continue;
		}
		const float T = 6.28f * I / 6.f + 0.6f;
		P->Stand(C + F * 9 + FVector2D(FMath::Cos(T), FMath::Sin(T)) * 7, FVector2D(FMath::Cos(T * 2), FMath::Sin(T * 2)));
		Crowd.Add(P);
	}

	You->SetActorHiddenInGame(false);
	You->Stand(C + F * 4.2, -F);
	You->Play(TEXT("idle"));
	Kaki->SetActorHiddenInGame(false);
	KakiAt = You->GetActorLocation() + FVector(0, 80, 150);
	Bus->bLocked = true;
	Bus->SetActorHiddenInGame(false);
	if (const FLLStopInfo* To = W->FindStop(S->ToStop))
	{
		const FVector2D P = To->Pos + LL::LeftOf(To->Dir) * (To->Half - 1.6) - To->Dir * 0.2;
		Bus->SetRoute({}, nullptr);
		Bus->Place(P, To->Dir);
	}
	Traffic->SetFocus(C);
	Traffic->SetObstacle(Bus->MapPos(), Bus->MapDir(), true);
	Traffic->SetCount(12);
	CamYaw = LL::YawOf(-F);
	CamPitch = -12;
	bStageBuilt = true;
}

int32 ALLDirector::RoomsDone() const
{
	const ULLProfile* P = ULLProfile::Get(this);
	const FLLStageRecord* R = P ? P->Data->Stages.Find(StageId) : nullptr;
	int32 N = 0;
	for (const FLLRoom& Q : Rooms)
	{
		N += R && R->Stars.Contains(Q.What->Id);
	}
	return N;
}

bool ALLDirector::AllRoomsDone() const { return Rooms.Num() > 0 && RoomsDone() == Rooms.Num(); }

FVector ALLDirector::RoomMarker(int32 I) const { return LL::ToUE(Rooms[I].Mid, Rooms[I].Base + 3.7f); }

// ------------------------------------------------------------------ talking

void ALLDirector::Say(const TArray<FLLLine>& L, EThen InAfter)
{
	Lines = L;
	LineAt = INDEX_NONE;
	Chat.Reset();
	After = InAfter;
	Go(InAfter == EThen::Title ? ELLMode::Finale : ELLMode::Talk);
	if (Room == INDEX_NONE)
	{
		// Bring everyone who speaks into a half-circle in front of the captain.
		const FLLStageInfo* S = Stage();
		TArray<ALLPerson*> Who;
		for (const FLLLine& X : Lines)
		{
			ALLPerson* P = X.By == TEXT("captain") || X.By == TEXT("kaki") ? nullptr : Person(X.By);
			if (P)
			{
				Who.AddUnique(P);
			}
		}
		const FVector2D C = S ? S->Anchor : FVector2D::ZeroVector, F = S ? S->Facing : FVector2D(0, 1), Left = LL::LeftOf(F);
		// A few people face the captain. A big gathering stands in an arc with the captain at its far end, so nobody hides anyone.
		bGathered = Who.Num() > 5;
		const FVector2D Hub = C + F * 4.0, Lens = F * FMath::Cos(FMath::DegreesToRadians(34.f)) + Left * FMath::Sin(FMath::DegreesToRadians(34.f)), Back = bGathered ? -Lens : -F;
		const float Rim = bGathered ? 3.3f : 2.2f, Gap = FMath::DegreesToRadians(bGathered ? 132.f / Who.Num() : FMath::Min(34.f, 120.f / FMath::Max(1, Who.Num())));
		auto Spot = [&](float I, float Of) { const float A = (I - (Of - 1) * 0.5f) * Gap; return Back * FMath::Cos(A) - LL::LeftOf(Back) * FMath::Sin(A); };
		auto Turned = [&](const FVector2D& D) { return bGathered ? (Lens * 0.9 - D).GetSafeNormal() : -D; };
		for (int32 I = 0; I < Who.Num(); ++I)
		{
			// People already in a room step out for the chat, then go back.
			bool bInRoom = false;
			for (const FLLRoom& R : Rooms)
			{
				for (const auto& Q : R.People)
				{
					bInRoom |= Q.Get() == Who[I];
				}
			}
			if (bInRoom)
			{
				// Only one of them at a time: the one in the room waits out of sight.
				ALLPerson* Twin = GetWorld()->SpawnActor<ALLPerson>();
				Twin->Setup(Who[I]->GetId());
				Cast.Insert(Twin, 0);
				Who[I]->SetActorHiddenInGame(true);
				Who[I] = Twin;
			}
			const FVector2D D = bGathered ? Spot(I + 1, Who.Num() + 1) : Spot(I, Who.Num());
			Who[I]->Stand(Hub + D * Rim, Turned(D));
			Who[I]->LookAt(You);
			Chat.Add(Who[I]);
		}
		You->Stand(bGathered ? Hub + Spot(0, Who.Num() + 1) * Rim : C + F * 4.6, bGathered ? Turned(Spot(0, Who.Num() + 1)) : -F);
		for (ALLPerson* P : Crowd)
		{
			// Passers-by stop where they are, and anyone between the camera and the chat steps out of the picture.
			const FVector2D O = LL::ToMap(P->GetActorLocation()) - Hub;
			if (P->IsWalking())
			{
				P->WalkTo({});
				P->Play(TEXT("idle"));
			}
			P->SetActorHiddenInGame(O.Size() < Rim + 2.5 || (O.Size() < 14 && FVector2D::DotProduct(O.GetSafeNormal(), Lens) > 0.1));
		}
		CamYaw = LL::YawOf(-F);
		bJump = true;
	}
	bFacingYou = false;
	NextLine();
}

void ALLDirector::NextLine()
{
	if (Mode != ELLMode::Talk && Mode != ELLMode::Finale)
	{
		return;
	}
	if (Line() && LineShown < Line()->Say.Len())
	{
		LineShown = Line()->Say.Len();
		return;
	}
	if (++LineAt >= Lines.Num())
	{
		EndTalk();
		return;
	}
	LineShown = 0;
	LineClock = BlipClock = 0;
	const FLLLine& L = Lines[LineAt];
	ALLPerson* S = Speaker(L.By);
	if (const bool bMe = Room == INDEX_NONE && (S == You || S == Kaki); bMe != bFacingYou)
	{
		bFacingYou = bMe;
		bJump = true;
	}
	for (ALLPerson* P : Cast)
	{
		P->Talk(false);
		if (P != S && P->RestClip == TEXT("talk"))
		{
			P->Play(TEXT("listen"));
		}
	}
	You->Talk(false);
	Kaki->Talk(false);
	if (S)
	{
		S->SetFace(ALLPerson::FaceOf(L.Face));
		S->Talk(true);
		if (S == Kaki)
		{
			S->Play(TEXT("talk"));
		}
		else
		{
			S->Play(L.Face == TEXT("thinking") ? TEXT("think") : L.Face == TEXT("worried") ? TEXT("worried") : TEXT("talk"));
		}
		for (ALLPerson* P : Cast)
		{
			if (P != S)
			{
				P->LookAt(S);
			}
		}
		if (S != You)
		{
			You->LookAt(S);
		}
	}
	if (LineAt > 0)
	{
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Play(TEXT("page_turn"), 0.25f);
		}
	}
}

void ALLDirector::SkipTalk()
{
	if (Mode == ELLMode::Talk || Mode == ELLMode::Finale)
	{
		LineAt = Lines.Num();
		EndTalk();
	}
}

void ALLDirector::EndTalk()
{
	for (ALLPerson* P : Cast)
	{
		P->Talk(false);
		if (P->RestClip == TEXT("talk") || P->RestClip == TEXT("listen"))
		{
			P->Play(TEXT("idle"));
		}
	}
	You->Talk(false);
	Kaki->Talk(false);
	Kaki->Play(TEXT("hover"));
	Lines.Reset();
	LineAt = INDEX_NONE;
	const EThen T = After;
	After = EThen::Nothing;
	ULLProfile* P = ULLProfile::Get(this);
	const FLLStageInfo* S = Stage();
	switch (T)
	{
	case EThen::Walk:
		// Everyone goes back to what they were doing, behind a blink.
		Fade([this]()
		{
			for (const auto& Q : Chat)
			{
				if (Q.IsValid())
				{
					Cast.Remove(Q.Get());
					Q->Destroy();
				}
			}
			Chat.Reset();
			for (ALLPerson* P : Crowd)
			{
				P->SetActorHiddenInGame(false);
			}
			for (const FLLRoom& R : Rooms)
			{
				for (const auto& Q : R.People)
				{
					if (Q.IsValid())
					{
						Q->SetActorHiddenInGame(false);
					}
				}
			}
			bJump = true;
			Go(ELLMode::Walk);
		}, 0.22f);
		if (P && !P->Data->bSeenHelp)
		{
			P->Data->bSeenHelp = true;
			Toast(TEXT("Each room is a moment that could go better. Walk up to one and I'll tell you what I notice."), 7);
		}
		break;
	case EThen::Notice:
		NoticePick = INDEX_NONE;
		KakiSays.Reset();
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_notice"));
		}
		Go(ELLMode::Notice);
		if (What())
		{
			Hint(What()->Picks[0].Options.Num() ? FString() : FString(), 0);
		}
		break;
	case EThen::Recall:
		if (S && S->Recall.Options.Num())
		{
			RecallPick = INDEX_NONE;
			KakiSays.Reset();
			Go(ELLMode::Recall);
		}
		else
		{
			Go(ELLMode::Stamp);
		}
		break;
	case EThen::Next:
	{
		const ULLStory* Story = ULLStory::Get(this);
		const int32 I = Story->StageIndex(StageId);
		if (Story->Stages.IsValidIndex(I + 1))
		{
			RideTo(Story->Stages[I + 1].Id);
		}
		else
		{
			// The loop closes where it began.
			Fade([this, Story, P]()
			{
				ClearStage();
				StageId = Story->Stages[0].Id;
				BuildStage();
				const FString Was = StageId;
				if (ALLSky* Sky = ALLSky::Get(this))
				{
					Sky->SetHour(8.0f);
					Sky->SetWeather(ELLWeather::Clear, 0);
				}
				if (ULLAudio* A = ULLAudio::Get(this))
				{
					A->Music(TEXT("mus_finale"));
					A->Ambience(TEXT("amb_estate_day"));
				}
				for (ALLPerson* Q : Cast)
				{
					Q->Destroy();
				}
				Cast.Reset();
				Rooms.Reset();
				TArray<FLLLine> L = Story->Finale;
				for (FLLLine& X : L)
				{
					X.By = WithAge(X.By, TEXT("finale"));
				}
				P->Data->bFinale = true;
				P->Save();
				bJump = true;
				Say(L, EThen::Title);
			});
		}
		break;
	}
	case EThen::Title:
		Open(ELLPanel::Credits);
		GoTitle();
		Panel = ELLPanel::Credits;
		break;
	default:
		Go(ELLMode::Walk);
		break;
	}
}

// ------------------------------------------------------------------ a room: notice, design, run, check, result

void ALLDirector::Hint(const FString& Rule, int32 Salt)
{
	const ULLProfile* P = ULLProfile::Get(this);
	const ULLStory* S = ULLStory::Get(this);
	KakiSays = Rule.IsEmpty() || !P || !S ? FString() : S->Tip(Rule, P->HintLevel(Rule), Salt);
	if (!KakiSays.IsEmpty())
	{
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Play(TEXT("notice_ping"), 0.4f);
		}
	}
}

void ALLDirector::OpenRoom(int32 Index)
{
	if (Mode != ELLMode::Walk || !Rooms.IsValidIndex(Index))
	{
		return;
	}
	Room = Index;
	Slot = 0;
	Attempts = 0;
	Picks[0] = Picks[1] = Picks[2] = INDEX_NONE;
	Dials = FLLDials();
	const FLLRoom& R = Rooms[Index];
	Toasts.Reset();
	// The captain watches from just outside the room, out of the camera's way.
	const FVector2D Left = LL::LeftOf(R.Out);
	const FVector2D At = R.Mid + R.Out * 3.3 + Left * 3.6;
	You->Stand(At, (R.Mid - At).GetSafeNormal());
	You->Play(TEXT("listen"));
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("whoosh_soft"));
	}
	Say(R.What->Lines, EThen::Notice);
}

void ALLDirector::ChooseNotice(int32 Option)
{
	if (Mode != ELLMode::Notice || !What() || !What()->Notice.Options.IsValidIndex(Option) || NoticePick != INDEX_NONE)
	{
		return;
	}
	NoticePick = Option;
	const FLLOption& O = What()->Notice.Options[Option];
	KakiSays = O.Why;
	if (ULLProfile* P = ULLProfile::Get(this))
	{
		P->Answer(TEXT("belonging"), O.bGood, 0.34f, What()->Title);
	}
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(O.bGood ? TEXT("success") : TEXT("gentle_fail"), 0.7f);
	}
	Kaki->PlayOnce(O.bGood ? TEXT("happy") : TEXT("think"));
}

void ALLDirector::AfterNotice()
{
	if (Mode == ELLMode::Notice && NoticePick != INDEX_NONE)
	{
		Slot = 0;
		Go(ELLMode::Design);
		const int32 G = What()->Picks[0].GoodAt();
		Hint(G != INDEX_NONE ? What()->Picks[0].Options[G].Rule : FString(), Attempts);
	}
}

void ALLDirector::ChoosePick(int32 InSlot, int32 Option)
{
	if (Mode == ELLMode::Design && InSlot >= 0 && InSlot < 3)
	{
		Slot = InSlot;
		Picks[InSlot] = Option;
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Play(TEXT("card_place"));
		}
	}
}

void ALLDirector::PickDone()
{
	if (Mode != ELLMode::Design || Picks[Slot] == INDEX_NONE)
	{
		return;
	}
	const FLLOption& O = What()->Picks[Slot].Options[Picks[Slot]];
	if (ULLProfile* P = ULLProfile::Get(this))
	{
		if (Attempts == 0)
		{
			const int32 G = What()->Picks[Slot].GoodAt();
			P->Answer(G != INDEX_NONE ? What()->Picks[Slot].Options[G].Rule : O.Rule, O.bGood, 0.36f, What()->Title);
		}
	}
	if (Slot < 2)
	{
		++Slot;
		const int32 G = What()->Picks[Slot].GoodAt();
		Hint(G != INDEX_NONE ? What()->Picks[Slot].Options[G].Rule : FString(), Attempts + Slot);
	}
	else
	{
		KakiSays.Reset();
		Go(ELLMode::Dials);
	}
}

void ALLDirector::RunLoop()
{
	if (Mode != ELLMode::Dials || !What())
	{
		return;
	}
	FLLEffect E;
	for (int32 I = 0; I < 3; ++I)
	{
		if (What()->Picks[I].Options.IsValidIndex(Picks[I]))
		{
			E += What()->Picks[I].Options[Picks[I]].Fx;
		}
	}
	Sim.Begin(What()->Group, E, Dials, What()->Goal, GetTypeHash(What()->Id) & 0xffff);
	WeekClock = 0;
	bFixed = false;
	KakiSays.Reset();
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Layers(true, 1);
	}
	Go(ELLMode::Loop);
}

void ALLDirector::AdjustLoop(bool bFix)
{
	if (Mode != ELLMode::Check)
	{
		return;
	}
	FLLEffect X;
	if (bFix)
	{
		const FString& W = HalfWay.Worst;
		if (W == TEXT("mirage"))
		{
			X.Mirage = -Sim.Effect.Mirage * 0.85f;
			X.Learn = Sim.Effect.Learn < 0 ? -Sim.Effect.Learn * 0.9f + 0.05f : 0.05f;
		}
		else if (W == TEXT("trust"))
		{
			X.Privacy = -Sim.Effect.Privacy * 0.85f;
			X.Trust = 0.55f - FMath::Min(0.f, Sim.Effect.Trust) * 0.6f;
			X.Human = 0.15f;
		}
		else if (W == TEXT("waiting"))
		{
			X.Human = 0.3f;
			Dials.CheckIns = FMath::Min(3.f, Dials.CheckIns + 1.f);
		}
		else if (W == TEXT("struggling"))
		{
			X.Fair = 0.12f;
			Dials.Challenge = FMath::Min(0.93f, Dials.Challenge + 0.07f);
		}
		else if (W == TEXT("coasting"))
		{
			Dials.Challenge = FMath::Max(0.62f, Dials.Challenge - 0.09f);
		}
		else if (W == TEXT("forgetting"))
		{
			Dials.Spacing = FMath::Min(0.75f, Dials.Spacing + 0.25f);
		}
		bFixed = true;
	}
	Sim.Adjust(Dials, X);
	KakiSays.Reset();
	WeekClock = 0;
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("loop_adjust"));
	}
	Go(ELLMode::Loop);
}

void ALLDirector::RecordOutcome()
{
	Outcome = Sim.Result();
	ULLProfile* P = ULLProfile::Get(this);
	if (!P || !What())
	{
		return;
	}
	int32* Old = P->Stage(StageId).Stars.Find(What()->Id);
	if (!Old || Outcome.Stars > *Old)
	{
		if (!Old || *Old < 2)
		{
			P->Data->Learning += FMath::Max(0.f, Outcome.Points);
			P->Data->Hours += FMath::Max(0.f, Outcome.Hours);
			P->Data->Wellbeing += FMath::Max(0.f, Outcome.Wellbeing);
			if (Outcome.Stars >= 2)
			{
				P->Data->PeopleHelped += What()->Group.People;
			}
		}
		P->Stage(StageId).Stars.Add(What()->Id, Outcome.Stars);
	}
	P->Save();
}

void ALLDirector::RetryLoop()
{
	if (Mode == ELLMode::Result)
	{
		++Attempts;
		Slot = 0;
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Layers(false);
			A->Music(TEXT("mus_notice"));
		}
		Go(ELLMode::Design);
		const int32 G = What()->Picks[0].GoodAt();
		Hint(G != INDEX_NONE ? What()->Picks[0].Options[G].Rule : FString(), Attempts);
	}
}

void ALLDirector::CloseLoop()
{
	if (Mode != ELLMode::Result)
	{
		return;
	}
	const FLLStageInfo* S = Stage();
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Layers(false);
		A->Music(S ? S->Music : FString());
	}
	for (const auto& P : Rooms[Room].People)
	{
		if (P.IsValid())
		{
			P->SetFace(Outcome.Stars >= 2 ? ELLFace::Happy : ELLFace::Calm);
			P->Play(TEXT("idle"));
		}
	}
	// Step back into the middle, facing the next room that's waiting, or the bus once they're all done.
	const ULLProfile* Profile = ULLProfile::Get(this);
	const FLLStageRecord* Record = Profile ? Profile->Data->Stages.Find(StageId) : nullptr;
	const FVector2D Spot = Rooms[Room].Mid + Rooms[Room].Out * 7.6;
	FVector2D Face = S ? S->Facing : Rooms[Room].Out;
	for (int32 I = 1; I < Rooms.Num(); ++I)
	{
		const FLLRoom& Next = Rooms[(Room + I) % Rooms.Num()];
		if (!Record || !Record->Stars.Contains(Next.What->Id))
		{
			Face = (Next.Mid - Spot).GetSafeNormal();
			break;
		}
	}
	You->Stand(Spot, Face);
	You->Play(TEXT("idle"));
	CamYaw = LL::YawOf(Face);
	Room = INDEX_NONE;
	Go(ELLMode::Walk);
	if (AllRoomsDone())
	{
		Toast(TEXT("That's everyone here. The bus is ready when you are."), 6);
	}
}

void ALLDirector::LeaveStage()
{
	if (Mode != ELLMode::Walk || !Stage() || RoomsDone() == 0)
	{
		return;
	}
	if (ULLProfile* P = ULLProfile::Get(this))
	{
		P->Stage(StageId).bFinished = true;
		P->NextStop();
		P->Save();
	}
	if (Stage()->Leave.Num())
	{
		Say(Stage()->Leave, EThen::Recall);
	}
	else
	{
		After = EThen::Recall;
		EndTalk();
	}
}

void ALLDirector::AnswerRecall(int32 Option)
{
	if (Mode != ELLMode::Recall || RecallPick != INDEX_NONE || !Stage()->Recall.Options.IsValidIndex(Option))
	{
		return;
	}
	RecallPick = Option;
	const FLLOption& O = Stage()->Recall.Options[Option];
	KakiSays = O.Why;
	if (ULLProfile* P = ULLProfile::Get(this))
	{
		P->Answer(Stage()->RecallRule, O.bGood, 0.34f, TEXT("Kaki's question"));
		P->Save();
	}
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(O.bGood ? TEXT("success") : TEXT("gentle_fail"), 0.7f);
	}
	Kaki->PlayOnce(O.bGood ? TEXT("happy") : TEXT("think"));
}

void ALLDirector::AfterRecall()
{
	if (Mode == ELLMode::Recall && RecallPick != INDEX_NONE)
	{
		KakiSays.Reset();
		Go(ELLMode::Stamp);
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_reward"), 0.3f);
		}
	}
}

void ALLDirector::AfterStamp()
{
	if (Mode == ELLMode::Stamp)
	{
		After = EThen::Next;
		EndTalk();
	}
}

// ------------------------------------------------------------------ exploring

void ALLDirector::StartExplore(ELLTravel How)
{
	Panel = ELLPanel::None;
	Fade([this, How]()
	{
		const FVector2D From = StageId.IsEmpty() ? FVector2D(2350, -9750) : PlayerPos();
		ClearStage();
		StageId.Reset();
		const ULLWorld* W = ULLWorld::Get(this);
		DroneAt = LL::ToUE(From, W->Ground(From.X, From.Y) + 260);
		DroneTurn = FRotator(-20, LL::YawOf(FVector2D(0.45, 0.9)), 0);
		DroneVel = FVector::ZeroVector;
		FlyT = -1;
		You->SetActorHiddenInGame(true);
		Kaki->SetActorHiddenInGame(true);
		Bus->SetActorHiddenInGame(true);
		Bus->bLocked = true;
		if (ALLSky* Sky = ALLSky::Get(this))
		{
			Sky->SetHour(17.2f);
			Sky->SetWeather(ELLWeather::Clear, 0);
			Sky->SetFocus(0, 0);
		}
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Music(TEXT("mus_campus"));
			A->Ambience(TEXT("amb_estate_day"));
		}
		Traffic->SetFocus(From);
		Traffic->SetObstacle(FVector2D::ZeroVector, FVector2D(1, 0), false);
		Traffic->SetCount(22);
		Travel = ELLTravel::Fly;
		Go(ELLMode::Explore);
		bJump = true;
		if (How != ELLTravel::Fly)
		{
			SetTravel(How);
		}
	});
}

void ALLDirector::FlyTo(const FVector2D& P, float High, float Seconds)
{
	if (Mode != ELLMode::Explore)
	{
		return;
	}
	if (Travel != ELLTravel::Fly)
	{
		SetTravel(ELLTravel::Fly);
	}
	const ULLWorld* W = ULLWorld::Get(this);
	const float H = High > 0 ? High : 150;
	// Stop a little short, so the place itself is in the middle of the view.
	const FVector2D Come = (P - LL::ToMap(DroneAt)).GetSafeNormal();
	const FVector2D Side = Come.IsNearlyZero() ? FVector2D(0.4, 0.9) : Come;
	const FVector2D End = P - Side * H * 1.25;
	FlyFrom = DroneAt;
	FlyTurnFrom = DroneTurn;
	const float Roof = FMath::Max(W->RoofNear(End, 40), W->Ground(End.X, End.Y));
	FlyGoal = LL::ToUE(End, FMath::Max(W->Ground(P.X, P.Y) + H, Roof + 25));
	FlyTurnGoal = (LL::ToUE(P, W->Ground(P.X, P.Y) + 6) - FlyGoal).Rotation();
	FlySpan = Seconds > 0 ? Seconds : FMath::Clamp(1.8f + float(FVector::Dist(FlyFrom, FlyGoal)) / 260000.f, 1.8f, 6.5f);
	FlyT = 0;
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("whoosh_soft"));
	}
}

void ALLDirector::SetTravel(ELLTravel How)
{
	if (Mode != ELLMode::Explore || How == Travel)
	{
		return;
	}
	const ULLWorld* W = ULLWorld::Get(this);
	const FVector2D P = PlayerPos();
	const FVector2D D = PlayerDir();
	const ELLTravel Was = Travel;
	if (How == ELLTravel::Drive)
	{
		FLLRoadHit H;
		if (!W->NearestRoad(P, 3, 400, H))
		{
			Toast(TEXT("There isn't a road the bus can use near here."));
			return;
		}
		const FLLRoadEdge& E = W->Edges[H.Edge];
		const bool bFwd = E.OneWay() || FVector2D::DotProduct(H.Dir, D) >= 0;
		const FVector2D Dir = bFwd ? H.Dir : -H.Dir;
		Bus->Place(H.Point + LL::LeftOf(H.Dir) * W->LaneSide(E, 0, bFwd), Dir);
		Bus->SetRoute({}, nullptr);
		Bus->SetDisplay(TEXT("LL  Off Service"));
		Bus->SeatCaptain(CaptainId());
		Bus->SetActorHiddenInGame(false);
		Bus->bLocked = false;
		Bus->bSteerHelp = false;
		CamYaw = CamPitch = 0;
	}
	else if (How == ELLTravel::Walk)
	{
		FVector2D Q = P;
		if (Was == ELLTravel::Drive)
		{
			Q += LL::LeftOf(Bus->MapDir()) * 3.4;
		}
		W->PushOut(Q, 0.6f, W->Ground(Q.X, Q.Y) + 1);
		You->SetActorHiddenInGame(false);
		You->Stand(Q, D);
		You->Play(TEXT("idle"));
		CamYaw = LL::YawOf(D);
		CamPitch = -12;
		Kaki->SetActorHiddenInGame(false);
		KakiAt = You->GetActorLocation() + FVector(0, 0, 200);
	}
	else
	{
		DroneAt = LL::ToUE(P, W->Ground(P.X, P.Y) + 90) - FVector(LL::ToUE(D) * 60 / 1.0);
		DroneTurn = FRotator(-32, LL::YawOf(D), 0);
		DroneVel = FVector::ZeroVector;
	}
	if (How != ELLTravel::Drive)
	{
		Bus->bLocked = true;
		if (How == ELLTravel::Fly)
		{
			Bus->SetActorHiddenInGame(true);
		}
	}
	if (How != ELLTravel::Walk)
	{
		You->SetActorHiddenInGame(true);
		Kaki->SetActorHiddenInGame(true);
	}
	Travel = How;
	bJump = true;
}

// ------------------------------------------------------------------ every frame

void ALLDirector::Tick(float Delta)
{
	Super::Tick(Delta);
	if (ULLHarness::IsShooting())
	{
		return;
	}
	const float D = FMath::Min(Delta, 0.1f);
	if (FadeNow != FadeGoal)
	{
		if (bWaiting && FadeGoal < FadeNow)
		{
			bWaiting = !PlaceReady(Delta);
		}
		else
		{
			FadeNow = FMath::FInterpConstantTo(FadeNow, FadeGoal, D, FadeSpeed);
		}
		if (FadeNow >= 1 && Middle)
		{
			TFunction<void()> M = MoveTemp(Middle);
			Middle = [this]() {};
			M();
			Middle = nullptr;
			FadeGoal = 0;
			FadeSpeed = 1.6f;
			bWaiting = true;
			WaitClock = 0;
			WaitFrames = 0;
		}
	}
	for (int32 I = Toasts.Num() - 1; I >= 0; --I)
	{
		if ((Toasts[I].Left -= D) <= 0)
		{
			Toasts.RemoveAt(I);
		}
	}
	if (!RobotPlan.IsEmpty())
	{
		RobotPlan == TEXT("keys") ? RobotKeys(D) : Robot(D);
	}
	if (bWaiting && WaitFrames > 3)
	{
		// Nothing should happen behind the curtain.
		Frame(D);
		return;
	}
	const bool bHeld = Panel != ELLPanel::None;
	if (bHeld && Mode != ELLMode::Title)
	{
		// A panel is open: hold everything still behind it.
		if (Mode == ELLMode::Ride || Mode == ELLMode::Explore)
		{
			Bus->Drive(0, 1, 0);
		}
		Frame(D);
		return;
	}
	ModeTime += D;
	switch (Mode)
	{
	case ELLMode::Title: UpdateTitle(D); break;
	case ELLMode::Ride: UpdateRide(D); break;
	case ELLMode::Finale:
	case ELLMode::Talk: UpdateTalk(D); break;
	case ELLMode::Walk: UpdateWalk(D); break;
	case ELLMode::Loop: UpdateLoop(D); break;
	case ELLMode::Explore: UpdateExplore(D); break;
	default: break;
	}
	if (bStageBuilt)
	{
		UpdateCrowd(D);
	}
	if (!Kaki->IsHidden())
	{
		UpdateKaki(D);
	}
	if (Wheel)
	{
		// The Singapore Flyer: one turn in four minutes here, half an hour in real life.
		WheelTurn = FMath::Fmod(WheelTurn + D * UE_TWO_PI / 240.f, UE_TWO_PI);
		Wheel->SetWorldRotation(FQuat(WheelAxis, WheelTurn));
	}
	for (UStaticMeshComponent* F : Fans)
	{
		F->AddLocalRotation(FRotator(0, 190 * D, 0));
	}
	Frame(D);
}

bool ALLDirector::PlaceReady(float D)
{
	const ALLCity* C = ALLCity::Get(this);
	WaitClock += D;
	// The camera needs a frame or two to get there first.
	if (!C || ++WaitFrames < 3)
	{
		return !C;
	}
	const bool bFar = Mode == ELLMode::Title || (Mode == ELLMode::Explore && Travel == ELLTravel::Fly);
	Arriving = C->Ready(LL::ToMap(View.At), bFar ? 4500 : 1500);
	if (WaitClock > 120)
	{
		UE_LOG(LogLLDirector, Warning, TEXT("LL gave up waiting for the streets at %.0f%%"), Arriving * 100);
		return true;
	}
	return Arriving >= 1;
}

void ALLDirector::UpdateTitle(float D)
{
	const FTitleShot& S = TitleShots[TitleShot % UE_ARRAY_COUNT(TitleShots)];
	if (TitleClock == 0)
	{
		SetHour(S.Hour);
		bJump = true;
	}
	TitleClock += D;
	if (TitleClock > S.Seconds - 0.8f && !Middle && FadeGoal == 0)
	{
		Fade([this]() { TitleShot++; TitleClock = 0; }, 0.8f);
	}
	if (TitleClock > 1.f)
	{
		Traffic->SetFocus(LL::ToMap(View.At));
	}
}

void ALLDirector::UpdateRide(float D)
{
	const FLLStageInfo* S = Stage();
	const ULLStory* Story = ULLStory::Get(this);
	Bus->Drive(In.Gas, In.Brake, In.Move.X);
	if (In.bHorn)
	{
		Bus->Horn();
	}
	if (In.bCamera)
	{
		BusCam = (BusCam + 1) % 3;
		bJump = true;
	}
	if (In.bDoor || (In.bUse && bAtStop))
	{
		Bus->ToggleDoors();
	}
	Traffic->SetFocus(Bus->MapPos());
	Traffic->SetObstacle(Bus->MapPos(), Bus->MapDir(), true);

	// The talk on the bus is spread along the way.
	RideLineClock -= D;
	if (S && RideLineClock <= 0)
	{
		const float Way = 1.f - Bus->ToStop() / RideStart;
		if (!RideLine.IsEmpty())
		{
			RideLine.Reset();
			RideLineClock = 0.8f;
		}
		else if (S->Ride.IsValidIndex(RideLineAt) && Way >= RideLineAt * 0.85f / S->Ride.Num() - 0.02f && Bus->SpeedKmh() > 2)
		{
			const FLLLine& L = S->Ride[RideLineAt++];
			RideLineBy = L.By;
			RideLine = L.Say;
			RideLineClock = 2.2f + L.Say.Len() * 0.047f;
			float Pitch;
			const FString V = ULLStory::VoiceOf(WithAge(L.By, StageId), Pitch);
			if (ULLAudio* A = ULLAudio::Get(this))
			{
				A->Blip(V, Pitch);
			}
		}
	}

	bAtStop = Bus->InTheBox() && FMath::Abs(Bus->SpeedKmh()) < 1.5f;
	if (Bus->RedLights > 0 && !bToldRed)
	{
		bToldRed = true;
		Toast(TEXT("That one was red. Everyone's all right, but let's wait for the next."), 5);
	}
	if (Bus->Bumps > 0 && !bToldBump)
	{
		bToldBump = true;
		Toast(TEXT("Aiyo. Gently now: some of our passengers are standing."), 4.5f);
	}
	if ((HelpClock -= D) < 0)
	{
		HelpClock = 22;
		if (ModeTime < 8)
		{
			Toast(TEXT("Hold W to go, S to brake. I'll help with the steering."), 6, false);
		}
		else if (Bus->ToStop() < 90 && Bus->ToStop() > 6)
		{
			Toast(TEXT("Our stop is just ahead. Stop inside the yellow box."), 5, false);
		}
		else if (Story && Story->DepotLines.Num() && Bus->SpeedKmh() < 3 && !bAtStop)
		{
			Toast(Story->DepotLines[FMath::RandRange(0, Story->DepotLines.Num() - 1)], 5, false);
		}
	}
	if (Bus->ToStop() < 75 && Bus->ToStop() > 40 && !RobotSnapped.Contains(TEXT("bell")))
	{
		RobotSnapped.Add(TEXT("bell"));
		Bus->Bell();
	}

	if (bAtStop && Bus->DoorsOpen())
	{
		DoorClock += D;
		if (DoorClock > 1.6f && !bRideDone)
		{
			bRideDone = true;
			RobotSnapped.Remove(TEXT("bell"));
			const FVector2D O = Bus->StopOffset();
			RideStars = 1 + (FMath::Abs(O.X) < 2.2 && O.Y < 1.5 ? 1 : 0) + (Bus->Bumps == 0 && Bus->RedLights == 0 && Bus->Jerks < 3 ? 1 : 0);
			if (ULLProfile* P = ULLProfile::Get(this))
			{
				FLLStageRecord& R = P->Stage(StageId);
				R.RideStars = FMath::Max(R.RideStars, RideStars);
				P->Save();
			}
			if (ULLAudio* A = ULLAudio::Get(this))
			{
				A->Play(FString::Printf(TEXT("star_%d"), RideStars));
			}
			Toast(RideStars == 3 ? TEXT("Beautifully done. You could balance a kopi on that.") : RideStars == 2 ? TEXT("Nice stop, Captain.") : TEXT("We're here, and that's what counts."), 3.5f);
			EnterStage(StageId);
		}
	}
	else
	{
		DoorClock = 0;
	}
}

void ALLDirector::UpdateTalk(float D)
{
	const FLLLine* L = Line();
	if (!L)
	{
		return;
	}
	LineClock += D;
	const int32 Was = LineShown;
	if (LineShown < L->Say.Len())
	{
		LineShown = FMath::Min(L->Say.Len(), FMath::Max(LineShown, int32(LineClock * 44)));
		if ((BlipClock -= D) <= 0 && LineShown > Was)
		{
			BlipClock = 0.085f;
			float Pitch;
			const FString V = ULLStory::VoiceOf(WithAge(L->By, StageId), Pitch);
			if (FChar::IsAlpha(L->Say[LineShown - 1]))
			{
				if (ULLAudio* A = ULLAudio::Get(this))
				{
					A->Blip(V, Pitch);
				}
			}
		}
		if (LineShown >= L->Say.Len())
		{
			if (ALLPerson* S = Speaker(L->By))
			{
				S->Talk(false);
			}
		}
	}
	if (In.bUse)
	{
		NextLine();
	}
}

void ALLDirector::UpdateWalk(float D)
{
	const ULLWorld* W = ULLWorld::Get(this);
	const FLLStageInfo* S = Stage();
	FVector2D P = LL::ToMap(You->GetActorLocation());
	FVector2D Want = FVector2D::ZeroVector;
	const FVector2D F = LL::DirOf(CamYaw), Right = -LL::LeftOf(F);
	Want = F * In.Move.Y + Right * In.Move.X;
	const float Push = FMath::Min(1.0, Want.Size());
	if (Push > 0.1f)
	{
		Want.Normalize();
		const bool bRun = In.bFast;
		// A brisk captain: the clips play a little faster to match, so the feet don't slide.
		const float Pace = bRun ? 1.55f : 1.6f;
		const float Speed = (bRun ? You->RunSpeed : You->WalkSpeed) * Pace * Push;
		P += Want * Speed * D;
		// Room walls: slide along the back and sides, walk in from the front.
		for (const FLLRoom& R : Rooms)
		{
			const FVector2D O = P - R.Mid, Left = LL::LeftOf(R.Out);
			const double A = FVector2D::DotProduct(O, R.Out), B = FVector2D::DotProduct(O, Left);
			if (FMath::Abs(B) < 3.95 && A > -2.95 && A < 2.55)
			{
				// Step back out of the room: its people have the floor.
				P = R.Mid + R.Out * 2.6 + Left * B;
			}
		}
		W->PushOut(P, 0.4f, W->Ground(P.X, P.Y) + 1);
		if (S && Mode == ELLMode::Walk)
		{
			const FVector2D O = P - S->Anchor;
			if (O.Size() > 26)
			{
				P = S->Anchor + O.GetSafeNormal() * 26;
			}
		}
		const FRotator Turn = FMath::RInterpTo(You->GetActorRotation(), FRotator(0, LL::YawOf(Want), 0), D, 9.f);
		FVector To = LL::ToUE(P, W->Floor(P.X, P.Y));
		To.Z = FMath::FInterpTo(You->GetActorLocation().Z, To.Z, D, 14.f);  // up and down kerbs without a jolt
		You->SetActorLocationAndRotation(To, Turn);
		You->Play(bRun ? TEXT("run") : TEXT("walk"), true, 0.2f, Pace * Push);
		if ((Settle -= D) <= 0)
		{
			Settle = bRun ? 0.27f : 0.40f;
			if (ULLAudio* A = ULLAudio::Get(this))
			{
				A->Play(FString::Printf(TEXT("step_%d"), FMath::RandRange(1, 6)), 0.35f);
			}
		}
	}
	else
	{
		You->Play(TEXT("idle"), true, 0.25f);
	}
	if (!In.Look.IsNearlyZero())
	{
		CamYaw += In.Look.X;
		CamPitch = FMath::Clamp(CamPitch + float(In.Look.Y), -55.f, 22.f);
		CamHold = 1.6f;
	}
	else if ((CamHold -= D) < 0 && Push > 0.1f && FMath::Abs(In.Move.X) > 0.05)
	{
		CamYaw = FMath::FInterpTo(CamYaw, CamYaw + FMath::FindDeltaAngleDegrees(CamYaw, LL::YawOf(Want)), D, 0.9f);
	}
	CamDist = FMath::Clamp(CamDist - In.Zoom * 0.5f, 2.6f, 9.f);

	if (Mode != ELLMode::Walk)
	{
		return;
	}
	NearRoom = INDEX_NONE;
	float Best = 5.6f;
	for (int32 I = 0; I < Rooms.Num(); ++I)
	{
		const float X = FVector2D::Distance(P, Rooms[I].Mid + Rooms[I].Out * 1.5);
		if (X < Best)
		{
			Best = X;
			NearRoom = I;
		}
	}
	if (NearRoom != INDEX_NONE)
	{
		if (In.bUse)
		{
			OpenRoom(NearRoom);
		}
	}
}

void ALLDirector::UpdateLoop(float D)
{
	WeekClock += D;
	const float Span = 1.15f;
	if (WeekClock >= Span)
	{
		WeekClock -= Span;
		Sim.Step();
		if (ULLAudio* A = ULLAudio::Get(this))
		{
			A->Play(TEXT("loop_tick"), 0.5f, 0.9f + 0.03f * Sim.Week);
			A->Layers(true, 1.f + Sim.Week * 0.32f);
		}
		if (Sim.Week == FLLSim::Weeks / 2)
		{
			HalfWay = Sim.Check();
			const ULLStory* S = ULLStory::Get(this);
			KakiSays = S->CheckLines.FindRef(HalfWay.Worst);
			Kaki->PlayOnce(HalfWay.Worst == TEXT("fine") ? TEXT("happy") : TEXT("alert"));
			Go(ELLMode::Check);
		}
		else if (Sim.Done())
		{
			RecordOutcome();
			if (ULLAudio* A = ULLAudio::Get(this))
			{
				A->Layers(true, 2);
				A->Play(Outcome.Stars >= 2 ? TEXT("success") : TEXT("gentle_fail"));
			}
			if (Rooms.IsValidIndex(Room))
			{
				for (const auto& P : Rooms[Room].People)
				{
					if (P.IsValid())
					{
						P->SetFace(Outcome.Stars >= 2 ? ELLFace::Happy : Outcome.Stars == 1 ? ELLFace::Thinking : ELLFace::Worried);
						if (Outcome.Stars == 3)
						{
							P->PlayOnce(TEXT("cheer"));
						}
					}
				}
			}
			KakiSays.Reset();
			Go(ELLMode::Result);
		}
	}
}

void ALLDirector::UpdateExplore(float D)
{
	const ULLWorld* W = ULLWorld::Get(this);
	if (Travel == ELLTravel::Drive)
	{
		Bus->Drive(In.Gas, In.Brake, In.Move.X);
		if (In.bHorn)
		{
			Bus->Horn();
		}
		if (In.bDoor)
		{
			Bus->ToggleDoors();
		}
		if (In.bCamera)
		{
			BusCam = (BusCam + 1) % 3;
			bJump = true;
		}
		Traffic->SetFocus(Bus->MapPos());
		Traffic->SetObstacle(Bus->MapPos(), Bus->MapDir(), true);
		return;
	}
	if (Travel == ELLTravel::Walk)
	{
		UpdateWalk(D);
		Traffic->SetFocus(PlayerPos());
		return;
	}
	if (FlyT >= 0)
	{
		FlyT = FMath::Min(1.f, FlyT + D / FlySpan);
		const float E = EaseInOut(EaseInOut(FlyT));
		const float Hop = float(FVector::Dist2D(FlyFrom, FlyGoal)) * 0.16f;
		DroneAt = FMath::Lerp(FlyFrom, FlyGoal, E) + FVector(0, 0, Hop * FMath::Sin(E * PI));
		const FQuat Q = FQuat::Slerp(FlyTurnFrom.Quaternion(), FlyTurnGoal.Quaternion(), EaseInOut(FMath::Clamp(FlyT * 1.2f, 0.f, 1.f)));
		DroneTurn = Q.Rotator();
		DroneTurn.Roll = 0;
		if (FlyT >= 1 || In.Move.Size() > 0.3)
		{
			FlyT = -1;
			DroneVel = FVector::ZeroVector;
		}
	}
	else
	{
		DroneTurn.Yaw += In.Look.X;
		DroneTurn.Pitch = FMath::Clamp(DroneTurn.Pitch + In.Look.Y, -88.0, 40.0);
		const FVector2D P = LL::ToMap(DroneAt);
		const float High = FMath::Max(8.f, float(DroneAt.Z / 100) - W->Ground(P.X, P.Y));
		const float Speed = FMath::Clamp(High * 0.75f, 9.f, 900.f) * (In.bFast ? 2.6f : 1.f) * 100.f;
		const FVector Fwd = FRotator(0, DroneTurn.Yaw, 0).Vector(), Rt = FRotator(0, DroneTurn.Yaw + 90, 0).Vector();
		const FVector Want = (Fwd * In.Move.Y + Rt * In.Move.X + FVector(0, 0, 0.75) * In.Up + DroneTurn.Vector() * In.Zoom * 6) * Speed;
		DroneVel = FMath::VInterpTo(DroneVel, Want, D, 3.2f);
		DroneAt += DroneVel * D;
	}
	const FVector2D P = LL::ToMap(DroneAt);
	const float Low = FMath::Max(W->Ground(P.X, P.Y) + 2.5f, W->InsideBlock(P) ? W->RoofNear(P, 1) + 2.f : 0.f);
	DroneAt.Z = FMath::Clamp(DroneAt.Z, Low * 100.0, 900000.0);
	DroneAt.X = FMath::Clamp(DroneAt.X, -2900000.0, 3300000.0);
	DroneAt.Y = FMath::Clamp(DroneAt.Y, -1900000.0, 2100000.0);
	Traffic->SetFocus(P);
}

FVector ALLDirector::KakiPlace() const
{
	return You->GetActorLocation() + FRotator(0, You->GetActorRotation().Yaw, 0).RotateVector(FVector(38, -78, 0)) + FVector(0, 0, You->GetTall() * 74);
}

void ALLDirector::UpdateKaki(float D)
{
	KakiClock += D;
	FVector Goal;
	FRotator Turn;
	const bool bSpeaks = Line() && Line()->By == TEXT("kaki");
	if (Rooms.IsValidIndex(Room))
	{
		// A corner of the picture is hers: beside the room while people talk, then next to the board.
		const FLLRoom& R = Rooms[Room];
		const bool bTalk = Mode == ELLMode::Talk;
		Goal = bTalk ? (bSpeaks ? OnScreen(0.27f, 0.42f, 2.6f) : OnScreen(0.06f, 0.36f, 4.4f)) : Mode == ELLMode::Loop || Mode == ELLMode::Check ? OnScreen(0.86f, 0.34f, 3.4f) : OnScreen(0.525f, 0.97f, 3.4f);
		const FVector In3 = LL::ToUE(R.Mid, R.Base + 1.2f);
		Turn = (FMath::Lerp(In3, View.At, bTalk && !bSpeaks ? 0.62 : 0.94) - Goal).Rotation();
	}
	else if (Mode == ELLMode::Talk || Mode == ELLMode::Finale)
	{
		Goal = KakiPlace();
		Turn = bFacingYou ? (FMath::Lerp(You->GetActorLocation() + You->GetActorForwardVector() * 250, View.At, bSpeaks ? 0.9 : 0.5) - Goal).Rotation() : You->GetActorRotation();
	}
	else
	{
		// A little ahead of the captain. She looks back to chat when they stand still.
		const FRotator Y(0, You->GetActorRotation().Yaw, 0);
		Goal = You->GetActorLocation() + Y.RotateVector(FVector(95, 85, 0)) + FVector(0, 0, You->GetTall() * 80);
		Turn = In.Move.Size() > 0.1 ? Y : (FMath::Lerp(You->HeadPosition(), View.At, 0.7) - Goal).Rotation();
	}
	Goal.Z += FMath::Sin(KakiClock * 1.9f) * 4;
	const double Gap = FVector::Dist(KakiAt, Goal);
	KakiAt = Gap > 1500 ? Goal : FMath::VInterpTo(KakiAt, Goal, D, 3.4f);
	const FRotator Face = FMath::RInterpTo(Kaki->GetActorRotation(), FRotator(FMath::Clamp(Turn.Pitch, -18.0, 18.0), Turn.Yaw, 0), D, 5.f);
	Kaki->SetActorLocationAndRotation(KakiAt, Face);
}

void ALLDirector::UpdateCrowd(float D)
{
	const FLLStageInfo* S = Stage();
	if (!S || Chat.Num())
	{
		return;  // everyone waits while people talk
	}
	for (int32 I = 0; I < Crowd.Num(); ++I)
	{
		ALLPerson* P = Crowd[I];
		if (P->IsWalking() || FMath::FRand() > D * 0.16f)
		{
			continue;
		}
		// Stroll to somewhere else on the near side of the plaza.
		const FVector2D From = LL::ToMap(P->GetActorLocation());
		for (int32 Try = 0; Try < 6; ++Try)
		{
			const float A = FMath::FRandRange(-1.25f, 1.25f), R = FMath::FRandRange(9.f, 19.f);
			const FVector2D F = S->Facing;
			const FVector2D To = S->Anchor + FVector2D(F.X * FMath::Cos(A) - F.Y * FMath::Sin(A), F.X * FMath::Sin(A) + F.Y * FMath::Cos(A)) * R;
			const ULLWorld* W = ULLWorld::Get(this);
			bool bClear = FVector2D::Distance(To, S->Anchor + F * 4.6) > 3.5;
			for (int32 K = 1; K <= 6 && bClear; ++K)
			{
				const FVector2D Q = FMath::Lerp(From, To, K / 6.0);
				FLLRoadHit H;
				bClear &= !W->InsideBlock(Q) && !(W->NearestRoad(Q, 1, 8, H) && H.Distance < W->Edges[H.Edge].Width * 0.5f + 0.5f);
			}
			if (bClear)
			{
				P->WalkTo({To});
				break;
			}
		}
	}
}

// ------------------------------------------------------------------ camera

namespace
{
	double Aspect()
	{
		FVector2D Z(16, 9);
		if (GEngine && GEngine->GameViewport)
		{
			GEngine->GameViewport->GetViewportSize(Z);
		}
		return Z.X > 0 && Z.Y > 0 ? Z.X / Z.Y : 16.0 / 9.0;
	}

	/** Head and body, down to a share of their height above the ground (0 for the feet). */
	void AddPerson(TArray<FVector>& Points, const ALLPerson* P, float Low)
	{
		if (P)
		{
			const FVector H = P->HeadPosition(), Foot = P->GetActorLocation();
			Points.Add(H + FVector(0, 0, P->GetTall() * 6));
			Points.Add(FVector(H.X, H.Y, Foot.Z + P->GetTall() * 100 * Low));
		}
	}
}

void ALLDirector::Fit(const TArray<FVector>& Points, const FVector2D& From, float Down, float Fov, const FVector4f& Part, float Nearest, FLLView& Out) const
{
	if (!Points.Num())
	{
		return;
	}
	const FRotator Turn(-Down, LL::YawOf(-From), 0);
	const double Half = FMath::Tan(FMath::DegreesToRadians(Fov * 0.5)), Tall = Half / Aspect();
	// The edges of that part of the picture, as slopes away from the middle of the view.
	const double L = (Part.X * 2 - 1) * Half, R = (Part.Y * 2 - 1) * Half, T = (1 - Part.Z * 2) * Tall, B = (1 - Part.W * 2) * Tall;
	double Right = -1e18, Left = 1e18, Top = -1e18, Low = 1e18, Front = 1e18;
	FVector Mid(0);
	for (const FVector& P : Points)
	{
		const FVector C = Turn.UnrotateVector(P - Points[0]);
		Right = FMath::Max(Right, C.Y - R * C.X);
		Left = FMath::Min(Left, C.Y - L * C.X);
		Top = FMath::Max(Top, C.Z - T * C.X);
		Low = FMath::Min(Low, C.Z - B * C.X);
		Front = FMath::Min(Front, C.X);
		Mid += P / Points.Num();
	}
	const double X = FMath::Min3((Left - Right) / (R - L), (Low - Top) / (T - B), Front - Nearest * 100);
	Out.At = Points[0] + Turn.RotateVector(FVector(X, 0.5 * (Right + R * X + Left + L * X), 0.5 * (Top + T * X + Low + B * X)));
	const FVector2D M = LL::ToMap(Out.At);
	Out.At.Z = FMath::Max(Out.At.Z, (ULLWorld::Get(this)->Floor(M.X, M.Y) + 0.55) * 100);
	Out.Turn = Turn;
	Out.Fov = Fov;
	Out.Focus = float(FVector::Dist(Out.At, Mid) / 100);
}

FVector ALLDirector::OnScreen(float X, float Y, float Metres) const
{
	const double Half = FMath::Tan(FMath::DegreesToRadians(View.Fov * 0.5));
	return View.At + View.Turn.RotateVector(FVector(1, (X * 2 - 1) * Half, (1 - Y * 2) * Half / Aspect()) * Metres * 100);
}

void ALLDirector::Frame(float D)
{
	FLLView V = View;
	const ULLWorld* W = ULLWorld::Get(this);
	const bool bCalm = ULLProfile::Get(this)->Data->bCalmMotion;
	float Ease = 3.2f;
	V.Blur = 0;
	if (Mode == ELLMode::Title)
	{
		const FTitleShot& S = TitleShots[TitleShot % UE_ARRAY_COUNT(TitleShots)];
		const float T = bCalm ? 0.5f : FMath::Clamp(TitleClock / S.Seconds, 0.f, 1.f);
		auto Up = [&](const FVector& P) { return LL::ToUE(P.X, P.Y, P.Z + W->Ground(P.X, P.Y)); };
		V.At = FMath::Lerp(Up(S.A), Up(S.B), T);
		V.Turn = (FMath::Lerp(Up(S.LookA), Up(S.LookB), T) - V.At).Rotation();
		// Leave room on the left for the title.
		V.Turn.Yaw -= 9;
		V.Fov = S.Fov;
		Ease = 100;
	}
	else if (Mode == ELLMode::Ride || (Mode == ELLMode::Explore && Travel == ELLTravel::Drive))
	{
		if (!In.Look.IsNearlyZero())
		{
			CamYaw = FMath::Clamp(CamYaw + float(In.Look.X), -170.f, 170.f);
			CamPitch = FMath::Clamp(CamPitch + float(In.Look.Y), -40.f, 25.f);
			CamHold = 1.8f;
		}
		else if ((CamHold -= D) < 0)
		{
			CamYaw = FMath::FInterpTo(CamYaw, 0, D, 2.f);
			CamPitch = FMath::FInterpTo(CamPitch, 0, D, 2.f);
		}
		const FVector B = Bus->GetActorLocation();
		const FRotator Y(0, Bus->GetActorRotation().Yaw, 0);
		if (BusCam == 2)
		{
			// From the captain's seat, leaning towards the middle so the pillar beside them doesn't fill the view.
			V.At = Bus->Frame->GetComponentTransform().TransformPosition(FVector(478, 42, 205));
			V.Turn = (Bus->Frame->GetComponentQuat() * FQuat(FRotator(-4 + CamPitch, CamYaw - 4, 0))).Rotator();
			V.Fov = 78;
			Ease = 60;
		}
		else
		{
			const float Back = BusCam == 0 ? 1450 : 2900, Up = BusCam == 0 ? 640 : 1900;
			const FRotator R(CamPitch, Y.Yaw + CamYaw, 0);
			const FVector Pivot = B + FVector(0, 0, 300);
			FVector Want = Pivot - R.Vector() * Back + FVector(0, 0, Up - 300);
			// Don't let the camera sit inside a building.
			for (int32 I = 1; I <= 10; ++I)
			{
				const FVector Q = FMath::Lerp(Pivot, Want, I / 10.0);
				const FVector2D M = LL::ToMap(Q);
				if (W->InsideBlock(M) && Q.Z / 100 < W->RoofNear(M, 0.5f) + 0.5f)
				{
					Want = FMath::Lerp(Pivot, Want, FMath::Max(0.25, (I - 1) / 10.0));
					Want.Z += 250;
					break;
				}
			}
			if (BusCam == 0)
			{
				// Duck under footbridges and flyovers.
				const float Level = B.Z / 100;
				Want.Z = FMath::Max(FMath::Min(Want.Z, W->Overhead(LL::ToMap(Want), Level) * 100.0), B.Z + 230);
			}
			V.At = Want;
			V.Turn = (B + FRotator(0, Y.Yaw + CamYaw, 0).Vector() * (BusCam == 0 ? 900 : 1300) + FVector(0, 0, BusCam == 0 ? 210 : 0) - Want).Rotation();
			V.Fov = 62 + FMath::Clamp(Bus->SpeedKmh() / 60.f, 0.f, 1.f) * (bCalm ? 0 : 7);
			Ease = 6;
		}
	}
	else if (Mode == ELLMode::Explore && Travel == ELLTravel::Fly)
	{
		V.At = DroneAt;
		V.Turn = DroneTurn;
		V.Fov = 65;
		Ease = 14;
	}
	else if (Mode == ELLMode::Walk || Mode == ELLMode::Explore)
	{
		const FVector Pivot = You->GetActorLocation() + FVector(0, 0, You->GetTall() * 86);
		const FRotator R(CamPitch, CamYaw, 0);
		const FVector Shoulder = FRotator(0, CamYaw, 0).RotateVector(FVector(0, 55, 18));
		V.At = Pivot + Shoulder - R.Vector() * CamDist * 100;
		const FVector2D M = LL::ToMap(V.At);
		V.At.Z = FMath::Max(V.At.Z, (W->Floor(M.X, M.Y) + 0.5) * 100);
		V.Turn = (Pivot + Shoulder * 0.8 + FVector(0, 0, 4) - V.At).Rotation();
		V.Fov = 60;
		Ease = 9;
	}
	else if (Rooms.IsValidIndex(Room))
	{
		const FLLRoom& R = Rooms[Room];
		const float Sway = bCalm ? 0.f : FMath::Sin(ModeTime * 0.23f) * 2.f;
		auto Aside = [&](float Degrees) { const float A = FMath::DegreesToRadians(Degrees); return R.Out * FMath::Cos(A) - LL::LeftOf(R.Out) * FMath::Sin(A); };
		const ALLPerson* S = Mode == ELLMode::Talk && Line() ? Speaker(Line()->By) : nullptr;
		TArray<FVector> Who;
		for (const auto& P : R.People)
		{
			AddPerson(Who, P.Get(), Mode == ELLMode::Talk ? 0.30f : 0.f);
		}
		if (Mode == ELLMode::Talk)
		{
			// Everyone in the picture, leaning a little towards whoever is speaking.
			const FVector4f Part(0.17f, 0.83f, 0.16f, 0.66f);
			Fit(Who, Aside(9 + Sway), 5, 36, Part, 3.6f, V);
			if (S && S != You && S != Kaki)
			{
				TArray<FVector> One;
				AddPerson(One, S, 0.4f);
				FLLView Near = V;
				Fit(One, Aside(9 + Sway), 5, 36, Part, 3.6f, Near);
				V.At = FMath::Lerp(V.At, Near.At, 0.26);
			}
			V.Blur = 0.4f;
			Ease = 2.4f;
		}
		else if (Mode == ELLMode::Loop || Mode == ELLMode::Check)
		{
			// Above the board along the bottom.
			Fit(Who, Aside(8 + Sway), 7, 40, FVector4f(0.22f, 0.72f, 0.09f, 0.50f), 4.5f, V);
			Ease = 2.6f;
		}
		else
		{
			// To the left of the board.
			Fit(Who, Aside(7 + Sway), 6, 40, FVector4f(0.07f, 0.45f, 0.20f, 0.84f), 5.f, V);
			Ease = 2.6f;
		}
	}
	else if (Stage())
	{
		// A chat on the plaza. Both cameras keep to the same side, so people go on looking the same way when it cuts.
		const FVector2D F = Stage()->Facing, Left = LL::LeftOf(F);
		const float Sway = bCalm ? 0.f : FMath::Sin(ModeTime * 0.21f) * 2.f;
		auto Aside = [&](const FVector2D& Axis, float Degrees) { const float A = FMath::DegreesToRadians(Degrees); return Axis * FMath::Cos(A) + Left * FMath::Sin(A); };
		const FVector4f Part = bGathered && !bFacingYou ? FVector4f(0.10f, 0.90f, 0.14f, 0.70f) : FVector4f(0.2f, 0.8f, 0.15f, 0.66f);
		TArray<FVector> Who;
		if (bFacingYou || !Chat.Num())
		{
			AddPerson(Who, You, 0.42f);
			Who.Add(KakiPlace() + FVector(0, 0, 22));
			const FVector2D Front = LL::DirOf(You->GetActorRotation().Yaw);
			Fit(Who, bGathered ? Front : Aside(-F, 52 + Sway), 3, 34, Part, 2.5f, V);
		}
		else
		{
			for (const auto& P : Chat)
			{
				AddPerson(Who, P.Get(), 0.36f);
			}
			if (bGathered)
			{
				AddPerson(Who, You, 0.36f);
			}
			Fit(Who, Aside(F, 34 + Sway), 5, 36, Part, 2.8f, V);
			if (const ALLPerson* P = Line() ? Speaker(Line()->By) : nullptr)
			{
				TArray<FVector> One;
				AddPerson(One, P, 0.45f);
				FLLView Near = V;
				Fit(One, Aside(F, 34 + Sway), 5, 36, Part, 2.8f, Near);
				V.At = FMath::Lerp(V.At, Near.At, bGathered ? 0.06 : 0.3);  // a big group fills the picture already
			}
		}
		V.Blur = 0.4f;
		Ease = 2.4f;
	}

	if (bJump)
	{
		View = V;
		bJump = false;
	}
	else
	{
		const float K = 1.f - FMath::Exp(-Ease * D);
		View.At = FMath::Lerp(View.At, V.At, double(K));
		View.Turn = FQuat::Slerp(View.Turn.Quaternion(), V.Turn.Quaternion(), K).Rotator();
		View.Fov = FMath::Lerp(View.Fov, V.Fov, K);
		View.Focus = V.Focus;
		View.Blur = FMath::Lerp(View.Blur, V.Blur, K);
	}
	if (ALLSky* Sky = ALLSky::Get(this))
	{
		Sky->SetFocus(View.Focus, View.Blur);
	}
	if (ALLCity* City = ALLCity::Get(this))
	{
		const bool bFollowing = (Mode == ELLMode::Ride || (Mode == ELLMode::Explore && Travel == ELLTravel::Drive)) && BusCam != 2;
		City->MakeWay(Bus->GetActorLocation() + FVector(0, 0, 260), bFollowing ? 5.f : 0.f);
	}
}

// ------------------------------------------------------------------ tests

void ALLDirector::TestSimulation()
{
	// Every scene with the best, the most tempting and the most timid design, 20 times each. Compare with tools/simulate.py.
	float All[3] = {};
	const TArray<FLLOpportunity>& List = ULLStory::Get(this)->Opportunities;
	for (const FLLOpportunity& O : List)
	{
		FString Row;
		for (int32 Style = 0; Style < 3; ++Style)
		{
			FLLEffect E;
			for (const FLLPick& P : O.Picks)
			{
				const int32 G = P.GoodAt();
				int32 Best = G;
				float Worst = Style == 1 ? -1e9f : 1e9f;
				for (int32 I = 0; Style && I < P.Options.Num(); ++I)
				{
					const FLLEffect& F = P.Options[I].Fx;
					const float Harm = -F.Trust + F.Privacy + F.Mirage - F.Learn - F.Calm + FMath::Abs(F.Hours) * 0.05f;
					if (I != G && (Style == 1 ? Harm > Worst : Harm < Worst))
					{
						Worst = Harm;
						Best = I;
					}
				}
				E += P.Options[Best].Fx;
			}
			float Stars = 0, Points = 0, Well = 0;
			for (int32 Seed = 1; Seed <= 20; ++Seed)
			{
				FLLSim S;
				S.Begin(O.Group, E, FLLDials(), O.Goal, Seed * 31);
				while (!S.Done())
				{
					S.Step();
				}
				const FLLResult R = S.Result();
				Stars += R.Stars / 20.f;
				Points += R.Points / 20.f;
				Well += R.Wellbeing / 20.f;
			}
			All[Style] += Stars / List.Num();
			Row += FString::Printf(TEXT("  %.1f stars %+5.1f points %+5.1f wellbeing |"), Stars, Points, Well);
		}
		UE_LOG(LogLLDirector, Display, TEXT("LL sim %s |%s"), *O.Id, *Row);
	}
	UE_LOG(LogLLDirector, Display, TEXT("LL sim average stars: good %.2f, tempting %.2f, timid %.2f"), All[0], All[1], All[2]);
	Quit();
}

// ------------------------------------------------------------------ robot

void ALLDirector::Robot(float D)
{
	// Plays the whole journey through the same commands a person uses, taking pictures on the way.
	RobotClock += D;
	RobotLimit += D;
	RobotPace = FMath::Lerp(RobotPace, float(FApp::GetDeltaTime()), 0.05f);
	In = FLLInput();
	const ULLStory* Story = ULLStory::Get(this);
	TArray<FString> Plan;
	RobotPlan.ParseIntoArray(Plan, TEXT(","));
	const bool bBad = Plan.Contains(TEXT("bad"));
	const bool bDrive = Plan.Contains(TEXT("drive"));
	FString Only;
	for (const FString& P : Plan)
	{
		if (Story->Stage(P))
		{
			Only = P;
		}
	}
	auto Snap = [&](const FString& Name)
	{
		const FString Key = StageId + TEXT("_") + Name;
		if (!RobotSnapped.Contains(Key))
		{
			RobotSnapped.Add(Key);
			ULLHarness::Snap(FString::Printf(TEXT("%02d_%s"), RobotShots++, *Key), true);
			int32 Buttons = 0;
			const FString Blocked = LLUI::OutOfReach(Buttons);
			UE_LOG(LogLLDirector, Display, TEXT("LL robot: %s at %.0fs, %.0f ms a frame (game %.0f, drawing %.0f, card %.0f), %d buttons in reach"), *Key, RobotLimit, 1000 * RobotPace,
				FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), Buttons);
			if (FParse::Param(FCommandLine::Get(), TEXT("LLGpu")))
			{
				GEngine->Exec(GetWorld(), TEXT("ProfileGPU"));
			}
			if (!Blocked.IsEmpty())
			{
				UE_LOG(LogLLDirector, Error, TEXT("LL robot: on %s the mouse can't reach: %s"), *Key, *Blocked);
			}
			return true;
		}
		return false;
	};
	auto Later = [&](float Seconds) { if (RobotClock > Seconds) { RobotClock = 0; return true; } return false; };
	static ELLMode Last = ELLMode::Explore;
	if (Mode != Last)
	{
		Last = Mode;
		RobotClock = 0;
	}
	if (RobotLimit > 3300)
	{
		UE_LOG(LogLLDirector, Error, TEXT("LL robot: ran out of time in mode %d at %s"), int32(Mode), *StageId);
		Quit();
		return;
	}
	if (Middle || FadeNow > 0.02f)
	{
		RobotClock = 0;
		return;
	}
	switch (Mode)
	{
	case ELLMode::Title:
		if (RobotClock > 3.5f && !Snap(TEXT("title")) && RobotClock > 4.5f)
		{
			if (Plan.Contains(TEXT("panels")) && RobotStage < 7)
			{
				static const ELLPanel P[] = {ELLPanel::Guide, ELLPanel::Notebook, ELLPanel::Settings, ELLPanel::Map, ELLPanel::Credits, ELLPanel::Pause};
				if (RobotStage < 6)
				{
					Panel = P[RobotStage];
					if (Later(6.f))
					{
						++RobotStage;
					}
					else if (RobotClock > 5.4f)
					{
						Snap(FString::Printf(TEXT("panel_%d"), RobotStage));
					}
				}
				else
				{
					Panel = ELLPanel::None;
					++RobotStage;
				}
				return;
			}
			if (Plan.Contains(TEXT("explore")))
			{
				StartExplore();
			}
			else if (Story->Stages.Num() && !RobotSnapped.Contains(TEXT("done")))
			{
				if (bDrive)
				{
					RideTo(Only.IsEmpty() ? Story->Stages[0].Id : Only);
				}
				else
				{
					EnterStage(Only.IsEmpty() ? Story->Stages[0].Id : Only);
				}
			}
			else
			{
				UE_LOG(LogLLDirector, Display, TEXT("LL robot: finished, %d pictures, %.0f s"), RobotShots, RobotLimit);
				Quit();
			}
			RobotClock = 0;
		}
		break;
	case ELLMode::Ride:
	{
		const float V = Bus->SpeedKmh() / 3.6f, To = Bus->ToStop();
		float Goal = 11.5f;
		Goal = FMath::Min(Goal, FMath::Sqrt(FMath::Max(0.f, 2 * 1.3f * (To - 0.4f))));
		Goal = FMath::Min(Goal, 11.5f - 7.5f * FMath::Clamp(FMath::Abs(Bus->RouteTurnAhead(22)) * 1.4f, 0.f, 1.f));
		float Dist = 1e9f;
		const ALLCity* City = ALLCity::Get(this);
		const int32 Sig = City ? City->SignalAhead(Bus->MapPos() + Bus->MapDir() * 5.5, Bus->MapDir(), 55, Dist) : -1;
		if (Sig == 0 || (Sig == 1 && Dist > V * 1.2f))
		{
			Goal = FMath::Min(Goal, FMath::Sqrt(FMath::Max(0.f, 2 * 1.8f * (Dist - 2.5f))));
		}
		if (Traffic->CarAhead(Bus->MapPos() + Bus->MapDir() * 6, Bus->MapDir(), 30, Dist))
		{
			Goal = FMath::Min(Goal, FMath::Sqrt(FMath::Max(0.f, 2 * 1.8f * (Dist - 3.5f))));
		}
		In.Gas = V < Goal ? 1 : 0;
		In.Brake = V > Goal + 0.6f ? FMath::Clamp((V - Goal) * 0.5f, 0.1f, 1.f) : 0;
		if (bAtStop && !Bus->DoorsOpen() && Later(1.f))
		{
			In.bDoor = true;
			Snap(TEXT("at_stop"));
		}
		if (ModeTime > 6 && Snap(TEXT("ride_a"))) {}
		else if (ModeTime > 16 && Snap(TEXT("ride_b"))) { BusCam = 1; bJump = true; }
		else if (ModeTime > 20 && Snap(TEXT("ride_c"))) { BusCam = 2; bJump = true; }
		else if (ModeTime > 24 && Snap(TEXT("ride_d"))) { BusCam = 0; bJump = true; }
		if (ModeTime > 260)
		{
			UE_LOG(LogLLDirector, Error, TEXT("LL robot: stuck on the ride to %s, %.0f m short, %.1f m off the route, %d bumps"), *StageId, To, Bus->OffRoute(), Bus->Bumps);
			SkipRide();
		}
		break;
	}
	case ELLMode::Finale:
	case ELLMode::Talk:
		if (LineDone() && RobotClock > 0.5f)
		{
			if (Mode == ELLMode::Finale && LineAt % 6 == 1)
			{
				Snap(FString::Printf(TEXT("finale_%d"), LineAt));
			}
			else if (LineAt == 1)
			{
				Snap(Room == INDEX_NONE ? (After == EThen::Walk ? TEXT("arrive") : TEXT("leave")) : FString::Printf(TEXT("talk_%d"), Room));
			}
			if (RobotClock > 0.9f)
			{
				NextLine();
				RobotClock = 0;
			}
		}
		else if (!LineDone())
		{
			RobotClock = 0;
		}
		break;
	case ELLMode::Walk:
		if (RobotClock < 1.2f)
		{
			In.Move = FVector2D(0, 1);
		}
		else if (RobotClock > 1.6f)
		{
			Snap(TEXT("walk"));
			if (RobotClock > 2.4f)
			{
				const int32 Done = RoomsDone();
				if (Done < Rooms.Num() && (!Plan.Contains(TEXT("quick")) || Done == 0))
				{
					OpenRoom(Done);
				}
				else
				{
					LeaveStage();
				}
				RobotClock = 0;
			}
		}
		break;
	case ELLMode::Notice:
		if (NoticePick == INDEX_NONE)
		{
			if (RobotClock > 1.4f)
			{
				Snap(FString::Printf(TEXT("notice_%d"), Room));
				if (RobotClock > 2.f)
				{
					const int32 G = What()->Notice.GoodAt();
					ChooseNotice(bBad ? (G + 1) % 3 : G);
					RobotClock = 0;
				}
			}
		}
		else if (Later(1.4f))
		{
			AfterNotice();
		}
		break;
	case ELLMode::Design:
		if (Picks[Slot] == INDEX_NONE || (Attempts && RobotClock < 0.1f))
		{
			if (RobotClock > 1.3f)
			{
				const int32 G = What()->Picks[Slot].GoodAt();
				int32 Pick = G;
				if (bBad)
				{
					float Worst = 1e9f;
					for (int32 I = 0; I < 3; ++I)
					{
						const FLLEffect& F = What()->Picks[Slot].Options[I].Fx;
						const float Q = F.Trust + F.Learn - F.Privacy - F.Mirage + F.Human;
						if (I != G && Q < Worst)
						{
							Worst = Q;
							Pick = I;
						}
					}
				}
				ChoosePick(Slot, Pick);
				RobotClock = 0;
			}
		}
		else if (RobotClock > 0.7f)
		{
			Snap(FString::Printf(TEXT("design_%d_%d"), Room, Slot));
			if (RobotClock > 1.2f)
			{
				PickDone();
				RobotClock = 0;
			}
		}
		break;
	case ELLMode::Dials:
		if (RobotClock > 1.2f)
		{
			Snap(FString::Printf(TEXT("dials_%d"), Room));
			if (RobotClock > 1.8f)
			{
				RunLoop();
			}
		}
		break;
	case ELLMode::Loop:
		if (Sim.Week == 3 || Sim.Week == 8)
		{
			Snap(FString::Printf(TEXT("loop_%d_%d"), Room, Sim.Week));
		}
		break;
	case ELLMode::Check:
		if (RobotClock > 1.3f)
		{
			Snap(FString::Printf(TEXT("check_%d"), Room));
			if (RobotClock > 2.f)
			{
				AdjustLoop(!bBad);
			}
		}
		break;
	case ELLMode::Result:
		if (RobotClock > 2.6f)
		{
			if (Snap(FString::Printf(TEXT("result_%d"), Room)))
			{
				UE_LOG(LogLLDirector, Display, TEXT("LL result %s: %d stars, learning %+.2f SD (%+.1f points), %+.1f h, wellbeing %+.1f, trust %.2f, gap %+.1f, half-way %s"), *What()->Id, Outcome.Stars, Outcome.Learning, Outcome.Points, Outcome.Hours, Outcome.Wellbeing, Outcome.Trust, Outcome.Gap, *HalfWay.Worst);
			}
			if (RobotClock > 3.2f)
			{
				CloseLoop();
			}
		}
		break;
	case ELLMode::Recall:
		if (RecallPick == INDEX_NONE)
		{
			if (Later(1.6f))
			{
				Snap(TEXT("recall"));
				AnswerRecall(Stage()->Recall.GoodAt());
			}
		}
		else if (Later(1.4f))
		{
			AfterRecall();
		}
		break;
	case ELLMode::Stamp:
		if (RobotClock > 2.4f)
		{
			Snap(TEXT("stamp"));
			if (RobotClock > 3.2f)
			{
				RobotClock = 0;
				if (!Only.IsEmpty() && !Plan.Contains(TEXT("finale")))
				{
					RobotSnapped.Add(TEXT("done"));
					GoTitle();
				}
				else if (bDrive || Story->StageIndex(StageId) + 1 >= Story->Stages.Num())
				{
					RobotSnapped.Add(Story->StageIndex(StageId) + 1 >= Story->Stages.Num() ? TEXT("done") : TEXT("going"));
					AfterStamp();
				}
				else
				{
					EnterStage(Story->Stages[Story->StageIndex(StageId) + 1].Id);
				}
			}
		}
		break;
	case ELLMode::Explore:
	{
		static const TPair<FVector2D, const TCHAR*> Go[] = {{FVector2D(-16763, -2591), TEXT("hive")}, {FVector2D(10986, -2366), TEXT("poly")}, {FVector2D(2585, 1236), TEXT("ite")}, {FVector2D(8200, 4300), TEXT("punggol")}};
		if (RobotStage < 10)
		{
			RobotStage = 10;
		}
		const int32 K = RobotStage - 10;
		if (K < UE_ARRAY_COUNT(Go))
		{
			if (FlyT < 0 && Later(1.5f))
			{
				if (RobotSnapped.Contains(FString::Printf(TEXT("go%d"), K)))
				{
					Snap(Go[K].Value);
					++RobotStage;
				}
				else
				{
					RobotSnapped.Add(FString::Printf(TEXT("go%d"), K));
					FlyTo(Go[K].Key);
				}
			}
		}
		else if (K == UE_ARRAY_COUNT(Go))
		{
			SetTravel(ELLTravel::Drive);
			In.Gas = 1;
			if (Later(5))
			{
				Snap(TEXT("drive"));
				++RobotStage;
			}
		}
		else if (K == UE_ARRAY_COUNT(Go) + 1)
		{
			SetTravel(ELLTravel::Walk);
			In.Move = FVector2D(0, 1);
			if (Later(4))
			{
				Snap(TEXT("walk"));
				++RobotStage;
			}
		}
		else if (Later(1.f))
		{
			RobotSnapped.Add(TEXT("done"));
			RobotPlan = TEXT("end");
			GoTitle();
		}
		break;
	}
	}
}

void ALLDirector::Press(const FKey& Key, bool bDown)
{
	const uint32 *Code = nullptr, *Letter = nullptr;
	FInputKeyManager::Get().GetCodesFromKey(Key, Code, Letter);
	const FKeyEvent E(Key, FModifierKeysState(), 0, false, Letter ? *Letter : 0, Code ? *Code : 0);
	bDown ? FSlateApplication::Get().ProcessKeyDownEvent(E) : FSlateApplication::Get().ProcessKeyUpEvent(E);
}

void ALLDirector::RobotKeys(float D)
{
	// Plays one stop with key presses that arrive the way the keyboard's do. Shows that the keys work, and that the game has the keyboard from the start.
	RobotClock += D;
	RobotLimit += D;
	static ELLMode Last = ELLMode::Explore;
	if (RobotTap.IsValid())
	{
		Press(RobotTap, false);
		RobotTap = FKey();
		return;
	}
	auto Check = [&](bool bGood, const TCHAR* What)
	{
		if (bGood)
		{
			UE_LOG(LogLLDirector, Display, TEXT("LL keys: yes, %s"), What);
		}
		else
		{
			UE_LOG(LogLLDirector, Error, TEXT("LL keys: NO, %s"), What);
		}
		++RobotStage;
		RobotClock = 0;
	};
	auto Hold = [&](const FKey& K) { if (RobotHold != K) { if (RobotHold.IsValid()) { Press(RobotHold, false); } RobotHold = K; if (K.IsValid()) { Press(K, true); } } };
	auto Tap = [&](const FKey& K, float After = 1.f)
	{
		if (RobotClock < After)
		{
			return false;
		}
		RobotClock = 0;
		Press(K, true);
		RobotTap = K;
		return true;
	};
	auto Step = [&](int32 At, const FKey& K) { if (RobotStage == At && Tap(K)) { ++RobotStage; } };
	auto Number = [&](int32 I) { return I == 0 ? EKeys::One : I == 1 ? EKeys::Two : EKeys::Three; };
	if (Mode != Last)
	{
		UE_LOG(LogLLDirector, Display, TEXT("LL keys: from screen %d to %d at %.0fs"), int32(Last), int32(Mode), RobotLimit);
		Last = Mode;
		RobotClock = 0;
		Hold(FKey());
	}
	if (RobotLimit > 240)
	{
		UE_LOG(LogLLDirector, Error, TEXT("LL keys: NO, stuck on screen %d, step %d"), int32(Mode), RobotStage);
		Quit();
		return;
	}
	if (Middle || FadeNow > 0.02f)
	{
		RobotClock = 0;
		return;
	}
	const ULLStory* Story = ULLStory::Get(this);
	switch (Mode)
	{
	case ELLMode::Title:
		Step(0, EKeys::M);
		if (RobotStage == 1 && RobotClock > 1) { Check(Panel == ELLPanel::Map, TEXT("M opens the map")); }
		Step(2, EKeys::Escape);
		if (RobotStage == 3 && RobotClock > 1) { Check(Panel == ELLPanel::None, TEXT("Esc closes it")); }
		Step(4, EKeys::Enter);
		break;
	case ELLMode::Ride:
		RobotStage = FMath::Max(RobotStage, 10);
		if (RobotStage == 10)
		{
			Hold(EKeys::W);
			if (RobotClock > 6) { Check(Bus->SpeedKmh() > 12, TEXT("W drives")); }
		}
		if (RobotStage == 11)
		{
			Hold(EKeys::S);
			if (RobotClock > 2.5f) { Check(Bus->SpeedKmh() < 12, TEXT("S brakes")); Hold(FKey()); }
		}
		Step(12, EKeys::C);
		if (RobotStage == 13 && RobotClock > 0.5f) { Check(BusCam == 1, TEXT("C changes the view")); }
		Step(14, EKeys::K);
		break;
	case ELLMode::Talk:
	case ELLMode::Finale:
		if (RobotStage < 20)
		{
			RobotStage = 20;
			Check(true, TEXT("K skips the drive"));
		}
		Tap(EKeys::SpaceBar, 0.5f);
		break;
	case ELLMode::Walk:
		RobotStage = FMath::Max(RobotStage, 30);
		if (RobotStage == 30)
		{
			Hold(EKeys::W);
			if (NearRoom != INDEX_NONE || RobotClock > 14) { Check(NearRoom != INDEX_NONE, TEXT("W walks up to a room")); Hold(FKey()); }
		}
		Step(31, EKeys::E);
		if (RobotStage > 31 && RoomsDone() > 0) { Tap(EKeys::B, 1.5f); }
		break;
	case ELLMode::Notice: Tap(NoticePick == INDEX_NONE ? Number(What()->Notice.GoodAt()) : EKeys::Enter); break;
	case ELLMode::Design: Tap(Picks[Slot] == INDEX_NONE ? Number(What()->Picks[Slot].GoodAt()) : EKeys::Enter); break;
	case ELLMode::Dials:
	case ELLMode::Check: Tap(EKeys::Enter); break;
	case ELLMode::Result: Tap(EKeys::Enter, 3.f); break;
	case ELLMode::Recall: Tap(RecallPick == INDEX_NONE ? Number(Story->Stage(StageId)->Recall.GoodAt()) : EKeys::Enter); break;
	case ELLMode::Stamp:
		RobotStage = FMath::Max(RobotStage, 40);
		Step(40, EKeys::Escape);
		if (RobotStage == 41 && RobotClock > 1) { Check(Panel == ELLPanel::Pause, TEXT("Esc opens the menu")); }
		Step(42, EKeys::Escape);
		if (RobotStage == 43 && RobotClock > 1)
		{
			Check(Panel == ELLPanel::None, TEXT("one whole stop, played with the keyboard alone"));
			Quit();
		}
		break;
	default: break;
	}
}

// ------------------------------------------------------------------ camera and controls

ALLCamera::ALLCamera()
{
	bUseClientSideCameraUpdates = false;
}

void ALLCamera::UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime)
{
	Super::UpdateViewTarget(OutVT, DeltaTime);
	if (ULLHarness::IsShooting())
	{
		return;
	}
	if (const ALLDirector* D = ALLDirector::Get(this))
	{
		OutVT.POV.Location = D->View.At;
		OutVT.POV.Rotation = D->View.Turn;
		OutVT.POV.FOV = D->View.Fov;
	}
}

ALLController::ALLController()
{
	PlayerCameraManagerClass = ALLCamera::StaticClass();
	bShowMouseCursor = true;
	bEnableClickEvents = false;
}

void ALLController::BeginPlay()
{
	Super::BeginPlay();
	FInputModeGameAndUI M;
	M.SetHideCursorDuringCapture(false);
	M.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	SetInputMode(M);
}

void ALLController::PlayerTick(float Delta)
{
	Super::PlayerTick(Delta);
	ALLDirector* D = ALLDirector::Get(this);
	if (!D || (!D->RobotPlan.IsEmpty() && D->RobotPlan != TEXT("keys")) || ULLHarness::IsShooting())
	{
		return;
	}
	auto Down = [&](const FKey& K) { return IsInputKeyDown(K); };
	auto Hit = [&](const FKey& K) { return WasInputKeyJustPressed(K); };
	auto Axis = [&](const FKey& K, float Dead = 0.18f) { const float V = GetInputAnalogKeyState(K); return FMath::Abs(V) > Dead ? V : 0.f; };
	FLLInput I;
	if (D->Panel == ELLPanel::None)
	{
		I.Move.X = (Down(EKeys::D) || Down(EKeys::Right) ? 1 : 0) - (Down(EKeys::A) || Down(EKeys::Left) ? 1 : 0) + Axis(EKeys::Gamepad_LeftX);
		I.Move.Y = (Down(EKeys::W) || Down(EKeys::Up) ? 1 : 0) - (Down(EKeys::S) || Down(EKeys::Down) ? 1 : 0) + Axis(EKeys::Gamepad_LeftY);
		I.Move.X = FMath::Clamp(I.Move.X, -1.0, 1.0);
		I.Move.Y = FMath::Clamp(I.Move.Y, -1.0, 1.0);
		I.Up = (Down(EKeys::E) ? 1 : 0) - (Down(EKeys::Q) ? 1 : 0) + Axis(EKeys::Gamepad_RightTriggerAxis) - Axis(EKeys::Gamepad_LeftTriggerAxis);
		I.Gas = FMath::Clamp(FMath::Max(float(I.Move.Y > 0.3 && !Down(EKeys::Gamepad_LeftX) ? (Down(EKeys::W) || Down(EKeys::Up)) : 0), Axis(EKeys::Gamepad_RightTriggerAxis)), 0.f, 1.f);
		I.Brake = FMath::Clamp(FMath::Max(float(Down(EKeys::S) || Down(EKeys::Down) || (Down(EKeys::SpaceBar) && D->Mode == ELLMode::Explore)), Axis(EKeys::Gamepad_LeftTriggerAxis)), 0.f, 1.f);
		if (Down(EKeys::RightMouseButton) || Down(EKeys::LeftMouseButton))
		{
			float X = 0, Y = 0;
			GetInputMouseDelta(X, Y);
			I.Look = FVector2D(X * 2.2, Y * 2.0);
		}
		I.Look += FVector2D(Axis(EKeys::Gamepad_RightX), Axis(EKeys::Gamepad_RightY)) * 120.0 * Delta;
		I.Zoom = (Hit(EKeys::MouseScrollUp) ? 1 : 0) - (Hit(EKeys::MouseScrollDown) ? 1 : 0);
		I.bUse = Hit(EKeys::E) || Hit(EKeys::Enter) || Hit(EKeys::SpaceBar) || Hit(EKeys::Gamepad_FaceButton_Bottom);
		I.bDoor = Hit(EKeys::F) || Hit(EKeys::Gamepad_FaceButton_Left);
		I.bHorn = Hit(EKeys::H) || Hit(EKeys::Gamepad_LeftThumbstick);
		I.bCamera = Hit(EKeys::C) || Hit(EKeys::Gamepad_FaceButton_Top);
		I.bFast = Down(EKeys::LeftShift) || Down(EKeys::Gamepad_LeftShoulder);
	}
	D->In = I;
	if (D->Panel == ELLPanel::None && D->FadeNow < 0.3f)
	{
		// Every choice can be made without a mouse: 1, 2, 3 to pick, Enter to go on.
		const int32 N = Hit(EKeys::One) || Hit(EKeys::NumPadOne) || Hit(EKeys::Gamepad_FaceButton_Left) ? 0 : Hit(EKeys::Two) || Hit(EKeys::NumPadTwo) || Hit(EKeys::Gamepad_FaceButton_Top) ? 1 : Hit(EKeys::Three) || Hit(EKeys::NumPadThree) || Hit(EKeys::Gamepad_FaceButton_Right) ? 2 : INDEX_NONE;
		const bool bGo = Hit(EKeys::Enter) || Hit(EKeys::Gamepad_FaceButton_Bottom);
		switch (D->Mode)
		{
		case ELLMode::Title: if (bGo) { D->ContinueJourney(); } break;
		case ELLMode::Ride: if (Hit(EKeys::K) || Hit(EKeys::Gamepad_FaceButton_Right)) { D->SkipRide(); } break;
		case ELLMode::Talk:
		case ELLMode::Finale: if (Hit(EKeys::K) || Hit(EKeys::Gamepad_FaceButton_Right)) { D->SkipTalk(); } break;
		case ELLMode::Walk: if (Hit(EKeys::B) || Hit(EKeys::Gamepad_FaceButton_Top)) { D->LeaveStage(); } break;
		case ELLMode::Notice: if (N != INDEX_NONE) { D->ChooseNotice(N); } else if (bGo) { D->AfterNotice(); } break;
		case ELLMode::Design: if (N != INDEX_NONE) { D->ChoosePick(D->Slot, N); } else if (bGo) { D->PickDone(); } break;
		case ELLMode::Dials: if (bGo) { D->RunLoop(); } break;
		case ELLMode::Check: if (bGo) { D->AdjustLoop(true); } break;
		case ELLMode::Result: if (Hit(EKeys::R) && D->Outcome.Stars < 3) { D->RetryLoop(); } else if (bGo) { D->CloseLoop(); } break;
		case ELLMode::Recall: if (N != INDEX_NONE) { D->AnswerRecall(N); } else if (bGo) { D->AfterRecall(); } break;
		case ELLMode::Stamp: if (bGo) { D->AfterStamp(); } break;
		case ELLMode::Explore: if (N != INDEX_NONE && !Hit(EKeys::Gamepad_FaceButton_Left) && !Hit(EKeys::Gamepad_FaceButton_Top)) { D->SetTravel(ELLTravel(N)); } break;
		default: break;
		}
	}
	if (Hit(EKeys::M) || Hit(EKeys::Gamepad_Special_Left))
	{
		D->Open(D->Panel == ELLPanel::Map ? ELLPanel::None : ELLPanel::Map);
	}
	if (Hit(EKeys::Escape) || Hit(EKeys::P) || Hit(EKeys::Gamepad_Special_Right) || (D->Panel != ELLPanel::None && Hit(EKeys::Gamepad_FaceButton_Right)))
	{
		D->Open(D->Panel != ELLPanel::None ? ELLPanel::None : D->Mode == ELLMode::Title ? ELLPanel::None : ELLPanel::Pause);
	}
}
