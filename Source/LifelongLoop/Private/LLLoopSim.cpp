#include "LLLoopSim.h"

namespace
{
	// Bayesian Knowledge Tracing: chance of a lucky guess, a careless slip, and learning from one try.
	constexpr float BktGuess = 0.22f, BktSlip = 0.09f, BktLearn = 0.09f;
	constexpr int32 SessionsAWeek = 5;
	// How big each effect is. tools/simulate.py tunes these against the studies in docs/SIMULATION.md.
	constexpr float BaseLearn = 0.070f, Lag = 0.62f, Level = 0.44f, Boost = 0.55f, Keep = 1.8f, ReachFrom = 0.10f, ReachBy = 1.35f;
	constexpr float HelpStress = 0.026f, HelpBelong = 0.024f, HelpEnergy = 0.008f, CalmBy = 0.0085f, CalmEnergy = 0.003f, BelongBy = 0.0080f, Doubt = 0.044f;
	constexpr float Hard = 0.0022f, Dull = 0.0008f, Ease = 0.0006f, TalksAWeek = 3.0f, TalkHours = 0.6f, TalkChecks = 1.0f, TrustUp = 1.9f, TrustDown = 1.05f, SettledShare = 0.8f;

	float Gauss(FRandomStream& D)
	{
		const float U = FMath::Max(D.FRand(), 1e-6f), V = D.FRand();
		return FMath::Sqrt(-2.f * FMath::Loge(U)) * FMath::Cos(2.f * PI * V);
	}

	float Logistic(float X) { return 1.f / (1.f + FMath::Exp(-X)); }

	/** Practice teaches most when it's hard enough to need effort and easy enough to succeed. */
	float Stretch(float Success)
	{
		const float D = Success - 0.79f;
		return 0.62f + 0.46f * FMath::Exp(-FMath::Square(D / (D < 0 ? 0.26f : 0.15f)));
	}
}

float FLLPerson::Mastery() const
{
	float S = 0;
	for (float K : Knows)
	{
		S += K;
	}
	return S / Ideas;
}

float FLLPerson::Believed() const
{
	float S = 0;
	for (float K : Guess)
	{
		S += K;
	}
	return S / Ideas;
}

float FLLSim::Mean(const TArray<FLLPerson>& G, TFunctionRef<float(const FLLPerson&)> F)
{
	float S = 0;
	for (const FLLPerson& P : G)
	{
		S += F(P);
	}
	return G.Num() ? S / G.Num() : 0;
}

void FLLSim::Begin(const FLLGroup& Group, const FLLEffect& InEffect, const FLLDials& InDials, const FString& InGoal, int32 Seed)
{
	*this = FLLSim();
	Effect = InEffect;
	Dials = InDials;
	Goal = InGoal;
	Load = Group.Workload;
	Dice.Initialize(Seed);
	for (int32 I = 0; I < Group.People; ++I)
	{
		FLLPerson P;
		const float Able = Gauss(Dice) * Group.Spread;
		P.Rate = FMath::Exp(0.20f * Able);
		const float Base = FMath::Loge(Group.Mastery / (1 - Group.Mastery));
		for (int32 K = 0; K < FLLPerson::Ideas; ++K)
		{
			P.Knows[K] = Logistic(Base + 0.75f * Able + 0.45f * Gauss(Dice) + (3.5f - K) * 0.32f);
			P.Guess[K] = Group.Mastery;
			P.HalfLife[K] = 3.2f;
			P.Seen[K] = 2.f;
			// Most of what people knew before this term is settled. New learning is what fades.
			P.Settled[K] = FMath::Max(0.12f, P.Knows[K] * SettledShare);
		}
		P.Energy = FMath::Clamp(Group.Energy + 0.11f * Gauss(Dice), 0.15f, 1.f);
		P.Stress = FMath::Clamp(Group.Stress - 0.05f * Able + 0.12f * Gauss(Dice), 0.05f, 0.95f);
		P.Belong = FMath::Clamp(Group.Belonging + 0.04f * Able + 0.14f * Gauss(Dice), 0.05f, 0.98f);
		P.Start = P.Mastery();
		With.Add(P);
	}
	Without = With;
	TwinDice.Initialize(Seed + 77);
	Dice.Initialize(Seed + 77);
	Record();
}

