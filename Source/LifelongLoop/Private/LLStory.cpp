#include "LLStory.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "LLWorld.h"

DEFINE_LOG_CATEGORY_STATIC(LogLLStory, Log, All);

namespace
{
	using FObj = TSharedPtr<FJsonObject>;
	using FVal = TSharedPtr<FJsonValue>;

	FString Str(const FObj& O, const TCHAR* F)
	{
		FString S;
		if (O.IsValid())
		{
			O->TryGetStringField(F, S);
		}
		return S;
	}
	float Num(const FObj& O, const TCHAR* F, float Else = 0)
	{
		double V = Else;
		return O.IsValid() && O->TryGetNumberField(F, V) ? float(V) : Else;
	}
	const TArray<FVal>& Arr(const FObj& O, const TCHAR* F)
	{
		static const TArray<FVal> None;
		const TArray<FVal>* A = nullptr;
		return O.IsValid() && O->TryGetArrayField(F, A) ? *A : None;
	}
	FObj Sub(const FObj& O, const TCHAR* F)
	{
		const FObj* S = nullptr;
		return O.IsValid() && O->TryGetObjectField(F, S) ? *S : FObj();
	}
	TArray<FString> Strings(const FObj& O, const TCHAR* F)
	{
		TArray<FString> R;
		for (const FVal& V : Arr(O, F))
		{
			R.Add(V->AsString());
		}
		return R;
	}
}

ULLStory* ULLStory::Get(const UObject* Context)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<ULLStory>() : nullptr;
}

void ULLStory::ReadLines(const FObj& O, const TCHAR* Field, TArray<FLLLine>& Out)
{
	for (const FVal& V : Arr(O, Field))
	{
		const FObj L = V->AsObject();
		Out.Add({Str(L, TEXT("by")), Str(L, TEXT("face")), Str(L, TEXT("say"))});
	}
}

void ULLStory::ReadPick(const FObj& O, const TCHAR* Field, FLLPick& Out)
{
	const FObj P = Sub(O, Field);
	Out.Ask = Str(P, TEXT("ask"));
	for (const FVal& V : Arr(P, TEXT("options")))
	{
		const FObj E = V->AsObject();
		FLLOption& D = Out.Options.AddDefaulted_GetRef();
		D.Say = Str(E, TEXT("say"));
		D.Why = Str(E, TEXT("why"));
		D.Rule = Str(E, TEXT("rule"));
		bool b = false;
		D.bGood = (E->TryGetBoolField(TEXT("good"), b) && b) || (E->TryGetBoolField(TEXT("right"), b) && b);
		const FObj F = Sub(E, TEXT("fx"));
		D.Fx.Info = Num(F, TEXT("Info"));
		D.Fx.Privacy = Num(F, TEXT("Privacy"));
		D.Fx.Learn = Num(F, TEXT("Learn"));
		D.Fx.Mirage = Num(F, TEXT("Mirage"));
		D.Fx.Hours = Num(F, TEXT("Hours"));
		D.Fx.Calm = Num(F, TEXT("Calm"));
		D.Fx.Belong = Num(F, TEXT("Belong"));
		D.Fx.Trust = Num(F, TEXT("Trust"));
		D.Fx.Human = Num(F, TEXT("Human"));
		D.Fx.Fair = Num(F, TEXT("Fair"));
	}
}

