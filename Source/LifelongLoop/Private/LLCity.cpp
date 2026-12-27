#include "LLCity.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMemory.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "LLSky.h"
#include "LLWorld.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLCity, Log, All);

namespace
{
	const TCHAR* Veg[] = {TEXT("RainTree_A"), TEXT("RainTree_B"), TEXT("RainTree_C"), TEXT("Angsana_A"), TEXT("Angsana_B"), TEXT("YellowFlame_A"), TEXT("Tabebuia_A"), TEXT("Frangipani_A"), TEXT("RoyalPalm_A"),
		TEXT("CoconutPalm_A"), TEXT("Forest_A"), TEXT("Forest_B"), TEXT("Forest_C"), TEXT("Mangrove_A"), TEXT("Shrub_A"), TEXT("Shrub_B"), TEXT("Shrub_C"), TEXT("Bougainvillea_Planter")};
	constexpr int32 LampCell = 80;
	constexpr double MapX = -26000, MapY = -18000, TileSize = 2000;

	/** Metres from a point to the edge of a square; 0 inside it. */
	double Gap(const FVector2D& Mid, double Half, const FVector2D& P)
	{
		return FVector2D(FMath::Max(0.0, FMath::Abs(P.X - Mid.X) - Half), FMath::Max(0.0, FMath::Abs(P.Y - Mid.Y) - Half)).Size();
	}
}

ALLCity::ALLCity()
{
	PrimaryActorTick.bCanEverTick = true;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Sea = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Sea"));
	Sea->SetupAttachment(Root);
	Sea->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Sea->SetCastShadow(false);
}

ALLCity* ALLCity::Get(const UObject* Context)
{
	UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (W)
	{
		for (TActorIterator<ALLCity> It(W); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

UStaticMesh* ALLCity::Kit(const FString& Category, const FString& Name, bool bQuiet)
{
	const FString Path = FString::Printf(TEXT("/Game/Kit/%s/SM_%s.SM_%s"), *Category, *Name, *Name);
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!M && !bQuiet)
	{
		UE_LOG(LogLLCity, Warning, TEXT("LL kit piece missing: %s/%s"), *Category, *Name);
	}
	return M;
}

const TMap<FString, FVector>& ALLCity::PartsOf(const FString& Name)
{
	static TMap<FString, TMap<FString, FVector>> Book;
	static const TMap<FString, FVector> None;
	static bool bRead = false;
	if (!bRead)
	{
		bRead = true;
		const TSharedPtr<FJsonObject>* Root = nullptr;
		if (TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("Data/parts.json")); V.IsValid() && V->TryGetObject(Root))
		{
			for (const auto& P : (*Root)->Values)
			{
				const TSharedPtr<FJsonObject>* List = nullptr;
				if (P.Value->AsObject()->TryGetObjectField(TEXT("parts"), List))
				{
					TMap<FString, FVector>& M = Book.Add(FString(P.Key).RightChop(3));
					for (const auto& Q : (*List)->Values)
					{
						// Blender metres to centimetres, with Y the other way.
						const TArray<TSharedPtr<FJsonValue>>& A = Q.Value->AsArray();
						M.Add(FString(Q.Key), FVector(A[0]->AsNumber() * 100, -A[1]->AsNumber() * 100, A[2]->AsNumber() * 100));
					}
				}
			}
		}
	}
	const TMap<FString, FVector>* F = Book.Find(Name);
	return F ? *F : None;
}

UInstancedStaticMeshComponent* ALLCity::Instances(UStaticMesh* Mesh, float CullStart, float CullEnd, bool bShadow)
{
	if (!Mesh)
	{
		return nullptr;
	}
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
	C->SetStaticMesh(Mesh);
	C->SetMobility(EComponentMobility::Static);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(bShadow);
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->SetCullDistances(CullStart, CullEnd);
	C->WorldPositionOffsetDisableDistance = 14000;
	C->SetupAttachment(Root);
	Parts.Add(C);
	return C;
}

void ALLCity::BeginPlay()
{
	Super::BeginPlay();
	if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
	{
		Sea->SetStaticMesh(Plane);
		Sea->SetWorldLocation(FVector(0, 0, -20));
		Sea->SetWorldScale3D(FVector(200000, 200000, 1));
		Sea->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/City/MI_Sea.MI_Sea")));
	}
	const double T = FPlatformTime::Seconds();
	FindTiles();
	ReadPlants();
	PlaceStreet();
	for (int32 I = 0; I < 20; ++I)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(Root);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Unitless);
		L->SetIntensity(0);
		L->SetAttenuationRadius(3000);
		L->SetLightColor(FLinearColor(1.f, 0.78f, 0.5f));
		L->SetSourceRadius(20);
		L->SetCastShadows(false);
		L->SetVisibility(false);
		L->RegisterComponent();
		LampLights.Add(L);
	}
	UE_LOG(LogLLCity, Display, TEXT("LL city dressed in %.2fs"), FPlatformTime::Seconds() - T);
}

