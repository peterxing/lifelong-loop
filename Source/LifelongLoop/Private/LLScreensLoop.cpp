#include "LLScreenKit.h"

using namespace LLKit;

namespace
{
	const TCHAR* StepNames[] = {TEXT("Notice"), TEXT("Design"), TEXT("Run"), TEXT("Check"), TEXT("Result")};

	/** Where the player is in the round: notice, design, run, check, result. */
	TSharedRef<SWidget> Steps(int32 At)
	{
		TSharedRef<SHorizontalBox> B = SNew(SHorizontalBox);
		for (int32 I = 0; I < 5; ++I)
		{
			if (I)
			{
				AddRow(B, SNew(SBox).WidthOverride(22).HeightOverride(4)[SNew(SImage).Image(Round(I <= At ? Green : Line, 2))], 6);
			}
			TSharedRef<SHorizontalBox> One = SNew(SHorizontalBox);
			AddRow(One, SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(Round(I < At ? Green : I == At ? Yellow : FLinearColor::Transparent, 8, I > At ? Line : Green, 2.5f))]);
			AddRow(One, Text(StepNames[I], 15, I == At ? Ink : Soft, I == At ? EWeight::SemiBold : EWeight::Regular), 6);
			AddRow(B, One, I ? 6 : 0);
		}
		return B;
	}

	FString TimesInTen(float V) { return FString::Printf(TEXT("%d in 10"), FMath::RoundToInt(V * 10)); }

	FString ChallengeSays(float C)
	{
		return C < 0.69f ? FString::Printf(TEXT("Hard: right about %s"), *TimesInTen(C)) : C < 0.87f ? FString::Printf(TEXT("A stretch: right about %s"), *TimesInTen(C)) : FString::Printf(TEXT("Easy: right about %s"), *TimesInTen(C));
	}
	FString SpacingSays(float S)
	{
		return S < 0.08f ? FString(TEXT("Never: always something new")) : S < 0.6f ? FString::Printf(TEXT("%d of every 10 go back to old ideas"), FMath::RoundToInt(S * 10)) : FString::Printf(TEXT("%d of every 10: mostly going back"), FMath::RoundToInt(S * 10));
	}
	FString CheckSays(float C)
	{
		return C < 0.25f ? FString(TEXT("None planned")) : C < 1.5f ? FString(TEXT("About one a week, for those who need it")) : C < 2.5f ? FString(TEXT("About two a week, for those who need it")) : FString(TEXT("About three a week. That takes real time"));
	}

	FString FixFor(const FString& Worst)
	{
		static const TMap<FString, FString> F = {{TEXT("mirage"), TEXT("Give hints before answers, and ask them to try it alone")}, {TEXT("trust"), TEXT("Keep less data, show what's kept, and ask people what they'd change")}, {TEXT("waiting"), TEXT("Make time for a person to talk to everyone it flagged")},
			{TEXT("struggling"), TEXT("Take one step back, so practice is within reach")}, {TEXT("coasting"), TEXT("Make the practice a little harder")}, {TEXT("forgetting"), TEXT("Bring older ideas back more often")}};
		return F.FindRef(Worst);
	}

	TSharedRef<SWidget> Number(const FString& N, const FString& Label, const FLinearColor& C, float Wide = 150)
	{
		TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
		Add(B, Text(N, 34, C, EWeight::Title));
		Add(B, Text(Label, 15, Soft, EWeight::Regular, Wide), 1);
		return SNew(SBox).WidthOverride(Wide)[B];
	}

	TSharedRef<SWidget> StarRow(bool bOn, const FString& Head, const FString& Note)
	{
		TSharedRef<SHorizontalBox> R = SNew(SHorizontalBox);
		AddRow(R, Icon(Glyph(bOn ? TEXT("star") : TEXT("star_off")), 38, bOn ? Hex(TEXT("F0AE12")) : Line), 0, VAlign_Top);
		TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
		Add(T, Text(Head, 20, Ink, EWeight::SemiBold, 540));
		Add(T, Text(Note, 17, Soft, EWeight::Regular, 540), 1);
		AddRow(R, T, 14, VAlign_Top);
		return R;
	}
}

TSharedRef<SWidget> SLLRoot::Side(TSharedRef<SWidget> In, float Wide)
{
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(false)]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0, 92, 40, 30)
		[
			Enter(Card(SNew(SBox).WidthOverride(Wide).MaxDesiredHeight(860)[SNew(SScrollBox).Style(ScrollLook()).ScrollBarVisibility(EVisibility::Collapsed) + SScrollBox::Slot()[In]], FMargin(34, 28), Paper, 26), FVector2D(46, 0))
		];
}

