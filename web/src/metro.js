// Taking the MRT: wait on a platform, get on, watch the island go by (or the tunnel), get off, change, walk out.
// The journey's rides and free exploring both use this. The screens read its state and call its commands.
import { Mesh, Vector3 } from 'three';
import { FLOOR, run } from './rail.js';
import { MyTrain } from './mytrain.js';
import { Net } from './net.js';
import { parcel } from './parcels.js';
import { Person, lean, turnTo } from './people.js';
import { profile } from './profile.js';
import { sound } from './sound.js';
import { Halt } from './station.js';
import * as story from './story.js';
import mrt from './mrt.json';
import { HALL, Tunnel } from './tunnel.js';

const { min, max, abs, sin, cos, hypot, atan2, PI, floor } = Math, rad = PI / 180;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => t * t * (3 - 2 * t), mix = (a, b, t) => a + (b - a) * t, mix3 = (a, b, t) => a.map((v, i) => mix(v, b[i], t));
const norm = (v) => { const l = hypot(...v) || 1; return v.map((c) => c / l); }, sub = (a, b) => a.map((v, i) => v - b[i]);
const aim = (yaw, pitch) => [cos(yaw * rad) * cos(pitch * rad), sin(yaw * rad) * cos(pitch * rad), sin(pitch * rad)];
const SEAT = { mrt: [-0.98, 2.36, 0.1], lrt: [-0.80, 2.32, 0.1] }, BESIDE = { mrt: [0.02, 2.62, -2.55], lrt: [0, 2.5, -2.95] }, FRONT = { mrt: [0, 2.62, 10.95], lrt: [0, 2.42, 5.0] };
export const VIEWS = ['From your seat', 'Out of the front', 'From outside', 'From above'];
export const mrtStory = mrt;

export class Metro {
  constructor(game, rail, trains) {
    Object.assign(this, { game, rail, trains, train: new MyTrain(game, rail), tunnel: new Tunnel(game, rail), net: new Net(game, rail), halt: null, phase: '', stop: null, from: null, d: 0, speed: 0, leg: null, doors: 0, doorGoal: 0, rest: 0, rate: 1, cam: 0, yaw: 0, pitch: 0, hold: 0, dark: 0, clock: 0, glide: null, eye: null, hands: false, tale: null, line: null, station: null, said: '', stoppedAt: null, gaze: null, spare: new Vector3() });
    this.whirr = sound.loop('train_run_loop'); this.rumble = sound.loop('train_tunnel_loop');
    // The tunnel and the map of the lines have materials of their own. Made ready now, they don't stop the game when they're first seen.
    const { renderer, camera, scene } = game.engine;
    for (const o of [this.net.root, this.tunnel.sample()]) renderer.compileAsync(o, camera, scene).catch(() => {});
  }

  get on() { return !!this.phase; }
  /** On the train, rather than looking at the map or standing on a platform. */
  get aboard() { return this.phase === 'ride' || this.phase === 'stop'; }
  get service() { return this.stop?.service; }
  get next() { return this.stop && this.rail.after(this.stop); }
  /** What the screen depends on: it's built again when this changes. */
  get scene() {
    if (!this.phase) return '';
    if (this.phase === 'plan') return `plan|${this.line?.id}|${this.station?.i}`;
    const t = this.tale;
    return t ? `tale|${t.ask}|${t.picked}` : `roam|${this.phase === 'boarding' ? 'ride' : this.phase === 'leaving' ? 'off' : this.phase}|${this.hands}|${this.phase === 'off' ? this.station.i : this.stop?.station.i}`;
  }
  get kmh() { return this.speed * 3.6; }
  /** Metres to the stop ahead. */
  get togo() { return this.stop ? max(0, this.target - this.d) : 0; }
  get at() { const o = this.rail.at(this.service, this.d); return [o.x, o.y]; }

  // ---------------------------------------------------------------- coming and going
  /** The map of the network, to choose a station from. */
  plan(line = null, station = null) {
    this.leave();
    this.phase = 'plan';
    this.net.show(true);
    this.look(line, station);
  }
  look(line, station) { this.line = line; this.station = station; this.net.pick(line, station); }

  /** Clears everything away. */
  leave() {
    this.phase = '';
    this.setHalt(null);
    this.net.show(false);
    this.train.root.visible = false;
    this.tunnel.update(null);
    this.trains.skip = null; this.trains.only = null;
    this.endTale();
    this.part();
    Object.assign(this, { stop: null, from: null, hands: false, rate: 1, said: '', dark: 0, speed: 0 });
    this.hush();
    sound.around = 1;
  }

  setHalt(stop, skip = this.tale?.skip ?? []) {
    if (this.halt?.stop === stop) return;
    this.halt?.remove();
    this.halt = stop ? new Halt(this.game, this.rail, stop, skip) : null;
    if (stop) this.halt.keepClear = this.door(stop) + this.halt.w * 1.5;  // nobody waits where you'll be standing
  }

