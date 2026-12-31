// The planes at Changi: the ones that come and go by the timetable, and the ones parked at their stands.
// flights.js works out where each one is. This file paints them, gives them lights and sounds, and knows who flies where.
import * as THREE from 'three';
import { Herd, MIDDLE, points } from './airfield.js';
import { model } from './assets.js';
import { hex } from './build.js';
import { FAR, NEAR, ORDER } from './city.js';
import { Flight, KINDS, RAD, measure, mod } from './flights.js';
import plan from './flights.json';
import SHAPES from './planes.json';
import { make, U } from './shaders.js';
import { sound } from './sound.js';

const { hypot, min, max, abs, sin, cos, floor, round, PI } = Math;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), rgb = (c) => hex(c.replace('#', '')).map((v) => v / 255);

measure(SHAPES);
export const shapes = SHAPES;

/** The airlines are made up. Each is named after a tree you'd pass on the road to the airport. */
export const AIRLINES = {
  loop: { name: 'Loop Air', call: 'Loop', a: rgb('0F7C66'), b: rgb('FFC53D') },
  tembusu: { name: 'Tembusu Airways', call: 'Tembusu', a: rgb('1D3F72'), b: rgb('E8A33D') },
  frangipani: { name: 'Frangipani Air', call: 'Frangipani', a: rgb('D9577E'), b: rgb('F7D774') },
  raintree: { name: 'Rain Tree Air', call: 'Rain Tree', a: rgb('5B3E8C'), b: rgb('8CBF3F') },
  saga: { name: 'Saga Cargo', call: 'Saga', a: rgb('B8321F'), b: rgb('3A3D45') },
};
// Which flight uses which stand, and where it goes. The flights are made up, but the cities are real, and so is how far away they are.
const LINES = {
  B2: ['loop', 318, 'Hanoi', 21.22, 105.81], E8: ['tembusu', 11, 'London', 51.47, -0.45], C19: ['frangipani', 562, 'Phnom Penh', 11.55, 104.84], 203: ['saga', 8, 'Frankfurt', 50.03, 8.57], A16: ['loop', 22, 'Tokyo', 35.77, 140.39], G1: ['raintree', 706, 'Jakarta', -6.13, 106.66],
  B10: ['loop', 220, 'Sydney', -33.95, 151.18], D49: ['raintree', 40, 'Delhi', 28.57, 77.10], A9: ['loop', 511, 'Kathmandu', 27.70, 85.36], F34: ['tembusu', 88, 'Shanghai', 31.14, 121.80], C13: ['frangipani', 71, 'Seoul', 37.46, 126.44], G18: ['tembusu', 5, 'Dubai', 25.25, 55.36],
  B6: ['loop', 305, 'Melbourne', -37.67, 144.84], E28: ['raintree', 63, 'Chennai', 12.99, 80.17], A1: ['loop', 902, 'Nairobi', -1.32, 36.93], D44: ['frangipani', 309, 'Taipei', 25.08, 121.23], C24: ['tembusu', 414, 'Dhaka', 23.84, 90.40], G10: ['frangipani', 128, 'Manila', 14.51, 121.02],
};
const HOME = [1.3592, 103.9894];
const far = (lat, lon) => { const p = PI / 180, a = sin((lat - HOME[0]) * p / 2) ** 2 + cos(lat * p) * cos(HOME[0] * p) * sin((lon - HOME[1]) * p / 2) ** 2; return 2 * 6371 * Math.asin(Math.sqrt(a)); };
/** How long that takes in the air, to the nearest half an hour: about 840 km/h, and half an hour for going up and coming down. */
export const flightTime = (km) => { const h = round((km / 840 + 0.5) * 2) / 2, n = floor(h); return `about ${n}${h > n ? '½' : ''} ${h === 1 ? 'hour' : 'hours'}`; };