TSharedRef<SWidget> SLLRoot::KakiLine(float Wrap)
{
	TWeakObjectPtr<ALLDirector> W = D;
	TSharedRef<SHorizontalBox> R = SNew(SHorizontalBox);
	AddRow(R, SNew(SBox).WidthOverride(36).HeightOverride(36)[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(Yellow, 18))] + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Icon(Glyph(TEXT("smile")), 24, Ink)]], 0, VAlign_Top);
	TSharedRef<SVerticalBox> T = SNew(SVerticalBox);
	Add(T, Text(TEXT("Kaki"), 15, Soft, EWeight::SemiBold));
	Add(T, Live([W]() { return W.IsValid() ? W->KakiSays : FString(); }, 19, Ink, EWeight::Regular, Wrap - 90), 1);
	AddRow(R, T, 14, VAlign_Top);
	return SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && !W->KakiSays.IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		[SNew(SBorder).BorderImage(Round(Hex(TEXT("FFF0C4")), 18)).Padding(FMargin(16, 13, 20, 15))[R]];
}

// ------------------------------------------------------------------ notice

TSharedRef<SWidget> SLLRoot::Notice()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLOpportunity* O = D->What();
	if (!O)
	{
		return SNullWidget::NullWidget;
	}
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Steps(0));
	Add(B, Text(O->Title, 36, Ink, EWeight::Title, 640), 18);
	Add(B, Text(O->Notice.Ask, 22, Soft, EWeight::Medium, 640), 6);
	for (int32 I = 0; I < O->Notice.Options.Num(); ++I)
	{
		const bool bGood = O->Notice.Options[I].bGood;
		Add(B, SNew(SLLChoice).Say(O->Notice.Options[I].Say).Number(I + 1).Do([W, I]() { W->ChooseNotice(I); })
			.State_Lambda([W, I, bGood]() { return !W.IsValid() || W->NoticePick == INDEX_NONE ? 0 : bGood ? 2 : W->NoticePick == I ? 3 : 4; }), I ? 12 : 20);
	}
	if (D->NoticePick != INDEX_NONE)
	{
		Add(B, Appear(KakiLine(640)), 18);
		Add(B, Button(TEXT("Design an agent to help"), TEXT("next"), [W]() { W->AfterNotice(); }, 0, TEXT("Enter"), 21), 20, HAlign_Right);
	}
	return Side(B);
}

// ------------------------------------------------------------------ design

TSharedRef<SWidget> SLLRoot::Design()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLOpportunity* O = D->What();
	if (!O)
	{
		return SNullWidget::NullWidget;
	}
	static const TCHAR* Names[] = {TEXT("What it looks at"), TEXT("What it does"), TEXT("Who decides")};
	static const TCHAR* Icons[] = {TEXT("eye"), TEXT("touch"), TEXT("hands")};
	const int32 Slot = D->Slot;
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Steps(1));
	Add(B, Text(TEXT("Design the agent"), 36, Ink, EWeight::Title), 18);
	TSharedRef<SHorizontalBox> Tabs = SNew(SHorizontalBox);
	for (int32 I = 0; I < 3; ++I)
	{
		const bool bSet = D->Picks[I] != INDEX_NONE;
		AddRow(Tabs, Button(Names[I], bSet && I != Slot ? TEXT("check") : Icons[I], [W, I]() { if (I == 0 || W->Picks[I - 1] != INDEX_NONE) { W->Slot = I; } }, 1, FString(), 17, false, I == Slot), I ? 9 : 0);
	}
	Add(B, Tabs, 16);
	Add(B, Text(O->Picks[Slot].Ask, 22, Soft, EWeight::Medium, 640), 20);
	for (int32 I = 0; I < O->Picks[Slot].Options.Num(); ++I)
	{
		Add(B, SNew(SLLChoice).Say(O->Picks[Slot].Options[I].Say).Number(I + 1).Do([W, Slot, I]() { W->ChoosePick(Slot, I); })
			.State_Lambda([W, Slot, I]() { return W.IsValid() && W->Picks[Slot] == I ? 1 : 0; }), I ? 12 : 14);
	}
	Add(B, KakiLine(640), 18);
	Add(B, SNew(SBox).Visibility_Lambda([W, Slot]() { return W.IsValid() && W->Picks[Slot] != INDEX_NONE ? EVisibility::Visible : EVisibility::Hidden; })
		[Button(Slot < 2 ? TEXT("Next") : TEXT("Set the dials"), TEXT("next"), [W]() { W->PickDone(); }, 0, TEXT("Enter"), 21)], 20, HAlign_Right);
	return Side(B);
}