void ULLStory::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const TArray<FVal>* List = nullptr;

	if (FVal V = LL::ReadJson(TEXT("Data/opportunities.json")); V.IsValid() && V->TryGetArray(List))
	{
		for (const FVal& E : *List)
		{
			const FObj O = E->AsObject();
			FLLOpportunity& D = Opportunities.AddDefaulted_GetRef();
			D.Id = Str(O, TEXT("id"));
			D.Stage = Str(O, TEXT("stage"));
			D.Kind = Str(O, TEXT("kind"));
			D.Title = Str(O, TEXT("title"));
			D.Set = Str(O, TEXT("set"));
			D.Goal = Str(O, TEXT("goal"));
			D.Safety = Str(O, TEXT("safety"));
			D.Win = Str(O, TEXT("win"));
			D.Lose = Str(O, TEXT("lose"));
			D.Who = Strings(O, TEXT("who"));
			ReadLines(O, TEXT("lines"), D.Lines);
			ReadPick(O, TEXT("notice"), D.Notice);
			ReadPick(O, TEXT("sense"), D.Picks[0]);
			ReadPick(O, TEXT("act"), D.Picks[1]);
			ReadPick(O, TEXT("hand"), D.Picks[2]);
			const FObj P = Sub(O, TEXT("proof"));
			D.ProofText = Str(P, TEXT("text"));
			D.ProofSource = Str(P, TEXT("source"));
			D.ProofUrl = Str(P, TEXT("url"));
			const FObj G = Sub(O, TEXT("group"));
			D.Unit = Str(G, TEXT("unit"));
			D.Group.People = FMath::Clamp(int32(Num(G, TEXT("people"), 24)), 6, 40);
			D.Group.Mastery = FMath::Clamp(Num(G, TEXT("mastery"), 0.3f), 0.1f, 0.7f);
			D.Group.Spread = Num(G, TEXT("spread"), 1.f);
			D.Group.Stress = Num(G, TEXT("stress"), 0.42f);
			D.Group.Belonging = Num(G, TEXT("belonging"), 0.58f);
			D.Group.Energy = Num(G, TEXT("energy"), 0.66f);
			D.Group.Workload = Num(G, TEXT("workload"), 1.f);
		}
	}

	TMap<FString, FObj> Places;
	TArray<FString> Order;
	if (FVal V = LL::ReadJson(TEXT("Data/stops.json")); V.IsValid() && V->TryGetArray(List))
	{
		for (const FVal& E : *List)
		{
			const FString Id = Str(E->AsObject(), TEXT("id"));
			Places.Add(Id, E->AsObject());
			Order.Add(Id);
		}
	}
	const FObj* Root = nullptr;
	TMap<FString, FObj> Words;
	if (FVal V = LL::ReadJson(TEXT("Data/story.json")); V.IsValid() && V->TryGetObject(Root))
	{
		for (const FVal& E : Arr(*Root, TEXT("stages")))
		{
			Words.Add(Str(E->AsObject(), TEXT("id")), E->AsObject());
		}
		ReadLines(*Root, TEXT("finale"), Finale);
		for (const FVal& E : Arr(*Root, TEXT("kaki_tips")))
		{
			Tips.Add({Str(E->AsObject(), TEXT("rule")), Str(E->AsObject(), TEXT("strong")), Str(E->AsObject(), TEXT("light"))});
		}
		if (const FObj C = Sub(*Root, TEXT("kaki_check")))
		{
			for (const auto& P : C->Values)
			{
				CheckLines.Add(FString(P.Key), P.Value->AsString());
			}
		}
		DepotLines = Strings(*Root, TEXT("captain_help"));
	}
	for (const FString& Id : Order)
	{
		const FObj P = Places[Id], W = Words.FindRef(Id);
		FLLStageInfo& S = Stages.AddDefaulted_GetRef();
		S.Id = Id;
		S.Name = Str(W, TEXT("name"));
		S.Age = Str(W, TEXT("age"));
		S.Title = Str(W, TEXT("title"));
		S.Place = Str(W, TEXT("place"));
		ReadLines(W, TEXT("ride"), S.Ride);
		ReadLines(W, TEXT("arrive"), S.Arrive);
		ReadLines(W, TEXT("leave"), S.Leave);
		ReadPick(W, TEXT("recall"), S.Recall);
		S.RecallRule = Str(Sub(W, TEXT("recall")), TEXT("rule"));
		S.FromStop = Str(P, TEXT("from"));
		S.ToStop = Str(P, TEXT("to"));
		S.Music = Str(P, TEXT("music"));
		S.Ambience = Str(P, TEXT("ambience"));
		S.Weather = Str(P, TEXT("weather"));
		S.Hour = Num(P, TEXT("hour"), 9);
		S.Crowd = Strings(P, TEXT("crowd"));
		const TArray<FVal>& A = Arr(P, TEXT("anchor"));
		if (A.Num() >= 4)
		{
			S.Anchor = FVector2D(A[0]->AsNumber(), A[1]->AsNumber());
			S.Facing = FVector2D(A[2]->AsNumber(), A[3]->AsNumber()).GetSafeNormal();
		}
	}

	if (FVal V = LL::ReadJson(TEXT("Data/guide.json")); V.IsValid() && V->TryGetObject(Root))
	{
		GuideDate = Str(*Root, TEXT("asOf"));
		for (const FVal& E : Arr(*Root, TEXT("stages")))
		{
			const FObj O = E->AsObject();
			FLLGuideStage& G = GuideStages.AddDefaulted_GetRef();
			G.Id = Str(O, TEXT("id"));
			G.Name = Str(O, TEXT("name"));
			G.Ages = Str(O, TEXT("ages"));
			G.Changes = Strings(O, TEXT("changes"));
			for (const FVal& F : Arr(O, TEXT("facts")))
			{
				const FObj Q = F->AsObject();
				G.Facts.Add({Str(Q, TEXT("id")), Str(Q, TEXT("title")), Str(Q, TEXT("text")), Str(Q, TEXT("source")), Str(Q, TEXT("url")), Str(Q, TEXT("published")), Strings(Q, TEXT("for"))});
			}
			for (const FVal& F : Arr(O, TEXT("checklist")))
			{
				G.Checklist.Add({Str(F->AsObject(), TEXT("text")), Str(F->AsObject(), TEXT("url"))});
			}
		}
		for (const FVal& E : Arr(*Root, TEXT("help")))
		{
			const FObj O = E->AsObject();
			Help.Add({Str(O, TEXT("name")), Str(O, TEXT("contact")), Str(O, TEXT("who")), Str(O, TEXT("url"))});
		}
	}
	UE_LOG(LogLLStory, Display, TEXT("LL story: %d stops, %d opportunities, %d guide stages, %d tips"), Stages.Num(), Opportunities.Num(), GuideStages.Num(), Tips.Num());
}

