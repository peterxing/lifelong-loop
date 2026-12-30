// What goes on round a plane at its stand: the jet bridge comes out to the door, trucks drive up, and a tug pushes it back when it's time to go.
import * as THREE from 'three';
import { Herd, MIDDLE } from './airfield.js';
import { model } from './assets.js';
import { FAR, NEAR, ORDER } from './city.js';
import { shapes } from './planes.js';

const { hypot, min, max, abs, sin, cos, atan2, ceil, PI } = Math;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }, mix = (a, b, t) => a + (b - a) * t;
const M = new THREE.Matrix4(), FLOOR = 4.3, LIP = 2.58;
const NAMES = ['JetBridge_Hub', 'JetBridge_Tunnel', 'JetBridge_Cab', 'Tug', 'BeltLoader', 'CateringTruck', 'FuelTruck', 'BaggageTrain', 'FloodMast'];

/** Where each truck stops, in the plane's own metres: to its left, ahead of its main wheels, and which way it faces (0 is the way the plane does, 90 is to the left). */
const JOBS = {
  Twin: [['BeltLoader', -4.6, -6.4, 90], ['CateringTruck', -6.6, 12.35, 90], ['BaggageTrain', -11.5, -8.5, 0], ['FuelTruck', -10.5, 1.5, 180]],
  Wide: [['BeltLoader', -5.9, -14.5, 90], ['CateringTruck', -7.7, 26.6, 90], ['BaggageTrain', -13.5, -17, 0], ['FuelTruck', -17, -3.5, 180]],
  Deck: [['BeltLoader', -6.4, -15.5, 90], ['CateringTruck', -8.3, 28.7, 90], ['BaggageTrain', -14.5, -19, 0], ['FuelTruck', -19.5, -7, 180]],
};

export class Apron {
  constructor(planes) {
    Object.assign(this, { planes, game: planes.game, air: planes.air, root: planes.root, herds: null, masts: [], guest: null });  // guest: the player's own plane, at its stand
    this.load();
  }

  async load() {
    const got = await Promise.all(NAMES.map((n) => model(`airport/${n}`, true))).catch((e) => { console.warn('apron', e); return null; });
    if (got) this.herds = Object.fromEntries(NAMES.map((n, i) => [n, new Herd(this.root, got[i].body, this.game.city.mats.model, { shadow: NEAR | FAR, order: ORDER.close })]));
    // Tall lights along the front of every third stand.
    const A = this.air;
    A.stands.filter((s) => s.hub).sort((a, b) => a.t - b.t || a.y - b.y || a.x - b.x).forEach((s, i) => {
      if (i % 3) return;
      const c = cos(s.a), n = sin(s.a), l = s.w / 2 + 1, x = s.x + c * 9 + n * l, y = s.y + n * 9 - c * l;
      if (!this.game.world.insideBlock(x, y)) this.masts.push([x, y, A.high(x, y), s.a + PI]);
    });
  }

  /** Something standing at a place on the map, facing along a heading. tall: how much to stretch it upwards. */
  put(name, x, y, z, a, tall = 1, long = 1) {
    const c = cos(a), s = sin(a);  // its left is (−s, c) on the map, and it faces (c, s)
    M.set(-s, 0, c * long, x - MIDDLE[0], 0, tall, 0, z, -c, 0, -s * long, MIDDLE[1] - y, 0, 0, 0, 1);
    this.herds[name].add(M);
  }

