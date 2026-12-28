// The adaptive learning loop: sense, understand, act, check, adjust.
//
// A group of learners practises for ten weeks with an AI agent, beside an identical group without one. Nothing here is
// scripted: a design does well or badly because of what it does to practice, memory, energy, belonging and trust.
// It's the same model, with the same numbers, as LLLoopSim.cpp. docs/SIMULATION.md lists the studies behind them.
const { min, max, abs, exp, log, sqrt, cos, pow, PI, trunc } = Math;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), mix = (a, b, t) => a + (b - a) * t;

const GUESS = 0.22, SLIP = 0.09, LEARN = 0.09, SESSIONS = 5, IDEAS = 8;
const BaseLearn = 0.070, Lag = 0.62, Level = 0.44, Boost = 0.55, Keep = 1.8, ReachFrom = 0.10, ReachBy = 1.35;
const HelpStress = 0.026, HelpBelong = 0.024, HelpEnergy = 0.008, CalmBy = 0.0085, CalmEnergy = 0.003, BelongBy = 0.0080, Doubt = 0.044;
const Hard = 0.0022, Dull = 0.0008, Ease = 0.0006, TalksAWeek = 3.0, TalkHours = 0.6, TalkChecks = 1.0, TrustUp = 1.9, TrustDown = 1.05, SettledShare = 0.8;

export const WEEKS = 10;
export const EFFECTS = ['Info', 'Privacy', 'Learn', 'Mirage', 'Hours', 'Calm', 'Belong', 'Trust', 'Human', 'Fair'];
export const noEffect = () => Object.fromEntries(EFFECTS.map((k) => [k, 0]));
export const addEffect = (to, fx = {}) => { for (const k of EFFECTS) to[k] += fx[k] || 0; return to; };
export const freshDials = () => ({ challenge: 0.80, spacing: 0.35, checkIns: 1 });
export const seedOf = (text) => { let h = 2166136261; for (const c of text) h = Math.imul(h ^ c.codePointAt(0), 16777619); return (h >>> 0) & 0xffff; };

/** The same random numbers as Unreal's FRandomStream. */
class Dice {
  constructor(seed) { this.seed = seed | 0; }
  roll() { this.seed = (Math.imul(this.seed, 196314165) + 907633515) | 0; return (this.seed >>> 9) / 8388608; }
  bell() { const u = max(this.roll(), 1e-6), v = this.roll(); return sqrt(-2 * log(u)) * cos(2 * PI * v); }
}

const logistic = (x) => 1 / (1 + exp(-x));
/** Practice teaches most when it's hard enough to need effort and easy enough to succeed. */
const stretch = (s) => { const d = s - 0.79; return 0.62 + 0.46 * exp(-((d / (d < 0 ? 0.26 : 0.15)) ** 2)); };
const mean = (g, f) => (g.length ? g.reduce((s, p) => s + f(p), 0) / g.length : 0);
const mastery = (p) => p.knows.reduce((s, k) => s + k, 0) / IDEAS, believed = (p) => p.guess.reduce((s, k) => s + k, 0) / IDEAS;
export const wellbeing = (p) => (p.energy + p.belong + (1 - p.stress)) / 3;

export class Sim {
  begin(group, effect, dials, goal, seed) {
    Object.assign(this, { effect: { ...effect }, dials: { ...dials }, goal, load: group.workload, trust: 0.6, hoursNow: 0, hoursSum: 0, week: 0, groupMastery: 0 });
    this.lines = { with: [], without: [], believed: [], wellWith: [], wellWithout: [], trust: [] };
    this.dice = new Dice(seed);
    this.with = Array.from({ length: group.people }, () => {
      const D = this.dice, able = D.bell() * group.spread, p = { rate: exp(0.20 * able), knows: [], guess: [], half: [], seen: [], settled: [], success: 0.7, flagged: false, helped: false }, base = log(group.mastery / (1 - group.mastery));
      for (let k = 0; k < IDEAS; k++) {
        p.knows.push(logistic(base + 0.75 * able + 0.45 * D.bell() + (3.5 - k) * 0.32));
        p.guess.push(group.mastery);
        p.half.push(3.2);
        p.seen.push(2);
        // Most of what people knew before this term is settled. New learning is what fades.
        p.settled.push(max(0.12, p.knows[k] * SettledShare));
      }
      p.energy = clamp(group.energy + 0.11 * D.bell(), 0.15, 1);
      p.stress = clamp(group.stress - 0.05 * able + 0.12 * D.bell(), 0.05, 0.95);
      p.belong = clamp(group.belonging + 0.04 * able + 0.14 * D.bell(), 0.05, 0.98);
      p.start = mastery(p);
      return p;
    });
    this.without = structuredClone(this.with);
    this.twin = new Dice(seed + 77);
    this.dice = new Dice(seed + 77);
    this.record();
    return this;
  }

