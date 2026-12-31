// Flying: into Changi at dusk with the story's two new students on board, or anywhere you like, or sitting beside somebody else's flight.
// Like cycle.js and metro.js, it looks after itself. The screens read its state and call its commands.
import * as THREE from 'three';
import { MIDDLE } from './airfield.js';
import { Cabin, chart } from './cabin.js';
import { AIM, Drive, KINDS, RAD, glide, mod } from './flights.js';
import { crisp } from './kit.js';
import { lean, turnTo } from './people.js';
import { Lights, Rig, Smoke, lights as beam, placed, shapes } from './planes.js';
import { profile } from './profile.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { min, max, abs, sin, cos, tan, atan, atan2, asin, sqrt, hypot, floor, round, PI } = Math;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }, mix = (a, b, t) => a + (b - a) * t, norm = (v) => { const l = hypot(...v) || 1; return v.map((c) => c / l); };
const aim = (yaw, pitch) => [cos(yaw * RAD) * cos(pitch * RAD), sin(yaw * RAD) * cos(pitch * RAD), sin(pitch * RAD)];
export const VIEWS = ['From behind', 'From the cockpit', 'From a window seat', 'From the tower'];
const W = story.flightWords, FAR = 9000, TOWER = [17361, -829, 78];
const HOME = 'B2';                                                                          // the stand the story's plane goes to
const CHASE = { Twin: [58, 13], Wide: [92, 20], Deck: [104, 25] };                           // how far behind and above, for each size of plane

export class Pilot {
  constructor(game) {
    Object.assign(this, { game, phase: '', kind: 'Deck', brand: 'loop', p: null, end: null, tale: null, cam: 0, yaw: 0, pitch: 0, hold: 0, said: '', by: '', wait: 0, hint: '', clock: 0, outing: 0, stars: 0, slips: [], cool: 0, papi: [0, 0, 0, 0], right: false, watch: null, m: new THREE.Matrix4(), rig: null, cabin: null, eye: null, low: 0, told: {}, trip: null });
    this.roar = sound.loop('jet_engine_loop'); this.inside = sound.loop('jet_cabin_loop'); this.rumble = sound.loop('runway_roll_loop');
    this.root = new THREE.Group();                                                          // its own, because it can go where the airport can't be seen
    this.root.position.set(MIDDLE[0], 0, -MIDDLE[1]);
    this.root.visible = false;
    game.engine.scene.add(this.root);
  }

  get on() { return !!this.phase; }
  /** Flying it yourself, as opposed to watching somebody else's flight. */
  get mine() { return this.on && this.phase !== 'watch'; }
  get planes() { return this.game.planes; }
  get at() { const o = this.mine ? this.p : this.seen; return o ? [o.x, o.y] : MIDDLE; }
  get dir() { const o = this.mine ? this.p : this.seen; return o ? [cos(o.a), sin(o.a)] : [0.39, 0.92]; }
  get kmh() { const o = this.mine ? this.p : this.seen; return o ? o.v * 3.6 : 0; }
  /** Metres above the ground (the wheels, not the captain). */
  get high() { const o = this.mine ? this.p : this.seen; return o ? max(0, o.z - this.game.air.high(o.x, o.y)) : 0; }
  get indoors() { return this.cam === 1 || this.cam === 2; }
  /** What the screen depends on: it's built again when this changes. */
  get scene() { return this.phase ? `${this.phase === 'watch' ? 'watch' : this.tale ? this.phase : 'fly'}|${this.outing}|${this.phase === 'watch' ? this.watch?.stand : ''}` : ''; }

  // ---------------------------------------------------------------- getting in and out
  leave() {
    if (!this.on) return;
    this.phase = '';
    this.rig?.remove(); this.cabin?.remove();
    const P = this.planes;
    if (P) { P.skip = null; P.watched = null; P.rate = 1; if (P.apron) P.apron.guest = null; }
    this.root.visible = false;
    this.crew?.remove();
    this.game.engine.inner = null;
    if (this.cam === 4) this.cam = 0;
    Object.assign(this, { rig: null, cabin: null, crew: null, tale: null, watch: null, seen: null, said: '', hint: '', trip: null, drive: null, eye: null });
    this.hush();
  }

  /** The player's own plane, in Loop Air's colours. */
  take(kind) {
    this.kind = kind; this.K = KINDS[kind];
    this.rig?.remove();
    this.rig = new Rig(kind, this.brand, { mats: this.game.city.mats });
    this.game.need(this.rig.ready);
    this.p = { x: 0, y: 0, z: 0, a: 0, v: 0, path: 0, pitch: 0, bank: 0, gear: 1, gearGoal: 1, flap: 0, spoil: 0, rev: 0, thrust: 0.3, bend: 0, roll: 0, lift: 0, swing: 0, ground: true, phase: 'mine', nose: 0, flare: 0, grip: 1 };
    Object.assign(this, { end: null, yaw: 0, pitch: 0, hold: 0, said: '', by: '', wait: 1.5, hint: '', stars: 0, slips: [], cool: 0, right: false, told: {}, clock: 0, wind: 0, gust: 0, puffs: null, touched: null, helped: false, took: false, drive: null, low: 0 });
    this.outing++;
  }

