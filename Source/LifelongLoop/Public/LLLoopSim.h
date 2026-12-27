#pragma once

#include "CoreMinimal.h"

/**
 * The adaptive learning loop: sense, understand, act, check, adjust.
 *
 * A group of learners practises for ten weeks with an AI agent, beside an identical group without
 * one. Nothing here is scripted: a design does well or badly because of what it does to practice,
 * memory, energy, belonging and trust. docs/SIMULATION.md lists the studies behind the numbers.
 */

/** What one design choice does. Options in Content/Data/stages.json fill these in. */
struct FLLEffect
{
	float Info = 0;     // how truly the agent sees what each person knows (adds to 0..1)
	float Privacy = 0;  // how much it watches beyond what it needs
	float Learn = 0;    // change to how much each practice teaches
	float Mirage = 0;   // makes practice look better than it is
	float Hours = 0;    // hours a week it gives back to the person in charge
	float Calm = 0;     // eases stress each week (or adds it, below 0)
	float Belong = 0;   // builds or erodes belonging each week
	float Trust = 0;    // weekly drift in trust
	float Human = 0;    // share of worrying signs that reach a person who acts
	float Fair = 0;     // reaches people who are behind as well as those ahead

	FLLEffect& operator+=(const FLLEffect& O)
	{
		Info += O.Info; Privacy += O.Privacy; Learn += O.Learn; Mirage += O.Mirage; Hours += O.Hours;
		Calm += O.Calm; Belong += O.Belong; Trust += O.Trust; Human += O.Human; Fair += O.Fair;
		return *this;
	}
};

/** The dials a player can turn, before the start and at the half-way check. */
struct FLLDials
{
	float Challenge = 0.80f;  // success rate the agent aims for in practice
	float Spacing = 0.35f;    // share of practice that revisits older ideas
	float CheckIns = 1.0f;    // conversations a week with a person, for those who need one
};

/** Where a group starts from. */
struct FLLGroup
{
	int32 People = 24;
	float Mastery = 0.30f;
	float Spread = 1.0f;
	float Stress = 0.42f;
	float Belonging = 0.58f;
	float Energy = 0.66f;
	float Workload = 1.0f;
};

struct LIFELONGLOOP_API FLLPerson
{
	static constexpr int32 Ideas = 8;
	float Rate = 1;
	float Knows[Ideas] = {};     // the truth
	float Guess[Ideas] = {};     // what the agent believes
	float HalfLife[Ideas] = {};  // weeks until half of what was gained fades
	float Settled[Ideas] = {};   // what they knew for good before this term
	float Seen[Ideas] = {};      // weeks since last practised
	float Energy = 0.7f, Stress = 0.4f, Belong = 0.6f;
	float Start = 0;             // how much they knew at the beginning
	float Success = 0.7f;        // recent practice success
	bool bFlagged = false, bHelped = false;

	float Mastery() const;
	float Believed() const;
	float Wellbeing() const { return (Energy + Belong + (1 - Stress)) / 3.f; }
};

/** What a paper quiz, a chat and a clear head would find at the half-way point. */
struct FLLCheck
{
	int32 Coasting = 0, Struggling = 0, Waiting = 0, Stressed = 0;
	float Mirage = 0;  // how far the dashboard is above the truth
	float Trust = 0;
	float Forgetting = 0;
	FString Worst;     // the most useful thing to look at: mirage, trust, struggling, coasting, waiting, forgetting, fine
};

struct FLLResult
{
	float Learning = 0;   // change in lasting mastery against no agent, in standard deviations
	float Points = 0;     // the same, in percentage points
	float Hours = 0;      // hours a week given back
	float Wellbeing = 0;  // change against no agent, in points out of 100
	float Trust = 0;      // 0..1 at the end
	float Gap = 0;        // change in the gap between the top and bottom quarter (below 0 = narrower)
	int32 Stars = 0;
	bool bGoal = false, bNoHarm = false, bTogether = false;
};

/** Runs one group with the agent and its twin without. */
class LIFELONGLOOP_API FLLSim
{
public:
	static constexpr int32 Weeks = 10;

	/** Goal: "learning", "teaching" or "wellbeing". */
	void Begin(const FLLGroup& Group, const FLLEffect& Effect, const FLLDials& Dials, const FString& Goal, int32 Seed);
	void Step();
	bool Done() const { return Week >= Weeks; }
	void Adjust(const FLLDials& NewDials, const FLLEffect& Extra);
	FLLCheck Check() const;
	FLLResult Result() const;

	TArray<FLLPerson> With, Without;
	/** One entry a week, starting with week 0. */
	TArray<float> MasteryWith, MasteryWithout, BelievedLine, WellWith, WellWithout, TrustLine;
	FLLDials Dials;
	FLLEffect Effect;
	float Trust = 0.6f;
	float HoursNow = 0;
	int32 Week = 0;

private:
	void Practise(FLLPerson& P, bool bAgent, int32 Session);
	void EndWeek(TArray<FLLPerson>& Group, bool bAgent);
	void Record();
	static float Mean(const TArray<FLLPerson>& G, TFunctionRef<float(const FLLPerson&)> F);

	FString Goal;
	FRandomStream Dice, TwinDice;
	float Load = 1;
	float GroupMastery = 0;
	float HoursSum = 0;
	int32 WaitingNow = 0;
};
