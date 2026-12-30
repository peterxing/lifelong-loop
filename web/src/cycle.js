// Riding a bike: ten real rides in the story, with friends ahead and people to ring the bell for, or anywhere you like.
// Like metro.js, it looks after itself. The screens read its state and call its commands.
import * as THREE from 'three';
import { model } from './assets.js';
import { Bike, LONG } from './bike.js';
import { NEAR, ORDER, facing } from './city.js';
import { Paths } from './paths.js';
import { Trail } from './trail.js';
import { Person, lean, turnTo } from './people.js';
import { profile } from './profile.js';
import { make } from './shaders.js';
import { sound } from './sound.js';
import * as story from './story.js';
import { get, unit } from './world.js';
import words from './bike.json';
import facts from './bike-facts.json';

const { min, max, abs, sin, cos, tan, atan, atan2, hypot, sqrt, floor, ceil, sign, random, PI } = Math, rad = PI / 180;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), mix = (a, b, t) => a + (b - a) * t, smooth = (t) => t * t * (3 - 2 * t), norm = (v) => { const l = hypot(...v) || 1; return v.map((c) => c / l); };
const aim = (yaw, pitch) => [cos(yaw * rad) * cos(pitch * rad), sin(yaw * rad) * cos(pitch * rad), sin(pitch * rad)];
export const FOOT = 0, TRACK = 1, SHARED = 2, ROAD = 3, BRIDGE = 4, GRASS = 5;
/** What's under the wheels: how fast you may go there by law (0: no limit of its own), and how fast you'd pedal without trying. In km/h. */
export const GROUND = [{ name: 'Footpath', limit: 10, pace: 9.7 }, { name: 'Cycling path', limit: 25, pace: 22.5 }, { name: 'Shared path', limit: 25, pace: 20.5 }, { name: 'Road', limit: 0, pace: 23 }, { name: 'Footbridge', limit: 10, pace: 9.7 }, { name: 'Grass', limit: 0, pace: 11 }];
export const VIEWS = ['Over the handlebars', 'From behind', 'From further back'];
export const bikeStory = words;
/** What there is to know about a named path. Park connectors without a story of their own share one. */
export const pathFact = (name) => facts.paths[name] ?? (/Connector$/.test(name) ? facts.connector : null);
const SLOWER = { 'Rail Corridor': 10 };  // paths where cyclists must go slower than elsewhere
const OUT = ['mr_yeo', 'ms_goh', 'mr_singh', 'hui_min', 'dr_farid', 'prof_ong', 'crowd_haziq', 'mr_rahman', 'ms_lee', 'mdm_chua', 'mr_suresh', 'ah_ma'];

export class Cycle {
  constructor(game) {
    Object.assign(this, { game, phase: '', bike: null, friends: [], walkers: [], props: [], tale: null, way: null, S: [], bends: [], total: 0, s: 0, off: 0, near: 0, kind: TRACK, feel: 0, rides: null, list: [], cam: profile.data.bikeCam ?? 0, yaw: 0, pitch: 0, hold: 0, chase: 0, glance: 0, rings: 0, rung: 9, hit: 0, cool: 0, over: 0, slips: [], said: '', by: '', wait: 0, block: null, blocked: 0, gate: null, told: {}, trip: null, grip: 0, free: 0, trunks: [], piers: [], drag: 0, clock: 0, hint: '', outing: 0, reads: 0 });
    this.rolling = sound.loop('bike_roll_loop'); this.ticking = sound.loop('bike_tick_loop');
    this.paths = new Paths();
    this.trail = new Trail(this.paths, game);
    get('map/bike.json').then((d) => { this.rides = d.rides; this.list = d.paths; }).catch((e) => console.warn('bike', e));
  }

  get on() { return !!this.phase; }
  get at() { return [this.bike.x, this.bike.y]; }
  get kmh() { return this.bike?.kmh ?? 0; }
  get left() { return max(0, this.total - this.s); }
  /** The fastest you may go here, in km/h. 0: no limit of its own. */
  get limit() { const own = GROUND[this.kind].limit, path = this.kind !== ROAD && this.kind !== GRASS && this.trip && SLOWER[this.trip.path]; return path ? min(path, own) : own; }
  /** What the screen depends on: it's built again when this changes. */
  get scene() { return this.phase ? `${this.phase}|${this.outing}|${!!this.tale?.done}|${this.cam > 0}` : ''; }

  // ---------------------------------------------------------------- getting on and off
  leave() {
    this.phase = '';
    for (const f of this.friends) f.b.remove();
    for (const w of this.walkers) w.p.remove();
    for (const o of this.props) { o.removeFromParent(); o.userData.own?.dispose(); }
    Object.assign(this, { friends: [], walkers: [], props: [], tale: null, way: null, said: '', block: null, gate: null, hint: '', trip: null });
    this.bike?.hide(true);
    const t = this.game.traffic;
    t.bike = t.crossing = null;
    this.hush();
  }

  /** The captain on the bike, with Kaki in the basket. */
  mount(x, y, dir, up = 0) {
    const g = this.game, b = this.bike ??= new Bike(g);
    b.hide(false);
    b.place(x, y, dir, g.world.ground(x, y) + up + 0.05);
    if (b.who?.id !== g.captain) g.need(b.seat(g.captain));
    if (!b.pal) { const k = new Person(g, 'kaki'); g.need(k.ready); b.bring(k); }
    b.see(this.cam === 0);
    Object.assign(this, { yaw: 0, pitch: 0, hold: 0, chase: b.heading, glance: 0, rings: 0, rung: 9, hit: 0, cool: 0, over: 0, slips: [], feel: 0, grip: 1, free: 0, drag: 0, trunks: [], said: '', wait: 2, ending: false, fin: 0, reads: 0 });
        this.outing++;
        this.trail.off();
  }

