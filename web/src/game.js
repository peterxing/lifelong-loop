// Runs the whole game: the title, the rides, the ten stops, the loops and free exploring. A port of LLDirector.cpp.
// The screens read its state and call its commands; so does the test robot.
import * as THREE from 'three';
import { Airfield } from './airfield.js';
import { Apron } from './apron.js';
import { Arrivals } from './arrivals.js';
import { model, person } from './assets.js';
import { Bus } from './bus.js';
import { FAR, NEAR, ORDER, facing } from './city.js';
import { Cycle, bikeStory } from './cycle.js';
import { Metro } from './metro.js';
import { Person, lean, turnTo } from './people.js';
import { Pilot } from './pilot.js';
import { Planes } from './planes.js';
import { profile } from './profile.js';
import { Rail } from './rail.js';
import { make, U } from './shaders.js';
import { addEffect, freshDials, noEffect, remedy, seedOf, Sim, WEEKS } from './sim.js';
import { sound } from './sound.js';
import * as story from './story.js';
import { Traffic } from './traffic.js';
import { Trains } from './trains.js';
import { left, unit } from './world.js';

const { min, max, abs, sin, cos, atan2, atan, tan, hypot, PI, random, floor } = Math, rad = PI / 180;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), mix = (a, b, t) => a + (b - a) * t, smooth = (t) => t * t * (3 - 2 * t), dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const mix3 = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)], norm = (v) => { const l = hypot(...v) || 1; return v.map((c) => c / l); }, sub = (a, b) => a.map((v, i) => v - b[i]);
const spun = ([x, y], a) => [x * cos(a) - y * sin(a), x * sin(a) + y * cos(a)];
/** A direction from a heading and a tilt, in degrees: 0 is east, 90 north, and up is positive. */
const aim = (yaw, pitch) => [cos(yaw * rad) * cos(pitch * rad), sin(yaw * rad) * cos(pitch * rad), sin(pitch * rad)];
const yawOf = (d) => atan2(d[1], d[0]) / rad;
const PLAZA = 0.20;   // how high the plaza's floor stands above the ground under it

// Map metres; heights above the ground at that point.
const SHOTS = [
  { a: [2250, -8560, 95], b: [2360, -8700, 62], from: [3040, -9170, 92], to: [3040, -9150, 96], hour: 17.2, time: 17, fov: 50 },
  { a: [7650, 3350, 190], b: [8250, 3900, 120], from: [8900, 4700, 10], to: [9000, 4750, 10], hour: 8.7, time: 16, fov: 55 },
  { a: [17130, -1100, 135], b: [17230, -960, 95], from: [17407, -712, 28], to: [17407, -712, 25], hour: 15.4, time: 15, fov: 58 },
  { a: [850, -4150, 170], b: [1250, -3750, 120], from: [1650, -3350, 20], to: [1700, -3300, 20], hour: 17.1, time: 16, fov: 55 },
  { a: [3950, -9950, 150], b: [3780, -9600, 95], from: [3407, -9370, 30], to: [3380, -9330, 30], hour: 19.35, time: 16, fov: 52 },
  { a: [-5450, -7900, 170], b: [-5250, -7760, 120], from: [-5000, -7400, 60], to: [-4950, -7350, 60], hour: 17.9, time: 15, fov: 52 },
];

export class Game {
  constructor(engine, input) {
    Object.assign(this, {
      engine, input, world: engine.world, city: engine.city, sky: engine.sky, mode: 'title', panel: '', travel: 'fly', time: 0, fade: 1, fadeGoal: 0, fadeSpeed: 2.2, middle: null, waiting: true, waitClock: 0, arriving: 0, frames: 0,
      stageId: '', rooms: [], room: -1, nearRoom: -1, noticePick: -1, slot: 0, picks: [-1, -1, -1], recallPick: -1, kakiSays: '', dials: freshDials(), sim: new Sim(), halfWay: null, outcome: null, attempts: 0, weekClock: 0,
      rideStars: 0, atStop: false, rideDone: false, rideBy: '', rideLine: '', toasts: [], lines: [], lineAt: -1, shown: 0, lineClock: 0, blipClock: 0, after: '', chat: [], facingYou: false, gathered: false, rideStart: 1,
      camYaw: 0, camPitch: -14, camDist: 5, camHold: 0, busCam: 0, drone: [2350, -9750, 260], droneYaw: 60, dronePitch: -24, droneVel: [0, 0, 0], fly: null, shot: 0, shotClock: 0, lull: 0, jump: true, built: false,
      scenery: [], fans: [], lamps: [], cast: [], crowd: [], kakiAt: [0, 0, 0], kakiClock: 0, settle: 0, pending: 0, told: {}, held: false,
      view: { at: [2250, -8560, 200], look: [0.8, -0.6, 0], fov: 60 },
    });
    this.bus = new Bus(this);
    this.bus.hide(true);
    this.traffic = new Traffic(this);
    this.you = new Person(this, this.captain);
    this.you.hide(true);
    this.kaki = new Person(this, 'kaki');
    this.kaki.hide(true);
    // Skin and faces have a material of their own. Have it ready before anyone walks on.
    this.kaki.ready.then(() => engine.renderer.compileAsync(this.kaki.group, engine.camera, engine.scene)).catch(() => {});
    this.cycle = new Cycle(this);
    this.rail = this.trains = this.metro = null;
    new Rail().load().then((r) => { this.trains = new Trains(this, r); this.metro = new Metro(this, r, this.trains); this.rail = r; }).catch((e) => console.warn('railway', e));
    this.air = this.planes = null;
    this.pilot = new Pilot(this);
    this.arrivals = new Arrivals(this);
    new Airfield(this).load().then((a) => { this.planes = new Planes(this, a); this.planes.apron = new Apron(this.planes); this.air = a; }).catch((e) => console.warn('airport', e));
  }

  get captain() { return profile.data.captainB ? 'captain_b' : 'captain_a'; }
  get stage() { return story.stage(this.stageId); }
  get what() { return this.rooms[this.room]?.what; }
  get line() { return this.lines[this.lineAt]; }
  get lineDone() { return !this.line || this.shown >= this.line.say.length; }
  /** On a tall or narrow screen the boards sit along the bottom instead of the side. The same rule as in style.css: a phone held sideways is wide. */
  get tall() { return innerWidth < innerHeight * 1.05 || (innerWidth < 860 && innerHeight > 520); }

  // ---------------------------------------------------------------- small helpers
  go(mode) {
    this.mode = mode;
    this.time = 0;
    this.input.use = false;  // the press that got us here isn't also the first press on the next screen
    if (mode !== 'talk' && mode !== 'finale') for (const p of this.cast) p.talk(false);
  }

  fadeThrough(middle, seconds = 0.45) {
    if (this.middle) return;  // already between scenes
    this.middle = middle;
    this.fadeGoal = 1;
    this.fadeSpeed = 1 / max(seconds, 0.05);
  }

  toast(text, seconds = 4.5, kaki = true) {
    if (!text || this.toasts.at(-1)?.text === text) return;
    this.toasts.push({ text, left: seconds, kaki });
    if (this.toasts.length > 2) this.toasts.shift();
    sound.play(kaki ? 'notice_ping' : 'ui_open', 0.6);
  }

  open(panel) {
    if (this.panel === panel) return;
    this.panel = panel;
    sound.play(panel ? 'ui_open' : 'ui_close');
    sound.duck(panel ? 0.55 : 1, 0.6);
    if (!panel) profile.save();
  }

  /** On the railway: on a platform or a train, as opposed to looking at the map of it. */
  get railed() { return !!this.metro?.on && this.metro.phase !== 'plan'; }
  /** On a bike. */
  get biked() { return this.cycle.on; }
  /** In a plane, or watching one. */
  get flying() { return this.pilot.on; }
  /** In the arrivals hall. */
  get landed() { return this.arrivals.on; }
  /** Leaves whatever you were travelling in. */
  alight() { this.metro?.leave(); this.cycle.leave(); this.pilot.leave(); this.arrivals.leave(); this.meeting = null; if (this.planes) this.planes.rate = 1; }
  /** Looking down on the island and free to move about over it. */
  get aloft() { return this.mode === 'explore' && (this.travel === 'fly' || (this.travel === 'mrt' && !this.railed)); }

  get playerPos() {
    if (this.landed) return this.arrivals.at;
    if (this.flying) return this.pilot.at;
    if (this.biked) return this.cycle.at;
    if (this.railed) return this.metro.aboard ? this.metro.at : [this.metro.station.x, this.metro.station.y];
    if (this.mode === 'explore' && this.travel === 'mrt' && this.metro.station) return [this.metro.station.x, this.metro.station.y];
    if (this.mode === 'ride' || (this.mode === 'explore' && this.travel === 'drive')) return [this.bus.x, this.bus.y];
    if (this.mode === 'explore' && this.travel === 'fly') return this.drone.slice(0, 2);
    return this.mode === 'title' ? this.view.at.slice(0, 2) : [this.you.x, this.you.y];
  }
  get playerDir() { return this.flying ? this.pilot.dir : this.biked ? this.cycle.bike.dir : !this.railed && (this.mode === 'ride' || (this.mode === 'explore' && this.travel === 'drive')) ? this.bus.dir : unit(this.view.look[0], this.view.look[1]); }
  get altitude() { const [x, y, z] = this.view.at; return z - this.world.ground(x, y); }

  /** Something the curtain should wait for. */
  need(promise) { this.pending++; promise.catch(() => {}).finally(() => this.pending--); return promise; }

  /** Fetches what a stop needs before anyone gets there. */
  warm(id) {
    const s = story.stage(id);
    if (!s || this.warmed === id) return;
    this.warmed = id;
    const all = new Set([...s.arrive ?? [], ...s.leave ?? []].map((l) => l.by).filter((b) => b !== 'captain' && b !== 'kaki').map((b) => 'P' + story.withAge(b, id)));
    for (const o of story.scenesFor(id)) {
      all.add('M' + `sets/${o.set.replace('SM_', '')}`);
      for (const w of o.who) all.add('P' + story.withAge(w, id));
      for (const [n] of story.rooms[o.id]?.props ?? []) all.add('m' + n);
    }
    let gap = 0;
    for (const n of all) setTimeout(() => (n[0] === 'P' ? person(n.slice(1)) : model(n.slice(1), n[0] === 'm')).catch(() => {}), gap += 60);
  }

  // ---------------------------------------------------------------- the journey
  goTitle() {
    this.panel = '';
    sound.duck(1, 0.6);
    this.fadeThrough(() => {
      this.clearStage();
      this.alight();
      this.stageId = '';
      this.bus.hide(true); this.bus.locked = true;
      this.you.hide(true); this.kaki.hide(true);
      this.traffic.setCount(0);
      this.shot = 0; this.shotClock = 0;
      this.rideLine = '';
      if (this.you.id !== this.captain) { this.you.remove(); this.you = new Person(this, this.captain); this.you.hide(true); }
      this.sky.setWeather('clear');
      sound.setMusic('mus_title');
      sound.setPlace('');
      this.go('title');
      this.jump = true;
    });
  }

  /** The first stop that isn't finished. Someone who began by flying in goes on to the university. */
  get nextUp() {
    const D = profile.data.stages, open = (s) => !D[s.id]?.finished;
    return D.overseas?.finished && !story.stages.some((s) => D[s.id]?.visited) ? story.nextStop('overseas') : story.stages.find(open);
  }
  start() { this.rideTo((this.nextUp ?? story.stages[0]).id); }