// ------------------------------------------------------------------ the map, a piece at a time

void ALLCity::FindTiles()
{
	for (int32 I = 0; I < 28; ++I)
	{
		for (int32 J = 0; J < 17; ++J)
		{
			FLLTile T;
			T.Mid = FVector2D(MapX + (I + 0.5) * TileSize, MapY + (J + 0.5) * TileSize);
			for (const TCHAR* K : {TEXT("G"), TEXT("B"), TEXT("M")})
			{
				const FString Name = FString::Printf(TEXT("SM_%s_%d_%d"), K, I, J), Path = FString::Printf(TEXT("/Game/City/%s/%s"), K, *Name);
				if (FPackageName::DoesPackageExist(Path))
				{
					T.Meshes.Add(FSoftObjectPath(Path + TEXT(".") + Name));
				}
			}
			if (T.Meshes.Num())
			{
				Tiles.Add(MoveTemp(T));
			}
		}
	}
	StreamStart = FPlatformTime::Seconds();
	UE_LOG(LogLLCity, Display, TEXT("LL city: %d map tiles to bring in"), Tiles.Num());
}

void ALLCity::Stream(const FVector& Eye, const FVector& Ahead)
{
	const FVector2D P = LL::ToMap(Eye), D = FVector2D(Ahead.X, -Ahead.Y).GetSafeNormal();
	// Nearest first. What's behind the camera can wait a little longer.
	auto Cost = [&](const FVector2D& Mid, double Half)
	{
		const double Away = Gap(Mid, Half, P);
		return Away * (Away > 0 && FVector2D::DotProduct((Mid - P).GetSafeNormal(), D) < 0.2 ? 1.8 : 1.0);
	};
	const int32 Most = FPlatformProperties::RequiresCookedData() ? 8 : 3;
	while (Coming < Most)
	{
		int32 Best = INDEX_NONE;
		double Least = 1e18;
		for (int32 I = 0; I < Tiles.Num(); ++I)
		{
			const FLLTile& T = Tiles[I];
			if (T.bHere || T.Coming.IsValid() || Gap(T.Mid, TileSize / 2, P) > Reach)
			{
				continue;
			}
			const double C = Cost(T.Mid, TileSize / 2);
			if (C < Least)
			{
				Least = C;
				Best = I;
			}
		}
		if (Best == INDEX_NONE)
		{
			break;
		}
		++Coming;
		TWeakObjectPtr<ALLCity> Me = this;
		Tiles[Best].Coming = Streamer.RequestAsyncLoad(Tiles[Best].Meshes, FStreamableDelegate::CreateLambda([Me, Best]() { if (Me.IsValid()) { Me->Arrive(Best); } }));
		if (!Tiles[Best].Coming.IsValid())
		{
			Arrive(Best);  // nothing to load after all
		}
	}
	FLLPlot* Next = nullptr;
	double Least = 1e18;
	for (FLLPlot& L : Plots)
	{
		const double Away = Gap(L.Mid, TileSize, P);
		if (L.bHere && Away > Reach * 1.25 + 500)
		{
			Clear(L);
		}
		else if (!L.bHere && Away <= Reach && Cost(L.Mid, TileSize) < Least)
		{
			Least = Cost(L.Mid, TileSize);
			Next = &L;
		}
	}
	if (Next)
	{
		Plant(*Next);
	}
	for (FLLTile& T : Tiles)
	{
		if (T.bHere && Gap(T.Mid, TileSize / 2, P) > Reach * 1.25 + 500)
		{
			Leave(T);
		}
	}
	const bool bAll = Coming == 0 && !Next;
	if (Arrived >= Told + 25 || (bAll && Arrived != Told))
	{
		Told = Arrived;
		UE_LOG(LogLLCity, Display, TEXT("LL city: %d of %d tiles here after %.0fs, %.2f GB in use%s"), Arrived, Tiles.Num(), FPlatformTime::Seconds() - StreamStart, FPlatformMemory::GetStats().UsedVirtual / double(1 << 30), bAll ? TEXT(", all that's wanted") : TEXT(""));
	}
}