  /** The jet bridge at a stand: at the plane's door (out = 1) or drawn back (out = 0). */
  bridge(s, kind, o, out) {
    const D = shapes[kind].door, c = cos(o.a), n = sin(o.a), A = this.air, [hx, hy] = s.hub, g = A.high(hx, hy);
    const side = D.at[0] + LIP, dx = o.x + c * D.at[2] - n * side, dy = o.y + n * D.at[2] + c * side, dz = A.high(o.x, o.y), far = hypot(dx - hx, dy - hy);
    // Drawn back, it points the same way but a little further from the plane, and it's only as long as it has to be.
    const back = min(far * 0.55, 12), way = atan2(dy - hy, dx - hx), turn = (1 - out) * 0.16 * ((dx - hx) * n - (dy - hy) * c > 0 ? -1 : 1), L = mix(back, far, out), x = hx + cos(way + turn) * L, y = hy + sin(way + turn) * L;
    const sill = mix(FLOOR, D.at[1], out), look = mix(way + turn, o.a - PI / 2 + (Math.round((way + turn - o.a + PI / 2) / (2 * PI)) * 2 * PI), out), z = mix(A.high(x, y), dz, out);
    this.put('JetBridge_Hub', hx, hy, g, way);
    this.put('JetBridge_Cab', x, y, z, look, sill / FLOOR);
    const from = 2.2, to = L - 0.9, long = to - from;
    if (long < 1) return;
    const many = clamp(ceil(long / 13), 1, 3), piece = long / many + (many > 1 ? 1.6 : 0), wx = (x - hx) / L, wy = (y - hy) / L, rise = (z + sill - g - FLOOR) / L;
    for (let i = 0; i < many; i++) {
      // Each length slides into the one before it, so it's a little slimmer, and the whole thing slopes from the building to the door.
      const m = clamp(from + (i + 0.5) * long / many, from + piece / 2, to - piece / 2), w = 1 - 0.05 * i, k = piece / 10;
      M.set(-wy * w, 0, wx * k, hx + wx * m - MIDDLE[0], 0, w, rise * k * 1, g + rise * m + FLOOR * (1 - w), -wx * w, 0, -wy * k, MIDDLE[1] - hy - wy * m, 0, 0, 0, 1);
      this.herds.JetBridge_Tunnel.add(M);
    }
  }

  /** A truck beside a plane. near: how far it's driven up, from 0 (not there) to 1. */
  truck(name, o, left, ahead, turn, near, gap = 34) {
    if (near <= 0.01) return;
    const c = cos(o.a), s = sin(o.a), a = o.a + turn * PI / 180, back = (1 - near) * gap, x = o.x + c * ahead - s * left - cos(a) * back, y = o.y + s * ahead + c * left - sin(a) * back;
    this.put(name, x, y, this.air.high(x, y), a);
  }

  update(eye) {
    const P = this.planes, H = this.herds;
    if (!H || !P.root.visible) return;
    for (const h of Object.values(H)) h.begin();
    const level = this.game.engine.q.level, reach = [380, 800, 1500, 2600][level], close = [0, 170, 330, 520][level];
    const busy = (s, kind, o, out, work, tug) => {
      const d = hypot(o.x - eye[0], o.y - eye[1]);
      if (d < reach && s.hub) this.bridge(s, kind, o, out);
      if (d > close) return;
      const jobs = JOBS[kind], some = (s.n.charCodeAt(0) * 7 + s.n.length * 3 + (parseInt(s.n.slice(1)) || 0)) % 4;
      jobs.forEach(([n, l, a, t], i) => { if ((i + some) % 4 || i === 0) this.truck(n, o, l, a, t, work(i)); });
      if (tug > 0) this.truck('Tug', o, 0, shapes[kind].wheel_n[2] + 4.2, 180, tug, 26);
    };
    for (const p of P.parked) busy(p.s, p.kind, p.o, 1, () => 1, 1);
    for (const f of P.flights) {
      const o = f.now, on = o && P.states.includes(o), s = f.place;
      if (on && o.phase === 'gate') busy(s, f.kind, o, smooth((o.since - 9) / 20) * smooth((o.left - 22) / 20), (i) => smooth((o.since - 14 - i * 7) / 9) * smooth((o.left - 50 - i * 6) / 9), smooth((52 - o.left) / 10));
      else {
        if (on && (o.phase === 'push' || o.phase === 'start') && hypot(o.x - eye[0], o.y - eye[1]) < close * 1.4) {
          // It lets go once the plane's in place, and drives off to one side.
          const w = shapes[f.kind].wheel_n[2] + 4.2, gone = o.phase === 'start' ? smooth((o.t - (f.push - f.land) - f.takes.out) / 20) : 0;
          if (gone < 0.98) this.truck('Tug', o, gone * 26, w + gone * 7, 180 - 95 * smooth(gone * 2.4), 1);
        }
        if (s.hub && hypot(s.x - eye[0], s.y - eye[1]) < reach) { const b = f.K.base, c = cos(s.a), n = sin(s.a); this.bridge(s, f.kind, { x: s.x - c * b, y: s.y - n * b, a: s.a }, this.guest?.f === f ? this.guest.out : 0); }
      }
    }
    for (const [x, y, z, a] of this.masts) if (hypot(x - eye[0], y - eye[1]) < reach * 1.6) this.put('FloodMast', x, y, z, a);
    for (const h of Object.values(H)) h.end();
  }
}