const E = new THREE.Euler(0, 0, 0, 'YXZ'), Q = new THREE.Quaternion(), P = new THREE.Vector3(), ONE = new THREE.Vector3(1, 1, 1), M = new THREE.Matrix4(), V = new THREE.Vector3(), AX = new THREE.Vector3();
/** Where a plane is, as a matrix counted from the middle of the airport. x, y and z are its main wheels; a is its heading. */
export function placed(o, m = M) {
  E.set(-(o.pitch ?? 0) * RAD, Math.atan2(cos(o.a), -sin(o.a)), (o.bank ?? 0) * RAD);
  return m.compose(P.set(o.x - MIDDLE[0], o.z, MIDDLE[1] - o.y), Q.setFromEuler(E), ONE);
}
const dice = (text) => { let h = 2166136261; for (const c of text) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 13; h = Math.imul(h, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };

// The soft dark under a plane that's standing on the ground: without it, planes seem to float once the sun has gone.
let dark;
const underneath = () => (dark ??= new THREE.ShaderMaterial({ uniforms: { uNight: U.uNight, uDusk: U.uDusk }, transparent: true, depthWrite: false, side: THREE.DoubleSide,
  vertexShader: 'attribute vec2 soft; varying vec2 v;\nvoid main() {\n\tv = soft;\n\tvec4 p = vec4(position, 1.0);\n#ifdef USE_INSTANCING\n\tp = instanceMatrix * p;\n#endif\n\tgl_Position = projectionMatrix * modelViewMatrix * p;\n}',
  fragmentShader: 'uniform float uNight, uDusk; varying vec2 v;\nvoid main() { float a = (1.0 - smoothstep(0.05, 1.0, abs(v.x))) * (1.0 - smoothstep(0.55, 1.0, abs(v.y))); gl_FragColor = vec4(0.01, 0.012, 0.018, a * mix(0.30, 0.58, max(uNight, uDusk))); }' }));
const under = {};
function below(kind) {
  if (under[kind]) return under[kind];
  const S = SHAPES[kind], half = S.span / 2, tip = S.lights.left[2], nose = S.nose[2], tail = S.tail[2], r = S.length * 0.105, root = tip + half * 0.42, y = 0.08, pos = [], soft = [], idx = [];
  const quad = (P) => { const n = pos.length / 3; for (const [x, z, a, b] of P) { pos.push(x, y, z); soft.push(a, b); } idx.push(n, n + 1, n + 2, n, n + 2, n + 3); };
  // the body, in two strips so that the middle of it is the darkest, and then each wing
  for (const s of [-1, 1]) { quad([[0, nose, 0, 1], [s * r, nose, 1, 1], [s * r, tail, 1, -1], [0, tail, 0, -1]]); for (const e of [-1, 1]) quad([[0, root, 0, 0], [s * half, tip, 0, 1], [s * half, tip + e * r * 0.7, 1, 1], [0, root + e * r * 1.8, 1, 0]]); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('soft', new THREE.Float32BufferAttribute(soft, 2)); g.setIndex(idx);
  return (under[kind] = g);
}
/** Is it standing on the ground? */
const down = (o) => o.ground ?? !((o.h ?? 0) > 1.2);

/** One plane in full, with everything on it that moves. */
export class Rig {
  constructor(kind, brand, { mats, cast = true } = {}) {
    Object.assign(this, { kind, shape: SHAPES[kind], group: new THREE.Group(), parts: {}, fan: 0, turn: 0, asked: '' });
    this.group.matrixAutoUpdate = false;
    this.mats = mats;
    this.cast = cast;
    this.paint = make.plane({ a: AIRLINES[brand].a, b: AIRLINES[brand].b });
    this.under = new THREE.Mesh(below(kind), underneath()); this.under.renderOrder = 17; this.group.add(this.under);
    this.ready = model(`planes/Plane${kind}`).then((m) => {
      const add = (p, to) => {
        if (p.body) { const b = new THREE.Mesh(p.body, this.paint); b.renderOrder = ORDER.close; if (cast) { b.layers.enable(NEAR); b.layers.enable(FAR); } to.add(b); }
        if (p.glass) { const g = new THREE.Mesh(p.glass, mats.glass); g.renderOrder = 5; to.add(g); }
      };
      add(m, this.group);
      for (const [n, p] of Object.entries(m.parts)) { const g = this.parts[n] = new THREE.Group(); g.position.set(...p.at); add(p, g); this.group.add(g); }
      this.full = true;
    }).catch((e) => console.warn('plane', kind, e));
  }
  dye(brand) { const L = AIRLINES[brand]; this.paint.uniforms.uPaintA.value.set(...L.a); this.paint.uniforms.uPaintB.value.set(...L.b); }

  /** Everything that moves. o has gear, flap, spoil and rev from 0 to 1, thrust, and (if it's being flown) roll, lift and swing from -1 to 1. */
  pose(o, dt = 0) {
    const S = this.shape, set = (n, axis, deg) => { const g = this.parts[n]; if (g) g.quaternion.setFromAxisAngle(AX.set(...axis), deg * RAD); };
    this.under.visible = down(o);
    for (const [n, q] of Object.entries(S.gear)) {
      const g = this.parts[n];
      if (!g) continue;
      set(n, q.axis, q.up * (1 - (o.gear ?? 1)));
      if (n === 'gear_n' && (o.gear ?? 1) > 0.99) g.quaternion.setFromAxisAngle(AX.set(0, 1, 0), clamp(o.bend ?? 0, -0.03, 0.03) * 24);
      g.visible = (o.gear ?? 1) > 0.02;
    }
    for (const [n, q] of Object.entries(S.flaps ?? {})) set(n, q.axis, q.down * (o.flap ?? 0));
    for (const [n, q] of Object.entries(S.spoilers ?? {})) set(n, q.axis, q.up * max(o.spoil ?? 0, 0.3 * clamp((n.endsWith('_l') ? -1 : 1) * (o.roll ?? 0) - 0.3, 0, 1)));
    for (const [n, q] of Object.entries(S.ailerons ?? {})) set(n, q.axis, q.most * clamp((n.endsWith('_l') ? 1 : -1) * (o.roll ?? 0), -1, 1));
    for (const [n, q] of Object.entries(S.elevators ?? {})) set(n, q.axis, -q.most * (o.lift ?? 0));
    if (S.rudder) set('rudder', S.rudder.axis, S.rudder.most * (o.swing ?? 0));
    this.fan = (this.fan + dt * (4 + 32 * (o.thrust ?? 0.2)) * (o.thrust > 0 ? 1 : 0)) % (2 * PI);
    for (let i = 1; i <= S.fans.length; i++) if (this.parts[`fan_${i}`]) this.parts[`fan_${i}`].rotation.z = this.fan + i;
  }

  put(root, m) { if (this.group.parent !== root) root.add(this.group); this.group.matrix.copy(m); this.group.matrixWorldNeedsUpdate = true; this.group.visible = true; }
  hide() { this.group.visible = false; }
  remove() { this.group.removeFromParent(); this.paint.dispose(); }
}

/** The lights on one plane, put into a list: where, what colour and how big. shine: towards the eye. */
export function lights(o, kind, m, eye, clock, put, seen = 1) {
  const L = SHAPES[kind].lights, at = (p) => V.set(...p).applyMatrix4(m), f = [cos(o.a), sin(o.a)], left = mod(clock + o.a * 3, 1.3);
  put(at(L.left), 1, 0.10, 0.06, 1.5 * seen); put(at(L.right), 0.10, 1, 0.35, 1.5 * seen); put(at(L.tail), 1, 1, 1, 1.2 * seen);
  if (left < 0.06 || (left > 0.16 && left < 0.22)) { put(at(L.left), 1, 1, 1, 5); put(at(L.right), 1, 1, 1, 5); }
  const red = max(0, sin(clock * 5.2 + o.a * 5)) ** 6;
  if (red > 0.03) for (const b of L.beacon) put(at(b), red, 0.05 * red, 0.03 * red, 2.4);
  if (!/final|land|line|roll|fly|mine/.test(o.phase) || o.dim) return;
  // Landing lights are aimed forwards, so a plane coming towards you is by far the brightest thing in the sky.
  for (const b of L.landing) { at(b); const dx = eye[0] - (V.x + MIDDLE[0]), dy = eye[1] - (MIDDLE[1] - V.z), d = hypot(dx, dy) || 1, on = max(0, (dx * f[0] + dy * f[1]) / d) ** 10; if (on > 0.01) put(V, on, on * 0.96, on * 0.86, 3 + 9 * on); }
}

/** Points of light that move, sent afresh every frame. */
export class Lights {
  constructor(air, root, room) {
    this.pos = new Float32Array(room * 3); this.col = new Float32Array(room * 4); this.room = room; this.n = 0;
    this.mesh = air.cloud(this.pos, this.col, 0.42);
    this.mesh.geometry.attributes.position.setUsage(THREE.DynamicDrawUsage); this.mesh.geometry.attributes.lamp.setUsage(THREE.DynamicDrawUsage);
    root.add(this.mesh);
    this.put = (v, r, g, b, size) => { if (this.n === this.room) return; const i = this.n++; this.pos.set([v.x, v.y, v.z], i * 3); this.col.set([r, g, b, size], i * 4); };
  }
  begin() { this.n = 0; }
  end(tall) {
    const g = this.mesh.geometry;
    g.setDrawRange(0, this.n);
    g.attributes.position.needsUpdate = g.attributes.lamp.needsUpdate = true;
    this.mesh.material.uniforms.uTall.value = tall;
    this.mesh.visible = this.n > 0;
  }
}

const SMOKES = [4, 6, 9, 12], rnd = (n) => { const s = sin(n * 127.1 + 311.7) * 43758.5453; return s - floor(s); }, smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
/** Smoke off the tyres, as they go from still to very fast. Every puff is worked out from how long ago the wheels touched. */
export class Smoke {
  constructor(root, room = 128) {
    const g = new THREE.InstancedBufferGeometry(), each = () => new THREE.InstancedBufferAttribute(new Float32Array(room * 4), 4).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute('puff', this.puff = each()); g.setAttribute('look', this.look = each());
    g.instanceCount = 0;
    Object.assign(this, { room, n: 0, mesh: new THREE.Mesh(g, make.smoke()) });
    this.mesh.frustumCulled = false; this.mesh.renderOrder = 58;
    root.add(this.mesh);  // always drawn, even with nothing in it, so that the first landing doesn't have to wait for it
  }
  begin() { this.n = 0; }
  /** at: x, y and z where the wheels met the runway, which way the plane was going (a) and how fast (v). t: how long ago. */
  tyres(kind, at, t, level) {
    if (!(t > 0) || t > 3.6) return;
    const S = SHAPES[kind], f = [cos(at.a), sin(at.a)], many = SMOKES[level], burn = 0.5;  // the wheels take half a second to catch up
    [S.wheel_l, S.wheel_r, S.wheel_c].filter(Boolean).forEach(([left, , fore], w) => {
      for (let i = 0; i < many && this.n < this.room; i++) {
        const age = t - i / many * burn;
        if (age <= 0) return;
        const q = w * 31 + i * 7, slow = 1 - Math.exp(-1.6 * age), size = (0.6 + 3.3 * slow) * (0.75 + 0.5 * rnd(q)), on = fore + at.v * i / many * burn + 9 * slow, side = left + (rnd(q + 1) - 0.5) * 3 * slow, k = this.n++;
        this.puff.setXYZW(k, at.x + f[0] * on - f[1] * side - MIDDLE[0], at.z + size * 0.5 + 0.7 * slow * rnd(q + 2), MIDDLE[1] - at.y - f[1] * on - f[0] * side, size);
        this.look.setXYZW(k, smooth(age / 0.07) * (1 - smooth((age - 0.3) / 2.6)) * (0.58 - 0.24 * i / many), rnd(q + 3) * 6.3 + (rnd(q + 4) - 0.5) * age, rnd(q + 5), at.z);
      }
    });
  }
  end() { this.mesh.geometry.instanceCount = this.n; if (this.n) this.puff.needsUpdate = this.look.needsUpdate = true; }
}

const NEARBY = [[90, 200], [170, 420], [260, 750], [340, 1200]], RIGS = [1, 2, 3, 4];

export class Planes {
  constructor(game, air) {
    Object.assign(this, { game, air, root: new THREE.Group(), clock: (Date.now() / 1000) % plan.cycle, cycle: plan.cycle, flights: [], parked: [], herds: null, rigs: [], states: [], skip: null, only: null, passed: new Map(), rate: 1 });
    this.root.position.set(MIDDLE[0], 0, -MIDDLE[1]);
    game.city.root.add(this.root);
    const D = air.data, high = (x, y) => air.high(x, y);
    this.flights = D.flights.map((f) => {
      const t = plan.flights.find((q) => q.stand === f.stand), s = air.byStand.get(f.stand), [brand, n, city, lat, lon] = LINES[f.stand], km = far(lat, lon);
      const F = new Flight({ stand: f.stand, kind: s.k, into: points(f.into), push: points(f.push), away: points(f.away), landing: air.end(f.land.split('/')[0]), leaving: air.end(f.leave.split('/')[0]), high });
      Object.assign(F, { land: t.land, push: t.push, roll: t.roll, brand, name: `${AIRLINES[brand].call} ${n}`, airline: AIRLINES[brand].name, city, km: round(km / 10) * 10, terminal: s.t ?? 0, gate: s.g ?? '', place: s });
      return F;
    });
    this.park();
    this.lamps = new Lights(air, this.root, 220);
    this.smoke = new Smoke(this.root);
    this.load();
  }

  /** Planes that stay where they are, on the stands that nothing else needs. */
  park() {
    const own = new Set(this.flights.map((f) => f.stand)), no = new Set(plan.clear), names = ['loop', 'loop', 'tembusu', 'frangipani', 'raintree', 'tembusu', 'loop'];
    for (const s of this.air.stands) {
      if (own.has(s.n) || no.has(s.n) || dice(s.n + 'here') > (s.g ? 0.72 : 0.42)) continue;
      const kind = s.k === 'Deck' ? (dice(s.n + 'size') < 0.4 ? 'Deck' : 'Wide') : s.k, K = KINDS[kind], c = cos(s.a), n = sin(s.a), o = { x: s.x - c * K.base, y: s.y - n * K.base, a: s.a, pitch: 0, bank: 0 };
      this.parked.push({ s, kind, o, brand: !s.g && kind !== 'Twin' && dice(s.n + 'line') < 0.4 ? 'saga' : names[floor(dice(s.n + 'line') * names.length)], m: new THREE.Matrix4(), d: 0 });
    }
  }

  async load() {
    const paint = this.paint = make.plane({ many: true }), one = (g, order = ORDER.close) => new Herd(this.root, g, paint, { shadow: NEAR | FAR, order });
    const kinds = ['Twin', 'Wide', 'Deck'], got = await Promise.all(kinds.flatMap((k) => [model(`planes/Plane${k}_2`, true), model(`planes/Plane${k}_1`)])).catch((e) => { console.warn('planes', e); return null; });
    if (!got) return;
    for (const p of this.parked) { p.o.z = this.air.high(p.o.x, p.o.y); placed(p.o, p.m); }
    this.herds = Object.fromEntries(kinds.map((k, i) => [k, { far: one(got[i * 2].body), mid: one(got[i * 2 + 1].body), gear: got[i * 2 + 1].parts.gear ? one(got[i * 2 + 1].parts.gear.body) : null, at: got[i * 2 + 1].parts.gear?.at ?? [0, 0, 0], under: new Herd(this.root, below(k), underneath(), { order: 17 }) }]));
  }

  state(f, clock = this.clock) { return f.at(clock, this.cycle, f.now ??= {}); }

  /** Sets the clock so that a big plane is halfway over the second bridge on Airport Boulevard in so many seconds. */
  meet(wait) {
    const best = [...plan.over ?? []].filter(([, bridge]) => bridge === 1).sort(([a], [b]) => { const v = (i) => (this.flights[i].brand === 'loop') + (this.flights[i].kind !== 'Twin'); return v(b) - v(a); })[0];
    if (!best) return null;
    this.clock = mod(best[2] - wait, this.cycle);
    return { f: this.flights[best[0]], at: best[2] };
  }
  /** Keeps a meeting: how the clock should run, so that it says so many seconds to go. */
  keep(m, wait) { const late = mod(m.at - wait - this.clock + this.cycle / 2, this.cycle) - this.cycle / 2; this.rate = clamp(1 + late * 0.25, 0.3, 1.5); }

  /** Puts every plane where it is now. */
  update(dt, eye) {
    this.clock = mod(this.clock + dt * this.rate, this.cycle);
    this.time = (this.time ?? 0) + dt;
    const { game, herds, lamps, root } = this, level = game.engine.q.level, away = hypot(eye[0] - MIDDLE[0], eye[1] - MIDDLE[1]);
    root.visible = away < 17000 && !!herds;
    if (!root.visible) { for (const r of this.rigs) r.rig.hide(); return; }
    const [close, mid] = NEARBY[level], reach = [2600, 4200, 6500, 9000][level], all = Object.values(herds).flatMap((h) => [h.far, h.mid, h.gear, h.under]).filter(Boolean), want = [];
    for (const h of all) h.begin();
    lamps.begin(); this.smoke.begin();
    const draw = (kind, brand, m, d, o) => {
      const h = herds[kind], L = AIRLINES[brand], tint = [...L.a, ...L.b];
      if (d > mid) { h.far.add(m, tint); return; }
      h.mid.add(m, tint);
      if (down(o)) h.under.add(m);
      if (h.gear && (o.gear ?? 1) > 0.4) h.gear.add(h.moved ? M.copy(m).multiply(h.moved) : m, tint);
    };
    this.states = [];
    for (const f of this.flights) {
      if (this.skip?.has(f) || (this.only && !this.only(f))) continue;
      const o = this.state(f);
      if (!o) continue;
      o.f = f;
      const d = hypot(o.x - eye[0], o.y - eye[1], o.z - eye[2]);
      o.d = d;
      this.states.push(o);
      if (d > (o.phase === 'gate' ? reach : 16000)) continue;
      placed(o, o.m ??= new THREE.Matrix4());
      if (d < close || f === this.watched) want.push({ d: f === this.watched ? -1 : d, kind: f.kind, brand: f.brand, o, m: o.m, key: f });
      else draw(f.kind, f.brand, o.m, d, o);
      if (o.phase !== 'gate') lights(o, f.kind, o.m, eye, this.time, lamps.put);
      if (o.phase === 'land' && o.t < 3.6 && d < 3000) this.smoke.tyres(f.kind, { x: f.touch[0], y: f.touch[1], z: this.air.high(...f.touch), a: f.head.land, v: f.K.app }, o.t, level);
    }
    for (const p of this.parked) {
      const d = hypot(p.o.x - eye[0], p.o.y - eye[1], p.o.z - eye[2]);
      if (d > reach || (this.only && !this.only(p))) continue;
      if (d < close) want.push({ d, kind: p.kind, brand: p.brand, o: p.o, m: p.m, key: p }); else draw(p.kind, p.brand, p.m, d, p.o);
    }
    // The nearest few are drawn in full. The rest of the near ones make do with the simpler model.
    want.sort((a, b) => a.d - b.d);
    want.splice(RIGS[level]).forEach((w) => draw(w.kind, w.brand, w.m, w.d, w.o));
    this.full(want, dt, draw);
    for (const h of all) h.end();
    this.smoke.end();
    lamps.end(game.engine.renderer.getContext().drawingBufferHeight);
    this.apron?.update(eye);
    this.listen(eye);
  }

  full(want, dt, draw) {
    for (const r of this.rigs) if (!want.some((w) => w.key === r.key)) { r.rig.hide(); r.key = null; }
    for (const w of want) {
      let r = this.rigs.find((q) => q.key === w.key) ?? this.rigs.find((q) => !q.key && q.rig.kind === w.kind);
      if (!r) {
        const spare = this.rigs.length >= RIGS[3] && this.rigs.find((q) => !q.key);
        if (spare) { spare.rig.remove(); this.rigs.splice(this.rigs.indexOf(spare), 1); }
        r = { rig: new Rig(w.kind, w.brand, { mats: this.game.city.mats }), key: null };
        this.rigs.push(r);
      }
      if (r.key !== w.key) { r.key = w.key; r.rig.dye(w.brand); }
      if (!r.rig.full) { draw(w.kind, w.brand, w.m, 0, w.o); continue; }
      r.rig.put(this.root, w.m);
      r.rig.pose(w.o.phase ? w.o : { gear: 1, flap: 0, thrust: 0 }, dt);
    }
  }

  /** One going over, close enough to hear. */
  listen(eye) {
    if (this.game.waiting || this.game.held) return;
    for (const o of this.states) {
      const fast = o.phase === 'final' || o.phase === 'fly' || o.phase === 'roll' || (o.phase === 'land' && o.v > 40);
      if (!fast) continue;
      const near = o.d, was = o.f.heard ?? 1e9;
      o.f.heard = near;
      if (near > was + 0.5 || near > 1500) continue;                                        // only while it's coming closer
      const soon = (near - 260) / max(o.v, 40);
      if (soon > 2.2 || this.time - (this.passed.get(o.f) ?? -99) < 50) continue;
      this.passed.set(o.f, this.time);
      sound.play('jet_pass', clamp(1.1 - near / 1300, 0.12, 1) * (o.phase === 'final' ? 0.75 : 1), o.phase === 'final' ? 0.94 : 1.04);
    }
  }

  // ---------------------------------------------------------------- the board
  /** What each flight is up to, in words, and how soon it matters. */
  says(f) {
    const o = f.now, mins = (s) => (s < 50 ? 'in less than a minute' : `in ${max(1, round(s / 60))} min`);
    if (!o || !this.states.includes(o)) { const s = mod(f.land - this.clock, this.cycle); return { say: `Lands ${mins(s)}`, in: true, soon: s }; }
    switch (o.phase) {
      case 'final': return { say: o.left < 25 ? 'Landing now' : `Lands ${mins(o.left)}`, in: true, soon: o.left };
      case 'land': return { say: 'Just landed', in: true, soon: 0 };
      case 'taxi': return { say: `On its way to ${f.gate ? `gate ${f.gate}` : 'its stand'}`, in: true, soon: 1 };
      case 'gate': return { say: `Leaves ${mins(mod(f.roll - this.clock, this.cycle))}`, in: false, soon: mod(f.roll - this.clock, this.cycle) };
      case 'push': case 'start': return { say: 'Being pushed back', in: false, soon: 140 };
      case 'out': return { say: 'Driving to the runway', in: false, soon: 90 };
      case 'hold': case 'line': return { say: 'Next to take off', in: false, soon: 20 };
      case 'roll': return { say: 'Taking off now', in: false, soon: 0 };
      default: return { say: 'Just left', in: false, soon: 2 };
    }
  }
  board() { return this.flights.filter((f) => !this.skip?.has(f)).map((f) => ({ f, ...this.says(f) })).sort((a, b) => a.soon - b.soon); }
}
export { plan };
