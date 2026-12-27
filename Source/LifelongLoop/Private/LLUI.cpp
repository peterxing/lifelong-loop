#include "LLUI.h"

#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "LLAudio.h"
#include "LLBus.h"
#include "LLDirector.h"
#include "LLProfile.h"
#include "LLStory.h"
#include "LLWorld.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace LLUI;

// ------------------------------------------------------------------ colours, fonts, shapes

FLinearColor LLUI::Hex(const TCHAR* H, float A)
{
	FLinearColor C = FLinearColor::FromSRGBColor(FColor::FromHex(H));
	C.A = A;
	return C;
}

const FLinearColor LLUI::Ink = Hex(TEXT("12312B")), LLUI::Paper = Hex(TEXT("FBF4E4")), LLUI::Cream = Hex(TEXT("F1E5C8")), LLUI::Green = Hex(TEXT("0F7C66")), LLUI::Deep = Hex(TEXT("0B2F29")), LLUI::Yellow = Hex(TEXT("FFC53D")),
	LLUI::Coral = Hex(TEXT("E4694A")), LLUI::Sea = Hex(TEXT("2C8FA8")), LLUI::Lilac = Hex(TEXT("8672BE")), LLUI::Soft = Hex(TEXT("566A62")), LLUI::Line = Hex(TEXT("D9CDB0"));

FSlateFontInfo LLUI::Font(EWeight W, float Px)
{
	static const TCHAR* Files[] = {TEXT("Lexend-Regular.ttf"), TEXT("Lexend-Medium.ttf"), TEXT("Lexend-SemiBold.ttf"), TEXT("Lexend-Bold.ttf"), TEXT("YoungSerif-Regular.ttf"), TEXT("MaterialIconsRound-Regular.otf")};
	static TSharedPtr<const FCompositeFont> Made[UE_ARRAY_COUNT(Files)];
	TSharedPtr<const FCompositeFont>& F = Made[int32(W)];
	if (!F)
	{
		F = MakeShared<FStandaloneCompositeFont>(NAME_None, FPaths::ProjectContentDir() / TEXT("Fonts") / Files[int32(W)], EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}
	return FSlateFontInfo(F, Px * 0.75f);
}

const FSlateBrush* LLUI::Round(const FLinearColor& Fill, float Radius, const FLinearColor& Edge, float Width)
{
	static TMap<FString, TSharedPtr<FSlateRoundedBoxBrush>> Made;
	const FString K = FString::Printf(TEXT("%s|%.1f|%s|%.1f"), *Fill.ToString(), Radius, *Edge.ToString(), Width);
	TSharedPtr<FSlateRoundedBoxBrush>& B = Made.FindOrAdd(K);
	if (!B)
	{
		B = MakeShared<FSlateRoundedBoxBrush>(Fill, Radius, Edge, Width);
	}
	return B.Get();
}

const FScrollBarStyle* LLUI::BarLook()
{
	static const FScrollBarStyle S = []()
	{
		const FSlateNoResource None;
		FScrollBarStyle B;
		B.SetVerticalBackgroundImage(None).SetVerticalTopSlotImage(None).SetVerticalBottomSlotImage(None).SetHorizontalBackgroundImage(None).SetHorizontalTopSlotImage(None).SetHorizontalBottomSlotImage(None);
		B.SetNormalThumbImage(FSlateRoundedBoxBrush(Hex(TEXT("CDBF9C")), 3.f)).SetHoveredThumbImage(FSlateRoundedBoxBrush(Green, 3.f)).SetDraggedThumbImage(FSlateRoundedBoxBrush(Green, 3.f));
		return B;
	}();
	return &S;
}

const FScrollBoxStyle* LLUI::ScrollLook()
{
	static const FScrollBoxStyle S = []()
	{
		const FSlateNoResource None;
		FScrollBoxStyle B;
		B.SetTopShadowBrush(None).SetBottomShadowBrush(None).SetLeftShadowBrush(None).SetRightShadowBrush(None);
		return B;
	}();
	return &S;
}

TCHAR LLUI::Glyph(const TCHAR* N)
{
	static const TMap<FString, int32> G = {{TEXT("bus"), 0xe530}, {TEXT("school"), 0xe80c}, {TEXT("search"), 0xe8b6}, {TEXT("map"), 0xe55b}, {TEXT("book"), 0xea19}, {TEXT("settings"), 0xe8b8}, {TEXT("sound"), 0xe050}, {TEXT("close"), 0xe5cd}, {TEXT("next"), 0xe5c8},
		{TEXT("back"), 0xe5c4}, {TEXT("check"), 0xe5ca}, {TEXT("star"), 0xe838}, {TEXT("star_off"), 0xe83a}, {TEXT("heart"), 0xe87d}, {TEXT("mind"), 0xea4a}, {TEXT("eye"), 0xe8f4}, {TEXT("touch"), 0xe913}, {TEXT("person"), 0xe7fd}, {TEXT("groups"), 0xf233}, {TEXT("time"), 0xe8b5},
		{TEXT("sun"), 0xe430}, {TEXT("night"), 0xea46}, {TEXT("rain"), 0xe798}, {TEXT("fly"), 0xe539}, {TEXT("walk"), 0xe536}, {TEXT("play"), 0xe037}, {TEXT("retry"), 0xe5d5}, {TEXT("tune"), 0xe429}, {TEXT("bulb"), 0xe0f0}, {TEXT("warn"), 0xe002}, {TEXT("open"), 0xe89e},
		{TEXT("child"), 0xeb41}, {TEXT("science"), 0xea4b}, {TEXT("work"), 0xe8f9}, {TEXT("tools"), 0xea3d}, {TEXT("trophy"), 0xea23}, {TEXT("library"), 0xe54b}, {TEXT("home"), 0xe88a}, {TEXT("replay"), 0xe042}, {TEXT("chat"), 0xe0b7}, {TEXT("info"), 0xe88e}, {TEXT("explore"), 0xe87a},
		{TEXT("up"), 0xe8e5}, {TEXT("down"), 0xe8e3}, {TEXT("shield"), 0xe9e0}, {TEXT("hands"), 0xebcb}, {TEXT("loop"), 0xe863}, {TEXT("sense"), 0xe51e}, {TEXT("skip"), 0xe044}, {TEXT("place"), 0xe55f}, {TEXT("train"), 0xe570}, {TEXT("park"), 0xea63}, {TEXT("museum"), 0xea36},
		{TEXT("smile"), 0xe813}, {TEXT("list"), 0xe6b1}, {TEXT("box"), 0xe836}, {TEXT("ticked"), 0xe86c}, {TEXT("globe"), 0xe80b}, {TEXT("stories"), 0xe666}, {TEXT("history"), 0xea3e}, {TEXT("cast"), 0xefec}, {TEXT("family"), 0xf1a2}, {TEXT("door"), 0xeffc}, {TEXT("quit"), 0xe9ba}, {TEXT("horn"), 0xe050}, {TEXT("camera"), 0xe412}, {TEXT("menu"), 0xe5d2}};
	const int32* C = G.Find(N);
	return C ? TCHAR(*C) : TCHAR(0xe88e);
}

namespace
{
	/** Fades and slides its content in once. */
	class SLLAppear : public SCompoundWidget
	{
	public:
		SLATE_BEGIN_ARGS(SLLAppear) : _Delay(0), _From(FVector2D::ZeroVector) {}
		SLATE_ARGUMENT(float, Delay)
		SLATE_ARGUMENT(FVector2D, From)
		SLATE_DEFAULT_SLOT(FArguments, Content)
		SLATE_END_ARGS()

		void Construct(const FArguments& A)
		{
			Wait = A._Delay;
			From = A._From;
			ChildSlot[A._Content.Widget];
			SetRenderOpacity(0);
			SetCanTick(true);
		}
		virtual void Tick(const FGeometry& G, const double T, const float D) override
		{
			SCompoundWidget::Tick(G, T, D);
			if ((Wait -= D) > 0 || Age >= 1)
			{
				return;
			}
			Age = FMath::Min(1.f, Age + D * 4.2f);
			const float E = 1 - FMath::Pow(1 - Age, 3.f);
			SetRenderOpacity(E);
			SetRenderTransform(FSlateRenderTransform(FVector2f(From * (1 - E))));
		}

	private:
		FVector2D From;
		float Wait = 0, Age = 0;
	};

	void Tint(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G, const FVector2D& At, const FVector2D& Size, const FLinearColor& C, float Radius)
	{
		FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(At))), Round(FLinearColor::White, Radius), ESlateDrawEffect::None, C);
	}
	void Dot(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G, const FVector2D& Mid, float R, const FLinearColor& C) { Tint(Out, Layer, G, Mid - FVector2D(R), FVector2D(R * 2), C, R); }
	void Lines(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G, const TArray<FVector2f>& P, const FLinearColor& C, float W)
	{
		if (P.Num() > 1)
		{
			FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(), P, ESlateDrawEffect::None, C, true, W);
		}
	}
	void Words(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G, const FVector2D& At, const FString& S, EWeight W, float Px, const FLinearColor& C, float Align = 0)
	{
		const FSlateFontInfo F = Font(W, Px);
		const FVector2D Z = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, F);
		FSlateDrawElement::MakeText(Out, Layer, G.ToPaintGeometry(FVector2f(Z), FSlateLayoutTransform(FVector2f(At - FVector2D(Z.X * Align, 0)))), S, F, ESlateDrawEffect::None, C);
	}
	void Click(const TWeakObjectPtr<ALLDirector>& D, const TCHAR* Sound = TEXT("ui_click"), float V = 0.7f)
	{
		if (D.IsValid())
		{
			if (ULLAudio* A = ULLAudio::Get(D.Get()))
			{
				A->Play(Sound, V);
			}
		}
	}
	TWeakObjectPtr<ALLDirector> Now;
}

