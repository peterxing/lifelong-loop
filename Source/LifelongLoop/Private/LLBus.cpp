#include "LLBus.h"

#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "LLAudio.h"
#include "LLCity.h"
#include "LLPerson.h"
#include "LLProfile.h"
#include "LLSky.h"
#include "LLWorld.h"

ALLBus::ALLBus()
{
	PrimaryActorTick.bCanEverTick = true;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Frame = CreateDefaultSubobject<USceneComponent>(TEXT("Frame"));
	Frame->SetupAttachment(Root);
	Shell = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Shell"));
	Shell->SetupAttachment(Frame);
	Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Shell->SetRelativeRotation(FRotator(0, -90, 0));  // the model faces +Y; the bus drives along +X
}

void ALLBus::BeginPlay()
{
	Super::BeginPlay();
	BuildParts();
	// From high up on the front and tilted down: real headlights graze the road so flatly that they'd dazzle everything else first.
	for (float Y : {-75.f, 75.f})
	{
		USpotLightComponent* L = NewObject<USpotLightComponent>(this);
		L->SetupAttachment(Frame);
		L->SetRelativeLocationAndRotation(FVector(610, Y, 290), FRotator(-15, Y * 0.05f, 0));
		L->SetIntensityUnits(ELightUnits::Unitless);
		L->SetIntensity(0);
		L->SetAttenuationRadius(5200);
		L->SetOuterConeAngle(38);
		L->SetInnerConeAngle(10);
		L->SetLightColor(FLinearColor(1.f, 0.94f, 0.82f));
		L->SetCastShadows(false);
		L->RegisterComponent();
		Beams.Add(L);
	}
	Cabin = NewObject<UPointLightComponent>(this);
	Cabin->SetupAttachment(Frame);
	Cabin->SetRelativeLocation(FVector(0, 0, 235));
	Cabin->SetIntensityUnits(ELightUnits::Unitless);
	Cabin->SetIntensity(0);
	Cabin->SetAttenuationRadius(900);
	Cabin->SetLightColor(FLinearColor(1.f, 0.86f, 0.66f));
	Cabin->SetCastShadows(false);
	Cabin->RegisterComponent();
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		EngineIdle = A->Loop(TEXT("engine_idle_loop"), Root);
		EngineRun = A->Loop(TEXT("engine_run_loop"), Root);
		Ticking = A->Loop(TEXT("indicator_loop"), Root);
	}
}

void ALLBus::BuildParts()
{
	UStaticMesh* Main = ALLCity::Kit(TEXT("vehicles"), TEXT("LoopBus"));
	if (!Main)
	{
		// A plain stand-in until the model is there.
		Shell->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Shell->SetRelativeScale3D(FVector(2.55, 12, 4));
		Shell->SetRelativeLocation(FVector(0, 0, 230));
		return;
	}
	Shell->SetStaticMesh(Main);
	TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("Data/parts.json"));
	const TSharedPtr<FJsonObject>* Book = nullptr;
	const TSharedPtr<FJsonObject>* Me = nullptr;
	const TSharedPtr<FJsonObject>* List = nullptr;
	if (!V.IsValid() || !V->TryGetObject(Book) || !(*Book)->TryGetObjectField(TEXT("SM_LoopBus"), Me) || !(*Me)->TryGetObjectField(TEXT("parts"), List))
	{
		return;
	}
	for (const auto& P : (*List)->Values)
	{
		const FString Name(P.Key);
		const TArray<TSharedPtr<FJsonValue>>& A = P.Value->AsArray();
		// Blender metres -> the shell's own space (x, -y, z) in centimetres.
		const FVector At(A[0]->AsNumber() * 100, -A[1]->AsNumber() * 100, A[2]->AsNumber() * 100);
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetupAttachment(Shell);
		C->SetStaticMesh(ALLCity::Kit(TEXT("vehicles"), TEXT("LoopBus__") + Name));
		C->SetRelativeLocation(At);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->RegisterComponent();
		Parts.Add(Name, C);
		PartAt.Add(Name, At);
	}
	// In the shell's space the bus points along +Y.
	if (PartAt.Contains(TEXT("wheel_fl")) && PartAt.Contains(TEXT("wheel_rl")))
	{
		FrontAxle = PartAt[TEXT("wheel_fl")].Y / 100.f;
		RearAxle = PartAt[TEXT("wheel_rl")].Y / 100.f;
	}
	if (PartAt.Contains(TEXT("door_front")))
	{
		DoorX = PartAt[TEXT("door_front")].Y / 100.f;
	}
	for (const TCHAR* N : {TEXT("display_front"), TEXT("display_side"), TEXT("display_rear")})
	{
		if (!PartAt.Contains(N))
		{
			continue;
		}
		UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
		T->SetupAttachment(Shell);
		const bool bFront = FCString::Strcmp(N, TEXT("display_front")) == 0, bSide = FCString::Strcmp(N, TEXT("display_side")) == 0;
		const FBoxSphereBounds B = Parts[N]->GetStaticMesh() ? Parts[N]->GetStaticMesh()->GetBounds() : FBoxSphereBounds(FVector::ZeroVector, FVector(50, 5, 15), 50);
		const FVector Mid = PartAt[N] + B.Origin;
		const float High = B.BoxExtent.Z * 2;
		T->SetRelativeLocation(Mid + (bFront ? FVector(0, B.BoxExtent.Y + 1.2f, 0) : bSide ? FVector(-(B.BoxExtent.X + 1.2f), 0, 0) : FVector(0, -(B.BoxExtent.Y + 1.2f), 0)));
		T->SetRelativeRotation(FRotator(0, bFront ? 90 : bSide ? 180 : -90, 0));
		T->SetHorizontalAlignment(EHTA_Center);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetWorldSize(High * (bFront ? 0.72f : 0.62f));
		T->SetTextRenderColor(FColor(255, 190, 70));
		T->SetCastShadow(false);
		T->RegisterComponent();
		Signs.Add(T);
	}
	SetDisplay(TEXT("LL  Lifelong Loop"));
}

