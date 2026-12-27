#include "LLWorld.h"

#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLWorld, Log, All);

namespace LL
{
	bool ReadText(const FString& Relative, FString& Out)
	{
		return FFileHelper::LoadFileToString(Out, *(FPaths::ProjectContentDir() / Relative));
	}

	TSharedPtr<FJsonValue> ReadJson(const FString& Relative)
	{
		FString Text;
		TSharedPtr<FJsonValue> Value;
		if (!ReadText(Relative, Text) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Value))
		{
			UE_LOG(LogLLWorld, Error, TEXT("Couldn't read %s"), *Relative);
		}
		return Value;
	}
}

namespace
{
	struct FReader
	{
		TArray<uint8> Bytes;
		int64 At = 0;
		bool Open(const TCHAR* Name, const char* Magic)
		{
			if (!FFileHelper::LoadFileToArray(Bytes, *(FPaths::ProjectContentDir() / TEXT("World") / Name)) || Bytes.Num() < 8 || FMemory::Memcmp(Bytes.GetData(), Magic, 4) != 0)
			{
				UE_LOG(LogLLWorld, Error, TEXT("World file missing or damaged: %s"), Name);
				return false;
			}
			At = 4;
			return true;
		}
		template <class T> T Take() { T V; FMemory::Memcpy(&V, Bytes.GetData() + At, sizeof(T)); At += sizeof(T); return V; }
		template <class T> void Take(TArray<T>& Out, int32 N) { Out.SetNumUninitialized(N); FMemory::Memcpy(Out.GetData(), Bytes.GetData() + At, int64(N) * sizeof(T)); At += int64(N) * sizeof(T); }
	};
}

ULLWorld* ULLWorld::Get(const UObject* Context)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<ULLWorld>() : nullptr;
}

void ULLWorld::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const double T = FPlatformTime::Seconds();
	LoadTerrain();
	LoadRoads();
	LoadBlocks();
	LoadWalks();
	LoadLists();
	bReady = Heights.Num() > 0 && Edges.Num() > 0;
	UE_LOG(LogLLWorld, Display, TEXT("LL world: %d road pieces, %d buildings, %d bus stops, %d places in %.2fs"), Edges.Num(), Blocks.Num(), Stops.Num(), Places.Num(), FPlatformTime::Seconds() - T);
}

void ULLWorld::LoadTerrain()
{
	FReader R;
	if (R.Open(TEXT("terrain.bin"), "LLT1"))
	{
		GridX = R.Take<int32>();
		GridY = R.Take<int32>();
		GridX0 = R.Take<float>();
		GridY0 = R.Take<float>();
		GridC = R.Take<float>();
		R.Take(Heights, GridX * GridY);
	}
}

float ULLWorld::Ground(double X, double Y) const
{
	if (!Heights.Num())
	{
		return 0;
	}
	const double FX = FMath::Clamp((X - GridX0) / GridC, 0.0, GridX - 1.001), FY = FMath::Clamp((Y - GridY0) / GridC, 0.0, GridY - 1.001);
	const int32 I = int32(FX), J = int32(FY);
	const float U = FX - I, V = FY - J;
	const int16* H = Heights.GetData() + int64(J) * GridX + I;
	const float A = H[0], B = H[1], C = H[GridX], D = H[GridX + 1];
	return 0.05f * (U >= V ? A + (B - A) * U + (D - B) * V : A + (D - C) * U + (C - A) * V);
}