void ALLCity::Arrive(int32 Index)
{
	FLLTile& T = Tiles[Index];
	--Coming;
	++Arrived;
	T.bHere = true;
	for (const FSoftObjectPath& Path : T.Meshes)
	{
		UStaticMesh* M = Cast<UStaticMesh>(Path.ResolveObject());
		if (!M)
		{
			UE_LOG(LogLLCity, Warning, TEXT("LL city: %s didn't load"), *Path.ToString());
			continue;
		}
		const bool bPaint = Path.GetAssetName().StartsWith(TEXT("SM_M_"));
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(M);
		C->SetMobility(EComponentMobility::Static);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(!bPaint);
		if (bPaint)
		{
			C->SetCullDistance(900000);
		}
		C->SetupAttachment(Root);
		C->SetRelativeLocation(LL::ToUE(T.Mid.X - TileSize / 2, T.Mid.Y - TileSize / 2));
		C->RegisterComponent();
		TileParts.Add(C);
		T.Shown.Add(C);
	}
	T.Coming.Reset();
}

void ALLCity::Leave(FLLTile& T)
{
	for (const TWeakObjectPtr<UStaticMeshComponent>& C : T.Shown)
	{
		if (C.IsValid())
		{
			TileParts.RemoveSwap(C.Get());
			C->DestroyComponent();
		}
	}
	T.Shown.Reset();
	T.bHere = false;
	--Arrived;
	Told = FMath::Min(Told, Arrived);
}

float ALLCity::Ready(const FVector2D& P, double Within) const
{
	int32 Here = 0, All = 0;
	const double Far = FMath::Min(Within, Reach);
	for (const FLLTile& T : Tiles)
	{
		if (Gap(T.Mid, TileSize / 2, P) <= Far)
		{
			++All;
			Here += T.bHere;
		}
	}
	for (const FLLPlot& L : Plots)
	{
		if (Gap(L.Mid, TileSize, P) <= Far)
		{
			++All;
			Here += L.bHere;
		}
	}
	return All ? float(Here) / All : 1.f;
}

void ALLCity::SetDetail(double InReach, float InDensity)
{
	double Forced = 0;
	Reach = FParse::Value(FCommandLine::Get(), TEXT("LLReach="), Forced) ? Forced : InReach;
	if (InDensity != TreeDensity)
	{
		TreeDensity = InDensity;
		for (FLLPlot& L : Plots)
		{
			Clear(L);
		}
	}
}