// ------------------------------------------------------------------ dials

TSharedRef<SWidget> SLLRoot::DialRows(bool bShort)
{
	TWeakObjectPtr<ALLDirector> W = D;
	struct FRow { const TCHAR *Name, *Icon, *Why; float Low, High; TFunction<float&(FLLDials&)> At; TFunction<FString(float)> Says; };
	const FRow Rows[] = {
		{TEXT("How hard the practice is"), TEXT("tune"), TEXT("Too easy is dull. Too hard is stressful."), 0.60f, 0.96f, [](FLLDials& X) -> float& { return X.Challenge; }, ChallengeSays},
		{TEXT("How often old ideas come back"), TEXT("replay"), TEXT("Meeting an idea again after a gap makes it last."), 0.f, 0.8f, [](FLLDials& X) -> float& { return X.Spacing; }, SpacingSays},
		{TEXT("Chats with a person"), TEXT("hands"), TEXT("They help people who are stuck or low, but they take someone's time."), 0.f, 3.f, [](FLLDials& X) -> float& { return X.CheckIns; }, CheckSays}};
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	for (int32 I = 0; I < 3; ++I)
	{
		const FRow R = Rows[I];
		TSharedRef<SHorizontalBox> H = SNew(SHorizontalBox);
		AddRow(H, Icon(Glyph(R.Icon), 22, Green));
		AddRow(H, Text(R.Name, bShort ? 17 : 20, Ink, EWeight::SemiBold), 9);
		Add(B, H, I ? (bShort ? 12 : 22) : 0);
		if (!bShort)
		{
			Add(B, Text(R.Why, 17, Soft, EWeight::Regular, 640), 3);
		}
		Add(B, SNew(SLLDial).Low(R.Low).High(R.High).Value_Lambda([W, R]() { return W.IsValid() ? R.At(W->Dials) : 0.f; }).Set([W, R](float V) { if (W.IsValid()) { R.At(W->Dials) = V; } }), 4);
		Add(B, Live([W, R]() { return W.IsValid() ? R.Says(R.At(W->Dials)) : FString(); }, bShort ? 15 : 18, Green, EWeight::Medium), 1);
	}
	return B;
}

TSharedRef<SWidget> SLLRoot::DialsBoard()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLOpportunity* O = D->What();
	if (!O)
	{
		return SNullWidget::NullWidget;
	}
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Steps(1));
	Add(B, Text(TEXT("Set the dials"), 36, Ink, EWeight::Title), 18);
	TSharedRef<SVerticalBox> Plan = SNew(SVerticalBox);
	static const TCHAR* Icons[] = {TEXT("eye"), TEXT("touch"), TEXT("hands")};
	for (int32 I = 0; I < 3; ++I)
	{
		if (O->Picks[I].Options.IsValidIndex(D->Picks[I]))
		{
			Add(Plan, IconText(Icons[I], O->Picks[I].Options[D->Picks[I]].Say, 17, Ink, EWeight::Regular, 560), I ? 8 : 0);
		}
	}
	Add(B, SNew(SBorder).BorderImage(Round(Cream, 16)).Padding(FMargin(18, 15))[Plan], 14);
	Add(B, DialRows(false), 22);
	Add(B, Text(TEXT("They're set to a sensible start. Change them if you think this group needs something different."), 17, Soft, EWeight::Regular, 640), 18);
	TSharedRef<SHorizontalBox> Go = SNew(SHorizontalBox);
	AddRow(Go, Button(TEXT("Run it for ten weeks"), TEXT("play"), [W]() { W->RunLoop(); }, 3, TEXT("Enter"), 22));
	Add(B, Go, 20, HAlign_Right);
	return Side(B);
}

// ------------------------------------------------------------------ the loop

