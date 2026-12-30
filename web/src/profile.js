// Saved progress, and Kaki's picture of the player. It's the same loop the game teaches: every answer changes what Kaki believes,
// and that decides how strongly it hints and what it asks about next. Players can see it, correct it or switch it off.
// It all stays in this browser. Nothing is ever sent anywhere.
const KEY = 'lifelong-loop', { min, max } = Math;
export const RULES = [['privacy', 'Look at no more than you need'], ['human', 'A person decides'], ['feedback', 'Hints, not answers'], ['challenge', 'Just hard enough'], ['spacing', 'Come back to it later'], ['belonging', 'People first'], ['age', 'Right for this age'], ['fairness', 'Reach everyone'], ['honesty', "Say what you're not sure of"]];
export const ruleName = (r) => RULES.find(([k]) => k === r)?.[1] ?? r;

const fresh = () => ({ knows: 0.32, tries: 0, right: 0, since: 0, gap: 1, last: '' });
const start = () => ({
  version: 1, stages: {}, beliefs: Object.fromEntries(RULES.map(([k]) => [k, fresh()])), ticked: [], role: '', captainB: false, adapt: true, seenHelp: false, finale: false,
  learning: 0, hours: 0, wellbeing: 0, helped: 0, music: 0.7, effects: 0.9, text: 1, calm: matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false, steer: true, by: 'bus',   bikeCam: 0, bell: false, rode: 0, landings: 0, paths: [], quality: -1, least: 3,
});

export const profile = {
  data: start(),
  keep: true,

  load() {
    try {
      const d = JSON.parse(localStorage.getItem(KEY) ?? 'null');
      if (d?.version === 1) {
        const s = start();
        this.data = { ...s, ...d, beliefs: { ...s.beliefs, ...d.beliefs } };
      }
    } catch { /* private windows may refuse; the game still works, it just won't remember */ }
    return this;
  },
  save() {
    if (!this.keep) return;
    try { localStorage.setItem(KEY, JSON.stringify(this.data)); } catch { /* as above */ }
  },
  /** Start the journey again. Settings and the family checklist stay. */
  restart() {
    const { ticked, role, captainB, adapt, music, effects, text, calm, steer, by, bikeCam, rode, landings, paths, quality, least } = this.data;
    this.data = { ...start(), ticked, role, captainB, adapt, music, effects, text, calm, steer, by, bikeCam, rode, landings, paths, quality, least };
    this.save();
  },
  forget() { for (const [k] of RULES) this.data.beliefs[k] = fresh(); this.save(); },

  /** One answer about one idea. guess: the chance of getting it right by luck. */
  answer(rule, right, guess = 0.34, where = '') {
    const b = this.data.beliefs[rule];
    if (!b) return;
    const slip = 0.12, learn = 0.20, p = b.knows, post = right ? p * (1 - slip) / (p * (1 - slip) + (1 - p) * guess) : p * slip / (p * slip + (1 - p) * (1 - guess));
    b.knows = min(0.98, max(0.03, post + (1 - post) * learn));
    b.tries++;
    b.right += right ? 1 : 0;
    // Remembering after a gap earns a longer gap; forgetting brings it back sooner.
    b.gap = right ? min(b.gap * (b.since >= 1 ? 1.8 : 1.15), 6) : 1;
    b.since = 0;
    b.last = where;
  },
  nextStop() { for (const b of Object.values(this.data.beliefs)) { b.since++; if (b.since > b.gap) b.knows = max(0.08, b.knows * 0.94); } },
  /** 2: explain the idea first. 1: only point at it. 0: stay quiet. */
  hint(rule) {
    if (!this.data.adapt) return 1;
    const p = this.knows(rule);
    return p < 0.42 ? 2 : p < 0.74 ? 1 : 0;
  },
  knows(rule) { return this.data.beliefs[rule]?.knows ?? 0; },
  correct(rule, known) { const b = this.data.beliefs[rule]; if (b) { b.knows = known ? max(b.knows, 0.80) : min(b.knows, 0.30); this.save(); } },

  stage(id) { return (this.data.stages[id] ??= { visited: false, finished: false, ride: 0, stars: {} }); },
  starsFor(id) { return Object.values(this.data.stages[id]?.stars ?? {}).reduce((a, b) => a + b, 0); },
  totalStars() { return Object.entries(this.data.stages).reduce((n, [id, s]) => n + this.starsFor(id) + s.ride, 0); },
  get begun() { return Object.values(this.data.stages).some((s) => s.visited); },
};
