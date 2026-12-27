#include "LLScreenKit.h"

#include "Framework/Application/SlateApplication.h"

using namespace LLKit;

namespace
{
	struct FKind { const TCHAR *Id, *Name, *Icon; };
	const FKind Kinds[] = {{TEXT("preschool"), TEXT("Preschools"), TEXT("child")}, {TEXT("primary"), TEXT("Primary"), TEXT("school")}, {TEXT("secondary"), TEXT("Secondary"), TEXT("school")}, {TEXT("jc"), TEXT("JC and MI"), TEXT("school")}, {TEXT("sped"), TEXT("Special education"), TEXT("hands")},
		{TEXT("polytechnic"), TEXT("Polytechnics"), TEXT("tools")}, {TEXT("ite"), TEXT("ITE"), TEXT("tools")}, {TEXT("university"), TEXT("Universities"), TEXT("science")}, {TEXT("adult"), TEXT("Adult learning"), TEXT("work")}, {TEXT("library"), TEXT("Libraries"), TEXT("library")}, {TEXT("town"), TEXT("Towns"), TEXT("home")}};

	FString KindLabel(const FString& Id)
	{
		for (const FKind& K : Kinds)
		{
			if (Id == K.Id)
			{
				return K.Name;
			}
		}
		return FString();
	}

	FString Clock(float H)
	{
		const int32 M = FMath::RoundToInt(H * 12) * 5, Hr = (M / 60) % 24;
		return FString::Printf(TEXT("%d:%02d %s"), Hr % 12 ? Hr % 12 : 12, M % 60, Hr < 12 ? TEXT("am") : TEXT("pm"));
	}
}

// ------------------------------------------------------------------ explore

void SLLRoot::FillResults()
{
	if (!Results)
	{
		return;
	}
	Results->ClearChildren();
	TWeakObjectPtr<ALLDirector> W = D;
	const ULLWorld* World = ULLWorld::Get(D.Get());
	const FVector2D You = D->PlayerPos();
	FilledAt = You;
	TArray<TPair<double, int32>> Found;
	TArray<FString> Want;
	FindText.ParseIntoArray(Want, TEXT(" "));
	for (int32 I = 0; I < World->Places.Num(); ++I)
	{
		const FLLPlace& P = World->Places[I];
		bool bOk = !Want.Num() ? P.Stage == FindKind : true;
		for (const FString& Q : Want)
		{
			bOk &= P.Name.Contains(Q) || P.Town.Contains(Q) || P.Operator.Contains(Q);
		}
		if (bOk)
		{
			// A name that starts with the search comes first, then the nearest.
			const bool bStarts = Want.Num() && P.Name.StartsWith(FindText);
			Found.Emplace(FVector2D::Distance(P.Pos, You) - (bStarts ? 1e6 : 0) - (P.Stage != TEXT("preschool") && Want.Num() ? 1e5 : 0), I);
		}
	}
	const int32 Total = Found.Num();
	Found.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	Results->AddSlot().Padding(4, 2, 4, 8)[Text(Total == 0 ? FString(TEXT("Nothing by that name. Try part of it, or a town.")) : Total > 40 ? FString::Printf(TEXT("%d found. The nearest 40:"), Total) : FString::Printf(TEXT("%d found, nearest first"), Total), 15, Soft)];
	for (int32 N = 0; N < FMath::Min(40, Total); ++N)
	{
		const int32 I = Found[N].Value;
		const FLLPlace& P = World->Places[I];
		const double Away = FVector2D::Distance(P.Pos, You);
		TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
		Add(T, Text(P.Name, 17, Ink, EWeight::Medium, 320));
		Add(T, Text(FString::Printf(TEXT("%s%s%s"), *KindLabel(P.Stage), P.Town.IsEmpty() ? TEXT("") : *(TEXT(", ") + P.Town), Away < 950 ? *FString::Printf(TEXT(", %d m"), int32(Away / 10) * 10) : *FString::Printf(TEXT(", %.1f km"), Away / 1000)), 14, Soft, EWeight::Regular, 320), 1);
		Results->AddSlot().Padding(0, 0, 8, 6)
		[
			SNew(SBorder).Padding(FMargin(14, 9)).Cursor(EMouseCursor::Hand).BorderImage_Lambda([this, I]() { return Round(Chosen == I ? Hex(TEXT("DDEEE2")) : Cream, 12); })
			.OnMouseButtonDown_Lambda([this, W, I](const FGeometry&, const FPointerEvent&)
			{
				Chosen = I;
				if (ULLAudio* A = ULLAudio::Get(W.Get()))
				{
					A->Play(TEXT("ui_click"), 0.7f);
				}
				W->FlyTo(ULLWorld::Get(W.Get())->Places[I].Pos);
				bDirty = true;
				return FReply::Handled();
			})[T]
		];
	}
}