  /** Where along the platform your own door opens. */
  door(stop) { const { line, half } = stop.service; return (half - (this.train.mine + 0.5) * line.car + (line.kind === 'mrt' ? 2.65 : 3)) * this.halt.w; }

  /** Stand on a platform. The next train is a few seconds away, or already there if the line starts here. */
  wait(stop, keep = false) {
    const { train, rail: R } = this, v = stop.service;
    if (!keep) this.net.show(false);
    this.line = v.line; this.station = stop.station;
    train.mine = v.line.cars > 2 ? 1 : 0;
    this.setHalt(stop);
    this.game.need(Promise.resolve(train.use(v)));
    if (!this.tale) this.meet(stop.station.i + Math.floor(this.trains.clock / 60));
    train.root.visible = true;
    train.map.set(stop, false);
    Object.assign(this, { stop, from: null, target: stop.d, doors: 0, doorGoal: 0, rest: 0, rate: 1, cam: 0, yaw: 0, pitch: 0, hold: 0, phase: 'wait', clock: 0, eye: null, glide: null, stoppedAt: null, hands: false, said: '' });
    const room = v.loop ? 1e9 : stop.d - v.half - 15;
    if (room < 200) { this.d = stop.d; this.speed = 0; this.leg = null; this.arrived(); } else { const r = run(min(room, 900), v.line.speed / 3.6 * 0.8); this.leg = { r, t: r.total - 10, from: stop.d - min(room, 900) }; this.d = this.leg.from + r.at(this.leg.t); }
    train.d = this.d;
    train.follow(); train.open(0, 0);
    this.dark = stop.up ? 0 : 1;
  }

  /** A few people to sit across from when you're just out for a ride. */
  async meet(salt) {
    this.part();
    const g = this.game, all = ['mdm_siti', 'arjun', 'hui_min', 'mr_yeo', 'nur_aisyah_21', 'daniel_15', 'mr_suresh', 'priya_10', 'wei_jie_21', 'mdm_chua', 'ms_goh', 'prof_ong'], n = [1, 2, 3, 3][g.engine.q.level], ids = Array.from({ length: n }, (_, i) => all[(salt + i * 5) % all.length]), own = this.company = [], where = [[3], [1, 4], [1, 3, 5]][n - 1];
    this.train.skip = ids.map((id) => id.replace(/_\d+$/, ''));
    await this.train.ready;
    if (this.company !== own || !this.on) return;
    ids.forEach((id, i) => { const p = new Person(g, id); g.need(p.ready); this.train.seat(p, 1, where[i], i === 1 ? 'sit_write' : 'sit_idle'); own.push(p); });
    this.train.fill();
  }
  part() {
    for (const p of this.company ?? []) p.remove();
    this.train.story = this.train.story.filter((p) => !this.company?.includes(p));
    this.company = null;
  }

  /** The train has come to a stand at `stop`. */
  arrived() {
    const s = this.stop;
    this.speed = 0;
    this.leg = null;
    this.stoppedAt = s;
    this.doorGoal = 1;
    this.rest = 0;
    this.train.map.set(s, false);
    sound.play('train_doors', 0.8);
    if (this.phase === 'ride') { this.phase = 'stop'; this.game.metroArrived?.(s); } else this.phase = 'here';
  }

  /** On through the doors and into a seat. */
  board() {
    if (this.phase !== 'here' || this.doors < 0.8) return;
    const { train } = this, c = train.mine, k = this.service.line.kind, z = k === 'mrt' ? 2.65 : 3, side = this.stop.way, door = train.spot(c, side * 1.9, FLOOR + 1.52, z), inside = train.spot(c, side * 0.25, FLOOR + 1.5, z - 0.5), seat = train.spot(c, ...this.seat()), V = this.game.view;
    this.glide = { t: 0, span: 3, path: [V.at, door, inside, seat], look: [V.look, train.way(c, -side, -0.05, 0), train.way(c, -side * 0.6, -0.05, -1), this.lookSeat()] };
    this.phase = 'boarding';
    this.yaw = this.pitch = 0;
    sound.play('step_2', 0.4); setTimeout(() => sound.play('step_4', 0.4), 600);
  }

  /** Off at the station the train is standing at. */
  getOff() {
    if (this.phase !== 'stop' || this.doors < 0.8) return;
    const { train } = this, c = train.mine, k = this.service.line.kind, z = k === 'mrt' ? 2.65 : 3, side = this.stop.way, V = this.game.view;
    this.cam = 0;
    this.glide = { t: 0, span: 2.8, path: [V.at, train.spot(c, side * 0.25, FLOOR + 1.5, z - 0.5), train.spot(c, side * 1.9, FLOOR + 1.52, z), this.stand().at], look: [V.look, train.way(c, side * 0.5, 0, 1), train.way(c, side, 0, 0), this.stand().look] };
    this.phase = 'leaving';
    this.yaw = this.pitch = 0;
    this.said = '';
    this.station = this.stop.station;
    sound.play('step_1', 0.4); setTimeout(() => sound.play('step_3', 0.4), 700);
  }

