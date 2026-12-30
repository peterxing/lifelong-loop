// The train the player rides: every car in full, with doors that open, people in the seats and the line's map over the doors.
import * as THREE from 'three';
import { FLOOR } from './rail.js';
import { NEAR, ORDER } from './city.js';
import { profile } from './profile.js';
import { Boards, stripMap } from './signs.js';
import { make, U } from './shaders.js';
import { DOORS, choose, loadRiders } from './station.js';
import { people } from './story.js';
import { BOGIE, carModel, pose, striped } from './trains.js';

const { min, max, sin, abs, PI } = Math, smooth = (t) => t * t * (3 - 2 * t);
/** The places to sit in a car: metres to the left of its middle, metres forward of it, and which side of the car it's on. As in tools/blender/kit_fleet.py. */
const SEATS = {
  mrt: [[-6.805, -3.795], [-1.505, 1.505], [3.795, 6.805]].flatMap(([a, b]) => { const L = b - a + 0.3, n = max(2, Math.round(L / 0.5)); return Array.from({ length: n }, (_, i) => [1, -1].map((s) => ({ x: s * 1.18, z: -((a + b) / 2 - L / 2 + L * (i + 0.5) / n), s }))).flat(); }),
  lrt: Array.from({ length: 7 }, (_, i) => [1, -1].map((s) => ({ x: s * 0.97, z: -2 + 4 * (i + 0.5) / 7, s }))).flat(),
};
export const BENCH = 0.44;                             // how high the seats are above the floor
const SLIDE = 0.70;

export class MyTrain {
  constructor(game, rail) {
    Object.assign(this, { game, rail, root: new THREE.Group(), cars: [], line: null, service: null, d: 0, left: 0, right: 0, riders: [], story: [], mine: 1, sway: 0 });
    this.root.visible = false;
    game.engine.scene.add(this.root);
    this.paint = make.model({ both: true });
    this.glass = make.glass();
    this.lit = make.model(); this.lit.uniforms.uLit.value = 4;
    this.map = stripMap(rail, (c) => c);
  }

  /** Makes the cars of a line. The same ones do for every train on it. */
  use(service) {
    this.service = service;
    if (this.line === service.line) { this.sign(service.sign); return this.ready; }
    this.clear();
    const L = this.line = service.line, n = L.cars;
    this.ready = Promise.all([carModel(L.kind, true), carModel(L.kind, false)]).then(([front, mid]) => {
      if (this.line !== L) return;
      const own = new Map(), tint = (g) => { if (!own.has(g)) own.set(g, striped(g, L.color)); return own.get(g); };
      for (let c = 0; c < n; c++) {
        const end = c === 0 || c === n - 1, m = end ? front : mid, car = { group: new THREE.Group(), doors: [], turned: c === n - 1 && c > 0, first: c === 0 };
        car.group.matrixAutoUpdate = false;
        const add = (p, at = [0, 0, 0], mat = this.paint) => {
          const g = new THREE.Group();
          g.position.set(...at);
          if (p.body) { const b = new THREE.Mesh(tint(p.body), mat); b.renderOrder = ORDER.close; b.layers.enable(NEAR); g.add(b); }
          if (p.glass) { const b = new THREE.Mesh(p.glass, this.glass); b.renderOrder = 6; g.add(b); }
          if (p.screen) { const b = new THREE.Mesh(p.screen, this.board()); g.add(b); }
          car.group.add(g);
          return g;
        };
        add(m);
        for (const [name, p] of Object.entries(m.parts)) {
          const g = add(p, p.at, name.startsWith('lamp') ? this.lit : this.paint), door = name.match(/^doors_(left|right)_(a|b)$/);
          if (door) car.doors.push({ g, side: door[1], z: g.position.z, k: door[2] === 'a' ? 1 : -1 });
          if (name === 'lamp_head') g.visible = car.first; else if (name === 'lamp_tail') g.visible = !car.first;
        }
        // the map of the line, over each door
        const maps = new Boards(this.map.mat), w = L.kind === 'mrt' ? 1.49 : 1.29, h = L.kind === 'mrt' ? 3.055 : 2.89;
        for (const z of DOORS[L.kind]) for (const s of [1, -1]) {
          // corners as map metres round the car: x is left, y is back and z is up
          const P = (a, u, inn) => [s * (w - inn), -(z + a), u];
          maps.hang(P(-s * 0.86, h + 0.165, 0.06), P(s * 0.86, h + 0.165, 0.06), P(s * 0.86, h, 0), P(-s * 0.86, h, 0));
        }
        car.group.add(maps.done());
        this.root.add(car.group);
        this.cars.push(car);
      }
      this.sign(service.sign);
      this.follow();
      this.fill();
    });
    return this.ready;
  }