TSharedRef<SWidget> SLLRoot::Explore()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const ULLWorld* World = ULLWorld::Get(D.Get());
	// Left: find a place of learning.
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
	Add(L, Text(TEXT("Find a place to learn"), 26, Ink, EWeight::Title));
	static FEditableTextBoxStyle Box = []()
	{
		FEditableTextBoxStyle S = FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
		S.SetBackgroundImageNormal(*Round(FLinearColor::White, 13, Line, 2)).SetBackgroundImageHovered(*Round(FLinearColor::White, 13, Green, 2)).SetBackgroundImageFocused(*Round(FLinearColor::White, 13, Green, 2.5f));
		S.SetForegroundColor(Ink).SetFocusedForegroundColor(Ink).SetPadding(FMargin(14, 10));
		return S;
	}();
	Add(L, SNew(SEditableTextBox).Style(&Box).Font(Font(EWeight::Regular, 18)).Text(FText::FromString(FindText)).HintText(FText::FromString(TEXT("School, preschool, campus or town")))
		.OnTextChanged_Lambda([this](const FText& T) { FindText = T.ToString().TrimStartAndEnd(); FillResults(); }).OnTextCommitted_Lambda([](const FText&, ETextCommit::Type) { FSlateApplication::Get().SetAllUserFocusToGameViewport(); }), 12);
	TSharedRef<SWrapBox> Chips = SNew(SWrapBox).PreferredSize(400).InnerSlotPadding(FVector2D(7, 7));
	for (const FKind& K : Kinds)
	{
		const FString Id = K.Id;
		if (!World->Places.ContainsByPredicate([&](const FLLPlace& P) { return P.Stage == Id; }))
		{
			continue;
		}
		Chips->AddSlot()[Button(K.Name, nullptr, [this, Id]() { FindKind = Id; FindText.Reset(); bDirty = true; }, 1, FString(), 14, false, TAttribute<bool>::CreateLambda([this, Id]() { return FindText.IsEmpty() && FindKind == Id; }))];
	}
	Add(L, Chips, 12);
	L->AddSlot().FillHeight(1).Padding(0, 14, 0, 0)[SAssignNew(Results, SScrollBox).Style(ScrollLook()).ScrollBarStyle(BarLook()).ScrollBarThickness(FVector2D(5, 5))];
	FillResults();

	// Bottom: how to move, the time and the weather.
	TSharedRef<SHorizontalBox> How = SNew(SHorizontalBox);
	const ELLTravel T = D->Travel;
	AddRow(How, Button(TEXT("Fly"), TEXT("fly"), [W]() { W->SetTravel(ELLTravel::Fly); }, 2, TEXT("1"), 18, false, T == ELLTravel::Fly));
	AddRow(How, Button(TEXT("Drive"), TEXT("bus"), [W]() { W->SetTravel(ELLTravel::Drive); }, 2, TEXT("2"), 18, false, T == ELLTravel::Drive), 8);
	AddRow(How, Button(TEXT("Walk"), TEXT("walk"), [W]() { W->SetTravel(ELLTravel::Walk); }, 2, TEXT("3"), 18, false, T == ELLTravel::Walk), 8);
	AddRow(How, SNew(SBox).WidthOverride(2).HeightOverride(34)[SNew(SImage).Image(Round(FLinearColor(1, 1, 1, 0.2f), 1))], 16);
	AddRow(How, Icon(Glyph(TEXT("sun")), 22, Yellow), 16);
	AddRow(How, SNew(SBox).WidthOverride(210)[SNew(SLLDial).Low(5.5f).High(22.f).Dark(true).Value_Lambda([W]() { const ALLSky* S = ALLSky::Get(W.Get()); return S ? S->GetHour() : 12.f; }).Set([W](float H) { W->SetHour(H); })], 8);
	AddRow(How, SNew(SBox).WidthOverride(84)[Live([W]() { const ALLSky* S = ALLSky::Get(W.Get()); return Clock(S ? S->GetHour() : 12.f); }, 17, Paper, EWeight::Medium)], 10);
	AddRow(How, Button(TEXT("Rain"), TEXT("rain"), [W]() { const ALLSky* S = ALLSky::Get(W.Get()); W->SetRain(!(S && S->GetWeather() == ELLWeather::Rain)); }, 2, FString(), 18, false, TAttribute<bool>::CreateLambda([W]() { const ALLSky* S = ALLSky::Get(W.Get()); return S && S->GetWeather() == ELLWeather::Rain; })), 8);
	const TCHAR* Keys = T == ELLTravel::Fly ? TEXT("W A S D to fly, E and Q for up and down, Shift for faster. Hold the mouse to look round.") : T == ELLTravel::Drive ? TEXT("W to go, S to brake or reverse, A and D to steer, F for the doors, C for the view.") : TEXT("W A S D to walk, Shift to run. Hold the mouse to look round.");
	TSharedRef<SVerticalBox> Low = SNew(SVerticalBox);
	Add(Low, SNew(SBorder).BorderImage(Round(Glass(), 22)).Padding(FMargin(12, 9))[How], 0, HAlign_Center);
	Add(Low, SNew(SBorder).BorderImage(Round(Glass(0.6f), 14)).Padding(FMargin(16, 6)).Visibility(EVisibility::HitTestInvisible)[Text(Keys, 15, Paper)], 10, HAlign_Center);

	TSharedRef<SOverlay> O = SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Fill).Padding(40)[Appear(Card(SNew(SBox).WidthOverride(410)[L], FMargin(24, 22, 16, 18), Paper, 24), 0.1f, FVector2D(-30, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(330, 0, 200, 36)[Appear(Low, 0.25f, FVector2D(0, 30))]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(false)]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(40)[Appear(SNew(SLLMap).Director(D).Mini(true).Size(FVector2D(280, 280)), 0.35f, FVector2D(24, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(330, 40, 200, 0)
		[
			SNew(SBorder).BorderImage(Round(Glass(), 20)).Padding(FMargin(24, 11)).Visibility(EVisibility::HitTestInvisible)
			[Live([W]() { if (!W.IsValid()) { return FString(); } const FString N = W->PlaceName(W->PlayerPos()); return W->Travel == ELLTravel::Fly ? FString::Printf(TEXT("%s  ·  %d m up"), *N, FMath::RoundToInt(W->Altitude() / 5) * 5) : W->Travel == ELLTravel::Drive ? FString::Printf(TEXT("%s  ·  %d km/h"), *N, FMath::RoundToInt(FMath::Abs(W->Bus->SpeedKmh()))) : N; }, 20, Paper, EWeight::Medium)]
		];
	if (World->Places.IsValidIndex(Chosen))
	{
		const FLLPlace& P = World->Places[Chosen];
		TSharedRef<SVerticalBox> C = SNew(SVerticalBox);
		Add(C, Pill(KindLabel(P.Stage), Green, Paper, 14), 0, HAlign_Left);
		Add(C, Text(P.Name, 24, Ink, EWeight::Title, 350), 9);
		if (!P.Operator.IsEmpty())
		{
			Add(C, IconText(TEXT("groups"), P.Operator, 16, Ink, EWeight::Regular, 300), 8);
		}
		if (!P.Town.IsEmpty())
		{
			Add(C, IconText(TEXT("place"), P.Town, 16, Ink, EWeight::Regular, 300), 7);
		}
		if (!P.Station.IsEmpty())
		{
			Add(C, IconText(TEXT("train"), P.Station, 16, Ink, EWeight::Regular, 300), 7);
		}
		if (!P.Web.IsEmpty())
		{
			Add(C, Link(TEXT("Its website"), P.Web.StartsWith(TEXT("http")) ? P.Web.Replace(TEXT("http://"), TEXT("https://")) : TEXT("https://") + P.Web, 16), 9);
		}
		const FString Stage = P.Stage == TEXT("sped") ? FString(TEXT("primary")) : P.Stage;
		if (ULLStory::Get(D.Get())->Guide(Stage))
		{
			Add(C, Button(TEXT("How to join"), TEXT("book"), [this, W, Stage]() { GuideStage = Stage; W->Open(ELLPanel::Guide); }, 0, FString(), 17, true), 14);
		}
		O->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0, 124, 40, 0)[Card(SNew(SBox).WidthOverride(360)[C], FMargin(24, 20), Paper, 22)];
	}
	return O;
}

// ------------------------------------------------------------------ panels

TSharedRef<SWidget> SLLRoot::Panel()
{
	switch (D->Panel)
	{
	case ELLPanel::Pause: return Pause();
	case ELLPanel::Settings: return Settings();
	case ELLPanel::Guide: return Guide();
	case ELLPanel::Notebook: return Notebook();
	case ELLPanel::Map: return MapPanel();
	case ELLPanel::Credits: return Credits();
	default: return SNullWidget::NullWidget;
	}
}

TSharedRef<SWidget> SLLRoot::Sheet(const FString& Heading, const FString& Note, TSharedRef<SWidget> In)
{
	TWeakObjectPtr<ALLDirector> W = D;
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
	Add(T, Text(Heading, 40, Ink, EWeight::Title));
	if (!Note.IsEmpty())
	{
		Add(T, Text(Note, 18, Soft, EWeight::Regular, 1300), 2);
	}
	Add(B, SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1)[T] + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[Button(TEXT("Close"), TEXT("close"), [W]() { W->ClosePanel(); }, 1, TEXT("Esc"), 18)]);
	B->AddSlot().FillHeight(1).Padding(0, 22, 0, 0)[In];
	return SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Deep.CopyWithNewOpacity(0.62f))]
		+ SOverlay::Slot().Padding(120, 66)[Appear(Card(B, FMargin(48, 38, 44, 40), Paper, 30), 0, FVector2D(0, 40))];
}