void ALLCity::ReadPlants()
{
	if (!FFileHelper::LoadFileToArray(PlantData, *(FPaths::ProjectContentDir() / TEXT("World/trees.bin"))) || PlantData.Num() < 12)
	{
		PlantData.Reset();
		return;
	}
	for (const TCHAR* V : Veg)
	{
		VegMeshes.Add(Kit(TEXT("nature"), V));
	}
	Dials = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Materials/MPC_City.MPC_City"));
	auto I32 = [&](int64 At) { int32 V; FMemory::Memcpy(&V, PlantData.GetData() + At, 4); return V; };
	const int32 Count = I32(4);
	TMap<FIntPoint, int32> Seen;
	for (int32 T = 0; T < Count; ++T)
	{
		const FIntPoint Cell(I32(12 + T * 16) / 2, I32(16 + T * 16) / 2);
		int32* At = Seen.Find(Cell);
		if (!At)
		{
			At = &Seen.Add(Cell, Plots.Num());
			Plots.AddDefaulted_GetRef().Mid = FVector2D(MapX + (Cell.X * 2 + 1) * TileSize, MapY + (Cell.Y * 2 + 1) * TileSize);
		}
		Plots[*At].Rows.Add(T);
	}
	UE_LOG(LogLLCity, Display, TEXT("LL city: %d trees and shrubs to plant in %d plots"), I32(8), Plots.Num());
}

void ALLCity::Plant(FLLPlot& Plot)
{
	Plot.bHere = true;
	const uint8* D = PlantData.GetData();
	auto I32 = [&](int64 At) { int32 V; FMemory::Memcpy(&V, D + At, 4); return V; };
	const int64 Body = 12 + int64(I32(4)) * 16;
	TArray<FTransform> Groups[UE_ARRAY_COUNT(Veg)];
	for (int32 T : Plot.Rows)
	{
		const int32 First = I32(20 + T * 16), Num = I32(24 + T * 16);
		const double OX = MapX + I32(12 + T * 16) * TileSize, OY = MapY + I32(16 + T * 16) * TileSize;
		for (int32 K = 0; K < Num; ++K)
		{
			const uint8* R = D + Body + int64(First + K) * 10;
			const uint8 Kind = R[0], Turn = R[1];
			uint16 Size, X, Y;
			int16 Z;
			FMemory::Memcpy(&Size, R + 2, 2);
			FMemory::Memcpy(&X, R + 4, 2);
			FMemory::Memcpy(&Y, R + 6, 2);
			FMemory::Memcpy(&Z, R + 8, 2);
			if (Kind >= UE_ARRAY_COUNT(Veg) || (TreeDensity < 1.f && (K * 7919 % 1000) > TreeDensity * 1000))
			{
				continue;
			}
			Groups[Kind].Emplace(FRotator(0, Turn * 360.f / 256.f, 0), LL::ToUE(OX + X / 32.0, OY + Y / 32.0, Z / 50.0 - 0.05), FVector(Size * 0.001f));
		}
	}
	for (int32 Kind = 0; Kind < UE_ARRAY_COUNT(Veg); ++Kind)
	{
		const bool bSmall = Kind >= 14;
		UInstancedStaticMeshComponent* C = Groups[Kind].Num() ? Instances(VegMeshes[Kind], bSmall ? 22000 : 0, bSmall ? 26000 : 0, true) : nullptr;
		if (C)
		{
			C->NumCustomDataFloats = 0;
			C->NanitePixelProgrammableDistance = 6000;  // further away no leaf ever fades, so skip the cost of asking
			C->RegisterComponent();
			C->AddInstances(Groups[Kind], false, true);
			Plot.Shown.Add(C);
		}
	}
}

void ALLCity::MakeWay(const FVector& To, float Metres)
{
	if (Dials && (Metres > 0 || Way > 0))
	{
		Way = Metres;
		UKismetMaterialLibrary::SetVectorParameterValue(this, Dials, TEXT("Way"), FLinearColor(To.X, To.Y, To.Z, Metres * 100));
	}
}

void ALLCity::Clear(FLLPlot& Plot)
{
	for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& C : Plot.Shown)
	{
		if (C.IsValid())
		{
			Parts.RemoveSwap(C.Get());
			C->DestroyComponent();
		}
	}
	Plot.Shown.Reset();
	Plot.bHere = false;
}