void ULLWorld::LoadRoads()
{
	FReader R;
	if (!R.Open(TEXT("roads.bin"), "LLR1"))
	{
		return;
	}
	const int32 NN = R.Take<int32>(), NE = R.Take<int32>(), NP = R.Take<int32>(), Blob = R.Take<int32>();
	R.Take(Nodes, NN);
	R.Take(RoadPoints, NP);
	Edges.SetNum(NE);
	NodeEdges.SetNum(NN);
	for (int32 E = 0; E < NE; ++E)
	{
		FLLRoadEdge& D = Edges[E];
		D.A = R.Take<int32>();
		D.B = R.Take<int32>();
		D.First = R.Take<int32>();
		D.Num = R.Take<int32>();
		D.Length = R.Take<float>();
		D.Width = R.Take<float>();
		D.Lanes = R.Take<uint8>();
		D.Rank = R.Take<uint8>();
		D.Flags = R.Take<uint8>();
		D.Speed = R.Take<uint8>();
		D.Name = R.Take<int32>();
		NodeEdges[D.A].Add(E);
		if (D.B != D.A)
		{
			NodeEdges[D.B].Add(E);
		}
		for (int32 S = 0; S + 1 < D.Num; ++S)
		{
			const FVector3f& P = RoadPoints[D.First + S];
			const FVector3f& Q = RoadPoints[D.First + S + 1];
			const int32 X0 = FMath::FloorToInt32(FMath::Min(P.X, Q.X) / RoadCell), X1 = FMath::FloorToInt32(FMath::Max(P.X, Q.X) / RoadCell);
			const int32 Y0 = FMath::FloorToInt32(FMath::Min(P.Y, Q.Y) / RoadCell), Y1 = FMath::FloorToInt32(FMath::Max(P.Y, Q.Y) / RoadCell);
			for (int32 X = X0; X <= X1; ++X)
			{
				for (int32 Y = Y0; Y <= Y1; ++Y)
				{
					RoadGrid.FindOrAdd(CellKey(X, Y)).Add(FIntPoint(E, S));
				}
			}
		}
	}
	const FUTF8ToTCHAR Names(reinterpret_cast<const ANSICHAR*>(R.Bytes.GetData() + R.At), Blob);
	FString(Names.Length(), Names.Get()).ParseIntoArray(RoadNames, TEXT("\n"), false);
}

void ULLWorld::LoadBlocks()
{
	FReader R;
	if (!R.Open(TEXT("blocks.bin"), "LLB1"))
	{
		return;
	}
	const int32 N = R.Take<int32>();
	Blocks.SetNum(N);
	BlockPoints.Reserve(N * 9);
	for (int32 K = 0; K < N; ++K)
	{
		FLLBlock& B = Blocks[K];
		const float X = R.Take<float>(), Y = R.Take<float>();
		B.Height = R.Take<float>();
		B.Ground = R.Take<float>();
		B.Kind = R.Take<uint8>();
		B.Num = R.Take<uint8>();
		B.First = BlockPoints.Num();
		B.Box.Init();
		for (int32 I = 0; I < B.Num; ++I)
		{
			const float PX = X + R.Take<uint16>() * 0.1f, PY = Y + R.Take<uint16>() * 0.1f;
			BlockPoints.Emplace(PX, PY);
			B.Box += FVector2f(PX, PY);
		}
		for (int32 GX = FMath::FloorToInt32(B.Box.Min.X / BlockCell); GX <= FMath::FloorToInt32(B.Box.Max.X / BlockCell); ++GX)
		{
			for (int32 GY = FMath::FloorToInt32(B.Box.Min.Y / BlockCell); GY <= FMath::FloorToInt32(B.Box.Max.Y / BlockCell); ++GY)
			{
				BlockGrid.FindOrAdd(CellKey(GX, GY)).Add(K);
			}
		}
	}
}

