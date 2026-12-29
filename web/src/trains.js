// The trains: what they're made of, and every one that's out on the lines right now.
import * as THREE from 'three';
import { model } from './assets.js';
import { Build, GLOSS, LIGHT, METAL, hex, shade } from './build.js';
import { NEAR, ORDER } from './city.js';
import { make } from './shaders.js';
import { sound } from './sound.js';

const { hypot, min, max, abs } = Math;
const GREEN = hex('0F7C66');                           // the stripe the models come with: each line has its own colour instead
const BOGIE = { mrt: 7.9, lrt: 3.6 };                  // from the middle of a car to where it's held on the track
const REACH = [500, 950, 1500, 2300], CLOSE = [55, 120, 190, 260];

/** A copy of a model's geometry with the stripe in another colour. Everything else is shared. */
export function striped(g, colour) {
  if (!g) return g;
  const was = g.attributes.color, a = new Uint8Array(was.array), to = hex(colour), out = new THREE.BufferGeometry();
  for (let i = 0; i < a.length; i += 4) if (abs(a[i] - GREEN[0]) + abs(a[i + 1] - GREEN[1]) + abs(a[i + 2] - GREEN[2]) < 26) { a[i] = to[0]; a[i + 1] = to[1]; a[i + 2] = to[2]; }
  for (const [k, v] of Object.entries(g.attributes)) out.setAttribute(k, v);
  out.setAttribute('color', new THREE.BufferAttribute(a, 4, true));
  out.setIndex(g.index);
  out.boundingBox = g.boundingBox; out.boundingSphere = g.boundingSphere;
  return out;
}

/** A train car as it looks from far away: its shape, windows, doors and stripe in under a hundred flat pieces. */
function plain(kind, colour) {
  const b = new Build(), long = kind === 'mrt' ? 22.8 : 11.6, w = kind === 'mrt' ? 1.6 : 1.4, top = kind === 'mrt' ? 3.3 : 3.1, white = [226, 229, 228], dark = [30, 36, 40], line = hex(colour);
  // models face south on the map: forward is -y, and their left is east
  const P = (s, o, h) => [o, -s, h], half = long / 2, along = [-half, half];
  b.sweep(P, along, [[w - 0.1, 0.55, [58, 60, 62], 0.7], [w, 0.95, line, 0.9, GLOSS], [w, 1.55, white, 0.95, GLOSS], [w, 1.9, dark, 1, GLOSS], [w, 2.9, white, 1, GLOSS], [w, top, white, 1, GLOSS], [w - 0.45, top + 0.38, [188, 192, 192], 1, METAL], [0.45 - w, top + 0.38, white, 1, GLOSS], [-w, top, white, 1, GLOSS], [-w, 2.9, dark, 1, GLOSS], [-w, 1.9, white, 0.95, GLOSS], [-w, 1.55, line, 0.9, GLOSS], [-w, 0.95, [58, 60, 62], 0.7], [0.1 - w, 0.55, [40, 42, 44], 0.4], [w - 0.1, 0.55]]);
  const end = (s, way) => {
    const face = (o0, o1, h0, h1, col, out, surf = GLOSS) => (way > 0 ? b.quad(P(s + out, o0, h0), P(s + out, o1, h0), P(s + out, o1, h1), P(s + out, o0, h1), col, 1, surf) : b.quad(P(s - out, o1, h0), P(s - out, o0, h0), P(s - out, o0, h1), P(s - out, o1, h1), col, 1, surf));
    face(-w, w, 0.6, top + 0.3, white, 0);
    face(0.2 - w, w - 0.2, 1.75, 3.1, dark, 0.03);
    face(-w, w, 0.95, 1.5, line, 0.02);
    for (const o of [-1, 1]) face(o * 1.05 - 0.2, o * 1.05 + 0.2, 1.42, 1.56, way > 0 ? [255, 244, 214] : [200, 40, 30], 0.05, LIGHT);
  };
  end(half, 1); end(-half, -1);
  const doors = kind === 'mrt' ? [-7.95, -2.65, 2.65, 7.95] : [-3, 3];
  for (const s of doors) for (const o of [1, -1]) {
    const q = [P(s - 0.7, o * (w + 0.015), 1.1), P(s + 0.7, o * (w + 0.015), 1.1), P(s + 0.7, o * (w + 0.015), 3), P(s - 0.7, o * (w + 0.015), 3)], g = [P(s - 0.5, o * (w + 0.03), 1.95), P(s + 0.5, o * (w + 0.03), 1.95), P(s + 0.5, o * (w + 0.03), 2.85), P(s - 0.5, o * (w + 0.03), 2.85)];
    for (const [r, col] of [[q, shade(white, 0.8)], [g, dark]]) o > 0 ? b.quad(r[1], r[0], r[3], r[2], col, 1, GLOSS) : b.quad(...r, col, 1, GLOSS);
  }
  return b.done();
}

/** Writes the place of a car into a matrix: where its middle is, and which way it points (map metres, up included). */
export function pose(m, i, x, y, z, fx, fy, fz, turned, o) {
  const l = hypot(fx, fy, fz) || 1, k = turned ? -1 : 1, zx = fx / l, zy = fz / l, zz = -fy / l, f = hypot(zx, zz) || 1, xx = zz / f, xz = -zx / f;
  m[i] = xx * k; m[i + 1] = 0; m[i + 2] = xz * k; m[i + 3] = 0;
  m[i + 4] = zy * xz; m[i + 5] = zz * xx - zx * xz; m[i + 6] = -zy * xx; m[i + 7] = 0;
  m[i + 8] = zx * k; m[i + 9] = zy * k; m[i + 10] = zz * k; m[i + 11] = 0;
  m[i + 12] = x - o.x; m[i + 13] = z - o.y; m[i + 14] = -y - o.z; m[i + 15] = 1;
}