  /** To another platform at the same station. */
  change(stop) { this.game.fadeThrough(() => { this.wait(stop); this.game.jump = true; }, 0.4); }

  setView(n) { this.cam = n; this.yaw = this.pitch = 0; this.eye = null; }
  nextView() { const was = this.view(); do this.setView((this.cam + 1) % 4); while (this.view() === was); }
  faster() { this.rate = this.rate >= 4 ? 1 : this.rate * 2; }
  takeControls(on = !this.hands) { this.hands = on; this.rate = 1; if (on) { this.leg = null; this.setView(1); } else if (this.phase === 'ride') this.cruise(); }

  /** Picks up the automatic run from wherever the train is now. */
  cruise() {
    const v = this.service, left = this.target - this.d, top = min(v.line.speed / 3.6 * 0.86, 9 + this.gap / 90);
    // A run that starts from standstill further back, so the speed now fits.
    const r = run(max(left + this.speed ** 2 / 2, 2), top);
    this.leg = { r, t: this.speed, from: this.target - max(left + this.speed ** 2 / 2, 2) };
  }

  /** Doors shut, and away. */
  depart() {
    const { rail: R } = this, a = this.stop, b = R.after(a);
    if (!b) return;
    const v = a.service;
    this.from = a;
    this.stop = b;
    this.gap = v.loop ? ((b.d - this.d) % v.length + v.length) % v.length || v.length : b.d - this.d;
    this.target = this.d + this.gap;
    this.phase = 'ride';
    this.stoppedAt = null;
    this.train.map.set(b, true);
    this.leg = null;
    if (!this.hands) this.cruise();
  }

  // ---------------------------------------------------------------- the journey
  /** A ride of the story: from one stop to another, with friends across the aisle. */
  begin(id) {
    const [n, a, b] = this.rail.rides[id], v = this.rail.services[n], from = v.stops[a], to = v.stops[b], T = mrt.rides[id], who = [...new Set(T.lines.map((l) => story.withAge(l.by, id)))].filter((w) => w !== 'captain' && w !== 'kaki'), skip = [...who, T.guest].map((w) => w.replace(/_\d+$/, ''));
    this.leave();
    const total = v.loop ? ((to.d - from.d) % v.length + v.length) % v.length : to.d - from.d;
    this.tale = { id, from, to, T, who, skip, total, at: 0, ask: true, picked: -1, right: false, said: '', by: '', wait: 0, friends: [], kaki: null, guest: null, seat: '', seatClock: 0, stars: 0, done: false, options: [] };
    // Which train? The ways to go from here on this line, in the order of their platforms. Where a line begins there's only one, so other lines join in.
    const all = this.rail.boards(from.station), line = all.filter((o) => o.line === v.line), ways = line.length > 1 ? line : [...line, ...all.filter((o) => o.line !== v.line)], mine = ways.find((o) => o.stop === from || o.others.includes(from));
    this.tale.options = [mine, ...ways.filter((o) => o !== mine)].slice(0, 3).map((o) => ({ stop: o === mine ? from : o.stop, next: o.next, good: o === mine })).sort((p, q) => (p.stop.letter || p.stop.service.to).localeCompare(q.stop.letter || q.stop.service.to));
    this.train.skip = skip;
    this.wait(from);
    this.train.fill(skip);
    this.trains.skip = { service: v, d: this.d };
    this.settle();
  }

  /** The friends, already in their seats when the train comes in. */
  async settle() {
    const t = this.tale, g = this.game;
    await this.train.ready;
    if (this.tale !== t) return;
    const n = t.who.length, kids = t.who.map((w) => story.people[w]?.tall ?? 1.6);
    t.who.forEach((w, i) => {
      const p = new Person(g, w);
      g.need(p.ready);
      this.train.seat(p, 1, TOGETHER[n][i], i % 3 === 1 ? 'sit_type' : 'sit_idle');
      t.friends.push(p);
    });
    t.friends.forEach((p, i) => p.look(t.friends[(i + 1) % n] === p ? null : t.friends[(i + 1) % n]));
    const k = t.kaki = new Person(g, 'kaki');
    g.need(k.ready);
    this.train.stand(k, 0.66, 0.98, -PI * 0.56, 'hover');
    k.group.position.y = FLOOR + (max(...kids) < 1.3 ? 1.12 : 1.30);
    const q = t.guest = new Person(g, t.T.guest);
    g.need(q.ready);
    q.hide(true);
    // what they've brought with them stands on the floor
    const p = t.parcel = new Mesh(parcel(t.T.brought), g.city.mats.model), car = this.train.cars[this.train.mine];
    p.position.set(0.44, FLOOR, 1.42);
    p.rotation.y = -PI * 0.5;
    p.visible = false;
    car.group.add(p);
  }

