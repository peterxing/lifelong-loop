#include "LLScreenKit.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/UserInterfaceSettings.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"

using namespace LLKit;

// ------------------------------------------------------------------ shared pieces

FString LLKit::Wrapped(const FString& S, const FSlateFontInfo& F, float Width)
{
	const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	FString Out = S;
	int32 Start = 0, Space = INDEX_NONE;
	for (int32 I = 0; I <= Out.Len(); ++I)
	{
		if (I == Out.Len() || Out[I] == TEXT(' '))
		{
			if (Space != INDEX_NONE && M->Measure(Out.Mid(Start, I - Start), F).X > Width)
			{
				Out[Space] = TEXT('\n');
				Start = Space + 1;
			}
			Space = I;
		}
	}
	return Out;
}

TSharedRef<SWidget> LLKit::Link(const FString& Label, const FString& Url, float Px, float Wrap)
{
	return SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0).Cursor(EMouseCursor::Hand)
		.OnMouseButtonDown_Lambda([Url](const FGeometry&, const FPointerEvent&) { Web(Url); return FReply::Handled(); }).ToolTipText(FText::FromString(Url))
		[SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth()[Text(Label, Px, Hex(TEXT("0A6A8A")), EWeight::Medium, Wrap)] + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(5, 1, 0, 0)[Icon(Glyph(TEXT("open")), Px, Hex(TEXT("0A6A8A")))]];
}

namespace
{
	/** Markers floating over each room on the plaza. */
	class SMarkers : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SMarkers) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ALLDirector>, Director)
		SLATE_END_ARGS()
		void Construct(const FArguments& A)
		{
			D = A._Director;
			SetVisibility(EVisibility::HitTestInvisible);
		}
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(10, 10); }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
		{
			const APlayerController* PC = D.IsValid() ? D->GetWorld()->GetFirstPlayerController() : nullptr;
			if (!PC)
			{
				return Layer;
			}
			const ULLProfile* P = ULLProfile::Get(D.Get());
			const FLLStageRecord* R = P->Data->Stages.Find(D->StageId);
			const TSharedRef<FSlateFontMeasure> M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
			const FVector2D Z(G.GetLocalSize());
			FVector Eye;
			FRotator Look;
			PC->GetPlayerViewPoint(Eye, Look);
			int32 Stacked[2] = {0, 0};
			for (int32 I = 0; I < D->Rooms.Num(); ++I)
			{
				const FVector To = Look.UnrotateVector(D->RoomMarker(I) - Eye);
				FVector2D S(0, 0);
				const bool bAhead = To.X > 50 && PC->ProjectWorldLocationToScreen(D->RoomMarker(I), S, true);
				S /= G.GetAccumulatedLayoutTransform().GetScale();
				// Rooms out of view keep a marker at that side of the screen, pointing the way.
				const int32 Edge = bAhead && S.X > 90 && S.X < Z.X - 90 ? 0 : To.Y > 0 ? 1 : -1;
				const int32* Got = R ? R->Stars.Find(D->Rooms[I].What->Id) : nullptr;
				const bool bNear = D->NearRoom == I;
				const FString Name = bNear ? D->Rooms[I].What->Title : KindName(D->Rooms[I].What->Kind);
				const FSlateFontInfo F = Font(EWeight::SemiBold, bNear ? 19 : 16);
				const FVector2D T(M->Measure(Name, F));
				const float W = T.X + 62, H = bNear ? 46 : 38;
				if (Edge)
				{
					S = FVector2D(Edge > 0 ? Z.X - W / 2 - 66 : W / 2 + 66, Z.Y * 0.47 + 58 * Stacked[Edge > 0]++);
					const float X = Edge > 0 ? Z.X - 48 : 48, A = 9 * Edge, Nudge = 4 * Edge * FMath::Sin(FPlatformTime::Seconds() * 3);
					TArray<FVector2f> Arrow = {FVector2f(X + Nudge - A * 0.5f, S.Y + H / 2 - 13), FVector2f(X + Nudge + A, S.Y + H / 2), FVector2f(X + Nudge - A * 0.5f, S.Y + H / 2 + 13)};
					FSlateDrawElement::MakeLines(Out, Layer + 3, G.ToPaintGeometry(), Arrow, ESlateDrawEffect::None, Got ? Green : Paper, true, 6);
				}
				else
				{
					S.Y -= H + 10 + 4 * FMath::Sin(FPlatformTime::Seconds() * 2 + I);
					if (S.X - W / 2 < 600 && S.Y < 405)
					{
						S.Y = 405;  // clear of the card in the corner
					}
				}
				auto Box = [&](const FVector2D& At, const FVector2D& Size, const FLinearColor& C, float Rad, int32 L) { FSlateDrawElement::MakeBox(Out, L, G.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(At))), Round(FLinearColor::White, Rad), ESlateDrawEffect::None, C); };
				Box(S + FVector2D(-W / 2 - 2, 3), FVector2D(W + 4, H + 2), FLinearColor(0, 0, 0, 0.25f), H / 2, Layer);
				Box(S + FVector2D(-W / 2, 0), FVector2D(W, H), Got ? Green : Paper, H / 2, Layer + 1);
				Box(S + FVector2D(-W / 2 + 7, H / 2 - 13), FVector2D(26, 26), Got ? Paper : KindColour(D->Rooms[I].What->Kind), 13, Layer + 2);
				const FString Ic = FString::Chr(Glyph(Got ? TEXT("check") : D->Rooms[I].What->Kind == TEXT("teaching") ? TEXT("cast") : D->Rooms[I].What->Kind == TEXT("wellbeing") ? TEXT("heart") : TEXT("bulb")));
				FSlateDrawElement::MakeText(Out, Layer + 3, G.ToPaintGeometry(FVector2f(24, 24), FSlateLayoutTransform(FVector2f(S + FVector2D(-W / 2 + 11, H / 2 - 9)))), Ic, Font(EWeight::Icon, 18), ESlateDrawEffect::None, Got ? Green : Paper);
				FSlateDrawElement::MakeText(Out, Layer + 3, G.ToPaintGeometry(FVector2f(T), FSlateLayoutTransform(FVector2f(S + FVector2D(-W / 2 + 42, H / 2 - T.Y / 2)))), Name, F, ESlateDrawEffect::None, Got ? Paper : Ink);
				if (!Edge)
				{
					TArray<FVector2f> Stem = {FVector2f(S + FVector2D(0, H + 2)), FVector2f(S + FVector2D(0, H + 14))};
					FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(), Stem, ESlateDrawEffect::None, Got ? Green : Paper, true, 3);
				}
			}
			return Layer + 4;
		}

	private:
		TWeakObjectPtr<ALLDirector> D;
	};
}

