// Where every plane at Changi is at any moment: coming in, driving to its stand, being pushed back, taking off. It's all worked out from
// the clock, like the trains, so nothing has to be kept in step. No drawing here: web/tools/flights.mjs uses it too, to choose times when
// no two planes get in each other's way.

const { hypot, min, max, abs, sqrt, atan2, sin, cos, tan, exp, log, ceil, PI } = Math;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
export const mod = (v, n) => ((v % n) + n) % n, RAD = PI / 180;

export const EVERY = 120;                          // a landing every two minutes, on one runway and then the other
export const AIM = 400, TOUCH = 540;               // metres past the start of the runway: where the way down points, and where the wheels meet it
export const SLOPE = tan(3 * RAD);
const SEEN = 185, GONE = 165;                      // how long before landing a plane appears, and how long after it starts to roll it's gone

// How big each kind is, from the main wheels (metres), and how it flies: metres a second over the fence and at take-off, how fast it gathers speed, how steeply it climbs (degrees).
export const KINDS = {
  Twin: { base: 12.5, nose: 17.5, tail: 20.2, half: 18, tip: -5, app: 68, up: 73, gain: 2.2, climb: 7.6 },
  Wide: { base: 26, nose: 32, tail: 34, half: 32, tip: -10, app: 71, up: 78, gain: 2.0, climb: 6.6 },
  Deck: { base: 31, nose: 36.4, tail: 36.4, half: 39.5, tip: -13, app: 70, up: 78, gain: 1.9, climb: 6.2 },
};

/** Takes the real sizes from the models (planes.json), so that the wheels stand where they're drawn. */
export function measure(shapes) {
  for (const [k, s] of Object.entries(shapes)) if (KINDS[k]) Object.assign(KINDS[k], { base: s.wheel_n[2], nose: s.nose[2], tail: -s.tail[2], half: s.span / 2, tip: s.lights.left[2] });
}

/** How high above the runway a plane is on its way down, x metres before the place it's aiming at. It flattens out just above the ground. */
const drop = (x) => 2.4 * log(1 + exp(min(x * SLOPE / 2.4, 300)));
export const glide = (x) => (x > 2000 ? x * SLOPE : max(0, drop(x) - drop(AIM - TOUCH)));