TSharedRef<SWidget> SLLRoot::Pause()
{
	TWeakObjectPtr<ALLDirector> W = D;
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Text(TEXT("Paused"), 44, Ink, EWeight::Title), 0, HAlign_Center);
	Add(B, Button(TEXT("Carry on"), TEXT("play"), [W]() { W->ClosePanel(); }, 0, TEXT("Esc"), 22, true), 22);
	Add(B, Button(TEXT("Map"), TEXT("map"), [W]() { W->Open(ELLPanel::Map); }, 1, FString(), 20, true), 14);
	Add(B, Button(TEXT("Onboarding guide"), TEXT("book"), [W]() { W->Open(ELLPanel::Guide); }, 1, FString(), 20, true), 10);
	Add(B, Button(TEXT("Kaki's notebook"), TEXT("mind"), [W]() { W->Open(ELLPanel::Notebook); }, 1, FString(), 20, true), 10);
	Add(B, Button(TEXT("Settings"), TEXT("settings"), [W]() { W->Open(ELLPanel::Settings); }, 1, FString(), 20, true), 10);
	if (D->Mode != ELLMode::Explore)
	{
		Add(B, Button(TEXT("Explore the island"), TEXT("explore"), [W]() { W->StartExplore(); }, 1, FString(), 20, true), 10);
	}
	Add(B, Button(TEXT("Save and go to the title"), TEXT("home"), [W]() { W->GoTitle(); }, 1, FString(), 20, true), 10);
	return SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Deep.CopyWithNewOpacity(0.55f))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Appear(Card(SNew(SBox).WidthOverride(430)[B], FMargin(44, 36), Paper, 30), 0, FVector2D(0, 30))];
}

