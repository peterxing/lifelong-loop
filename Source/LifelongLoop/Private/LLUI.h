#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SLeafWidget.h"

class ALLDirector;
struct FLLStageInfo;

namespace LLUI
{
	/** Puts the interface on screen. */
	void Attach(ALLDirector* Director);
	/** For the test robot: the buttons on screen that a mouse can't get to, because something lies over them. Counts the ones it can. */
	FString OutOfReach(int32& Good);

	enum class EWeight : uint8 { Regular, Medium, SemiBold, Bold, Title, Icon };

	// The interface's colours: paper, ink, and the bus's own green and yellow.
	FLinearColor Hex(const TCHAR* H, float A = 1.f);
	extern const FLinearColor Ink, Paper, Cream, Green, Deep, Yellow, Coral, Sea, Lilac, Soft, Line;

	FSlateFontInfo Font(EWeight W, float Px);
	const FSlateBrush* Round(const FLinearColor& Fill, float Radius, const FLinearColor& Edge = FLinearColor::Transparent, float Width = 0);

	using FDo = TFunction<void()>;
	TSharedRef<SWidget> Text(const FString& S, float Px, const FLinearColor& C = Ink, EWeight W = EWeight::Regular, float Wrap = 0, bool bCentre = false);
	TSharedRef<SWidget> Live(TFunction<FString()> S, float Px, const FLinearColor& C = Ink, EWeight W = EWeight::Regular, float Wrap = 0);
	TSharedRef<SWidget> Icon(TCHAR Code, float Px, const FLinearColor& C = Ink);
	TSharedRef<SWidget> Card(TSharedRef<SWidget> In, const FMargin& Pad = FMargin(26, 22), const FLinearColor& Fill = Paper, float Radius = 20);
	TSharedRef<SWidget> Appear(TSharedRef<SWidget> In, float Delay = 0, const FVector2D& From = FVector2D(0, 18));
	/** Icons by name, so the screens stay readable. */
	TCHAR Glyph(const TCHAR* Name);
	/** Scrolling lists without the engine's dark edges, and a scroll bar in the interface's own colours. */
	const struct FScrollBoxStyle* ScrollLook();
	const struct FScrollBarStyle* BarLook();
}

/** A button with an optional icon and key hint. Solid, quiet or plain. */
class SLLButton : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SLLButton) : _Icon(0), _Px(20), _Kind(0), _Wide(false), _Chosen(false) {}
	SLATE_ARGUMENT(FString, Label)
	SLATE_ARGUMENT(FString, Key)
	SLATE_ARGUMENT(TCHAR, Icon)
	SLATE_ARGUMENT(float, Px)
	SLATE_ARGUMENT(int32, Kind)  // 0 solid green, 1 paper with an edge, 2 plain on dark, 3 yellow
	SLATE_ARGUMENT(bool, Wide)
	SLATE_ATTRIBUTE(bool, Chosen)
	SLATE_ARGUMENT(FString, Tip)
	SLATE_ARGUMENT(LLUI::FDo, Do)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	const FString& GetLabel() const { return Label; }
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override;
	virtual void OnMouseEnter(const FGeometry& G, const FPointerEvent& E) override;
	virtual void OnMouseLeave(const FPointerEvent& E) override;
	virtual FCursorReply OnCursorQuery(const FGeometry& G, const FPointerEvent& E) const override { return FCursorReply::Cursor(EMouseCursor::Hand); }
	virtual void Tick(const FGeometry& G, const double T, const float D) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
	virtual bool SupportsKeyboardFocus() const override { return false; }

private:
	LLUI::FDo Do;
	FString Label;
	TAttribute<bool> Chosen;
	int32 Kind = 0;
	float Over = 0;
	bool bOver = false, bDown = false;
};

/** One of three choices, shown as a large card that can be picked, and later marked right or wrong. */
class SLLChoice : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SLLChoice) : _Number(1) {}
	SLATE_ARGUMENT(FString, Say)
	SLATE_ARGUMENT(int32, Number)
	SLATE_ATTRIBUTE(int32, State)  // 0 open, 1 chosen, 2 right, 3 wrong, 4 dimmed
	SLATE_ARGUMENT(LLUI::FDo, Do)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual void OnMouseEnter(const FGeometry& G, const FPointerEvent& E) override;
	virtual void OnMouseLeave(const FPointerEvent& E) override { bOver = false; }
	virtual FCursorReply OnCursorQuery(const FGeometry& G, const FPointerEvent& E) const override { return State.Get(0) < 2 ? FCursorReply::Cursor(EMouseCursor::Hand) : FCursorReply::Unhandled(); }
	virtual void Tick(const FGeometry& G, const double T, const float D) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	LLUI::FDo Do;
	TAttribute<int32> State;
	float Over = 0;
	bool bOver = false;
};

/** A slider with a plain-language reading. */
class SLLDial : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SLLDial) : _Low(0), _High(1), _Dark(false) {}
	SLATE_ARGUMENT(float, Low)
	SLATE_ARGUMENT(float, High)
	SLATE_ARGUMENT(bool, Dark)
	SLATE_ATTRIBUTE(float, Value)
	SLATE_ARGUMENT(TFunction<void(float)>, Set)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(200, 34); }
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override;
	virtual FCursorReply OnCursorQuery(const FGeometry& G, const FPointerEvent& E) const override { return FCursorReply::Cursor(EMouseCursor::Hand); }
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	void Slide(const FGeometry& G, const FPointerEvent& E);
	TAttribute<float> Value;
	TFunction<void(float)> Set;
	float Low = 0, High = 1;
	bool bDrag = false, bDark = false;
};