TSharedRef<SWidget> LLUI::Text(const FString& S, float Px, const FLinearColor& C, EWeight W, float Wrap, bool bCentre)
{
	return SNew(STextBlock).Text(FText::FromString(S)).Font(Font(W, Px)).ColorAndOpacity(C).AutoWrapText(Wrap < 0).WrapTextAt(Wrap > 0 ? Wrap : 0).LineHeightPercentage(W == EWeight::Title ? 0.95f : 1.12f).Justification(bCentre ? ETextJustify::Center : ETextJustify::Left);
}

TSharedRef<SWidget> LLUI::Live(TFunction<FString()> S, float Px, const FLinearColor& C, EWeight W, float Wrap)
{
	return SNew(STextBlock).Text_Lambda([S]() { return FText::FromString(S()); }).Font(Font(W, Px)).ColorAndOpacity(C).WrapTextAt(Wrap > 0 ? Wrap : 0).LineHeightPercentage(1.12f);
}

TSharedRef<SWidget> LLUI::Icon(TCHAR Code, float Px, const FLinearColor& C)
{
	return SNew(STextBlock).Text(FText::FromString(FString::Chr(Code))).Font(Font(EWeight::Icon, Px)).ColorAndOpacity(C);
}

TSharedRef<SWidget> LLUI::Card(TSharedRef<SWidget> In, const FMargin& Pad, const FLinearColor& Fill, float Radius)
{
	// Two soft layers underneath make a shadow without a texture.
	return SNew(SOverlay)
		+ SOverlay::Slot().Padding(FMargin(-7, -1, -7, -15))[SNew(SImage).Image(Round(FLinearColor(0.02f, 0.06f, 0.05f, 0.10f), Radius + 8)).Visibility(EVisibility::HitTestInvisible)]
		+ SOverlay::Slot().Padding(FMargin(-2, 0, -2, -6))[SNew(SImage).Image(Round(FLinearColor(0.02f, 0.06f, 0.05f, 0.16f), Radius + 3)).Visibility(EVisibility::HitTestInvisible)]
		+ SOverlay::Slot()[SNew(SBorder).BorderImage(Round(Fill, Radius)).Padding(Pad)[In]];
}

