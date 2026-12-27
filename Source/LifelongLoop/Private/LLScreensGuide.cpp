#include "LLScreenKit.h"

using namespace LLKit;

namespace
{
	FString Lately(const FLLBelief& B)
	{
		if (!B.Tries)
		{
			return TEXT("Not met yet");
		}
		return B.Knows < 0.42f ? TEXT("Still new to you") : B.Knows < 0.74f ? TEXT("Getting there") : TEXT("You know this one");
	}
}

// ------------------------------------------------------------------ the guide for families

TSharedRef<SWidget> SLLRoot::Guide()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const ULLStory* S = ULLStory::Get(D.Get());
	ULLProfile* P = ULLProfile::Get(D.Get());
	const FLLGuideStage* G = S->Guide(GuideStage);
	if (!G && S->GuideStages.Num())
	{
		G = &S->GuideStages[0];
	}
	// Left: the ten stops.
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
	for (int32 I = 0; I < S->GuideStages.Num(); ++I)
	{
		const FString Id = S->GuideStages[I].Id;
		const FLLStageInfo* Stop = S->Stage(Id);
		Add(L, Button(Stop ? Stop->Name : S->GuideStages[I].Name, nullptr, [this, Id]() { GuideStage = Id; }, 1, FString(), 17, true, G && G->Id == Id), I ? 8 : 0);
	}
	// Middle: what to know.
	TSharedRef<SVerticalBox> M = SNew(SVerticalBox), R = SNew(SVerticalBox);
	if (G)
	{
		Add(M, Text(G->Name, 31, Ink, EWeight::Title));
		Add(M, Text(G->Ages, 18, Soft, EWeight::Medium, 760), 1);
		TSharedRef<SHorizontalBox> For = SNew(SHorizontalBox);
		static const TPair<const TCHAR*, const TCHAR*> Who[] = {{TEXT(""), TEXT("Everyone")}, {TEXT("parent"), TEXT("Parents")}, {TEXT("student"), TEXT("Students")}, {TEXT("teacher"), TEXT("Teachers")}, {TEXT("adult"), TEXT("Adult learners")}};
		int32 Shown = 0;
		for (const auto& X : Who)
		{
			const FString Id = X.Key;
			const bool bAny = Id.IsEmpty() || G->Facts.ContainsByPredicate([&](const FLLFact& F) { return F.For.ContainsByPredicate([&](const FString& Q) { return Q.Contains(Id); }); });
			if (bAny)
			{
				AddRow(For, Button(X.Value, nullptr, [this, Id]() { GuideFor = Id; }, 1, FString(), 15, false, GuideFor == Id), Shown++ ? 7 : 0);
			}
		}
		Add(M, For, 12);
		int32 N = 0;
		for (const FLLFact& F : G->Facts)
		{
			if (!GuideFor.IsEmpty() && !F.For.ContainsByPredicate([&](const FString& Q) { return Q.Contains(GuideFor); }))
			{
				continue;
			}
			TSharedRef<SVerticalBox> One = SNew(SVerticalBox);
			const FString When = NiceDate(F.Published);
			Add(One, Text(F.Title, 20, Ink, EWeight::SemiBold, 800));
			Add(One, Text(F.Text, 18, Ink, EWeight::Regular, 800), 3);
			Add(One, Link(When.IsEmpty() ? F.Source : FString::Printf(TEXT("%s, %s"), *F.Source, *When), F.Url, 15, 760), 6);
			Add(M, SNew(SBorder).BorderImage(Round(Cream, 16)).Padding(FMargin(20, 14, 20, 15))[One], N++ ? 11 : 16);
		}
		if (!N)
		{
			Add(M, Text(TEXT("Nothing just for you at this stop. Try Everyone."), 18, Soft), 16);
		}
		for (int32 I = 0; I < G->Changes.Num(); ++I)
		{
			if (!I)
			{
				Add(M, Text(TEXT("What's changing"), 22, Ink, EWeight::Title), 22);
			}
			Add(M, IconText(TEXT("time"), G->Changes[I], 17, Ink, EWeight::Regular, 800, Sea), 8);
		}
		// Right: a list to tick off, kept with the save.
		Add(R, Text(TEXT("Your list"), 24, Ink, EWeight::Title));
		for (int32 I = 0; I < G->Checklist.Num(); ++I)
		{
			const FString Mark = G->Id + TEXT("|") + G->Checklist[I].Text, Url = G->Checklist[I].Url;
			auto On = [P, Mark]() { return P->Data->Ticked.Contains(Mark); };
			TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
			AddRow(Row, SNew(STextBlock).Font(Font(EWeight::Icon, 25)).Text_Lambda([On]() { return FText::FromString(FString::Chr(Glyph(On() ? TEXT("ticked") : TEXT("box")))); }).ColorAndOpacity_Lambda([On]() { return FSlateColor(On() ? Green : Soft); }), 0, VAlign_Top);
			TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
			Add(T, SNew(STextBlock).Text(FText::FromString(G->Checklist[I].Text)).Font(Font(EWeight::Regular, 17)).WrapTextAt(300).LineHeightPercentage(1.12f).ColorAndOpacity_Lambda([On]() { return FSlateColor(On() ? Soft : Ink); }));
			if (!Url.IsEmpty())
			{
				Add(T, Link(TEXT("Open the page"), Url, 14), 2);
			}
			AddRow(Row, T, 10, VAlign_Top);
			Add(R, SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0).Cursor(EMouseCursor::Hand).OnMouseButtonDown_Lambda([P, Mark, W](const FGeometry&, const FPointerEvent&)
			{
				P->Data->Ticked.Contains(Mark) ? void(P->Data->Ticked.Remove(Mark)) : void(P->Data->Ticked.Add(Mark));
				P->Save();
				if (ULLAudio* A = ULLAudio::Get(W.Get()))
				{
					A->Play(TEXT("ui_toggle"), 0.7f);
				}
				return FReply::Handled();
			})[Row], 13);
		}
	}
	Add(R, Text(TEXT("If someone needs help"), 24, Ink, EWeight::Title), 28);
	for (const FLLHelp& H : S->Help)
	{
		TSharedRef<SVerticalBox> One = SNew(SVerticalBox);
		Add(One, Text(H.Name, 17, Ink, EWeight::SemiBold, 300));
		Add(One, Text(H.Contact, 16, Ink, EWeight::Regular, 300), 2);
		Add(One, Text(H.Who, 15, Soft, EWeight::Regular, 300), 2);
		Add(One, Link(TEXT("Website"), H.Url, 14), 4);
		Add(R, SNew(SBorder).BorderImage(Round(Hex(TEXT("FBE9DF")), 14)).Padding(FMargin(16, 12))[One], 10);
	}
	TSharedRef<SHorizontalBox> B = SNew(SHorizontalBox);
	// The outlines need a couple of pixels, or the scrolling area cuts them off.
	B->AddSlot().AutoWidth()[SNew(SBox).WidthOverride(236)[SNew(SScrollBox).Style(ScrollLook()).ScrollBarVisibility(EVisibility::Collapsed) + SScrollBox::Slot().Padding(3, 3, 3, 3)[L]]];
	B->AddSlot().FillWidth(1).Padding(31, 0, 26, 0)[SNew(SScrollBox).Style(ScrollLook()).ScrollBarStyle(BarLook()).ScrollBarThickness(FVector2D(6, 6)) + SScrollBox::Slot().Padding(3, 0, 14, 10)[M]];
	B->AddSlot().AutoWidth()[SNew(SBox).WidthOverride(366)[SNew(SScrollBox).Style(ScrollLook()).ScrollBarStyle(BarLook()).ScrollBarThickness(FVector2D(6, 6)) + SScrollBox::Slot().Padding(0, 0, 14, 10)[R]]];
	return Sheet(TEXT("Onboarding guide"), FString::Printf(TEXT("Real information from official sources, checked on %s. Dates and fees change, so follow the link before you decide."), *NiceDate(S->GuideDate)), B);
}