  /** One of the ten rides of the story. */
  begin(id) {
    const r = this.rides[id], T = words.rides[id], g = this.game, w = g.world;
    this.leave();
    const W = this.way = r.way, S = this.S = [0];
    for (let i = 1; i < W.length; i++) S.push(S[i - 1] + hypot(W[i][0] - W[i - 1][0], W[i][1] - W[i - 1][1]));
    this.total = S.at(-1);
    this.bends = W.map((p, i) => { const a = W[max(0, i - 1)], b = W[min(W.length - 1, i + 1)]; return i && i < W.length - 1 ? abs(turnTo(atan2(p[1] - a[1], p[0] - a[0]), atan2(b[1] - p[1], b[0] - p[0]))) / 2.5 : 0; });
    const from = this.spot(0.6);
    Object.assign(this, { s: 0.6, off: 0, near: 0, kind: from.kind, phase: 'ride' });
    this.mount(from.x, from.y, from.dir, from.h);
    this.tale = { id, r, T, at: 0, done: false, stars: 0, fact: false, u: 9, v: 9, gates: r.cross.map(([a, b]) => ({ a, b, looked: false, over: false, points: Array.from({ length: ceil((b - a) / 2) + 1 }, (_, i) => { const q = this.spot(a + i * 2); return [q.x, q.y]; }) })) };
    const cast = [];
    T.who.slice(0, g.engine.q.level ? 4 : 2).forEach((who, i) => {
      const [a, kid] = who.split('+').map((n) => story.withAge(n, id)), b = new Bike(g), s = 7 + i * 3.6, q = this.spot(s);
      b.place(q.x, q.y, q.dir, w.ground(q.x, q.y) + q.h + 0.05);
      g.need(b.seat(a, kid));
      this.friends.push({ b, s, gap: s - 0.6, v: 0, off: 0, id: a, kid });
      cast.push(a, kid);
    });
    this.meet(cast);
    this.box(r.rack, r.side);
  }

  /** Out for a ride, starting from the nearest path. set: exactly here, facing this way. */
  roam(x, y, dir, set = false) {
    const g = this.game, w = g.world;
    this.leave();
    let up = 0;
    if (!set) {
      const p = this.paths.near(x, y, 420), q = p ? { ...p, half: 1.2, h: 0 } : w.nearestPath(x, y, 120) ?? w.nearestRoad(x, y, 2, 200);
      if (q) {
        let d = q.dir[0] * dir[0] + q.dir[1] * dir[1] >= 0 ? q.dir : q.dir.map((v) => -v);
        if (p) { const on = this.paths.run(p, d, 300), back = this.paths.run(p, d.map((v) => -v), 300); if (on < 150 && back > on) d = d.map((v) => -v); }  // not straight at the end of the path
        const o = q.road ? q.road.w / 2 - 0.9 : 0.45;
        [x, y, dir, up] = [q.x - d[1] * o, q.y + d[0] * o, d, q.h];
      }
    }
    this.phase = 'roam';
    this.mount(x, y, dir, up);
    this.trip = { d: 0, t: 0, seen: new Set(), path: '', on: 0, place: null, look: 0, more: 0.5, fact: null, tell: 0 };
    this.kind = TRACK;
  }

  /** Once the streets have arrived: on to the right level, and out of any wall. */
  land() {
    const b = this.bike, w = this.game.world, [x, y] = w.pushOut(b.x, b.y, 0.5, b.z + 1), p = w.nearestPath(x, y, 2.5);
    b.place(x, y, b.dir, w.surface(x, y, w.ground(x, y) + (p?.h ?? 0), true) + 0.05);
    this.feel = 0;
    this.trail.off();
  }

  // ---------------------------------------------------------------- the way there
  /** So far along the ride: where that is, how high above the ground, what it is and which way it goes. */
  spot(s) {
    const { way: W, S } = this, n = W.length - 1, x = clamp(s, 0, S[n]);
    let i = clamp(floor(x / S[n] * n), 0, n - 1);
    while (i > 0 && S[i] > x) i--;
    while (i < n - 1 && S[i + 1] < x) i++;
    const a = W[i], b = W[i + 1], t = (x - S[i]) / max(1e-6, S[i + 1] - S[i]), dir = unit(b[0] - a[0], b[1] - a[1]), more = s - x;
    return { x: mix(a[0], b[0], t) + dir[0] * more, y: mix(a[1], b[1], t) + dir[1] * more, h: mix(a[2], b[2], t), kind: a[3], dir, i };
  }

  /** The same, turning smoothly through corners, so many metres to the left. */
  flow(s, off = 0) {
    const q = this.spot(s), a = this.spot(s + 1.1), c = this.spot(s - 1.1), d = q.dir = unit(a.x - c.x, a.y - c.y);
    q.bend = turnTo(atan2(q.y - c.y, q.x - c.x), atan2(a.y - q.y, a.x - q.x)) / 1.1;
    q.x -= d[1] * off; q.y += d[0] * off;
    return q;
  }

  /** How far along the ride the bike is, and how far to its left. */
  track() {
    const { way: W, S, bike: b } = this, far = (p) => (p[0] - b.x) ** 2 + (p[1] - b.y) ** 2;
    let i = this.near;
    while (i + 1 < W.length && far(W[i + 1]) <= far(W[i])) i++;
    while (i > 0 && far(W[i - 1]) < far(W[i])) i--;
    this.near = i;
    const a = W[max(0, i - 1)], c = W[min(W.length - 1, i + 1)], t = unit(c[0] - a[0], c[1] - a[1]), dx = b.x - W[i][0], dy = b.y - W[i][1];
    this.s = S[i] + dx * t[0] + dy * t[1];
    this.off = dy * t[0] - dx * t[1];
  }

  /** What the wheels are on. */
  under() {
    const b = this.bike, w = this.game.world;
    if (this.way && abs(this.off) < 1.8) return this.spot(this.s).kind;
    const p = this.paths.near(b.x, b.y, 3), q = w.nearestPath(b.x, b.y, 4, b.z), on = q && q.d < q.half + 0.3;
    if (p && (p.d < 2.6 || on)) return p.line.kind;
    if (on) return q.kind;
    const r = w.nearestRoad(b.x, b.y, 1, 12, b.z);
    return r && r.d < r.road.w / 2 + 0.3 ? ROAD : r && r.road.rank >= 3 && r.d < r.road.w / 2 + 2.3 ? FOOT : GRASS;
  }