void ULLWorld::LoadLists()
{
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	TSharedPtr<FJsonValue> V = LL::ReadJson(TEXT("World/stops.json"));
	if (V.IsValid() && V->TryGetArray(List))
	{
		for (const TSharedPtr<FJsonValue>& E : *List)
		{
			const TSharedPtr<FJsonObject>& O = E->AsObject();
			FLLStopInfo& S = Stops.AddDefaulted_GetRef();
			S.Code = O->GetStringField(TEXT("c"));
			S.Name = O->GetStringField(TEXT("n"));
			S.Pos = FVector2D(O->GetNumberField(TEXT("x")), O->GetNumberField(TEXT("y")));
			S.Dir = FVector2D(O->GetNumberField(TEXT("dx")), O->GetNumberField(TEXT("dy"))).GetSafeNormal();
			S.Half = O->GetNumberField(TEXT("h"));
			S.bShelter = O->GetNumberField(TEXT("s")) > 0;
			StopByCode.Add(S.Code, Stops.Num() - 1);
		}
	}
	auto ReadPlaces = [](const TCHAR* File, TArray<FLLPlace>& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		TSharedPtr<FJsonValue> J = LL::ReadJson(File);
		if (J.IsValid() && J->TryGetArray(L))
		{
			for (const TSharedPtr<FJsonValue>& E : *L)
			{
				const TSharedPtr<FJsonObject>& O = E->AsObject();
				FLLPlace& P = Out.AddDefaulted_GetRef();
				P.Name = O->GetStringField(TEXT("n"));
				P.Pos = FVector2D(O->GetNumberField(TEXT("x")), O->GetNumberField(TEXT("y")));
				O->TryGetStringField(TEXT("s"), P.Stage);
				O->TryGetStringField(TEXT("o"), P.Operator);
				O->TryGetStringField(TEXT("w"), P.Web);
				O->TryGetStringField(TEXT("t"), P.Town);
				O->TryGetStringField(TEXT("m"), P.Station);
			}
		}
	};
	ReadPlaces(TEXT("World/places.json"), Places);
	ReadPlaces(TEXT("World/stations.json"), Stations);
}

float ULLWorld::Seg(const FVector2D& P, const FVector2D& A, const FVector2D& B, float& T)
{
	const FVector2D D = B - A;
	const double L = D.SizeSquared();
	T = L > 1e-9 ? FMath::Clamp(FVector2D::DotProduct(P - A, D) / L, 0.0, 1.0) : 0.0;
	return FVector2D::Distance(P, A + D * T);
}

bool ULLWorld::NearestRoad(const FVector2D& P, int32 MinRank, float MaxDistance, FLLRoadHit& Out, float NearZ) const
{
	float Best = MaxDistance;
	bool bFound = false;
	const int32 R = FMath::CeilToInt32(MaxDistance / RoadCell);
	const int32 CX = FMath::FloorToInt32(P.X / RoadCell), CY = FMath::FloorToInt32(P.Y / RoadCell);
	for (int32 X = CX - R; X <= CX + R; ++X)
	{
		for (int32 Y = CY - R; Y <= CY + R; ++Y)
		{
			const TArray<FIntPoint>* Cell = RoadGrid.Find(CellKey(X, Y));
			if (!Cell)
			{
				continue;
			}
			for (const FIntPoint& ES : *Cell)
			{
				const FLLRoadEdge& E = Edges[ES.X];
				if (E.Rank < MinRank)
				{
					continue;
				}
				const FVector3f& A = RoadPoints[E.First + ES.Y];
				const FVector3f& B = RoadPoints[E.First + ES.Y + 1];
				float T;
				float D = Seg(P, FVector2D(A.X, A.Y), FVector2D(B.X, B.Y), T);
				const float H = FMath::Lerp(A.Z, B.Z, T);
				if (NearZ > -900 && FMath::Abs(Ground(P.X, P.Y) + H - NearZ) > 2.2f)
				{
					continue;
				}
				if (D < Best)
				{
					Best = D;
					bFound = true;
					Out.Edge = ES.X;
					Out.Distance = D;
					Out.Height = H;
					Out.Dir = FVector2D(B.X - A.X, B.Y - A.Y).GetSafeNormal();
					Out.Point = FMath::Lerp(FVector2D(A.X, A.Y), FVector2D(B.X, B.Y), T);
					Out.Side = FVector2D::DotProduct(P - Out.Point, LL::LeftOf(Out.Dir));
					float S = 0;
					for (int32 K = 0; K < ES.Y; ++K)
					{
						S += FVector2f::Distance(FVector2f(RoadPoints[E.First + K]), FVector2f(RoadPoints[E.First + K + 1]));
					}
					Out.Along = S + T * FVector2f::Distance(FVector2f(A), FVector2f(B));
				}
			}
		}
	}
	return bFound;
}

