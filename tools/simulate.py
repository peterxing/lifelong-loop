#!/usr/bin/env python3
"""Run the game's learning simulation from Python, to tune it and to write docs/SIMULATION.md.

    py tools\\simulate.py                 # every scene: best, tempting, timid and mixed designs
    py tools\\simulate.py --scene op-01   # one scene in detail

This is a line-by-line port of Source/LifelongLoop/Private/LLLoopSim.cpp using numpy, with every person
and every group simulated at once. The random draws differ, so results match on average, not exactly.
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
KEYS = ["Info", "Privacy", "Learn", "Mirage", "Hours", "Calm", "Belong", "Trust", "Human", "Fair"]
IDEAS, WEEKS, SESSIONS = 8, 10, 5
C = dict(BktGuess=0.22, BktSlip=0.09, BktLearn=0.09, BaseLearn=0.070, Lag=0.62, HelpStress=0.026, HelpBelong=0.024, HelpEnergy=0.008, Calm=0.0085, CalmEnergy=0.003, Belong=0.0080, Talks=3.0, TalkHours=0.6, TalkChecks=1.0,
         TrustUp=1.9, TrustDown=1.05, ReachFrom=0.10, ReachBy=1.35, Keep=1.8, Level=0.44, Doubt=0.044, Boost=0.55, Hard=0.0022, Dull=0.0008, Ease=0.0006, Settled=0.8)


def stretch(s):
    d = s - 0.79
    return 0.62 + 0.46 * np.exp(-np.square(d / np.where(d < 0, 0.26, 0.15)))


class Sim:
    """`runs` copies of one group, with the agent (a=1) and without (a=0), side by side."""

    def __init__(self, group, fx, dials, goal, runs=48, seed=1):
        self.rng = np.random.default_rng(seed)
        self.fx, self.d, self.goal, self.load = dict(fx), dict(dials), goal, group.get("workload", 1.0)
        n = group.get("people", 24)
        self.shape = (runs, n)
        g = self.rng.standard_normal
        able = g((runs, n)) * group.get("spread", 1.0)
        rate = np.exp(0.20 * able)
        m = group.get("mastery", 0.3)
        know = 1 / (1 + np.exp(-(np.log(m / (1 - m)) + 0.75 * able[..., None] + 0.45 * g((runs, n, IDEAS)) + (3.5 - np.arange(IDEAS)) * 0.32)))
        self.start = know.mean(-1)
        # Most of what people knew before this term is settled. New learning is what fades.
        self.settled = np.maximum(0.12, know * C["Settled"])
        two = lambda x: np.stack([x, x])  # [with, without]
        self.rate, self.know = two(rate), two(know)
        self.guess = np.full((2, runs, n, IDEAS), m)
        self.half, self.seen = np.full((2, runs, n, IDEAS), 3.2), np.full((2, runs, n, IDEAS), 2.0)
        self.energy = two(np.clip(group.get("energy", 0.66) + 0.11 * g((runs, n)), 0.15, 1))
        self.stress = two(np.clip(group.get("stress", 0.42) - 0.05 * able + 0.12 * g((runs, n)), 0.05, 0.95))
        self.belong = two(np.clip(group.get("belonging", 0.58) + 0.04 * able + 0.14 * g((runs, n)), 0.05, 0.98))
        self.success = np.full((2, runs, n), 0.7)
        self.trust, self.hours, self.week = np.full(runs, 0.6), np.zeros(runs), 0
        self.waiting = np.zeros(runs)

    def f(self, k):
        return self.fx.get(k, 0.0)

    def practise(self, s):
        R, N = self.shape
        u = self.rng.random
        uses = np.zeros((2, R, N), bool)
        # An agent can only act on what it can see, and only for people who still use it.
        reach = np.clip((self.f("Info") - C["ReachFrom"]) * C["ReachBy"], 0.08, 1)
        uses[0] = u((R, N)) < np.clip(self.trust * 1.45 * reach, 0.05, 1)[:, None]
        page = min(IDEAS - 1, int((self.week + s / SESSIONS) * IDEAS / WEEKS))
        k = np.full((2, R, N), page)
        review = u((R, N)) < self.d["Spacing"]
        hope = self.guess[0] * (1 - C["BktSlip"]) + (1 - self.guess[0]) * C["BktGuess"]
        fit = -np.abs(hope - self.d["Challenge"])
        due = np.minimum(self.seen[0] / self.half[0], 1.6)
        score = np.where(review[..., None], due * 0.9 + np.where(self.guess[0] > 0.45, 0.35, 0) + 0.25 * fit, fit + 0.10 * due) + 0.05 * u((R, N, IDEAS))
        k[0] = np.where(uses[0], score.argmax(-1), page)
        at = lambda a: np.take_along_axis(a, k[..., None], -1)[..., 0]
        put = lambda a, v: np.put_along_axis(a, k[..., None], v[..., None], -1)
        known = at(self.know)
        true = known * (1 - C["BktSlip"]) + (1 - known) * C["BktGuess"]
        # Act: set the level of the task, so that each person succeeds about as often as the dial asks.
        level = np.where(uses, true + (self.d["Challenge"] - true) * C["Level"] * reach, true)
        mir = np.where(uses, np.clip(self.f("Mirage"), 0, 0.9), 0)
        shown = level + (0.97 - level) * mir
        right = u((2, R, N)) < true + (0.97 - true) * mir
        self.success += (shown - self.success) * 0.16
        gain = C["BaseLearn"] * self.rate * stretch(level) * (0.55 + 0.65 * self.energy) * (0.62 + 0.55 * self.belong) * (1.12 - 0.45 * self.stress ** 2)
        own = self.know.mean(-1)
        behind = own < 0.4
        # Mastery learning: whoever is behind the group gets more goes at it.
        lag = 1 + C["Lag"] * reach * np.clip((own[0].mean(-1, keepdims=True) - own) / 0.12, 0, 1)
        teach = self.f("Learn") * (C["Boost"] if self.f("Learn") > 0 else 1)
        gain = np.where(uses, gain * lag * max(0.15, 1 + teach) * np.where(behind, np.clip(1 + self.f("Fair"), 0.6, 1.35), 1), gain)
        put(self.know, known + (1 - known) * np.minimum(gain, 0.6))
        # Being handed an answer isn't recalling it, so it hardly lasts.
        keep = np.where(uses, np.clip(1 + C["Keep"] * self.f("Learn"), 0.03, 1.25), 1)
        put(self.half, np.minimum(at(self.half) * (1 + np.where(at(self.seen) >= 0.9, 0.42, 0.05) * keep), 40))
        put(self.seen, np.zeros_like(known))
        saw = np.where(u((2, R, N)) < np.clip(self.f("Info"), 0.05, 1), right, u((2, R, N)) < 0.6)
        g = at(self.guess)
        s_, gs = C["BktSlip"], C["BktGuess"]
        post = np.where(saw, g * (1 - s_) / (g * (1 - s_) + (1 - g) * gs), g * s_ / (g * s_ + (1 - g) * (1 - gs)))
        put(self.guess, np.where(uses, np.clip(post + (1 - post) * C["BktLearn"], 0.02, 0.985), g))
        self.stress += np.where(level < 0.45, C["Hard"], np.where(level > 0.93, C["Dull"], -C["Ease"]))

    def end_week(self):
        R, N = self.shape
        g, u = self.rng.standard_normal, self.rng.random
        use = np.stack([np.clip(self.trust * 1.45, 0.08, 1), np.zeros(R)])
        talks = C["Talks"] + np.stack([np.maximum(0, self.f("Hours") * use[0]) * C["TalkHours"] + self.d["CheckIns"] * C["TalkChecks"], np.zeros(R)])
        self.seen += 1
        fl = self.settled
        self.know = fl + (self.know - fl) * 0.5 ** (1 / np.maximum(1, self.half * (0.8 + 0.4 * self.energy[..., None])))
        self.guess[0] *= 0.985
        err = np.abs(self.guess[0] - self.know[0]).mean((-1, -2))
        worry = (self.stress > 0.62) | (self.belong < 0.35) | (self.success < 0.42)
        info = np.clip(self.f("Info"), 0, 1)
        notice = np.stack([np.clip(0.30 + self.f("Human") * (0.35 + 0.65 * info) * use[0], 0.05, 0.95), np.full(R, 0.30)])[..., None]
        want = worry & (u((2, R, N)) < notice)
        helped = want & (np.cumsum(want, -1) <= np.floor(talks)[..., None])
        self.waiting = (worry & ~helped)[0].sum(-1)
        self.flagged, self.helped = worry, helped
        self.stress = self.stress - C["HelpStress"] * helped
        self.belong = self.belong + C["HelpBelong"] * helped - 0.010 * (worry & ~helped)
        self.energy = self.energy + C["HelpEnergy"] * helped
        # Living with something you don't trust wears people down.
        doubt = np.stack([np.maximum(0, 0.5 - self.trust), np.zeros(R)])[..., None] * C["Doubt"]
        self.stress, self.belong = self.stress + doubt, self.belong - doubt * 0.8
        calm = (self.f("Calm") * use)[..., None]
        bel = (self.f("Belong") * use)[..., None]
        self.stress = self.stress + (0.50 * self.load - 0.47 - (self.energy - 0.6) * 0.10) * 0.10 - calm * C["Calm"] + 0.012 * g((2, R, N))
        self.belong = self.belong + bel * C["Belong"] + 0.008 * g((2, R, N)) - np.where(self.success < 0.5, 0.012, 0)
        self.energy = self.energy + (0.68 - self.energy) * 0.12 - (self.stress - 0.45) * 0.08 - (self.load - 1) * 0.03 + calm * C["CalmEnergy"]
        self.stress, self.belong, self.energy = np.clip(self.stress, 0.03, 0.97), np.clip(self.belong, 0.03, 0.98), np.clip(self.energy, 0.08, 0.98)
        # Trust is slow to win and quicker to lose, and never quite reaches either end.
        d = self.f("Trust") * 0.045 - max(0, self.f("Privacy")) * 0.055 - np.maximum(0, err - 0.20) * 0.11 + self.f("Human") * 0.010
        self.trust = np.clip(self.trust + np.where(d > 0, d * (1 - self.trust) * C["TrustUp"], d * self.trust * C["TrustDown"]), 0.03, 0.98)
        self.hours += self.f("Hours") * use[0] - self.d["CheckIns"] * 0.45 + 0.45
        self.week += 1

    def step(self):
        for s in range(SESSIONS):
            self.practise(s)
        self.end_week()

    def well(self):
        return (self.energy + self.belong + 1 - self.stress).mean(-1) / 3

    def check(self):
        n = self.shape[1]
        coast, strug = (self.success[0] > 0.90).sum(-1), (self.success[0] < 0.55).sum(-1)
        wait = self.waiting
        forget = (self.seen[0] > self.half[0]).mean((-1, -2))
        mirage = self.guess[0].mean((-1, -2)) - self.know[0].mean((-1, -2))
        rank = np.stack([np.where(mirage > 0.12, 1.2 + mirage * 3, 0), np.where(self.trust < 0.45, 1.5 + (0.45 - self.trust) * 3, 0), np.where(wait / n > 0.15, 0.8 + wait / n * 2, 0), np.where(strug / n > 0.20, 0.8 + strug / n * 2, 0),
                         np.where(coast / n > 0.3, 0.8 + coast / n, 0), np.where(forget > 0.22, 0.7 + forget, 0), np.full(len(wait), 0.01)])
        return rank.argmax(0)

    def result(self):
        fl = self.settled
        later = (fl + (self.know - fl) * 0.5 ** (2 / np.maximum(1, self.half))).mean(-1)
        a, b = later.mean(-1)
        sd = np.sqrt(later[1].var(-1) + 0.12 ** 2)  # as a test would see it: real differences plus a test's own noise
        q = max(1, self.shape[1] // 4)
        # The quarter who started furthest behind against the quarter who started furthest ahead.
        order = np.argsort(self.start, -1)
        part = lambda i: np.take_along_axis(later[0] - later[1], i, -1).mean(-1) * 100
        r = dict(points=(a - b) * 100, sd=(a - b) / sd, hours=self.hours / self.week, well=(self.well()[0] - self.well()[1]) * 100, trust=self.trust, gap=part(order[..., -q:]) - part(order[..., :q]), low=part(order[..., :q]))
        goal = np.where(self.goal == "teaching", (r["hours"] >= 1.5) & (r["points"] > -0.5), np.where(self.goal == "wellbeing", r["well"] >= 2.0, r["points"] >= 2.5))
        safe = (r["points"] > -0.5) & (r["well"] > -1) & (r["hours"] > -1.6)
        both = (r["trust"] >= 0.66) & (r["gap"] < 3.0)
        r.update(goal=goal, safe=safe, both=both, stars=goal.astype(int) + safe + both)
        return r


WORST = ["mirage", "trust", "waiting", "struggling", "coasting", "forgetting", "fine"]
START = dict(Challenge=0.80, Spacing=0.35, CheckIns=1.0)


def play(o, picks, fix, runs=48, dials=None, seed=1):
    fx = {k: sum(o[s]["options"][p]["fx"].get(k, 0) for s, p in zip(("sense", "act", "hand"), picks)) for k in KEYS}
    s = Sim(o["group"], fx, dials or START, o["goal"], runs, seed)
    for _ in range(WEEKS // 2):
        s.step()
    w = s.check()
    if fix:
        # The same repairs as ALLDirector::AdjustLoop, applied for whichever finding is most common.
        k = WORST[np.bincount(w, minlength=7).argmax()]
        f = s.fx
        if k == "mirage":
            f["Learn"] = f.get("Learn", 0) + (-f["Learn"] * 0.9 + 0.05 if f.get("Learn", 0) < 0 else 0.05)
            f["Mirage"] = f.get("Mirage", 0) * 0.15
        elif k == "trust":
            f["Privacy"] = f.get("Privacy", 0) * 0.15
            f["Trust"] = f.get("Trust", 0) + 0.55 - min(0, f.get("Trust", 0)) * 0.6
            f["Human"] = f.get("Human", 0) + 0.15
        elif k == "waiting":
            f["Human"] = f.get("Human", 0) + 0.3
            s.d["CheckIns"] = min(3, s.d["CheckIns"] + 1)
        elif k == "struggling":
            f["Fair"] = f.get("Fair", 0) + 0.12
            s.d["Challenge"] = min(0.93, s.d["Challenge"] + 0.07)
        elif k == "coasting":
            s.d["Challenge"] = max(0.62, s.d["Challenge"] - 0.09)
        elif k == "forgetting":
            s.d["Spacing"] = min(0.75, s.d["Spacing"] + 0.25)
        s.trust = np.minimum(0.98, s.trust + 0.04)
    while s.week < WEEKS:
        s.step()
    r = s.result()
    r["worst"] = [WORST[i] for i in w]
    return r


def kinds(o):
    """Which option is good, tempting (does damage) and timid in each pick."""
    out = []
    for s in ("sense", "act", "hand"):
        q = o[s]["options"]
        good = next(i for i, x in enumerate(q) if x["good"])
        rest = [i for i in range(3) if i != good]
        harm = lambda i: -q[i]["fx"].get("Trust", 0) + q[i]["fx"].get("Privacy", 0) + q[i]["fx"].get("Mirage", 0) - q[i]["fx"].get("Learn", 0) - q[i]["fx"].get("Calm", 0) + abs(q[i]["fx"].get("Hours", 0)) * 0.05
        rest.sort(key=harm)
        out.append((good, rest[1], rest[0]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--runs", type=int, default=48)
    a = ap.parse_args()
    ops = json.load(open(ROOT / "Content" / "Data" / "opportunities.json", encoding="utf8"))
    tally = dict(good=[], goodfix=[], tempting=[], temptingfix=[], timid=[], mixed=[])
    print(f"{'scene':7}{'goal':10}|{'good':>41} |{'fixed':>6} |{'tempting':>41} |{'fixed':>6} |{'timid':>41} | mixed(1 wrong)  half-way")
    for o in ops:
        if a.scene and o["id"] != a.scene:
            continue
        k = kinds(o)
        cell = lambda r: f"{r['stars'].mean():4.1f}* {r['points'].mean():+5.1f}p {r['hours'].mean():+4.1f}h {r['well'].mean():+5.1f}w {r['trust'].mean() * 100:3.0f}% {r['sd'].mean():+4.2f}s g{r['gap'].mean():+4.1f}"
        g, gf = play(o, [x[0] for x in k], False, a.runs), play(o, [x[0] for x in k], True, a.runs)
        t, tf = play(o, [x[1] for x in k], False, a.runs), play(o, [x[1] for x in k], True, a.runs)
        m = play(o, [x[2] for x in k], False, a.runs)
        mix = [play(o, [k[j][c if j == i else 0] for j in range(3)], fx, max(8, a.runs // 3))["stars"].mean() for i, c in itertools.product(range(3), (1, 2)) for fx in (False, True)]
        for n, r in (("good", g), ("goodfix", gf), ("tempting", t), ("temptingfix", tf), ("timid", m)):
            tally[n].append(r["stars"].mean())
        tally["mixed"].append(np.mean(mix[::2]))
        tally.setdefault("mixedfix", []).append(np.mean(mix[1::2]))
        mix = mix[::2]
        common = lambda r: max(set(r["worst"]), key=r["worst"].count)
        print(f"{o['id']:7}{o['goal']:10}| {cell(g)} |{gf['stars'].mean():5.1f} | {cell(t)} |{tf['stars'].mean():5.1f} | {cell(m)} | {' '.join(f'{x:.1f}' for x in mix)}  {common(g)}/{common(t)}/{common(m)}")
        if a.scene:
            print({n: (float(np.mean(v)) if n != "worst" else None) for n, v in g.items()})
    print({n: round(float(np.mean(v)), 2) for n, v in tally.items()}, "| good scenes below 2.5:", sum(x < 2.5 for x in tally["good"]), "| tempting above 1.2:", sum(x > 1.2 for x in tally["tempting"]))


if __name__ == "__main__":
    main()