  // ---------------------------------------------------------------- riding
  /** Where to steer for, a little way ahead, and how sharp the bends are before then. */
  ahead(look, push) {
    const b = this.bike;
    if (this.way) {
      const q = this.spot(this.s + look);
      let bend = 0;
      for (let i = this.near; i < this.near + 2 + b.speed * 0.75 && i < this.bends.length; i++) bend = max(bend, this.bends[i] * 0.85);
      return { x: q.x, y: q.y, bend };
    }
    const T = this.trail;
    this.ending = false;
    if (!T.follow(b, push, this.free > 0)) return null;
    this.ending = T.end && T.left < 9;
    return { ...T.spot(look), top: T.top };
  }

  step(h, I) {
    const b = this.bike, g = this.game, w = g.world, size = b.size, t = this.tale, gas = t?.done ? 0 : I.gas, brake = t?.done ? 1 : I.brake, push = t?.done ? 0 : I.move[0], fast = I.fast && gas > 0, long = LONG * size, F = b.dir;
    let v = b.speed;
    // steering: the player's, and a little help to keep to the path
    this.free = abs(push) > 0.12 ? 0.45 : max(0, this.free - h);
    const help = profile.data.steer ? this.ahead(clamp(1.8 + v * 0.5, 2.4, 6), push) : null, most = min(1 / 2.1, 3.7 / max(v * v, 0.5)), mine = -push * most * mix(1, 0.72, clamp(v / 7, 0, 1));
    this.grip = lean(this.grip, help && !this.free ? 1 : this.way ? 0.35 : 0, h, this.free ? 9 : 2.6);
    let bend = mine;
    if (help) {
      const rx = b.x - F[0] * long * 0.47, ry = b.y - F[1] * long * 0.47, tx = help.x - rx, ty = help.y - ry, side = atan2(F[0] * ty - F[1] * tx, F[0] * tx + F[1] * ty), want = 2 * sin(side) / max(1.6, hypot(tx, ty));
      bend = clamp(want * this.grip * (1 - 0.6 * abs(push)) + mine, -most, most);
    }
    b.steer = lean(b.steer, atan(bend * long), h, 8);

    // how fast: what's right for here, unless you're in a hurry
    const G = GROUND[this.kind], legal = this.limit, hill = -9.8 * sin(b.pitch) * 0.36;
    let top = fast ? 9.1 : min(G.pace, legal ? legal - 0.3 : 99) / 3.6, firm = 1.5;
    if (help) { const bend = help.top ?? sqrt(3.2 / max(help.bend, 0.02)); if (bend < top) { top = bend; if (!this.way) firm = 4; } }
    if (this.way && profile.data.steer) { const end = this.total - this.s - 0.35; if (end < 14) top = min(top, sqrt(max(0, end) * 1.1)); }  // roll up to the end of the ride gently, and stop in the box
    const room = this.room();
    top = min(top, room);
    let a;
    if (brake > 0.05 && v > 0.05) a = -brake * 4.3;
    else if (brake > 0.2) a = -0.9 * (1 - clamp(-v / 0.9, 0, 1));                            // at a stand: roll back a little
    else if (gas > 0.05) a = v < top ? min(fast ? 2.1 : 1.65, (top - v) * 1.6 + 0.3) * gas + hill * 0.6 : -min(firm > 2 ? 3.6 : 2.6, (v - top) * firm + 0.1);
    else a = hill - sign(v) * (0.16 + 0.022 * abs(v) + 0.0035 * v * v) * (this.kind === GRASS ? 3 : 1);
    if (v > room) a = min(a, -4.2);                                                          // nobody gets run over
    const was = v;
    v += a * h;
    if (was > 0 && v < 0 && brake < 0.2) v = 0;
    if (gas <= 0.05 && brake <= 0.2 && abs(v) < 0.22 && abs(hill) < 0.5) v = 0;
    if (brake > 0.05 && was > 0 && v < 0) v = 0;
    b.speed = v;
    b.pedalling = gas > 0.05 && !(brake > 0.05) && v < top + 0.4 && v > -0.05 ? 1 : 0;
    this.drag = lean(this.drag, brake > 0.05 && was > 1 ? brake : 0, h, 10);

    // along the ground, turning about the back wheel
    const back = 0.47 * long, turn = tan(b.steer) / long, rx = b.x - F[0] * back + F[0] * v * h, ry = b.y - F[1] * back + F[1] * v * h;
    b.heading += v * turn * h;
    const D = b.dir, px = b.x, py = b.y;
    b.x = rx + D[0] * back; b.y = ry + D[1] * back;
    b.lean = lean(b.lean, clamp(atan(v * v * turn / 9.8), -0.6, 0.6), h, 6.5);

    // walls, trunks, water and the sides of bridges
    const high = b.z - w.ground(b.x, b.y);
    let hit = 0;
    for (const o of [0.55 * size, -0.4 * size]) {
      const cx = b.x + D[0] * o, cy = b.y + D[1] * o;
      let [qx, qy, moved] = w.pushOut(cx, cy, 0.3, b.z + 1);
      const bank = !this.way && high < 0.6 && w.ramp(qx, qy, b.z);
      if (bank) { qx += bank[0]; qy += bank[1]; moved = true; }
      for (const [tx, ty, wide] of this.trunks) { const dx = qx - tx, dy = qy - ty, d = hypot(dx, dy), r = 0.26 + wide; if (d < r) { qx = tx + dx / max(d, 0.01) * r; qy = ty + dy / max(d, 0.01) * r; moved = true; } }
      if (moved) { const nx = qx - cx, ny = qy - cy; b.x += nx; b.y += ny; hit = max(hit, abs(nx * D[0] + ny * D[1]) / max(hypot(nx, ny), 1e-4)); if (o > 0) b.heading += clamp((D[0] * ny - D[1] * nx) * 0.9, -0.05, 0.05); }
    }
    if (high > 0.9) {                                                                        // up on a bridge: its sides keep you on it
      const p = w.nearestPath(b.x, b.y, 6, b.z);
      if (p && p.d > p.half - 0.32) { const k = (p.half - 0.32) / max(p.d, 0.01); b.x = p.x + (b.x - p.x) * max(0, k); b.y = p.y + (b.y - p.y) * max(0, k); hit = max(hit, 0.15); }
    } else if (high < 0.6 && g.city.water(b.x + D[0] * 0.8, b.y + D[1] * 0.8) && !w.nearestPath(b.x, b.y, 1.5)) { b.x = px - D[0] * 0.02; b.y = py - D[1] * 0.02; hit = 1; b.speed = min(0, b.speed); }
    if (hit) {
      if (hit > 0.5 && abs(v) > 2.6 && this.hit <= 0) { this.hit = 1.2; this.slip('bump'); }
      b.speed *= max(0, 1 - hit * h * 14);
    }

    // up and down
    const f = [b.x + D[0] * 0.5 * size, b.y + D[1] * 0.5 * size], r = [b.x - D[0] * 0.5 * size, b.y - D[1] * 0.5 * size], zf = w.surface(...f, b.z + 0.06, true), zr = w.surface(...r, b.z - 0.06, true);
    b.z = lean(b.z, (zf + zr) / 2 + 0.05, h, 20);
    b.pitch = lean(b.pitch, clamp(atan2(zf - zr, size), -0.35, 0.35), h, 9);
    b.foot = lean(b.foot, abs(b.speed) < 0.45 && gas <= 0.05 ? 1 : 0, h, abs(b.speed) < 0.45 ? 5 : 11);
    b.up = lean(b.up, (fast && v < 8.4 && v > 0.8) || (gas > 0.05 && b.pitch > 0.09 && v < 4) ? 1 : 0, h, 5);
    b.roll(h, b.pedalling);
  }

