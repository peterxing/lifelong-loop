#pragma once

#include "LLAudio.h"
#include "LLBus.h"
#include "LLDirector.h"
#include "LLProfile.h"
#include "LLSky.h"
#include "LLStory.h"
#include "LLUI.h"
#include "LLWorld.h"
#include "HAL/PlatformProcess.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

/** Small pieces shared by every screen. */
namespace LLKit
{
	using namespace LLUI;

	/** A soft gradient behind text, so it reads over any view. */
	class SShade : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SShade) : _Across(true) {}
		SLATE_ARGUMENT(FLinearColor, From)
		SLATE_ARGUMENT(FLinearColor, To)
		SLATE_ARGUMENT(bool, Across)
		SLATE_END_ARGS()

		void Construct(const FArguments& A)
		{
			From = A._From;
			To = A._To;
			bAcross = A._Across;
			SetVisibility(EVisibility::HitTestInvisible);
		}
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(10, 10); }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
		{
			const FVector2f Z(G.GetLocalSize());
			TArray<FSlateGradientStop> S;
			S.Add(FSlateGradientStop(FVector2f::ZeroVector, From));
			S.Add(FSlateGradientStop(Z, To));
			FSlateDrawElement::MakeGradient(Out, Layer, G.ToPaintGeometry(), S, bAcross ? Orient_Vertical : Orient_Horizontal, ESlateDrawEffect::None);
			return Layer;
		}

	private:
		FLinearColor From, To;
		bool bAcross = true;
	};

	inline FLinearColor Glass(float A = 0.86f) { return Deep.CopyWithNewOpacity(A); }

	inline TSharedRef<SWidget> Button(const FString& Label, const TCHAR* Icon, FDo Do, int32 Kind = 0, const FString& Key = FString(), float Px = 20, bool bWide = false, TAttribute<bool> Chosen = false, const FString& Tip = FString())
	{
		return SNew(SLLButton).Label(Label).Icon(Icon ? Glyph(Icon) : TCHAR(0)).Do(Do).Kind(Kind).Key(Key).Px(Px).Wide(bWide).Chosen(Chosen).Tip(Tip);
	}

	inline TSharedRef<SWidget> Pill(const FString& S, const FLinearColor& Fill, const FLinearColor& C, float Px = 15)
	{
		return SNew(SBorder).BorderImage(Round(Fill, Px * 0.95f)).Padding(FMargin(Px * 0.85f, Px * 0.3f))[Text(S, Px, C, EWeight::SemiBold)];
	}

	inline TSharedRef<SWidget> IconText(const TCHAR* I, const FString& S, float Px, const FLinearColor& C = Ink, EWeight W = EWeight::Regular, float Wrap = 0, const FLinearColor& IC = Green)
	{
		return SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, Px * 0.02f, Px * 0.5f, 0)[Icon(Glyph(I), Px * 1.22f, IC)] + SHorizontalBox::Slot().AutoWidth()[Text(S, Px, C, W, Wrap)];
	}

	inline FLinearColor KindColour(const FString& K) { return K == TEXT("teaching") ? Sea : K == TEXT("wellbeing") ? Coral : Green; }
	inline FString KindName(const FString& K) { return K == TEXT("teaching") ? TEXT("Teaching") : K == TEXT("wellbeing") ? TEXT("Wellbeing") : TEXT("Learning"); }

	inline TSharedRef<SWidget> Stars(int32 N, float Px, const FLinearColor& On = Yellow, const FLinearColor& Off = Line)
	{
		TSharedRef<SHorizontalBox> B = SNew(SHorizontalBox);
		for (int32 I = 0; I < 3; ++I)
		{
			B->AddSlot().AutoWidth()[Icon(Glyph(I < N ? TEXT("star") : TEXT("star_off")), Px, I < N ? On : Off)];
		}
		return B;
	}

	/** Wraps once, up front, so words don't jump to the next line while they're being typed out. */
	FString Wrapped(const FString& S, const FSlateFontInfo& F, float Width);

	/** 2026-12-27 as 27 December 2026, 2026-12 as December 2026, and nothing at all when the date isn't known. */
	inline FString NiceDate(const FString& S)
	{
		static const TCHAR* Months[] = {TEXT("January"), TEXT("February"), TEXT("March"), TEXT("April"), TEXT("May"), TEXT("June"), TEXT("July"), TEXT("August"), TEXT("September"), TEXT("October"), TEXT("November"), TEXT("December")};
		TArray<FString> P;
		S.ParseIntoArray(P, TEXT("-"));
		const int32 M = P.Num() > 1 ? FCString::Atoi(*P[1]) : 0;
		if (S.IsEmpty() || S == TEXT("unknown"))
		{
			return FString();
		}
		if (P[0].Len() != 4 || !P[0].IsNumeric() || M < 1 || M > 12)
		{
			return S;
		}
		return P.Num() > 2 ? FString::Printf(TEXT("%d %s %s"), FCString::Atoi(*P[2]), Months[M - 1], *P[0]) : FString::Printf(TEXT("%s %s"), Months[M - 1], *P[0]);
	}

	inline void Web(const FString& Url)
	{
		if (Url.StartsWith(TEXT("https://")))
		{
			FPlatformProcess::LaunchURL(*Url, nullptr, nullptr);
		}
	}

	/** A quiet text link that opens the browser. */
	TSharedRef<SWidget> Link(const FString& Label, const FString& Url, float Px = 15, float Wrap = 0);

	inline void Add(const TSharedRef<SVerticalBox>& B, TSharedRef<SWidget> W, float Top = 0, EHorizontalAlignment H = HAlign_Fill) { B->AddSlot().AutoHeight().Padding(0, Top, 0, 0).HAlign(H)[W]; }
	inline void AddRow(const TSharedRef<SHorizontalBox>& B, TSharedRef<SWidget> W, float Left = 0, EVerticalAlignment V = VAlign_Center) { B->AddSlot().AutoWidth().Padding(Left, 0, 0, 0).VAlign(V)[W]; }
}