void FLLSim::Practise(FLLPerson& P, bool bAgent, int32 Session)
{
	FRandomStream& D = bAgent ? Dice : TwinDice;
	// An agent can only act on what it can see, and only for people who still use it.
	const float Reach = FMath::Clamp((Effect.Info - ReachFrom) * ReachBy, 0.08f, 1.f);
	const bool bUses = bAgent && D.FRand() < FMath::Clamp(Trust * 1.45f * Reach, 0.05f, 1.f);
	int32 K;
	if (bUses)
	{
		// Understand: pick what to practise from what the agent believes.
		const bool bReview = D.FRand() < Dials.Spacing;
		float Best = -1e9f;
		K = 0;
		for (int32 I = 0; I < FLLPerson::Ideas; ++I)
		{
			const float Hope = P.Guess[I] * (1 - BktSlip) + (1 - P.Guess[I]) * BktGuess;
			const float Fit = -FMath::Abs(Hope - Dials.Challenge);
			const float Due = FMath::Min(P.Seen[I] / P.HalfLife[I], 1.6f);
			const float Score = (bReview ? Due * 0.9f + (P.Guess[I] > 0.45f ? 0.35f : 0.f) + 0.25f * Fit : Fit + 0.10f * Due) + 0.05f * D.FRand();
			if (Score > Best)
			{
				Best = Score;
				K = I;
			}
		}
	}
	else
	{
		// Everyone does the same page: the class moves on whether or not each person is ready.
		K = FMath::Clamp(int32((Week + Session / float(SessionsAWeek)) * FLLPerson::Ideas / float(Weeks)), 0, FLLPerson::Ideas - 1);
	}

	const float Known = P.Knows[K];
	const float True = Known * (1 - BktSlip) + (1 - Known) * BktGuess;
	// Act: set the level of the task, so that each person succeeds about as often as the dial asks.
	const float Task = bUses ? True + (Dials.Challenge - True) * Level * Reach : True;
	const float Mirage = bUses ? FMath::Clamp(Effect.Mirage, 0.f, 0.9f) : 0.f;
	const float Shown = FMath::Lerp(Task, 0.97f, Mirage);
	const bool bRight = D.FRand() < FMath::Lerp(True, 0.97f, Mirage);
	P.Success = FMath::Lerp(P.Success, Shown, 0.16f);

	float Gain = BaseLearn * P.Rate * Stretch(Task) * (0.55f + 0.65f * P.Energy) * (0.62f + 0.55f * P.Belong) * (1.12f - 0.45f * FMath::Square(P.Stress));
	float Lasting = 1;
	if (bUses)
	{
		const float Own = P.Mastery();
		// Mastery learning: whoever is behind the group gets more goes at it.
		Gain *= 1.f + Lag * Reach * FMath::Clamp((GroupMastery - Own) / 0.12f, 0.f, 1.f);
		Gain *= FMath::Max(0.15f, 1.f + Effect.Learn * (Effect.Learn > 0 ? Boost : 1.f));
		if (Own < 0.4f)
		{
			Gain *= FMath::Clamp(1.f + Effect.Fair, 0.6f, 1.35f);
		}
		// Being handed an answer isn't recalling it, so it hardly lasts.
		Lasting = FMath::Clamp(1.f + Keep * Effect.Learn, 0.03f, 1.25f);
	}
	P.Knows[K] += (1 - Known) * FMath::Min(Gain, 0.6f);

	// Coming back to something after a gap makes it last; repeating it the same day hardly does.
	P.HalfLife[K] = FMath::Min(P.HalfLife[K] * (1.f + (P.Seen[K] >= 0.9f ? 0.42f : 0.05f) * Lasting), 40.f);
	P.Seen[K] = 0;

	if (bUses)
	{
		// Sense: the agent only sees right or wrong, and less clearly if it senses poorly.
		const bool bSaw = D.FRand() < FMath::Clamp(Effect.Info, 0.05f, 1.f) ? bRight : D.FRand() < 0.6f;
		const float G = P.Guess[K];
		const float Post = bSaw ? G * (1 - BktSlip) / (G * (1 - BktSlip) + (1 - G) * BktGuess) : G * BktSlip / (G * BktSlip + (1 - G) * (1 - BktGuess));
		P.Guess[K] = FMath::Clamp(Post + (1 - Post) * BktLearn, 0.02f, 0.985f);
	}
	// Too hard for too long is stressful; so is being bored, a little.
	P.Stress += Task < 0.45f ? Hard : Task > 0.93f ? Dull : -Ease;
}

