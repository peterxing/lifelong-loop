#include "LLPerson.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "LLWorld.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLPerson, Log, All);

// ---------------------------------------------------------------- animation

void FLLAnimProxy::PreUpdate(UAnimInstance* In, float Delta)
{
	FAnimInstanceProxy::PreUpdate(In, Delta);
	const ULLAnim* A = CastChecked<ULLAnim>(In);
	Clip = A->Clip;
	Last = A->Last;
	Time = A->Time;
	LastTime = A->LastTime;
	Fade = A->Fade;
	bLoop = A->bLoop;
	bLastLoop = A->bLastLoop;
	HeadYaw = A->HeadYaw;
	HeadPitch = A->HeadPitch;
}

bool FLLAnimProxy::Evaluate(FPoseContext& Output)
{
	auto Sample = [](UAnimSequence* S, float T, bool bLooping, FPoseContext& Out)
	{
		FAnimationPoseData Data(Out);
		S->GetAnimationPose(Data, FAnimExtractContext(double(T), false, FDeltaTimeRecord(), bLooping));
	};
	if (!Clip || !Clip->GetSkeleton())
	{
		Output.ResetToRefPose();
		return true;
	}
	if (Last && Last->GetSkeleton() && Fade < 1.f)
	{
		FPoseContext A(Output), B(Output);
		Sample(Last, LastTime, bLastLoop, A);
		Sample(Clip, Time, bLoop, B);
		FAnimationPoseData DA(A), DB(B), DO(Output);
		FAnimationRuntime::BlendTwoPosesTogether(DA, DB, 1.f - FMath::SmoothStep(0.f, 1.f, Fade), DO);
	}
	else
	{
		Sample(Clip, Time, bLoop, Output);
	}
	if (FMath::Abs(HeadYaw) + FMath::Abs(HeadPitch) > 0.5f)
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		const int32 Head = Bones.GetReferenceSkeleton().FindBoneIndex(TEXT("head")), Neck = Bones.GetReferenceSkeleton().FindBoneIndex(TEXT("neck"));
		if (Head != INDEX_NONE)
		{
			FCSPose<FCompactPose> CS;
			CS.InitPose(Output.Pose);
			for (int32 B : {Neck, Head})
			{
				const FCompactPoseBoneIndex I = B != INDEX_NONE ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(B)) : FCompactPoseBoneIndex(INDEX_NONE);
				if (I != INDEX_NONE)
				{
					// Component space: up is Z, and the model faces +Y.
					const FQuat Turn = FQuat(FVector::UpVector, FMath::DegreesToRadians(HeadYaw * 0.5f)) * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(HeadPitch * 0.5f));
					FTransform T = CS.GetComponentSpaceTransform(I);
					T.SetRotation(Turn * T.GetRotation());
					CS.SetComponentSpaceTransform(I, T);
				}
			}
			FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CS, Output.Pose);
		}
	}
	return true;
}

void ULLAnim::Play(UAnimSequence* InClip, bool bInLoop, float InFade, float InRate, float Start)
{
	if (!InClip || (InClip == Clip && bLoop && bInLoop))
	{
		Rate = InRate;
		return;
	}
	Last = Clip;
	LastTime = Time;
	bLastLoop = bLoop;
	LastRate = Rate;
	Clip = InClip;
	Time = Start;
	bLoop = bInLoop;
	Rate = InRate;
	Fade = Last && InFade > 0.f ? 0.f : 1.f;
	FadeSpeed = InFade > 0.f ? 1.f / InFade : 100.f;
}

bool ULLAnim::Finished() const
{
	return !bLoop && Clip && Time >= Clip->GetPlayLength() - 0.05f;
}