TSharedRef<SWidget> SLLRoot::Settings()
{
	TWeakObjectPtr<ALLDirector> W = D;
	ULLProfile* P = ULLProfile::Get(D.Get());
	ULLSave* S = P->Data;
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox), R = SNew(SVerticalBox);
	auto Dial = [&](const TSharedRef<SVerticalBox>& B, const TCHAR* Name, float Low, float High, float ULLSave::*Field, TFunction<FString(float)> Says, bool bSound)
	{
		Add(B, SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1)[Text(Name, 21, Ink, EWeight::Medium)] + SHorizontalBox::Slot().AutoWidth()[Live([S, Field, Says]() { return Says(S->*Field); }, 19, Green, EWeight::Medium)], 24);
		Add(B, SNew(SLLDial).Low(Low).High(High).Value_Lambda([S, Field]() { return S->*Field; }).Set([S, Field, W, bSound](float V) { S->*Field = V; if (bSound) { if (ULLAudio* A = ULLAudio::Get(W.Get())) { A->Refresh(); } } }), 4);
	};
	auto Percent = [](float V) { return FString::Printf(TEXT("%d%%"), FMath::RoundToInt(V * 100)); };
	auto Switch = [&](const TSharedRef<SVerticalBox>& B, const TCHAR* Name, const TCHAR* Note, bool ULLSave::*Field, FDo Then)
	{
		TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
		Add(T, Text(Name, 21, Ink, EWeight::Medium));
		Add(T, Text(Note, 16, Soft, EWeight::Regular, 520), 2);
		Add(B, SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1)[T] + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[Button(TEXT("On"), nullptr, [S, Field, Then]() { S->*Field = true; if (Then) { Then(); } }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([S, Field]() { return S->*Field; }))]
			+ SHorizontalBox::Slot().AutoWidth().Padding(8, 0, 0, 0)[Button(TEXT("Off"), nullptr, [S, Field, Then]() { S->*Field = false; if (Then) { Then(); } }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([S, Field]() { return !(S->*Field); }))]], 24);
	};
	Add(L, Text(TEXT("Sound and reading"), 26, Ink, EWeight::Title));
	Dial(L, TEXT("Music"), 0, 1, &ULLSave::Music, Percent, true);
	Dial(L, TEXT("Effects and voices"), 0, 1, &ULLSave::Effects, Percent, true);
	Dial(L, TEXT("Text size"), 0.85f, 1.25f, &ULLSave::TextSize, Percent, false);
	Switch(L, TEXT("Calmer camera"), TEXT("Less drifting and zooming, for anyone who gets motion sick."), &ULLSave::bCalmMotion, nullptr);
	Add(R, Text(TEXT("Driving and picture"), 26, Ink, EWeight::Title));
	Switch(R, TEXT("Steering help"), TEXT("The bus keeps to its lane along the route. You drive and brake."), &ULLSave::bSteerHelp, [W, S]() { if (W->Bus) { W->Bus->bSteerHelp = S->bSteerHelp; } });
	Add(R, Text(TEXT("Your captain"), 21, Ink, EWeight::Medium), 26);
	TSharedRef<SHorizontalBox> Who = SNew(SHorizontalBox);
	AddRow(Who, Button(TEXT("Captain Lina"), TEXT("person"), [S]() { S->bCaptainB = false; }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([S]() { return !S->bCaptainB; })));
	AddRow(Who, Button(TEXT("Captain Hock"), TEXT("person"), [S]() { S->bCaptainB = true; }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([S]() { return S->bCaptainB; })), 8);
	Add(R, Who, 8);
	Add(R, Text(TEXT("Changes the next time you go to the title."), 15, Soft), 5);
	Add(R, Text(TEXT("Picture quality"), 21, Ink, EWeight::Medium), 26);
	TSharedRef<SHorizontalBox> Q = SNew(SHorizontalBox);
	static const TCHAR* Names[] = {TEXT("Auto"), TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Best")};
	for (int32 I = -1; I < 4; ++I)
	{
		AddRow(Q, Button(Names[I + 1], nullptr, [W, S, I]() { S->Quality = I; W->ApplyQuality(I); }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([S, I]() { return S->Quality == I; })), I < 0 ? 0 : 7);
	}
	Add(R, Q, 8);
	Add(R, Text(TEXT("Auto picks a level for this computer. Best needs a strong graphics card."), 15, Soft, EWeight::Regular, 620), 7);
	return Sheet(TEXT("Settings"), FString(), SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 40, 0)[L] + SHorizontalBox::Slot().FillWidth(1).Padding(40, 0, 0, 0)[R]);
}

