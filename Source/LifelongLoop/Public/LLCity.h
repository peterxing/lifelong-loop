#pragma once

#include "CoreMinimal.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Actor.h"
#include "LLCity.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

struct FLLSignal
{
	FVector2D Pos, Dir;
	float Half = 3, Phase = 0;
	bool bAcross = false;
};

/** Two kilometres square of the map: its ground, its buildings and its road markings. */
struct FLLTile
{
	FVector2D Mid = FVector2D::ZeroVector;
	TArray<FSoftObjectPath> Meshes;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> Shown;
	TSharedPtr<FStreamableHandle> Coming;
	bool bHere = false;
};

/** Four kilometres square of trees and shrubs. */
struct FLLPlot
{
	FVector2D Mid = FVector2D::ZeroVector;
	TArray<int32> Rows;  // of the index in trees.bin
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Shown;
	bool bHere = false;
};

/**
 * The island. Its tiles arrive nearest first, so a street is ready in moments and the rest follows.
 * Also everything that stands on the map besides the buildings: sea, trees, shelters, lamps and lights.
 */
UCLASS()
class LIFELONGLOOP_API ALLCity : public AActor
{
	GENERATED_BODY()

public:
	ALLCity();
	virtual void BeginPlay() override;
	virtual void Tick(float Delta) override;

	static ALLCity* Get(const UObject* Context);

	/** A mesh from the kit, or a plain stand-in while the art isn't there yet. */
	static UStaticMesh* Kit(const FString& Category, const FString& Name, bool bQuiet = false);
	/** Where a kit piece's separate parts (doors, wheels, lamps, clear glass) sit, in its own space. */
	static const TMap<FString, FVector>& PartsOf(const FString& Name);

	/** 0 red, 1 amber, 2 green for the signal nearest ahead; -1 if there isn't one within range. */
	int32 SignalAhead(const FVector2D& P, const FVector2D& Dir, float Range, float& Distance) const;
	static int32 StateOf(const FLLSignal& S, double Time);

	/** How much of the city within this many metres of a point has arrived, from 0 to 1. */
	float Ready(const FVector2D& P, double Within) const;
	/** How far away tiles are kept, in metres, and how many of the plants are shown (0 to 1). */
	void SetDetail(double InReach, float InDensity);
	/** Fades the leaves along the line from the camera to this point, so a tree never hides what the camera is following. A radius of 0 brings them back. */
	void MakeWay(const FVector& To, float Metres);

	TArray<FLLSignal> Signals;

private:
	TArray<int8> Showing;  // which lamp each traffic light has lit
	UInstancedStaticMeshComponent* Instances(UStaticMesh* Mesh, float CullStart, float CullEnd, bool bShadow = true);
	void FindTiles();
	void Stream(const FVector& Eye, const FVector& Ahead);
	void Arrive(int32 Tile);
	void Leave(FLLTile& T);
	void ReadPlants();
	void Plant(FLLPlot& Plot);
	void Clear(FLLPlot& Plot);
	void PlaceStreet();
	void UpdateLamps(const FVector& Eye);
	void UpdateSignals();

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Sea;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> TileParts;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> VegMeshes;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Dials;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> LampLights;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> LampRed;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> LampAmber;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> LampGreen;

	TArray<FLLTile> Tiles;
	TArray<FLLPlot> Plots;
	TArray<uint8> PlantData;
	FStreamableManager Streamer;
	double Reach = 1e9, StreamStart = 0;
	float TreeDensity = 1.f, StreamClock = 0, Way = 0;
	int32 Coming = 0, Arrived = 0, Told = 0;

	TMap<FIntPoint, TArray<FVector>> LampGrid;
	TMap<FIntPoint, TArray<int32>> SignalGrid;
	FIntPoint LastLampCell = FIntPoint(MAX_int32, 0);
	float SignalClock = 0;
};