TSharedRef<SWidget> LLUI::Appear(TSharedRef<SWidget> In, float Delay, const FVector2D& From)
{
	return SNew(SLLAppear).Delay(Delay).From(From)[In];
}

// ------------------------------------------------------------------ button

void SLLButton::Construct(const FArguments& A)
{
	Do = A._Do;
	Label = A._Label.IsEmpty() ? A._Tip : A._Label;
	Kind = A._Kind;
	Chosen = A._Chosen;
	SetCanTick(true);
	auto Colour = [this]() { const bool bOn = Chosen.Get(false); return FSlateColor(Kind == 0 ? Paper : Kind == 3 ? Ink : Kind == 2 ? (bOn ? Ink : Paper) : bOn ? Paper : Ink); };
	TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
	if (A._Icon)
	{
		Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, A._Label.IsEmpty() ? 0 : 10, 0)[SNew(STextBlock).Text(FText::FromString(FString::Chr(A._Icon))).Font(Font(EWeight::Icon, A._Px * 1.25f)).ColorAndOpacity_Lambda(Colour)];
	}
	if (!A._Label.IsEmpty())
	{
		Row->AddSlot().FillWidth(A._Wide ? 1.f : 0.f).AutoWidth().VAlign(VAlign_Center)[SNew(STextBlock).Text(FText::FromString(A._Label)).Font(Font(EWeight::Medium, A._Px)).ColorAndOpacity_Lambda(Colour)];
	}
	if (!A._Key.IsEmpty())
	{
		Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(14, 0, 0, 0)
		[SNew(SBorder).BorderImage(Round(FLinearColor(Kind == 0 || Kind == 2 ? 1 : 0, Kind == 0 || Kind == 2 ? 1 : 0, Kind == 0 || Kind == 2 ? 1 : 0, 0.14f), 6)).Padding(FMargin(8, 2))[SNew(STextBlock).Text(FText::FromString(A._Key)).Font(Font(EWeight::Medium, A._Px * 0.72f)).ColorAndOpacity_Lambda(Colour)]];
	}
	ChildSlot.HAlign(A._Wide ? HAlign_Fill : HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(A._Label.IsEmpty() ? A._Px * 0.55f : A._Px * 1.15f, A._Px * 0.55f))[Row];
	if (!A._Tip.IsEmpty())
	{
		SetToolTipText(FText::FromString(A._Tip));
	}
}

FReply SLLButton::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (E.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		bDown = true;
		return FReply::Handled().CaptureMouse(SharedThis(this));
	}
	return FReply::Unhandled();
}

FReply SLLButton::OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E)
{
	if (bDown && E.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		bDown = false;
		if (G.IsUnderLocation(E.GetScreenSpacePosition()) && Do)
		{
			Click(Now);
			Do();
		}
		return FReply::Handled().ReleaseMouseCapture();
	}
	return FReply::Unhandled();
}

void SLLButton::OnMouseEnter(const FGeometry& G, const FPointerEvent& E)
{
	bOver = true;
	Click(Now, TEXT("ui_hover"), 0.35f);
	SCompoundWidget::OnMouseEnter(G, E);
}

void SLLButton::OnMouseLeave(const FPointerEvent& E)
{
	bOver = false;
	SCompoundWidget::OnMouseLeave(E);
}

void SLLButton::Tick(const FGeometry& G, const double T, const float D)
{
	Over = FMath::FInterpTo(Over, bOver ? 1.f : 0.f, D, 14.f);
	const float S = 1.f + 0.025f * Over - (bDown ? 0.03f : 0.f);
	SetRenderTransformPivot(FVector2D(0.5, 0.5));
	SetRenderTransform(FSlateRenderTransform(FScale2f(S)));
}

int32 SLLButton::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const FVector2D Z = G.GetLocalSize();
	const float R = FMath::Min(16.f, float(Z.Y) * 0.5f);
	const bool bOn = Chosen.Get(false);
	const float A = Style.GetColorAndOpacityTint().A;
	FLinearColor F = Kind == 0 ? FMath::Lerp(Green, Hex(TEXT("139A7F")), Over) : Kind == 3 ? FMath::Lerp(Yellow, Hex(TEXT("FFD67A")), Over) : Kind == 1 ? (bOn ? Green : FMath::Lerp(Paper, Hex(TEXT("F3E7C9")), Over)) : bOn ? Yellow : FLinearColor(1, 1, 1, 0.10f + 0.12f * Over);
	F.A *= A;
	if (Kind == 1 && !bOn)
	{
		Tint(Out, Layer, G, FVector2D(-1.5), Z + FVector2D(3), Line.CopyWithNewOpacity(A), R + 1.5f);
	}
	Tint(Out, Layer + 1, G, FVector2D::ZeroVector, Z, F, R);
	return SCompoundWidget::OnPaint(Args, G, Clip, Out, Layer + 2, Style, bEnabled);
}