// ------------------------------------------------------------------ root

namespace
{
	TWeakPtr<SWidget> Screen;

	void Reach(const TSharedRef<SWidget>& W, const FSlateRect& Window, FString& Out, int32& Good)
	{
		if (!W->GetVisibility().IsVisible())
		{
			return;
		}
		const FGeometry& G = W->GetTickSpaceGeometry();
		if (W->GetType() == TEXT("SLLButton") || W->GetType() == TEXT("SLLChoice"))
		{
			const FVector2f Mid(G.GetAbsolutePositionAtCoordinates(FVector2f(0.5f, 0.5f)));
			if (!Window.ContainsPoint(Mid))
			{
				return;  // scrolled out of sight
			}
			const FWidgetPath P = FSlateApplication::Get().LocateWindowUnderMouse(Mid, FSlateApplication::Get().GetInteractiveTopLevelWindows());
			if (P.ContainsWidget(&W.Get()))
			{
				++Good;
			}
			else
			{
				Out += (Out.IsEmpty() ? TEXT("") : TEXT(", ")) + (W->GetType() == TEXT("SLLButton") ? StaticCastSharedRef<SLLButton>(W)->GetLabel() : FString(TEXT("a choice"))) + FString::Printf(TEXT(" at %.0f,%.0f (over it: %s)"), Mid.X, Mid.Y, P.IsValid() ? *P.GetLastWidget()->ToString() : TEXT("nothing"));
			}
			return;
		}
		const bool bCut = W->GetClipping() != EWidgetClipping::Inherit;
		FChildren* C = W->GetAllChildren();
		for (int32 I = 0; I < C->Num(); ++I)
		{
			Reach(C->GetChildAt(I), bCut ? Window.IntersectionWith(G.GetLayoutBoundingRect()) : Window, Out, Good);
		}
	}
}

FString LLUI::OutOfReach(int32& Good)
{
	FString Out;
	Good = 0;
	if (const TSharedPtr<SWidget> S = Screen.Pin())
	{
		Reach(S.ToSharedRef(), S->GetTickSpaceGeometry().GetLayoutBoundingRect(), Out, Good);
	}
	return Out;
}