// ------------------------------------------------------------------ the street

void ALLCity::PlaceStreet()
{
	ULLWorld* W = ULLWorld::Get(this);
	if (!W || !W->bReady)
	{
		return;
	}
	// The kit's fronts face Blender's -Y, which is +Y here; a yaw of -90 turns that to face +X.
	auto Facing = [](const FVector2D& Dir) { return FRotator(0, LL::YawOf(Dir) - 90.f, 0); };
	TMap<UInstancedStaticMeshComponent*, TArray<FTransform>> Placed;
	auto Add = [&](UInstancedStaticMeshComponent* C, const FVector2D& P, float Z, const FRotator& R, const FVector& Off = FVector::ZeroVector) { if (C) { Placed.FindOrAdd(C).Emplace(R, LL::ToUE(P, Z) + R.RotateVector(Off)); } };

	UInstancedStaticMeshComponent* Shelter = Instances(Kit(TEXT("street"), TEXT("BusShelter")), 90000, 100000);
	UInstancedStaticMeshComponent* ShelterGlass = Instances(Kit(TEXT("street"), TEXT("BusShelter__glass"), true), 20000, 24000, false);
	UInstancedStaticMeshComponent* Pole = Instances(Kit(TEXT("street"), TEXT("BusStopPole")), 30000, 36000);
	UInstancedStaticMeshComponent* Lamp = Instances(Kit(TEXT("street"), TEXT("LampPost")), 60000, 70000);
	UInstancedStaticMeshComponent* Light = Instances(Kit(TEXT("street"), TEXT("TrafficLight")), 40000, 46000);
	LampRed = Instances(Kit(TEXT("street"), TEXT("TrafficLight__lamp_red"), true), 40000, 46000, false);
	LampAmber = Instances(Kit(TEXT("street"), TEXT("TrafficLight__lamp_amber"), true), 40000, 46000, false);
	LampGreen = Instances(Kit(TEXT("street"), TEXT("TrafficLight__lamp_green"), true), 40000, 46000, false);
	for (UInstancedStaticMeshComponent* C : {Shelter, ShelterGlass, Pole, Lamp, Light, LampRed.Get(), LampAmber.Get(), LampGreen.Get()})
	{
		if (C)
		{
			C->RegisterComponent();
		}
	}
	for (const FLLStopInfo& S : W->Stops)
	{
		const FVector2D Left = LL::LeftOf(S.Dir);
		const FVector2D P = S.Pos + Left * (S.Half + 2.3);
		if (S.bShelter && !W->InsideBlock(P))
		{
			Add(Shelter, P - S.Dir * 2.0, W->Ground(P.X, P.Y) + 0.1f, Facing(-Left));
			Add(ShelterGlass, P - S.Dir * 2.0, W->Ground(P.X, P.Y) + 0.1f, Facing(-Left));
		}
		const FVector2D Q = S.Pos + Left * (S.Half + 0.55) + S.Dir * 4.5;
		Add(Pole, Q, W->Ground(Q.X, Q.Y) + 0.1f, Facing(-S.Dir));
	}

	TArray<FTransform> Lamps;
	for (int32 E = 0; E < W->Edges.Num(); ++E)
	{
		const FLLRoadEdge& R = W->Edges[E];
		if (R.Rank < 3 || R.Covered() || R.Length < 18)
		{
			continue;
		}
		const float Gap = R.Rank >= 5 ? 34.f : 38.f;
		for (float S = Gap * 0.5f; S < R.Length; S += Gap)
		{
			FVector2D P, D;
			float H;
			W->OnEdge(E, S, R.Width * 0.5f + 0.7f, P, D, H);
			const FVector2D Left = LL::LeftOf(D);
			const float Z = W->Ground(P.X, P.Y) + H + 0.05f;
			Lamps.Emplace(Facing(-Left), LL::ToUE(P, Z));
			const FVector Bulb = LL::ToUE(P - Left * 2.2, Z + 8.6);
			LampGrid.FindOrAdd(FIntPoint(FMath::FloorToInt32(P.X / LampCell), FMath::FloorToInt32(P.Y / LampCell))).Add(Bulb);
		}
	}
	if (Lamp)
	{
		Lamp->AddInstances(Lamps, false, true);
	}

	const TMap<FString, FVector>& Bulbs = PartsOf(TEXT("TrafficLight"));
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("World/signals.json"));
	if (V.IsValid() && V->TryGetArray(List))
	{
		for (const TSharedPtr<FJsonValue>& E : *List)
		{
			const TArray<TSharedPtr<FJsonValue>>& A = E->AsArray();
			FLLSignal S;
			S.Pos = FVector2D(A[0]->AsNumber(), A[1]->AsNumber());
			S.Dir = FVector2D(A[2]->AsNumber(), A[3]->AsNumber());
			S.Half = A[4]->AsNumber();
			S.bAcross = FMath::Abs(S.Dir.X) > FMath::Abs(S.Dir.Y);
			// Lights at one junction share a clock.
			S.Phase = FMath::Frac(FMath::Sin(FMath::FloorToFloat(S.Pos.X / 90) * 12.99f + FMath::FloorToFloat(S.Pos.Y / 90) * 78.2f) * 437.5f) * 26.f;
			const FVector2D P = S.Pos + LL::LeftOf(S.Dir) * (S.Half + 0.6);
			const float Z = W->Ground(P.X, P.Y) + 0.1f;
			Add(Light, P, Z, Facing(-S.Dir));
			SignalGrid.FindOrAdd(FIntPoint(FMath::FloorToInt32(S.Pos.X / LampCell), FMath::FloorToInt32(S.Pos.Y / LampCell))).Add(Signals.Num());
			Signals.Add(S);
			Add(LampRed, P, Z, Facing(-S.Dir), Bulbs.FindRef(TEXT("lamp_red")));
			Add(LampAmber, P, Z, Facing(-S.Dir), Bulbs.FindRef(TEXT("lamp_amber")));
			Add(LampGreen, P, Z, Facing(-S.Dir), Bulbs.FindRef(TEXT("lamp_green")));
		}
	}
	for (auto& G : Placed)
	{
		G.Key->AddInstances(G.Value, false, true);
	}
	Showing.Init(-1, Signals.Num());
	UE_LOG(LogLLCity, Display, TEXT("LL street: %d stops, %d lamp posts, %d traffic lights"), W->Stops.Num(), Lamps.Num(), Signals.Num());
}