// ------------------------------------------------------------------ choice

void SLLChoice::Construct(const FArguments& A)
{
	Do = A._Do;
	State = A._State;
	SetCanTick(true);
	auto Mark = [this]() { const int32 S = State.Get(0); return FText::FromString(S == 2 ? FString::Chr(Glyph(TEXT("check"))) : S == 3 ? FString::Chr(Glyph(TEXT("close"))) : FString()); };
	ChildSlot.Padding(FMargin(20, 17))
	[
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 18, 0)
		[
			SNew(SBox).WidthOverride(34).HeightOverride(34)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SImage).Image(Round(FLinearColor::White, 17)).ColorAndOpacity_Lambda([this]() { const int32 S = State.Get(0); return FSlateColor(S == 1 ? Green : S == 2 ? Green : S == 3 ? Coral : Cream); })]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[SNew(STextBlock).Text_Lambda([this, N = A._Number]() { return FText::FromString(State.Get(0) >= 2 && State.Get(0) < 4 ? FString() : FString::FromInt(N)); }).Font(Font(EWeight::SemiBold, 17)).ColorAndOpacity_Lambda([this]() { return FSlateColor(State.Get(0) == 1 ? Paper : Ink); })]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[SNew(STextBlock).Text_Lambda(Mark).Font(Font(EWeight::Icon, 22)).ColorAndOpacity(Paper)]
			]
		]
		+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(STextBlock).Text(FText::FromString(A._Say)).Font(Font(EWeight::Regular, 20)).ColorAndOpacity_Lambda([this]() { return FSlateColor(State.Get(0) == 4 ? Soft : Ink); }).AutoWrapText(true).LineHeightPercentage(1.1f)]
	];
}

FReply SLLChoice::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (E.GetEffectingButton() == EKeys::LeftMouseButton && State.Get(0) < 2 && Do)
	{
		Do();
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

void SLLChoice::OnMouseEnter(const FGeometry& G, const FPointerEvent& E)
{
	bOver = true;
	if (State.Get(0) < 2)
	{
		Click(Now, TEXT("ui_hover"), 0.35f);
	}
}

void SLLChoice::Tick(const FGeometry& G, const double T, const float D) { Over = FMath::FInterpTo(Over, bOver && State.Get(0) < 2 ? 1.f : 0.f, D, 14.f); }

int32 SLLChoice::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const FVector2D Z = G.GetLocalSize();
	const int32 S = State.Get(0);
	const FLinearColor Edge = S == 1 || S == 2 ? Green : S == 3 ? Coral : FMath::Lerp(Line, Green, Over * 0.7f);
	const float W = S >= 1 && S <= 3 ? 3.f : 1.5f + Over;
	const FLinearColor Fill = S == 2 ? Hex(TEXT("E3F1E3")) : S == 3 ? Hex(TEXT("FBE6DC")) : S == 1 ? Hex(TEXT("EEF6EA")) : FLinearColor::White * 0.985f;
	const float A = Style.GetColorAndOpacityTint().A;
	Tint(Out, Layer, G, FVector2D(-W), Z + FVector2D(W * 2), Edge.CopyWithNewOpacity(A), 14 + W);
	Tint(Out, Layer + 1, G, FVector2D::ZeroVector, Z, Fill.CopyWithNewOpacity(A), 14);
	return SCompoundWidget::OnPaint(Args, G, Clip, Out, Layer + 2, Style, bEnabled);
}

// ------------------------------------------------------------------ dial

void SLLDial::Construct(const FArguments& A)
{
	Value = A._Value;
	Set = A._Set;
	Low = A._Low;
	High = A._High;
	bDark = A._Dark;
}

void SLLDial::Slide(const FGeometry& G, const FPointerEvent& E)
{
	const FVector2D P = G.AbsoluteToLocal(E.GetScreenSpacePosition());
	const float T = FMath::Clamp((P.X - 12) / FMath::Max(1.0, G.GetLocalSize().X - 24), 0.0, 1.0);
	if (Set)
	{
		Set(FMath::Lerp(Low, High, T));
	}
}

FReply SLLDial::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	bDrag = true;
	Slide(G, E);
	Click(Now, TEXT("ui_toggle"), 0.5f);
	return FReply::Handled().CaptureMouse(SharedThis(this));
}

FReply SLLDial::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	if (bDrag)
	{
		Slide(G, E);
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

FReply SLLDial::OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E)
{
	bDrag = false;
	return FReply::Handled().ReleaseMouseCapture();
}

int32 SLLDial::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const FVector2D Z = G.GetLocalSize();
	const float T = FMath::Clamp((Value.Get(0) - Low) / FMath::Max(High - Low, 1e-4f), 0.f, 1.f), X = 12 + T * (Z.X - 24), Y = Z.Y * 0.5f, A = Style.GetColorAndOpacityTint().A;
	Tint(Out, Layer, G, FVector2D(4, Y - 4), FVector2D(Z.X - 8, 8), (bDark ? FLinearColor(1, 1, 1, 0.2f) : Line).CopyWithNewOpacity((bDark ? 0.2f : 1.f) * A), 4);
	Tint(Out, Layer + 1, G, FVector2D(4, Y - 4), FVector2D(X - 4, 8), Green.CopyWithNewOpacity(A), 4);
	Dot(Out, Layer + 2, G, FVector2D(X, Y), 13, Deep.CopyWithNewOpacity(A));
	Dot(Out, Layer + 3, G, FVector2D(X, Y), 9.5f, Yellow.CopyWithNewOpacity(A));
	return Layer + 4;
}