  /** How fast you can go without running into whoever's in front. */
  room() {
    const b = this.bike;
    let most = 99;
    this.block = null;
    for (const q of this.walkers) {
      if (q.p.hidden) continue;
      const [a, o] = this.rel(q);
      if (a < -0.2 || a > 24 || abs(o) > 0.74) continue;
      const m = sqrt(q.pace ** 2 + 4.6 * max(0, a - 1.9));
      if (a < 21 && !q.heard) this.block = this.block && this.rel(this.block)[0] < a ? this.block : q;
      most = min(most, max(m, a < 1.2 ? 0 : 0.35));
    }
    for (const f of this.friends) {
      const a = f.s - this.s, o = f.off - this.off;
      if (a > 0 && a < 12 && abs(o) < 0.6) most = min(most, sqrt(f.v ** 2 + 4.6 * max(0, a - 2.2)));
    }
    return b.speed < 0 ? 99 : most;
  }

  /** Where someone is from the bike: metres ahead, and metres to the left of its line. */
  rel(q) {
    if (this.way) return [q.s - this.s, q.off - this.off];
    const b = this.bike, d = b.dir, dx = q.p.x - b.x, dy = q.p.y - b.y;
    return [dx * d[0] + dy * d[1], dy * d[0] - dx * d[1]];
  }

  // ---------------------------------------------------------------- the bell
  ring() {
    if (this.rung < 0.25 || !this.bike) return;
    this.rung = 0;
    this.bike.ring();
    if (this.rings++ === 0) {  // as it has been since the first page of the story
      sound.play('bike_bell_stuck', 0.8);
      if (!profile.data.bell) { profile.data.bell = true; this.note(words.told.bell); }
      return;
    }
    sound.play('bike_bell', 0.8);
    for (const q of this.walkers) {
      const [a, o] = this.rel(q);
      if (q.p.hidden || a < -1 || a > 30 || abs(o) > 6 || q.heard) continue;
      q.heard = true;
      q.wait = 0.25 + random() * 0.35;
    }
  }

  // ---------------------------------------------------------------- people on foot
  /** Someone to meet. how: stroll, pair, phone (standing in the way) or toward. */
  person(id, how, off) {
    const p = new Person(this.game, id), v = how === 'phone' ? 0 : how === 'toward' ? 1.15 : 0.95;
    this.game.need(p.ready);
    p.hide(true);
    return { p, how, home: off, off, s: 0, pace: how === 'toward' ? 0 : v, v, way: how === 'toward' ? -1 : 1, heard: false, wait: 0, gone: 0, away: 0, met: false, turn: null };
  }

  /** People along the ride: some strolling, some side by side, one lost in a phone, some coming the other way. */
  meet(cast) {
    const t = this.tale, many = [2, 4, 5, 6][this.game.engine.q.level], names = cast.map((n) => n && story.nameOf(n)), who = OUT.filter((n) => !names.includes(story.nameOf(n))), salt = [...t.id].reduce((n, c) => n + c.charCodeAt(0), 0);
    let k = salt;
    const next = () => who[k++ % who.length];
    for (let i = 0; i < many; i++) {
      let s = this.total * (0.12 + 0.78 * i / many) + (salt * (i + 3)) % 17;
      for (let j = 0; j < 8 && (this.spot(s).kind === ROAD || this.spot(s).h > 0.5 || t.gates.some((q) => s > q.a - 34 && s < q.b + 16)); j++) s += 14;
      if (s > this.total - 26 || this.spot(s).kind === ROAD || t.gates.some((q) => s > q.a - 34 && s < q.b + 16)) continue;
      const how = ['stroll', 'toward', 'pair', 'phone'][(i + salt) % 4];
      for (const off of how === 'pair' ? [0.42, -0.50] : how === 'toward' ? [-1.35] : [how === 'phone' ? -0.12 : -0.22]) { const q = this.person(next(), how, off); q.s = s; this.walkers.push(q); }
    }
  }

  /** On a free ride, someone new now and then, well ahead. */
  company(dt) {
    const T = this.trip, b = this.bike, F = b.dir;
    this.walkers = this.walkers.filter((q) => { const d = hypot(q.p.x - b.x, q.p.y - b.y), [a] = this.rel(q); if (q.p.x && (d > 170 || a < -45)) { q.p.remove(); return false; } return true; });
    if ((T.more -= dt) > 0 || this.walkers.length >= [2, 3, 5, 6][this.game.engine.q.level]) return;
    T.more = 2 + random() * 3;
    const h = this.paths.near(b.x, b.y, 4);
    if (!h) return;
    const at = this.paths.on(h, ...F, (T.d < 5 ? 26 : 85) + random() * 45), how = ['stroll', 'toward', 'pair', 'phone', 'toward'][floor(random() * 5)], names = this.walkers.map((q) => q.p.id), who = OUT.filter((n) => !names.includes(n));
    if (at.end || hypot(at.x - b.x, at.y - b.y) < 20) return;
    const l = at.dir.map((v) => v * at.way);
    for (const off of how === 'pair' ? [0.42, -0.50] : how === 'toward' ? [-1.3] : [-0.1]) {
      const q = this.person(who.splice(floor(random() * who.length), 1)[0], how, off);
      q.at = how === 'toward' ? { ...at, way: -at.way } : at;
      q.face = how === 'toward' ? l.map((v) => -v) : l;
      if (how === 'toward') q.home = q.off = 1.3;  // their left is on your right
      this.walkers.push(q);
    }
  }