  endTale() {
    const t = this.tale;
    if (!t) return;
    for (const p of [...t.friends, t.kaki, t.guest]) p?.remove();
    t.parcel?.removeFromParent();
    t.parcel?.geometry.dispose();
    this.train.story = [];
    this.train.skip = [];
    this.tale = null;
  }

  /** An answer to "which platform?". */
  answer(i) {
    const t = this.tale, o = t?.options[i];
    if (!o || !t.ask || t.picked >= 0) return;
    t.picked = i;
    t.right = o.good;
    sound.play(o.good ? 'success' : 'gentle_fail', 0.7);
  }
  goOn() { const t = this.tale; if (t?.ask && t.picked >= 0) t.ask = false; }

  /** Give up your seat to whoever has just got on. */
  giveSeat() {
    const t = this.tale;
    if (t?.seat !== 'asked') return;
    t.seat = 'given';
    t.seatClock = 0;
    const g = t.guest.group, k = t.kaki.group, lap = /box|cooker|books|painting/.test(t.T.brought), had = t.parcel?.position.clone();
    t.swap = { from: [g.position.x, g.position.z], turn: g.rotation.y, down: false, lap, had, held: t.parcel?.rotation.y, kaki: [k.position.x, k.position.z, k.rotation.y] };
    t.guest.play('walk', true, 0.15, 1.5);
    t.guest.face('happy');
    for (const p of t.friends) p.look(t.guest);
    t.by = t.T.guest; t.said = t.T.thanks; t.wait = 4.2;
    sound.play('success', 0.6);
  }

  /** While you step back to the end of the bench, they come over, turn round and sit down in your place. */
  swapPlaces(dt) {
    const t = this.tale, s = t.swap, at = t.seatClock += dt, part = (a, b) => smooth(clamp((at - a) / (b - a), 0, 1));
    if (!s) return;
    const g = t.guest, before = [-0.52, 0.06], walk = part(0, 0.62);
    if (at < 0.55) {
      const to = atan2(before[0] - s.from[0], before[1] - s.from[1]);
      g.group.position.set(mix(s.from[0], before[0], walk), FLOOR, mix(s.from[1], before[1], walk));
      g.group.rotation.y = s.turn + turnTo(s.turn, to) * walk;
    } else {
      if (!s.down) {
        s.down = true;
        s.stood = [g.group.position.x, g.group.position.y, g.group.position.z, g.group.rotation.y];
        this.train.story = this.train.story.filter((p) => p !== g);
        this.train.seat(g, -1, 3, 'sit_idle', 0.42);
        s.sat = [g.group.position.x, g.group.position.y, g.group.position.z, g.group.rotation.y];
      }
      const k = part(0.55, 1.1), [x, y, z] = mix3(s.stood.slice(0, 3), s.sat.slice(0, 3), k);
      g.group.position.set(x, y, z);
      g.group.rotation.y = s.stood[3] + turnTo(s.stood[3], s.sat[3]) * k;
    }
    if (t.parcel) {
      const k = part(0.1, 1), seat = this.service.line.kind === 'mrt' ? -1.18 : -0.97, [x, y, z] = mix3([s.had.x, s.had.y, s.had.z], s.lap ? [seat + 0.30, FLOOR + 0.60, 0] : [-0.60, FLOOR, 0.50], k);
      t.parcel.position.set(x, y, z);
      t.parcel.rotation.y = s.held + turnTo(s.held, PI * 0.5) * k;
    }
    const k = part(0.1, 1.3), c = t.kaki.group, [x, z] = mix3(s.kaki.slice(0, 2), [0.3, 1.5], k);
    c.position.x = x; c.position.z = z;
    c.rotation.y = s.kaki[2] + turnTo(s.kaki[2], PI) * k;
    if (at > 1.4) t.swap = null;
  }