// ------------------------------------------------------------------ route line

int32 SLLRoute::At(const FGeometry& G, const FVector2D& P) const
{
	const ULLStory* S = Director.IsValid() ? ULLStory::Get(Director.Get()) : nullptr;
	const int32 N = S ? S->Stages.Num() : 0;
	for (int32 I = 0; I < N; ++I)
	{
		const float X = 110 + (G.GetLocalSize().X - 170) * I / FMath::Max(1, N - 1);
		if (FMath::Abs(P.X - X) < 62 && P.Y > 6)
		{
			return I;
		}
	}
	return INDEX_NONE;
}

FReply SLLRoute::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	const int32 I = At(G, G.AbsoluteToLocal(E.GetScreenSpacePosition()));
	if (I != Over)
	{
		Over = I;
		if (I != INDEX_NONE)
		{
			Click(Director, TEXT("ui_hover"), 0.4f);
		}
	}
	return FReply::Unhandled();
}

FReply SLLRoute::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	const int32 I = At(G, G.AbsoluteToLocal(E.GetScreenSpacePosition()));
	const ULLStory* S = Director.IsValid() ? ULLStory::Get(Director.Get()) : nullptr;
	if (S && S->Stages.IsValidIndex(I))
	{
		Director->RideTo(S->Stages[I].Id);
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

int32 SLLRoute::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const ULLStory* S = Director.IsValid() ? ULLStory::Get(Director.Get()) : nullptr;
	const ULLProfile* P = Director.IsValid() ? ULLProfile::Get(Director.Get()) : nullptr;
	if (!S || !P)
	{
		return Layer;
	}
	const int32 N = S->Stages.Num();
	const float W = G.GetLocalSize().X, Y = 44;
	auto X = [&](int32 I) { return 110 + (W - 170) * I / FMath::Max(1, N - 1); };
	Tint(Out, Layer, G, FVector2D(40, Y - 5), FVector2D(X(N - 1) - 12, 10), Yellow, 5);
	// The line doesn't end there: people come back.
	Words(Out, Layer + 1, G, FVector2D(X(N - 1) + 45, Y - 17), FString::Chr(Glyph(TEXT("loop"))), EWeight::Icon, 32, Yellow, 0.5f);
	Tint(Out, Layer + 1, G, FVector2D(0, Y - 26), FVector2D(76, 52), Green, 14);
	Words(Out, Layer + 2, G, FVector2D(38, Y - 19), TEXT("LL"), EWeight::Bold, 28, Paper, 0.5f);
	for (int32 I = 0; I < N; ++I)
	{
		const FLLStageRecord* R = P->Data->Stages.Find(S->Stages[I].Id);
		const bool bDone = R && R->bFinished, bOver = I == Over;
		const float Big = bOver ? 19 : 14;
		Dot(Out, Layer + 1, G, FVector2D(X(I), Y), Big + 4, Deep);
		Dot(Out, Layer + 2, G, FVector2D(X(I), Y), Big, bDone ? Green : Paper);
		if (bDone)
		{
			Words(Out, Layer + 3, G, FVector2D(X(I), Y - 11), FString::Chr(Glyph(TEXT("check"))), EWeight::Icon, 20, Paper, 0.5f);
		}
		FString Name = S->Stages[I].Name;
		Words(Out, Layer + 2, G, FVector2D(X(I), Y + 26), Name, bOver ? EWeight::SemiBold : EWeight::Medium, 17, bOver ? Yellow : Paper, 0.5f);
		const int32 Stars = P->StarsFor(S->Stages[I].Id), Most = S->For(S->Stages[I].Id).Num() * 3;
		if (Stars > 0)
		{
			Words(Out, Layer + 2, G, FVector2D(X(I), Y + 50), FString::Printf(TEXT("%d of %d stars"), Stars, Most), EWeight::Regular, 14, Paper.CopyWithNewOpacity(0.75f), 0.5f);
		}
		else if (bOver)
		{
			Words(Out, Layer + 2, G, FVector2D(X(I), Y + 50), S->Stages[I].Age, EWeight::Regular, 14, Paper.CopyWithNewOpacity(0.75f), 0.5f);
		}
	}
	return Layer + 4;
}

// ------------------------------------------------------------------ simulation view

void SLLSimView::Construct(const FArguments& A)
{
	Director = A._Director;
	SetCanTick(true);
}

void SLLSimView::Tick(const FGeometry& G, const double T, const float D)
{
	if (!Director.IsValid())
	{
		return;
	}
	const TArray<FLLPerson>& W = Director->Sim.With;
	if (Dots.Num() != W.Num())
	{
		Dots.Reset();
		Mood.Reset();
		for (const FLLPerson& P : W)
		{
			Dots.Emplace(P.Mastery(), P.Wellbeing());
			Mood.Add(P.Wellbeing());
		}
	}
	for (int32 I = 0; I < W.Num(); ++I)
	{
		Dots[I] = FVector2f(FMath::Vector2DInterpTo(FVector2D(Dots[I]), FVector2D(W[I].Mastery(), W[I].Wellbeing()), D, 3.2f));
		Mood[I] = FMath::FInterpTo(Mood[I], W[I].Wellbeing(), D, 3.f);
	}
	Invalidate(EInvalidateWidgetReason::Paint);
}