  /** The story: nine kilometres out, over the sea, with the runway lights ahead. */
  begin() {
    const g = this.game, P = this.planes, f = P.flights.find((q) => q.stand === HOME), e = f.landing;
    this.leave();
    this.take('Deck');
    const T = FAR / this.K.app, p = this.p, z = g.air.high(...f.touch);
    Object.assign(p, { x: f.touch[0] - e.dir[0] * FAR, y: f.touch[1] - e.dir[1] * FAR, a: atan2(e.dir[1], e.dir[0]), v: this.K.app * 1.02, path: -3, ground: false, gear: 0, gearGoal: 0, flap: 0.4 });
    p.z = z + glide(FAR - 140);
    this.end = e;
    this.tale = { f, at: 0, down: null, seconds: 0, gear: false, brake: false, done: false };
    P.clock = mod(-T, P.cycle); P.rate = 1; P.skip = new Set([f]);
    this.phase = 'air';
    this.cabin = new Cabin(g, this, ['linh', 'bima']);
    this.setView(0, false);
    this.follow(0);
    setTimeout(() => this.phase === 'air' && this.tale && sound.play('cabin_chime', 0.7), 2600);
  }

  /** Free flying: on the runway, ready to go. */
  ready(name = '02L', kind = this.kind) {
    const g = this.game, P = this.planes, e = g.air.end(name);
    this.leave();
    this.take(kind);
    const p = this.p, s = this.K.tail + 22;
    Object.assign(p, { x: e.x + e.dir[0] * s, y: e.y + e.dir[1] * s, a: atan2(e.dir[1], e.dir[0]), v: 0, flap: 0.5 });
    p.z = g.air.high(p.x, p.y);
    this.end = e;
    this.trip = { t: 0, d: 0, from: name, landed: 0 };
    P.skip = this.busy(e);
    this.phase = 'mine';
    this.cabin = new Cabin(g, this, []);
    this.setView(this.cam === 3 ? 0 : this.cam, false);
    this.follow(0);
  }

  /** The runway you're on is yours. Whoever else was going to use it goes round, or waits at the gate. */
  busy(e) { return new Set(this.planes.flights.filter((f) => f.landing.runway === e.runway || f.leaving.runway === e.runway)); }

  /** Beside somebody else's flight. */
  see(f = null) {
    const P = this.planes;
    if (this.phase !== 'watch') { this.leave(); this.outing++; Object.assign(this, { yaw: 150, pitch: 0, hold: 0, clock: 0 }); }
    this.phase = 'watch';
    this.watch = f ?? P.board().find((b) => P.states.includes(b.f.now) && b.f.now?.phase !== 'gate')?.f ?? P.flights[0];
    P.watched = this.watch;
    this.seen = P.state(this.watch) ?? this.waitFor(this.watch);
    if (this.cam !== 3) this.cam = 0;
    this.game.jump = true;
  }
  /** Nothing to look at yet: wind on to when it comes into view. */
  waitFor(f) { const P = this.planes; P.clock = mod(f.land - 150, P.cycle); return P.state(f); }
  next(step) { const L = this.planes.board().map((b) => b.f), i = L.indexOf(this.watch); this.see(L[mod(i + step, L.length)]); }

  // ---------------------------------------------------------------- how it flies
  /** Where the plane is from a runway: metres still to go to where you aim, metres to the left of its middle line, and how high above it. */
  from(e, p = this.p) {
    const dx = p.x - e.x, dy = p.y - e.y, along = dx * e.dir[0] + dy * e.dir[1], off = dy * e.dir[0] - dx * e.dir[1], s = min(AIM, e.long * 0.16);
    return { along, off, togo: s - along, h: p.z - this.game.air.high(e.x + e.dir[0] * clamp(along, 0, e.long), e.y + e.dir[1] * clamp(along, 0, e.long)), turn: turnTo(p.a, atan2(e.dir[1], e.dir[0])) };
  }

  /** The runway you're pointing at, if you're lined up well enough for some help. It keeps to the one it chose unless another's clearly better. */
  ahead() {
    let best = null, least = 1e9;
    for (const e of this.game.air.ends) {
      const q = this.from(e);
      if (q.togo < -e.long * 0.55 || q.togo > 9500 || abs(q.turn) > 0.7 || abs(q.off) > 160 + max(0, q.togo) * 0.42 || q.h > 260 + max(0, q.togo) * 0.13) continue;
      const score = (abs(q.off) + abs(q.off - sin(q.turn) * max(0, q.togo)) * 0.6 + 60) * (this.lined && e === this.end ? 0.6 : 1);
      if (score < least) { best = e; least = score; }
    }
    return best;
  }