  updateTale(dt) {
    const t = this.tale, g = this.game;
    t.kaki && (t.kaki.group.position.y += sin(this.clock * 1.9) * 0.0006);
    if (this.phase === 'here' && !t.ask && this.doors > 0.95 && this.rest > 1.1) this.board();
    if (!this.aboard || this.glide) return;
    if (t.seat === 'given') this.swapPlaces(dt);
    const total = t.total, way = clamp(1 - this.left() / total, 0, 1), L = t.T.lines;
    // Someone who needs the seat more gets on: with you, or at the stop in between.
    if (!t.seat && ((this.phase === 'ride' && way > 0.24) || (this.phase === 'stop' && this.stop !== t.to && this.rest > 1.5))) {
      t.seat = 'asked';
      t.seatClock = 0;
      t.guest.hide(false);
      // big things are carried in both arms, bags hang from a hand
      const held = /box|cooker|books|painting/.test(t.T.brought), [x, z, turn] = [0.12, 1.5, -PI * 0.62];
      this.train.stand(t.guest, x, z, turn, held ? 'read' : 'idle');
      if (t.parcel) { t.parcel.visible = true; t.parcel.position.set(x + sin(turn) * (held ? 0.31 : 0.08), FLOOR + (held ? 0.90 : t.T.brought === 'trolley' ? 0 : 0.34), z + cos(turn) * (held ? 0.31 : 0.08) - (held ? 0 : 0.30)); t.parcel.rotation.y = turn; }
      for (const p of t.friends) p.look(t.guest);
      sound.play('notice_ping', 0.5);
    }
    if (t.seat === 'asked' && (t.seatClock += dt) > 16) { t.seat = 'missed'; const p = t.friends[0]; t.by = p ? p.id : 'kaki'; t.said = t.T.missed; t.wait = 4; for (const q of t.friends) q.look(null); }
    if ((t.wait -= dt) <= 0) {
      if (t.said) { t.said = ''; t.wait = 0.9; for (const p of t.friends) { p.talk(false); if (p.rest === 'sit_idle') p.play('sit_idle'); } t.kaki?.talk(false); } else if (L[t.at] && t.seat !== 'asked' && way >= t.at * 0.86 / L.length - 0.01) {
        const l = L[t.at++], id = story.withAge(l.by, t.id), who = l.by === 'kaki' ? t.kaki : t.friends.find((p) => p.id === id);
        t.by = l.by; t.said = l.say;
        t.wait = 2.1 + l.say.length * 0.05;
        if (who) { who.talk(true); who.face(l.face ?? 'calm'); for (const p of t.friends) p.look(p === who ? null : who); }
        sound.blip(story.voiceOf(id));
      }
    }
    if (this.phase === 'stop' && this.stop === t.to && this.doors > 0.95 && this.rest > 1.2 && !t.done) {
      t.done = true;
      t.stars = 1 + (t.right ? 1 : 0) + (t.seat === 'given' ? 1 : 0);
      g.finishRide(t.stars, t.stars === 3 ? 'The right platform, a kind word, and here on time.' : t.seat !== 'given' ? "We're here. Next time, look up when the doors open: someone may need that seat." : "We're here. Next time, read the last stop on the sign first.");
    }
  }

  /** Metres still to go to the end of the story's ride. */
  left() { const t = this.tale, v = t.to.service, d = v.loop ? ((t.to.d - this.d) % v.length + v.length) % v.length : t.to.d - this.d; return v.loop && d > t.total + 50 ? 0 : max(0, d); }

  // ---------------------------------------------------------------- every frame
  update(dt, I) {
    this.clock += dt;
    const { train, game: g } = this;
    if (this.phase === 'plan' || !this.phase) return;
    const v = this.service, step = dt * (this.phase === 'ride' ? this.rate : 1);
    if (I.camera && this.aboard && !this.glide) this.nextView();

    // moving
    if (this.hands && this.phase === 'ride') this.drive(dt, I);
    else if (this.leg) {
      if (!(this.tale?.ask && this.leg.t > this.leg.r.total - 9.5)) this.leg.t += step;  // the story's train waits for an answer
      const was = this.d;
      this.d = this.leg.from + this.leg.r.at(this.leg.t);
      this.speed = dt > 0 ? (this.d - was) / max(step, 1e-4) : 0;
      if (this.leg.t >= this.leg.r.total) { this.d = this.target; this.arrived(); }
    }
    // doors, and how long to stand
    const was = this.doors;
    this.doors = clamp(this.doors + clamp(this.doorGoal - this.doors, -dt / 1.5, dt / 1.5), 0, 1);
    if (was !== this.doors || this.doors > 0) { const s = this.stop.way; train.open(s > 0 ? this.doors : 0, s < 0 ? this.doors : 0); this.halt?.stop === this.stop && this.halt.open(smooth(this.doors)); }
    if (this.phase === 'here' || this.phase === 'stop') this.rest += dt;
    if (this.phase === 'stop' && !this.glide && !this.tale?.done) {
      const stay = this.tale ? 5.5 : 9 / min(this.rate, 2), more = this.next && !(this.tale && this.stop === this.tale.to);
      if (more && this.rest > stay && this.doorGoal && this.tale?.seat !== 'asked') { this.doorGoal = 0; sound.play('train_doors', 0.8); }
      if (more && !this.doorGoal && this.doors <= 0) this.depart();
    }
    if (this.glide) {
      this.glide.t += dt / this.glide.span;
      if (this.glide.t >= 1) {
        this.glide = null;
        this.eye = null;
        if (this.phase === 'boarding') { this.phase = 'stop'; this.rest = 99; if (this.tale) this.rest = 0; if (!this.next) this.rest = 0; } else { this.phase = 'off'; this.clock = 0; }
      }
    }
    // after you've got off, the train goes on without you
    if (this.phase === 'off' && this.clock > 2.5 && this.stoppedAt) {
      if (this.doorGoal) { this.doorGoal = 0; sound.play('train_doors', 0.6); }
      if (this.doors <= 0 && this.next) { const r = run(1400, v.line.speed / 3.6 * 0.8); this.away ??= { r, t: 0, from: this.d }; this.away.t += dt; this.d = this.away.from + r.at(this.away.t); this.speed = (r.at(this.away.t) - r.at(this.away.t - dt)) / max(dt, 1e-4); if (this.away.t > 26) { this.stoppedAt = null; this.train.root.visible = false; this.speed = 0; } }
    } else this.away = null;

    train.d = this.d;
    train.follow(dt, abs(this.speed));
    this.trains.skip = this.train.root.visible ? { service: v, d: this.rail.wrap(v, this.d) } : null;
    // the station behind goes once it's out of sight, and the one ahead appears well before we get there
    if (this.phase === 'ride') {
      const gone = this.from ? this.gap - this.togo : 1e9, clear = v.half + HALL + 60;
      if (this.halt && this.halt.stop !== this.stop && gone > min(clear, this.gap * 0.6)) this.setHalt(null);
      if (!this.halt && this.togo < 700) this.setHalt(this.stop);
    }
    if (this.halt?.clock) {
      const s = this.halt.stop, here = this.stoppedAt === s, wait = this.stop === s && this.leg ? this.leg.r.total - this.leg.t : this.rail.wait(s, this.trains.clock);
      this.halt.clock.say(here ? 'Here now' : wait < 45 ? 'Arriving' : `${max(1, Math.round(wait / 60))} min`);
    }
    if (this.tale) this.updateTale(dt);
    const over = this.aboard && this.view() === 3;
    if (over !== this.net.root.visible) { this.net.show(over); if (over) this.net.pick(v.line, this.stop.station); }
    for (const p of train.story) p.update(dt, g.engine.camera.position);
    this.hum(dt);
  }