  clear() {
    for (const c of this.cars) c.group.removeFromParent();
    this.cars = []; this.riders = [];
    this.line = null;
  }

  board() {
    if (!this.front) {
      const c = document.createElement('canvas');
      c.width = 1024; c.height = 168;
      const t = new THREE.CanvasTexture(c);
      t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
      this.front = { c, t, mat: make.screen(t, 1.6) };
    }
    return this.front.mat;
  }
  sign(text) {
    this.board();
    const { c, t } = this.front, g = c.getContext('2d');
    g.fillStyle = '#060606'; g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = '#ffbe46'; g.textAlign = 'center'; g.textBaseline = 'middle';
    let px = 104;
    do g.font = `600 ${px}px Lexend, sans-serif`; while (g.measureText(text).width > 950 && (px -= 4) > 20);
    g.fillText(text, 512, 90);
    t.needsUpdate = true;
  }

  // ---------------------------------------------------------------- people
  /** Seats and standing room for the passengers. The middle bench of the player's own car is kept for the story. */
  async fill(skip = this.skip ?? []) {
    this.skip = skip;
    const all = await loadRiders(), L = this.line;
    if (!L || !this.cars.length) return;
    for (const m of this.riders) m.removeFromParent();
    this.riders = [];
    const level = this.game.engine.q.level, mat = this.game.city.mats.model, kind = L.kind, sit = choose(all, 'sit', skip, 10, L.id.charCodeAt(0)), stand = choose(all, 'stand', skip, 10, L.id.charCodeAt(1)), near = [5, 9, 14, 18][level], next = [0, 3, 6, 9][level];
    if (!sit.length) return;
    const put = (car, name, x, z, y, turn) => { const m = new THREE.Mesh(all.get(name), mat); m.position.set(x, y, z); m.rotation.y = turn; m.layers.enable(NEAR); car.group.add(m); this.riders.push(m); };
    this.cars.forEach((car, c) => {
      const gap = abs(c - this.mine), many = gap === 0 ? near : gap === 1 ? next : 0;
      let k = c * 3;
      // the player's place stays free, and in the story so does the bench across the aisle
      const own = (s) => gap === 0 && (this.story.length || skip.length ? abs(s.z) < 2 : s.s < 0 && abs(s.z) < 1.2), seats = SEATS[kind].filter((s) => !own(s)), stride = 5;
      for (let i = 0; i < min(many, seats.length); i++) { const q = seats[(i * stride + c * 2) % seats.length], name = sit[k++ % sit.length]; put(car, name, q.x, q.z, FLOOR + BENCH - (people[name.slice(4)]?.seat ?? 0.365), -q.s * PI / 2); }
      const poles = kind === 'mrt' ? [7.95, 2.65, -2.65, -7.95] : [3, -3];
      for (let i = 0; i < [1, 2, 4, 5][level] && gap < 2 && stand.length; i++) {
        const z = poles[(i + c) % poles.length] + (i % 2 ? 0.42 : -0.38);
        if (gap === 0 && abs(z) < 3.6 && (this.game.metro?.tale || (i < 2 && kind === 'mrt'))) continue;  // room for you to stand, and in the story for whoever gets on
        put(car, stand[(k + i) % stand.length], (i % 2 ? 0.42 : -0.38), z, FLOOR, i * 2.1 + c);
      }
    });
  }