TSharedRef<SWidget> SLLRoot::LoopBoard()
{
	TWeakObjectPtr<ALLDirector> W = D;
	static const TCHAR* Names[] = {TEXT("Sense"), TEXT("Understand"), TEXT("Act"), TEXT("Check"), TEXT("Adjust")};
	static const TCHAR* Notes[] = {TEXT("what someone just did"), TEXT("what they know so far"), TEXT("choose the next step"), TEXT("did it help?"), TEXT("change the plan")};
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	TSharedRef<SHorizontalBox> Head = SNew(SHorizontalBox);
	AddRow(Head, Live([W]() { return FString::Printf(TEXT("Week %d of %d"), W.IsValid() ? W->Sim.Week : 0, FLLSim::Weeks); }, 32, Ink, EWeight::Title));
	TSharedRef<SHorizontalBox> Ring = SNew(SHorizontalBox);
	for (int32 I = 0; I < 5; ++I)
	{
		auto On = [W, I]() { return W.IsValid() && int32(FMath::Fmod(FMath::Max(0.f, W->WeekClock) / 1.15f, 1.f) * 5) == I; };
		if (I)
		{
			AddRow(Ring, Icon(Glyph(TEXT("next")), 18, Line), 8);
		}
		AddRow(Ring, SNew(SBorder).Padding(FMargin(15, 7)).BorderImage_Lambda([On]() { return Round(On() ? Green : Cream, 17); }).ToolTipText(FText::FromString(Notes[I]))
			[SNew(STextBlock).Text(FText::FromString(Names[I])).Font(Font(EWeight::SemiBold, 17)).ColorAndOpacity_Lambda([On]() { return FSlateColor(On() ? Paper : Ink); })], I ? 8 : 0);
	}
	AddRow(Ring, Icon(Glyph(TEXT("loop")), 24, Green), 12);
	Head->AddSlot().FillWidth(1).HAlign(HAlign_Right).VAlign(VAlign_Center)[Ring];
	Add(B, Head);
	Add(B, SNew(SBox).HeightOverride(370).WidthOverride(1560)[SNew(SLLSimView).Director(D)], 16);
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(false)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)[Appear(Card(B, FMargin(36, 24, 36, 26), Paper, 26), 0, FVector2D(0, 50))];
}

TSharedRef<SWidget> SLLRoot::CheckBoard()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLCheck& C = D->HalfWay;
	const FString Fix = FixFor(C.Worst);
	const FString Unit = D->What() ? D->What()->Unit : FString(TEXT("people"));
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
	Add(L, Steps(3));
	Add(L, SNew(SBox).HeightOverride(392).WidthOverride(980)[SNew(SLLSimView).Director(D)], 18);
	TSharedRef<SVerticalBox> R = SNew(SVerticalBox);
	Add(R, Text(TEXT("Half-way check"), 32, Ink, EWeight::Title));
	Add(R, Text(TEXT("You ask everyone, and give a short paper quiz."), 17, Soft, EWeight::Regular, 500), 2);
	TSharedRef<SVerticalBox> Facts = SNew(SVerticalBox);
	auto Fact = [&](const TCHAR* I, const FString& S, bool bBad) { Add(Facts, IconText(I, S, 17, bBad ? Hex(TEXT("A8401F")) : Ink, bBad ? EWeight::Medium : EWeight::Regular, 420, bBad ? Coral : Green), 6); };
	Fact(TEXT("mind"), FMath::Abs(C.Mirage) < 0.05f ? FString(TEXT("What the agent thinks they know matches the quiz")) : C.Mirage > 0 ? FString::Printf(TEXT("The agent thinks they know %d points more than the quiz shows"), FMath::RoundToInt(C.Mirage * 100)) : FString::Printf(TEXT("They know %d points more than the agent thinks"), FMath::RoundToInt(-C.Mirage * 100)), C.Mirage > 0.12f);
	Fact(TEXT("heart"), C.Waiting == 0 ? FString(TEXT("Nobody it flagged is still waiting for a chat")) : FString::Printf(TEXT("%d flagged, but nobody has talked to them yet"), C.Waiting), C.Waiting > 1);
	Fact(TEXT("tune"), C.Struggling + C.Coasting == 0 ? FString(TEXT("The practice is about right for everyone")) : FString::Printf(TEXT("Too hard for %d, too easy for %d of the %s"), C.Struggling, C.Coasting, *Unit), C.Struggling > 3);
	Fact(TEXT("shield"), FString::Printf(TEXT("%d in 10 would trust it with their work"), FMath::RoundToInt(C.Trust * 10)), C.Trust < 0.45f);
	Add(R, Facts, 10);
	Add(R, KakiLine(500), 16);
	if (Fix.IsEmpty())
	{
		Add(R, Button(TEXT("Carry on"), TEXT("play"), [W]() { W->AdjustLoop(false); }, 0, TEXT("Enter"), 20, true), 18);
	}
	else
	{
		Add(R, Button(TEXT("Adjust the agent"), TEXT("loop"), [W]() { W->AdjustLoop(true); }, 3, TEXT("Enter"), 20, true, false, Fix), 18);
		Add(R, Text(Fix + TEXT("."), 16, Soft, EWeight::Regular, 500), 7);
		Add(R, Button(TEXT("Leave it as it is"), nullptr, [W]() { W->AdjustLoop(false); }, 1, FString(), 17, true), 12);
	}
	TSharedRef<SHorizontalBox> B = SNew(SHorizontalBox);
	AddRow(B, L, 0, VAlign_Top);
	AddRow(B, SNew(SBox).WidthOverride(510)[R], 44, VAlign_Top);
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(false)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)[Card(B, FMargin(36, 26, 36, 28), Paper, 26)];
}