  /** With your own hands on the controls. */
  drive(dt, I) {
    const v = this.service, top = v.line.speed / 3.6 * 0.9, edge = v.loop ? 1e9 : v.length - v.half - 6;
    let a = I.gas * 1.05 * (1 - (this.speed / top) ** 4) - I.brake * 1.35 - (I.gas ? 0 : 0.03 + 0.0015 * this.speed);
    if (this.speed <= 0.02 && !I.gas) a = I.brake > 0.5 && this.d - this.target > 1 ? -0.6 : 0;  // too far: back up, gently
    if (edge - this.d < this.speed ** 2 / 2.4 + 2) a = -1.3;
    const was = this.speed;
    this.speed += a * dt;
    if (was > 0 && this.speed < 0) this.speed = 0;
    this.speed = clamp(this.speed, -1.6, top);
    if (!I.brake && this.speed < 0) this.speed = 0;
    this.d += this.speed * dt;
    const off = this.d - this.target;
    if (abs(this.speed) < 0.05 && abs(off) < 1.5) {
      this.said = abs(off) < 0.35 ? 'Right on the mark.' : `${abs(off).toFixed(1)} m ${off > 0 ? 'past' : 'short of'} the mark. Close enough for the doors.`;
      sound.play(abs(off) < 0.35 ? 'star_3' : 'star_1', 0.7);
      this.arrived();
    } else if (off > 25) { this.said = `We went past ${this.stop.station.name}. On to the next one.`; this.stoppedAt = null; const at = this.d; this.depart(); this.gap = this.target - at; }
  }

  hum() {
    const g = this.game, on = this.train.root.visible && !g.held && !g.waiting, s = abs(this.speed), in_ = this.aboard && this.cam < 2, near = this.aboard || this.phase === 'boarding' ? 1 : clamp(1 - hypot(...sub([...this.at, 0], [...g.view.at.slice(0, 2), 0])) / 160, 0, 1);
    this.whirr(on ? clamp(s / 16, 0, 1) * 0.5 * near : 0, 0.55 + 0.75 * clamp(s / 22, 0, 1));
    this.rumble(on && in_ && this.buried ? clamp(s / 14, 0, 1) * 0.55 : 0, 0.8 + 0.3 * clamp(s / 22, 0, 1));
    sound.around = this.aboard ? (this.phase === 'stop' ? 0.3 + 0.7 * this.doors : 0.1) : 1;  // the station is only heard through open doors
  }
  hush() { this.whirr(0); this.rumble(0); }