void FLLSim::EndWeek(TArray<FLLPerson>& Group, bool bAgent)
{
	FRandomStream& D = bAgent ? Dice : TwinDice;
	const float Use = bAgent ? FMath::Clamp(Trust * 1.45f, 0.08f, 1.f) : 0.f;
	// One adult can only have so many real conversations a week. Freed hours make room for more.
	float Talks = TalksAWeek + (bAgent ? FMath::Max(0.f, Effect.Hours * Use) * TalkHours + Dials.CheckIns * TalkChecks : 0.f);
	int32 Waiting = 0;
	float Errors = 0;
	for (FLLPerson& P : Group)
	{
		for (int32 K = 0; K < FLLPerson::Ideas; ++K)
		{
			P.Seen[K] += 1;
			const float Floor = P.Settled[K];
			P.Knows[K] = Floor + (P.Knows[K] - Floor) * FMath::Pow(0.5f, 1.f / FMath::Max(1.f, P.HalfLife[K] * (0.8f + 0.4f * P.Energy)));
			P.Guess[K] *= bAgent ? 0.985f : 1.f;
			Errors += FMath::Abs(P.Guess[K] - P.Knows[K]) / FLLPerson::Ideas;
		}
		const bool bWorry = P.Stress > 0.62f || P.Belong < 0.35f || P.Success < 0.42f;
		P.bFlagged = bWorry;
		P.bHelped = false;
		if (bWorry)
		{
			// Without an agent a teacher still notices, but later and less often.
			const float Notice = bAgent ? FMath::Clamp(0.30f + Effect.Human * (0.35f + 0.65f * FMath::Clamp(Effect.Info, 0.f, 1.f)) * Use, 0.05f, 0.95f) : 0.30f;
			if (Talks >= 1 && D.FRand() < Notice)
			{
				Talks -= 1;
				P.bHelped = true;
				P.Stress -= HelpStress;
				P.Belong += HelpBelong;
				P.Energy += HelpEnergy;
			}
			else
			{
				++Waiting;
				P.Belong -= 0.010f;
			}
		}
		if (bAgent)
		{
			// Living with something you don't trust wears people down.
			const float Wary = FMath::Max(0.f, 0.5f - Trust) * Doubt;
			P.Stress += Wary;
			P.Belong -= Wary * 0.8f;
		}
		P.Stress += (0.50f * Load - 0.47f - (P.Energy - 0.6f) * 0.10f) * 0.10f - (bAgent ? Effect.Calm * Use * CalmBy : 0.f) + 0.012f * Gauss(D);
		P.Belong += (bAgent ? Effect.Belong * Use * BelongBy : 0.f) + 0.008f * Gauss(D) - (P.Success < 0.5f ? 0.012f : 0.f);
		P.Energy += (0.68f - P.Energy) * 0.12f - (P.Stress - 0.45f) * 0.08f - (Load - 1.f) * 0.03f + (bAgent ? Effect.Calm * Use * CalmEnergy : 0.f);
		P.Stress = FMath::Clamp(P.Stress, 0.03f, 0.97f);
		P.Belong = FMath::Clamp(P.Belong, 0.03f, 0.98f);
		P.Energy = FMath::Clamp(P.Energy, 0.08f, 0.98f);
	}
	if (bAgent)
	{
		WaitingNow = Waiting;
		Errors /= FMath::Max(1, Group.Num());
		// Trust is slow to win and quicker to lose, and never quite reaches either end.
		const float Turn = Effect.Trust * 0.045f - FMath::Max(0.f, Effect.Privacy) * 0.055f - FMath::Max(0.f, Errors - 0.20f) * 0.11f + Effect.Human * 0.010f;
		Trust += Turn > 0 ? Turn * (1 - Trust) * TrustUp : Turn * Trust * TrustDown;
		Trust = FMath::Clamp(Trust, 0.03f, 0.98f);
		HoursNow = Effect.Hours * Use - Dials.CheckIns * 0.45f + 0.45f;
		HoursSum += HoursNow;
	}
}

void FLLSim::Record()
{
	MasteryWith.Add(Mean(With, [](const FLLPerson& P) { return P.Mastery(); }));
	MasteryWithout.Add(Mean(Without, [](const FLLPerson& P) { return P.Mastery(); }));
	BelievedLine.Add(Mean(With, [](const FLLPerson& P) { return P.Believed(); }));
	WellWith.Add(Mean(With, [](const FLLPerson& P) { return P.Wellbeing(); }));
	WellWithout.Add(Mean(Without, [](const FLLPerson& P) { return P.Wellbeing(); }));
	TrustLine.Add(Trust);
}

void FLLSim::Step()
{
	if (Done())
	{
		return;
	}
	for (int32 S = 0; S < SessionsAWeek; ++S)
	{
		GroupMastery = Mean(With, [](const FLLPerson& P) { return P.Mastery(); });
		for (FLLPerson& P : With)
		{
			Practise(P, true, S);
		}
		for (FLLPerson& P : Without)
		{
			Practise(P, false, S);
		}
	}
	EndWeek(With, true);
	EndWeek(Without, false);
	++Week;
	Record();
}