void LLUI::Attach(ALLDirector* Director)
{
	UGameViewportClient* V = Director->GetWorld()->GetGameViewport();
	if (!V)
	{
		return;
	}
	TWeakObjectPtr<UGameViewportClient> WV = V;
	TWeakObjectPtr<ALLDirector> D = Director;
	// The engine already scales by its own curve; correct that to fit both width and height, then apply the player's text size.
	auto Scale = [WV, D]()
	{
		FVector2D Z(1920, 1080);
		if (WV.IsValid())
		{
			WV->GetViewportSize(Z);
		}
		const float Theirs = GetDefault<UUserInterfaceSettings>()->GetDPIScaleBasedOnSize(FIntPoint(Z.X, Z.Y));
		const ULLProfile* P = D.IsValid() ? ULLProfile::Get(D.Get()) : nullptr;
		return FMath::Max(0.3f, float(FMath::Min(Z.X / 1920.0, Z.Y / 1080.0)) * (P ? P->Data->TextSize : 1.f)) / FMath::Max(Theirs, 0.1f);
	};
	const TSharedRef<SWidget> Root = SNew(SLLRoot).Director(Director);
	Screen = Root;
	V->AddViewportWidgetContent(SNew(SDPIScaler).DPIScale_Lambda(Scale)[Root], 10);
}

void SLLRoot::Construct(const FArguments& A)
{
	D = A._Director;
	SetCanTick(true);
	SetVisibility(EVisibility::SelfHitTestInvisible);
	ChildSlot
	[
		SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot()[SAssignNew(Host, SBox).Visibility(EVisibility::SelfHitTestInvisible)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(130, 34, 0, 0)[SAssignNew(ToastHost, SVerticalBox).Visibility(EVisibility::HitTestInvisible)]
		+ SOverlay::Slot()[SAssignNew(PanelHost, SBox).Visibility(EVisibility::SelfHitTestInvisible)]
		+ SOverlay::Slot()
		[
			SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity_Lambda([this]() { return FSlateColor(Deep.CopyWithNewOpacity(D.IsValid() ? FMath::SmoothStep(0.f, 1.f, D->FadeNow) : 1.f)); })
			.Visibility_Lambda([this]() { return D.IsValid() && D->FadeNow > 0.001f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Curtain()]
	];
}

TSharedRef<SWidget> SLLRoot::Curtain()
{
	TWeakObjectPtr<ALLDirector> W = D;
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Text(TEXT("Lifelong Loop"), 76, Paper, EWeight::Title), 0, HAlign_Center);
	Add(B, Live([W]() { return FString::Printf(TEXT("Laying out the streets of Singapore: %d%%"), FMath::FloorToInt32(100 * (W.IsValid() ? W->Arriving : 0.f))); }, 21, Paper.CopyWithNewOpacity(0.85f)), 14, HAlign_Center);
	Add(B, SNew(SBox).HeightOverride(8).WidthOverride(420)[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(FLinearColor(1, 1, 1, 0.16f), 4))]
		+ SOverlay::Slot().HAlign(HAlign_Left)[SNew(SBox).WidthOverride_Lambda([W]() { return FOptionalSize(8 + 412 * (W.IsValid() ? FMath::Clamp(W->Arriving, 0.f, 1.f) : 0.f)); })[SNew(SImage).Image(Round(Yellow, 4))]]], 20, HAlign_Center);
	// Only for a real wait; most scene changes are over before anyone could read this.
	return SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && W->bWaiting && W->FadeNow > 0.98f && W->WaitClock > 0.7f ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })[B];
}

FString SLLRoot::Key() const
{
	return FString::Printf(TEXT("%d|%s|%d|%d|%d|%d|%d|%d"), int32(D->Mode), *D->StageId, D->Room, D->Mode == ELLMode::Design ? D->Slot : 0, D->Mode == ELLMode::Notice && D->NoticePick != INDEX_NONE, D->Mode == ELLMode::Recall && D->RecallPick != INDEX_NONE, int32(D->Travel), D->Mode == ELLMode::Walk ? D->RoomsDone() : 0);
}