  // ---------------------------------------------------------------- where you look from
  /** Where your eyes are: in your seat, or at the end of the bench once you've stood up for somebody. */
  seat() { const k = this.service.line.kind, t = this.tale; return t?.seat === 'given' ? mix3(SEAT[k], BESIDE[k], smooth(clamp(t.seatClock / 1.25, 0, 1))) : SEAT[k]; }
  lookSeat() { return this.train.way(this.train.mine, ...norm(this.facing(0, this.seat()))); }

  /** What to look at from your seat, in the car's own space: the friends across the aisle, leaning towards whoever is talking. Without them, the window. */
  facing(dt, eye) {
    const t = this.tale, car = this.train.cars[this.train.mine]?.group, near = !t && this.game.tall ? this.company : null, all = (t ? t.friends : near?.length ? [near[floor(this.clock / 11) % near.length]] : null)?.filter((p) => p.bones);  // an upright screen has room for one stranger at a time
    let to = [1, -0.045, 0.16];
    if (car && all?.length) {
      const local = (p) => { const [x, y, z] = p.head(), v = car.worldToLocal(this.spare.set(x, z, -y)); return [v.x, v.y, v.z]; }, heads = all.map(local), stood = t?.seat === 'given' && t.guest.bones, them = [0, 1, 2].map((i) => heads.reduce((n, q) => n + q[i], 0) / heads.length), mid = stood ? mix3(them, local(t.guest), 0.5) : them, who = t?.said ? t.by : '', at = !who ? null : who === t.T.guest ? t.guest : all.find((p) => p.id === story.withAge(who, t.id)), lean_ = this.game.tall ? 0.85 : stood ? 0.34 : 0.22;
      let goal = at && at.bones ? mix3(mid, local(at), at === t.guest && !stood ? 1 : lean_) : mid;
      if (t?.seat === 'asked' && t.guest.bones) goal = mix3(mid, local(t.guest), this.game.tall ? 0.92 : 0.6);
      to = sub([goal[0], goal[1] - 0.2, goal[2]], eye);
    }
    to = norm(to);
    this.gaze = this.gaze && dt ? norm(this.gaze.map((q, i) => lean(q, to[i], dt, 2.2))) : to;
    return this.gaze;
  }

  /** On the platform: near a door, looking the way the train comes from, then at the door. */
  stand() {
    const h = this.halt, w = h.w, s = this.door(h.stop), x = s + w * 1.5, beside = h.taken?.some(([a, b]) => max(a, min(x, x - w * 9)) < min(b, max(x, x + w * 2))), o = min(h.edge + (beside ? 1.7 : 2.35), h.far - 0.5), come = clamp((this.target - this.d) / 60, 0, 1), here = this.stoppedAt || this.phase === 'off' ? 1 : 0, at = h.place(s + w * 1.5, o, FLOOR + 1.58);
    const a = h.place(s - w * 26, h.edge - 0.3, FLOOR + 1.3), b = h.place(s + w * 0.2, 0, FLOOR + 1.3), t = here ? 1 : 1 - smooth(come);
    return { at, look: norm(sub(mix3(a, b, clamp(t * 1.05, 0, 1)), at)) };
  }

  get buried() {
    const v = this.service;
    if (!this.phase || this.phase === 'plan' || !v) return false;
    if (this.aboard || this.glide) {
      const cam = this.view();
      if (cam > 1) return false;
      if (!this.train.cars.length) return !this.stop.up && this.phase !== 'ride';
      const z = cam === 1 ? this.train.cars[0].s + 10.9 : this.train.cars[this.train.mine].s;
      return !!this.rail.at(v, z).cover;
    }
    return !this.halt?.stop.up;
  }

  /** The view in use: from outside there's nothing to see of a train in a tunnel, so it shows the map instead. */
  view() { return this.cam === 2 && this.service && this.rail.at(this.service, this.d + this.service.half * 0.5).cover ? 3 : this.cam; }