  /** Off to a stop. The one for students from abroad begins in the air; landed says that part's done. */
  rideTo(id, by = this.by, landed = false) {
    const s = story.stage(id), ride = this.world.island.rides[id];
    if (!s || this.middle) return;
    this.panel = '';
    this.cycle.heard = null;
    sound.duck(1, 0.6);
    if (id === story.overseas.id && !landed && this.planes) { this.flyIn(s); return; }
    if (by === 'mrt' && this.rail?.rides[id]) { this.railTo(id, s); return; }
    if (by === 'bike' && this.cycle.rides?.[id]) { this.bikeTo(id, s); return; }
    sound.play('bell_bus');
    this.fadeThrough(() => {
      this.clearStage();
      this.alight();
      this.stageId = id;
      const all = ride.way, way = ride.skip ? all.slice(0, ride.skip[0] + 1) : all, a = way[0], b = way[min(4, way.length - 1)], stop = { x: ride.x, y: ride.y, dx: ride.dx, dy: ride.dy, half: ride.half };
      // A long road is driven in two parts, with a blink in the middle.
      this.later = ride.skip ? { way: all.slice(ride.skip[1]), stop, far: all.slice(ride.skip[0]).reduce((n, p, i, L) => (i ? n + hypot(p[0] - L[i - 1][0], p[1] - L[i - 1][1]) : 0), 0) } : null;
      this.bus.hide(false);
      this.bus.locked = false;
      this.bus.place(a[0], a[1], unit(b[0] - a[0], b[1] - a[1]));
      this.bus.setRoute(way, this.later ? null : stop);
      this.bus.display(`LL  ${s.name}`);
      this.bus.seatCaptain(this.captain);
      this.need(this.bus.ready); this.need(this.bus.captain.ready);
      this.bus.help = profile.data.steer;
      this.you.hide(true); this.kaki.hide(true);
      this.traffic.focus = [this.bus.x, this.bus.y];
      this.traffic.big = [this.bus.x, this.bus.y, this.bus.dir];
      this.traffic.setCount(0);
      this.traffic.setCount(this.engine.q.level ? 26 : 12);
      this.sky.setHour(max(0, s.hour - 0.4));
      this.sky.setWeather(s.weather);
      sound.setMusic('mus_ride');
      sound.setPlace(s.weather === 'rain' ? 'amb_rain' : 'amb_bus_interior', 2, 0.7);
      Object.assign(this, { toasts: [], rideStart: max(1, this.bus.remaining + (this.later?.far ?? 0)), rideLineAt: 0, rideClock: 2.5, rideLine: '', helpClock: 3, doorClock: 0, rideStars: 0, atStop: false, rideDone: false, told: {}, camYaw: 0, camPitch: 0, camHold: 0 });
      this.meeting = s.over && this.planes ? this.planes.meet(s.over.at / 11) : null;
      this.go('ride');
      this.jump = true;
      this.warm(id);
    });
  }

  /** How the player likes to travel between stops: by bus, by MRT or by bike. */
  get by() { const v = profile.data.by; return (v === 'mrt' && this.rail) || (v === 'bike' && this.cycle.rides) ? v : 'bus'; }

  /** The bus is at the end of the first part of a long road: on to the last part. */
  jumpOn() {
    const { way, stop } = this.later, a = way[0], b = way[min(4, way.length - 1)];
    this.fadeThrough(() => {
      this.later = null;
      this.bus.place(a[0], a[1], unit(b[0] - a[0], b[1] - a[1]));
      this.bus.setRoute(way, stop);
      this.traffic.focus = [a[0], a[1]];
      this.traffic.big = [a[0], a[1], this.bus.dir];
      this.traffic.setCount(0);
      this.traffic.setCount(this.engine.q.level ? 22 : 10);
      this.jump = true;
    }, 0.6);
  }
  /** Metres left to drive, counting any part of the road that's yet to come. */
  get togo() { return this.bus.remaining + (this.later?.far ?? 0); }

  /** Down through the evening into Changi, with two people on board who've never been here. */
  flyIn(s) {
    sound.play('cabin_chime', 0.6);
    this.fadeThrough(() => {
      this.clearStage();
      this.alight();
      this.stageId = s.id;
      this.bus.hide(true); this.bus.locked = true; this.bus.setRoute([], null);
      this.you.hide(true); this.kaki.hide(true);
      this.sky.setHour(19.18);
      this.sky.setWeather('clear');
      this.traffic.big = null;
      this.traffic.setCount(0);
      this.pilot.begin();
      this.traffic.focus = this.playerPos;
      sound.setMusic('mus_fly');
      sound.setPlace('');
      Object.assign(this, { toasts: [], rideLine: '', rideStars: 0, atStop: false, rideDone: false, told: {} });
      this.go('ride');
      this.jump = true;
      this.warm(s.id);
    });
  }

  /** The same journey by train: the last stretch of it, from a platform. */
  railTo(id, s) {
    sound.play('tap_card');
    this.fadeThrough(() => {
      this.clearStage();
      this.cycle.leave(); this.pilot.leave(); this.arrivals.leave();
      this.stageId = id;
      this.bus.hide(true); this.bus.locked = true; this.bus.setRoute([], null);
      this.you.hide(true); this.kaki.hide(true);
      this.sky.setHour(max(0, s.hour - 0.4));
      this.sky.setWeather(s.weather);
      this.metro.begin(id);
      this.traffic.focus = this.playerPos;
      this.traffic.big = null;
      this.traffic.setCount(0);
      this.traffic.setCount(this.engine.q.level ? 18 : 8);
      sound.setMusic('mus_ride');
      sound.setPlace('amb_station', 2, 0.7);
      Object.assign(this, { toasts: [], rideLine: '', rideStars: 0, atStop: false, rideDone: false, told: {} });
      this.go('ride');
      this.jump = true;
      this.warm(id);
    });
  }

  /** And by bike: the last kilometre or so, along paths that are really there. */
  bikeTo(id, s) {
    sound.play('bike_stand');
    this.fadeThrough(() => {
      this.clearStage();
      this.metro?.leave(); this.pilot.leave(); this.arrivals.leave();
      this.stageId = id;
      this.bus.hide(true); this.bus.locked = true; this.bus.setRoute([], null);
      this.you.hide(true); this.kaki.hide(true);
      this.sky.setHour(max(0, s.hour - 0.4));
      this.sky.setWeather(s.weather === 'rain' ? 'cloudy' : s.weather);  // nobody should have to ride in a storm
      this.cycle.begin(id);
      this.traffic.focus = this.playerPos;
      this.traffic.big = null;
      this.traffic.setCount(0);
      this.traffic.setCount(this.engine.q.level ? 22 : 10);
      sound.setMusic('mus_ride');
      sound.setPlace(bikeStory.rides[id].sound, 2, 0.8);
      Object.assign(this, { toasts: [], rideLine: '', rideStars: 0, atStop: false, rideDone: false, told: {} });
      this.go('ride');
      this.jump = true;
      this.warm(id);
    });
  }

  /** Off the train or the bike at the end of the story's ride. */
  finishRide(stars, say) {
    const r = profile.stage(this.stageId);
    this.rideDone = true;
    this.rideStars = stars;
    r.ride = max(r.ride, stars);
    profile.save();
    sound.play(`star_${stars}`);
    this.toast(say, 4);
    this.enterStage(this.stageId);
  }

  skipRide() {
    if (this.mode !== 'ride' || this.rideDone) return;
    if (this.flying) this.pilot.skip(); else if (this.landed) this.arrivals.skip(); else { this.rideDone = true; this.enterStage(this.stageId); }
  }

  enterStage(id, quiet = false) {
    const arrive = () => {
      this.stageId = id;
      const s = this.stage;
      this.alight();
      this.clearStage();
      this.toasts = this.toasts.filter((t) => t.kaki);  // driving tips are no use here
      this.sky.setHour(s.hour);
      this.sky.setWeather(s.weather === 'clear' ? 'clear' : 'cloudy');
      this.buildStage();
      profile.stage(id).visited = true;
      profile.save();
      sound.setMusic(s.music);
      sound.setPlace(s.ambience);
      this.rideLine = '';
      this.jump = true;
      if (quiet || !s.arrive?.length) this.go('walk'); else this.say(s.arrive, 'walk');
    };
    this.middle ? arrive() : this.fadeThrough(arrive);
  }

  // ---------------------------------------------------------------- the stop
  clearStage() {
    this.world.setPlaza(0, 0, 0);
    for (const o of this.scenery) { o.removeFromParent(); }
    for (const p of [...this.cast, ...this.crowd]) p.remove();
    Object.assign(this, { scenery: [], fans: [], lamps: [], cast: [], crowd: [], rooms: [], room: -1, nearRoom: -1, lines: [], lineAt: -1, chat: [], built: false });
  }

  /** Puts a model somewhere: map metres, height, and which way it faces. */
  put(path, x, y, z, turn, size = 1, whole = true) {
    const g = new THREE.Group();
    g.position.set(x, z, -y);
    g.rotation.y = turn;
    g.scale.setScalar(size);
    this.engine.scene.add(g);
    this.scenery.push(g);
    this.need(model(path, whole)).then((m) => {
      const { mats } = this.city, add = (p, at = [0, 0, 0], name = '') => {
        const h = new THREE.Group();
        h.position.set(...at);
        if (p.body) { const b = new THREE.Mesh(p.body, mats.model); b.renderOrder = ORDER.close; b.layers.enable(NEAR); if (!whole) b.layers.enable(FAR); h.add(b); }
        if (p.glass) h.add(new THREE.Mesh(p.glass, mats.glass));
        if (p.screen) h.add(new THREE.Mesh(p.screen, this.board()));
        if (name.startsWith('fan')) this.fans.push(h);
        g.add(h);
      };
      add(m);
      for (const [name, p] of Object.entries(m.parts)) add(p, p.at, name);
    }).catch((e) => console.warn('model', path, e));
    return g;
  }

  /** What whiteboards, tablets and laptops show: a loop of five steps and a rising line. */
  board() {
    if (!this.screenMat) {
      const c = document.createElement('canvas'), g = c.getContext('2d');
      c.width = 512; c.height = 288;
      g.fillStyle = '#0d3a35'; g.fillRect(0, 0, 512, 288);
      g.strokeStyle = '#ffc53d'; g.lineWidth = 7; g.lineCap = 'round';
      g.beginPath(); g.arc(130, 144, 74, 0.35, PI * 2 - 0.25); g.stroke();
      for (let i = 0; i < 5; i++) { g.fillStyle = ['#fbf4e4', '#7fd0bd', '#ffc53d', '#e4694a', '#8672be'][i]; g.beginPath(); g.arc(130 + cos(i * 1.257 - 1.57) * 74, 144 + sin(i * 1.257 - 1.57) * 74, 15, 0, 7); g.fill(); }
      g.strokeStyle = '#7fd0bd'; g.lineWidth = 6; g.beginPath();
      [[262, 220], [310, 200], [352, 206], [398, 160], [440, 140], [482, 92]].forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
      g.fillStyle = 'rgba(251,244,228,.25)'; for (let i = 0; i < 4; i++) g.fillRect(262, 88 + i * 44, 220, 2);
      const t = new THREE.CanvasTexture(c);
      t.flipY = false;  // glTF pictures count down from the top
      t.colorSpace = THREE.SRGBColorSpace;
      this.screenMat = make.screen(t, 0.9);
    }
    return this.screenMat;
  }