  fly(h, I) {
    const g = this.game, p = this.p, K = this.K, air = g.air, w = g.world, t = this.tale, help = profile.data.steer || this.took, e = this.end, q = e && this.from(e), under = air.high(p.x, p.y), hw = p.z - under;
    let x = this.took ? 0 : I.move[0], y = this.took ? 0 : I.move[1];
    // how fast: slower with the wheels down, and as fast as you like up high
    const near = q && q.togo < 7000 && p.gearGoal > 0.5, want = near ? K.app * (help ? 1 : 1.02) : t ? K.app * 1.16 : p.gearGoal > 0.5 ? K.app * 1.15 : I.fast ? 215 : 122;
    p.v += clamp((want - p.v) * 0.35, -2.4, 3.6) * h;
    p.thrust = lean(p.thrust, clamp(0.42 + (want - p.v) * 0.04 + p.path * 0.05, 0.12, 1), h, 1.4);
    // a little weather, so that there's something to do
    this.clock += h;
    this.gust = lean(this.gust, 2.6 * sin(this.clock * 0.23 + 1) + 1.7 * sin(this.clock * 0.61), h, 0.8);
    const wind = near ? this.gust * clamp((hw - 6) / 60, 0, 1) : 0;

    // steering: yours, and as much help as you leave room for
    p.grip = abs(x) > 0.12 ? max(0, p.grip - h * 5) : min(1, p.grip + h * 0.7);
    let bank = x * 29;
    if (help && q && (p.gearGoal > 0.5 || t)) {
      const reach = clamp(q.togo * 0.36, 310, 2100), track = atan2(p.v * sin(p.a) + e.dir[0] * wind, p.v * cos(p.a) - e.dir[1] * wind), to = atan2(e.dir[1], e.dir[0]) - asin(clamp(q.off / reach, -0.56, 0.56));
      bank += clamp(-turnTo(track, to) / RAD * 2.7, -24, 24) * p.grip;
    }
    bank = clamp(bank, -32, 32) * (hw < 25 ? clamp(hw / 25, 0.12, 1) : 1);
    p.roll = lean(p.roll, clamp((bank - p.bank) / 14, -1, 1), h, 7);
    p.bank = lean(p.bank, bank, h, 1.9);
    p.a -= 9.81 * tan(p.bank * RAD) / max(p.v, 40) * h;

    // up and down
    let path = y * (y > 0 ? 7.5 : 6.5);
    p.rise = abs(y) > 0.12 ? max(0, (p.rise ?? 1) - h * 4) : min(1, (p.rise ?? 1) + h * 0.8);
    const landing = q && q.togo > -900 && q.togo < 9500 && abs(q.off) < 400 && p.gearGoal > 0.5 && abs(q.turn) < 0.6;
    if (help && q && q.togo > -60 && (landing || t)) {
      const over = q.h - glide(q.togo), slope = q.togo > 300 ? -3 : -2.4;
      path += clamp(slope - clamp(over / max(q.togo * 0.3, 330) / RAD, -3.4, 3.0), -6.5, over < -25 ? 0.6 : 2) * p.rise;
    }
    if (landing && (hw < 15 || (hw < 27 && q.togo < 540))) {
      // Over the runway: hold the nose up and it settles. Leave it alone, and it lands all the same, only harder.
      p.flare = lean(p.flare, y > 0.1 || (this.took && hw < 9) ? 1 : 0, h, 2.6);
      const sink = min(3.7, mix((help ? 2.2 : 3.0) + hw * 0.08, 0.5 + hw * 0.29, p.flare));
      path = -asin(clamp(sink / p.v, 0, 1)) / RAD + min(0, y) * 2.5;
    } else p.flare = lean(p.flare, 0, h, 3);
    // Kaki doesn't let anyone fly into anything.
    const F = this.dir, safe = landing && (q.togo < 0 || q.h > glide(q.togo) * 0.35) ? 0 : Math.max(...[0, 260, 520].map((d) => { const a = p.x + F[0] * d, b = p.y + F[1] * d; return w.ground(a, b) + 38 + (w.insideBlock(a, b) ? w.roofNear(a, b, 8) - w.ground(a, b) : 0); }));
    if (safe && p.z < safe + 12) { path = max(path, clamp((safe + 12 - p.z) * 0.4, 0, 14)); this.low += h; if (p.z < safe) p.z = lean(p.z, safe, h, 1.6); } else this.low = max(0, this.low - h);
    if (p.z > 3600) path = min(path, 0);
    p.path = lean(p.path, path, h, hw < 15 ? 2.4 : 1.5);
    p.lift = lean(p.lift, clamp((path - p.path) / 6, -1, 1), h, 6);
    p.swing = lean(p.swing, -clamp(p.bank / 40, -0.5, 0.5), h, 3);
    p.pitch = p.path + mix(5.4, 2.2, clamp((p.v - 70) / 60, 0, 1)) + p.flare * 1.8 * clamp((18 - hw) / 14, 0, 1);

    const climb = p.v * sin(p.path * RAD), flat = p.v * cos(p.path * RAD);
    p.x += (cos(p.a) * flat - (e ? e.dir[1] : 0) * wind) * h; p.y += (sin(p.a) * flat + (e ? e.dir[0] : 0) * wind) * h; p.z += climb * h;
    this.edges(h);
    const g1 = air.high(p.x, p.y);
    if (landing && p.z <= g1 + 0.02) this.touch(-climb, this.from(e), g1); else p.z = max(p.z, g1 + 0.02);
  }

  /** Round again at the edge of the map. */
  edges(h) {
    const p = this.p, dx = 2000 - p.x, dy = -1000 - p.y;
    if (abs(p.x - 2000) < 29500 && abs(p.y + 1000) < 18500) return;
    p.a += clamp(turnTo(p.a, atan2(dy, dx)), -1, 1) * h * 0.5;
    if (!this.told.edge || this.clock - this.told.edge > 60) { this.told.edge = this.clock; this.note("That's as far as our map goes, Captain. Let's come round."); }
  }

  touch(sink, q, z) {
    const p = this.p, t = this.tale;
    Object.assign(p, { ground: true, z, path: 0, flare: 0 });
    this.touched = { sink, off: q.off, along: q.along, t: 0, stopped: false, braked: false };
    p.nose = max(1.5, p.pitch);
    this.puffs = { x: p.x, y: p.y, z, a: p.a, v: p.v, t: 0 };
    sound.play('wheels_touch', clamp(0.45 + sink * 0.2, 0.4, 1));
    setTimeout(() => this.on && this.p?.ground && sound.play('thrust_reverse', this.indoors ? 0.45 : 0.8), 900);
    if (t) { this.phase = 'down'; t.down = this.clock; this.planes.clock = t.f.land; this.said = ''; this.wait = 0; }
  }

