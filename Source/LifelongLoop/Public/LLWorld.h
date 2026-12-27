#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LLWorld.generated.h"

/** Map metres (x east, y north) to Unreal centimetres (X east, Y south). */
namespace LL
{
	inline FVector ToUE(double X, double Y, double Z = 0) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	inline FVector ToUE(const FVector2D& P, double Z = 0) { return ToUE(P.X, P.Y, Z); }
	inline FVector2D ToMap(const FVector& V) { return FVector2D(V.X / 100.0, -V.Y / 100.0); }
	/** Yaw in Unreal for a map direction. */
	inline float YawOf(const FVector2D& D) { return FMath::RadiansToDegrees(FMath::Atan2(-D.Y, D.X)); }
	inline FVector2D DirOf(float Yaw) { const float R = FMath::DegreesToRadians(Yaw); return FVector2D(FMath::Cos(R), -FMath::Sin(R)); }
	inline FVector2D LeftOf(const FVector2D& D) { return FVector2D(-D.Y, D.X); }
	/** Reads a file under Content, in the editor and in a packaged game. */
	LIFELONGLOOP_API bool ReadText(const FString& Relative, FString& Out);
	LIFELONGLOOP_API TSharedPtr<class FJsonValue> ReadJson(const FString& Relative);
}

struct FLLRoadEdge
{
	int32 A = 0, B = 0, First = 0, Num = 0;
	float Length = 0, Width = 0;
	uint8 Lanes = 1, Rank = 0, Flags = 0, Speed = 50;
	int32 Name = 0;
	bool OneWay() const { return (Flags & 1) != 0; }
	bool Bridge() const { return (Flags & 2) != 0; }
	bool Covered() const { return (Flags & 4) != 0; }
};

struct FLLRoadHit
{
	int32 Edge = INDEX_NONE;
	float Along = 0;     // metres from the edge's start
	float Side = 0;      // metres to the left of the centre line
	float Distance = 0;  // metres from the centre line
	float Height = 0;    // metres above the ground
	FVector2D Point = FVector2D::ZeroVector, Dir = FVector2D(1, 0);
};

struct FLLBlock
{
	FBox2f Box;
	float Height = 0, Ground = 0;
	uint8 Kind = 0;
	int32 First = 0, Num = 0;
};

struct FLLStopInfo
{
	FString Code, Name;
	FVector2D Pos = FVector2D::ZeroVector, Dir = FVector2D(1, 0);
	float Half = 3;
	bool bShelter = true;
};

struct FLLPlace
{
	FString Name, Stage, Operator, Web, Town, Station;
	FVector2D Pos = FVector2D::ZeroVector;
};

/** The map of Singapore as the game uses it: heights, roads, buildings, bus stops and places of learning. */
UCLASS()
class LIFELONGLOOP_API ULLWorld : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	static ULLWorld* Get(const UObject* Context);

	/** Height of the bare ground above the sea, in metres. Uses the same triangles as the terrain mesh. */
	float Ground(double X, double Y) const;
	/** Height of whatever you'd stand or drive on: the ground, or a bridge if you're already at its level. */
	float Surface(double X, double Y, float NearZ) const;
	/** Where people's feet go: the plaza at a stop, a pavement, or the ground. */
	float Floor(double X, double Y) const;
	/** Lays a round plaza parallel to the ground, this far above it. A radius of 0 takes it away. */
	void SetPlaza(const FVector2D& Mid, float Radius, float Up);
	/** Which way is up on the plaza, in Unreal's axes. */
	FVector PlazaNormal() const { return FVector(-PlazaSlope.X, PlazaSlope.Y, 1).GetSafeNormal(); }

	bool NearestRoad(const FVector2D& P, int32 MinRank, float MaxDistance, FLLRoadHit& Out, float NearZ = -1000) const;
	/** Point on an edge, `Side` metres left of the centre line. */
	void OnEdge(int32 Edge, float Along, float Side, FVector2D& Pos, FVector2D& Dir, float& Height) const;
	float LaneSide(const FLLRoadEdge& E, int32 LaneFromLeft, bool bForward) const;
	/** Drives from one bus stop to another. Returns points along the left-hand lane. */
	bool Route(const FLLStopInfo& From, const FLLStopInfo& To, TArray<FVector2D>& Out) const;
	bool RouteBetween(const FVector2D& From, const FVector2D& FromDir, const FVector2D& To, const FVector2D& ToDir, TArray<FVector2D>& Out) const;

	/** Pushes a circle out of any building it overlaps. Returns true if it touched one. */
	bool PushOut(FVector2D& P, float Radius, float Z, FVector2D* Normal = nullptr) const;
	/** Tallest roof within a radius, in metres above the sea. */
	float RoofNear(const FVector2D& P, float Radius) const;
	/** How high a camera can go here before it runs into a bridge over this level, in metres above the sea. Falls and rises gently on either side. */
	float Overhead(const FVector2D& P, float Level) const;
	bool InsideBlock(const FVector2D& P) const;
	void BlocksIn(const FBox2D& Box, TArray<int32>& Out) const;

	const FLLStopInfo* FindStop(const FString& Code) const;
	const FLLStopInfo* NearestStop(const FVector2D& P, float MaxDistance, const FString& Except = FString()) const;

	TArray<FVector3f> Nodes, RoadPoints;
	TArray<FLLRoadEdge> Edges;
	TArray<FString> RoadNames;
	TArray<TArray<int32>> NodeEdges;
	TArray<FLLBlock> Blocks;
	TArray<FVector2f> BlockPoints;
	TArray<FLLStopInfo> Stops;
	TArray<FLLPlace> Places, Stations;
	bool bReady = false;

private:
	static constexpr float RoadCell = 100.f;
	static constexpr float BlockCell = 60.f;
	static constexpr float DeckEase = 8.f;  // metres before a bridge where the camera starts to dip
	void LoadTerrain();
	void LoadRoads();
	void LoadBlocks();
	void LoadWalks();
	void LoadLists();
	/** Is this on a pavement, footpath or square? They stand a kerb above the ground. */
	bool Paved(const FVector2D& P) const;
	static int64 CellKey(int32 X, int32 Y) { return (int64(X) << 32) ^ uint32(Y); }
	static float Seg(const FVector2D& P, const FVector2D& A, const FVector2D& B, float& T);

	TArray<int16> Heights;
	FVector2D PlazaMid = FVector2D::ZeroVector, PlazaSlope = FVector2D::ZeroVector;
	float PlazaRadius = 0, PlazaTop = 0;
	int32 GridX = 0, GridY = 0;
	float GridX0 = 0, GridY0 = 0, GridC = 50;
	TMap<int64, TArray<FIntPoint>> RoadGrid;  // edge, segment
	TMap<int64, TArray<int32>> BlockGrid;
	/** Footpaths by their width; squares have none, and their points go all the way round. */
	struct FWalk { int32 First = 0, Num = 0; float Width = 0; };
	TArray<FWalk> Walks;
	TArray<FVector2f> WalkPoints;
	TMap<int64, TArray<FIntPoint>> WalkGrid;  // walk, segment (or -1 for a square)
	struct FDeck { FVector2f A, B; float Half = 1, Under = 5; };
	TArray<FDeck> Decks;
	TMap<int64, TArray<int32>> DeckGrid;
	TMap<FString, int32> StopByCode;
};
