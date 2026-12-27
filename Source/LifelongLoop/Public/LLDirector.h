#pragma once

#include "Camera/PlayerCameraManager.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "LLLoopSim.h"
#include "LLStory.h"
#include "LLWorld.h"
#include "LLDirector.generated.h"

class ALLBus;
class ALLPerson;
class ALLTraffic;
class UPointLightComponent;
class UStaticMeshComponent;

UENUM()
enum class ELLMode : uint8 { Title, Ride, Talk, Walk, Notice, Design, Dials, Loop, Check, Result, Recall, Stamp, Explore, Finale };

UENUM()
enum class ELLPanel : uint8 { None, Pause, Settings, Guide, Notebook, Map, Credits };

UENUM()
enum class ELLTravel : uint8 { Fly, Drive, Walk };

struct FLLView
{
	FVector At = FVector::ZeroVector;
	FRotator Turn = FRotator::ZeroRotator;
	float Fov = 60, Focus = 0, Blur = 0;
};

/** What the player is pressing this frame, from keyboard, mouse, gamepad or the test robot. */
struct FLLInput
{
	FVector2D Move = FVector2D::ZeroVector, Look = FVector2D::ZeroVector;
	float Up = 0, Zoom = 0, Gas = 0, Brake = 0;
	bool bUse = false, bDoor = false, bHorn = false, bCamera = false, bMap = false, bBack = false, bFast = false;
};

/** One open-fronted room on the plaza, with the people whose story it tells. */
struct FLLRoom
{
	const FLLOpportunity* What = nullptr;
	FVector2D Mid = FVector2D::ZeroVector, Out = FVector2D(0, 1);
	float Base = 0, Floor = 0.25f;  // where it stands above the sea, and its floor above that
	TArray<TWeakObjectPtr<ALLPerson>> People;
	bool bTalked = false;
};

/**
 * Runs the whole game: the title, the rides, the ten stops, the loops and free exploring.
 * The interface reads its public state and calls its commands; so does the test robot.
 */
UCLASS()
class LIFELONGLOOP_API ALLDirector : public AActor
{
	GENERATED_BODY()

public:
	ALLDirector();
	virtual void BeginPlay() override;
	virtual void Tick(float Delta) override;
	static ALLDirector* Get(const UObject* Context);

	// ---- commands
	void StartJourney();
	void ContinueJourney();
	void RideTo(const FString& StageId);
	void SkipRide();
	void EnterStage(const FString& StageId, bool bQuiet = false);
	void OpenRoom(int32 Index);
	void ChooseNotice(int32 Option);
	void AfterNotice();
	void ChoosePick(int32 Slot, int32 Option);
	void PickDone();
	void SetDials(const FLLDials& D) { Dials = D; }
	void RunLoop();
	void AdjustLoop(bool bFix);
	void CloseLoop();
	void RetryLoop();
	void LeaveStage();
	void AnswerRecall(int32 Option);
	void AfterRecall();
	void AfterStamp();
	void NextLine();
	void SkipTalk();
	void GoTitle();
	void StartExplore(ELLTravel How = ELLTravel::Fly);
	void FlyTo(const FVector2D& P, float High = 0, float Seconds = 0);
	void SetTravel(ELLTravel How);
	void Open(ELLPanel P);
	void ClosePanel() { Open(ELLPanel::None); }
	void Toast(const FString& Text, float Seconds = 4.5f, bool bKaki = true);
	void SetHour(float H);
	void SetRain(bool bRain);
	void Quit();
	void ApplyQuality(int32 Level);

	// ---- state for the interface
	ELLMode Mode = ELLMode::Title;
	ELLPanel Panel = ELLPanel::None;
	ELLTravel Travel = ELLTravel::Fly;
	FLLInput In;
	float ModeTime = 0, FadeNow = 1, FadeGoal = 0;
	/** The curtain stays shut while the streets in view are still arriving. */
	bool bWaiting = true;
	float WaitClock = 0, Arriving = 0;
	FString StageId;
	const FLLStageInfo* Stage() const;
	const FLLLine* Line() const { return Lines.IsValidIndex(LineAt) ? &Lines[LineAt] : nullptr; }
	int32 Shown() const { return LineShown; }
	bool LineDone() const { return !Line() || LineShown >= Line()->Say.Len(); }
	TArray<FLLRoom> Rooms;
	int32 Room = INDEX_NONE, NearRoom = INDEX_NONE;
	const FLLOpportunity* What() const { return Rooms.IsValidIndex(Room) ? Rooms[Room].What : nullptr; }
	int32 NoticePick = INDEX_NONE, Slot = 0, Picks[3] = {INDEX_NONE, INDEX_NONE, INDEX_NONE}, RecallPick = INDEX_NONE;
	FString KakiSays;
	FLLDials Dials;
	FLLSim Sim;
	FLLCheck HalfWay;
	FLLResult Outcome;
	bool bFixed = false;
	int32 Attempts = 0;
	float WeekClock = 0;
	int32 RideStars = 0;
	bool bAtStop = false, bRideDone = false;
	FString RideLineBy, RideLine;
	struct FToast { FString Text; float Left = 0; bool bKaki = true; };
	TArray<FToast> Toasts;
	bool bCanSkip = true;
	bool AllRoomsDone() const;
	int32 RoomsDone() const;
	FVector2D PlayerPos() const;
	FVector2D PlayerDir() const;
	/** Where a room's marker should float. */
	FVector RoomMarker(int32 I) const;
	FString PlaceName(const FVector2D& P) const;
	float Altitude() const;