void SLLRoot::Tick(const FGeometry& G, const double T, const float Delta)
{
	SCompoundWidget::Tick(G, T, Delta);
	if (!D.IsValid())
	{
		return;
	}
	const FString K = Key();
	if (K != LastKey || bDirty)
	{
		LastKey = K;
		Rebuild();
	}
	else if (D->Mode == ELLMode::Explore && Results && !Results->IsHovered() && FVector2D::Distance(FilledAt, D->PlayerPos()) > 700)
	{
		FillResults();  // the nearest places have changed
	}
	const FString P = FString::Printf(TEXT("%d|%s|%s"), int32(D->Panel), *GuideStage, *GuideFor);
	if (P != LastPanel || bDirty)
	{
		LastPanel = P;
		PanelHost->SetContent(D->Panel == ELLPanel::None ? SNullWidget::NullWidget : Panel());
		PanelHost->SlatePrepass(GetPrepassLayoutScaleMultiplier());
		if (D->Panel == ELLPanel::None)
		{
			FSlateApplication::Get().SetAllUserFocusToGameViewport();
		}
	}
	bDirty = false;
	FString Said;
	for (const auto& X : D->Toasts)
	{
		Said += X.Text;
	}
	if (Said != LastToasts)
	{
		LastToasts = Said;
		ToastHost->ClearChildren();
		for (const auto& X : D->Toasts)
		{
			TSharedRef<SHorizontalBox> R = SNew(SHorizontalBox);
			AddRow(R, SNew(SBox).WidthOverride(38).HeightOverride(38)[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(X.bKaki ? Yellow : Green, 19))] + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[Icon(Glyph(X.bKaki ? TEXT("smile") : TEXT("bus")), 24, X.bKaki ? Ink : Paper)]]);
			AddRow(R, Text(X.Text, 20, Ink, EWeight::Medium, 760), 14);
			ToastHost->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 14)[Appear(Card(R, FMargin(16, 12, 24, 12), Paper, 30), 0, FVector2D(0, -22))];
		}
	}
}

TSharedRef<SWidget> SLLRoot::Enter(TSharedRef<SWidget> In, const FVector2D& From)
{
	return bFresh ? Appear(In, 0, From) : In;
}

void SLLRoot::Rebuild()
{
	bFresh = int32(D->Mode) != BuiltMode || D->Room != BuiltRoom;
	BuiltMode = int32(D->Mode);
	BuiltRoom = D->Room;
	TSharedRef<SWidget> W = SNullWidget::NullWidget;
	switch (D->Mode)
	{
	case ELLMode::Title: W = Title(); break;
	case ELLMode::Ride: W = Ride(); break;
	case ELLMode::Finale:
	case ELLMode::Talk: W = Talk(); break;
	case ELLMode::Walk: W = Walk(); break;
	case ELLMode::Notice: W = Notice(); break;
	case ELLMode::Design: W = Design(); break;
	case ELLMode::Dials: W = DialsBoard(); break;
	case ELLMode::Loop: W = LoopBoard(); break;
	case ELLMode::Check: W = CheckBoard(); break;
	case ELLMode::Result: W = ResultBoard(); break;
	case ELLMode::Recall: W = Recall(); break;
	case ELLMode::Stamp: W = Stamp(); break;
	case ELLMode::Explore: W = Explore(); break;
	}
	Host->SetContent(W);
	// This runs while the screen is being drawn, after everything else was measured. Measure the new board too, or its first frame is a jumble.
	Host->SlatePrepass(GetPrepassLayoutScaleMultiplier());
}

TSharedRef<SWidget> SLLRoot::Corner(bool bSkip)
{
	TWeakObjectPtr<ALLDirector> W = D;
	TSharedRef<SHorizontalBox> R = SNew(SHorizontalBox);
	if (bSkip)
	{
		AddRow(R, SNew(SBorder).BorderImage(Round(Glass(), 16)).Padding(0)[Button(D->Mode == ELLMode::Ride ? TEXT("Skip the drive") : TEXT("Skip"), TEXT("skip"), [W]() { W->Mode == ELLMode::Ride ? W->SkipRide() : W->SkipTalk(); }, 2, TEXT("K"), 17)]);
	}
	AddRow(R, SNew(SBorder).BorderImage(Round(Glass(), 16)).Padding(0)[Button(FString(), TEXT("book"), [W]() { W->Open(ELLPanel::Guide); }, 2, FString(), 20, false, false, TEXT("Onboarding guide"))], 10);
	AddRow(R, SNew(SBorder).BorderImage(Round(Glass(), 16)).Padding(0)[Button(FString(), TEXT("map"), [W]() { W->Open(ELLPanel::Map); }, 2, FString(), 20, false, false, TEXT("Map (M)"))], 10);
	AddRow(R, SNew(SBorder).BorderImage(Round(Glass(), 16)).Padding(0)[Button(FString(), TEXT("menu"), [W]() { W->Open(ELLPanel::Pause); }, 2, FString(), 20, false, false, TEXT("Menu (Esc)"))], 10);
	return R;
}