// ------------------------------------------------------------------ what Kaki believes about you

TSharedRef<SWidget> SLLRoot::Notebook()
{
	TWeakObjectPtr<ALLDirector> W = D;
	ULLProfile* P = ULLProfile::Get(D.Get());
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox), R = SNew(SVerticalBox);
	int32 N = 0;
	for (const auto& Rule : ULLProfile::Rules())
	{
		const FString Id = Rule.Key;
		auto B = [P, Id]() -> const FLLBelief& { return P->Data->Beliefs.FindOrAdd(Id); };
		TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
		TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
		Add(T, Text(Rule.Value, 20, Ink, EWeight::SemiBold));
		Add(T, Live([B]() { const FLLBelief& X = B(); return X.Tries ? FString::Printf(TEXT("%s. %d of %d right"), *Lately(X), X.Right, X.Tries) : Lately(X); }, 16, Soft), 1);
		Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(360)[T]];
		Row->AddSlot().FillWidth(1).VAlign(VAlign_Center).Padding(14, 0, 22, 0)
		[
			SNew(SBox).HeightOverride(14)[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(Line, 7))]
				+ SOverlay::Slot().HAlign(HAlign_Left)[SNew(SBox).WidthOverride_Lambda([B]() { return FOptionalSize(14 + 270 * B().Knows); })[SNew(SImage).Image_Lambda([B]() { return Round(B().Tries ? (B().Knows > 0.74f ? Green : Yellow) : Hex(TEXT("BFB59A")), 7); })]]]
		];
		AddRow(Row, Button(TEXT("I know this"), nullptr, [P, Id]() { P->Correct(Id, true); }, 1, FString(), 15));
		AddRow(Row, Button(TEXT("Not yet"), nullptr, [P, Id]() { P->Correct(Id, false); }, 1, FString(), 15), 8);
		Add(L, Row, N++ ? 17 : 0);
	}
	Add(R, IconText(TEXT("loop"), TEXT("How I use this"), 22, Ink, EWeight::SemiBold));
	Add(R, Text(TEXT("When you answer, I update my guess. If an idea is new to you, I explain it first. If you know it, I keep quiet. After a few stops I ask again, because coming back to something is how it lasts."), 18, Ink, EWeight::Regular, 425), 8);
	Add(R, Text(TEXT("It's the same loop you design for everyone else."), 18, Ink, EWeight::Medium, 425), 12);
	Add(R, Text(TEXT("Let me adapt my hints"), 20, Ink, EWeight::SemiBold), 28);
	TSharedRef<SHorizontalBox> Sw = SNew(SHorizontalBox);
	AddRow(Sw, Button(TEXT("Yes"), nullptr, [P]() { P->Data->bAdapt = true; P->Save(); }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([P]() { return P->Data->bAdapt; })));
	AddRow(Sw, Button(TEXT("No, the same for everyone"), nullptr, [P]() { P->Data->bAdapt = false; P->Save(); }, 1, FString(), 17, false, TAttribute<bool>::CreateLambda([P]() { return !P->Data->bAdapt; })), 8);
	Add(R, Sw, 9, HAlign_Left);
	Add(R, Button(TEXT("Forget what you know about me"), TEXT("retry"), [P, W]() { P->Forget(); W->Toast(TEXT("Forgotten. Nice to meet you, Captain.")); }, 1, FString(), 17), 26, HAlign_Left);
	Add(R, Text(TEXT("This is saved on your computer only. Your stars stay either way."), 16, Soft, EWeight::Regular, 425), 9);
	return Sheet(TEXT("Kaki's notebook"), TEXT("What I think you know. It's only a guess, so tell me when I'm wrong."),
		SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 40, 0)[SNew(SScrollBox).Style(ScrollLook()).ScrollBarVisibility(EVisibility::Collapsed) + SScrollBox::Slot().Padding(0, 3, 4, 3)[L]] + SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(490)[SNew(SBorder).BorderImage(Round(Cream, 20)).Padding(FMargin(26, 24))[R]]]);
}