  get done() { return this.week >= WEEKS; }

  practise(p, agent, session) {
    const { effect: E, dials, week } = this, D = agent ? this.dice : this.twin;
    // An agent can only act on what it can see, and only for people who still use it.
    const reach = clamp((E.Info - ReachFrom) * ReachBy, 0.08, 1), uses = agent && D.roll() < clamp(this.trust * 1.45 * reach, 0.05, 1);
    let k = 0;
    if (uses) {
      // Understand: pick what to practise from what the agent believes.
      const review = D.roll() < dials.spacing;
      let best = -1e9;
      for (let i = 0; i < IDEAS; i++) {
        const hope = p.guess[i] * (1 - SLIP) + (1 - p.guess[i]) * GUESS, fit = -abs(hope - dials.challenge), due = min(p.seen[i] / p.half[i], 1.6);
        const score = (review ? due * 0.9 + (p.guess[i] > 0.45 ? 0.35 : 0) + 0.25 * fit : fit + 0.10 * due) + 0.05 * D.roll();
        if (score > best) { best = score; k = i; }
      }
    } else {
      // Everyone does the same page: the class moves on whether or not each person is ready.
      k = clamp(trunc((week + session / SESSIONS) * IDEAS / WEEKS), 0, IDEAS - 1);
    }
    const known = p.knows[k], real = known * (1 - SLIP) + (1 - known) * GUESS;
    // Act: set the level of the task, so that each person succeeds about as often as the dial asks.
    const task = uses ? real + (dials.challenge - real) * Level * reach : real, mirage = uses ? clamp(E.Mirage, 0, 0.9) : 0;
    const right = D.roll() < mix(real, 0.97, mirage);
    p.success = mix(p.success, mix(task, 0.97, mirage), 0.16);
    let gain = BaseLearn * p.rate * stretch(task) * (0.55 + 0.65 * p.energy) * (0.62 + 0.55 * p.belong) * (1.12 - 0.45 * p.stress * p.stress), lasting = 1;
    if (uses) {
      const own = mastery(p);
      // Mastery learning: whoever is behind the group gets more goes at it.
      gain *= 1 + Lag * reach * clamp((this.groupMastery - own) / 0.12, 0, 1);
      gain *= max(0.15, 1 + E.Learn * (E.Learn > 0 ? Boost : 1));
      if (own < 0.4) gain *= clamp(1 + E.Fair, 0.6, 1.35);
      // Being handed an answer isn't recalling it, so it hardly lasts.
      lasting = clamp(1 + Keep * E.Learn, 0.03, 1.25);
    }
    p.knows[k] += (1 - known) * min(gain, 0.6);
    // Coming back to something after a gap makes it last; repeating it the same day hardly does.
    p.half[k] = min(p.half[k] * (1 + (p.seen[k] >= 0.9 ? 0.42 : 0.05) * lasting), 40);
    p.seen[k] = 0;
    if (uses) {
      // Sense: the agent only sees right or wrong, and less clearly if it senses poorly.
      const saw = D.roll() < clamp(E.Info, 0.05, 1) ? right : D.roll() < 0.6, g = p.guess[k];
      const post = saw ? g * (1 - SLIP) / (g * (1 - SLIP) + (1 - g) * GUESS) : g * SLIP / (g * SLIP + (1 - g) * (1 - GUESS));
      p.guess[k] = clamp(post + (1 - post) * LEARN, 0.02, 0.985);
    }
    // Too hard for too long is stressful; so is being bored, a little.
    p.stress += task < 0.45 ? Hard : task > 0.93 ? Dull : -Ease;
  }