// ------------------------------------------------------------------ title

TSharedRef<SWidget> SLLRoot::Title()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const ULLProfile* P = ULLProfile::Get(D.Get());
	const ULLStory* S = ULLStory::Get(D.Get());
	FString Next;
	bool bStarted = false;
	for (const FLLStageInfo& I : S->Stages)
	{
		const FLLStageRecord* R = P->Data->Stages.Find(I.Id);
		bStarted |= R && R->bVisited;
		if (Next.IsEmpty() && !(R && R->bFinished))
		{
			Next = I.Name;
		}
	}
	TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
	Add(L, Text(TEXT("Lifelong Loop"), 116, Paper, EWeight::Title));
	Add(L, Text(TEXT("Drive Singapore's learning bus from preschool to coming back as an adult. Stop where learning could go better, and design an AI helper that keeps people in charge."), 25, Paper.CopyWithNewOpacity(0.92f), EWeight::Regular, 700), 10);
	TSharedRef<SVerticalBox> B = SNew(SVerticalBox);
	Add(B, Button(bStarted && !Next.IsEmpty() ? FString::Printf(TEXT("Continue to %s"), *Next) : bStarted ? TEXT("Ride again from stop 1") : TEXT("Start the journey"), TEXT("bus"), [W]() { W->ContinueJourney(); }, 3, TEXT("Enter"), 25, true));
	Add(B, Button(TEXT("Explore the island"), TEXT("explore"), [W]() { W->StartExplore(); }, 2, FString(), 21, true), 14);
	Add(B, Button(TEXT("Onboarding guide for families"), TEXT("book"), [W]() { W->Open(ELLPanel::Guide); }, 2, FString(), 21, true), 10);
	TSharedRef<SHorizontalBox> Low = SNew(SHorizontalBox);
	AddRow(Low, Button(TEXT("Settings"), TEXT("settings"), [W]() { W->Open(ELLPanel::Settings); }, 2, FString(), 18));
	AddRow(Low, Button(TEXT("Credits"), TEXT("info"), [W]() { W->Open(ELLPanel::Credits); }, 2, FString(), 18), 10);
	AddRow(Low, Button(TEXT("Quit"), TEXT("quit"), [W]() { W->Quit(); }, 2, FString(), 18), 10);
	Add(B, Low, 10, HAlign_Left);
	Add(L, SNew(SBox).WidthOverride(500)[B], 34, HAlign_Left);
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Left)[SNew(SBox).WidthOverride(1250)[SNew(SShade).From(Deep.CopyWithNewOpacity(0.90f)).To(Deep.CopyWithNewOpacity(0))]]
		+ SOverlay::Slot().VAlign(VAlign_Bottom)[SNew(SBox).HeightOverride(420)[SNew(SShade).From(Deep.CopyWithNewOpacity(0)).To(Deep.CopyWithNewOpacity(0.92f)).Across(false)]]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(96, 92, 0, 0)[Appear(L, 0.1f, FVector2D(-26, 0))]
		+ SOverlay::Slot().VAlign(VAlign_Bottom).Padding(84, 0, 84, 66)[Appear(SNew(SLLRoute).Director(D), 0.35f, FVector2D(0, 26))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 20)[Text(TEXT("Map © OpenStreetMap contributors. Building heights, schools and preschools: data.gov.sg. The people and their stories are made up."), 14, Paper.CopyWithNewOpacity(0.72f))];
}

// ------------------------------------------------------------------ on the bus