int32 SLLSimView::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	if (!Director.IsValid())
	{
		return Layer;
	}
	const FLLSim& S = Director->Sim;
	const FVector2D Z = G.GetLocalSize();
	const FString Unit = Director->What() ? Director->What()->Unit : FString(TEXT("people"));

	// Left: each person. Further right knows more; higher up is doing better.
	const float L = 0, T = 34, W = Z.X * 0.46f, H = Z.Y - 70;
	Words(Out, Layer + 1, G, FVector2D(L, 0), FString::Printf(TEXT("The %d %s"), S.With.Num(), *Unit), EWeight::SemiBold, 19, Ink);
	Tint(Out, Layer, G, FVector2D(L, T), FVector2D(W, H), Hex(TEXT("F2E8CF")), 14);
	const float Lo = 0.08f, Hi = 0.90f, WLo = 0.10f, WHi = 0.88f;
	auto PX = [&](float M) { return L + 16 + (W - 32) * FMath::Clamp((M - Lo) / (Hi - Lo), 0.f, 1.f); };
	auto PY = [&](float M) { return T + H - 16 - (H - 32) * FMath::Clamp((M - WLo) / (WHi - WLo), 0.f, 1.f); };
	if (S.MasteryWithout.Num())
	{
		const float X = PX(S.MasteryWithout.Last());
		for (float Y = T + 10; Y < T + H - 10; Y += 13)
		{
			Tint(Out, Layer + 1, G, FVector2D(X - 1.2, Y), FVector2D(2.4, 7), Soft.CopyWithNewOpacity(0.55f), 1);
		}
		Words(Out, Layer + 1, G, FVector2D(X + 8, T + 8), TEXT("without the agent"), EWeight::Regular, 13, Soft);
	}
	for (int32 I = 0; I < Dots.Num(); ++I)
	{
		const FLLPerson& P = S.With[I];
		const FVector2D C(PX(Dots[I].X), PY(Dots[I].Y));
		const float M = FMath::Clamp((Mood[I] - 0.38f) / 0.34f, 0.f, 1.f);
		const FLinearColor Col = M < 0.5f ? FMath::Lerp(Coral, Yellow, M * 2) : FMath::Lerp(Yellow, Green, M * 2 - 1);
		if (P.bFlagged && !P.bHelped)
		{
			Dot(Out, Layer + 2, G, C, 14, Coral.CopyWithNewOpacity(0.28f));
		}
		if (P.bHelped)
		{
			Dot(Out, Layer + 2, G, C, 14, Sea.CopyWithNewOpacity(0.35f));
		}
		Dot(Out, Layer + 3, G, C, 9.5f, Paper);
		Dot(Out, Layer + 4, G, C, 7.5f, Col);
	}
	Words(Out, Layer + 1, G, FVector2D(L + 4, T + H + 8), TEXT("knows less"), EWeight::Regular, 14, Soft);
	Words(Out, Layer + 1, G, FVector2D(L + W - 4, T + H + 8), TEXT("knows more"), EWeight::Regular, 14, Soft, 1);
	Words(Out, Layer + 1, G, FVector2D(L + W * 0.5f, T + H + 8), TEXT("higher and greener = doing better"), EWeight::Regular, 14, Soft, 0.5f);

	// Right: the lines they leave behind.
	auto Chart = [&](const FVector2D& At, const FVector2D& Size, const FString& Name, const TArray<float>& A, const TArray<float>& B, const TArray<float>* C, float Min, float Max)
	{
		Words(Out, Layer + 1, G, At, Name, EWeight::SemiBold, 17, Ink);
		const FVector2D O = At + FVector2D(0, 28), Q = Size - FVector2D(0, 28);
		Tint(Out, Layer, G, O, Q, Hex(TEXT("F2E8CF")), 12);
		auto Put = [&](const TArray<float>& V)
		{
			TArray<FVector2f> P;
			for (int32 I = 0; I < V.Num(); ++I)
			{
				P.Emplace(O.X + 12 + (Q.X - 24) * I / FLLSim::Weeks, O.Y + Q.Y - 10 - (Q.Y - 20) * FMath::Clamp((V[I] - Min) / (Max - Min), 0.f, 1.f));
			}
			return P;
		};
		const TArray<FVector2f> PB = Put(B);
		for (int32 I = 0; I + 1 < PB.Num(); ++I)
		{
			Lines(Out, Layer + 1, G, {PB[I], FMath::Lerp(PB[I], PB[I + 1], 0.6f)}, Soft.CopyWithNewOpacity(0.8f), 2.5f);
		}
		if (C)
		{
			Lines(Out, Layer + 1, G, Put(*C), Hex(TEXT("D99A10")), 2.5f);
		}
		const TArray<FVector2f> PA = Put(A);
		Lines(Out, Layer + 2, G, PA, Green, 4.5f);
		if (PA.Num())
		{
			Dot(Out, Layer + 3, G, FVector2D(PA.Last()), 6.5f, Green);
		}
	};
	const float RX = W + 34, RW = Z.X - RX, HalfH = (Z.Y - 34) * 0.5f;
	const float Base = S.MasteryWithout.Num() ? S.MasteryWithout[0] : 0.3f;
	Chart(FVector2D(RX, 0), FVector2D(RW * 0.60f, Z.Y - 26), TEXT("What they know"), 	S.MasteryWith, S.MasteryWithout, &S.BelievedLine, Base - 0.13f, Base + 0.17f);
		Chart(FVector2D(RX + RW * 0.63f, 0), FVector2D(RW * 0.37f, HalfH - 4), TEXT("How they're doing"), S.WellWith, S.WellWithout, nullptr, 0.15f, 0.72f);
	const FVector2D TA(RX + RW * 0.63f, HalfH + 14);
	Words(Out, Layer + 1, G, TA, TEXT("Trust in the agent"), EWeight::SemiBold, 17, Ink);
	Tint(Out, Layer, G, TA + FVector2D(0, 32), FVector2D(RW * 0.37f, 18), Hex(TEXT("E6DABB")), 9);
	Tint(Out, Layer + 1, G, TA + FVector2D(0, 32), FVector2D(FMath::Max(18.f, RW * 0.37f * S.Trust), 18), S.Trust > 0.55f ? Green : S.Trust > 0.38f ? Yellow : Coral, 9);
	Words(Out, Layer + 1, G, TA + FVector2D(0, 64), TEXT("Hours given back"), EWeight::SemiBold, 17, Ink);
	const FString Back = S.Week ? FString::Printf(TEXT("%+.1f"), S.HoursNow) : FString(TEXT("0"));
	Words(Out, Layer + 1, G, TA + FVector2D(0, 88), Back, EWeight::Title, 34, S.HoursNow >= 0 ? Green : Coral);
	Words(Out, Layer + 1, G, TA + FVector2D(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Back, Font(EWeight::Title, 34)).X + 10, 105), TEXT("a week"), EWeight::Regular, 15, Soft);
	// Key
	const float KY = Z.Y - 20;
	Tint(Out, Layer + 1, G, FVector2D(RX, KY + 6), FVector2D(22, 5), Green, 2);
	Words(Out, Layer + 1, G, FVector2D(RX + 29, KY), TEXT("with the agent"), EWeight::Regular, 14, Soft);
	Tint(Out, Layer + 1, G, FVector2D(RX + 150, KY + 6), FVector2D(9, 4), Soft, 2);
	Tint(Out, Layer + 1, G, FVector2D(RX + 163, KY + 6), FVector2D(9, 4), Soft, 2);
	Words(Out, Layer + 1, G, FVector2D(RX + 179, KY), TEXT("without it"), EWeight::Regular, 14, Soft);
	Tint(Out, Layer + 1, G, FVector2D(RX + 268, KY + 6), FVector2D(22, 4), Hex(TEXT("D99A10")), 2);
	Words(Out, Layer + 1, G, FVector2D(RX + 297, KY), TEXT("what the agent thinks"), EWeight::Regular, 14, Soft);
	return Layer + 5;
}