void ULLAnim::NativeUpdateAnimation(float Delta)
{
	Super::NativeUpdateAnimation(Delta);
	auto Step = [](UAnimSequence* S, float& T, float R, bool bLooping)
	{
		if (S)
		{
			const float L = FMath::Max(S->GetPlayLength(), 0.01f);
			T = bLooping ? FMath::Fmod(T + R, L) : FMath::Min(T + R, L);
		}
	};
	Step(Clip, Time, Delta * Rate, bLoop);
	Step(Last, LastTime, Delta * LastRate, bLastLoop);
	Fade = FMath::Min(1.f, Fade + Delta * FadeSpeed);
	HeadYaw = FMath::FInterpTo(HeadYaw, YawGoal, Delta, 4.f);
	HeadPitch = FMath::FInterpTo(HeadPitch, PitchGoal, Delta, 4.f);
}

// ---------------------------------------------------------------- person

ALLPerson::ALLPerson()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(RootComponent);
	Body->SetRelativeRotation(FRotator(0, -90, 0));  // models face +Y; people face +X
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetAnimInstanceClass(ULLAnim::StaticClass());
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Body->bEnableUpdateRateOptimizations = true;
	Body->SetBoundsScale(1.4f);
	StandIn = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StandIn"));
	StandIn->SetupAttachment(RootComponent);
	StandIn->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StandIn->SetVisibility(false);
	Blink = FMath::FRandRange(1.f, 4.f);
}

static const TSharedPtr<FJsonValue>& PeopleBook()
{
	static TSharedPtr<FJsonValue> Book = LL::ReadJson(TEXT("Data/people.json"));
	return Book;
}

TArray<FString> ALLPerson::InGroup(const FString& Group)
{
	TArray<FString> R;
	const TSharedPtr<FJsonObject>* Root = nullptr;
	if (PeopleBook().IsValid() && PeopleBook()->TryGetObject(Root))
	{
		for (const auto& P : (*Root)->Values)
		{
			if (P.Value->AsObject()->GetStringField(TEXT("group")) == Group)
			{
				R.Add(FString(P.Key));
			}
		}
	}
	return R;
}

bool ALLPerson::Setup(const FString& InId)
{
	Id = InId;
	const FString Folder = FString::Printf(TEXT("/Game/People/%s"), *Id);
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/SK_%s.SK_%s"), *Folder, *Id, *Id), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Clips.Reset();
	if (!Mesh)
	{
		UE_LOG(LogLLPerson, Warning, TEXT("LL no model for %s"), *Id);
		StandIn->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
		StandIn->SetRelativeScale3D(FVector(0.38, 0.38, 1.5));
		StandIn->SetRelativeLocation(FVector(0, 0, 75));
		StandIn->SetVisibility(true);
		return false;
	}
	StandIn->SetVisibility(false);
	Body->SetSkeletalMeshAsset(Mesh);
	Tall = Mesh->GetBounds().BoxExtent.Z * 2 / 100.f;
	TArray<FAssetData> Found;
	IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
#if WITH_EDITOR
	// Run from the editor's files, the list of assets is still being put together when the first people turn up.
	Registry.ScanPathsSynchronous({Folder});
#endif
	Registry.GetAssetsByPath(FName(*Folder), Found, true);
	const FString Prefix = FString::Printf(TEXT("A_%s_"), *Id);
	for (const FAssetData& A : Found)
	{
		const FString Name = A.AssetName.ToString();
		if (Name.StartsWith(Prefix))
		{
			if (UAnimSequence* S = Cast<UAnimSequence>(A.GetAsset()))
			{
				Clips.Add(Name.Mid(Prefix.Len()), S);
			}
		}
	}
	WalkSpeed = 0.68f * Tall;
	const TSharedPtr<FJsonValue>& Book = PeopleBook();
	const TSharedPtr<FJsonObject>*Root = nullptr, *Me = nullptr;
	if (Book.IsValid() && Book->TryGetObject(Root) && (*Root)->TryGetObjectField(Id, Me))
	{
		double V = WalkSpeed;
		(*Me)->TryGetNumberField(TEXT("walk"), V);
		WalkSpeed = V;
		(*Me)->TryGetNumberField(TEXT("run"), V);
		RunSpeed = V;
		V = 0;
		(*Me)->TryGetNumberField(TEXT("seat"), V);
		SeatHeight = V > 0.05 ? V : 0.21f * Tall;
	}
	Play(RestClip, true, 0.f);
	if (ULLAnim* An = Cast<ULLAnim>(Body->GetAnimInstance()))
	{
		An->Time = FMath::FRandRange(0.f, 2.f);
	}
	return true;
}