  stroll(dt) {
    const w = this.game.world, b = this.bike, eye = this.game.engine.camera.position;
    for (const q of this.walkers) {
      const p = q.p;
      let at, dir;
      if (this.way) {
        const a = q.s - this.s;
        p.hide(a > 135 || a < -70);
        if (p.hidden) continue;
        if (a < 100) q.s += q.v * q.way * dt;
        at = this.flow(q.s);
        dir = at.dir.map((v) => v * q.way);
      } else {
        const n = this.paths.on(q.at, ...q.face, q.v * dt);
        if (n.end) q.face = q.face.map((v) => -v);
        q.at = n; at = n; dir = q.face = n.dir.map((v) => v * n.way);
        p.hide(false);
      }
      const [a, o] = this.rel(q);
      // step aside for a bell, and drift back once the bike has gone
      if (q.heard && !q.away && (q.wait -= dt) <= 0) {
        const L = this.way ? at.dir : dir, free = (to) => { const x = at.x - L[1] * to, y = at.y + L[0] * to; return !w.insideBlock(x, y) && !this.game.city.water(x, y); }, to = q.off > this.off - 1 || !this.way ? 1.25 : -1.5;
        q.away = (free(to) ? to : -to) || 1.25;
        p.face('happy'); p.look(b.who);
      }
      if (q.away && a < -4) { q.away = 0; q.heard = false; p.look(null); if (!q.met) { q.met = true; if (this.way && !this.told.thanks && b.speed > 1) { this.told.thanks = true; this.note(words.told.thanks); } } }
      const to = q.away || q.home, gap = to - q.off, side = abs(gap) > 0.02 ? clamp(gap / dt, -1.05, 1.05) : 0;
      q.off += side * dt;
      // a fright, if somebody flies past without a sound
      if (!q.heard && !q.met && a < 0.6 && a > -1.5 && abs(o) < 1.0 && b.speed > 4.3 && q.how !== 'toward') { q.met = true; p.face('surprised'); p.playOnce('worried'); this.slip('scare'); }
      const l = this.way ? at.dir : dir, x = at.x - l[1] * q.off, y = at.y + l[0] * q.off, move = [dir[0] * q.v - l[1] * side, dir[1] * q.v + l[0] * side], speed = hypot(...move);
      p.x = x; p.y = y;
      p.z = (this.way ? w.ground(x, y) + at.h : w.surface(x, y, p.z || w.ground(x, y) + 1, true)) + 0.05;
      const want = speed > 0.15 ? facing(...move) : q.away ? facing(b.x - x, b.y - y) : facing(l[1] * 0.8 + dir[0] * 0.3, -l[0] * 0.8 + dir[1] * 0.3);
      if (q.turn === null) { q.turn = 1; p.turn = want; }
      p.turn += turnTo(p.turn, want) * min(1, dt * 6);
      if (!p.once) p.play(speed > 0.15 ? 'walk' : q.how === 'phone' && !q.away ? 'phone' : 'idle', true, 0.25, speed > 0.15 ? speed / max(0.5, p.walkSpeed) : 1);
      p.place();
      p.update(dt, eye);
    }
  }

  // ---------------------------------------------------------------- friends, riding ahead to show the way
  lead(dt) {
    const w = this.game.world, t = this.tale, eye = this.game.engine.camera.position, gate = t.gates.find((q) => !q.over), n = this.friends.length, v0 = max(0, this.bike.speed);
    this.friends.forEach((f, i) => {
      const { b } = f, rank = n - 1 - i, end = this.total + 1.7 + floor(i / 2) * 2.1;
      let to = min(this.s + f.gap, end);
      if (gate && !gate.looked && f.s < gate.a + 0.5) to = min(to, gate.a - 1.0 - rank * 2.7);
      const want = to >= end - 0.01 ? min(6, sqrt(max(0, end - f.s) * 2.2)) : clamp(v0 + (to - f.s) * 0.8, 0, 8.3);
      f.v = max(0, f.v + clamp(want - f.v, -3.8 * dt, 1.9 * dt));
      if (f.v < 0.12 && want < 0.2) f.v = 0;
      f.s += f.v * dt;
      f.off = lean(f.off, f.s > this.total - 9 ? (i % 2 ? -1 : 1) * (n > 1 ? 1.0 : 0.95) : i % 2 ? -0.6 : 0, dt, 1.6);  // side by side enough that nobody hides anybody
      const q = this.flow(f.s, f.off), up = this.spot(f.s + 0.5), low = this.spot(f.s - 0.5), z = (s) => w.ground(s.x, s.y) + s.h;
      b.x = q.x; b.y = q.y; b.heading = atan2(q.dir[1], q.dir[0]);
      b.z = lean(b.z, w.surface(q.x, q.y, z(q), true) + 0.05, dt, 20);
      b.pitch = lean(b.pitch, clamp(atan2(z(up) - z(low), 1), -0.35, 0.35), dt, 8);
      b.steer = lean(b.steer, atan(q.bend * LONG), dt, 6);
      b.lean = lean(b.lean, clamp(atan(f.v * f.v * q.bend / 9.8), -0.5, 0.5), dt, 5);
      b.speed = f.v;
      b.foot = lean(b.foot, f.v < 0.4 ? 1 : 0, dt, f.v < 0.4 ? 5 : 9);
      b.up = lean(b.up, f.v > 0.5 && b.pitch > 0.12 ? 1 : 0, dt, 4);
      b.look = gate?.looked === false && f.v < 0.6 && gate.a - f.s < 14 ? sin(this.clock * 1.5 + i) * 48 : 0;
      b.roll(dt, f.v > 0.5 && want > f.v - 0.7 ? 1 : 0);
      b.follow();
      b.who?.update(dt, eye); b.kid?.update(dt, eye);
    });
  }

