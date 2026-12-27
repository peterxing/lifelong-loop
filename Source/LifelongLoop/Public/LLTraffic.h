#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LLTraffic.generated.h"

class UStaticMeshComponent;

/** Everyday traffic near the player: keeps left, keeps its distance and stops at red. */
UCLASS()
class LIFELONGLOOP_API ALLTraffic : public AActor
{
	GENERATED_BODY()

public:
	ALLTraffic();
	virtual void Tick(float Delta) override;
	void SetCount(int32 N);
	/** Something big to keep clear of (the bus), or none. */
	void SetObstacle(const FVector2D& P, const FVector2D& Dir, bool bOn) { BigPos = P; BigDir = Dir; bBig = bOn; }
	void SetFocus(const FVector2D& P) { Focus = P; }
	/** True if a car is within Range metres in front of this point. */
	bool CarAhead(const FVector2D& P, const FVector2D& Dir, float Range, float& Distance) const;

private:
	struct FCar
	{
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Parts;
		int32 Edge = INDEX_NONE, Lane = 0;
		float Along = 0, Speed = 0, Want = 12, Length = 4.4f, Spin = 0, Yaw = 0;
		bool bForward = true;
		FVector2D Pos = FVector2D::ZeroVector, Dir = FVector2D(1, 0);
	};
	void Make(FCar& C, int32 Seed);
	bool Drop(FCar& C, bool bAnywhere);
	void Move(FCar& C, float Delta);
	int32 NextEdge(const FCar& C, bool& bForward) const;

	TArray<FCar> Cars;
	FVector2D Focus = FVector2D::ZeroVector, BigPos = FVector2D::ZeroVector, BigDir = FVector2D(1, 0);
	bool bBig = false;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Keep;
};