/** A way along the ground, and how fast it's driven: every few metres, when you're there, and which way the plane points. */
export class Drive {
  /** p: where the nose wheel goes (or the main wheels, going backwards). v0, v1: speed at each end. cap(s, left): the most it may do there. brake(s): how hard it slows down. */
  constructor(p, { base = 0, back = false, v0 = 0, v1 = 0, cap = () => 11, gain = 0.55, brake = () => 0.5, side = 0.9, step = 4 } = {}) {
    const run = [0];
    for (let i = 1; i < p.length; i++) run.push(run[i - 1] + hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    const long = this.long = run.at(-1), n = this.n = max(2, ceil(long / step)), ds = this.ds = long / n;
    const x = this.x = new Float64Array(n + 1), y = this.y = new Float64Array(n + 1), v = this.v = new Float64Array(n + 1), t = this.t = new Float64Array(n + 1), a = this.a = new Float64Array(n + 1);
    for (let i = 0, k = 0; i <= n; i++) {
      const s = i * ds;
      while (k < p.length - 2 && run[k + 1] < s) k++;
      const f = clamp((s - run[k]) / (run[k + 1] - run[k] || 1), 0, 1);
      x[i] = p[k][0] + (p[k + 1][0] - p[k][0]) * f; y[i] = p[k][1] + (p[k + 1][1] - p[k][1]) * f;
    }
    const w = max(1, Math.round(12 / ds)), way = (i, j) => atan2(y[j] - y[i], x[j] - x[i]), turn = (b, c) => { let d = c - b; while (d > PI) d -= 2 * PI; while (d < -PI) d += 2 * PI; return d; };
    for (let i = 0; i <= n; i++) {
      const i0 = max(0, i - w), i1 = min(n, i + w), bend = i0 < i && i < i1 ? abs(turn(way(i0, i), way(i, i1))) / (w * ds) : 0;
      v[i] = min(cap(i * ds, long - i * ds), max(3.5, sqrt(side / max(bend, 1e-6))));
    }
    v[0] = min(v[0], max(v0, 0)); v[n] = min(v[n], max(v1, 0));
    if (v0 > 0) v[0] = v0;
    for (let i = 1; i <= n; i++) v[i] = min(v[i], sqrt(v[i - 1] ** 2 + 2 * gain * ds));
    for (let i = n - 1; i >= 0; i--) v[i] = min(v[i], sqrt(v[i + 1] ** 2 + 2 * brake(i * ds) * ds));
    for (let i = 1; i <= n; i++) t[i] = t[i - 1] + 2 * ds / max(0.4, v[i] + v[i - 1]);
    this.time = t[n];
    // Which way it points. Going forwards the main wheels are dragged along behind the nose wheel. Going backwards they lead.
    this.base = base; this.back = back;
    let h = way(0, 1), mx = x[0] - base * cos(h), my = y[0] - base * sin(h), was = back ? h + PI : h;
    a[0] = was;
    for (let i = 1; i <= n; i++) {
      if (back) h = way(max(0, i - 1), min(n, i + 1)) + PI;
      else { h = atan2(y[i] - my, x[i] - mx); mx = x[i] - base * cos(h); my = y[i] - base * sin(h); }
      a[i] = was += turn(was, h);
    }
  }

  /** Where the main wheels are after so many seconds. */
  at(sec, o = {}) {
    const { n, ds, x, y, v, t, a, base, back } = this;
    let i = 0, u = 0, now = v[0];
    if (sec >= this.time) { i = n - 1; u = 1; now = v[n]; }
    else if (sec > 0) {
      let lo = 0, hi = n;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (t[m] <= sec) lo = m; else hi = m; }
      i = lo;
      const T = t[i + 1] - t[i], q = sec - t[i], gain = (v[i + 1] - v[i]) / T;
      now = v[i] + gain * q;
      u = clamp((v[i] * q + gain * q * q / 2) / ds, 0, 1);
    }
    o.a = a[i] + (a[i + 1] - a[i]) * u; o.s = (i + u) * ds; o.v = now;
    o.bend = (a[i + 1] - a[i]) / ds;
    o.x = x[i] + (x[i + 1] - x[i]) * u - (back ? 0 : base * cos(o.a)); o.y = y[i] + (y[i + 1] - y[i]) * u - (back ? 0 : base * sin(o.a));
    return o;
  }

  /** How long it takes to get to a place along the way. */
  when(s) { const i = clamp(Math.floor(s / this.ds), 0, this.n - 1), u = clamp(s / this.ds - i, 0, 1); return this.t[i] + (this.t[i + 1] - this.t[i]) * u; }
}

/** Splits a line of points where it first comes this near a runway's middle line. */
function split(p, end, near) {
  const off = ([x, y]) => abs((y - end.y) * end.dir[0] - (x - end.x) * end.dir[1]);
  let k = p.length - 1;
  while (k > 0 && off(p[k - 1]) < near) k--;
  if (k === 0) return [p.slice(0, 2), p.slice(1)];
  const a = p[k - 1], b = p[k], f = clamp((off(a) - near) / (off(a) - off(b) || 1), 0, 1), q = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
  return [[...p.slice(0, k), q], [q, ...p.slice(k)]];
}