float ULLWorld::Surface(double X, double Y, float NearZ) const
{
	const float G = Ground(X, Y);
	const FVector2D P(X, Y);
	float Best = G, Gap = FMath::Abs(NearZ - G);
	const TArray<FIntPoint>* Cell = RoadGrid.Find(CellKey(FMath::FloorToInt32(X / RoadCell), FMath::FloorToInt32(Y / RoadCell)));
	if (Cell)
	{
		for (const FIntPoint& ES : *Cell)
		{
			const FLLRoadEdge& E = Edges[ES.X];
			const FVector3f& A = RoadPoints[E.First + ES.Y];
			const FVector3f& B = RoadPoints[E.First + ES.Y + 1];
			if (FMath::Max(A.Z, B.Z) < 0.05f)
			{
				continue;
			}
			float T;
			if (Seg(P, FVector2D(A.X, A.Y), FVector2D(B.X, B.Y), T) < E.Width * 0.5f + 0.6f)
			{
				const float Z = G + FMath::Lerp(A.Z, B.Z, T);
				if (FMath::Abs(Z - NearZ) < Gap)
				{
					Gap = FMath::Abs(Z - NearZ);
					Best = Z;
				}
			}
		}
	}
	return Best;
}

void ULLWorld::SetPlaza(const FVector2D& Mid, float Radius, float Up)
{
	PlazaMid = Mid;
	PlazaRadius = Radius;
	if (Radius > 0)
	{
		const float E = Ground(Mid.X + Radius, Mid.Y), W = Ground(Mid.X - Radius, Mid.Y), N = Ground(Mid.X, Mid.Y + Radius), S = Ground(Mid.X, Mid.Y - Radius);
		PlazaSlope = FVector2D(E - W, N - S) / (2 * Radius);
		PlazaTop = (E + W + N + S) * 0.25f + Up;
	}
}

float ULLWorld::Floor(double X, double Y) const
{
	const FVector2D O = FVector2D(X, Y) - PlazaMid;
	return O.SizeSquared() < FMath::Square(PlazaRadius) ? PlazaTop + float(FVector2D::DotProduct(O, PlazaSlope)) : Ground(X, Y) + (Paved(FVector2D(X, Y)) ? 0.115f : 0.01f);
}

void ULLWorld::LoadWalks()
{
	FReader R;
	if (!R.Open(TEXT("walks.bin"), "LLW2"))
	{
		return;
	}
	Walks.SetNum(R.Take<int32>());
	for (int32 K = 0; K < Walks.Num(); ++K)
	{
		FWalk& W = Walks[K];
		const float X = R.Take<float>(), Y = R.Take<float>();
		W.Width = R.Take<float>();
		W.Num = R.Take<uint16>();
		W.First = WalkPoints.Num();
		for (int32 I = 0; I < W.Num; ++I)
		{
			const float PX = X + R.Take<uint16>() * 0.1f, PY = Y + R.Take<uint16>() * 0.1f;
			WalkPoints.Emplace(PX, PY);
		}
		auto Enter = [&](const FBox2f& B, int32 S)
		{
			for (int32 GX = FMath::FloorToInt32(B.Min.X / BlockCell); GX <= FMath::FloorToInt32(B.Max.X / BlockCell); ++GX)
			{
				for (int32 GY = FMath::FloorToInt32(B.Min.Y / BlockCell); GY <= FMath::FloorToInt32(B.Max.Y / BlockCell); ++GY)
				{
					WalkGrid.FindOrAdd(CellKey(GX, GY)).Add(FIntPoint(K, S));
				}
			}
		};
		const TConstArrayView<FVector2f> P(WalkPoints.GetData() + W.First, W.Num);
		if (W.Width <= 0)
		{
			FBox2f B(ForceInit);
			for (const FVector2f& Q : P)
			{
				B += Q;
			}
			Enter(B, INDEX_NONE);
			continue;
		}
		for (int32 S = 0; S + 1 < W.Num; ++S)
		{
			FBox2f B(ForceInit);
			B += P[S];
			B += P[S + 1];
			Enter(B.ExpandBy(W.Width * 0.5f), S);
		}
	}
	R.Take(Decks, R.Take<int32>());
	for (int32 K = 0; K < Decks.Num(); ++K)
	{
		const FDeck& Q = Decks[K];
		FBox2f B(ForceInit);
		B += Q.A;
		B += Q.B;
		B = B.ExpandBy(Q.Half + DeckEase);
		for (int32 GX = FMath::FloorToInt32(B.Min.X / BlockCell); GX <= FMath::FloorToInt32(B.Max.X / BlockCell); ++GX)
		{
			for (int32 GY = FMath::FloorToInt32(B.Min.Y / BlockCell); GY <= FMath::FloorToInt32(B.Max.Y / BlockCell); ++GY)
			{
				DeckGrid.FindOrAdd(CellKey(GX, GY)).Add(K);
			}
		}
	}
}