  /** Puts someone from the story on the middle bench. side: 1 for the left. n: which seat, from the back. */
  seat(person, side, n, clip = 'sit_idle', fade = 0) {
    const car = this.cars[this.mine], mids = SEATS[this.line.kind].filter((s) => s.s === side && abs(s.z) < 2).sort((a, b) => a.z - b.z), q = mids[min(mids.length - 1, n)];
    car.group.add(person.group);
    person.group.position.set(q.x, FLOOR + BENCH - person.seat, q.z);
    person.group.rotation.set(0, -q.s * PI / 2, 0);
    person.seated = clip;
    person.play(clip, true, fade);
    person.local = { x: q.x, z: q.z, turn: -q.s * PI / 2 };
    this.story.push(person);
    return q;
  }
  /** Someone from the story standing in the aisle. */
  stand(person, x, z, turn, clip = 'idle') {
    this.cars[this.mine].group.add(person.group);
    person.group.position.set(x, FLOOR, z);
    person.group.rotation.set(0, turn, 0);
    person.seated = '';
    person.play(clip, true, 0);
    person.local = { x, z, turn };
    this.story.push(person);
  }

  // ---------------------------------------------------------------- moving
  /** Puts every car on the track, with the middle of the train at d. */
  follow(dt = 0, speed = 0) {
    const { rail: R, service: v, cars } = this, L = this.line;
    if (!v || !L) return;
    this.sway += dt * min(1, speed / 9);
    const pin = BOGIE[L.kind], a = {}, b = {}, zero = { x: 0, y: 0, z: 0 }, calm = profile.data.calm ? 0 : min(1, speed / 14);
    cars.forEach((car, c) => {
      const s = this.d + v.half - (c + 0.5) * L.car;
      R.at(v, s + pin, a); R.at(v, s - pin, b);
      const m = car.group.matrix.elements, t = this.sway * 2.1 + c * 1.7;
      pose(m, 0, (a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2, a.x - b.x, a.y - b.y, a.z - b.z, car.turned, zero);
      if (calm) {
        // a gentle roll, and the smallest bounce
        const r = (sin(t) * 0.0032 + sin(t * 2.7) * 0.0014) * calm, up = sin(t * 3.3) * 0.004 * calm, x = [m[0], m[1], m[2]], y = [m[4], m[5], m[6]];
        for (let i = 0; i < 3; i++) { m[i] = x[i] + y[i] * r; m[4 + i] = y[i] - x[i] * r; }
        m[13] += up;
      }
      car.group.matrixWorldNeedsUpdate = true;
      car.s = s;
    });
    this.root.updateMatrixWorld(true);
    // people in the story need to know where they are, to look at each other
    const q = new THREE.Quaternion(), f = new THREE.Vector3();
    for (const p of this.story) {
      p.group.getWorldPosition(f);
      p.x = f.x; p.y = -f.z; p.z = f.y;
      p.group.getWorldQuaternion(q);
      f.set(0, 0, 1).applyQuaternion(q);
      p.turn = Math.atan2(f.x, f.z);
    }
  }

  /** How far the doors on each side are open, 0 to 1. The left is the left of someone facing forward. */
  open(left, right) {
    this.left = left; this.right = right;
    for (const c of this.cars) for (const d of c.doors) {
      const e = smooth((d.side === 'left') !== c.turned ? left : right);
      d.g.position.z = d.z + d.k * SLIDE * e;
    }
  }

  /** A place in one of the cars (metres left, up from the rails and forward) as a place on the map. */
  spot(car, x, h, z) { const v = new THREE.Vector3(x, h, z).applyMatrix4(this.cars[car].group.matrixWorld); return [v.x, -v.z, v.y]; }
  way(car, x, h, z) { const v = new THREE.Vector3(x, h, z).transformDirection(this.cars[car].group.matrixWorld); return [v.x, -v.z, v.y]; }

  /** Light inside: bright underground and at night, not needed by day. */
  lights(car, dark) {
    const power = max(U.uNight.value, dark) * 0.9;
    if (power < 0.05 || !this.cars[car]) return [];
    return [5.4, 0, -5.4].map((z) => [...this.spot(car, 0, 3.05, z), 7, [1.25 * power, 1.2 * power, 1.08 * power]]);
  }
}