  /** On its wheels: along the runway, faster or slower. */
  roll(h, I) {
    const p = this.p, K = this.K, air = this.game.air, e = this.end, t = this.tale, T = this.touched, q = this.from(e);
    const gas = t || this.took ? 0 : I.gas, brake = this.took || (t && T?.t > 11) ? 1 : I.brake, x = this.took ? 0 : I.move[0];
    this.clock += h;
    if (T) { T.t += h; if (brake > 0.3) T.braked = true; if (gas > 0.3 && p.v < 25 && T.t > 6) { this.touched = null; } }
    const slowing = this.touched && gas < 0.1;
    let a = gas * K.gain * (p.v < 8 ? 1.4 : 2.1) - 0.12 - p.v * 0.002;                       // twice as eager as the real thing, because nobody wants to hold a key for 45 seconds
    if (slowing) a -= p.v > 30 ? 1.25 : 0.5;
    a -= brake * (p.v > 1 ? 2.7 : 1.5);
    p.v = max(0, p.v + a * h);
    p.thrust = lean(p.thrust, slowing && p.v > 32 ? 0.8 : max(gas, 0.12), h, 1.6);
    p.spoil = lean(p.spoil, slowing && p.v > 14 ? 1 : 0, h, 4); p.rev = lean(p.rev, slowing && p.v > 30 ? 1 : 0, h, 3);
    p.flap = lean(p.flap, slowing ? 1 : 0.5, h, 0.6); p.gear = p.gearGoal = 1; p.bank = lean(p.bank, 0, h, 6); p.lift = lean(p.lift, 0, h, 4);
    // It keeps to the middle of the runway, unless you'd rather not.
    const side = q.off, to = atan2(e.dir[1], e.dir[0]) - (profile.data.steer || abs(side) > e.w * 0.32 ? clamp(side / clamp(p.v * 3.2, 40, 210), -0.2, 0.2) : 0), most = 0.16 * clamp(p.v / 8, 0, 1) * clamp(24 / max(p.v, 1), 0.12, 1);
    p.a += (clamp(turnTo(p.a, to) * 1.4, -most, most) * (abs(x) > 0.1 && abs(side) < e.w * 0.32 ? 0.2 : 1) - x * most * 0.55) * h;
    p.bend = -x * 0.02; p.swing = lean(p.swing, -x * 0.7, h, 5);
    p.x += cos(p.a) * p.v * h; p.y += sin(p.a) * p.v * h;
    p.z = air.high(p.x, p.y);
    const c = cos(p.a), s = sin(p.a), slope = atan2(air.high(p.x + c * K.base, p.y + s * K.base) - p.z, K.base) / RAD;
    // Fast enough? Then up comes the nose, all by itself.
    const up = !t && gas > 0.4 && p.v > K.up && q.along < e.long - 250;
    p.nose = up ? p.nose + h * 3.4 : p.nose > 0 ? max(0, p.nose - h * (p.v > 40 ? 1.3 : 3)) : 0;
    p.pitch = slope + p.nose;
    if (up && p.nose > 7.5) { Object.assign(p, { ground: false, path: 1.2, nose: 0, rise: 1 }); this.touched = null; this.climbing = 7; if (this.trip) this.trip.up = this.clock; }
    if (q.along > e.long - 190 && p.v > 0) p.v = max(0, p.v - 6 * h);
  }

  // ---------------------------------------------------------------- the wheels
  gear(auto = false) {
    const p = this.p;
    if (!this.mine || p.ground || this.phase === 'taxi' || this.phase === 'stand') return;
    const down = p.gearGoal < 0.5, t = this.tale;
    if (t && !down) return;
    p.gearGoal = down ? 1 : 0;
    sound.play('wheels_down', this.indoors ? 0.9 : 0.6);
    if (t && !auto) t.gear = true;
  }

  // ---------------------------------------------------------------- the story
  speak(by, say, face, seconds = 2.3 + say.length * 0.05) {
    this.by = by; this.said = say; this.wait = seconds;
    this.cabin?.talk(by, face);
    sound.blip(story.voiceOf(story.withAge(by, 'overseas')));
  }
  note(say) { if (this.tale) this.speak('kaki', say); else this.game.toast(say, 5); }
  tell(key) { if (this.told[key]) return; this.told[key] = true; this.speak('kaki', W.told[key]); }

  talk(dt) {
    const t = this.tale, q = this.from(this.end);
    if ((this.wait -= dt) > 0) return;
    if (this.said) { this.said = ''; this.wait = 0.9; this.cabin?.talk(null); return; }
    if (this.phase === 'down') { if (this.clock - t.down > 2.4 && !this.told.down) { this.told.down = true; this.speak(W.down.by, W.down.say); } return; }
    if (this.phase !== 'air') return;
    // Something's more important than a chat.
    if (!t.gear && this.p.gearGoal < 0.5 && q.togo < 4300) { this.tell('gear'); return; }
    if (q.togo > 1500 && q.togo < 6500) {
      const n = this.papi.reduce((a, b) => a + b, 0);
      if (!this.told.lights && q.togo < 5600) { this.tell('lights'); return; }
      if (n > 3.6 && this.off > 5) { this.off = 0; this.told.high = false; this.tell('high'); return; }
      if (n < 0.4 && this.off > 5) { this.off = 0; this.told.low = false; this.tell('low'); return; }
    }
    const L = W.lines, way = 1 - max(0, q.togo) / FAR;
    if (L[t.at] && way >= L[t.at].at && q.togo > 900) { const l = L[t.at++]; this.speak(l.by, l.say, l.face); }
  }

  /** Marks for the landing: soft, in the middle, and the captain's own hand on the wheels and the brakes. */
  judge() {
    const T = this.touched, t = this.tale;
    this.marks = { soft: T.sink < 1.5, true: abs(T.off) < 9 && T.along > 150 && T.along < 1150, hands: t ? t.gear && T.braked : T.braked };
    return this.stars = max(1, Object.values(this.marks).filter(Boolean).length - (this.took ? 1 : 0));
  }