void ALLBus::SetDisplay(const FString& Text)
{
	for (int32 I = 0; I < Signs.Num(); ++I)
	{
		Signs[I]->SetText(FText::FromString(I == 0 ? Text : FString(TEXT("LL"))));
	}
}

void ALLBus::SeatCaptain(const FString& Id)
{
	if (Captain && Captain->GetId() == Id)
	{
		return;
	}
	if (Captain)
	{
		Captain->Destroy();
	}
	Captain = GetWorld()->SpawnActor<ALLPerson>();
	Captain->Setup(Id);
	Captain->AttachToComponent(Frame, FAttachmentTransformRules::KeepRelativeTransform);
	const FVector* Seat = PartAt.Find(TEXT("seat_driver"));
	Captain->SetActorRelativeLocation(Seat ? FVector(Seat->Y, -Seat->X, Seat->Z) : FVector(455, 68, 62));
	Captain->SetActorRelativeRotation(FRotator::ZeroRotator);
	Captain->Play(Captain->HasClip(TEXT("drive_idle")) ? TEXT("drive_idle") : TEXT("sit_idle"));
}

void ALLBus::Place(const FVector2D& P, const FVector2D& Dir)
{
	Pos = P;
	Heading = FMath::Atan2(Dir.Y, Dir.X);
	Speed = Wheel = Accel = Lean = 0;
	const ULLWorld* W = ULLWorld::Get(this);
	Height = W ? W->Ground(P.X, P.Y) : 0;
	Door = DoorGoal = 0;
	Bumps = Jerks = RedLights = 0;
	bPlaced = true;
	Follow();
}

void ALLBus::SetRoute(const TArray<FVector2D>& Points, const FLLStopInfo* Target)
{
	Route = Points;
	Near = 0;
	bHasStop = Target != nullptr;
	if (Target)
	{
		StopPos = Target->Pos;
		StopDir = Target->Dir;
		StopHalf = Target->Half;
	}
	Remaining = 0;
	for (int32 I = 0; I + 1 < Route.Num(); ++I)
	{
		Remaining += FVector2D::Distance(Route[I], Route[I + 1]);
	}
}

FVector2D ALLBus::StopOffset() const
{
	const FVector2D DoorAt = Pos + LL_Dir() * DoorX;
	const FVector2D Pole = StopPos + StopDir * 4.5;
	const FVector2D D = DoorAt - Pole;
	const float Side = FVector2D::DotProduct(Pos - StopPos, LL::LeftOf(StopDir));
	return FVector2D(FVector2D::DotProduct(D, StopDir), StopHalf - (Side + 1.28f));
}