  // ---------------------------------------------------------------- the story along the way
  speak(by, say, seconds = 2.2 + say.length * 0.05) {
    this.by = by; this.said = say; this.wait = seconds;
    const t = this.tale, id = story.withAge(by, t?.id ?? 'adult');
    for (const f of this.friends) for (const p of [f.b.who, f.b.kid]) p?.talk(p.id === id);
    sound.blip(story.voiceOf(id));
  }
  /** Something Kaki says about riding: in the story, in her own voice; otherwise as a message. */
  note(say) { if (this.tale) this.speak('kaki', say); else this.game.toast(say, 5); }
  slip(kind) {
    if (this.cool > 0) return;
    this.cool = 5;
    this.slips.push(kind);
    sound.play('gentle_fail', 0.6);
    this.note(words.slips[kind]);
  }

  talk(dt) {
    const t = this.tale, L = t.T.lines, way = this.s / this.total;
    if ((this.wait -= dt) > 0) return;
    if (this.said) { this.said = ''; this.wait = 1; for (const f of this.friends) { f.b.who?.talk(false); f.b.kid?.talk(false); } return; }
    if (t.done || this.gate || this.block) return;  // a crossing or someone in the way comes first
    const F = facts.rides[t.id];
    if (!t.fact && F && way > 0.46) { t.fact = true; this.heard = { id: t.id, ...F }; this.speak('kaki', F.kaki); return; }
    const l = L[t.at];
    if (l && way >= t.at * 0.80 / L.length - 0.01 && (t.at === 0 || this.bike.speed > 1)) {
      t.at++;
      this.speak(l.by, l.say);
      const id = story.withAge(l.by, t.id);
      for (const f of this.friends) for (const p of [f.b.who, f.b.kid]) if (p?.id === id) p.face(l.face ?? 'calm');
    }
  }

  /** Roads to cross: stop, look, and the cars wait for you. */
  gates() {
    const t = this.tale, q = t.gates.find((o) => !o.over), T = this.game.traffic, b = this.bike;
    this.gate = null;
    if (!q) { T.crossing = null; return; }
    const d = q.a - this.s, queue = this.friends.length ? 3.2 + this.friends.length * 2.7 : 0;
    if (d < 32) this.gate = q;
    if (!q.looked && d < 5.5 + queue && b.speed < 1.4) { q.looked = true; this.glance = 1; sound.play('success', 0.35); }
    if (!q.looked && d < 0.2) { q.looked = true; this.slip('dash'); }
    T.crossing = q.looked || d < 10 ? q.points : null;
    if (this.s > q.b + 0.6) { q.over = true; T.crossing = null; }
  }