// ------------------------------------------------------------------ credits

TSharedRef<SWidget> SLLRoot::Credits()
{
	const ULLProfile* P = ULLProfile::Get(D.Get());
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox), R = SNew(SVerticalBox);
	auto Block = [](const TSharedRef<SVerticalBox>& B, const TCHAR* Head, const TCHAR* Body, const TCHAR* Url)
	{
		Add(B, Text(Head, 21, Ink, EWeight::SemiBold, 640), 20);
		Add(B, Text(Body, 17, Ink, EWeight::Regular, 640), 3);
		if (Url)
		{
			Add(B, Link(Url, Url, 15), 4);
		}
	};
	if (P->Data->bFinale)
	{
		TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
		Add(T, Text(TEXT("Your journey"), 26, Paper, EWeight::Title));
		Add(T, Text(FString::Printf(TEXT("%d stars. %d people helped by designs that worked. %.0f hours a week given back to the people who look after them."), P->TotalStars(), P->Data->PeopleHelped, P->Data->Hours), 19, Paper, EWeight::Regular, 600), 5);
		Add(L, SNew(SBorder).BorderImage(Round(Green, 20)).Padding(FMargin(24, 18, 24, 20))[T]);
	}
	Block(L, TEXT("The map"), TEXT("Streets, buildings, parks and stations are © OpenStreetMap contributors, under the Open Database Licence. Height of the land from Mapzen terrain tiles on AWS."), TEXT("https://www.openstreetmap.org/copyright"));
	Block(L, TEXT("Schools, preschools and flats"), TEXT("The school directory, preschool locations and HDB building heights come from data.gov.sg, under Singapore's Open Data Licence."), TEXT("https://data.gov.sg/open-data-licence"));
	Block(L, TEXT("What inspired it"), TEXT("Driving real Singapore streets, with doors, a yellow box and chatty passengers, was inspired by Bus Driver SG by zeyu2001. No code or art was copied."), TEXT("https://busdriver.sg"));
	Block(L, TEXT("Who's in it"), TEXT("Every person and story here is made up. No school, campus or agency shown on the map took part in, or endorses, this game."), nullptr);
	Block(R, TEXT("Made with"), TEXT("Lifelong Loop uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere. Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved. The models were made in Blender 5.3."), nullptr);
	Block(R, TEXT("People, buildings and music"), TEXT("The characters, landmarks, vehicles, trees, textures, music and sounds were all generated by scripts written for this game. They're in the project's repository."), nullptr);
	Block(R, TEXT("Lettering"), TEXT("Lexend and Young Serif, under the SIL Open Font Licence. Material Icons by Google, under Apache 2.0."), nullptr);
	Block(R, TEXT("The science"), TEXT("Each result links to a study. The simulation is a teaching tool built from published findings. It can't predict what would happen in a real class."), nullptr);
	return Sheet(TEXT("Credits"), FString(), SNew(SScrollBox).Style(ScrollLook()).ScrollBarStyle(BarLook()).ScrollBarThickness(FVector2D(6, 6)) + SScrollBox::Slot()[SNew(SHorizontalBox) + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 40, 0)[L] + SHorizontalBox::Slot().FillWidth(1).Padding(20, 0, 20, 0)[R]]);
}