  /** Off the runway by itself: the captain has done the hard part. */
  taxi() {
    const t = this.tale, D = t.f.in, p = this.p, K = this.K, nx = p.x + cos(p.a) * K.base, ny = p.y + sin(p.a) * K.base;
    let i = 0;
    while (i < D.n && (D.x[i] - nx) * cos(p.a) + (D.y[i] - ny) * sin(p.a) < 14) i++;
    const pts = [[nx, ny]];
    for (let k = i; k <= D.n; k++) pts.push([D.x[k], D.y[k]]);
    const turn = max(0, t.f.turn - i * D.ds);
    this.drive = { d: new Drive(pts, { base: K.base, v0: max(p.v, 4), cap: (s, left) => (s < turn ? 30 : s < turn + 170 ? 20 : left < 45 ? 3 : left < 160 ? 6 : 12), brake: () => 1.6, gain: 0.5 }), t: 0 };
    this.phase = 'taxi';
    this.judge();
    const r = profile.stage('overseas');
    r.ride = max(r.ride, this.stars);
    profile.save();
    sound.play(`star_${this.stars}`);
    this.game.toast(W.ends[this.stars], 5);
    this.said = ''; this.wait = 1.4;
  }

  /** The last few metres, with Wei Jie waving them in. */
  arrive() {
    const g = this.game, t = this.tale, D = t.f.in, back = 58, i = max(0, floor((D.long - back) / D.ds)), pts = [];
    for (let k = i; k <= D.n; k++) pts.push([D.x[k], D.y[k]]);
    this.drive = { d: new Drive(pts, { base: this.K.base, v0: 3.4, cap: (s, left) => (left < 14 ? 1.9 : 3.4), brake: () => 0.32 }), t: 0 };
    this.phase = 'stand';
    const P = this.planes;
    P.clock = mod(t.f.land + t.f.takes.in - this.drive.d.time, P.cycle);
    P.apron.guest = { f: t.f, out: 0 };
    this.crew = this.cabin.crew(t.f.place);
    this.said = ''; this.wait = 1.8; this.told.wave = this.told.stop = false;
    this.yaw = this.pitch = 0;
    this.setView(4, false);
  }

  steer(dt) {
    const D = this.drive, p = this.p, o = D.d.at(D.t += dt), air = this.game.air, K = this.K;
    Object.assign(p, { x: o.x, y: o.y, a: o.a, v: o.v, bend: o.bend, z: air.high(o.x, o.y), nose: max(0, p.nose - dt * 2), bank: 0, ground: true, thrust: lean(p.thrust, this.phase === 'stand' && D.t > D.d.time + 1 ? 0 : 0.2, dt, 1), spoil: lean(p.spoil, 0, dt, 1.2), rev: lean(p.rev, 0, dt, 2), flap: lean(p.flap, 0, dt, 0.35), gear: 1 });
    p.pitch = atan2(air.high(p.x + cos(p.a) * K.base, p.y + sin(p.a) * K.base) - p.z, K.base) / RAD + p.nose;
    this.clock += dt;
  }

  story(dt) {
    const t = this.tale, g = this.game;
    this.talk(dt);
    // It gets darker on the way down, and the lights come on below.
    if (this.phase === 'air' && (this.dusk = (this.dusk ?? 0) - dt) < 0) { this.dusk = 0.25; g.sky.setHour(mix(19.12, 19.45, smooth(1 - max(0, this.from(this.end).togo) / FAR))); }
    if (this.phase === 'air') { const q = this.from(this.end); if (q.togo < -900 || (q.togo < -250 && this.high > 25)) this.again(); }
    if (this.phase === 'down') {
      const q = this.from(this.end), T = this.touched;
      if (this.p.v < 27 || q.along > t.f.turn + 200 || T.t > 26) this.taxi();
    } else if (this.phase === 'taxi') {
      if (this.drive.t > 11 && !g.middle && !t.cut) { t.cut = true; g.fadeThrough(() => { this.arrive(); g.jump = true; }, 0.6); }
    } else if (this.phase === 'stand') {
      const D = this.drive, left = D.d.time - D.t;
      if (!this.told.wave && this.wait <= 0 && D.t > 2) { this.told.wave = true; this.speak(W.taxi.by, W.taxi.say, W.taxi.face); }
      if (!this.told.stop && left < 7.5 && !this.said) { this.told.stop = true; this.speak(W.wands.by, W.wands.say, W.wands.face, 6.5); }
      if (left < -1.2) this.planes.apron.guest.out = smooth((-left - 1.2) / 9);
      if (left < -0.4 && !t.chimed) { t.chimed = true; sound.play('cabin_chime', 0.8); }
      if (left < -4.6 && !t.done) { t.done = true; g.arrivals.begin(); }
    }
  }

  /** Flown right past the runway, or nowhere near it: round for another try. The time after that, or if she's already said so, Kaki lands it. */
  again(hers = false) {
    const g = this.game, t = this.tale, e = this.end, p = this.p, far = 3400;
    if (g.middle || t.round) return;
    t.round = true;
    if (!hers) { this.told.again = false; this.said = ''; this.tell('again'); }
    g.fadeThrough(() => {
      t.rounds = (t.rounds ?? 0) + 1; t.round = false;
      const s = min(AIM, e.long * 0.16) - far;
      Object.assign(p, { x: e.x + e.dir[0] * s, y: e.y + e.dir[1] * s, a: atan2(e.dir[1], e.dir[0]), v: this.K.app, path: -3, bank: 0, pitch: 0, gear: 1, gearGoal: 1, flap: 1, flare: 0, grip: 1, rise: 1 });
      p.z = g.air.high(e.x, e.y) + glide(far);
      t.gear = true; this.took = hers || t.rounds > 1; this.nudge = null; this.off = 0;
      this.planes.clock = mod(t.f.land - far / this.K.app, this.planes.cycle);
      g.jump = true;
    }, 0.6);
  }