float ULLWorld::Overhead(const FVector2D& P, float Level) const
{
	float Top = 1e6f;
	if (const TArray<int32>* Cell = DeckGrid.Find(CellKey(FMath::FloorToInt32(P.X / BlockCell), FMath::FloorToInt32(P.Y / BlockCell))))
	{
		const float G = Ground(P.X, P.Y);
		for (int32 K : *Cell)
		{
			const FDeck& Q = Decks[K];
			float T;
			const float Away = Seg(P, FVector2D(Q.A), FVector2D(Q.B), T) - Q.Half, Under = G + Q.Under;
			if (Away < DeckEase && Under > Level + 3.f)
			{
				Top = FMath::Min(Top, Under - 0.5f + 4.f * FMath::SmoothStep(1.5f, DeckEase, Away));
			}
		}
	}
	return Top;
}

bool ULLWorld::Paved(const FVector2D& P) const
{
	FLLRoadHit Road;
	if (NearestRoad(P, 1, 18, Road))
	{
		const FLLRoadEdge& E = Edges[Road.Edge];
		const float Kerb = E.Width * 0.5f;
		if (Road.Distance < Kerb && Road.Height < 0.3f)
		{
			return false;
		}
		// The map builder lays a pavement along every ordinary road: both sides, or the left of a one-way street.
		if (E.Rank >= 3 && E.Rank <= 7 && Road.Height < 0.3f && Road.Distance < Kerb + 2.1f && (!E.OneWay() || Road.Side > 0))
		{
			return true;
		}
	}
	const TArray<FIntPoint>* Cell = WalkGrid.Find(CellKey(FMath::FloorToInt32(P.X / BlockCell), FMath::FloorToInt32(P.Y / BlockCell)));
	if (!Cell)
	{
		return false;
	}
	for (const FIntPoint& K : *Cell)
	{
		const FWalk& W = Walks[K.X];
		const FVector2f* Q = WalkPoints.GetData() + W.First;
		if (K.Y != INDEX_NONE)
		{
			float T;
			if (Seg(P, FVector2D(Q[K.Y]), FVector2D(Q[K.Y + 1]), T) < W.Width * 0.5f)
			{
				return true;
			}
			continue;
		}
		bool bIn = false;
		for (int32 I = 0, J = W.Num - 1; I < W.Num; J = I++)
		{
			if ((Q[I].Y > P.Y) != (Q[J].Y > P.Y) && P.X < (Q[J].X - Q[I].X) * (P.Y - Q[I].Y) / (Q[J].Y - Q[I].Y) + Q[I].X)
			{
				bIn = !bIn;
			}
		}
		if (bIn)
		{
			return true;
		}
	}
	return false;
}

void ULLWorld::OnEdge(int32 Edge, float Along, float Side, FVector2D& Pos, FVector2D& Dir, float& Height) const
{
	const FLLRoadEdge& E = Edges[Edge];
	float S = FMath::Clamp(Along, 0.f, E.Length);
	for (int32 K = 0; K + 1 < E.Num; ++K)
	{
		const FVector3f& A = RoadPoints[E.First + K];
		const FVector3f& B = RoadPoints[E.First + K + 1];
		const float L = FVector2f::Distance(FVector2f(A), FVector2f(B));
		if (S <= L || K + 2 == E.Num)
		{
			const float T = L > 0.001f ? FMath::Min(S / L, 1.f) : 0.f;
			Dir = FVector2D(B.X - A.X, B.Y - A.Y).GetSafeNormal();
			Pos = FMath::Lerp(FVector2D(A.X, A.Y), FVector2D(B.X, B.Y), T) + LL::LeftOf(Dir) * Side;
			Height = FMath::Lerp(A.Z, B.Z, T);
			return;
		}
		S -= L;
	}
}