  /** A plain block under something, down into the ground, where the land falls away. */
  footing(shape, x, y, z, turn, tilt, size) {
    const g = shape === 'round' ? new THREE.CylinderGeometry(0.5, 0.5, 1, 48) : new THREE.BoxGeometry(1, 1, 1), n = g.attributes.position.count, col = new Uint8Array(n * 4), surf = new Uint8Array(n * 4);
    for (let i = 0; i < n; i++) { col.set([168, 160, 145, 255], i * 4); surf.set([190, 0, 0, 0], i * 4); }
    g.setAttribute('color', new THREE.BufferAttribute(col, 4, true));
    g.setAttribute('surf', new THREE.BufferAttribute(surf, 4, true));
    const m = new THREE.Mesh(g, this.city.mats.model);
    m.position.set(x, z, -y);
    m.rotation.y = turn;
    if (tilt) m.quaternion.premultiply(tilt);
    m.scale.set(...size);
    this.engine.scene.add(m);
    this.scenery.push(m);
  }

  someone(id) {
    const who = story.withAge(id, this.stageId);
    if (who === 'captain') return this.you;
    if (who === 'kaki') return this.kaki;
    return this.cast.find((p) => p.id === who) ?? this.bring(who);
  }
  bring(id) { const p = new Person(this, id); this.need(p.ready); this.cast.push(p); return p; }

  speaker(by) {
    if (by === 'captain') return this.you;
    if (by === 'kaki') return this.kaki;
    const id = story.withAge(by, this.stageId);
    return this.rooms[this.room]?.people.find((p) => p.id === id || story.same(p.id, by)) ?? this.cast.find((p) => p.id === id);
  }

  lampAt(x, y, z, reach, power) { this.lamps.push([x, y, z, reach, [power, power * 0.80, power * 0.56]]); }