int32 ALLCity::StateOf(const FLLSignal& S, double Time)
{
	const double T = FMath::Fmod(Time + S.Phase + (S.bAcross ? 15.0 : 0.0), 30.0);
	return T < 12.5 ? 2 : T < 14.5 ? 1 : 0;
}

int32 ALLCity::SignalAhead(const FVector2D& P, const FVector2D& Dir, float Range, float& Distance) const
{
	int32 Best = -1;
	Distance = Range;
	const int32 R = FMath::CeilToInt32(Range / LampCell);
	const FIntPoint C(FMath::FloorToInt32(P.X / LampCell), FMath::FloorToInt32(P.Y / LampCell));
	for (int32 X = -R; X <= R; ++X)
	{
		for (int32 Y = -R; Y <= R; ++Y)
		{
			if (const TArray<int32>* L = SignalGrid.Find(C + FIntPoint(X, Y)))
			{
				for (int32 I : *L)
				{
					const FLLSignal& S = Signals[I];
					const FVector2D O = S.Pos - P;
					const double Ahead = FVector2D::DotProduct(O, Dir);
					if (FVector2D::DotProduct(S.Dir, Dir) > 0.75 && Ahead > 0.5 && Ahead < Distance && FMath::Abs(FVector2D::DotProduct(O, LL::LeftOf(Dir))) < S.Half + 2.5)
					{
						Distance = Ahead;
						Best = StateOf(S, GetWorld()->GetTimeSeconds());
					}
				}
			}
		}
	}
	return Best;
}