float ULLWorld::LaneSide(const FLLRoadEdge& E, int32 Lane, bool bForward) const
{
	// Singapore drives on the left. Lane 0 is the one beside the kerb.
	const float Margin = E.Rank >= 5 ? 0.45f : 0.15f;
	if (E.OneWay())
	{
		const float W = (E.Width - 2 * Margin) / E.Lanes;
		return E.Width * 0.5f - Margin - W * (FMath::Min<int32>(Lane, E.Lanes - 1) + 0.5f);
	}
	const int32 Half = FMath::Max(1, E.Lanes / 2);
	const float W = (E.Width * 0.5f - Margin) / Half;
	const float S = E.Width * 0.5f - Margin - W * (FMath::Min(Lane, Half - 1) + 0.5f);
	return bForward ? S : -S;
}

bool ULLWorld::RouteBetween(const FVector2D& From, const FVector2D& FromDir, const FVector2D& To, const FVector2D& ToDir, TArray<FVector2D>& Out) const
{
	FLLRoadHit HA, HB;
	if (!NearestRoad(From, 3, 40, HA) || !NearestRoad(To, 3, 40, HB))
	{
		return false;
	}
	const bool FwdA = Edges[HA.Edge].OneWay() || FVector2D::DotProduct(HA.Dir, FromDir) >= 0;
	const bool FwdB = Edges[HB.Edge].OneWay() || FVector2D::DotProduct(HB.Dir, ToDir) >= 0;
	struct FStep { float Cost; int32 Node; int32 Via; bool operator<(const FStep& O) const { return Cost < O.Cost; } };
	TMap<int32, FIntPoint> Came;  // node -> (edge, previous node)
	TMap<int32, float> Cost;
	TArray<FStep> Heap;
	const int32 Start = FwdA ? Edges[HA.Edge].B : Edges[HA.Edge].A;
	const int32 Goal = FwdB ? Edges[HB.Edge].A : Edges[HB.Edge].B;
	const FVector2D GoalPos(Nodes[Goal].X, Nodes[Goal].Y);
	auto Guess = [&](int32 N) { return FVector2D::Distance(FVector2D(Nodes[N].X, Nodes[N].Y), GoalPos) * 0.8f; };
	Cost.Add(Start, 0);
	Heap.HeapPush(FStep{float(Guess(Start)), Start, HA.Edge});
	bool bFound = false;
	int32 Tries = 0;
	while (Heap.Num() && ++Tries < 60000)
	{
		FStep S;
		Heap.HeapPop(S);
		if (S.Node == Goal)
		{
			bFound = true;
			break;
		}
		const float Base = Cost[S.Node];
		if (S.Cost > Base + Guess(S.Node) + 0.01f)
		{
			continue;
		}
		const FLLRoadEdge& Prev = Edges[S.Via];
		const bool bPrevFwd = Prev.B == S.Node;
		const FVector3f& PA = RoadPoints[bPrevFwd ? Prev.First + Prev.Num - 2 : Prev.First + 1];
		const FVector3f& PB = RoadPoints[bPrevFwd ? Prev.First + Prev.Num - 1 : Prev.First];
		const FVector2D InDir = FVector2D(PB.X - PA.X, PB.Y - PA.Y).GetSafeNormal();
		for (int32 EI : NodeEdges[S.Node])
		{
			const FLLRoadEdge& E = Edges[EI];
			const bool bFwd = E.A == S.Node;
			if ((!bFwd && E.OneWay()) || EI == S.Via || E.Covered())
			{
				continue;
			}
			const FVector3f& QA = RoadPoints[bFwd ? E.First : E.First + E.Num - 1];
			const FVector3f& QB = RoadPoints[bFwd ? E.First + 1 : E.First + E.Num - 2];
			const float Turn = FVector2D::DotProduct(InDir, FVector2D(QB.X - QA.X, QB.Y - QA.Y).GetSafeNormal());
			if (Turn < -0.75f)
			{
				continue;  // a bus can't fold back on itself
			}
			const float Slow = E.Rank >= 5 ? 0.8f : E.Rank >= 4 ? 1.0f : E.Rank >= 3 ? 1.35f : 3.2f;
			const float C = Base + E.Length * Slow + (Turn < 0.5f ? 45.f : Turn < 0.85f ? 14.f : 0.f);
			const int32 Next = bFwd ? E.B : E.A;
			float* Old = Cost.Find(Next);
			if (!Old || C < *Old)
			{
				Cost.Add(Next, C);
				Came.Add(Next, FIntPoint(EI, S.Node));
				Heap.HeapPush(FStep{float(C + Guess(Next)), Next, EI});
			}
		}
	}
	if (!bFound)
	{
		return false;
	}
	TArray<TPair<int32, bool>> Chain;
	for (int32 N = Goal; N != Start;)
	{
		const FIntPoint C = Came[N];
		Chain.Insert({C.X, Edges[C.X].B == N && Edges[C.X].A == C.Y}, 0);
		N = C.Y;
	}
	Out.Reset();
	auto Lay = [&](int32 EI, bool bFwd, float S0, float S1)
	{
		const FLLRoadEdge& E = Edges[EI];
		const float Side = LaneSide(E, 0, bFwd);
		const int32 Steps = FMath::Max(1, FMath::CeilToInt32(FMath::Abs(S1 - S0) / 4.f));
		for (int32 K = 0; K <= Steps; ++K)
		{
			FVector2D P, D;
			float H;
			OnEdge(EI, FMath::Lerp(S0, S1, float(K) / Steps), Side, P, D, H);
			if (!Out.Num() || FVector2D::Distance(Out.Last(), P) > 1.0)
			{
				Out.Add(P);
			}
		}
	};
	Lay(HA.Edge, FwdA, HA.Along, FwdA ? Edges[HA.Edge].Length : 0.f);
	for (const auto& C : Chain)
	{
		// Leave the corners to the smoothing below: start and end each piece a little way in.
		const float L = Edges[C.Key].Length, Trim = FMath::Min(6.f, L * 0.3f);
		Lay(C.Key, C.Value, C.Value ? Trim : L - Trim, C.Value ? L - Trim : Trim);
	}
	Lay(HB.Edge, FwdB, FwdB ? 0.f : Edges[HB.Edge].Length, HB.Along);
	for (int32 Pass = 0; Pass < 5; ++Pass)
	{
		for (int32 I = 1; I + 1 < Out.Num(); ++I)
		{
			Out[I] = Out[I] * 0.5 + (Out[I - 1] + Out[I + 1]) * 0.25;
		}
	}
	return Out.Num() > 2;
}

