#pragma once

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LLPerson.generated.h"

class UAnimSequence;
class USkeletalMeshComponent;

/** Plays one clip, fading from the last, and turns the head towards whatever the person is looking at. */
USTRUCT()
struct FLLAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()

	FLLAnimProxy() = default;
	explicit FLLAnimProxy(UAnimInstance* In) : FAnimInstanceProxy(In) {}
	virtual bool Evaluate(FPoseContext& Output) override;
	virtual void PreUpdate(UAnimInstance* In, float Delta) override;

	UAnimSequence* Clip = nullptr;
	UAnimSequence* Last = nullptr;
	float Time = 0, LastTime = 0, Fade = 1, HeadYaw = 0, HeadPitch = 0;
	bool bLoop = true, bLastLoop = true;
};

UCLASS(Transient)
class LIFELONGLOOP_API ULLAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	virtual void NativeUpdateAnimation(float Delta) override;
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FLLAnimProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* In) override { delete static_cast<FLLAnimProxy*>(In); }

	void Play(UAnimSequence* InClip, bool bInLoop, float InFade = 0.28f, float InRate = 1.f, float Start = 0.f);
	bool Finished() const;

	UPROPERTY() TObjectPtr<UAnimSequence> Clip;
	UPROPERTY() TObjectPtr<UAnimSequence> Last;
	float Time = 0, LastTime = 0, Fade = 1, FadeSpeed = 4, Rate = 1, LastRate = 1;
	float HeadYaw = 0, HeadPitch = 0, YawGoal = 0, PitchGoal = 0;
	bool bLoop = true, bLastLoop = true;
};

UENUM()
enum class ELLFace : uint8 { Calm, Happy, Worried, Sad, Tired, Thinking, Surprised };

/** Anyone in the game: a mesh, a set of clips by name, a face, and somewhere to look. */
UCLASS()
class LIFELONGLOOP_API ALLPerson : public AActor
{
	GENERATED_BODY()

public:
	ALLPerson();
	virtual void Tick(float Delta) override;

	/** Id such as "ms_goh" or "wei_jie_5". Returns false (and shows a stand-in) if there is no such model. */
	bool Setup(const FString& Id);
	void Play(const FString& ClipName, bool bLoop = true, float InFade = 0.28f, float Rate = 1.f);
	/** Plays once, then goes back to what they were doing. */
	void PlayOnce(const FString& ClipName);
	void SetFace(ELLFace F);
	static ELLFace FaceOf(const FString& Name);
	void Talk(bool bOn) { bTalking = bOn; }
	void LookAt(AActor* Who) { Watching = Who; }
	void Stand(const FVector2D& P, const FVector2D& Dir, float LiftZ = 0);
	/** Sits at a seat this high above the floor; every later clip stays seated until Stand is called. */
	void Sit(const FVector2D& P, const FVector2D& Dir, const FString& Clip, float SeatHeight, float FloorZ);
	/** Everyone's id in people.json whose group is this, such as "crowd". */
	static TArray<FString> InGroup(const FString& Group);
	/** Walks along map points at the clip's own pace. */
	void WalkTo(const TArray<FVector2D>& Points, bool bRun = false);
	bool IsWalking() const { return Path.Num() > 0; }
	FVector HeadPosition() const;
	float GetTall() const { return Tall; }
	const FString& GetId() const { return Id; }
	bool HasClip(const FString& ClipName) const { return Clips.Contains(ClipName); }

	UPROPERTY(VisibleAnywhere, Category = "Person") TObjectPtr<USkeletalMeshComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "Person") TObjectPtr<UStaticMeshComponent> StandIn;

	float WalkSpeed = 1.25f, RunSpeed = 2.8f, Lift = 0, SeatHeight = 0.35f;
	FString RestClip = TEXT("idle");

private:
	void Morph(const FName& Name, float Goal, float Delta, float Speed = 9.f);

	UPROPERTY() TMap<FString, TObjectPtr<UAnimSequence>> Clips;
	UPROPERTY() TWeakObjectPtr<AActor> Watching;
	TArray<FVector2D> Path;
	TMap<FName, float> Morphs;
	FString Id;
	ELLFace Face = ELLFace::Calm;
	float Tall = 1.6f, Blink = 2, BlinkHold = 0, TalkClock = 0, Mouth = 0;
	FString Seated;  // the clip they rest in while sitting; empty when standing
	bool bTalking = false, bOnce = false, bRunning = false;
};
