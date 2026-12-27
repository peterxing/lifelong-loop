#include "LLTraffic.h"

#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "LLCity.h"
#include "LLWorld.h"

ALLTraffic::ALLTraffic()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ALLTraffic::Make(FCar& C, int32 Seed)
{
	static const TPair<const TCHAR*, float> Kinds[] = {{TEXT("Car_A"), 4.2f}, {TEXT("Car_B"), 4.7f}, {TEXT("Taxi"), 4.7f}, {TEXT("Car_C"), 4.6f}, {TEXT("Car_D"), 3.9f}, {TEXT("Car_B"), 4.7f}, {TEXT("Van"), 4.9f}, {TEXT("CityBus"), 12.f}, {TEXT("Car_A"), 4.2f}, {TEXT("Lorry"), 7.f}, {TEXT("Motorbike"), 2.1f}, {TEXT("Taxi"), 4.7f}};
	const auto& K = Kinds[Seed % UE_ARRAY_COUNT(Kinds)];
	C.Length = K.Value;
	UStaticMesh* Body = ALLCity::Kit(TEXT("vehicles"), K.Key, true);
	auto Add = [&](UStaticMesh* M, const FVector& At)
	{
		UStaticMeshComponent* P = NewObject<UStaticMeshComponent>(this);
		P->SetupAttachment(RootComponent);
		P->SetStaticMesh(M);
		P->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		P->SetUsingAbsoluteLocation(true);
		P->SetUsingAbsoluteRotation(true);
		P->RegisterComponent();
		P->ComponentTags.Add(FName(*At.ToString()));
		Keep.Add(P);
		C.Parts.Add(P);
		return P;
	};
	if (!Body)
	{
		UStaticMeshComponent* P = Add(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")), FVector::ZeroVector);
		P->SetWorldScale3D(FVector(1.7, C.Length, 1.3));
		return;
	}
	Add(Body, FVector::ZeroVector);
	static TSharedPtr<FJsonValue> Book = LL::ReadJson(TEXT("Data/parts.json"));
	const TSharedPtr<FJsonObject>*Root = nullptr, *Me = nullptr, *List = nullptr;
	if (Book.IsValid() && Book->TryGetObject(Root) && (*Root)->TryGetObjectField(FString(TEXT("SM_")) + K.Key, Me) && (*Me)->TryGetObjectField(TEXT("parts"), List))
	{
		for (const auto& P : (*List)->Values)
		{
			const TArray<TSharedPtr<FJsonValue>>& A = P.Value->AsArray();
			if (UStaticMesh* M = ALLCity::Kit(TEXT("vehicles"), FString(K.Key) + TEXT("__") + FString(P.Key), true))
			{
				Add(M, FVector(A[0]->AsNumber() * 100, -A[1]->AsNumber() * 100, A[2]->AsNumber() * 100));
			}
		}
	}
}

void ALLTraffic::SetCount(int32 N)
{
	while (Cars.Num() > N)
	{
		for (auto& P : Cars.Last().Parts)
		{
			if (P.IsValid())
			{
				Keep.Remove(P.Get());
				P->DestroyComponent();
			}
		}
		Cars.Pop();
	}
	while (Cars.Num() < N)
	{
		FCar& C = Cars.AddDefaulted_GetRef();
		Make(C, Cars.Num() - 1);
		C.Want = FMath::FRandRange(8.5f, 13.5f);
		Drop(C, true);
	}
}

bool ALLTraffic::Drop(FCar& C, bool bAnywhere)
{
	const ULLWorld* W = ULLWorld::Get(this);
	if (!W || !W->bReady)
	{
		return false;
	}
	for (int32 Try = 0; Try < 14; ++Try)
	{
		const float A = FMath::FRand() * 2 * PI, R = bAnywhere ? FMath::FRandRange(40.f, 330.f) : FMath::FRandRange(190.f, 340.f);
		FLLRoadHit H;
		if (!W->NearestRoad(Focus + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R, 3, 60, H) || W->Edges[H.Edge].Covered() || W->Edges[H.Edge].Length < 12)
		{
			continue;
		}
		const FLLRoadEdge& E = W->Edges[H.Edge];
		C.Edge = H.Edge;
		C.bForward = E.OneWay() || FMath::RandBool();
		C.Along = H.Along;
		C.Lane = FMath::RandRange(0, FMath::Max(0, (E.OneWay() ? E.Lanes : E.Lanes / 2) - 1));
		C.Speed = 7;
		FVector2D P, D;
		float Z;
		W->OnEdge(C.Edge, C.Along, W->LaneSide(E, C.Lane, C.bForward), P, D, Z);
		bool bFree = !bBig || FVector2D::Distance(P, BigPos) > 30;
		for (const FCar& O : Cars)
		{
			bFree &= &O == &C || FVector2D::DistSquared(O.Pos, P) > 180;
		}
		if (bFree)
		{
			C.Pos = P;
			C.Dir = C.bForward ? D : -D;
			C.Yaw = LL::YawOf(C.Dir);
			return true;
		}
	}
	C.Edge = INDEX_NONE;
	return false;
}

int32 ALLTraffic::NextEdge(const FCar& C, bool& bForward) const
{
	const ULLWorld* W = ULLWorld::Get(this);
	const FLLRoadEdge& E = W->Edges[C.Edge];
	const int32 Node = C.bForward ? E.B : E.A;
	int32 Best = INDEX_NONE;
	float Score = -10;
	for (int32 I : W->NodeEdges[Node])
	{
		const FLLRoadEdge& F = W->Edges[I];
		const bool bFwd = F.A == Node;
		if (I == C.Edge || (!bFwd && F.OneWay()) || F.Rank < 3 || F.Covered())
		{
			continue;
		}
		const FVector3f& A = W->RoadPoints[bFwd ? F.First : F.First + F.Num - 1];
		const FVector3f& B = W->RoadPoints[bFwd ? F.First + 1 : F.First + F.Num - 2];
		const float Dot = FVector2D::DotProduct(C.Dir, FVector2D(B.X - A.X, B.Y - A.Y).GetSafeNormal());
		if (Dot < -0.6f)
		{
			continue;
		}
		const float S = Dot + (F.Name == E.Name ? 0.5f : 0.f) + FMath::FRand() * 1.1f;
		if (S > Score)
		{
			Score = S;
			Best = I;
			bForward = bFwd;
		}
	}
	return Best;
}

bool ALLTraffic::CarAhead(const FVector2D& P, const FVector2D& Dir, float Range, float& Distance) const
{
	Distance = Range;
	for (const FCar& C : Cars)
	{
		if (C.Edge == INDEX_NONE)
		{
			continue;
		}
		const FVector2D O = C.Pos - P;
		const double A = FVector2D::DotProduct(O, Dir);
		if (A > 0 && A < Distance && FMath::Abs(FVector2D::DotProduct(O, LL::LeftOf(Dir))) < 1.9)
		{
			Distance = A - C.Length * 0.5f;
		}
	}
	return Distance < Range;
}

void ALLTraffic::Move(FCar& C, float Delta)
{
	const ULLWorld* W = ULLWorld::Get(this);
	if (C.Edge == INDEX_NONE || FVector2D::DistSquared(C.Pos, Focus) > 400.0 * 400.0)
	{
		if (!Drop(C, false))
		{
			return;
		}
	}
	const FLLRoadEdge* E = &W->Edges[C.Edge];

	// Leave room for whatever is in front: another car, the bus, or a red light.
	float Gap = 60;
	for (const FCar& O : Cars)
	{
		if (&O != &C && O.Edge != INDEX_NONE)
		{
			const FVector2D D = O.Pos - C.Pos;
			const double A = FVector2D::DotProduct(D, C.Dir);
			if (A > 0 && A < Gap && FMath::Abs(FVector2D::DotProduct(D, LL::LeftOf(C.Dir))) < 1.7 && FVector2D::DotProduct(O.Dir, C.Dir) > -0.3)
			{
				Gap = A - (O.Length + C.Length) * 0.5f;
			}
		}
	}
	if (bBig)
	{
		for (float K : {-5.5f, 0.f, 5.5f})
		{
			const FVector2D D = BigPos + BigDir * K - C.Pos;
			const double A = FVector2D::DotProduct(D, C.Dir);
			if (A > 0 && A < Gap + 3 && FMath::Abs(FVector2D::DotProduct(D, LL::LeftOf(C.Dir))) < 2.5)
			{
				Gap = FMath::Min(Gap, float(A) - C.Length * 0.5f - 2.f);
			}
		}
	}
	if (const ALLCity* City = ALLCity::Get(this))
	{
		float D;
		const int32 S = City->SignalAhead(C.Pos + C.Dir * C.Length * 0.5f, C.Dir, 45, D);
		if (S == 0 || (S == 1 && D > C.Speed * 1.4f))
		{
			Gap = FMath::Min(Gap, D - 1.f);
		}
	}
	const float Limit = FMath::Min(C.Want, E->Speed / 3.6f);
	const float Safe = FMath::Sqrt(FMath::Max(0.f, 2.f * 2.6f * (Gap - 2.2f)));
	const float Goal = FMath::Min(Limit, Safe);
	C.Speed = Goal > C.Speed ? FMath::Min(Goal, C.Speed + 2.f * Delta) : FMath::Max(Goal, C.Speed - 6.f * Delta);

	C.Along += (C.bForward ? 1 : -1) * C.Speed * Delta;
	if (C.Along > E->Length || C.Along < 0)
	{
		const float Over = C.Along < 0 ? -C.Along : C.Along - E->Length;
		bool bFwd = true;
		const int32 N = NextEdge(C, bFwd);
		if (N == INDEX_NONE)
		{
			C.Edge = INDEX_NONE;
			return;
		}
		C.Edge = N;
		C.bForward = bFwd;
		E = &W->Edges[N];
		C.Along = bFwd ? Over : E->Length - Over;
		C.Lane = FMath::Min(C.Lane, FMath::Max(0, (E->OneWay() ? E->Lanes : E->Lanes / 2) - 1));
	}
	FVector2D P, D;
	float H;
	W->OnEdge(C.Edge, C.Along, W->LaneSide(*E, C.Lane, C.bForward), P, D, H);
	const FVector2D To = P - C.Pos;
	const double Jump = To.Size();
	// Ease across lane shifts and corners instead of snapping.
	C.Pos = Jump > 12 ? P : C.Pos + To * FMath::Min(1.0, (C.Speed * Delta + Jump * 3.0 * Delta) / FMath::Max(Jump, 0.001));
	const FVector2D Face = C.bForward ? D : -D;
	C.Dir = Face;
	C.Yaw = FMath::FixedTurn(C.Yaw, LL::YawOf(Face), 95.f * Delta * FMath::Clamp(C.Speed / 5.f, 0.2f, 2.f));
	C.Spin += C.Speed * Delta / 0.32f;
	const float Z = W->Ground(C.Pos.X, C.Pos.Y) + H;
	const FQuat Q(FRotator(0, C.Yaw - 90.f, 0));
	const FVector Base = LL::ToUE(C.Pos, Z);
	for (int32 I = 0; I < C.Parts.Num(); ++I)
	{
		if (UStaticMeshComponent* M = C.Parts[I].Get())
		{
			if (I == 0)
			{
				M->SetWorldLocationAndRotation(M->GetStaticMesh() && M->GetStaticMesh()->GetName() == TEXT("Cube") ? Base + FVector(0, 0, 85) : Base, Q);
			}
			else
			{
				FVector At;
				At.InitFromString(M->ComponentTags[0].ToString());
				const bool bWheel = M->GetStaticMesh() && M->GetStaticMesh()->GetName().Contains(TEXT("wheel"));
				M->SetWorldLocationAndRotation(Base + Q.RotateVector(At), bWheel ? Q * FQuat(FVector::ForwardVector, FMath::Fmod(C.Spin, 2 * PI)) : Q);
			}
			M->SetVisibility(true);
		}
	}
}

void ALLTraffic::Tick(float Delta)
{
	Super::Tick(Delta);
	const ULLWorld* W = ULLWorld::Get(this);
	if (!W || !W->bReady)
	{
		return;
	}
	for (FCar& C : Cars)
	{
		Move(C, FMath::Min(Delta, 0.1f));
	}
}