  endWeek(group, agent) {
    const { effect: E, dials, load } = this, D = agent ? this.dice : this.twin, use = agent ? clamp(this.trust * 1.45, 0.08, 1) : 0;
    // One adult can only have so many real conversations a week. Freed hours make room for more.
    let talks = TalksAWeek + (agent ? max(0, E.Hours * use) * TalkHours + dials.checkIns * TalkChecks : 0), errors = 0;
    for (const p of group) {
      for (let k = 0; k < IDEAS; k++) {
        p.seen[k] += 1;
        const floor = p.settled[k];
        p.knows[k] = floor + (p.knows[k] - floor) * pow(0.5, 1 / max(1, p.half[k] * (0.8 + 0.4 * p.energy)));
        p.guess[k] *= agent ? 0.985 : 1;
        errors += abs(p.guess[k] - p.knows[k]) / IDEAS;
      }
      const worry = p.stress > 0.62 || p.belong < 0.35 || p.success < 0.42;
      p.flagged = worry;
      p.helped = false;
      if (worry) {
        // Without an agent a teacher still notices, but later and less often.
        const notice = agent ? clamp(0.30 + E.Human * (0.35 + 0.65 * clamp(E.Info, 0, 1)) * use, 0.05, 0.95) : 0.30;
        if (talks >= 1 && D.roll() < notice) {
          talks -= 1;
          p.helped = true;
          p.stress -= HelpStress; p.belong += HelpBelong; p.energy += HelpEnergy;
        } else p.belong -= 0.010;
      }
      if (agent) {
        // Living with something you don't trust wears people down.
        const wary = max(0, 0.5 - this.trust) * Doubt;
        p.stress += wary;
        p.belong -= wary * 0.8;
      }
      p.stress += (0.50 * load - 0.47 - (p.energy - 0.6) * 0.10) * 0.10 - (agent ? E.Calm * use * CalmBy : 0) + 0.012 * D.bell();
      p.belong += (agent ? E.Belong * use * BelongBy : 0) + 0.008 * D.bell() - (p.success < 0.5 ? 0.012 : 0);
      p.energy += (0.68 - p.energy) * 0.12 - (p.stress - 0.45) * 0.08 - (load - 1) * 0.03 + (agent ? E.Calm * use * CalmEnergy : 0);
      p.stress = clamp(p.stress, 0.03, 0.97);
      p.belong = clamp(p.belong, 0.03, 0.98);
      p.energy = clamp(p.energy, 0.08, 0.98);
    }
    if (agent) {
      errors /= max(1, group.length);
      // Trust is slow to win and quicker to lose, and never quite reaches either end.
      const turn = E.Trust * 0.045 - max(0, E.Privacy) * 0.055 - max(0, errors - 0.20) * 0.11 + E.Human * 0.010;
      this.trust = clamp(this.trust + (turn > 0 ? turn * (1 - this.trust) * TrustUp : turn * this.trust * TrustDown), 0.03, 0.98);
      this.hoursNow = E.Hours * use - dials.checkIns * 0.45 + 0.45;
      this.hoursSum += this.hoursNow;
    }
  }

  record() {
    const L = this.lines;
    L.with.push(mean(this.with, mastery)); L.without.push(mean(this.without, mastery)); L.believed.push(mean(this.with, believed));
    L.wellWith.push(mean(this.with, wellbeing)); L.wellWithout.push(mean(this.without, wellbeing)); L.trust.push(this.trust);
  }

  step() {
    if (this.done) return;
    for (let s = 0; s < SESSIONS; s++) {
      this.groupMastery = mean(this.with, mastery);
      for (const p of this.with) this.practise(p, true, s);
      for (const p of this.without) this.practise(p, false, s);
    }
    this.endWeek(this.with, true);
    this.endWeek(this.without, false);
    this.week++;
    this.record();
  }

  adjust(dials, extra) {
    this.dials = { ...dials };
    addEffect(this.effect, extra);
    // Seeing someone listen and change something is itself worth a little trust.
    this.trust = min(0.98, this.trust + 0.04);
  }