const FLLStageInfo* ULLStory::Stage(const FString& Id) const
{
	return Stages.FindByPredicate([&](const FLLStageInfo& S) { return S.Id == Id; });
}

int32 ULLStory::StageIndex(const FString& Id) const
{
	return Stages.IndexOfByPredicate([&](const FLLStageInfo& S) { return S.Id == Id; });
}

TArray<const FLLOpportunity*> ULLStory::For(const FString& StageId) const
{
	TArray<const FLLOpportunity*> R;
	for (const FLLOpportunity& O : Opportunities)
	{
		if (O.Stage == StageId)
		{
			R.Add(&O);
		}
	}
	return R;
}

const FLLOpportunity* ULLStory::Opportunity(const FString& Id) const
{
	return Opportunities.FindByPredicate([&](const FLLOpportunity& O) { return O.Id == Id; });
}

const FLLGuideStage* ULLStory::Guide(const FString& Id) const
{
	return GuideStages.FindByPredicate([&](const FLLGuideStage& G) { return G.Id == Id; });
}

FString ULLStory::Tip(const FString& Rule, int32 Strength, int32 Salt) const
{
	TArray<const FTip*> T;
	for (const FTip& X : Tips)
	{
		if (X.Rule == Rule)
		{
			T.Add(&X);
		}
	}
	if (!T.Num() || Strength <= 0)
	{
		return FString();
	}
	const FTip* X = T[FMath::Abs(Salt) % T.Num()];
	return Strength >= 2 ? X->Strong : X->Light;
}

FString ULLStory::NameOf(const FString& Id)
{
	static const TMap<FString, FString> Names = {{TEXT("nur_aisyah"), TEXT("Aisyah")}, {TEXT("wei_jie"), TEXT("Wei Jie")}, {TEXT("priya"), TEXT("Priya")}, {TEXT("daniel"), TEXT("Daniel")}, {TEXT("ms_goh"), TEXT("Ms Goh")}, {TEXT("mr_rahman"), TEXT("Mr Rahman")},
		{TEXT("ms_lee"), TEXT("Ms Lee")}, {TEXT("mr_yeo"), TEXT("Mr Yeo")}, {TEXT("mr_singh"), TEXT("Mr Singh")}, {TEXT("mr_suresh"), TEXT("Mr Suresh")}, {TEXT("mdm_chua"), TEXT("Mdm Chua")}, {TEXT("prof_ong"), TEXT("Prof Ong")}, {TEXT("dr_farid"), TEXT("Dr Farid")},
		{TEXT("mdm_siti"), TEXT("Mdm Siti")}, {TEXT("mr_tan"), TEXT("Mr Tan")}, {TEXT("ah_ma"), TEXT("Ah Ma")}, {TEXT("hui_min"), TEXT("Hui Min")}, {TEXT("arjun"), TEXT("Arjun")}, {TEXT("kaki"), TEXT("Kaki")}, {TEXT("captain"), TEXT("You")}, {TEXT("xin_yi"), TEXT("Xin Yi")}};
	FString Base = Id;
	int32 Cut;
	if (Base.FindLastChar(TEXT('_'), Cut) && Base.Mid(Cut + 1).IsNumeric())
	{
		Base = Base.Left(Cut);
	}
	const FString* N = Names.Find(Base);
	return N ? *N : Base;
}

FString ULLStory::VoiceOf(const FString& Id, float& Pitch)
{
	Pitch = 1.f;
	int32 Cut, Age = 0;
	if (Id.FindLastChar(TEXT('_'), Cut) && Id.Mid(Cut + 1).IsNumeric())
	{
		Age = FCString::Atoi(*Id.Mid(Cut + 1));
	}
	const bool bWoman = Id.StartsWith(TEXT("nur_")) || Id.StartsWith(TEXT("priya")) || Id.StartsWith(TEXT("ms_")) || Id.StartsWith(TEXT("mdm_")) || Id.StartsWith(TEXT("prof_")) || Id.StartsWith(TEXT("hui_")) || Id.StartsWith(TEXT("xin_"));
	if (Id == TEXT("kaki"))
	{
		return TEXT("kaki");
	}
	if (Id == TEXT("ah_ma"))
	{
		return TEXT("elder");
	}
	if (Age > 0 && Age <= 11)
	{
		Pitch = bWoman ? 1.08f : 1.f;
		return TEXT("child");
	}
	if (Age > 0 && Age <= 18)
	{
		Pitch = bWoman ? 1.10f : 0.92f;
		return TEXT("teen");
	}
	Pitch = 0.94f + (GetTypeHash(Id) % 13) * 0.01f;
	return bWoman ? TEXT("woman") : TEXT("man");
}