// ------------------------------------------------------------------ result

TSharedRef<SWidget> SLLRoot::ResultBoard()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLOpportunity* O = D->What();
	const FLLResult& R = D->Outcome;
	if (!O)
	{
		return SNullWidget::NullWidget;
	}
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Steps(4));
	Add(B, Text(R.Stars == 3 ? TEXT("It worked, for everyone") : R.Stars == 2 ? TEXT("Better, with something to fix") : R.Stars == 1 ? TEXT("Not quite there") : TEXT("This one did harm"), 36, Ink, EWeight::Title, 640), 18);
	Add(B, Text(R.Stars >= 2 ? O->Win : O->Lose, 20, Ink, EWeight::Regular, 640), 6);
	const bool bTeach = O->Goal == TEXT("teaching"), bWell = O->Goal == TEXT("wellbeing");
	Add(B, StarRow(R.bGoal, bTeach ? TEXT("Time given back") : bWell ? TEXT("People are doing better") : TEXT("They learned more, and kept it"),
		bTeach ? FString::Printf(TEXT("%.1f hours a week. The aim was 1.5."), R.Hours) : bWell ? FString::Printf(TEXT("%+.1f points for wellbeing. The aim was 2."), R.Wellbeing) : FString::Printf(TEXT("%+.1f points, still there two weeks later. The aim was 2.5."), R.Points)), 20);
	Add(B, StarRow(R.bNoHarm, TEXT("Nobody paid for it"), R.bNoHarm ? TEXT("Learning, wellbeing and workload all held up.") : R.Points <= -0.5f ? TEXT("They learned less than they would have without it.") : R.Wellbeing <= -1.f ? TEXT("People felt worse than they would have without it.") : TEXT("It cost more hours than it saved.")), 12);
	Add(B, StarRow(R.bTogether, TEXT("Everyone came along"), R.Trust < 0.66f ? FString::Printf(TEXT("Only %d in 10 trust it."), FMath::RoundToInt(R.Trust * 10)) : R.Gap >= 3.0f ? FString(TEXT("Those already ahead gained the most.")) : FString::Printf(TEXT("%d in 10 trust it, and nobody was left behind."), FMath::RoundToInt(R.Trust * 10))), 12);
	TSharedRef<SHorizontalBox> N = SNew(SHorizontalBox);
	auto Col = [](float V, float Zero) { return V > Zero ? Green : V < -Zero ? Coral : Soft; };
	AddRow(N, Number(FString::Printf(TEXT("%+.1f"), R.Points), TEXT("points learned"), Col(R.Points, 0.4f)), 0, VAlign_Top);
	AddRow(N, Number(FString::Printf(TEXT("%+.1f"), R.Hours), TEXT("hours a week"), Col(R.Hours, 0.2f)), 8, VAlign_Top);
	AddRow(N, Number(FString::Printf(TEXT("%+.1f"), R.Wellbeing), TEXT("wellbeing points"), Col(R.Wellbeing, 0.4f)), 8, VAlign_Top);
	AddRow(N, Number(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(R.Trust * 100)), TEXT("trust"), R.Trust >= 0.66f ? Green : Coral), 8, VAlign_Top);
	Add(B, SNew(SBorder).BorderImage(Round(Cream, 16)).Padding(FMargin(20, 12))[N], 20);
	Add(B, Text(TEXT("Compared with the same group without an agent, in a simulation."), 14, Soft), 5);
	if (R.Stars < 3)
	{
		// Say which choice held it back, so a second try is a better one.
		for (int32 I = 0; I < 3; ++I)
		{
			if (O->Picks[I].Options.IsValidIndex(D->Picks[I]) && !O->Picks[I].Options[D->Picks[I]].bGood)
			{
				static const TCHAR* Icons[] = {TEXT("eye"), TEXT("touch"), TEXT("hands")};
				Add(B, IconText(Icons[I], O->Picks[I].Options[D->Picks[I]].Why, 18, Ink, EWeight::Regular, 580, Coral), 12);
			}
		}
	}
	TSharedRef<SVerticalBox> E = SNew(SVerticalBox);
	Add(E, Text(TEXT("What the research says"), 17, Ink, EWeight::SemiBold));
	Add(E, Text(O->ProofText, 17, Ink, EWeight::Regular, 600), 4);
	Add(E, Link(O->ProofSource, O->ProofUrl, 16, 560), 6);
	Add(E, IconText(TEXT("shield"), O->Safety, 16, Soft, EWeight::Regular, 570), 10);
	Add(B, SNew(SBorder).BorderImage(Round(Hex(TEXT("E6F1EA")), 16)).Padding(FMargin(18, 14, 18, 16))[E], 18);
	TSharedRef<SHorizontalBox> Go = SNew(SHorizontalBox);
	if (R.Stars < 3)
	{
		AddRow(Go, Button(TEXT("Try another design"), TEXT("retry"), [W]() { W->RetryLoop(); }, 1, TEXT("R"), 19));
	}
	AddRow(Go, Button(TEXT("Done here"), TEXT("check"), [W]() { W->CloseLoop(); }, 0, TEXT("Enter"), 20), 12);
	Add(B, Go, 20, HAlign_Right);
	return Side(B);
}