bool ALLBus::InTheBox() const
{
	if (!bHasStop || FVector2D::Distance(Pos, StopPos) > 25)
	{
		return false;
	}
	const FVector2D O = StopOffset();
	return FMath::Abs(O.X) < 4.5 && O.Y < 2.6 && O.Y > -1.0;
}

float ALLBus::RouteTurnAhead(float Look) const
{
	if (Route.Num() < 3)
	{
		return 0;
	}
	float S = 0;
	int32 I = Near;
	while (I + 1 < Route.Num() && S < Look)
	{
		S += FVector2D::Distance(Route[I], Route[I + 1]);
		++I;
	}
	const FVector2D A = LL_Dir(), B = (Route[FMath::Min(I + 1, Route.Num() - 1)] - Route[FMath::Max(0, I - 1)]).GetSafeNormal();
	return FMath::Asin(FMath::Clamp(A.X * B.Y - A.Y * B.X, -1.0, 1.0));
}

void ALLBus::ToggleDoors()
{
	if (FMath::Abs(Speed) > 0.4f)
	{
		return;
	}
	DoorGoal = DoorGoal > 0.5f ? 0.f : 1.f;
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(DoorGoal > 0.5f ? TEXT("door_open") : TEXT("door_close"));
	}
}

void ALLBus::Horn()
{
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("horn"));
	}
}

void ALLBus::Bell()
{
	if (ULLAudio* A = ULLAudio::Get(this))
	{
		A->Play(TEXT("bell_bus"));
	}
}