  buildStage() {
    const s = this.stage, w = this.world, C = s.at, F = s.face, L = left(F);
    // High enough to cover any footpath that crosses the spot, and laid to the slope of the ground.
    w.setPlaza(C[0], C[1], 12, PLAZA);
    const G = w.floor(C[0], C[1]), P = w.plaza, up = new THREE.Vector3(-P.sx, 1, P.sy).normalize(), tilt = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), up);
    const disc = this.put('street/Plaza_24m', C[0], C[1], G - 0.06, facing(...F));
    disc.quaternion.premultiply(tilt);
    this.footing('round', C[0] - up.x * 0.53, C[1] + up.z * 0.53, G - up.y * 0.53, 0, tilt, [23.95, 1, 23.95]);
    for (const side of [-6, 6]) this.lampAt(C[0] + F[0] * 7.5 + L[0] * side, C[1] + F[1] * 7.5 + L[1] * side, G + 5.2, 20, 5.5);

    const what = story.scenesFor(s.id), n = what.length;
    what.forEach((o, i) => {
      // Rooms stand in an arc behind the plaza, open towards its centre.
      const span = n >= 4 ? 210 : 152, dir = spun(F, (180 - span / 2 + span * (n > 1 ? i / (n - 1) : 0.5)) * rad), off = n >= 4 ? 10.8 : 10.2, mid = [C[0] + dir[0] * off, C[1] + dir[1] * off], out = [-dir[0], -dir[1]], side = left(out);
      const R = { what: o, mid, out, base: w.floor(...mid) - 0.02, floor: 0.25, people: [] }, turn = facing(...out), at = (x, y) => [mid[0] + side[0] * x - out[0] * y, mid[1] + side[1] * x - out[1] * y];
      this.put(`sets/${o.set.replace('SM_', '')}`, mid[0], mid[1], R.base, turn, 1, false);
      this.footing('box', mid[0] - out[0] * 0.03, mid[1] - out[1] * 0.03, R.base - 0.43, turn, null, [7.76, 0.9, 5.70]);
      this.lampAt(mid[0] + out[0] * 0.9, mid[1] + out[1] * 0.9, R.base + R.floor + 2.7, 9.5, 2.3);
      // Room space: x to the right as you look in, y into the room; a turn of 0 faces out. tools/stage_rooms.py writes it.
      const plan = story.rooms[o.id] ?? {};
      for (const [name, x, y, t, size, lift] of plan.props ?? []) this.put(name, ...at(x, y), R.base + R.floor + lift, turn + t * rad, size);
      o.who.forEach((id, j) => {
        const p = this.bring(story.withAge(id, s.id)), [x, y, spin, clip, seat] = plan.people?.[j] ?? [(j - (o.who.length - 1) / 2) * 1.1, 0, 0, 'idle', -1];
        const [px, py] = at(x, y), a = spin * rad, look = [side[0] * sin(a) + out[0] * cos(a), side[1] * sin(a) + out[1] * cos(a)], high = R.base + R.floor - w.floor(px, py);
        if (seat >= 0) p.sit(px, py, look, clip, seat, high); else { p.stand(px, py, look, high); p.play(clip); }
        const first = o.lines.find((l) => story.withAge(l.by, s.id) === p.id);
        if (first) { p.face(first.face); if (clip === 'idle') p.play(first.face === 'worried' ? 'worried' : first.face === 'thinking' ? 'think' : 'idle'); }
        R.people.push(p);
      });
      // Glance at someone else in the room.
      R.people.forEach((p, j) => p.look(R.people.length > 1 ? R.people[(j + 1) % R.people.length] : null));
      this.rooms.push(R);
    });

    // Everyday people around the plaza: a few this stop calls for, then a different handful of townspeople at each.
    const town = story.inGroup('crowd'), level = this.engine.q.level, folk = new Set(s.crowd ?? []);
    for (let i = 0; i < min([0, 2, 4, 4][level], town.length); i++) folk.add(town[((story.stageIndex(s.id) + 11) % 11 * 3 + i) % town.length]);
    [...folk].filter((id) => story.people[id]).forEach((id, i) => {
      const p = new Person(this, id), t = 6.28 * i / 6 + 0.6;
      this.need(p.ready);
      p.stand(C[0] + F[0] * 9 + cos(t) * 7, C[1] + F[1] * 9 + sin(t) * 7, [cos(t * 2), sin(t * 2)]);
      this.crowd.push(p);
    });

    this.you.hide(false);
    this.you.stand(C[0] + F[0] * 4.2, C[1] + F[1] * 4.2, [-F[0], -F[1]]);
    this.you.play('idle');
    this.need(this.you.ready); this.need(this.kaki.ready);
    this.kaki.hide(false);
    this.kakiAt = [this.you.x, this.you.y, this.you.z + 1.5];
    const t = w.island.rides[s.id], td = [t.dx, t.dy], tl = left(td);
    this.bus.locked = true;
    this.bus.hide(false);
    this.bus.setRoute([], null);
    this.bus.display(`LL  ${s.name}`);
    this.bus.place(t.x + tl[0] * (t.half - 1.6) - td[0] * 0.2, t.y + tl[1] * (t.half - 1.6) - td[1] * 0.2, td);
    this.need(this.bus.ready);
    if (this.by === 'bike') {
      // The bike you came on waits at the edge of the plaza, on its stand.
      const a = 38 * rad, d = [F[0] * cos(a) - L[0] * sin(a), F[1] * cos(a) - L[1] * sin(a)], x = C[0] + d[0] * 10.6, y = C[1] + d[1] * 10.6;
      this.put('vehicles/LoopBike', x, y, w.floor(x, y), facing(F[0] * 0.3 - L[0], F[1] * 0.3 - L[1]));
    }
    this.traffic.focus = C;
    this.traffic.big = [this.bus.x, this.bus.y, this.bus.dir];
    this.traffic.setCount(level ? 12 : 6);
    this.camYaw = yawOf([-F[0], -F[1]]);
    this.camPitch = -12;
    this.built = true;
  }

  get roomsDone() { const r = profile.data.stages[this.stageId]; return this.rooms.filter((q) => r && q.what.id in r.stars).length; }
  get allDone() { return this.rooms.length > 0 && this.roomsDone === this.rooms.length; }

  // ---------------------------------------------------------------- talking
  say(lines, after) {
    Object.assign(this, { lines, lineAt: -1, chat: [], after });
    this.go(after === 'title' ? 'finale' : 'talk');
    if (this.room < 0) {
      // Bring everyone who speaks into a half-circle in front of the captain.
      const s = this.stage, C = s.at, F = s.face, L = left(F), who = [...new Set(lines.filter((l) => l.by !== 'captain' && l.by !== 'kaki').map((l) => this.someone(l.by)))];
      // A few people face the captain. A big gathering stands in an arc with the captain at its far end, so nobody hides anyone.
      const big = this.gathered = who.length > 5, hub = [C[0] + F[0] * 4, C[1] + F[1] * 4], a34 = 34 * rad, lens = [F[0] * cos(a34) + L[0] * sin(a34), F[1] * cos(a34) + L[1] * sin(a34)], back = big ? [-lens[0], -lens[1]] : [-F[0], -F[1]];
      const rim = big ? 3.3 : 2.2, gap = (big ? 132 / who.length : min(34, 120 / max(1, who.length))) * rad, bl = left(back);
      const spot = (i, of) => { const a = (i - (of - 1) / 2) * gap; return [back[0] * cos(a) - bl[0] * sin(a), back[1] * cos(a) - bl[1] * sin(a)]; };
      const turned = (d) => (big ? unit(lens[0] * 0.9 - d[0], lens[1] * 0.9 - d[1]) : [-d[0], -d[1]]);
      who.forEach((p, i) => {
        // People already in a room step out for the chat, then go back. Only one of them at a time: the one in the room waits out of sight.
        if (this.rooms.some((r) => r.people.includes(p))) { p.hide(true); p = new Person(this, p.id); this.need(p.ready); this.cast.unshift(p); }
        const d = big ? spot(i + 1, who.length + 1) : spot(i, who.length);
        p.stand(hub[0] + d[0] * rim, hub[1] + d[1] * rim, turned(d));
        p.look(this.you);
        this.chat.push(p);
      });
      const me = spot(0, who.length + 1);
      big ? this.you.stand(hub[0] + me[0] * rim, hub[1] + me[1] * rim, turned(me)) : this.you.stand(C[0] + F[0] * 4.6, C[1] + F[1] * 4.6, [-F[0], -F[1]]);
      for (const p of this.crowd) {
        // Passers-by stop where they are, and anyone between the camera and the chat steps out of the picture.
        const o = [p.x - hub[0], p.y - hub[1]], d = hypot(...o);
        if (p.path.length) { p.walkTo([]); p.play('idle'); }
        p.hide(d < rim + 2.5 || (d < 14 && dot(unit(...o), lens) > 0.1));
      }
      this.camYaw = yawOf([-F[0], -F[1]]);
      this.jump = true;
    }
    this.facingYou = false;
    this.nextLine();
  }

  nextLine() {
    if (this.mode !== 'talk' && this.mode !== 'finale') return;
    if (this.line && this.shown < this.line.say.length) { this.shown = this.line.say.length; return; }
    if (++this.lineAt >= this.lines.length) { this.endTalk(); return; }
    this.shown = this.lineClock = this.blipClock = 0;
    const l = this.line, s = this.speaker(l.by), me = this.room < 0 && (s === this.you || s === this.kaki);
    if (me !== this.facingYou) { this.facingYou = me; this.jump = true; }
    for (const p of this.cast) { p.talk(false); if (p !== s && p.rest === 'talk') p.play('listen'); }
    this.you.talk(false);
    this.kaki.talk(false);
    if (s) {
      s.face(l.face);
      s.talk(true);
      s.play(s === this.kaki ? 'talk' : l.face === 'thinking' ? 'think' : l.face === 'worried' ? 'worried' : 'talk');
      for (const p of this.cast) if (p !== s) p.look(s);
      if (s !== this.you) this.you.look(s);
    }
    if (this.lineAt > 0) sound.play('page_turn', 0.25);
  }

  skipTalk() { if (this.mode === 'talk' || this.mode === 'finale') { this.lineAt = this.lines.length; this.endTalk(); } }

  endTalk() {
    for (const p of this.cast) { p.talk(false); if (p.rest === 'talk' || p.rest === 'listen') p.play('idle'); }
    this.you.talk(false);
    this.kaki.talk(false);
    this.kaki.play('hover');
    this.lines = [];
    this.lineAt = -1;
    const then = this.after, s = this.stage;
    this.after = '';
    if (then === 'walk') {
      // Everyone goes back to what they were doing, behind a blink.
      this.fadeThrough(() => {
        for (const p of this.chat) { p.remove(); this.cast.splice(this.cast.indexOf(p), 1); }
        this.chat = [];
        for (const p of this.crowd) p.hide(false);
        for (const r of this.rooms) for (const p of r.people) p.hide(false);
        this.jump = true;
        this.go('walk');
      }, 0.22);
      if (!profile.data.seenHelp) { profile.data.seenHelp = true; this.toast("Each room is a moment that could go better. Walk up to one and I'll tell you what I notice.", 7); }
    } else if (then === 'notice') {
      this.noticePick = -1;
      this.kakiSays = '';
      sound.setMusic('mus_notice');
      this.go('notice');
    } else if (then === 'recall') {
      this.recallPick = -1;
      this.kakiSays = '';
      this.go(s.recall?.options.length ? 'recall' : 'stamp');
    } else if (then === 'next') {
      const next = story.nextStop(this.stageId);
      if (next) { this.rideTo(next.id); return; }
      // The loop closes where it began.
      this.fadeThrough(() => {
        this.clearStage();
        this.stageId = story.stages[0].id;
        this.buildStage();
        this.sky.setHour(8);
        this.sky.setWeather('clear');
        sound.setMusic('mus_finale');
        sound.setPlace('amb_estate_day');
        for (const p of this.cast) p.remove();
        this.cast = [];
        this.rooms = [];
        profile.data.finale = true;
        profile.save();
        this.jump = true;
        this.say(story.finale.map((l) => ({ ...l, by: story.withAge(l.by, 'finale') })), 'title');
      });
    } else if (then === 'title') {
      this.goTitle();
      this.open('credits');
    } else this.go('walk');
  }

  // ---------------------------------------------------------------- a room: notice, design, run, check, result
  hint(rule, salt) {
    this.kakiSays = rule ? story.tip(rule, profile.hint(rule), salt) : '';
    if (this.kakiSays) sound.play('notice_ping', 0.4);
  }
  ruleOf(slot) { const p = this.what.picks[slot], g = story.goodAt(p); return g >= 0 ? p.options[g].rule : ''; }

  openRoom(i) {
    if (this.mode !== 'walk' || !this.rooms[i]) return;
    Object.assign(this, { room: i, slot: 0, attempts: 0, picks: [-1, -1, -1], dials: freshDials(), toasts: [] });
    // The captain watches from just outside the room, out of the camera's way.
    const r = this.rooms[i], l = left(r.out), x = r.mid[0] + r.out[0] * 3.3 + l[0] * 3.6, y = r.mid[1] + r.out[1] * 3.3 + l[1] * 3.6;
    this.you.stand(x, y, unit(r.mid[0] - x, r.mid[1] - y));
    this.you.play('listen');
    sound.play('whoosh_soft');
    this.say(r.what.lines, 'notice');
  }

  chooseNotice(i) {
    const o = this.mode === 'notice' && this.noticePick < 0 && this.what?.notice.options[i];
    if (!o) return;
    this.noticePick = i;
    this.kakiSays = o.why;
    profile.answer('belonging', o.good, 0.34, this.what.title);
    sound.play(o.good ? 'success' : 'gentle_fail', 0.7);
    this.kaki.playOnce(o.good ? 'happy' : 'think');
  }

  afterNotice() { if (this.mode === 'notice' && this.noticePick >= 0) { this.slot = 0; this.go('design'); this.hint(this.ruleOf(0), this.attempts); } }

  choosePick(slot, i) {
    if (this.mode !== 'design' || !this.what.picks[slot]?.options[i]) return;
    this.slot = slot;
    this.picks[slot] = i;
    sound.play('card_place');
  }
  goSlot(i) { if (this.mode === 'design' && (i === 0 || this.picks[i - 1] >= 0) && i !== this.slot) { this.slot = i; this.hint(this.ruleOf(i), this.attempts + i); } }

  pickDone() {
    if (this.mode !== 'design' || this.picks[this.slot] < 0) return;
    const o = this.what.picks[this.slot].options[this.picks[this.slot]];
    if (!this.attempts) profile.answer(this.ruleOf(this.slot) || o.rule, o.good, 0.36, this.what.title);
    if (this.slot < 2) { this.slot++; this.hint(this.ruleOf(this.slot), this.attempts + this.slot); } else { this.kakiSays = ''; this.go('dials'); }
  }

  runLoop() {
    if (this.mode !== 'dials' || !this.what) return;
    const fx = noEffect();
    this.picks.forEach((k, i) => addEffect(fx, this.what.picks[i].options[k]?.fx));
    this.sim.begin(this.what.group, fx, this.dials, this.what.goal, seedOf(this.what.id));
    this.weekClock = 0;
    this.kakiSays = '';
    sound.layers(true, 1);
    this.go('loop');
  }

  adjustLoop(fix) {
    if (this.mode !== 'check') return;
    const x = fix ? remedy(this.halfWay.worst, this.sim, this.dials) : noEffect();
    this.sim.adjust(this.dials, x);
    this.kakiSays = '';
    this.weekClock = 0;
    sound.play('loop_adjust');
    this.go('loop');
  }

  recordOutcome() {
    const r = this.outcome = this.sim.result(), d = profile.data, stars = profile.stage(this.stageId).stars, old = stars[this.what.id];
    if (old === undefined || r.stars > old) {
      if (old === undefined || old < 2) {
        d.learning += max(0, r.points);
        d.hours += max(0, r.hours);
        d.wellbeing += max(0, r.wellbeing);
        if (r.stars >= 2) d.helped += this.what.group.people;
      }
      stars[this.what.id] = r.stars;
    }
    profile.save();
  }

  retryLoop() {
    if (this.mode !== 'result') return;
    this.attempts++;
    this.slot = 0;
    sound.layers(false);
    sound.setMusic('mus_notice');
    this.go('design');
    this.hint(this.ruleOf(0), this.attempts);
  }

  closeLoop() {
    if (this.mode !== 'result') return;
    const s = this.stage, r = this.rooms[this.room], done = profile.stage(this.stageId).stars;
    sound.layers(false);
    sound.setMusic(s.music);
    for (const p of r.people) { p.face(this.outcome.stars >= 2 ? 'happy' : 'calm'); p.play('idle'); }
    // Step back into the middle, facing the next room that's waiting, or the bus once they're all done.
    const x = r.mid[0] + r.out[0] * 7.6, y = r.mid[1] + r.out[1] * 7.6;
    let look = s.face;
    for (let i = 1; i < this.rooms.length; i++) { const n = this.rooms[(this.room + i) % this.rooms.length]; if (!(n.what.id in done)) { look = unit(n.mid[0] - x, n.mid[1] - y); break; } }
    this.you.stand(x, y, look);
    this.you.play('idle');
    this.camYaw = yawOf(look);
    this.room = -1;
    this.go('walk');
    if (this.allDone) this.toast(`That's everyone here. The ${{ mrt: 'train', bike: 'bike' }[this.by] ?? 'bus'} is ready when you are.`, 6);
  }

  leaveStage() {
    if (this.mode !== 'walk' || !this.stage || !this.roomsDone) return;
    profile.stage(this.stageId).finished = true;
    profile.nextStop();
    profile.save();
    if (this.stage.leave?.length) this.say(this.stage.leave, 'recall'); else { this.after = 'recall'; this.endTalk(); }
    const next = story.nextStop(this.stageId);
    if (next) this.warm(next.id);
  }

  answerRecall(i) {
    const o = this.mode === 'recall' && this.recallPick < 0 && this.stage.recall.options[i];
    if (!o) return;
    this.recallPick = i;
    this.kakiSays = o.why;
    profile.answer(this.stage.recall.rule, o.good, 0.34, "Kaki's question");
    profile.save();
    sound.play(o.good ? 'success' : 'gentle_fail', 0.7);
    this.kaki.playOnce(o.good ? 'happy' : 'think');
  }

  afterRecall() { if (this.mode === 'recall' && this.recallPick >= 0) { this.kakiSays = ''; this.go('stamp'); sound.setMusic('mus_reward', 0.3); } }
  afterStamp() { if (this.mode === 'stamp') { this.after = 'next'; this.endTalk(); } }

  // ---------------------------------------------------------------- exploring
  explore(how = 'fly', to = null) {
    this.panel = '';
    sound.duck(1, 0.6);
    this.cycle.paths.load().catch(() => {});
    this.fadeThrough(() => {
      const from = to ?? (this.stageId || this.railed || this.biked || this.flying ? this.playerPos : [2350, -9750]);
      this.clearStage();
      this.alight();
      this.stageId = '';
      this.drone = [from[0] - (to ? 90 : 0), from[1] - (to ? 170 : 0), this.world.ground(...from) + (to ? 150 : 260)];
      Object.assign(this, { toasts: [], droneYaw: yawOf([0.45, 0.9]), dronePitch: to ? -34 : -20, droneVel: [0, 0, 0], fly: null, travel: 'fly' });
      this.you.hide(true); this.kaki.hide(true);
      this.bus.hide(true); this.bus.locked = true; this.bus.setRoute([], null);
      this.sky.setHour(17.2);
      this.sky.setWeather('clear');
      sound.setMusic('mus_campus');
      sound.setPlace('amb_estate_day');
      this.traffic.focus = from;
      this.traffic.big = null;
      this.traffic.setCount(this.engine.q.level ? 22 : 10);
      this.go('explore');
      this.jump = true;
      if (how !== 'fly') this.setTravel(how);
    });
  }

  flyTo(x, y, high = 150, seconds = 0) {
    if (this.mode !== 'explore') return;
    if (this.travel !== 'fly') this.setTravel('fly');
    const w = this.world, d = hypot(x - this.drone[0], y - this.drone[1]), come = d > 1 ? unit(x - this.drone[0], y - this.drone[1]) : [0.4, 0.9];
    // Stop a little short, so the place itself is in the middle of the view.
    const end = [x - come[0] * high * 1.25, y - come[1] * high * 1.25], to = [...end, max(w.ground(x, y) + high, max(w.roofNear(...end, 40), w.ground(...end)) + 25)], look = norm(sub([x, y, w.ground(x, y) + 6], to));
    const yaw = yawOf(look), pitch = Math.asin(look[2]) / rad;
    this.fly = { t: 0, from: [...this.drone], to, yaw0: this.droneYaw, yaw1: this.droneYaw + turnTo(this.droneYaw * rad, yaw * rad) / rad, pitch0: this.dronePitch, pitch1: pitch, span: seconds || clamp(1.8 + hypot(...sub(to, this.drone)) / 2600, 1.8, 6.5), hop: d * 0.16 };
    sound.play('whoosh_soft');
  }

  setTravel(how) {
    if (this.mode !== 'explore' || how === this.travel || (how === 'mrt' && !this.metro) || (how === 'cycle' && !this.cycle.rides) || (how === 'plane' && !this.planes)) return;
    const w = this.world, [x, y] = this.playerPos, d = this.playerDir, was = this.travel, h = how === 'drive' && w.nearestRoad(x, y, 3, 400);
    if (was === 'plane' && /drive|walk|cycle/.test(how)) { if (!this.middle) this.fadeThrough(() => this.land(how)); return; }
    if (how === 'drive' && !h) { this.toast("There isn't a road the bus can use near here."); return; }
    if (how === 'plane') { this.toAirport(); return; }
    if (was === 'mrt') { this.metro.leave(); sound.setPlace('amb_estate_day'); }
    if (was === 'cycle') this.cycle.leave();
    if (was === 'plane') { this.pilot.leave(); sound.setPlace('amb_estate_day'); sound.setMusic('mus_campus'); }
    if (how === 'cycle') {
      this.bus.locked = true; this.bus.hide(true); this.you.hide(true); this.kaki.hide(true);
      this.fly = null;
      this.travel = how;
      this.cycle.roam(x, y, d);
      this.jump = true;
      return;
    }
    if (how === 'mrt') { this.overlook(this.metro.rail.nearest(x, y)[0], null, was !== 'fly'); this.bus.locked = true; this.bus.hide(true); this.you.hide(true); this.kaki.hide(true); this.travel = how; return; }
    if (how === 'drive') {
      const forward = h.road.oneWay || dot(h.dir, d) >= 0, dir = forward ? h.dir : [-h.dir[0], -h.dir[1]], s = w.laneSide(h.road, 0, forward), l = left(h.dir);
      this.bus.place(h.x + l[0] * s, h.y + l[1] * s, dir, h.h);
      this.bus.setRoute([], null);
      this.bus.display('LL  Off Service');
      this.bus.seatCaptain(this.captain);
      this.bus.hide(false);
      this.bus.locked = false;
      this.bus.help = false;
      this.camYaw = this.camPitch = 0;
    } else if (how === 'walk') {
      let q = [x, y], z = w.ground(x, y);
      if (was === 'drive') {
        // Out onto the kerb, or behind the bus where the kerb is the edge of a bridge.
        const l = left(this.bus.dir), b = this.bus;
        q = [x + l[0] * 3.4, y + l[1] * 3.4];
        z = w.surface(q[0], q[1], b.z);
        if (z < b.z - 1.5) { q = [x - b.dir[0] * 8.5, y - b.dir[1] * 8.5]; z = w.surface(q[0], q[1], b.z); }
      }
      q = w.pushOut(q[0], q[1], 0.6, z + 1);
      this.you.hide(false);
      this.you.stand(q[0], q[1], d, z - w.ground(q[0], q[1]));
      this.you.play('idle');
      this.camYaw = yawOf(d);
      this.camPitch = -12;
      this.kaki.hide(false);
      this.kakiAt = [q[0], q[1], this.you.z + 2];
    } else {
      this.drone = [x - d[0] * 60, y - d[1] * 60, w.ground(x, y) + 90];
      this.droneYaw = yawOf(d);
      this.dronePitch = -32;
      this.droneVel = [0, 0, 0];
      this.fly = null;
    }
    if (how !== 'drive') { this.bus.locked = true; if (how === 'fly') this.bus.hide(true); }
    if (how !== 'walk') { this.you.hide(true); this.kaki.hide(true); }
    this.travel = how;
    this.jump = true;
  }

  /** Up to the airport: the flight board, and somebody's flight to watch. */
  toAirport() {
    this.panel = '';
    sound.duck(1, 0.6);
    const go = () => {
      this.metro?.leave(); this.cycle.leave(); this.arrivals.leave();
      this.bus.locked = true; this.bus.hide(true); this.you.hide(true); this.kaki.hide(true);
      this.fly = null;
      this.travel = 'plane';
      this.pilot.see();
      this.traffic.focus = this.playerPos;
      this.traffic.big = null;
      sound.setMusic('mus_fly');
      sound.setPlace('amb_runway');
      this.jump = true;
    };
    this.middle ? go() : this.fadeThrough(go);
  }

  /** Out of a plane and on to the ground: at the bus stop outside the terminal, wherever the plane was. */
  land(how) {
    const W = this.world.island.rides.overseas.way, i = how === 'drive' ? 0 : 7, a = W[i], b = W[i + 4], d = unit(b[0] - a[0], b[1] - a[1]), l = left(d), kerb = [a[0] + l[0] * 4.6, a[1] + l[1] * 4.6];   // on foot, a little past the shelter
    this.pilot.leave();
    sound.setPlace('amb_estate_day'); sound.setMusic('mus_campus');
    this.fly = null;
    if (how === 'drive') {
      this.bus.place(a[0], a[1], d);
      this.bus.setRoute([], null);
      this.bus.display('LL  Off Service');
      this.bus.seatCaptain(this.captain);
      this.bus.hide(false);
      this.bus.locked = this.bus.help = false;
      this.camYaw = this.camPitch = 0;
    } else if (how === 'cycle') { this.cycle.roam(...kerb, d, true); this.landing = true; } else {
      this.you.hide(false); this.kaki.hide(false);
      this.you.stand(...kerb, d);
      this.you.play('idle');
      this.camYaw = yawOf(d); this.camPitch = -12;
      this.kakiAt = [...kerb, this.you.z + 2];
    }
    this.travel = how;
    this.traffic.focus = this.playerPos;
    this.jump = true;
  }

  /** On the runway in a plane of your own. */
  takeOff(name = '02L', kind) {
    if (this.travel !== 'plane') return;
    this.fadeThrough(() => { this.pilot.ready(name, kind); this.jump = true; });
  }

  /** By bike to the path nearest a spot on the map. */
  async rideAt(x, y) {
    const P = this.cycle.paths;
    try { await P.load(); } catch { return; }
    const p = P.near(x, y, 900);
    if (!p) { this.toast("There isn't a cycling path near there. Try somewhere else.", 5); return; }
    const back = p.dir.map((v) => -v), [dx, dy] = P.run(p, p.dir) >= P.run(p, back) ? p.dir : back;
    this.rideFrom({ x: p.x, y: p.y, dx, dy });
  }

  /** On a bike at the start of one of the island's named paths, or exactly here, wherever that is. */
  async rideFrom(p) {
    if (this.mode !== 'explore') return;
    this.panel = '';
    sound.duck(1, 0.6);
    sound.play('bike_stand');
    try { await this.cycle.paths.load(); if (p.n) p = this.cycle.paths.start(p); } catch { /* the squares have paths of their own */ }
    this.fadeThrough(() => {
      this.metro?.leave(); this.pilot.leave();
      this.bus.locked = true; this.bus.hide(true); this.you.hide(true); this.kaki.hide(true);
      this.travel = 'cycle';
      this.fly = null;
      this.cycle.roam(p.x, p.y, [p.dx, p.dy], true);
      this.landing = true;  // the streets aren't here yet, so the path may turn out to be on a bridge
      this.traffic.focus = this.playerPos;
      this.traffic.big = null;
      sound.setPlace('amb_park');
      this.jump = true;
    });
  }

  // ---------------------------------------------------------------- exploring by MRT
  /** Up above a station, looking down on its line. start: the camera was at street level, so begin from there. */
  overlook(station, line = null, start = false) {
    const M = this.metro, w = this.world, g = w.ground(station.x, station.y), high = this.tall ? 3400 : 2500, below = this.tall ? high * 0.24 : 0;  // on an upright screen the card covers the top, so the station sits lower
    line ??= M.line && station.stops.some((q) => q.service.line === M.line) ? M.line : station.stops[0].service.line;
    if (start) { this.drone = [...this.view.at]; this.drone[2] = max(this.drone[2], g + 60); this.droneYaw = yawOf(this.view.look); this.dronePitch = -10; }
    if (M.phase !== 'plan') M.plan(line, station); else M.look(line, station);
    const to = [station.x - high * 0.25, station.y - high * 0.86 + below, g + high], look = norm([high * 0.25, high * 0.86, -high]), yaw = yawOf(look), far = hypot(...sub(to, this.drone));
    this.fly = { t: 0, from: [...this.drone], to, yaw0: this.droneYaw, yaw1: this.droneYaw + turnTo(this.droneYaw * rad, yaw * rad) / rad, pitch0: this.dronePitch, pitch1: Math.asin(look[2]) / rad, span: clamp(1.4 + far / 5200, 1.4, 4.5), hop: hypot(to[0] - this.drone[0], to[1] - this.drone[1]) * 0.06 };
  }

  /** Down to a platform, to wait for a train going one way. */
  toPlatform(stop) {
    if (this.travel !== 'mrt') return;
    sound.play('tap_card');
    this.fadeThrough(() => {
      this.metro.wait(stop);
      this.fly = null;
      this.traffic.focus = this.playerPos;
      this.sky.setWeather(this.sky.wetGoal ? 'rain' : 'clear');
      sound.setPlace('amb_station', 1.5, 0.7);
      this.jump = true;
    });
  }

  /** Back up to the map of the lines. */
  toMap() {
    const st = this.metro.station;
    this.fadeThrough(() => {
      const g = this.world.ground(st.x, st.y);
      this.metro.leave();
      this.drone = [st.x - 60, st.y - 210, g + 260]; this.droneYaw = 74; this.dronePitch = -46;
      this.overlook(st, this.metro.line);
      sound.setPlace('amb_estate_day');
      this.jump = true;
    }, 0.4);
  }

  /** Out through one of a station's exits, on foot. */
  walkOut(exit) {
    const st = this.metro.station, to = exit ?? st.exits[0] ?? st;
    sound.play('tap_card');
    this.fadeThrough(() => {
      let d = unit(to.x - st.x, to.y - st.y);
      if (!d[0] && !d[1]) d = [0, 1];
      this.metro.leave();
      this.travel = 'fly';
      this.drone = [to.x + d[0] * 4, to.y + d[1] * 4, 0];
      this.view.look = [...d, 0];
      this.setTravel('walk');
      this.landing = true;  // the streets aren't here yet, so there may be a wall in the way
      sound.setPlace('amb_estate_day');
    });
  }

  // ---------------------------------------------------------------- every frame
  update(real) {
    const dt = min(real, 0.1), I = this.input;
    if (this.fade !== this.fadeGoal) {
      if (this.waiting && this.fadeGoal < this.fade) {
        this.waiting = !this.placeReady(real);
        if (!this.waiting && this.landing && this.biked) { this.landing = false; this.cycle.land(); this.jump = true; }
        if (!this.waiting && this.landing) { this.landing = false; const y = this.you, q = this.world.pushOut(y.x, y.y, 0.6, this.world.ground(y.x, y.y) + 1); y.stand(q[0], q[1], y.dir, this.world.surface(q[0], q[1], y.z) - this.world.ground(q[0], q[1])); this.kakiAt = [q[0], q[1], y.z + 2]; this.jump = true; }
        if (!this.waiting && this.mode === 'ride' && !this.railed && !this.biked && !this.flying && !this.landed) { const b = this.bus, d = b.dir; this.city.greenAhead(b.x + d[0] * 5.5, b.y + d[1] * 5.5, d[0], d[1]); }
      } else this.fade += clamp(this.fadeGoal - this.fade, -dt * this.fadeSpeed, dt * this.fadeSpeed);
      if (this.fade >= 1 && this.middle && this.middle !== this.busy) {
        const m = this.middle;
        this.middle = this.busy = () => {};
        m();
        this.middle = null;
        Object.assign(this, { fadeGoal: 0, fadeSpeed: 1.6, waiting: true, waitClock: 0, frames: 0 });
      }
    }
    for (const t of this.toasts) t.left -= dt;
    this.toasts = this.toasts.filter((t) => t.left > 0);
    this.held = !!this.panel;
    const still = (this.waiting && this.frames > 3) || (this.held && this.mode !== 'title');
    if (still) { this.bus.drive(0, 1, 0); if (this.held) this.bus.idle(0), this.bus.run(0), this.bus.tick(0), this.metro?.hush(), this.cycle.hush(), this.pilot.hush(); } else {
      this.time += dt;
      if (this.mode === 'title') this.updateTitle(dt);
      else if (this.mode === 'ride') this.updateRide(dt, I);
      else if (this.mode === 'talk' || this.mode === 'finale') this.updateTalk(dt, I);
      else if (this.mode === 'walk') this.updateWalk(dt, I);
      else if (this.mode === 'loop') this.updateLoop(dt);
      else if (this.mode === 'explore') this.updateExplore(dt, I);
      if (this.built) this.updateCrowd(dt);
      if (!this.kaki.hidden && !this.landed) this.updateKaki(dt, I);
      for (const f of this.fans) f.rotation.y += 3.3 * dt;
      this.bus.update(dt);
      this.traffic.update(dt);
    }
    const eye = this.engine.camera.position;
    for (const p of [...this.cast, ...this.crowd]) p.update(dt, eye);
    this.you.update(dt, eye);
    this.kaki.update(dt, eye);
    this.frame(dt, I);
    this.trains?.update(this.held ? 0 : dt, this.view.at);
    this.air?.update(this.held ? 0 : dt, this.view.at);
    this.planes?.update(this.held ? 0 : dt, this.view.at);
    if (this.metro) { this.metro.mood(this.waiting ? 1 : dt); this.metro.net.update(this.trains.clock, this.railed ? { v: this.metro.service, d: this.metro.d } : null); }
    this.light();
    sound.update(real);
  }

  /** Is everything in view here yet? The curtain stays shut until it is. */
  placeReady(dt) {
    this.waitClock += dt;
    if (++this.frames < 3) return false;  // the camera needs a frame or two to get there first
    if (this.metro?.buried) { this.arriving = this.pending ? 0.6 : 1; return !this.pending || this.waitClock > 20; }  // no streets to wait for down here
    const near = this.near(), q = this.engine.q, reach = this.mode === 'title' || this.aloft || this.flying ? q.reach : min(q.reach, 600);
    const streets = this.city.flocks ? this.city.ready(near.x, near.y, reach) : 0, marks = this.city.marksReady(near.x, near.y, reach), planes = !(this.flying || this.landed) || (this.air?.built && this.planes?.herds);
    this.arriving = min(streets, this.pending || !planes ? 0.96 : 1);
    if (this.waitClock > 45) { console.warn('gave up waiting', streets, this.pending); return true; }
    return streets >= 1 && (marks || this.waitClock > 6) && ((!this.pending && planes) || this.waitClock > 20) && !this.city.jobs.length;
  }

  updateTitle(dt) {
    const s = SHOTS[this.shot % SHOTS.length];
    if (!this.shotClock) { this.sky.setHour(s.hour); this.jump = true; }
    this.shotClock += dt;
    this.lull = this.panel ? 4 : max(0, this.lull - dt);  // not as soon as a panel closes: often another one is about to open
    if (this.shotClock > s.time - 0.8 && !this.lull && !this.middle && !this.fadeGoal) this.fadeThrough(() => { this.shot++; this.shotClock = 0; }, 0.8);
  }

  updateRide(dt, I) {
    if (this.railed) { this.metro.update(dt, I); this.traffic.focus = this.playerPos; return; }
    if (this.biked) { this.cycle.update(dt, I); if (this.biked) this.traffic.focus = this.playerPos; return; }
    if (this.flying) { this.pilot.update(dt, I); this.traffic.focus = this.playerPos; return; }
    if (this.landed) { this.arrivals.update(dt, I); return; }
    const s = this.stage, b = this.bus;
    b.drive(I.gas, I.brake, I.move[0]);
    if (this.later && b.remaining < 26 && !this.middle) this.jumpOn();
    if (I.horn) sound.play('horn');
    if (I.camera) { this.busCam = (this.busCam + 1) % 3; this.jump = true; }
    if (I.door || (I.use && this.atStop)) b.toggleDoors();
    this.traffic.focus = [b.x, b.y];
    this.traffic.big = [b.x, b.y, b.dir];
    if (this.meeting) {
      // A plane rolls over the road just as the bus comes to its bridge.
      const m = this.meeting, wait = (s.over.at - (this.rideStart - this.togo)) / 11, o = m.f.now;
      this.planes.keep(m, wait);
      if (!m.said && abs(wait) < 3 && o && hypot(o.x - b.x, o.y - b.y) < 190) { m.said = true; this.rideBy = s.over.by; this.rideLine = s.over.say; this.rideClock = 2.6 + s.over.say.length * 0.047; sound.blip(story.voiceOf(story.withAge(s.over.by, this.stageId))); }
      if (wait < -8) { this.meeting = null; this.planes.rate = 1; }
    }
    // The talk on the bus is spread along the way.
    if ((this.rideClock -= dt) <= 0) {
      const way = 1 - this.togo / this.rideStart, L = s.ride ?? [];
      if (this.rideLine) { this.rideLine = ''; this.rideClock = 0.8; }
      else if (L[this.rideLineAt] && way >= this.rideLineAt * 0.85 / L.length - 0.02 && b.kmh > 2) {
        const l = L[this.rideLineAt++];
        this.rideBy = l.by;
        this.rideLine = l.say;
        this.rideClock = 2.2 + l.say.length * 0.047;
        sound.blip(story.voiceOf(story.withAge(l.by, this.stageId)));
      }
    }
    this.atStop = !this.later && b.inTheBox() && abs(b.kmh) < 1.5;
    if (b.reds > 0 && !this.told.red) { this.told.red = true; this.toast("That one was red. Everyone's all right, but let's wait for the next.", 5); }
    if (b.bumps > 0 && !this.told.bump) { this.told.bump = true; this.toast('Aiyo. Gently now: some of our passengers are standing.', 4.5); }
    if ((this.helpClock -= dt) < 0) {
      this.helpClock = 22;
      if (this.time < 8) this.toast(I.touch ? "Hold Go to drive and Brake to stop. I'll help with the steering." : "Hold W to go, S to brake. I'll help with the steering.", 6, false);
      else if (b.remaining < 90 && b.remaining > 6 && !this.later) this.toast('Our stop is just ahead. Stop inside the yellow box.', 5, false);
      else if (b.kmh < 3 && !this.atStop && !I.touch) this.toast(story.helpLines[floor(random() * story.helpLines.length)], 5, false);
    }
    if (b.remaining < 75 && b.remaining > 40 && !this.told.bell && !this.later) { this.told.bell = true; sound.play('bell_bus'); }
    if (this.atStop && b.doorsOpen) {
      this.doorClock += dt;
      if (this.doorClock > 1.6 && !this.rideDone) {
        this.rideDone = true;
        const [ahead, kerb] = b.offset(), r = profile.stage(this.stageId);
        this.rideStars = 1 + (abs(ahead) < 2.2 && kerb < 1.5 ? 1 : 0) + (!b.bumps && !b.reds && b.jerks < 3 ? 1 : 0);
        r.ride = max(r.ride, this.rideStars);
        profile.save();
        sound.play(`star_${this.rideStars}`);
        this.toast(this.rideStars === 3 ? 'Beautifully done. You could balance a kopi on that.' : this.rideStars === 2 ? 'Nice stop, Captain.' : "We're here, and that's what counts.", 3.5);
        this.enterStage(this.stageId);
      }
    } else this.doorClock = 0;
  }

  updateTalk(dt, I) {
    const l = this.line;
    if (!l) return;
    this.lineClock += dt;
    const was = this.shown;
    if (this.shown < l.say.length) {
      this.shown = min(l.say.length, max(this.shown, floor(this.lineClock * 44)));
      if ((this.blipClock -= dt) <= 0 && this.shown > was) { this.blipClock = 0.085; if (/\p{L}/u.test(l.say[this.shown - 1])) sound.blip(story.voiceOf(story.withAge(l.by, this.stageId))); }
      if (this.shown >= l.say.length) this.speaker(l.by)?.talk(false);
    }
    if (I.use) this.nextLine();
  }

  updateWalk(dt, I) {
    const w = this.world, s = this.stage, y = this.you, F = [cos(this.camYaw * rad), sin(this.camYaw * rad)], R = [F[1], -F[0]];
    let want = [F[0] * I.move[1] + R[0] * I.move[0], F[1] * I.move[1] + R[1] * I.move[0]];
    const push = min(1, hypot(...want));
    if (push > 0.1) {
      want = unit(...want);
      // A brisk captain: the clips play a little faster to match, so the feet don't slide.
      const run = I.fast || (I.touch && push > 0.96), pace = run ? 1.55 : 1.6, speed = (run ? y.runSpeed : y.walkSpeed) * pace * push;
      let P = [y.x + want[0] * speed * dt, y.y + want[1] * speed * dt];
      for (const r of this.rooms) {
        // Room walls: slide along the back and sides, and step back out of the front, because its people have the floor.
        const o = [P[0] - r.mid[0], P[1] - r.mid[1]], l = left(r.out), a = dot(o, r.out), b = dot(o, l);
        if (abs(b) < 3.95 && a > -2.95 && a < 2.55) P = [r.mid[0] + r.out[0] * 2.6 + l[0] * b, r.mid[1] + r.out[1] * 2.6 + l[1] * b];
      }
      const under = (p) => (s ? w.floor(p[0], p[1]) : w.surface(p[0], p[1], y.z) + 0.05);
      P = w.pushOut(P[0], P[1], 0.4, y.z + 1);
      if (s && this.mode === 'walk') { const o = [P[0] - s.at[0], P[1] - s.at[1]], d = hypot(...o); if (d > 26) P = [s.at[0] + o[0] / d * 26, s.at[1] + o[1] / d * 26]; }
      if (!s && under(P) < y.z - 1.5) P = [y.x, y.y];  // no stepping off the side of a bridge
      y.x = P[0]; y.y = P[1];
      y.turn += turnTo(y.turn, facing(...want)) * min(1, dt * 9);
      y.z = lean(y.z, under(P), dt, 14);  // up and down kerbs without a jolt
      y.place();
      y.play(run ? 'run' : 'walk', true, 0.2, pace * push);
      if ((this.settle -= dt) <= 0) { this.settle = run ? 0.27 : 0.40; sound.play(`step_${1 + floor(random() * 6)}`, 0.35); }
    } else y.play('idle', true, 0.25);
    if (I.look[0] || I.look[1]) {
      this.camYaw -= I.look[0];
      this.camPitch = clamp(this.camPitch - I.look[1], -55, 22);
      this.camHold = 1.6;
    } else if ((this.camHold -= dt) < 0 && push > 0.1 && abs(I.move[0]) > 0.05) this.camYaw += turnTo(this.camYaw * rad, atan2(want[1], want[0])) / rad * min(1, dt * 0.9);
    this.camDist = clamp(this.camDist - I.zoom * 0.5, 2.6, 9);
    if (this.mode !== 'walk') return;
    this.nearRoom = -1;
    let best = 5.6;
    this.rooms.forEach((r, i) => { const d = hypot(y.x - r.mid[0] - r.out[0] * 1.5, y.y - r.mid[1] - r.out[1] * 1.5); if (d < best) { best = d; this.nearRoom = i; } });
    if (this.nearRoom >= 0 && I.use) this.openRoom(this.nearRoom);
  }

  updateLoop(dt) {
    const S = this.sim;
    this.weekClock += dt;
    if (this.weekClock < 1.15) return;
    this.weekClock -= 1.15;
    S.step();
    sound.play('loop_tick', 0.5, 0.9 + 0.03 * S.week);
    sound.layers(true, 1 + S.week * 0.32);
    if (S.week === WEEKS / 2) {
      this.halfWay = S.check();
      this.kakiSays = story.checkLines[this.halfWay.worst] ?? '';
      this.kaki.playOnce(this.halfWay.worst === 'fine' ? 'happy' : 'alert');
      this.go('check');
    } else if (S.done) {
      this.recordOutcome();
      const n = this.outcome.stars;
      sound.layers(true, 2);
      sound.play(n >= 2 ? 'success' : 'gentle_fail');
      for (const p of this.rooms[this.room]?.people ?? []) { p.face(n >= 2 ? 'happy' : n === 1 ? 'thinking' : 'worried'); if (n === 3) p.playOnce('cheer'); }
      this.kakiSays = '';
      this.go('result');
    }
  }

  updateExplore(dt, I) {
    const w = this.world, b = this.bus;
    if (this.travel === 'drive') {
      b.drive(I.gas, I.brake, I.move[0]);
      if (I.horn) sound.play('horn');
      if (I.door) b.toggleDoors();
      if (I.camera) { this.busCam = (this.busCam + 1) % 3; this.jump = true; }
      this.traffic.focus = [b.x, b.y];
      this.traffic.big = [b.x, b.y, b.dir];
      return;
    }
    if (this.travel === 'walk') { this.updateWalk(dt, I); this.traffic.focus = this.playerPos; return; }
    if (this.flying) { this.pilot.update(dt, I); this.traffic.focus = this.playerPos; return; }
    if (this.biked) { this.cycle.update(dt, I); this.traffic.focus = this.playerPos; return; }
    if (this.railed) { this.metro.update(dt, I); this.traffic.focus = this.playerPos; return; }
    const D = this.drone, f = this.fly;
    if (f) {
      f.t = min(1, f.t + dt / f.span);
      const e = smooth(smooth(f.t)), k = smooth(clamp(f.t * 1.2, 0, 1));
      this.drone = mix3(f.from, f.to, e);
      this.drone[2] += f.hop * sin(e * PI);
      this.droneYaw = mix(f.yaw0, f.yaw1, k);
      this.dronePitch = mix(f.pitch0, f.pitch1, k);
      if (f.t >= 1 || hypot(...I.move) > 0.3) { this.fly = null; this.droneVel = [0, 0, 0]; }
    } else {
      this.droneYaw -= I.look[0];
      this.dronePitch = clamp(this.dronePitch - I.look[1], -88, 40);
      const high = max(8, D[2] - w.ground(D[0], D[1])), speed = clamp(high * 0.75, 9, 900) * (I.fast ? 2.6 : 1), a = this.droneYaw * rad, d = aim(this.droneYaw, this.dronePitch);
      const go = [cos(a) * I.move[1] + sin(a) * I.move[0] + d[0] * I.zoom * 6, sin(a) * I.move[1] - cos(a) * I.move[0] + d[1] * I.zoom * 6, 0.75 * I.up + d[2] * I.zoom * 6];
      this.droneVel = this.droneVel.map((v, i) => lean(v, go[i] * speed, dt, 3.2));
      for (let i = 0; i < 3; i++) D[i] += this.droneVel[i] * dt;
    }
    const P = this.drone, low = max(w.ground(P[0], P[1]) + 2.5, w.insideBlock(P[0], P[1]) ? w.roofNear(P[0], P[1], 1) + 2 : 0);
    P[0] = clamp(P[0], -29000, 33000); P[1] = clamp(P[1], -21000, 19000); P[2] = clamp(P[2], low, 9000);
    this.traffic.focus = P.slice(0, 2);
  }

  kakiPlace() {
    // Beside the captain, a little ahead of one shoulder: the left, or the one nearer the camera while these two talk, so we see both faces.
    const y = this.you, d = y.dir, l = left(d), side = this.facingYou && !this.gathered ? -0.78 : 0.78;
    return [y.x + d[0] * 0.38 + l[0] * side, y.y + d[1] * 0.38 + l[1] * side, y.z + y.tall * 0.74];
  }

  updateKaki(dt, I) {
    this.kakiClock += dt;
    const speaks = this.line?.by === 'kaki', y = this.you, V = this.view, k = this.kaki, r = this.rooms[this.room];
    let goal, look;
    if (r) {
      // A corner of the picture is hers: beside the room while people talk, then next to the board.
      const talk = this.mode === 'talk', t = this.tall, on = (x, h, m) => this.onScreen(x, h, m);
      goal = talk ? (speaks ? on(t ? 0.30 : 0.27, 0.42, 2.6) : on(t ? 0.10 : 0.06, 0.36, 4.4)) : t ? on(0.86, this.mode === 'loop' || this.mode === 'check' ? 0.26 : 0.30, 4.6) : this.mode === 'loop' || this.mode === 'check' ? on(0.86, 0.40, 3.6) : on(0.50, 0.97, 3.6);
      look = sub(mix3([...r.mid, r.base + 1.2], V.at, talk && !speaks ? 0.62 : 0.94), goal);
    } else if (this.mode === 'talk' || this.mode === 'finale') {
      goal = this.kakiPlace();
      const d = y.dir;
      look = this.facingYou ? sub(mix3([y.x + d[0] * 2.5, y.y + d[1] * 2.5, y.z], V.at, speaks ? 0.9 : 0.5), goal) : [...d, 0];
    } else {
      // A little ahead of the captain. She looks back to chat when they stand still.
      const d = y.dir, l = left(d);
      goal = [y.x + d[0] * 0.95 - l[0] * 0.85, y.y + d[1] * 0.95 - l[1] * 0.85, y.z + y.tall * 0.8];
      look = hypot(...I.move) > 0.1 ? [...d, 0] : sub(mix3(y.head(), V.at, 0.7), goal);
    }
    goal[2] += sin(this.kakiClock * 1.9) * 0.04;
    this.kakiAt = hypot(...sub(this.kakiAt, goal)) > 15 || this.jump ? goal : this.kakiAt.map((v, i) => lean(v, goal[i], dt, 3.4));
    k.x = this.kakiAt[0]; k.y = this.kakiAt[1]; k.z = this.kakiAt[2];
    k.turn += turnTo(k.turn, facing(look[0], look[1])) * min(1, dt * 5);
    k.place();
    k.group.rotation.x = lean(k.group.rotation.x, -clamp(atan2(look[2], hypot(look[0], look[1])), -0.31, 0.31), dt, 5);
  }

  updateCrowd(dt) {
    const s = this.stage, w = this.world;
    if (!s || this.chat.length) return;  // everyone waits while people talk
    for (const p of this.crowd) {
      if (p.path.length || random() > dt * 0.16) continue;
      // Stroll to somewhere else on the near side of the plaza.
      for (let k = 0; k < 6; k++) {
        const d = spun(s.face, random() * 2.5 - 1.25), r = 9 + random() * 10, to = [s.at[0] + d[0] * r, s.at[1] + d[1] * r];
        let clear = hypot(to[0] - s.at[0] - s.face[0] * 4.6, to[1] - s.at[1] - s.face[1] * 4.6) > 3.5;
        for (let i = 1; i <= 6 && clear; i++) {
          const q = [mix(p.x, to[0], i / 6), mix(p.y, to[1], i / 6)], h = w.nearestRoad(...q, 1, 8);
          clear = !w.insideBlock(...q) && !(h && h.d < h.road.w / 2 + 0.5);
        }
        if (clear) { p.walkTo([to]); break; }
      }
    }
  }

  // ---------------------------------------------------------------- lamps
  light() {
    const near = this.near(), list = [], power = 0.11 + 0.89 * this.sky.lamps, night = U.uNight.value;
    for (const [x, y, z, r, c] of this.lamps) list.push([x, y, z, r, c.map((v) => v * power)]);
    if (this.metro?.on) list.push(...this.metro.lights());
    if (this.biked) list.push(...this.cycle.lights());
    if (this.flying) list.push(...this.pilot.lights());
    if (this.landed) list.push(...this.arrivals.lights());
    if (this.mode !== 'title') list.push(...this.bus.lamps());
    if (night > 0.05 && list.length < 8 && this.mode !== 'title' && !this.engine.buried) for (const [, x, y, z] of this.city.lampsNear(near.x, near.y, 8 - list.length)) list.push([x, y, z, 26, [6.2 * night, 4.5 * night, 2.9 * night]]);
    const e = this.engine.camera.position, n = min(8, list.length);
    list.sort((a, b) => hypot(a[0] - near.x, a[1] - near.y) - hypot(b[0] - near.x, b[1] - near.y));
    for (let i = 0; i < n; i++) { const [x, y, z, r, c] = list[i]; U.uLampAt.value[i].set(x - e.x, z - e.y, -y - e.z, r); U.uLampCol.value[i].set(...c); }
    U.uLamps.value = power > 0.02 || night > 0.05 ? n : 0;
  }

  // ---------------------------------------------------------------- camera
  /** What the nearest streets and sharpest shadows belong to. */
  near() {
    const { at, look } = this.view;
    if (this.landed) return this.arrivals.near();
    if (this.mode === 'title' || this.aloft || this.flying) {
      const high = max(1, at[2] - this.world.ground(at[0], at[1])), down = max(0.12, -look[2]), d = min(high / down * hypot(look[0], look[1]), this.engine.q.reach * 0.7), u = unit(look[0], look[1]);
      return { x: at[0] + u[0] * d, y: at[1] + u[1] * d };
    }
    if (this.railed) { const u = unit(look[0], look[1]), k = this.metro.aboard && this.metro.view() < 2 ? 6 : 16; return { x: at[0] + u[0] * k, y: at[1] + u[1] * k, z: at[2] }; }
    if (this.biked) { const b = this.cycle.bike, d = b.dir; return { x: b.x + d[0] * 9, y: b.y + d[1] * 9 }; }
    if (this.mode === 'ride' || (this.mode === 'explore' && this.travel === 'drive')) { const d = this.bus.dir; return { x: this.bus.x + d[0] * 14, y: this.bus.y + d[1] * 14 }; }
    const r = this.rooms[this.room];
    if (r) return { x: r.mid[0] + r.out[0] * 3, y: r.mid[1] + r.out[1] * 3 };
    return { x: this.you.x, y: this.you.y };
  }

  get aspect() { return innerWidth / max(1, innerHeight); }
  /** The angles below are for a wide screen. On a tall one the view keeps most of its height and loses its sides. */
  across(fov) { const a = this.aspect; return a >= 1.6 ? fov : 2 * atan(tan(fov * rad / 2) / 1.778 * mix(1.5, 1.06, clamp((a - 0.45) / 1.15, 0, 1)) * a) / rad; }

  /**
   * Backs the camera away until every point sits inside part of the picture.
   * from: the way from them to the camera. part: left, right, top and bottom, as fractions of the screen.
   */
  fit(points, from, down, fov, part, nearest) {
    if (!points.length) return null;
    const f = norm([-from[0], -from[1], -tan(down * rad)]), r = norm([f[1], -f[0], 0]), u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]], O = points[0], d3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    fov = this.across(fov);
    const half = tan(fov * rad / 2), high = half / this.aspect, L = (part[0] * 2 - 1) * half, R = (part[1] * 2 - 1) * half, T = (1 - part[2] * 2) * high, B = (1 - part[3] * 2) * high;
    let right = -1e18, lefts = 1e18, top = -1e18, low = 1e18, front = 1e18;
    for (const p of points) {
      const v = sub(p, O), x = d3(v, f), y = d3(v, r), z = d3(v, u);
      right = max(right, y - R * x); lefts = min(lefts, y - L * x); top = max(top, z - T * x); low = min(low, z - B * x); front = min(front, x);
    }
    const x = min((lefts - right) / (R - L), (low - top) / (T - B), front - nearest), y = 0.5 * (right + R * x + lefts + L * x), z = 0.5 * (top + T * x + low + B * x);
    const at = O.map((o, i) => o + f[i] * x + r[i] * y + u[i] * z);
    at[2] = max(at[2], this.world.floor(at[0], at[1]) + 0.55);
    return { at, look: f, fov };
  }

  /** Where something would show at this place on the screen, so many metres from the camera. */
  onScreen(x, y, metres) {
    const { at, look: f, fov } = this.view, half = tan(fov * rad / 2), r = norm([f[1], -f[0], 0]), u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]], a = (x * 2 - 1) * half, b = (1 - y * 2) * half / this.aspect;
    return at.map((v, i) => v + (f[i] + r[i] * a + u[i] * b) * metres);
  }

  /** Head and body, down to a share of their height above the ground (0 for the feet). */
  body(p, low) { const h = p.head(); return [[h[0], h[1], h[2] + p.tall * 0.06], [h[0], h[1], p.z + p.tall * low]]; }

  /** Whoever's in the chat but between the camera and what it's looking at steps out of the picture, until the next cut. */
  stepAside(from, to) {
    for (const p of this.chat) p.hide(!!from && to.some((q) => { const dx = q[0] - from[0], dy = q[1] - from[1], t = clamp(((p.x - from[0]) * dx + (p.y - from[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1); return t < 0.95 && hypot(p.x - from[0] - dx * t, p.y - from[1] - dy * t) < 0.62; }));
  }

  frame(dt, I) {
    const w = this.world, calm = profile.data.calm, tall = this.tall, b = this.bus, under = clamp((this.boardTop ?? 0.4) - 0.03, 0.26, 0.74), toSpeaker = tall ? mix(0.70, 0.30, clamp((this.aspect - 0.46) / 0.55, 0, 1)) : 0.22;
    let V = this.view, ease = 3.2;
    const set = (v) => { if (v) V = v; };
    if (this.mode === 'title') {
      const s = SHOTS[this.shot % SHOTS.length], t = calm ? 0.5 : clamp(this.shotClock / s.time, 0, 1), up = (p) => [p[0], p[1], p[2] + w.ground(p[0], p[1])], at = mix3(up(s.a), up(s.b), t), d = norm(sub(mix3(up(s.from), up(s.to), t), at));
      // Leave room on the left for the title; on a phone, underneath it.
      const [x, y] = tall ? d : spun(d, 9 * rad);
      V = { at, look: tall ? norm([x, y, d[2] + 0.10]) : [x, y, d[2]], fov: this.across(s.fov) };
      ease = 100;
    } else if (this.railed) {
      V = this.metro.camera(dt, I);
      ease = V.ease;
    } else if (this.biked) {
      V = this.cycle.camera(dt, I);
      ease = V.ease;
    } else if (this.flying) {
      V = this.pilot.camera(dt, I);
      ease = V.ease;
    } else if (this.landed) {
      V = this.arrivals.camera(dt, I);
      ease = V.ease;
    } else if (this.mode === 'ride' || (this.mode === 'explore' && this.travel === 'drive')) {
      if (I.look[0] || I.look[1]) {
        this.camYaw = clamp(this.camYaw - I.look[0], -170, 170);
        this.camPitch = clamp(this.camPitch - I.look[1], -40, 25);
        this.camHold = 1.8;
      } else if ((this.camHold -= dt) < 0) { this.camYaw = lean(this.camYaw, 0, dt, 2); this.camPitch = lean(this.camPitch, 0, dt, 2); }
      const yaw = b.heading / rad;
      if (this.busCam === 2) {
        // From the captain's seat, leaning towards the middle so the pillar beside them doesn't fill the view.
        const p = b.frame.localToWorld(new THREE.Vector3(-0.42, 2.05, 4.78)), d = new THREE.Vector3(...((a, e) => [sin(a) * cos(e), sin(e), cos(a) * cos(e)])((this.camYaw + 4) * rad, (this.camPitch - 4) * rad)).applyQuaternion(b.frame.getWorldQuaternion(new THREE.Quaternion()));
        V = { at: [p.x, -p.z, p.y], look: [d.x, -d.z, d.y], fov: this.across(78) };
        ease = 60;
      } else {
        const back = this.busCam ? 29 : 14.5, high = this.busCam ? 19 : 6.4, r = aim(yaw + this.camYaw, this.camPitch), pivot = [b.x, b.y, b.z + 3];
        let want = [pivot[0] - r[0] * back, pivot[1] - r[1] * back, pivot[2] - r[2] * back + high - 3];
        // Don't let the camera sit inside a building.
        for (let i = 1; i <= 10; i++) {
          const q = mix3(pivot, want, i / 10);
          if (w.insideBlock(q[0], q[1]) && q[2] < w.roofNear(q[0], q[1], 0.5) + 0.5) { want = mix3(pivot, want, max(0.25, (i - 1) / 10)); want[2] += 2.5; break; }
        }
        const f = aim(yaw + this.camYaw, 0), to = [b.x + f[0] * (this.busCam ? 13 : 9), b.y + f[1] * (this.busCam ? 13 : 9), b.z + (this.busCam ? 0 : 2.1)];
        // Look under footbridges, flyovers and taxiways, not through them.
        if (!this.busCam) {
          for (let i = 2; i <= 8; i++) { const top = w.overhead(mix(to[0], want[0], i / 8), mix(to[1], want[1], i / 8), b.z); if (top < 1e5) want[2] = min(want[2], to[2] + (top - to[2]) / (i / 8)); }
          want[2] = max(want[2], b.z + 2.3);
        }
        V = { at: want, look: norm(sub(to, want)), fov: this.across(62 + clamp(b.kmh / 60, 0, 1) * (calm ? 0 : 7)) };
        ease = 6;
      }
    } else if (this.aloft) {
      V = { at: [...this.drone], look: aim(this.droneYaw, this.dronePitch), fov: this.across(65) };
      ease = 14;
    } else if (this.mode === 'walk' || this.mode === 'explore') {
      const y = this.you, pivot = [y.x, y.y, y.z + y.tall * 0.86], f = aim(this.camYaw, this.camPitch), a = this.camYaw * rad, s = [sin(a) * 0.55, -cos(a) * 0.55, 0.18], dist = this.camDist * (tall ? 1.25 : 1);
      const at = pivot.map((v, i) => v + s[i] - f[i] * dist);
      at[2] = max(at[2], w.floor(at[0], at[1]) + 0.5);
      V = { at, look: norm(sub([pivot[0] + s[0] * 0.8, pivot[1] + s[1] * 0.8, pivot[2] + s[2] * 0.8 + 0.04], at)), fov: this.across(60) };
      ease = 9;
    } else if (this.rooms[this.room]) {
      const r = this.rooms[this.room], sway = calm ? 0 : sin(this.time * 0.23) * 2, l = left(r.out), aside = (deg) => { const a = deg * rad; return [r.out[0] * cos(a) - l[0] * sin(a), r.out[1] * cos(a) - l[1] * sin(a)]; }, who = r.people.flatMap((p) => this.body(p, this.mode === 'talk' ? 0.30 : 0));
      if (this.mode === 'talk') {
        // Everyone in the picture, leaning a little towards whoever is speaking.
        const part = tall ? [0.06, 0.94, 0.16, 0.62] : [0.17, 0.83, 0.16, 0.66], s = this.line && this.speaker(this.line.by);
        set(this.fit(who, aside(9 + sway), 5, 36, part, 3.6));
        if (s && s !== this.you && s !== this.kaki) { const n = this.fit(this.body(s, 0.4), aside(9 + sway), 5, 36, part, 3.6); V = { ...V, at: mix3(V.at, n.at, toSpeaker) }; }  // a tall screen follows the speaker
        ease = 2.4;
      } else if (this.mode === 'loop' || this.mode === 'check') {
        set(this.fit(who, aside(8 + sway), 7, 40, tall ? [0.08, 0.92, 0.09, under] : [0.22, 0.72, 0.09, max(0.30, under)], 4.5));  // above the board along the bottom
        ease = 2.6;
      } else {
        set(this.fit(who, aside(7 + sway), 6, 40, tall ? [0.08, 0.92, 0.10, under] : [0.07, 0.45, 0.20, 0.84], tall ? 4 : 5));  // beside the board
        ease = 2.6;
      }
    } else if (this.stage) {
      // A chat on the plaza. Both cameras keep to the same side, so people go on looking the same way when it cuts.
      const F = this.stage.face, l = left(F), sway = calm ? 0 : sin(this.time * 0.21) * 2, aside = (x, deg) => { const a = deg * rad; return [x[0] * cos(a) + l[0] * sin(a), x[1] * cos(a) + l[1] * sin(a)]; };
      const over = this.mode === 'recall' || this.mode === 'stamp', part = this.gathered && !this.facingYou ? [tall ? 0.03 : 0.10, tall ? 0.97 : 0.90, 0.14, 0.70] : over && tall ? [0.15, 0.85, 0.09, 0.27] : tall ? [0.10, 0.90, 0.16, 0.62] : [0.2, 0.8, 0.15, 0.66];
      if (this.facingYou || !this.chat.length) {
        const k = this.kakiPlace();
        k[2] += 0.22;
        set(this.fit([...this.body(this.you, 0.42), k], this.gathered ? this.you.dir : aside([-F[0], -F[1]], 22 + sway), 3, 34, part, 2.5));
        if (this.jump) this.stepAside(V.at, [[this.you.x, this.you.y], k]);
      } else {
        if (this.jump) this.stepAside(null);
        const who = this.chat.flatMap((p) => this.body(p, 0.36));
        if (this.gathered) who.push(...this.body(this.you, 0.36));
        set(this.fit(who, aside(F, 34 + sway), 5, 36, part, 2.8));
        const s = this.line && this.speaker(this.line.by);
        if (s) { const n = this.fit(this.body(s, 0.45), aside(F, 34 + sway), 5, 36, part, 2.8); V = { ...V, at: mix3(V.at, n.at, this.gathered && !tall ? 0.06 : toSpeaker) }; }
      }
      ease = 2.4;
    }
    const O = this.view, aside = this.mode === 'explore' && !tall && !this.railed && !this.biked && !this.flying ? innerWidth * 0.135 : 0;  // the finder covers the left side
    this.engine.shift = this.jump ? aside : lean(this.engine.shift, aside, dt, 4);
    if (this.jump) { this.view = { at: [...V.at], look: [...V.look], fov: V.fov, roll: V.roll ?? 0 }; this.jump = false; this.cut = true; } else {
      const k = 1 - Math.exp(-ease * dt);
      this.view = { at: mix3(O.at, V.at, k), look: norm(mix3(O.look, V.look, k)), fov: mix(O.fov, V.fov, k), roll: mix(O.roll ?? 0, V.roll ?? 0, k) };
    }
    this.engine.see(this.view.at, this.view.look, this.view.fov, this.view.roll);
    const drives = !this.railed && !this.biked && !this.flying && !this.landed && (this.mode === 'ride' || (this.mode === 'explore' && this.travel === 'drive')), strolls = this.mode === 'explore' && this.travel === 'walk', e = this.engine.camera.position, y = this.you, c = this.biked && this.cycle.cam > 0 ? this.cycle.bike : null;
    if (c) U.uWay.value.set(c.x - e.x, c.z + 1.1 - e.y, -c.y - e.z, 1.9); else if (strolls) U.uWay.value.set(y.x - e.x, y.z + y.tall * 0.8 - e.y, -y.y - e.z, 1.7); else U.uWay.value.set(b.x - e.x, b.z + 2.6 - e.y, -b.y - e.z, 5);
    this.city.clearWay((drives && this.busCam !== 2) || strolls || !!c);
  }
}