TSharedRef<SWidget> SLLRoot::Ride()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLStageInfo* S = D->Stage();
	const ULLStory* Story = ULLStory::Get(D.Get());
	if (!S)
	{
		return SNullWidget::NullWidget;
	}
	const float Total = FMath::Max(1.f, D->Bus->ToStop());
	TSharedRef<SVerticalBox> Where = SNew(SVerticalBox);
	TSharedRef<SHorizontalBox> Head = SNew(SHorizontalBox);
	AddRow(Head, Pill(TEXT("LL"), Green, Paper, 17));
	AddRow(Head, Text(FString::Printf(TEXT("Stop %d of %d"), Story->StageIndex(S->Id) + 1, Story->Stages.Num()), 17, Paper.CopyWithNewOpacity(0.8f), EWeight::Medium), 12);
	Add(Where, Head);
	Add(Where, Text(S->Name, 33, Paper, EWeight::Title), 6);
	Add(Where, Text(S->Place, 17, Paper.CopyWithNewOpacity(0.85f), EWeight::Regular, 400), 4);
	Add(Where, SNew(SBox).HeightOverride(8).WidthOverride(400)[SNew(SOverlay) + SOverlay::Slot()[SNew(SImage).Image(Round(FLinearColor(1, 1, 1, 0.18f), 4))]
		+ SOverlay::Slot().HAlign(HAlign_Left)[SNew(SBox).WidthOverride_Lambda([W, Total]() { return FOptionalSize(W.IsValid() ? 8 + 392 * FMath::Clamp(1 - W->Bus->ToStop() / Total, 0.f, 1.f) : 8.f); })[SNew(SImage).Image(Round(Yellow, 4))]]], 14);
	Add(Where, Live([W]() { const float M = W->Bus->ToStop(); return M > 950 ? FString::Printf(TEXT("%.1f km to go"), M / 1000) : FString::Printf(TEXT("%d m to go"), FMath::Max(0, FMath::RoundToInt(M / 10) * 10)); }, 17, Paper, EWeight::Medium), 8);

	TSharedRef<SVerticalBox> Speed = SNew(SVerticalBox);
	Add(Speed, SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth()[Live([W]() { return FString::Printf(TEXT("%d"), FMath::RoundToInt(FMath::Abs(W->Bus->SpeedKmh()))); }, 66, Paper, EWeight::SemiBold)] + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(10, 0, 0, 15)[Text(TEXT("km/h"), 18, Paper.CopyWithNewOpacity(0.75f))]);
	Add(Speed, Live([W]() { return W->Bus->DoorsOpen() ? FString(TEXT("Doors open")) : W->Bus->DoorsShut() ? FString(TEXT("Doors shut")) : FString(TEXT("Doors moving")); }, 16, Paper.CopyWithNewOpacity(0.85f), EWeight::Medium), 0);
	Add(Speed, Live([W]() { const int32 N = W->Bus->Bumps + W->Bus->RedLights; return N == 0 ? FString(TEXT("A smooth ride so far")) : N == 1 ? FString(TEXT("One bump or red light")) : FString::Printf(TEXT("%d bumps or red lights"), N); }, 16, Paper.CopyWithNewOpacity(0.85f)), 2);

	auto Row = [](const TCHAR* K, const TCHAR* T)
	{
		TSharedRef<SHorizontalBox> R = SNew(SHorizontalBox);
		AddRow(R, SNew(SBox).MinDesiredWidth(40)[SNew(SBorder).BorderImage(Round(FLinearColor(1, 1, 1, 0.16f), 7)).HAlign(HAlign_Center).Padding(FMargin(9, 3))[Text(K, 15, Paper, EWeight::SemiBold)]]);
		AddRow(R, Text(T, 16, Paper.CopyWithNewOpacity(0.9f)), 9);
		return R;
	};
	TSharedRef<SHorizontalBox> Keys = SNew(SHorizontalBox);
	AddRow(Keys, Row(TEXT("W"), TEXT("Go")));
	AddRow(Keys, Row(TEXT("S"), TEXT("Brake")), 20);
	AddRow(Keys, Row(TEXT("A D"), TEXT("Steer")), 20);
	AddRow(Keys, Row(TEXT("F"), TEXT("Doors")), 20);
	AddRow(Keys, Row(TEXT("C"), TEXT("View")), 20);
	AddRow(Keys, Row(TEXT("H"), TEXT("Horn")), 20);

	TSharedRef<SVerticalBox> Low = SNew(SVerticalBox);
	Low->AddSlot().AutoHeight().HAlign(HAlign_Center)
	[
		SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && W->bAtStop && !W->Bus->DoorsOpen() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		[SNew(SBorder).BorderImage(Round(Yellow, 24)).Padding(FMargin(28, 14))[Text(TEXT("Press F to open the doors"), 25, Ink, EWeight::SemiBold)]]
	];
	Low->AddSlot().AutoHeight().HAlign(HAlign_Center)
	[
		SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && !W->bAtStop && W->Bus->ToStop() < 90 && W->Bus->ToStop() > 1 ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		[SNew(SBorder).BorderImage(Round(Glass(), 20)).Padding(FMargin(24, 11))[Live([W]() { return FString::Printf(TEXT("Stop in the yellow box, %d m ahead"), FMath::Max(1, FMath::RoundToInt(W->Bus->ToStop()))); }, 20, Yellow, EWeight::Medium)]]
	];
	Low->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14, 0, 0)
	[
		SNew(SBox).MaxDesiredWidth(900).Visibility_Lambda([W]() { return W.IsValid() && !W->RideLine.IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		[
			SNew(SBorder).BorderImage(Round(Glass(0.9f), 22)).Padding(FMargin(26, 15))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Live([W]() { return ULLStory::NameOf(W->RideLineBy); }, 16, Yellow, EWeight::SemiBold)]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)[Live([W]() { return W->RideLine; }, 22, Paper, EWeight::Regular, 840)]
			]
		]
	];

	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(40)[Appear(SNew(SBorder).BorderImage(Round(Glass(), 22)).Padding(FMargin(26, 20, 26, 22))[Where], 0.3f, FVector2D(-24, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(true)]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(40)[Appear(SNew(SBorder).BorderImage(Round(Glass(), 22)).Padding(FMargin(26, 12, 30, 18))[Speed], 0.4f, FVector2D(-24, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(40)[Appear(SNew(SLLMap).Director(D).Mini(true).Size(FVector2D(280, 280)), 0.5f, FVector2D(24, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 112)[Low]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 42)[Appear(SNew(SBorder).BorderImage(Round(Glass(0.72f), 18)).Padding(FMargin(20, 9)).Visibility(EVisibility::HitTestInvisible)[Keys], 0.6f)];
}

// ------------------------------------------------------------------ talking

TSharedRef<SWidget> SLLRoot::Talk()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FSlateFontInfo F = Font(EWeight::Regular, 28);
	TSharedRef<FString> For = MakeShared<FString>(), Laid = MakeShared<FString>();
	auto Words = [W, F, For, Laid]()
	{
		const FLLLine* L = W.IsValid() ? W->Line() : nullptr;
		if (!L)
		{
			return FString();
		}
		if (*For != L->Say)
		{
			*For = L->Say;
			*Laid = Wrapped(L->Say, F, 1080);
		}
		return Laid->Left(W->Shown());
	};
	auto Next = [W](const FGeometry&, const FPointerEvent& E)
	{
		if (W.IsValid() && E.GetEffectingButton() == EKeys::LeftMouseButton)
		{
			W->NextLine();
			return FReply::Handled();
		}
		return FReply::Unhandled();
	};
	return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot().VAlign(VAlign_Bottom)[SNew(SBox).HeightOverride(430)[SNew(SShade).From(Deep.CopyWithNewOpacity(0)).To(Deep.CopyWithNewOpacity(0.72f)).Across(false)]]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(true)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 62)
		[
			Appear(SNew(SOverlay)
			+ SOverlay::Slot().Padding(0, 20, 0, 0)
			[
				Card(SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0).OnMouseButtonDown_Lambda(Next).Cursor(EMouseCursor::Hand)
				[
					SNew(SBox).WidthOverride(1180).MinDesiredHeight(124)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1).Padding(0, 10, 0, 0)[SNew(STextBlock).Text_Lambda([Words]() { return FText::FromString(Words()); }).Font(F).ColorAndOpacity(Ink).LineHeightPercentage(1.12f)]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
						[
							SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && W->LineDone() ? EVisibility::HitTestInvisible : EVisibility::Hidden; })
							[SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Text(TEXT("Space"), 15, Soft, EWeight::Medium)] + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0, 0, 0)[Icon(Glyph(TEXT("next")), 24, Green)]]
						]
					]
				], FMargin(38, 26, 30, 22), Paper, 26)
			]
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(30, 0, 0, 0)
			[
				SNew(SBorder).Padding(FMargin(20, 7)).BorderImage_Lambda([W]() { const FLLLine* L = W.IsValid() ? W->Line() : nullptr; return Round(L && L->By == TEXT("kaki") ? Yellow : L && L->By == TEXT("captain") ? Green : Deep, 19); })
				[SNew(STextBlock).Font(Font(EWeight::SemiBold, 20)).Text_Lambda([W]() { const FLLLine* L = W.IsValid() ? W->Line() : nullptr; return FText::FromString(L ? ULLStory::NameOf(L->By) : FString()); }).ColorAndOpacity_Lambda([W]() { const FLLLine* L = W.IsValid() ? W->Line() : nullptr; return FSlateColor(L && L->By == TEXT("kaki") ? Ink : Paper); })]
			], 0, FVector2D(0, 40))
		];
}