  /** K, or the Skip button: on to the next part. */
  skip() {
    const g = this.game, t = this.tale;
    if (!t || t.done || g.middle) return;
    if (this.phase === 'air' || this.phase === 'down') { this.stars = 0; t.cut = true; g.fadeThrough(() => { this.arrive(); g.jump = true; }, 0.4); } else { t.done = true; g.arrivals.begin(); }
  }

  // ---------------------------------------------------------------- free flying
  roam(dt) {
    const p = this.p, T = this.trip, g = this.game, e = this.clock - (T.up ?? -99) < 20 ? null : this.ahead();   // just off the ground, nobody's thinking of landing
    T.t += p.v > 1 ? dt : 0; T.d += p.v * dt;
    if (!p.ground) {
      if (e && (e !== this.end || !this.lined)) { this.end = e; this.planes.skip = this.busy(e); if (p.gearGoal < 0.5) this.told.wheels = 0; }
      this.lined = !!e;
      if (this.climbing > 0) { this.climbing -= dt; if (this.climbing <= 0 && p.gearGoal > 0.5 && !this.lined) this.gear(true); }
      if (this.lined && p.gearGoal < 0.5 && this.from(this.end).togo < 1100 && this.high < 130) { this.gear(true); this.note(W.told.gear); }
    } else if (this.touched && !this.touched.stopped && p.v < 1.2) {
      this.touched.stopped = true;
      const n = this.judge();
      T.landed++;
      profile.data.landings = (profile.data.landings ?? 0) + 1;
      profile.save();
      sound.play(`star_${n}`);
      g.toast(W.ends[n], 5.5);
    }
    if ((this.look = (this.look ?? 0) - dt) < 0) { this.look = 0.8; this.over = g.world.placeName(p.x, p.y); }
  }

  /** In Explore: Enter takes off, or goes back to the start of the runway. Q and E go through the flights. */
  press(go, on, back, again) {
    if (this.phase === 'watch') { if (go) this.game.takeOff(); else if (on) this.next(1); else if (back) this.next(-1); return; }
    if (again || (go && this.hint === 'again')) this.game.takeOff(this.end?.n ?? '02L', this.kind);
  }

  /** Level out when nobody's touching anything, after climbing clear of the ground. */
  settle(I) { return this.climbing > 0 && !this.p.ground ? { ...I, move: [I.move[0], max(I.move[1], 0.75)], gas: I.gas, brake: I.brake, fast: I.fast } : I; }

  // ---------------------------------------------------------------- every frame
  update(dt, I) {
    const g = this.game;
    if (!this.on) return;
    if (I.camera) this.nextView();
    if (this.phase === 'watch') { this.seen = this.planes.states.find((o) => o.f === this.watch) ?? this.waitFor(this.watch); this.clock += dt; this.hum(dt); return; }
    const p = this.p, t = this.tale;
    if (I.door) this.gear();
    this.cool = max(0, this.cool - dt);
    if (this.drive) this.steer(dt);
    else {
      const n = clamp(Math.ceil(dt / 0.0167), 1, 6), J = this.trip ? this.settle(I) : I;
      for (let i = 0; i < n; i++) p.ground ? this.roll(min(dt, 0.1) / n, J) : this.fly(min(dt, 0.1) / n, J);
    }
    p.gear = lean(p.gear, p.gearGoal, dt, 0.9); if (abs(p.gear - p.gearGoal) < 0.02) p.gear = p.gearGoal;
    if (!p.ground) { p.flap = lean(p.flap, p.gearGoal > 0.5 ? 1 : p.v > 95 ? 0 : 0.45, dt, 0.5); p.spoil = lean(p.spoil, 0, dt, 3); }
    // the four lights beside the runway, as seen from the captain's seat
    if (this.end && !p.ground) {
      const e = this.end, q = this.from(e), up = atan2(q.h, max(q.togo, 1)) / RAD;
      this.papi = [2.5, 2.83, 3.17, 3.5].map((a) => clamp((up - a) / 0.06 + 0.5, 0, 1));
      const n = this.papi.reduce((a, b) => a + b, 0), good = n > 1.4 && n < 2.6 && q.togo < 7500 && q.togo > 250;
      this.off = n > 3.6 || n < 0.4 ? (this.off ?? 0) + dt : 0;
      if (good && !this.right && this.clock - (this.rung ?? -99) > 14 && q.togo < 6000) { this.rung = this.clock; sound.play('papi_good', 0.5); }
      this.right = good;
      if (t && p.gearGoal < 0.5 && q.togo < 1900) this.gear(true);                            // nobody lands without wheels
      // If it's going badly close in, Kaki takes over.
      if (q.togo < 1500 && q.togo > 120 && !this.took && (abs(q.off) > 30 + q.togo * 0.1 || q.h > glide(q.togo) + 40 + q.togo * 0.05) && (t || (p.gearGoal > 0.5 && this.lined && profile.data.steer))) {
        if (t) { this.took = true; this.said = ''; this.speak('kaki', W.told.mine); if (abs(q.off) > 220 || q.h > glide(q.togo) + 220) this.again(true); else if (abs(q.off) > 60) this.help(q); }
      }
    }
    if (t) this.story(dt); else this.roam(dt);
    this.advise();
    this.follow(dt);
    this.cabin?.update(dt);
    this.crew?.wave(dt, this.drive ? this.drive.d.time - this.drive.t : 9);
    this.hum(dt);
  }