void FLLSim::Adjust(const FLLDials& NewDials, const FLLEffect& Extra)
{
	Dials = NewDials;
	Effect += Extra;
	// Seeing someone listen and change something is itself worth a little trust.
	Trust = FMath::Min(0.98f, Trust + 0.04f);
}

FLLCheck FLLSim::Check() const
{
	FLLCheck C;
	for (const FLLPerson& P : With)
	{
		C.Coasting += P.Success > 0.90f;
		C.Struggling += P.Success < 0.55f;
		C.Stressed += P.Stress > 0.62f;
		C.Waiting += P.bFlagged && !P.bHelped;
		for (int32 K = 0; K < FLLPerson::Ideas; ++K)
		{
			C.Forgetting += (P.Seen[K] > P.HalfLife[K] ? 1.f : 0.f) / (FLLPerson::Ideas * With.Num());
		}
	}
	C.Trust = Trust;
	C.Mirage = BelievedLine.Last() - MasteryWith.Last();
	const float N = FMath::Max(1, With.Num());
	const TPair<float, const TCHAR*> Rank[] = {
		{C.Mirage > 0.12f ? 1.2f + C.Mirage * 3 : 0.f, TEXT("mirage")}, {C.Trust < 0.45f ? 1.5f + (0.45f - C.Trust) * 3 : 0.f, TEXT("trust")}, 		{C.Waiting / N > 0.15f ? 0.8f + C.Waiting / N * 2 : 0.f, TEXT("waiting")},
				{C.Struggling / N > 0.20f ? 0.8f + C.Struggling / N * 2 : 0.f, TEXT("struggling")}, {C.Coasting / N > 0.3f ? 0.8f + C.Coasting / N : 0.f, TEXT("coasting")}, {C.Forgetting > 0.22f ? 0.7f + C.Forgetting : 0.f, TEXT("forgetting")}};
	float Best = 0;
	C.Worst = TEXT("fine");
	for (const auto& R : Rank)
	{
		if (R.Key > Best)
		{
			Best = R.Key;
			C.Worst = R.Value;
		}
	}
	return C;
}

FLLResult FLLSim::Result() const
{
	FLLResult R;
	// Lasting learning: what's left two quiet weeks later.
	auto Later = [](const FLLPerson& P)
	{
		float S = 0;
		for (int32 K = 0; K < FLLPerson::Ideas; ++K)
		{
			S += P.Settled[K] + (P.Knows[K] - P.Settled[K]) * FMath::Pow(0.5f, 2.f / FMath::Max(1.f, P.HalfLife[K]));
		}
		return S / FLLPerson::Ideas;
	};
	const float A = Mean(With, Later), B = Mean(Without, Later);
	float Var = 0;
	for (const FLLPerson& P : Without)
	{
		Var += FMath::Square(Later(P) - B);
	}
	// As a test would see it: real differences between people, plus a test's own noise.
	const float SD = FMath::Sqrt(Var / FMath::Max(1, Without.Num()) + 0.0144f);
	R.Points = (A - B) * 100;
	R.Learning = (A - B) / SD;
	R.Hours = HoursSum / FMath::Max(1, Week);
	R.Wellbeing = (WellWith.Last() - WellWithout.Last()) * 100;
	R.Trust = Trust;
	// How much more the quarter who started ahead gained than the quarter who started behind.
	TArray<int32> Order;
	for (int32 I = 0; I < With.Num(); ++I)
	{
		Order.Add(I);
	}
	Order.Sort([&](int32 X, int32 Y) { return With[X].Start < With[Y].Start; });
	const int32 Q = FMath::Max(1, With.Num() / 4);
	float Low = 0, High = 0;
	for (int32 I = 0; I < Q; ++I)
	{
		const int32 L = Order[I], H = Order[Order.Num() - 1 - I];
		Low += (Later(With[L]) - Later(Without[L])) * 100 / Q;
		High += (Later(With[H]) - Later(Without[H])) * 100 / Q;
	}
	R.Gap = High - Low;
	R.bGoal = Goal == TEXT("teaching") ? R.Hours >= 1.5f && R.Points > -0.5f : Goal == TEXT("wellbeing") ? R.Wellbeing >= 2.0f : R.Points >= 2.5f;
	R.bNoHarm = R.Points > -0.5f && R.Wellbeing > -1.0f && R.Hours > -1.6f;
	R.bTogether = R.Trust >= 0.66f && R.Gap < 3.0f;
	R.Stars = (R.bGoal ? 1 : 0) + (R.bNoHarm ? 1 : 0) + (R.bTogether ? 1 : 0);
	return R;
}