bool ULLWorld::Route(const FLLStopInfo& From, const FLLStopInfo& To, TArray<FVector2D>& Out) const
{
	return RouteBetween(From.Pos, From.Dir, To.Pos, To.Dir, Out);
}

bool ULLWorld::InsideBlock(const FVector2D& P) const
{
	const TArray<int32>* Cell = BlockGrid.Find(CellKey(FMath::FloorToInt32(P.X / BlockCell), FMath::FloorToInt32(P.Y / BlockCell)));
	if (!Cell)
	{
		return false;
	}
	for (int32 K : *Cell)
	{
		const FLLBlock& B = Blocks[K];
		if (P.X < B.Box.Min.X || P.X > B.Box.Max.X || P.Y < B.Box.Min.Y || P.Y > B.Box.Max.Y)
		{
			continue;
		}
		bool bIn = false;
		for (int32 I = 0, J = B.Num - 1; I < B.Num; J = I++)
		{
			const FVector2f& A = BlockPoints[B.First + I];
			const FVector2f& C = BlockPoints[B.First + J];
			if ((A.Y > P.Y) != (C.Y > P.Y) && P.X < (C.X - A.X) * (P.Y - A.Y) / (C.Y - A.Y) + A.X)
			{
				bIn = !bIn;
			}
		}
		if (bIn)
		{
			return true;
		}
	}
	return false;
}