  /** Too far off to be flown back in time: a gust from a kind direction. */
  help(q) { const p = this.p, e = this.end; this.nudge = { off: q.off, h: q.h - glide(q.togo) }; p.a = atan2(e.dir[1], e.dir[0]); }

  /** One thing to do next. */
  advise() {
    const p = this.p, t = this.tale, q = this.end && this.from(this.end);
    if (this.nudge) { const k = 0.02; p.x += this.end.dir[1] * this.nudge.off * k; p.y -= this.end.dir[0] * this.nudge.off * k; p.z -= this.nudge.h * k; this.nudge.off *= 1 - k; this.nudge.h *= 1 - k; if (abs(this.nudge.off) < 4) this.nudge = null; }
    let hint = '';
    if (this.drive) hint = '';
    else if (p.ground) hint = t ? (p.v > 27 && !this.touched?.braked ? 'brake' : '') : this.touched?.stopped ? 'again' : this.touched ? (p.v > 6 && !this.touched.braked ? 'brake' : '') : p.v < 3 ? 'go' : p.v < this.K.up ? 'faster' : 'lift';
    else if (q && (t || (this.lined && p.gearGoal > 0.5)) && this.high < 24 && q.togo < 500) hint = 'flare';
    else if (q && p.gearGoal < 0.5 && (t ? q.togo < 6900 : this.lined && q.togo < 6500)) hint = 'gear';
    else if (q && (t || (this.lined && p.gearGoal > 0.5)) && q.togo < 6500 && q.togo > 300) hint = abs(q.off) > 22 + q.togo * 0.03 ? (q.off > 0 ? 'right' : 'left') : this.off > 1.5 ? (this.papi[2] > 0.5 ? 'high' : 'low') : '';
    this.hint = hint;
  }

  /** Puts the plane where it is, with its lights. */
  follow(dt) {
    const p = this.p, g = this.game, L = this.lamps ??= new Lights(g.air, this.root, 24), S = this.smoke ??= new Smoke(this.root);
    this.root.visible = true;
    placed(p, this.m);
    if (this.rig.full) { this.rig.put(this.root, this.m); this.rig.pose(p, dt); }
    S.begin(); if (this.puffs) S.tyres(this.kind, this.puffs, this.puffs.t += dt, g.engine.q.level); S.end();
    p.dim = this.phase === 'stand' && this.drive?.t > this.drive?.d.time;
    L.begin();
    if (!this.indoors) beam(p, this.kind, this.m, g.view.at, this.clock, L.put);
    L.end(g.engine.renderer.getContext().drawingBufferHeight);
    g.engine.inner = this.cabin?.ready && (this.indoors || this.cabin.prime) ? this.cabin.scene : null;
  }

  hum(dt) {
    const g = this.game, on = this.on && !g.held && !g.waiting, o = this.mine ? this.p : this.seen;
    if (!on || !o) { this.hush(); return; }
    const [x, y, z] = g.view.at, d = hypot(x - o.x, y - o.y, z - o.z), near = this.indoors ? 0 : clamp(1.25 - d / 620, 0, 1), th = o.thrust ?? 0.3, ground = this.mine ? o.ground : /land|taxi|roll|out|line|push/.test(o.phase);
    this.roar(this.indoors ? 0.10 + th * 0.12 : near * (0.16 + th * 0.62), 0.72 + th * 0.5);
    this.inside(this.indoors ? 0.5 + th * 0.2 : 0, 0.92 + th * 0.12);
    this.rumble(ground ? clamp(abs(o.v) / 60, 0, 1) * (this.indoors ? 0.75 : near * 0.5) : 0, 0.6 + clamp(abs(o.v) / 75, 0, 1) * 0.6);
  }
  hush() { this.roar(0); this.inside(0); this.rumble(0); }
  /** The map in the corner of the picture. */
  chart(canvas) { const fit = crisp(canvas); if (fit) chart(...fit, this.game, this); }

  // ---------------------------------------------------------------- where you look from
  nextView() {
    if (this.phase === 'stand') return;
    if (this.phase === 'watch') { this.setView(this.cam === 3 ? 0 : 3); return; }
    this.setView((this.cam + 1) % 4);
  }
  setView(n, keep = true) { this.cam = n; this.yaw = this.pitch = 0; this.spot = null; if (keep && n < 4) { this.game.jump = true; } this.cabin?.show(n); }