  // ---------------------------------------------------------------- parking
  /** The yellow box, the sign with the code, and two bikes that got here first. */
  box([x, y, dx, dy], side) {
    const g = this.game, w = g.world, at = (u, v) => [x + dx * u - dy * v, y + dy * u + dx * v], pos = [], idx = [], strip = (u0, v0, u1, v1, wide) => {
      const l = hypot(u1 - u0, v1 - v0), n = max(1, ceil(l / 0.6)), nu = -(v1 - v0) / l * wide / 2, nv = (u1 - u0) / l * wide / 2, first = pos.length / 3;
      for (let i = 0; i <= n; i++) for (const s of [1, -1]) { const [px, py] = at(mix(u0, u1, i / n) + nu * s, mix(v0, v1, i / n) + nv * s); pos.push(px - x, w.ground(px, py) + 0.085, y - py); }
      for (let i = 0; i < n; i++) { const k = first + i * 2; idx.push(k, k + 1, k + 3, k, k + 3, k + 2); }
    };
    for (const [a, b, c, d] of [[-1.965, 1, 1.965, 1], [-1.965, -1, 1.965, -1], [-1.9, 0.935, -1.9, -0.935], [1.9, 0.935, 1.9, -0.935]]) strip(a, b, c, d, 0.13);
    for (const u of [-1.2, -0.3, 0.6]) { strip(u, 0.42, u + 0.45, 0, 0.12); strip(u, -0.42, u + 0.45, 0, 0.12); }  // arrows, pointing in
    const n = pos.length / 3, geo = new THREE.BufferGeometry(), fill = (v) => new THREE.BufferAttribute(new Uint8Array(n * 4).map((_, i) => v[i % 4]), 4, true);
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(n * 4).map((_, i) => (i % 4 === 1 ? 127 : 0)), 4, true));
    geo.setAttribute('color', fill([244, 190, 38, 255])); geo.setAttribute('surf', fill([190, 0, 0, 0]));
    geo.setIndex(idx);
    const m = new THREE.Mesh(geo, g.city.mats.both ??= make.model({ both: true }));
    m.position.set(x, 0, -y);
    m.userData.own = geo;
    m.frustumCulled = false;
    g.engine.scene.add(m);
    this.props.push(m);
    const put = (path, u, v, turn) => {
      const [px, py] = at(u, v), o = new THREE.Group();
      o.position.set(px, w.ground(px, py) + 0.03, -py); o.rotation.y = turn;
      g.engine.scene.add(o);
      this.props.push(o);
      g.need(model(path, true)).then((q) => { const b = new THREE.Mesh(q.body, g.city.mats.model); b.renderOrder = ORDER.close; b.layers.enable(NEAR); o.add(b); }).catch((e) => console.warn('model', path, e));
    };
    put('street/BikeSign', 2.25, side * 0.72, facing(-dx, -dy));
    for (const [i, v] of [1.5, 2.15].entries()) put('vehicles/Bicycle', -0.1 - i * 0.12, side * v, facing(dx, dy) + (i ? 0.05 : -0.04));
  }

  /** Is the bike in the box, standing still? */
  parking() {
    const t = this.tale, [x, y, dx, dy] = t.r.rack, b = this.bike, ox = b.x - x, oy = b.y - y, d = b.dir;
    t.u = ox * dx + oy * dy; t.v = oy * dx - ox * dy;
    t.straight = d[0] * dx + d[1] * dy;
    t.inside = abs(t.u) < 1.75 && abs(t.v) < 1.05 && abs(b.speed) < 0.4;
  }

  /** Scan the code, and the ride is over. */
  scan() {
    const t = this.tale, g = this.game;
    if (!t?.inside || t.done) return;
    t.done = true;
    t.neat = abs(t.u) < 1.15 && abs(t.v) < 0.6 && t.straight > 0.93;
    t.stars = 1 + (this.slips.length < 2 ? 1 : 0) + (t.neat ? 1 : 0);
    t.scan = 0;
    this.said = '';
    profile.data.rode = (profile.data.rode ?? 0) + this.total;
    sound.play('bike_stand', 0.8);
    setTimeout(() => sound.play('tap_card'), 520);
  }

  // ---------------------------------------------------------------- every frame
  update(dt, I) {
    const b = this.bike, g = this.game, T = g.traffic, w = g.world;
    if (!this.phase || !b) return;
    this.clock += dt;
    if (I.camera) this.nextView();
    if (I.bell) this.ring();
    if (I.door || (I.use && this.tale?.inside)) this.scan();
    this.rung += dt; this.hit = max(0, this.hit - dt); this.cool = max(0, this.cool - dt);
    if ((this.feel -= dt) <= 0) { this.feel = 0.12; this.kind = this.under(); this.trunks = w.trunks(b.x, b.y, 7, b.z); this.piers = this.cam ? w.piers(b.x, b.y, 15, b.z) : []; }
    const n = clamp(ceil(dt / 0.0167), 1, 4), before = b.speed;
    for (let i = 0; i < n; i++) { this.step(min(dt, 0.1) / n, I); if (this.way) this.track(); }
    b.shake(dt);
    if (this.glance > 0) this.glance = max(0, this.glance - dt / 2.6);
    b.look = this.look();
    if (b.pal) {
      const says = !!this.said && this.by === 'kaki';
      b.palTurn = lean(b.palTurn, says ? 2.7 : 0, dt, 4.5);
      if (says !== b.pal.talking) { b.pal.talk(says); b.pal.face(says && this.cool > 0 ? 'worried' : 'happy'); b.pal.play(says ? 'talk' : 'hover'); }
    }
    if (this.tale?.done) b.stand = min(1, b.stand + dt * 2.6);
    b.follow();
    const eye = g.engine.camera.position;
    b.who?.update(dt, eye); b.kid?.update(dt, eye); b.pal?.update(dt, eye);
    this.stroll(dt);
    T.bike = this.kind === ROAD || this.gate ? [b.x, b.y, b.dir, max(0, b.speed)] : null;
    const limit = this.limit;
    this.over = limit && b.kmh > limit + 4 ? this.over + dt : max(0, this.over - dt * 2);
    if (this.over > 3) { this.over = -5; this.slip('fast'); }
    if (this.kind === FOOT && !this.told.foot && b.speed > 1) { this.told.foot = true; if (!this.gate) this.note(words.told.foot); }
    this.blocked = this.block && b.speed < 5.2 ? this.blocked + dt : 0;
    if (this.tale) {
      this.gates();
      this.lead(dt);
      this.parking();
      this.talk(dt);
      const t = this.tale;
      if (this.left < 55 && !this.told.box && !this.said) { this.told.box = true; this.note(words.told.box); }
      if (t.done && t.scan !== null && (t.scan += dt) > 1.5) { t.scan = null; g.finishRide(t.stars, words.ends[t.stars]); }
    } else this.travel(dt);
    this.fin = this.ending ? 3 : max(0, this.fin - dt);
    this.hint = this.tale?.done ? '' : this.tale?.inside ? 'scan' : this.gate && !this.gate.looked ? 'gate' : this.gate && this.s < this.gate.b ? 'go' : this.block && (this.blocked > 0.2 || this.rel(this.block)[0] < 15) ? 'bell' : this.tale && this.left < 60 ? 'box' : !this.tale && this.fin > 0 ? 'end' : '';
    if (abs(abs(b.kmh) - this.reads) > 0.65) this.reads = Math.round(abs(b.kmh));  // a steady pace between two numbers doesn't flicker
    b.tell(this.reads, limit, this.tale ? (this.left > 950 ? `${(this.left / 1000).toFixed(1)} km` : `${max(0, Math.round(this.left / 10) * 10)} m`) : `${(this.trip.d / 1000).toFixed(1)} km`);
    if (this.drag > 0.6 && before > 4.2 && !this.squealed) { this.squealed = true; sound.play('bike_brake', 0.5); }
    if (this.drag < 0.2) this.squealed = false;
    this.hum();
  }

  /** On a free ride: how far, how long, which path, and what there is to learn close by. */
  travel(dt) {
    const T = this.trip, b = this.bike, d = abs(b.speed) * dt;
    T.d += d;
    if (b.speed > 0.3) T.t += dt;
    profile.data.rode = (profile.data.rode ?? 0) + d;
    this.company(dt);
    const fact = T.on > 60 ? pathFact(T.path) : null;
    if (fact !== T.fact) { T.fact = fact; T.tell = 12; } else if (!this.hint) T.tell -= dt;
    if ((T.look -= dt) > 0) return;
    T.look = 0.6;
    const p = this.paths.near(b.x, b.y, 6), name = p?.line.name || '';
    if (name !== T.path) { T.path = name; T.on = 0; }
    T.on += b.speed * 0.6;
    if (name && T.on > 200) { const done = profile.data.paths ??= []; if (!done.includes(name) && this.list.some((q) => q.n === name)) { done.push(name); profile.save(); } }
    let best = 130;
    T.place = null;
    for (const q of this.game.world.places) {
      if (q.s === 'town') continue;
      const far = hypot(q.x - b.x, q.y - b.y);
      if (far < 95) T.seen.add(q);
      if (far < best) { best = far; T.place = q; }
    }
    if (T.place) { const o = [T.place.x - b.x, T.place.y - b.y], D = b.dir, a = o[0] * D[0] + o[1] * D[1], l = o[1] * D[0] - o[0] * D[1]; T.side = a > abs(l) * 1.7 ? 'Ahead' : l > 0 ? 'On your left' : 'On your right'; }
  }

  hum() {
    const b = this.bike, g = this.game, v = abs(b.speed), on = this.phase && !g.held && !g.waiting, rough = this.kind === GRASS ? 1.35 : 1;
    this.rolling(on ? clamp(v / 7, 0, 1) ** 0.8 * 0.55 * rough : 0, 0.7 + 0.5 * clamp(v / 8, 0, 1.2));
    this.ticking(on && !b.pedalling && v > 0.5 ? 0.3 + 0.25 * clamp(v / 7, 0, 1) : 0, clamp(v / 5, 0.25, 1.7));
  }
  hush() { this.rolling(0); this.ticking(0); }

  // ---------------------------------------------------------------- where you look from
  nextView() { this.setView((this.cam + 1) % 3); }
  setView(n) {
    this.cam = n; this.yaw = this.pitch = 0;
    this.chase = this.bike?.heading ?? 0;
    this.bike?.see(n === 0);
    profile.data.bikeCam = n; profile.save();
    this.game.jump = true;
  }
  /** Right, left, and right again before a road. */
  look() { const t = 1 - this.glance; return this.glance > 0 && this.bike.speed < 2.4 ? (t < 0.33 ? -sin(t / 0.33 * PI) : t < 0.7 ? sin((t - 0.33) / 0.37 * PI) : -sin((t - 0.7) / 0.3 * PI)) * 55 : 0; }

  camera(dt, I) {
    const g = this.game, b = this.bike, w = g.world, calm = profile.data.calm, tall = g.tall, size = b.size, deg = b.heading / rad;
    if (I.look[0] || I.look[1]) { this.yaw = clamp(this.yaw - I.look[0], -165, 165); this.pitch = clamp(this.pitch - I.look[1], -45, 40); this.hold = 1.6; } else if ((this.hold -= dt) < 0) { this.yaw = lean(this.yaw, 0, dt, 2.2); this.pitch = lean(this.pitch, 0, dt, 2.2); }
    const quick = clamp((b.kmh - 18) / 16, 0, 1) * (calm ? 0 : 1);
    if (this.cam === 0) {
      // Your eyes: they lean a little less than the bike does, and look into the corner.
      const f = smooth(clamp(b.foot, 0, 1)), sway = calm ? 0 : sin(b.crank) * b.pump * 0.010 + sin(b.crank) * b.up * 0.020, bob = calm ? 0 : abs(cos(b.crank)) * b.pump * 0.006 + abs(cos(b.crank)) * b.up * 0.022, tip = -b.tilt.rotation.z, at = [0.0 + sway, (1.505 + b.up * 0.06) * size - f * 0.02 + bob, (-0.425 + b.up * 0.16) * size];
      const p = b.spot(at[0] + sin(tip * 0.7) * at[1] * 0.75, at[1] * (tall ? 1.06 : 1), at[2] - (tall ? 0.16 : 0), true);
      this.turning = lean(this.turning ?? 0, b.steer / rad * 0.45, dt, 4);
      const yaw = deg + this.yaw + this.turning + this.look() * (calm ? 0 : 0.5), pitch = (tall ? -19 : -16) + b.pitch / rad * 0.75 + this.pitch;
            return { at: p, look: aim(yaw, pitch), fov: g.across((tall ? 75 : 84) + quick * 5), roll: calm ? 0 : tip * 0.42, ease: 1e9 };  // on an upright screen, not so wide that you'd see your own shoulders
    }
    // Behind, swinging round after the bike.
    this.chase += turnTo(this.chase, b.heading) * min(1, dt * (b.speed > 1 ? 3 : 1.2));
    const far = (this.cam === 1 ? 4.7 : 11) * (tall ? 1.15 : 1), high = this.cam === 1 ? 2.05 : 5.2, yaw = this.chase / rad + this.yaw, r = aim(yaw, this.pitch), pivot = [b.x, b.y, b.z + 1.25 * size];
    let at = [pivot[0] - r[0] * far, pivot[1] - r[1] * far, pivot[2] - r[2] * far + high - 1.1];
    for (let i = 1; i <= 8; i++) { const q = pivot.map((v, k) => mix(v, at[k], i / 8)); if (w.insideBlock(q[0], q[1]) && q[2] < w.roofNear(q[0], q[1], 0.4) + 0.4) { at = pivot.map((v, k) => mix(v, at[k], max(0.3, (i - 1) / 8))); at[2] += 0.7; break; } }
    let near = 1;  // come closer, rather than look at the back of a pillar
    for (const [px, py, wide] of this.piers) {
      const dx = at[0] - pivot[0], dy = at[1] - pivot[1], l = hypot(dx, dy) || 1, t = ((px - pivot[0]) * dx + (py - pivot[1]) * dy) / l;
      if (t > wide + 0.6 && t < l + wide + 0.5 && abs((px - pivot[0]) * dy - (py - pivot[1]) * dx) / l < wide + 0.45) near = min(near, max(0.2, (t - wide - 0.55) / l));
    }
    if (near < 1) at = pivot.map((v, k) => mix(v, at[k], near));
    for (let i = 1; i <= 5; i++) { const top = w.overhead(mix(pivot[0], at[0], i / 5), mix(pivot[1], at[1], i / 5), b.z, 1.7); if (top < 1e5) at[2] = min(at[2], pivot[2] + max(0.1, top - pivot[2]) / (i / 5)); }  // look under a bridge, not through it
    at[2] = max(at[2], w.surface(at[0], at[1], b.z, true) + 0.7);
    const f = aim(yaw, 0), to = [b.x + f[0] * (this.cam === 1 ? 3.2 : 6), b.y + f[1] * (this.cam === 1 ? 3.2 : 6), b.z + (this.cam === 1 ? 1.15 : 0.8)];
    return { at, look: norm(to.map((v, k) => v - at[k])), fov: g.across(62 + quick * 6), roll: 0, ease: this.cam === 1 ? 9 : 6 };
  }

  lights() { return [...(this.bike?.lamps() ?? []), ...(this.friends[0]?.b.lamps() ?? [])]; }
}