// ------------------------------------------------------------------ recall

TSharedRef<SWidget> SLLRoot::Recall()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLStageInfo* S = D->Stage();
	if (!S)
	{
		return SNullWidget::NullWidget;
	}
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, IconText(TEXT("replay"), TEXT("Before we go, one question from earlier"), 18, Soft, EWeight::Medium));
	Add(B, Text(S->Recall.Ask, 30, Ink, EWeight::Title, 800), 12);
	for (int32 I = 0; I < S->Recall.Options.Num(); ++I)
	{
		const bool bGood = S->Recall.Options[I].bGood;
		Add(B, SNew(SLLChoice).Say(S->Recall.Options[I].Say).Number(I + 1).Do([W, I]() { W->AnswerRecall(I); })
			.State_Lambda([W, I, bGood]() { return !W.IsValid() || W->RecallPick == INDEX_NONE ? 0 : bGood ? 2 : W->RecallPick == I ? 3 : 4; }), I ? 12 : 20);
	}
	if (D->RecallPick != INDEX_NONE)
	{
		Add(B, Appear(KakiLine(800)), 18);
		Add(B, Button(TEXT("Stamp my passport"), TEXT("next"), [W]() { W->AfterRecall(); }, 0, TEXT("Enter"), 21), 20, HAlign_Right);
	}
	else
	{
		Add(B, Text(TEXT("Remembering something after a break is what makes it stick. It works on captains too."), 17, Soft, EWeight::Regular, 800), 18);
	}
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Deep.CopyWithNewOpacity(0.35f)).Visibility(EVisibility::HitTestInvisible)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Enter(Card(SNew(SBox).WidthOverride(840)[B], FMargin(40, 34), Paper, 28), FVector2D(0, 40))];
}

// ------------------------------------------------------------------ passport stamp