/** Many copies of one car in a single draw. */
class Herd {
  constructor(root, geo, mat, order, shadow) { Object.assign(this, { root, geo, mat, order, shadow, n: 0, room: 0, mesh: null, origin: new THREE.Vector3() }); }

  put(...a) {
    if (this.n === this.room) {
      const old = this.mesh, m = this.mesh = new THREE.InstancedMesh(this.geo, this.mat, this.room = max(12, this.room * 2));
      m.frustumCulled = false;
      m.renderOrder = this.order;
      m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      if (this.shadow) m.layers.enable(NEAR);
      if (old) { m.instanceMatrix.array.set(old.instanceMatrix.array); this.root.remove(old); old.dispose(); }
      this.root.add(m);
    }
    pose(this.mesh.instanceMatrix.array, this.n++ * 16, ...a, this.origin);
  }

  end() {
    const m = this.mesh;
    if (!m) return;
    m.visible = this.n > 0;
    m.count = this.n;
    m.position.copy(this.origin);
    m.instanceMatrix.needsUpdate = true;
  }
}

const cars = { mrt: ['vehicles/TrainCar_Front', 'vehicles/TrainCar_Mid'], lrt: ['vehicles/LrtCar', 'vehicles/LrtCar'] };
export const carModel = (kind, first) => model(cars[kind][first ? 0 : 1]);

export class Trains {
  constructor(game, rail) {
    Object.assign(this, { game, rail, clock: (Date.now() / 1000 + 8 * 3600) % 86400, root: new THREE.Group(), herds: new Map(), skip: null, near: [], passed: new Map(), only: null });
    game.engine.scene.add(this.root);
    this.panes = make.glass(1);
  }

  /** The three ways a line's cars can be drawn: the leading car, the ones between, and the plain one for far away. */
  herd(line) {
    let h = this.herds.get(line.id);
    if (!h) {
      const { mats } = this.game.city, one = (g) => new Herd(this.root, g, mats.model, ORDER.close, true);
      this.herds.set(line.id, h = { far: one(plain(line.kind, line.color)), front: null, mid: null });
      Promise.all(cars[line.kind].map((p) => model(p, true))).then(([a, b]) => {
        h.front = one(striped(a.body, line.color)); h.mid = one(a === b ? h.front.geo : striped(b.body, line.color));
        if (a.glass) { h.frontGlass = new Herd(this.root, a.glass, this.panes, 5, false); h.midGlass = new Herd(this.root, b.glass, this.panes, 5, false); }
      }).catch((e) => console.warn('train', e));
    }
    return h;
  }

  /** Puts every train near the camera where it is now. */
  update(dt, eye) {
    this.clock += dt;
    const { rail: R, game } = this, level = game.engine.q.level, reach = REACH[level], close = CLOSE[level], o = {}, a = {}, b = {}, c0 = {}, all = [...this.herds.values()].flatMap((h) => Object.values(h)).filter(Boolean), ox = Math.round(eye[0] / 400) * 400, oz = -Math.round(eye[1] / 400) * 400;
    for (const h of all) { h.n = 0; h.origin.set(ox, 0, oz); }
    this.near = [];
    for (const v of R.services) {
      const L = v.line, pin = BOGIE[L.kind];
      for (const [d, , k] of R.running(v, this.clock)) {
        if (this.skip?.service === v) { const gap = abs(d - this.skip.d); if (min(gap, v.loop ? v.length - gap : gap) < 900) continue; }  // the player's own train runs here
        R.at(v, d, o);
        const away = hypot(o.x - eye[0], o.y - eye[1]);
        if (away > reach) continue;
        if (this.only && !this.only(v, d)) continue;
        const h = this.herd(L);
        let shown = false;
        for (let c = 0; c < L.cars; c++) {
          const s = d + v.half - (c + 0.5) * L.car;
          R.at(v, s + pin, a); R.at(v, s - pin, b);
          if ((a.cover || b.cover) && !this.only && R.at(v, s - 18, c0).cover && R.at(v, s + 18, c0).cover) continue;  // well inside a tunnel
          const x = (a.x + b.x) / 2, y = (a.y + b.y) / 2, z = (a.z + b.z) / 2, last = c === L.cars - 1, end = c === 0 || last, place = [x, y, z, a.x - b.x, a.y - b.y, a.z - b.z, last && c > 0];
          h.far.origin.set(ox, 0, oz);
          if (h.front && hypot(x - eye[0], y - eye[1], z - eye[2]) < close) {
            const n = end ? 'front' : 'mid';
            h[n].origin.set(ox, 0, oz); h[n].put(...place);
            const g = h[n + 'Glass'];
            if (g) { g.origin.set(ox, 0, oz); g.put(...place); }
          } else h.far.put(...place);
          shown = true;
        }
        if (shown) this.near.push({ v, k, away, x: o.x, y: o.y, z: o.z, open: !o.cover });
      }
    }
    for (const h of this.herds.values()) for (const q of Object.values(h)) q?.end();
    this.listen(eye);
  }

  /** A train going by close enough to hear. */
  listen(eye) {
    if (this.game.waiting || this.game.held) return;
    for (const t of this.near) {
      if (!t.open || hypot(t.away, t.z - eye[2]) > 75) continue;
      const key = `${t.v.id}.${t.k}`;
      if (this.clock - (this.passed.get(key) ?? -99) < 40) continue;
      this.passed.set(key, this.clock);
      sound.play('train_pass', 0.75 * (1 - hypot(t.away, t.z - eye[2]) / 110), t.v.line.kind === 'lrt' ? 1.25 : 1);
    }
  }
}

export { BOGIE };