/** The route line: ten stops in a row, or the five steps of the loop. */
class SLLRoute : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SLLRoute) {}
	SLATE_ARGUMENT(TWeakObjectPtr<ALLDirector>, Director)
	SLATE_END_ARGS()

	void Construct(const FArguments& A) { Director = A._Director; SetCanTick(true); }
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1500, 132); }
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual void OnMouseLeave(const FPointerEvent& E) override { Over = INDEX_NONE; }
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FCursorReply OnCursorQuery(const FGeometry& G, const FPointerEvent& E) const override { return Over != INDEX_NONE ? FCursorReply::Cursor(EMouseCursor::Hand) : FCursorReply::Unhandled(); }
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	int32 At(const FGeometry& G, const FVector2D& P) const;
	TWeakObjectPtr<ALLDirector> Director;
	int32 Over = INDEX_NONE;
};

/** Draws the running simulation: every person as a dot, and the lines they leave behind. */
class SLLSimView : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SLLSimView) {}
	SLATE_ARGUMENT(TWeakObjectPtr<ALLDirector>, Director)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1500, 380); }
	virtual void Tick(const FGeometry& G, const double T, const float D) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	TWeakObjectPtr<ALLDirector> Director;
	TArray<FVector2f> Dots;
	TArray<float> Mood;
};

/** The island, drawn from the same map data, with pan, zoom and pins. Small version follows the player. */
class SLLMap : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SLLMap) : _Mini(false), _Size(FVector2D(260, 260)) {}
	SLATE_ARGUMENT(TWeakObjectPtr<ALLDirector>, Director)
	SLATE_ARGUMENT(bool, Mini)
	SLATE_ARGUMENT(FVector2D, Size)
	SLATE_ARGUMENT(TFunction<void(FVector2D)>, Pick)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	virtual FVector2D ComputeDesiredSize(float) const override { return Size; }
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Clip, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	FVector2D ToScreen(const FGeometry& G, const FVector2D& Map) const;
	FVector2D ToMap(const FGeometry& G, const FVector2D& Local) const;
	TWeakObjectPtr<ALLDirector> Director;
	TFunction<void(FVector2D)> Pick;
	FVector2D Size, Mid = FVector2D(500, -2200), Grab;
	float Scale = 0;  // pixels per metre
	bool bMini = false, bDrag = false, bMoved = false;
	FSlateBrush Picture;
	TStrongObjectPtr<UObject> Kept;  // a brush doesn't stop its picture from being cleaned up
};

/** The whole interface. Rebuilds a screen when the game moves on; everything else reads live. */
class SLLRoot : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SLLRoot) {}
	SLATE_ARGUMENT(TWeakObjectPtr<ALLDirector>, Director)
	SLATE_END_ARGS()

	void Construct(const FArguments& A);
	virtual void Tick(const FGeometry& G, const double T, const float D) override;

private:
	FString Key() const;
	void Rebuild();
	TSharedRef<SWidget> Title();
	TSharedRef<SWidget> Ride();
	TSharedRef<SWidget> Talk();
	TSharedRef<SWidget> Walk();
	TSharedRef<SWidget> Notice();
	TSharedRef<SWidget> Design();
	TSharedRef<SWidget> DialsBoard();
	TSharedRef<SWidget> LoopBoard();
	TSharedRef<SWidget> CheckBoard();
	TSharedRef<SWidget> ResultBoard();
	TSharedRef<SWidget> Recall();
	TSharedRef<SWidget> Stamp();
	TSharedRef<SWidget> Explore();
	TSharedRef<SWidget> Panel();
	TSharedRef<SWidget> Pause();
	TSharedRef<SWidget> Settings();
	TSharedRef<SWidget> Guide();
	TSharedRef<SWidget> Notebook();
	TSharedRef<SWidget> MapPanel();
	TSharedRef<SWidget> Credits();
	TSharedRef<SWidget> Side(TSharedRef<SWidget> In, float Wide = 700);
	TSharedRef<SWidget> KakiLine(float Wrap);
	TSharedRef<SWidget> DialRows(bool bShort);
	TSharedRef<SWidget> Sheet(const FString& Heading, const FString& Note, TSharedRef<SWidget> In);
	TSharedRef<SWidget> Corner(bool bSkip);
	TSharedRef<SWidget> Curtain();
	/** Slides a board in when the scene changes, but not when the same board only changes its contents. */
	TSharedRef<SWidget> Enter(TSharedRef<SWidget> In, const FVector2D& From);
	bool bFresh = true;
	int32 BuiltMode = -1, BuiltRoom = -2;
	void FillResults();

	TWeakObjectPtr<ALLDirector> D;
	TSharedPtr<class SBox> Host, PanelHost;
	TSharedPtr<class SVerticalBox> ToastHost;
	TSharedPtr<class SScrollBox> Results;
	TSharedPtr<class SBox> InfoHost;
	FString LastKey, LastPanel, GuideStage = TEXT("preschool"), GuideFor, FindText, FindKind = TEXT("preschool"), LastToasts;
	FVector2D FilledAt = FVector2D::ZeroVector;  // where the list of nearest places was made
	int32 Chosen = INDEX_NONE;
	bool bDirty = false;
};