	FLLView View;
	UPROPERTY() TObjectPtr<ALLBus> Bus;
	UPROPERTY() TObjectPtr<ALLPerson> You;
	UPROPERTY() TObjectPtr<ALLPerson> Kaki;

private:
	enum class EThen : uint8 { Nothing, Walk, Notice, Stamp, Recall, Next, Finale, Title };

	void Go(ELLMode M);
	void Say(const TArray<FLLLine>& L, EThen After);
	void EndTalk();
	void ClearStage();
	void BuildStage();
	ALLPerson* Person(const FString& Id);
	ALLPerson* Speaker(const FString& By) const;
	void Fade(TFunction<void()> Middle, float Seconds = 0.45f);
	bool PlaceReady(float D);
	void UpdateTitle(float D);
	void UpdateRide(float D);
	void UpdateTalk(float D);
	void UpdateWalk(float D);
	void UpdateLoop(float D);
	void UpdateExplore(float D);
	void UpdateKaki(float D);
	/** Beside the captain, where she hovers during a chat. */
	FVector KakiPlace() const;
	void UpdateCrowd(float D);
	void Frame(float D);
	/**
	 * Backs the camera away until every point sits inside part of the picture.
	 * From: the way from them to the camera. Part: left, right, top and bottom, as fractions of the screen.
	 */
	void Fit(const TArray<FVector>& Points, const FVector2D& From, float Down, float Fov, const FVector4f& Part, float Nearest, FLLView& Out) const;
	/** Where something would show at this place on the screen, so many metres from the camera. */
	FVector OnScreen(float X, float Y, float Metres) const;
	void Hint(const FString& Rule, int32 Salt);
	void Robot(float D);
	void RobotKeys(float D);
	void Press(const FKey& Key, bool bDown);
	void TestSimulation();
	void PlaceProps(const FLLRoom& R);
	UStaticMeshComponent* Put(const FString& Category, const FString& Name, const FVector2D& P, float Z, float Yaw, float Scale = 1);
	/** A plain painted block or cylinder under something, down into the ground. */
	void Footing(const TCHAR* Shape, const FVector& Mid, const FQuat& Turn, const FVector& Metres);
	void WarmLandmarks();
	void RecordOutcome();
	FString CaptainId() const;

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Scenery;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Fans;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lamps;  // one over each room, and two over the plaza
	void AddLamp(const FVector& At, float Reach, float Power);
	UPROPERTY() TArray<TObjectPtr<ALLPerson>> Cast;
	UPROPERTY() TArray<TObjectPtr<ALLPerson>> Crowd;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Marks;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Wheel;
	FVector WheelAxis = FVector(1, 0, 0);
	float WheelTurn = 0;
	UPROPERTY() TObjectPtr<ALLTraffic> Traffic;
	UPROPERTY() TObjectPtr<USceneComponent> Root;

	TArray<FLLLine> Lines;
	TArray<TWeakObjectPtr<ALLPerson>> Chat;  // who has come over to talk on the plaza
	bool bFacingYou = false;                 // the camera is on the captain and Kaki
	bool bGathered = false;                  // more than five of them, standing in an arc
	int32 LineAt = INDEX_NONE, LineShown = 0;
	float LineClock = 0, BlipClock = 0, LineHold = 0;
	EThen After = EThen::Nothing;
	TFunction<void()> Middle;
	float FadeSpeed = 2.2f;
	int32 WaitFrames = 0;

	float CamYaw = 0, CamPitch = -14, CamDist = 5, CamHold = 0, Shake = 0;
	int32 BusCam = 0;
	FVector DroneAt = FVector::ZeroVector, DroneVel = FVector::ZeroVector, FlyFrom = FVector::ZeroVector, FlyGoal = FVector::ZeroVector;
	FRotator DroneTurn = FRotator(-24, 0, 0), FlyTurnFrom, FlyTurnGoal;
	float FlyT = -1, FlySpan = 4;
	int32 TitleShot = 0;
	float TitleClock = 0;
	int32 RideLineAt = 0;
	float RideLineClock = 0, RideStart = 1, DoorClock = 0, HelpClock = 12, Settle = 0;
	bool bJump = true, bStageBuilt = false;
	FVector KakiAt = FVector::ZeroVector;
	float KakiClock = 0;
	FVector2D LastFocus = FVector2D::ZeroVector;
	bool bToldRed = false, bToldBump = false;

	// robot
	FString RobotPlan;
	float RobotClock = 0, RobotLimit = 0, RobotPace = 0.05f;
	int32 RobotShots = 0;
	TSet<FString> RobotSnapped;
	int32 RobotStage = 0;
	FKey RobotTap, RobotHold;

	friend class ALLController;
};

/** The camera simply follows the director's view, easing between shots. */
UCLASS()
class ALLCamera : public APlayerCameraManager
{
	GENERATED_BODY()

public:
	ALLCamera();

protected:
	virtual void UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) override;
};

UCLASS()
class ALLController : public APlayerController
{
	GENERATED_BODY()

public:
	ALLController();
	virtual void BeginPlay() override;
	virtual void PlayerTick(float Delta) override;
};