void ALLBus::Step(float H)
{
	const ULLWorld* W = ULLWorld::Get(this);
	const bool bHold = DoorGoal > 0.5f || Door > 0.05f || bLocked;
	const float Gas = bHold ? 0.f : Throttle, Stop = bHold ? 1.f : Brake;

	// Follow the route: find the nearest point ahead, then how far we are off it.
	float Help = 0;
	if (Route.Num() > 1)
	{
		const FVector2D Mid = Pos + LL_Dir() * RearAxle;
		while (Near + 1 < Route.Num() - 1 && FVector2D::DistSquared(Route[Near + 1], Mid) <= FVector2D::DistSquared(Route[Near], Mid))
		{
			++Near;
		}
		const FVector2D RD = (Route[FMath::Min(Near + 1, Route.Num() - 1)] - Route[FMath::Max(0, Near - 1)]).GetSafeNormal();
		Off = FMath::Abs(FVector2D::DotProduct(Mid - Route[Near], LL::LeftOf(RD)));
		const float Look = 6.5f + FMath::Abs(Speed) * 0.85f;
		float S = 0;
		int32 I = Near;
		while (I + 1 < Route.Num() && S < Look)
		{
			S += FVector2D::Distance(Route[I], Route[I + 1]);
			++I;
		}
		FVector2D Aim = Route[I];
		if (I + 1 == Route.Num() && S < Look)
		{
			Aim += RD * (Look - S);
		}
		const FVector2D To = Aim - Mid;
		const FVector2D F = LL_Dir();
		const float Alpha = FMath::Atan2(F.X * To.Y - F.Y * To.X, FVector2D::DotProduct(F, To));
		Help = FMath::Atan2(2.f * (FrontAxle - RearAxle) * FMath::Sin(Alpha), FMath::Max(4.f, float(To.Size())));
		Remaining = 0;
		for (int32 K = Near; K + 1 < Route.Num(); ++K)
		{
			Remaining += FVector2D::Distance(Route[K], Route[K + 1]);
		}
		Remaining -= FVector2D::DotProduct(Pos - Route[Near], RD);
	}

	const float MaxWheel = FMath::DegreesToRadians(FMath::Lerp(40.f, 9.f, FMath::Clamp(FMath::Abs(Speed) / 16.f, 0.f, 1.f)));
	float Want = -Steer * MaxWheel;  // left is positive in map space
	if (bSteerHelp && Speed > -0.2f)
	{
		Want = FMath::Clamp(Help * (1.f - 0.65f * FMath::Abs(Steer)) + Want * 0.75f, -FMath::DegreesToRadians(42.f), FMath::DegreesToRadians(42.f));
	}
	Wheel = FMath::FInterpTo(Wheel, Want, H, 5.5f);

	// Push and brake like something heavy.
	const float Before = Speed;
	float A = Gas * 2.3f * (1.f - FMath::Square(FMath::Clamp(Speed / TopSpeed, 0.f, 1.f)));
	if (Stop > 0)
	{
		if (Speed > 0.05f)
		{
			A -= Stop * 4.6f;
		}
		else if (!bHold && Stop > 0.2f)
		{
			A -= Stop * 1.2f * (1.f - FMath::Clamp(-Speed / 3.f, 0.f, 1.f));  // reverse, gently
		}
	}
	A -= FMath::Sign(Speed) * (0.10f + 0.05f * FMath::Abs(Speed)) * (Gas > 0 ? 0.35f : 1.f);
	Speed += A * H;
	if (bHold && Before > 0 && Speed < 0)
	{
		Speed = 0;
	}
	if (Gas <= 0 && Stop <= 0.2f && FMath::Abs(Speed) < 0.06f)
	{
		Speed = 0;
	}
	FLLRoadHit Road;
	const bool bRoad = W && W->NearestRoad(Pos, 1, 24, Road);
	if (!bRoad || Road.Distance > W->Edges[Road.Edge].Width * 0.5f + 1.6f)
	{
		Speed = FMath::Clamp(Speed, -2.f, FMath::Max(5.f, Speed - 6.f * H));  // off the road: grass and kerbs are slow
	}

	// Bicycle model about the rear axle.
	FVector2D Rear = Pos + LL_Dir() * RearAxle;
	Rear += LL_Dir() * Speed * H;
	Heading += Speed / (FrontAxle - RearAxle) * FMath::Tan(Wheel) * H;
	Pos = Rear - LL_Dir() * RearAxle;
	Lean = FMath::FInterpTo(Lean, Speed * Speed * FMath::Tan(Wheel) / (FrontAxle - RearAxle), H, 4.f);
	Accel = FMath::FInterpTo(Accel, (Speed - Before) / FMath::Max(H, 1e-4f), H, 6.f);
	Spin += Speed * H / 0.49f;

	if (W)
	{
		bool bHit = false;
		for (float O : {4.6f, 0.f, -4.6f})
		{
			FVector2D C = Pos + LL_Dir() * O, N;
			const FVector2D Was = C;
			if (W->PushOut(C, 1.3f, Height + 1.f, &N))
			{
				Pos += C - Was;
				if (O != 0)
				{
					const FVector2D Arm = LL_Dir() * O, Push = C - Was;
					Heading += (Arm.X * Push.Y - Arm.Y * Push.X) / FMath::Max(8.0, Arm.SizeSquared()) * 0.4;
				}
				bHit = true;
			}
		}
		if (bHit)
		{
			if (FMath::Abs(Speed) > 2.f && HitClock <= 0)
			{
				++Bumps;
				HitClock = 1.5f;
				if (ULLAudio* Au = ULLAudio::Get(this))
				{
					Au->Play(TEXT("gentle_fail"), 0.6f);
				}
			}
			Speed *= FMath::Pow(0.08f, H);
		}
		const float F = W->Surface(Pos.X + LL_Dir().X * FrontAxle, Pos.Y + LL_Dir().Y * FrontAxle, Height);
		const float R = W->Surface(Pos.X + LL_Dir().X * RearAxle, Pos.Y + LL_Dir().Y * RearAxle, Height);
		Height = FMath::FInterpTo(Height, (F + R) * 0.5f, H, 14.f);
		Pitch = FMath::FInterpTo(Pitch, FMath::RadiansToDegrees(FMath::Atan2(F - R, FrontAxle - RearAxle)), H, 8.f);
	}
	HitClock = FMath::Max(0.f, HitClock - H);
}