/** One plane that comes and goes again. Times are in seconds: land is when its wheels touch, push when it leaves its stand, and roll when it starts to take off. */
export class Flight {
  constructor({ stand, kind, into, push, away, landing, leaving, high = () => 0 }) {
    const K = this.K = KINDS[kind], L = this.landing = landing, V = this.leaving = leaving;
    Object.assign(this, { stand, kind, high, land: 0, push: 0, roll: 0 });
    const on = (e, s) => [e.x + e.dir[0] * s, e.y + e.dir[1] * s], far = (p, e) => (p[0] - e.x) * e.dir[0] + (p[1] - e.y) * e.dir[1], off = (p, e) => abs((p[1] - e.y) * e.dir[0] - (p[0] - e.x) * e.dir[1]);
    // in: along the runway until the turn-off, then to the stand
    const first = TOUCH + K.base, way = [on(L, first), ...into.filter((p, i) => i > 0 && (off(p, L) > 6 || far(p, L) > first + 40))];
    let turn = 0;
    for (let i = 1, s = 0; i < way.length; i++) { s += hypot(way[i][0] - way[i - 1][0], way[i][1] - way[i - 1][1]); if (off(way[i], L) < 6) turn = s; }
    this.turn = turn;
    const quick = (s) => sqrt(max(0, K.app ** 2 - 2 * 1.9 * max(0, s - 70)));
    this.in = new Drive(way, { base: K.base, v0: K.app, cap: (s, left) => (s < turn ? max(quick(s), 26) : s < turn + 170 ? 20 : left < 45 ? 3 : left < 160 ? 6 : left < 420 ? 9 : 12), brake: (s) => (s < turn + 170 ? 2.1 : 0.42), gain: 0.4, side: 1.0 });
    this.out = new Drive(push, { back: true, cap: () => 1.9, gain: 0.22, brake: () => 0.25 });
    const [a, b] = split(away, V, 92);
    this.off = new Drive(a, { base: K.base, cap: (s, left) => (s < 260 ? 8 : 12), gain: 0.4 });
    const last = far(b.at(-1), V);
    this.line = new Drive([...b, on(V, last + 45), on(V, last + 90)], { base: K.base, cap: () => 8, gain: 0.45, brake: () => 0.45 });
    // The nose wheel starts off already a wheelbase along both.
    this.skip = { out: this.out.when(K.base), off: this.off.when(K.base), line: this.line.when(0) };
    const e = this.line.at(1e9);
    this.start = far([e.x, e.y], V);
    this.head = { land: atan2(L.dir[1], L.dir[0]), leave: atan2(V.dir[1], V.dir[0]) };
    this.touch = on(L, TOUCH);
  }

  /** How long each part takes. */
  get takes() { return { in: this.in.time, out: this.out.time - this.skip.out, off: this.off.time - this.skip.off, line: this.line.time }; }

  /** What the plane is doing at a moment, or null if it's nowhere near. */
  at(now, cycle, o = {}) {
    const { K, takes: T } = this, t = mod(now - this.land + SEEN, cycle) - SEEN, push = mod(this.push - this.land, cycle), roll = mod(this.roll - this.land, cycle);
    Object.assign(o, { h: 0, pitch: 0, bank: 0, gear: 1, flap: 1, spoil: 0, rev: 0, bend: 0, thrust: 0.1, t });
    if (t < 0) return this.coming(-t, o);
    if (t < T.in) {
      this.in.at(t, o);
      const nose = 5.2 * (1 - smooth((t - 1.4) / 3.6));
      o.phase = o.s < this.turn ? 'land' : 'taxi';
      o.spoil = smooth((t - 0.5) / 1.2) * (1 - smooth((o.s - this.turn - 60) / 80)); o.rev = smooth((t - 1.6) / 1.6) * (1 - smooth((32 - o.v) / 8 + 0.5)); o.flap = 1 - smooth((o.s - this.turn - 40) / 260); o.thrust = o.rev > 0.05 ? 0.35 + 0.5 * o.rev : 0.16;
      return this.stood(o, nose);
    }
    if (t < push) { this.in.at(1e9, o); o.phase = 'gate'; o.flap = 0; o.thrust = 0; o.left = push - t; o.since = t - T.in; return this.stood(o); }
    const p = t - push, wait = 26;
    if (p < T.out) { this.out.at(p + this.skip.out, o); o.phase = 'push'; o.flap = 0; o.thrust = 0.05; o.v = -o.v; return this.stood(o); }
    if (p < T.out + wait) { this.out.at(1e9, o); o.v = 0; o.phase = 'start'; o.flap = smooth((p - T.out) / 12) * 0.5; o.thrust = 0.12; return this.stood(o); }
    const q = p - T.out - wait, up = roll - t;
    o.flap = 0.5;
    if (q < T.off) { this.off.at(q + this.skip.off, o); o.phase = 'out'; o.thrust = 0.2; return this.stood(o); }
    if (up > T.line + 4) { this.off.at(1e9, o); o.v = 0; o.phase = 'hold'; o.left = up; return this.stood(o); }
    if (up > 0) { this.line.at(T.line + 4 - up, o); o.phase = 'line'; o.thrust = up < 4 ? 0.2 + 0.8 * (1 - up / 4) : 0.2; o.left = up; return this.stood(o); }
    return this.going(-up, o);
  }