bool ULLWorld::PushOut(FVector2D& P, float Radius, float Z, FVector2D* Normal) const
{
	bool bHit = false;
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		for (int32 GX = FMath::FloorToInt32((P.X - Radius) / BlockCell); GX <= FMath::FloorToInt32((P.X + Radius) / BlockCell); ++GX)
		{
			for (int32 GY = FMath::FloorToInt32((P.Y - Radius) / BlockCell); GY <= FMath::FloorToInt32((P.Y + Radius) / BlockCell); ++GY)
			{
				const TArray<int32>* Cell = BlockGrid.Find(CellKey(GX, GY));
				if (!Cell)
				{
					continue;
				}
				for (int32 K : *Cell)
				{
					const FLLBlock& B = Blocks[K];
					if (P.X < B.Box.Min.X - Radius || P.X > B.Box.Max.X + Radius || P.Y < B.Box.Min.Y - Radius || P.Y > B.Box.Max.Y + Radius || Z > B.Ground + B.Height)
					{
						continue;
					}
					bool bIn = false;
					float Best = 1e9f;
					FVector2D Close = P;
					for (int32 I = 0, J = B.Num - 1; I < B.Num; J = I++)
					{
						const FVector2D A(BlockPoints[B.First + I]), C(BlockPoints[B.First + J]);
						if ((A.Y > P.Y) != (C.Y > P.Y) && P.X < (C.X - A.X) * (P.Y - A.Y) / (C.Y - A.Y) + A.X)
						{
							bIn = !bIn;
						}
						float T;
						const float D = Seg(P, A, C, T);
						if (D < Best)
						{
							Best = D;
							Close = FMath::Lerp(A, C, T);
						}
					}
					if (bIn || Best < Radius)
					{
						FVector2D N = (P - Close).GetSafeNormal() * (bIn ? -1.0 : 1.0);
						if (N.IsNearlyZero())
						{
							N = (P - FVector2D(B.Box.GetCenter())).GetSafeNormal();
						}
						P = Close + N * (Radius + 0.01f);
						bHit = true;
						if (Normal)
						{
							*Normal = N;
						}
					}
				}
			}
		}
	}
	return bHit;
}

void ULLWorld::BlocksIn(const FBox2D& Box, TArray<int32>& Out) const
{
	TSet<int32> Seen;
	for (int32 GX = FMath::FloorToInt32(Box.Min.X / BlockCell); GX <= FMath::FloorToInt32(Box.Max.X / BlockCell); ++GX)
	{
		for (int32 GY = FMath::FloorToInt32(Box.Min.Y / BlockCell); GY <= FMath::FloorToInt32(Box.Max.Y / BlockCell); ++GY)
		{
			if (const TArray<int32>* Cell = BlockGrid.Find(CellKey(GX, GY)))
			{
				for (int32 K : *Cell)
				{
					if (!Seen.Contains(K))
					{
						Seen.Add(K);
						Out.Add(K);
					}
				}
			}
		}
	}
}

float ULLWorld::RoofNear(const FVector2D& P, float Radius) const
{
	TArray<int32> Near;
	BlocksIn(FBox2D(P - FVector2D(Radius), P + FVector2D(Radius)), Near);
	float Top = 0;
	for (int32 K : Near)
	{
		const FLLBlock& B = Blocks[K];
		if (FBox2D(FVector2D(B.Box.Min), FVector2D(B.Box.Max)).ComputeSquaredDistanceToPoint(P) < Radius * Radius)
		{
			Top = FMath::Max(Top, B.Ground + B.Height);
		}
	}
	return Top;
}

const FLLStopInfo* ULLWorld::FindStop(const FString& Code) const
{
	const int32* I = StopByCode.Find(Code);
	return I ? &Stops[*I] : nullptr;
}

const FLLStopInfo* ULLWorld::NearestStop(const FVector2D& P, float MaxDistance, const FString& Except) const
{
	const FLLStopInfo* Best = nullptr;
	double D = MaxDistance * MaxDistance;
	for (const FLLStopInfo& S : Stops)
	{
		const double E = FVector2D::DistSquared(S.Pos, P);
		if (E < D && S.Code != Except)
		{
			D = E;
			Best = &S;
		}
	}
	return Best;
}