void ALLBus::Tick(float Delta)
{
	Super::Tick(Delta);
	if (!bPlaced)
	{
		return;
	}
	const float Was = Speed;
	int32 N = FMath::Clamp(FMath::CeilToInt32(Delta / 0.0167f), 1, 6);
	for (int32 I = 0; I < N; ++I)
	{
		Step(FMath::Min(Delta, 0.1f) / N);
	}
	if (Was > 7.f && (Was - Speed) / FMath::Max(Delta, 1e-3f) > 4.2f && FMath::Frac(GetWorld()->GetTimeSeconds() * 0.5) < Delta)
	{
		++Jerks;
	}

	// Traffic lights: did we just roll over a red?
	if (const ALLCity* City = ALLCity::Get(this))
	{
		float D;
		const int32 S = City->SignalAhead(Pos + LL_Dir() * 5.5, LL_Dir(), 22, D);
		if (LastRed < 3.f && (S != 0 || D > LastRed + 4.f) && Speed > 2.f)
		{
			++RedLights;
			LastRed = 1e6f;
		}
		LastRed = S == 0 ? D : 1e6f;
	}

	// Indicators switch themselves on for the player.
	const float Turn = RouteTurnAhead(26.f);
	Blinker = bHasStop && Remaining < 70 && Remaining > -4 && Speed > 0.3f ? 1 : FMath::Abs(Turn) > 0.45f && Speed > 0.5f ? (Turn > 0 ? 1 : -1) : 0;
	BlinkClock = Blinker ? BlinkClock + Delta : 0;

	Door = FMath::FInterpConstantTo(Door, DoorGoal, Delta, 1.4f);
	Follow();

	const float Night = ALLSky::NightAmount(this);
	for (USpotLightComponent* L : Beams)
	{
		L->SetIntensity(300000.f * FMath::Max(Night, 0.f));
		L->SetVisibility(Night > 0.03f);
	}
	Cabin->SetIntensity(FMath::Lerp(60.f, 620.f, Night));

	const ULLProfile* P = ULLProfile::Get(this);
	const float Fx = P ? P->Data->Effects : 1.f, Run = FMath::Clamp(FMath::Abs(Speed) / TopSpeed, 0.f, 1.f);
	if (EngineIdle)
	{
		EngineIdle->SetVolumeMultiplier(FMath::Max(0.001f, 0.45f * Fx * (1.f - 0.6f * Run)));
		EngineIdle->SetPitchMultiplier(0.95f + 0.15f * Throttle);
	}
	if (EngineRun)
	{
		EngineRun->SetVolumeMultiplier(FMath::Max(0.001f, Fx * (0.10f + 0.55f * Run) * (Run > 0.01f ? 1.f : 0.f)));
		EngineRun->SetPitchMultiplier(0.62f + 0.85f * Run + 0.06f * Throttle);
	}
	if (Ticking)
	{
		Ticking->SetVolumeMultiplier(Blinker ? 0.35f * Fx : 0.001f);
	}
}

void ALLBus::Follow()
{
	SetActorLocationAndRotation(LL::ToUE(Pos, Height), FRotator(Pitch, LL::YawOf(LL_Dir()), 0));
	Frame->SetRelativeRotation(FRotator(FMath::Clamp(Accel * 0.42f, -2.2f, 2.2f), 0, FMath::Clamp(-Lean * 0.75f, -3.5f, 3.5f)));
	auto Turn = [&](const TCHAR* N, const FRotator& R) { if (TObjectPtr<UStaticMeshComponent>* C = Parts.Find(N)) { (*C)->SetRelativeRotation(R); } };
	const float Deg = FMath::RadiansToDegrees(FMath::Fmod(Spin, 2 * PI)), Yaw = -FMath::RadiansToDegrees(Wheel);
	// Wheels roll about the shell's X axis; the front pair also steers.
	const FQuat Roller(FVector::ForwardVector, FMath::DegreesToRadians(Deg));
	const FQuat Steerer(FVector::UpVector, FMath::DegreesToRadians(Yaw));
	Turn(TEXT("wheel_fl"), (Steerer * Roller).Rotator());
	Turn(TEXT("wheel_fr"), (Steerer * Roller).Rotator());
	Turn(TEXT("wheel_rl"), Roller.Rotator());
	Turn(TEXT("wheel_rr"), Roller.Rotator());
	const float E = FMath::SmoothStep(0.f, 1.f, Door);
	for (const TCHAR* N : {TEXT("door_front"), TEXT("door_rear")})
	{
		if (TObjectPtr<UStaticMeshComponent>* C = Parts.Find(N))
		{
			// Plug doors: out a little, then back along the side.
			(*C)->SetRelativeLocation(PartAt[N] + FVector(FMath::Min(E * 3.f, 1.f) * -13.f * FMath::Sign(PartAt[N].X) * -1.f, -E * 108.f, 0));
		}
	}
	const bool bLit = FMath::Fmod(BlinkClock, 0.72f) < 0.38f;
	if (TObjectPtr<UStaticMeshComponent>* C = Parts.Find(TEXT("lamp_ind_l")))
	{
		(*C)->SetVisibility(Blinker > 0 && bLit);
	}
	if (TObjectPtr<UStaticMeshComponent>* C = Parts.Find(TEXT("lamp_ind_r")))
	{
		(*C)->SetVisibility(Blinker < 0 && bLit);
	}
}