  /** What a paper quiz, a chat and a clear head would find at the half-way point. */
  check() {
    const G = this.with, n = max(1, G.length), c = { coasting: 0, struggling: 0, stressed: 0, waiting: 0, forgetting: 0, trust: this.trust, mirage: this.lines.believed.at(-1) - this.lines.with.at(-1) };
    for (const p of G) {
      c.coasting += p.success > 0.90;
      c.struggling += p.success < 0.55;
      c.stressed += p.stress > 0.62;
      c.waiting += p.flagged && !p.helped;
      for (let k = 0; k < IDEAS; k++) c.forgetting += (p.seen[k] > p.half[k]) / (IDEAS * n);
    }
    const rank = [
      ['mirage', c.mirage > 0.12 ? 1.2 + c.mirage * 3 : 0], ['trust', c.trust < 0.45 ? 1.5 + (0.45 - c.trust) * 3 : 0], ['waiting', c.waiting / n > 0.15 ? 0.8 + c.waiting / n * 2 : 0],
      ['struggling', c.struggling / n > 0.20 ? 0.8 + c.struggling / n * 2 : 0], ['coasting', c.coasting / n > 0.3 ? 0.8 + c.coasting / n : 0], ['forgetting', c.forgetting > 0.22 ? 0.7 + c.forgetting : 0],
    ];
    c.worst = 'fine';
    let best = 0;
    for (const [k, v] of rank) if (v > best) { best = v; c.worst = k; }
    return c;
  }

  result() {
    // Lasting learning: what's left two quiet weeks later.
    const later = (p) => p.knows.reduce((s, k, i) => s + p.settled[i] + (k - p.settled[i]) * pow(0.5, 2 / max(1, p.half[i])), 0) / IDEAS;
    const { with: W, without: O, lines: L } = this, a = mean(W, later), b = mean(O, later), spread = O.reduce((s, p) => s + (later(p) - b) ** 2, 0);
    // As a test would see it: real differences between people, plus a test's own noise.
    const sd = sqrt(spread / max(1, O.length) + 0.0144), order = W.map((_, i) => i).sort((x, y) => W[x].start - W[y].start), q = max(1, trunc(W.length / 4));
    let low = 0, high = 0;
    for (let i = 0; i < q; i++) {
      const l = order[i], h = order[order.length - 1 - i];
      low += (later(W[l]) - later(O[l])) * 100 / q;
      high += (later(W[h]) - later(O[h])) * 100 / q;
    }
    const r = { points: (a - b) * 100, learning: (a - b) / sd, hours: this.hoursSum / max(1, this.week), wellbeing: (L.wellWith.at(-1) - L.wellWithout.at(-1)) * 100, trust: this.trust, gap: high - low };
    r.goal = this.goal === 'teaching' ? r.hours >= 1.5 && r.points > -0.5 : this.goal === 'wellbeing' ? r.wellbeing >= 2 : r.points >= 2.5;
    r.noHarm = r.points > -0.5 && r.wellbeing > -1 && r.hours > -1.6;
    r.together = r.trust >= 0.66 && r.gap < 3;
    r.stars = r.goal + r.noHarm + r.together;
    return r;
  }
}

/** What to change at the half-way check, for each kind of trouble. */
export function remedy(worst, sim, dials) {
  const x = noEffect(), E = sim.effect;
  if (worst === 'mirage') { x.Mirage = -E.Mirage * 0.85; x.Learn = E.Learn < 0 ? -E.Learn * 0.9 + 0.05 : 0.05; }
  else if (worst === 'trust') { x.Privacy = -E.Privacy * 0.85; x.Trust = 0.55 - min(0, E.Trust) * 0.6; x.Human = 0.15; }
  else if (worst === 'waiting') { x.Human = 0.3; dials.checkIns = min(3, dials.checkIns + 1); }
  else if (worst === 'struggling') { x.Fair = 0.12; dials.challenge = min(0.93, dials.challenge + 0.07); }
  else if (worst === 'coasting') dials.challenge = max(0.62, dials.challenge - 0.09);
  else if (worst === 'forgetting') dials.spacing = min(0.75, dials.spacing + 0.25);
  return x;
}