// ------------------------------------------------------------------ on the plaza

TSharedRef<SWidget> SLLRoot::Walk()
{
	TWeakObjectPtr<ALLDirector> W = D;
	const FLLStageInfo* S = D->Stage();
	const ULLStory* Story = ULLStory::Get(D.Get());
	const ULLProfile* P = ULLProfile::Get(D.Get());
	if (!S)
	{
		return SNullWidget::NullWidget;
	}
	TSharedRef<SVerticalBox> Head = SNew(SVerticalBox);
	Add(Head, Text(FString::Printf(TEXT("Stop %d  ·  %s  ·  %s"), Story->StageIndex(S->Id) + 1, *S->Name, *S->Age), 17, Yellow, EWeight::SemiBold));
	Add(Head, Text(S->Title, 34, Paper, EWeight::Title, 460), 4);
	Add(Head, Text(S->Place, 16, Paper.CopyWithNewOpacity(0.8f), EWeight::Regular, 460), 4);
	const FLLStageRecord* R = P->Data->Stages.Find(S->Id);
	for (int32 I = 0; I < D->Rooms.Num(); ++I)
	{
		const FLLOpportunity* O = D->Rooms[I].What;
		const int32* Got = R ? R->Stars.Find(O->Id) : nullptr;
		TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
		AddRow(Row, Icon(Glyph(Got ? TEXT("ticked") : TEXT("box")), 23, Got ? Yellow : Paper.CopyWithNewOpacity(0.6f)), 0, VAlign_Top);
		TSharedRef<SVerticalBox> Name = SNew(SVerticalBox);
		Add(Name, Text(O->Title, 19, Paper, EWeight::Medium, 330));
		AddRow(Row, Name, 11, VAlign_Top);
		Row->AddSlot().FillWidth(1).HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(12, 2, 0, 0)[Got ? Stars(*Got, 20, Yellow, Paper.CopyWithNewOpacity(0.3f)) : Pill(KindName(O->Kind), KindColour(O->Kind), Paper, 13)];
		Add(Head, Row, I ? 11 : 18);
	}
	const int32 Done = D->RoomsDone();
	TSharedRef<SVerticalBox> Low = SNew(SVerticalBox);
	Low->AddSlot().AutoHeight().HAlign(HAlign_Center)
	[
		SNew(SBox).Visibility_Lambda([W]() { return W.IsValid() && W->Rooms.IsValidIndex(W->NearRoom) ? EVisibility::Visible : EVisibility::Collapsed; })
		[Button(TEXT("Step closer and listen"), TEXT("chat"), [W]() { W->OpenRoom(W->NearRoom); }, 3, TEXT("E"), 25)]
	];
	TSharedRef<SOverlay> O = SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot()[SNew(SMarkers).Director(D)]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(40)[Appear(SNew(SBorder).BorderImage(Round(Glass(), 22)).Padding(FMargin(26, 20, 26, 24))[SNew(SBox).WidthOverride(490)[Head]], 0.15f, FVector2D(-24, 0))]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(40)[Corner(false)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 120)[Low]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(40)[Appear(SNew(SBorder).BorderImage(Round(Glass(0.72f), 18)).Padding(FMargin(20, 11)).Visibility(EVisibility::HitTestInvisible)[Text(TEXT("Walk with W A S D. Shift to run. Hold the mouse button to look round."), 17, Paper)], 0.5f)];
	if (Done > 0)
	{
		const bool bAll = Done == D->Rooms.Num();
		O->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(40)[Appear(bAll ? Button(TEXT("Back to the bus"), TEXT("bus"), [W]() { W->LeaveStage(); }, 3, TEXT("B"), 24) : SNew(SBorder).BorderImage(Round(Glass(), 16)).Padding(0)[Button(TEXT("Leave early"), TEXT("bus"), [W]() { W->LeaveStage(); }, 2, TEXT("B"), 19)], 0.3f, FVector2D(24, 0))];
	}
	return O;
}