void ALLCity::UpdateSignals()
{
	// The unlit lamps are shrunk away, so only the one that is on can be seen.
	if (!LampRed || !LampAmber || !LampGreen)
	{
		return;
	}
	const APlayerCameraManager* Cam = GetWorld()->GetFirstPlayerController() ? GetWorld()->GetFirstPlayerController()->PlayerCameraManager : nullptr;
	if (!Cam)
	{
		return;
	}
	const FVector2D Eye = LL::ToMap(Cam->GetCameraLocation());
	const FIntPoint C(FMath::FloorToInt32(Eye.X / LampCell), FMath::FloorToInt32(Eye.Y / LampCell));
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 X = -5; X <= 5; ++X)
	{
		for (int32 Y = -5; Y <= 5; ++Y)
		{
			if (const TArray<int32>* L = SignalGrid.Find(C + FIntPoint(X, Y)))
			{
				for (int32 I : *L)
				{
					const int32 State = StateOf(Signals[I], Now);
					if (Showing[I] == State)
					{
						continue;
					}
					Showing[I] = State;
					int32 K = 0;
					for (UInstancedStaticMeshComponent* Comp : {LampRed.Get(), LampAmber.Get(), LampGreen.Get()})
					{
						FTransform T;
						Comp->GetInstanceTransform(I, T, true);
						T.SetScale3D(K == State ? FVector(1) : FVector(0.01));
						Comp->UpdateInstanceTransform(I, T, true, true, true);
						++K;
					}
				}
			}
		}
	}
}

void ALLCity::UpdateLamps(const FVector& Eye)
{
	const FVector2D P = LL::ToMap(Eye);
	const FIntPoint C(FMath::FloorToInt32(P.X / 20), FMath::FloorToInt32(P.Y / 20));
	const float Night = ALLSky::NightAmount(this);
	if (C == LastLampCell && Night > 0.05f)
	{
		return;
	}
	LastLampCell = Night > 0.05f ? C : FIntPoint(MAX_int32, 0);
	TArray<TPair<double, FVector>> Near;
	if (Night > 0.05f)
	{
		const FIntPoint G(FMath::FloorToInt32(P.X / LampCell), FMath::FloorToInt32(P.Y / LampCell));
		for (int32 X = -1; X <= 1; ++X)
		{
			for (int32 Y = -1; Y <= 1; ++Y)
			{
				if (const TArray<FVector>* L = LampGrid.Find(G + FIntPoint(X, Y)))
				{
					for (const FVector& V : *L)
					{
						Near.Emplace(FVector::DistSquared(V, Eye), V);
					}
				}
			}
		}
		Near.Sort([](const TPair<double, FVector>& A, const TPair<double, FVector>& B) { return A.Key < B.Key; });
	}
	for (int32 I = 0; I < LampLights.Num(); ++I)
	{
		const bool bOn = I < Near.Num();
		LampLights[I]->SetVisibility(bOn);
		if (bOn)
		{
			LampLights[I]->SetWorldLocation(Near[I].Value);
			LampLights[I]->SetIntensity(230000.f * Night);  // about 5 lux on the road underneath; the moon gives a third of one
		}
	}
}

void ALLCity::Tick(float Delta)
{
	Super::Tick(Delta);
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (PC->PlayerCameraManager)
		{
			const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
			UpdateLamps(Eye);
			// Wait until there's a real view to work from.
			if ((StreamClock += Delta) > 0.05f && !Eye.IsNearlyZero())
			{
				StreamClock = 0;
				Stream(Eye, PC->PlayerCameraManager->GetCameraRotation().Vector());
			}
		}
	}
	if ((SignalClock += Delta) > 0.4f)
	{
		SignalClock = 0;
		UpdateSignals();
	}
}