void ALLPerson::Play(const FString& InClip, bool bLoop, float InFade, float Rate)
{
	// Someone sitting stays sitting: they stop what they're doing to talk or listen, then go back to it.
	const FString ClipName = Seated.IsEmpty() || InClip.StartsWith(TEXT("sit_")) ? InClip : InClip == TEXT("idle") ? Seated : FString(TEXT("sit_idle"));
	if (bLoop)
	{
		RestClip = ClipName;
	}
	bOnce = !bLoop;
	TObjectPtr<UAnimSequence>* S = Clips.Find(ClipName);
	if (!S)
	{
		S = Clips.Find(TEXT("idle"));
	}
	if (ULLAnim* An = Cast<ULLAnim>(Body->GetAnimInstance()))
	{
		if (S)
		{
			An->Play(*S, bLoop, InFade, Rate);
		}
	}
}

void ALLPerson::PlayOnce(const FString& ClipName)
{
	if (Seated.IsEmpty() && Clips.Contains(ClipName))
	{
		const FString Rest = RestClip;
		Play(ClipName, false);
		RestClip = Rest;
	}
}

ELLFace ALLPerson::FaceOf(const FString& N)
{
	return N == TEXT("happy") ? ELLFace::Happy : N == TEXT("worried") ? ELLFace::Worried : N == TEXT("sad") ? ELLFace::Sad : N == TEXT("tired") ? ELLFace::Tired : N == TEXT("thinking") ? ELLFace::Thinking : N == TEXT("surprised") ? ELLFace::Surprised : ELLFace::Calm;
}

void ALLPerson::SetFace(ELLFace F) { Face = F; }

void ALLPerson::Sit(const FVector2D& P, const FVector2D& Dir, const FString& Clip, float InSeat, float FloorZ)
{
	Stand(P, Dir, FloorZ + InSeat - SeatHeight);
	Seated = Clip;
	Play(Clip, true, 0.f);
}

void ALLPerson::Stand(const FVector2D& P, const FVector2D& Dir, float LiftZ)
{
	Seated.Reset();
	Lift = LiftZ;
	const ULLWorld* W = ULLWorld::Get(this);
	SetActorLocationAndRotation(LL::ToUE(P, (W ? W->Floor(P.X, P.Y) : 0.f) + Lift), FRotator(0, LL::YawOf(Dir), 0));
}

void ALLPerson::WalkTo(const TArray<FVector2D>& Points, bool bRun)
{
	Path = Points;
	bRunning = bRun;
	if (Path.Num())
	{
		Play(bRun && Clips.Contains(TEXT("run")) ? TEXT("run") : TEXT("walk"), true, 0.2f);
	}
}

FVector ALLPerson::HeadPosition() const
{
	return Body->GetSkeletalMeshAsset() && Body->GetBoneIndex(TEXT("head")) != INDEX_NONE ? Body->GetBoneLocation(TEXT("head")) + FVector(0, 0, Tall * 7) : GetActorLocation() + FVector(0, 0, Tall * 92);
}

void ALLPerson::Morph(const FName& Name, float Goal, float Delta, float Speed)
{
	float& V = Morphs.FindOrAdd(Name);
	const float N = FMath::FInterpTo(V, Goal, Delta, Speed);
	if (FMath::Abs(N - V) > 0.002f)
	{
		V = N;
		Body->SetMorphTarget(Name, V);
	}
}