  /** On the ground: at the height of the paving, tilted the way it slopes. */
  stood(o, nose = 0) {
    const { base } = this.K, c = cos(o.a), s = sin(o.a);
    o.z = this.high(o.x, o.y);
    o.pitch = atan2(this.high(o.x + c * base, o.y + s * base) - o.z, base) / RAD + nose;
    return o;
  }

  /** Coming in, so many seconds before the wheels touch. */
  coming(t, o) {
    const { K, landing: L } = this, d = K.app * t, x = d - (TOUCH - AIM);
    o.x = this.touch[0] - L.dir[0] * d; o.y = this.touch[1] - L.dir[1] * d; o.a = this.head.land; o.v = K.app; o.h = glide(x);
    const ref = this.ref ??= this.high(...this.touch);
    o.z = o.h + (o.h < 30 ? this.high(o.x, o.y) * (1 - o.h / 30) + ref * o.h / 30 : ref);
    o.pitch = 2.6 + 2.6 * smooth(1 - o.h / 16); o.gear = smooth((9200 - d) / 700); o.flap = 0.4 + 0.6 * smooth((9800 - d) / 1500); o.thrust = o.h < 9 ? 0.2 : 0.42; o.phase = 'final'; o.left = t;
    o.bank = Math.sin(t * 0.31 + this.land) * 0.8 * smooth((o.h - 15) / 60);
    return o;
  }

  /** Taking off, so many seconds after it starts to roll. */
  going(t, o) {
    const { K, leaving: V } = this;
    if (t > GONE) return null;
    const up = K.up / K.gain, full = up + 4, v1 = K.gain * full, u = t - full, rise = t - up - 2.4;
    o.v = t < full ? K.gain * t : v1 + 0.32 * u;
    const s = this.start + (t < full ? K.gain * t * t / 2 : K.gain * full * full / 2 + v1 * u + 0.16 * u * u), q = rise / 6;
    o.h = rise <= 0 ? 0 : sin(K.climb * RAD) * (o.v * 0.5 + K.up * 0.5) * (q < 1 ? 6 * (q ** 3 - q ** 4 / 2) : rise - 3);
    // Straight on at first, then a long turn to the right, out over the sea.
    const R = 4300, from = 5600, w = clamp((s - from) / R, 0, 1.9), k = max(0, s - from - 1.9 * R), dx = V.dir[0], dy = V.dir[1], fore = min(s, from) + R * sin(w) + k * cos(w), right = R * (1 - cos(w)) + k * sin(w);
    o.x = V.x + dx * fore + dy * right; o.y = V.y + dy * fore - dx * right; o.a = this.head.leave - w; o.bank = 17 * smooth((s - from) / 700) * (1 - smooth((s - from - 1.9 * R + 500) / 700));
    o.pitch = smooth((t - up) / 4.2) * (K.climb + 4.4) - 2.4 * smooth((t - up - 30) / 30); o.gear = 1 - smooth((rise - 5) / 9); o.flap = 0.5 * (1 - smooth((rise - 26) / 14)); o.thrust = 1 - 0.18 * smooth((rise - 20) / 10);
    const ref = this.off0 ??= this.high(V.x + dx * 1500, V.y + dy * 1500);
    o.z = o.h + (o.h < 30 ? this.high(o.x, o.y) * (1 - o.h / 30) + ref * o.h / 30 : ref);
    o.phase = rise > 0 ? 'fly' : 'roll'; o.since = t;
    if (o.h <= 0) { const nose = o.pitch; this.stood(o, nose); }
    return o;
  }
}