  camera(dt, I) {
    const g = this.game, o = this.mine ? this.p : this.seen, w = g.world, calm = profile.data.calm, tall = g.tall, deg = o.a / RAD, kind = this.mine ? this.kind : this.watch.kind, air = g.air;
    const free = this.phase === 'watch' || this.trip;
    if (I.look[0] || I.look[1]) { this.yaw = this.phase === 'watch' ? this.yaw - I.look[0] : clamp(this.yaw - I.look[0], -170, 170); this.pitch = clamp(this.pitch - I.look[1], this.indoors ? -50 : -60, this.indoors ? 45 : 28); this.hold = 2.4; } else if (this.phase !== 'watch' && (this.hold -= dt) < 0) { this.yaw = lean(this.yaw, 0, dt, 1.8); this.pitch = lean(this.pitch, 0, dt, 1.8); }
    if (this.phase === 'watch' && this.hold < 0 && !calm) this.yaw += dt * 1.1;
    if (this.phase === 'watch') this.hold -= dt;
    this.zoomed = clamp((this.zoomed ?? 1) * (1 - I.zoom * 0.09), 0.5, 2.6);

    if (this.cam === 4) {
      // At the stand: behind the man with the wands, looking up at what he's bringing in.
      const s = this.tale.f.place, c = cos(s.a), n = sin(s.a), t = this.drive.t, swing = calm ? 0 : t * 0.045, ahead = 20.9 - t * 0.03, side = (tall ? -1.0 : -2.3) + swing, x = s.x + c * ahead - n * side, y = s.y + n * ahead + c * side, at = [x, y, air.high(x, y) + 1.72], to = [s.x - c * 6 + n * 0.5, s.y - n * 6 - c * 0.5, at[2] + (tall ? 4.6 : 4.2)];
      return { at, look: norm(to.map((v, k) => v - at[k])), fov: g.across(tall ? 88 : 72), roll: 0, ease: 1e9 };
    }
    if (this.indoors && this.cabin?.ready) {
      const v = this.cabin.eye(this.cam, this.yaw, this.pitch - (this.cam === 1 ? (this.trip ? 7 : 2.5) : 0), this.m);   // the dials stay clear of what's along the bottom of the screen
      return { ...v, fov: g.across(this.cam === 1 ? 82 : 66), ease: 1e9 };
    }
    if (this.cam === 3) return this.tower(o, kind, dt);
    const [D, H] = CHASE[kind].map((v) => v * this.zoomed * (tall ? 1.18 : 1));
    if (this.phase === 'watch') {
      const f = aim(deg + this.yaw, this.pitch - 10), far = D * 0.92, mid = [o.x, o.y, o.z + CHASE[kind][1] * 0.24], at = mid.map((v, k) => v - f[k] * far);
      at[2] = max(at[2], w.ground(at[0], at[1]) + 2.4);
      const look = mid.map((v, k) => v - at[k]);
      return { at, look: norm(look), fov: g.across(58), roll: 0, ease: 1e9 };
    }
    // Behind, a little above, looking past the plane at what's coming.
    this.chase = this.chase === undefined || g.jump ? o.a : this.chase + turnTo(this.chase, o.a) * min(1, dt * 1.7);
    const down = o.ground ? smooth((40 - o.v) / 40) : 0, r = aim(this.chase / RAD + this.yaw, this.pitch), rise = H * mix(1, 0.72, down), lift = clamp(o.path ?? 0, -6, 8);
    const at = [o.x - r[0] * D, o.y - r[1] * D, o.z + rise - r[2] * D - lift * 0.9];
    at[2] = max(at[2], air.high(at[0], at[1]) + 3, w.insideBlock(at[0], at[1]) ? w.roofNear(at[0], at[1], 3) + 4 : 0);
    const f = aim(this.chase / RAD + this.yaw * 0.98, 0), ahead = 95 + (1 - down) * 60, to = [o.x + f[0] * ahead, o.y + f[1] * ahead, o.z + 6 + lift * 1.6 + this.pitch * 0.9];
    return { at, look: norm(to.map((v, k) => v - at[k])), fov: g.across(60 + (calm ? 0 : clamp((o.v - 80) / 130, 0, 1) * 8)), roll: calm ? 0 : -(o.bank ?? 0) * RAD * 0.12, ease: 1e9 };
  }

  /** From the control tower near Changi. Anywhere else, from a spot that the plane is about to pass. */
  tower(o, kind, dt) {
    const g = this.game, w = g.world, long = shapes[kind].length, away = hypot(o.x - TOWER[0], o.y - TOWER[1]) || 1, there = [TOWER[0] + (o.x - TOWER[0]) / away * 11, TOWER[1] + (o.y - TOWER[1]) / away * 11, TOWER[2]];   // outside the glass, or its frame gets in the way
    let at = there;
    if (hypot(o.x - there[0], o.y - there[1]) > 5200) {
      const s = this.spot, a = [cos(o.a), sin(o.a)], gone = s && (o.x - s[0]) * s[3] + (o.y - s[1]) * s[4];
      if (!s || gone > 420 || hypot(o.x - s[0], o.y - s[1]) > 1500) {
        const d = clamp(o.v * 7, 300, 900), l = (floor(this.clock) % 2 ? 1 : -1) * (60 + long), x = o.x + a[0] * d - a[1] * l, y = o.y + a[1] * d + a[0] * l;
        this.spot = [x, y, max(w.ground(x, y) + 3, o.z - 26, w.roofNear(x, y, 4) + 3), a[0], a[1]];
        g.jump = true;
      }
      at = this.spot.slice(0, 3);
    }
    const v = [o.x - at[0], o.y - at[1], o.z + long * 0.07 - at[2]], d = hypot(...v), fov = clamp(2 * atan(long * 1.25 * (this.zoomed ?? 1) / d) / RAD, 3.4, 62);
    return { at, look: norm(v), fov: g.across(fov), roll: 0, ease: 1e9 };
  }

  /** Lamps in the cabin or the cockpit, or the plane's own on the ground ahead of it. */
  lights() {
    if (this.indoors && this.cabin?.ready) return this.cabin.lights(this.m, this.cam);
    const p = this.mine ? this.p : null;
    if (!p || p.dim || p.z - this.game.air.high(p.x, p.y) > 60) return [];
    const c = cos(p.a), s = sin(p.a), n = this.K.nose;
    return [34, 78].map((d, i) => { const x = p.x + c * (n + d), y = p.y + s * (n + d); return [x, y, this.game.air.high(x, y) + 9, 46 + i * 22, [5.5, 5.2, 4.6]]; });
  }
}