TSharedRef<SWidget> SLLRoot::MapPanel()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const bool bRoam = D->Mode == ELLMode::Explore;
	auto Pick = [W](FVector2D P)
	{
		if (!W.IsValid())
		{
			return;
		}
		if (W->Mode == ELLMode::Explore)
		{
			W->ClosePanel();
			W->FlyTo(P);
			return;
		}
		const ULLStory* S = ULLStory::Get(W.Get());
		const FLLStageInfo* Best = nullptr;
		double Near = 1300;
		for (const FLLStageInfo& I : S->Stages)
		{
			const double X = FVector2D::Distance(I.Anchor, P);
			if (X < Near)
			{
				Near = X;
				Best = &I;
			}
		}
		if (Best)
		{
			W->ClosePanel();
			W->RideTo(Best->Id);
		}
	};
	return Sheet(TEXT("The island"), bRoam ? TEXT("Click anywhere to fly there. Scroll to zoom, drag to move.") : TEXT("Click a numbered stop to drive there. Scroll to zoom, drag to move."),
		SNew(SOverlay) + SOverlay::Slot()[SNew(SLLMap).Director(D).Size(FVector2D(1500, 700)).Pick(Pick)]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(14)[SNew(SBorder).BorderImage(Round(Paper.CopyWithNewOpacity(0.85f), 8)).Padding(FMargin(10, 4)).Visibility(EVisibility::HitTestInvisible)[Text(TEXT("© OpenStreetMap contributors"), 13, Soft)]]);
}