  camera(dt, I) {
    const g = this.game, t = this.train, v = this.service, tall = g.tall;
    const mouse = I.look[0] || I.look[1], cam = this.view();
    if (mouse) { this.yaw -= I.look[0]; this.pitch = clamp(this.pitch - I.look[1], -60, 60); this.hold = 3; } else if ((this.hold -= dt) < 0 && !profile.data.calm && this.aboard && cam < 2) { this.yaw = lean(this.yaw, 0, dt, 1.4); this.pitch = lean(this.pitch, 0, dt, 1.4); }
    if (!t.cars.length) { const s = this.stand(); return { ...s, fov: g.across(66), ease: 1e9 }; }
    if (this.glide) {
      // along the path, turning as you'd turn your head
      const q = this.glide, n = q.path.length - 1, x = smooth(clamp(q.t, 0, 1)) * n, i = min(n - 1, floor(x)), f = smooth(x - i) * 0.5 + (x - i) * 0.5, at = mix3(q.path[i], q.path[i + 1], f);
      at[2] += sin(q.t * PI * 7) * 0.018 * (q.t < 0.85 ? 1 : 0);
      return { at, look: norm(mix3(q.look[i], q.look[i + 1], f)), fov: g.across(70), ease: 1e9 };
    }
    if (!this.aboard) {
      const s = this.stand(), yaw = atan2(s.look[1], s.look[0]) / rad + this.yaw, pitch = Math.asin(clamp(s.look[2], -1, 1)) / rad + this.pitch;
      return { at: s.at, look: aim(yaw, pitch), fov: g.across(tall ? 74 : 68), ease: 5 };
    }
    if (cam < 2) {
      const c = cam ? 0 : t.mine, p = cam ? FRONT[v.line.kind] : this.seat(), base = cam ? [0, -0.02, 1] : this.facing(dt, p), a = this.yaw * rad, e = this.pitch * rad;
      // turn in the car's own space: yaw to the left is positive
      const yaw = atan2(base[0], base[2]) + a, up = atan2(base[1], hypot(base[0], base[2])) + e, dir = [sin(yaw) * cos(up), sin(up), cos(yaw) * cos(up)];
      return { at: t.spot(c, ...p), look: t.way(c, ...dir), fov: g.across(cam ? 70 : tall ? 80 : 74), ease: 1e9 };
    }
    if (cam === 2) {
      const half = v.half, o = this.rail.at(v, this.d + max(0, half - 14)), back = min(14, half * 0.4), yaw = atan2(o.dy, o.dx) / rad + (tall ? 17 : 32) + this.yaw, r = aim(yaw, clamp((tall ? -15 : -11) + this.pitch, -70, 12)), pivot = [o.x, o.y, o.z + 2.4], far = (v.line.kind === 'mrt' ? 46 : 27) * (tall ? 1.2 : 1), w = g.world;
      let at = pivot.map((c, i) => c - r[i] * far);
      for (let i = 2; i <= 10; i++) { const q = mix3(pivot, at, i / 10); if (w.insideBlock(q[0], q[1]) && q[2] < w.roofNear(q[0], q[1], 1) + 2) { at[2] = max(at[2], w.roofNear(q[0], q[1], 6) + 8 + (10 - i)); break; } }
      at[2] = max(at[2], w.ground(at[0], at[1]) + 2.5);
      return { at, look: norm(sub([pivot[0] - o.dx * back, pivot[1] - o.dy * back, pivot[2]], at)), fov: g.across(58), ease: 7 };
    }
    const o = this.rail.at(v, this.d), high = 620, yaw = 62 + this.yaw, r = aim(yaw, clamp(-52 + this.pitch, -88, -18));
    return { at: [o.x - r[0] * high * 1.5, o.y - r[1] * high * 1.5, max(o.z, o.g) - r[2] * high * 1.5], look: r, fov: g.across(56), ease: 4 };
  }

  /** Tells the picture where we are: underground or not, eased from one light to the other, and whether daylight is near. */
  mood(dt) {
    const buried = this.buried, goal = buried ? 1 : 0;
    this.dark = abs(goal - this.dark) < 0.01 ? goal : lean(this.dark, goal, dt, 4.5);
    if ((this.peek = (this.peek ?? 0) - dt) < 0) {
      this.peek = 0.6;
      this.soon = !buried || this.phase === 'off' || this.phase === 'leaving';
      if (!this.soon && this.aboard) for (let s = -100; s < 1700 && !this.soon; s += 60) this.soon = !this.rail.at(this.service, this.d + s).cover;
    }
    this.game.engine.below(buried, this.dark, this.soon);
    this.tunnel.update(this.phase && this.phase !== 'plan' ? this.service : null, this.d, this.service?.half ?? 0, 1, buried);
    // its windows glow at night, but only from outside
    const pane = this.train.glass.uniforms.uWithin;
    pane.value = lean(pane.value, this.phase === 'boarding' || (this.aboard && this.view() < 2) ? 0 : 1 - this.dark, dt, 5);
    // underground, the only other train to see is one across the platform
    const h = this.halt, q = buried && h && h.stop.mate >= 0 ? this.rail.services[h.stop.mate] : null;
    this.trains.only = buried ? (v, d) => v === q && abs(d - h.stop.mateD) < v.half + 60 : null;
  }

  lights() {
    if (!this.phase || this.phase === 'plan') return [];
    const e = this.game.view.at, out = [];
    if (this.aboard || this.glide) out.push(...this.train.lights(this.view() === 1 ? 0 : this.train.mine, this.dark));
    if (this.halt && (!this.aboard || this.phase === 'stop' || this.togo < 160)) out.push(...this.halt.lights(e[0], e[1], this.halt.stop.up ? this.game.sky.lamps : 1));
    return out;
  }
}

/** Which of the seven seats of a bench so many people take, close enough to talk. */
const TOGETHER = [[], [3], [2, 4], [1, 3, 5], [1, 2, 4, 5], [1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5, 6]];