// ------------------------------------------------------------------ map

void SLLMap::Construct(const FArguments& A)
{
	Director = A._Director;
	bMini = A._Mini;
	Size = A._Size;
	Pick = A._Pick;
	Scale = bMini ? 0.42f : 0;
	if (UTexture2D* T = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Textures/T_Island_C.T_Island_C")))
	{
		Kept.Reset(T);
		Picture.SetResourceObject(T);
		Picture.ImageSize = FVector2f(T->GetSizeX(), T->GetSizeY());
		Picture.DrawAs = ESlateBrushDrawType::Image;
	}
	SetClipping(EWidgetClipping::ClipToBoundsAlways);
}

FVector2D SLLMap::ToScreen(const FGeometry& G, const FVector2D& M) const { return G.GetLocalSize() * 0.5 + FVector2D(M.X - Mid.X, -(M.Y - Mid.Y)) * Scale; }
FVector2D SLLMap::ToMap(const FGeometry& G, const FVector2D& L) const { const FVector2D O = (L - G.GetLocalSize() * 0.5) / Scale; return FVector2D(Mid.X + O.X, Mid.Y - O.Y); }

FReply SLLMap::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (bMini)
	{
		if (Director.IsValid())
		{
			Director->Open(ELLPanel::Map);
		}
		return FReply::Handled();
	}
	bDrag = true;
	bMoved = false;
	Grab = E.GetScreenSpacePosition();
	return FReply::Handled().CaptureMouse(SharedThis(this));
}

FReply SLLMap::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	if (bDrag)
	{
		const FVector2D D = (E.GetScreenSpacePosition() - Grab) / G.GetAccumulatedLayoutTransform().GetScale();
		if (bMoved || D.Size() > 4)
		{
			bMoved = true;
			Mid += FVector2D(-D.X, D.Y) / Scale;
			Grab = E.GetScreenSpacePosition();
		}
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

FReply SLLMap::OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E)
{
	if (bDrag && !bMoved && Pick)
	{
		Pick(ToMap(G, G.AbsoluteToLocal(E.GetScreenSpacePosition())));
	}
	bDrag = false;
	return FReply::Handled().ReleaseMouseCapture();
}

FReply SLLMap::OnMouseWheel(const FGeometry& G, const FPointerEvent& E)
{
	if (bMini)
	{
		return FReply::Unhandled();
	}
	const FVector2D L = G.AbsoluteToLocal(E.GetScreenSpacePosition()), Was = ToMap(G, L);
	Scale = FMath::Clamp(Scale * (E.GetWheelDelta() > 0 ? 1.25f : 0.8f), 0.02f, 1.2f);
	Mid += Was - ToMap(G, L);
	return FReply::Handled();
}