TSharedRef<SWidget> SLLRoot::Stamp()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLStageInfo* S = D->Stage();
	const ULLStory* Story = ULLStory::Get(D.Get());
	const ULLProfile* P = ULLProfile::Get(D.Get());
	if (!S)
	{
		return SNullWidget::NullWidget;
	}
	const int32 At = Story->StageIndex(S->Id), Most = D->Rooms.Num() * 3, Got = P->StarsFor(S->Id);
	// Left page: the stamp.
	TSharedRef<SVerticalBox> Mark = SNew(SVerticalBox);
	Add(Mark, Text(FString::Printf(TEXT("STOP %d"), At + 1), 20, Green, EWeight::Bold), 0, HAlign_Center);
	Add(Mark, Text(S->Name, 34, Green, EWeight::Title, 270, true), 2, HAlign_Center);
	Add(Mark, Text(S->Age, 18, Green, EWeight::Medium), 4, HAlign_Center);
	Add(Mark, Text(FString::Printf(TEXT("%d of %d stars"), Got, Most), 18, Green, EWeight::SemiBold), 10, HAlign_Center);
	TSharedRef<SWidget> Seal = SNew(SBox).WidthOverride(340).HeightOverride(340)
		[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(Hex(TEXT("E3F0E6")), 170, Green, 7))] + SOverlay::Slot().Padding(15)[SNew(SImage).Image(Round(FLinearColor::Transparent, 155, Green, 2.5f))] + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Mark]];
	Seal->SetRenderTransformPivot(FVector2D(0.5, 0.5));
	Seal->SetRenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-7.f))));
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
	Add(L, Text(TEXT("Learning passport"), 28, Ink, EWeight::Title), 0, HAlign_Center);
	Add(L, Appear(Seal, 0.25f, FVector2D(0, -70)), 24, HAlign_Center);
	const FLLStageRecord* Kept = P->Data->Stages.Find(S->Id);
	const int32 Driven = Kept ? Kept->RideStars : 0;
	if (Driven > 0)
	{
		Add(L, Text(FString::Printf(TEXT("and %d of 3 for the drive"), Driven), 19, Soft, EWeight::Medium), 26, HAlign_Center);
	}
	Add(L, Text(FString::Printf(TEXT("%d stars in all"), P->TotalStars()), 19, Ink, EWeight::SemiBold), Driven > 0 ? 4 : 26, HAlign_Center);
	// Right page: what a family starting this stage would want to know.
	TSharedRef<SVerticalBox> R = SNew(SVerticalBox);
	Add(R, Text(TEXT("If this stop is next for your family"), 28, Ink, EWeight::Title, 720));
	if (const FLLGuideStage* G = Story->Guide(S->Id))
	{
		for (int32 I = 0; I < FMath::Min(3, G->Facts.Num()); ++I)
		{
			const FLLFact& F = G->Facts[I];
			TSharedRef<SVerticalBox> One = SNew(SVerticalBox);
			Add(One, Text(F.Title, 20, Ink, EWeight::SemiBold, 660));
			Add(One, Text(F.Text, 18, Ink, EWeight::Regular, 660), 3);
			Add(One, Link(F.Source, F.Url, 15, 620), 5);
			Add(R, SNew(SBorder).BorderImage(Round(Cream, 16)).Padding(FMargin(20, 14, 20, 15))[One], I ? 12 : 16);
		}
		Add(R, Text(FString::Printf(TEXT("Checked on %s. Dates and fees change, so follow the link before you decide."), *NiceDate(Story->GuideDate)), 15, Soft, EWeight::Regular, 720), 12);
	}
	else
	{
		Add(R, Text(TEXT("The guide for this stop isn't ready yet."), 18, Soft), 14);
	}
	TSharedRef<SHorizontalBox> Go = SNew(SHorizontalBox);
	const FString Id = S->Id;
	AddRow(Go, Button(TEXT("Open the full guide"), TEXT("book"), [this, W, Id]() { GuideStage = Id; W->Open(ELLPanel::Guide); }, 1, FString(), 19));
	AddRow(Go, Button(Story->Stages.IsValidIndex(At + 1) ? FString::Printf(TEXT("Next stop: %s"), *Story->Stages[At + 1].Name) : FString(TEXT("Back to where it began")), TEXT("bus"), [W]() { W->AfterStamp(); }, 3, TEXT("Enter"), 21), 12);
	Add(R, Go, 22, HAlign_Right);
	TSharedRef<SHorizontalBox> Book = SNew(SHorizontalBox);
	AddRow(Book, SNew(SBox).WidthOverride(430)[L], 0, VAlign_Center);
	AddRow(Book, SNew(SBox).WidthOverride(3).HeightOverride(560)[SNew(SImage).Image(Round(Line, 1.5f))], 34);
	AddRow(Book, SNew(SBox).WidthOverride(740)[R], 40, VAlign_Center);
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(Deep.CopyWithNewOpacity(0.45f)).Visibility(EVisibility::HitTestInvisible)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Appear(Card(Book, FMargin(46, 40), Paper, 28), 0, FVector2D(0, 46))];
}