void ALLPerson::Tick(float Delta)
{
	Super::Tick(Delta);
	ULLAnim* An = Cast<ULLAnim>(Body->GetAnimInstance());
	if (An && !An->Clip && Clips.Num())
	{
		// The engine makes a fresh animation instance now and then, which starts with nothing to play.
		Play(RestClip, true, 0.f);
	}
	if (An && bOnce && An->Finished())
	{
		Play(RestClip, true);
	}

	if (Path.Num())
	{
		const FVector2D P = LL::ToMap(GetActorLocation());
		FVector2D To = Path[0] - P;
		const float D = To.Size(), Speed = bRunning ? RunSpeed : WalkSpeed;
		if (D < FMath::Max(0.12f, Speed * Delta * 1.5f))
		{
			Path.RemoveAt(0);
			if (!Path.Num())
			{
				Play(TEXT("idle"), true);
			}
		}
		else
		{
			To /= D;
			const FVector2D N = P + To * Speed * Delta;
			const ULLWorld* W = ULLWorld::Get(this);
			const FRotator Want(0, LL::YawOf(To), 0);
			FVector At = LL::ToUE(N, (W ? W->Floor(N.X, N.Y) : 0.f) + Lift);
			At.Z = FMath::FInterpTo(GetActorLocation().Z, At.Z, Delta, 14.f);
			SetActorLocationAndRotation(At, FMath::RInterpTo(GetActorRotation(), Want, Delta, 7.f));
		}
	}

	if (An)
	{
		An->YawGoal = An->PitchGoal = 0;
		if (AActor* Who = Watching.Get())
		{
			const ALLPerson* Other = Cast<ALLPerson>(Who);
			const FVector To = (Other ? Other->HeadPosition() : Who->GetActorLocation()) - HeadPosition();
			const float Yaw = FRotator::NormalizeAxis(To.Rotation().Yaw - GetActorRotation().Yaw);
			if (FMath::Abs(Yaw) < 105.f && To.SizeSquared() < 1.5e6)
			{
				An->YawGoal = FMath::Clamp(Yaw, -62.f, 62.f);
				An->PitchGoal = FMath::Clamp(To.Rotation().Pitch, -28.f, 28.f);
			}
		}
	}

	if (!Body->GetSkeletalMeshAsset() || !Body->WasRecentlyRendered(0.3f))
	{
		return;
	}
	Blink -= Delta;
	if (Blink <= 0)
	{
		BlinkHold = 0.11f;
		Blink = Face == ELLFace::Tired ? FMath::FRandRange(0.8f, 2.2f) : FMath::FRandRange(1.8f, 5.2f);
	}
	BlinkHold -= Delta;
	Morph(TEXT("blink"), BlinkHold > 0 ? 1.f : Face == ELLFace::Tired ? 0.38f : 0.f, Delta, 32.f);
	Morph(TEXT("smile"), Face == ELLFace::Happy ? 1.f : Face == ELLFace::Calm ? 0.28f : 0.f, Delta);
	Morph(TEXT("sad"), Face == ELLFace::Sad ? 1.f : Face == ELLFace::Tired ? 0.45f : Face == ELLFace::Worried ? 0.35f : 0.f, Delta);
	Morph(TEXT("brows_up"), Face == ELLFace::Surprised ? 1.f : Face == ELLFace::Thinking ? 0.45f : Face == ELLFace::Happy ? 0.3f : 0.f, Delta);
	Morph(TEXT("brows_worried"), Face == ELLFace::Worried ? 1.f : Face == ELLFace::Sad ? 0.7f : 0.f, Delta);
	if (Id == TEXT("kaki"))
	{
		// Kaki's face is a little screen with its own expressions.
		Morph(TEXT("happy"), Face == ELLFace::Happy ? 1.f : 0.f, Delta);
		Morph(TEXT("curious"), Face == ELLFace::Thinking || Face == ELLFace::Surprised ? 1.f : 0.f, Delta);
		Morph(TEXT("worried"), Face == ELLFace::Worried || Face == ELLFace::Sad ? 1.f : 0.f, Delta);
	}
	if (bTalking)
	{
		TalkClock += Delta;
		Mouth = FMath::Clamp(0.45f + 0.55f * FMath::Sin(TalkClock * 21.f) * FMath::Sin(TalkClock * 7.3f + 1.f), 0.f, 1.f);
	}
	else
	{
		Mouth = Face == ELLFace::Surprised ? 0.35f : 0.f;
	}
	Morph(TEXT("mouth_open"), Mouth, Delta, 22.f);
}