int32 SLLMap::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	const ALLDirector* D = Director.Get();
	const ULLWorld* W = D ? ULLWorld::Get(D) : nullptr;
	if (!W)
	{
		return Layer;
	}
	SLLMap* Me = const_cast<SLLMap*>(this);
	const FVector2D Z = G.GetLocalSize();
	if (Scale <= 0)
	{
		Me->Scale = Z.X / 56000.f;
	}
	const FVector2D You = D->PlayerPos();
	if (bMini)
	{
		Me->Mid = You + D->PlayerDir() * 45;
	}
	Tint(Out, Layer, G, FVector2D::ZeroVector, Z, Hex(TEXT("BFE0E0")), bMini ? 20 : 16);
	if (Picture.GetResourceObject())
	{
		// The picture covers the builder's bounds: 56 km by 34 km.
		const FVector2D A = ToScreen(G, FVector2D(-26000, 16000)), B = ToScreen(G, FVector2D(30000, -18000));
		FSlateDrawElement::MakeBox(Out, Layer + 1, G.ToPaintGeometry(FVector2f(B - A), FSlateLayoutTransform(FVector2f(A))), &Picture);
	}
	if (Scale > 0.09f)
	{
		// Close in, draw the real streets and buildings.
		const FVector2D A = ToMap(G, FVector2D(0, Z.Y)), B = ToMap(G, FVector2D(Z.X, 0));
		Tint(Out, Layer + 1, G, FVector2D::ZeroVector, Z, Hex(TEXT("E4E7CD")), bMini ? 20 : 16);
		TArray<int32> Near;
		W->BlocksIn(FBox2D(A, B), Near);
		int32 Drawn = 0;
		for (int32 K : Near)
		{
			const FLLBlock& Q = W->Blocks[K];
			TArray<FVector2f> P;
			for (int32 I = 0; I <= Q.Num; ++I)
			{
				P.Add(FVector2f(ToScreen(G, FVector2D(W->BlockPoints[Q.First + I % Q.Num]))));
			}
			Lines(Out, Layer + 2, G, P, Hex(TEXT("B7AE97")), 1.6f);
			if (++Drawn > 900)
			{
				break;
			}
		}
		for (const FLLRoadEdge& E : W->Edges)
		{
			if (E.Rank < 2)
			{
				continue;
			}
			const FVector3f& F = W->RoadPoints[E.First];
			if (F.X < A.X - 400 || F.X > B.X + 400 || F.Y < A.Y - 400 || F.Y > B.Y + 400)
			{
				continue;
			}
			TArray<FVector2f> P;
			for (int32 I = 0; I < E.Num; ++I)
			{
				const FVector3f& Q = W->RoadPoints[E.First + I];
				P.Add(FVector2f(ToScreen(G, FVector2D(Q.X, Q.Y))));
			}
			Lines(Out, Layer + 3, G, P, E.Rank >= 5 ? Paper : FLinearColor::White, FMath::Max(1.5f, E.Width * Scale * 0.9f));
		}
	}
	if (D->Bus && D->Mode == ELLMode::Ride)
	{
		TArray<FVector2f> P;
		const TArray<FVector2D>& R = D->Bus->GetRoute();
		for (int32 I = D->Bus->RouteIndex(); I < R.Num(); I += 2)
		{
			P.Add(FVector2f(ToScreen(G, R[I])));
		}
		if (R.Num())
		{
			P.Add(FVector2f(ToScreen(G, R.Last())));
		}
		Lines(Out, Layer + 4, G, P, Green, bMini ? 6 : 4);
		if (P.Num())
		{
			Dot(Out, Layer + 5, G, FVector2D(P.Last()), 9, Deep);
			Dot(Out, Layer + 6, G, FVector2D(P.Last()), 6, Yellow);
		}
	}
	if (!bMini)
	{
		const ULLStory* S = ULLStory::Get(D);
		TArray<FVector2f> P;
		for (const FLLStageInfo& I : S->Stages)
		{
			P.Add(FVector2f(ToScreen(G, I.Anchor)));
		}
		Lines(Out, Layer + 5, G, P, Yellow, 4);
		TArray<FBox2D> Taken;
		for (const FVector2f& Q : P)
		{
			Taken.Emplace(FVector2D(Q) - FVector2D(14), FVector2D(Q) + FVector2D(14));
		}
		const FSlateFontInfo F = Font(EWeight::SemiBold, 16);
		for (int32 I = 0; I < S->Stages.Num(); ++I)
		{
			const FVector2D At(P[I]);
			Dot(Out, Layer + 6, G, At, 13, Deep);
			Dot(Out, Layer + 7, G, At, 10, Paper);
			Words(Out, Layer + 8, G, At - FVector2D(0, 10), FString::FromInt(I + 1), EWeight::SemiBold, 15, Ink, 0.5f);
			// The name goes on whichever side has room.
			const FVector2D N(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S->Stages[I].Name, F));
			const FVector2D Sides[] = {FVector2D(17, -11), FVector2D(-17 - N.X, -11), FVector2D(-N.X / 2, -16 - N.Y), FVector2D(-N.X / 2, 15)};
			FVector2D Best = At + Sides[0];
			for (const FVector2D& Side : Sides)
			{
				const FBox2D Box(At + Side, At + Side + N);
				if (!Taken.ContainsByPredicate([&](const FBox2D& B) { return B.Intersect(Box); }))
				{
					Best = At + Side;
					break;
				}
			}
			Taken.Emplace(Best, Best + N);
			Words(Out, Layer + 8, G, Best, S->Stages[I].Name, EWeight::SemiBold, 16, Ink);
		}
	}
	const FVector2D C = ToScreen(G, You);
	if (C.X > 0 && C.Y > 0 && C.X < Z.X && C.Y < Z.Y)
	{
		const FVector2D F(D->PlayerDir().X, -D->PlayerDir().Y), R(-F.Y, F.X);
		Dot(Out, Layer + 9, G, C, 13, Paper);
		Lines(Out, Layer + 10, G, {FVector2f(C - F * 6 - R * 7), FVector2f(C + F * 9), FVector2f(C - F * 6 + R * 7)}, Coral, 5);
	}
	if (bMini)
	{
		// Only the frame: boxes are filled with the colour passed here, not the brush's own.
		FSlateDrawElement::MakeBox(Out, Layer + 11, G.ToPaintGeometry(), Round(FLinearColor::Transparent, 20, Paper, 5), ESlateDrawEffect::None, FLinearColor(1, 1, 1, 0.002f));
	}
	return Layer + 12;
}
