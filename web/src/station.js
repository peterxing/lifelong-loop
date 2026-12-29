// A station as you see it from its platform: gates that open with the train, signs, stairs, benches and people waiting.
// Stations in the open already have their platforms and roofs from cell.js. The ones underground are built here, whole.
import * as THREE from 'three';
import { model } from './assets.js';
import { Build, GLOSS, LIGHT, METAL, TILES, hex, shade, steps } from './build.js';
import { NEAR, ORDER } from './city.js';
import { EDGE, FLOOR, byCode } from './rail.js';
import { Boards, clockBoard, nameBoard, poster, wayBoard } from './signs.js';
import { HALL } from './tunnel.js';

const { min, max, abs, floor, ceil, hypot, atan2 } = Math;
export const DOORS = { mrt: [-7.95, -2.65, 2.65, 7.95], lrt: [-3, 3] };   // along each car, from its middle
const WAY = { mrt: 0.76, lrt: 0.70 };                  // half a doorway
const PALE = [226, 223, 214], STONE = [196, 192, 184], STEEL = [150, 156, 158], INK = [46, 52, 54], AMBER = [236, 184, 58], WHITE = [244, 242, 236];

// ------------------------------------------------------------------ people who only wait or sit
let riders = null;
/** The passengers made by tools/riders.mjs: name to geometry. The ones who sit are called sit_..., the others stand_... */
export const loadRiders = () => (riders ??= model('people/Riders').then((m) => new Map(Object.entries(m.parts).filter(([, p]) => p.body).map(([n, p]) => [n, p.body]))).catch((e) => { riders = null; console.warn('riders', e); return new Map(); }));
/** A few of them, never someone who's also in the story just now. skip: names to leave out. */
export function choose(all, how, skip, count, salt) {
  const names = [...all.keys()].filter((n) => n.startsWith(how) && !skip.some((s) => n.includes(s))), out = [];
  for (let i = salt; names.length && out.length < count; i += 3) out.push(names.splice(i % names.length, 1)[0]);
  return out;
}

export class Halt {
  constructor(game, rail, stop, skip = []) {
    const v = stop.service, R = rail, kind = v.line.kind, o = R.at(v, stop.d), O = this.origin = [o.x, o.y, o.z], w = stop.way;
    Object.assign(this, { game, rail, stop, kind, w, root: new THREE.Group(), things: [], shut: -1, gone: false, skip, half: v.half, long: v.half + HALL, edge: EDGE[kind], lamps: [] });
    this.far = this.edge + stop.wide;                   // the other edge of the platform, or the wall behind it
    this.root.position.set(O[0], O[2], -O[1]);
    game.engine.scene.add(this.root);
    // The track through the station, in short straight pieces.
    const L = this.long + 24, n = ceil(L * 2 / 3), row = this.row = Array.from({ length: n + 1 }, (_, i) => { const q = R.at(v, stop.d - L + 2 * L * i / n); return [q.x - O[0], q.y - O[1], q.z - O[2], -q.dy, q.dx]; });
    this.track = (s, off, h) => {
      const t = min(n - 1e-4, max(0, (s + L) / (2 * L) * n)), i = floor(t), f = t - i, a = row[i], b = row[i + 1], lx = a[3] + (b[3] - a[3]) * f, ly = a[4] + (b[4] - a[4]) * f;
      return [a[0] + (b[0] - a[0]) * f + lx * off, a[1] + (b[1] - a[1]) * f + ly * off, a[2] + (b[2] - a[2]) * f + h];
    };
    /** The same with the platform always on the left: metres along, metres from the track towards the platform, and height above the rails. */
    this.at = (s, off, h) => this.track(s * w, off * w, h);
    this.doors = Array.from({ length: v.line.cars }, (_, c) => this.half - (c + 0.5) * v.line.car).flatMap((s) => DOORS[kind].map((d) => s + d)).sort((a, b) => a - b);
    this.colourOf = (code) => R.lines[byCode(code)]?.color ?? '#748477';
    this.solid = new Build(); this.clear = new Build();
    if (!stop.up) this.hall(); else this.furnish();
    this.gates();
    this.signs();
    this.finish();
    loadRiders().then((all) => { if (!this.gone) this.people(all); });
  }

  place(s, off, h) { const p = this.at(s, off, h), O = this.origin; return [p[0] + O[0], p[1] + O[1], p[2] + O[2]]; }
  /** Which way along the platform and towards the track are, on the map. */
  dirs(s) { const a = this.at(s - 0.5, 0, 0), b = this.at(s + 0.5, 0, 0), l = hypot(b[0] - a[0], b[1] - a[1]) || 1, f = [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; return { along: f, in: [-f[1], f[0]] }; }

  // ---------------------------------------------------------------- underground: the whole box
  hall() {
    const { solid: b, at, long: L, edge: E, far: F, stop } = this, shared = stop.mate >= 0, line = hex(stop.service.line.color), along = steps(-L, L, 3), top = 4.55, bed = -0.42, out = -2.3, end = shared ? F + E + 2.3 : F;
    const track = (flip) => {
      // the trackway: its bed, the wall behind it and the ceiling over it. flip: the other track, on the far side of the platform
      const q = (s, o, h) => (flip ? at(-s, F + E - o, h) : at(s, o, h));
      b.sweep(q, along, [[E - 0.04, FLOOR, STONE, 0.9], [E - 0.04, FLOOR - 0.12, STONE, 0.7], [E + 0.02, FLOOR - 0.12, [120, 118, 112], 0.45], [E + 0.02, bed, [86, 84, 80], 0.45], [out, bed, [112, 112, 108], 0.55], [out, 1.0, WHITE, 0.9, TILES], [out, 3.36, line, 0.9, GLOSS], [out, 3.62, PALE, 0.8, TILES], [out, 4.8, [92, 94, 94], 0.55], [E - 0.12, 4.8]]);
      for (const o of [0.72, -0.72]) { b.sweep(q, along, [[o + 0.3, bed, [122, 119, 112], 0.6], [o + 0.3, -0.17, [146, 142, 134], 0.7], [o - 0.3, -0.17, [122, 119, 112], 0.6], [o - 0.3, bed]]); b.sweep(q, along, [[o + 0.05, -0.17, [98, 82, 72], 0.7, METAL], [o + 0.05, 0, [206, 204, 200], 0.9, METAL], [o - 0.05, 0, [98, 82, 72], 0.7, METAL], [o - 0.05, -0.17]]); }
      // joints between the wall panels
      for (let s = -L + 2.4; s < L; s += 2.4) b.quad(q(s + 0.02, out + 0.012, 1), q(s - 0.02, out + 0.012, 1), q(s - 0.02, out + 0.012, 4.8), q(s + 0.02, out + 0.012, 4.8), [150, 150, 144], 0.8);
    };
    track(false);
    if (shared) track(true);
    // the floor: pale stone with darker bands, and the line to stand behind
    b.sweep(at, along, [[F + (shared ? 0.04 : 0), FLOOR, STONE, 0.9, TILES], ...(shared ? [[F - 0.62, FLOOR, AMBER, 0.95], [F - 0.92, FLOOR, STONE, 0.95, TILES]] : []), [E + 0.92, FLOOR, AMBER, 0.95], [E + 0.62, FLOOR, STONE, 0.9, TILES], [E - 0.04, FLOOR]]);
    for (let s = -L + 1.5; s < L; s += 3) b.quad(at(s - 0.09, E + 0.95, FLOOR + 0.004), at(s + 0.09, E + 0.95, FLOOR + 0.004), at(s + 0.09, F - (shared ? 0.95 : 0), FLOOR + 0.004), at(s - 0.09, F - (shared ? 0.95 : 0), FLOOR + 0.004), shade(STONE, 0.78), 0.9, TILES);
    // the ceiling, with long lamps
    b.sweep(at, along, [[E - 0.12, top, PALE, 0.92], [F + (shared ? 0.12 : 0), top]]);
    const rows = F - E > 7 ? [E + 1.6, (E + F) / 2 - 1.6, (E + F) / 2 + 1.6, F - 1.6] : [E + 1.5, F - 1.3];
    for (const o of rows) for (let s = -L + 1; s + 5 < L; s += 6) { b.box(at, s, s + 5, o - 0.10, o + 0.10, top - 0.07, top + 0.01, [255, 250, 236], 1, LIGHT, { top: false, bottom: true }); }
    for (let i = floor(-L / 23); i <= L / 23; i++) for (const o of [rows[0], rows.at(-1)]) this.lamps.push([i * 23, o, top - 0.4]);
    // the wall behind a platform with one track
    if (!shared) b.sweep(at, along, [[F, top, PALE, 0.9, TILES], [F, 3.62, line, 0.95, GLOSS], [F, 3.36, WHITE, 0.95, TILES], [F, FLOOR + 0.16, INK, 0.7], [F, FLOOR]]);
    // the ends, with a hole for each tunnel
    for (const [s, k] of [[-L, 1], [L, -1]]) {
      const wall = (o0, o1, h0, h1, col = PALE, light = 0.8) => { const p = [at(s, o0, h0), at(s, o1, h0), at(s, o1, h1), at(s, o0, h1)]; b.quad(...(k > 0 ? p : [p[1], p[0], p[3], p[2]]), col, light, TILES); };
      wall(E - 0.2, shared ? F + 0.2 : F, bed, 4.8);
      wall(out, E - 0.2, 4.45, 4.8, INK, 0.6); wall(out, out + 0.2, bed, 4.45, INK, 0.6); wall(E - 0.45, E - 0.2, bed, 4.45, INK, 0.6);
      if (shared) { wall(F + 0.2, end, 4.45, 4.8, INK, 0.6); wall(end - 0.2, end, bed, 4.45, INK, 0.6); wall(F + 0.2, F + 0.45, bed, 4.45, INK, 0.6); }
    }
    // the way up, and columns down the middle
    const mid = (E + F) / 2;
    this.stairs(shared ? mid : F - 1.7, top, true);
    if (F - E > 5.5) for (const s of this.doors.filter((_, i) => i % 4 === 1).map((d) => d + 1.32 * 2)) this.column(s, shared ? mid : F - 0.9, top, line);
  }

  column(s, o, top, line) {
    if (this.taken?.some(([a, b]) => s > a - 1 && s < b + 1)) return;
    const { solid: b, at } = this;
    b.post(at, s, o, 0.36, FLOOR, top, [232, 230, 222], 0.95, TILES, 14);
    b.post(at, s, o, 0.375, FLOOR, FLOOR + 0.14, INK, 0.8, GLOSS, 14);
    b.post(at, s, o, 0.372, top - 0.75, top - 0.6, line, 1, GLOSS, 14);
  }

  /** Two banks of escalators with stairs between them. rise: up to the street, or (in the open) down to it. */
  stairs(o, top, rise) {
    const { solid: b, clear: g, at, half, edge: E, far: F } = this, room = F - E, wide = room > 14 ? 4.6 : room > 7 ? 3.2 : 2.0, centres = half > 40 ? [-half * 0.22, half * 0.22] : half > 30 ? [-half * 0.42, half * 0.42] : [0], run = rise ? (top - FLOOR) / 0.55 : 6.4;
    this.taken = [];
    this.wells = [];
    for (const c of centres) {
      const way = c < 0 ? -1 : 1, P = (s, x, h) => (way > 0 ? at(c + s, o + x, h) : at(c - s, o - x, h)), lo = -run / 2, hi = run / 2, h = wide / 2, n = 22;
      this.taken.push([min(c - run / 2, c + run / 2) - 1.2, max(c - run / 2, c + run / 2) + 1.2]);
      this.wells.push({ s: c - way * (run / 2 + 1.6), o, way });
      const lanes = wide > 4 ? [[-h, -h + 1.35, 'e'], [-h + 1.5, h - 1.5, 's'], [h - 1.35, h, 'e']] : wide > 3 ? [[-h, -0.1, 'e'], [0.1, h, 's']] : [[-h, h, 's']], H = (s) => FLOOR + (s - lo) / run * (top + 0.25 - FLOOR);
      for (const [x0, x1, what] of rise ? lanes : []) {
        for (let i = 0; i < n; i++) {
          const s0 = lo + run * i / n, s1 = lo + run * (i + 1) / n, z0 = H(s0),           z1 = H(s1), col = what === 'e' ? [148, 152, 153] : [206, 202, 192];
                    b.quad(P(s0, x0, z1), P(s0, x1, z1), P(s0, x1, z0), P(s0, x0, z0), shade(col, 0.72), 0.8, what === 'e' ? GLOSS : TILES);
                    b.quad(P(s0, x0, z1), P(s1, x0, z1), P(s1, x1, z1), P(s0, x1, z1), col, 1, what === 'e' ? GLOSS : TILES);
          b.quad(P(s0, x0 + 0.02, z1 + 0.004), P(s0 + 0.05, x0 + 0.02, z1 + 0.004), P(s0 + 0.05, x1 - 0.02, z1 + 0.004), P(s0, x1 - 0.02, z1 + 0.004), AMBER, 1);
        }
      }
      if (rise) {
        // closed in underneath, glass at the sides, and daylight where they go through the ceiling
        for (const x of [-h - 0.06, h + 0.06]) {
          const face = (a, c2, d, e, col, l, build = b) => (x < 0 ? build.quad(a, c2, d, e, col, l, TILES) : build.quad(c2, a, e, d, col, l, TILES));
          face(P(lo, x, FLOOR), P(hi, x, FLOOR), P(hi, x, top), P(lo, x, FLOOR + 0.02), PALE, 0.85);
          g.quad(P(lo - 0.9, x, FLOOR + 0.1), P(lo, x, FLOOR + 0.1), P(lo, x, FLOOR + 1), P(lo - 0.9, x, FLOOR + 1), WHITE);
          g.quad(P(lo, x, FLOOR), P(hi, x, top), P(hi, x, top + 0.9), P(lo, x, FLOOR + 1), WHITE);
          b.box((s, y, z) => P(s, y, z + (s - lo) / run * (top - FLOOR)), lo, hi, x - 0.05, x + 0.05, FLOOR + 1.0, FLOOR + 1.08, INK, 1, GLOSS, { bottom: true });
          b.box(P, lo - 0.9, lo, x - 0.05, x + 0.05, FLOOR + 1.0, FLOOR + 1.08, INK, 1, GLOSS, { bottom: true });
        }
        b.quad(P(hi, -h, FLOOR), P(hi, h, FLOOR), P(hi, h, top), P(hi, -h, top), PALE, 0.7, TILES);
        const s0 = lo + run * 0.48;
        b.quad(P(s0, h, top - 0.012), P(hi + 0.1, h, top - 0.012), P(hi + 0.1, -h, top - 0.012), P(s0, -h, top - 0.012), [255, 252, 244], 1, LIGHT);
      } else {
        // a well in the floor: it can't go down through the platform, so it darkens instead
        for (let i = 0; i < 8; i++) { const a = lo + run * i / 8, c2 = lo + run * (i + 1) / 8; b.quad(P(a, -h, FLOOR + 0.012), P(c2, -h, FLOOR + 0.012), P(c2, h, FLOOR + 0.012), P(a, h, FLOOR + 0.012), shade([150, 148, 142], max(0.05, 1 - i / 6)), max(0.15, 0.9 - i / 7), TILES); for (let k = 0; k < 2; k++) { const e = a + run / 16 * k; b.quad(P(e, -h, FLOOR + 0.016), P(e + 0.06, -h, FLOOR + 0.016), P(e + 0.06, h, FLOOR + 0.016), P(e, h, FLOOR + 0.016), shade(AMBER, max(0.05, 1 - i / 5)), max(0.1, 0.9 - i / 6)); } }
        for (const x of [-h, h]) { b.box(P, lo, hi, x - 0.06, x + 0.06, FLOOR, FLOOR + 0.95, WHITE, 0.8, GLOSS); b.box(P, lo, hi, x - 0.05, x + 0.05, FLOOR + 1.0, FLOOR + 1.06, STEEL, 1, METAL, { bottom: true }); }
        b.box(P, hi - 0.06, hi + 0.06, -h, h, FLOOR, FLOOR + 1.02, WHITE, 0.8, GLOSS);
      }
    }
  }

  /** In the open: benches, stairs down to the street and lamps under the roof. */
  furnish() {
    const { solid: b, at, edge: E, far: F, half, stop } = this, mid = stop.mate >= 0 ? (E + F) / 2 : F - 1.8, lift = FLOOR + (this.kind === 'lrt' ? 3.0 : 4.3);
    if (F - E > 4.4) this.stairs(mid, 0, false); else this.taken = [];
    for (let s = -half + 5; s < half - 3; s += 11.5) { b.box(at, s - 1.8, s + 1.8, mid - 0.09, mid + 0.09, lift - 0.06, lift, [255, 250, 236], 1, LIGHT, { bottom: true }); }
    for (let i = -1; i <= 1; i++) this.lamps.push([i * half * 0.7, mid, lift - 0.3]);
  }

  // ---------------------------------------------------------------- gates
  gates() {
    const { solid: b, clear: g, at, edge: E, far: F, doors, kind, stop } = this, tall = !stop.up, top = tall ? 3.34 : FLOOR + 1.36, hw = WAY[kind], L = tall ? this.long : this.half + 1.4, line = hex(stop.service.line.color);
    const edges = [at];
    if (stop.mate >= 0) edges.push((s, o, h) => at(-s, F + E - o, h));
    this.leaves = [];
    for (const [side, P] of edges.entries()) {
      const o0 = E + 0.05, o1 = E + 0.17, cuts = [-L, ...doors.flatMap((d) => [d - hw, d + hw]), L];
      for (let i = 0; i < cuts.length; i += 2) {
        const a = cuts[i], z = cuts[i + 1];
        // a post beside each door, glass in between
        b.box(P, a, a + 0.12, o0, o1, FLOOR, top, STEEL, 0.95, GLOSS); b.box(P, z - 0.12, z, o0, o1, FLOOR, top, STEEL, 0.95, GLOSS);
        b.box(P, a, z, o0, o1, FLOOR, FLOOR + (tall ? 0.16 : 0.62), tall ? STEEL : WHITE, 0.9, GLOSS);
        for (let s = a + 0.12, m = max(1, Math.round((z - a) / 2.2)), w = (z - a - 0.24) / m, k = 0; k < m; k++, s += w) {
          const q = [P(s, (o0 + o1) / 2, FLOOR + (tall ? 0.16 : 0.62)), P(s + w, (o0 + o1) / 2, FLOOR + (tall ? 0.16 : 0.62)), P(s + w, (o0 + o1) / 2, top), P(s, (o0 + o1) / 2, top)];
          g.quad(...q, WHITE);
          if (k) b.box(P, s - 0.025, s + 0.025, o0 + 0.02, o1 - 0.02, FLOOR, top, STEEL, 0.9, METAL, { top: false });
        }
        if (!tall) b.box(P, a, z, o0 - 0.01, o1 + 0.01, top, top + 0.06, STEEL, 1, METAL);
      }
      if (tall) {
        // the beam over the doors, with a lamp above each one
        b.sweep(P, steps(-L, L, 3), [[E + 0.36, 3.34, WHITE, 1, GLOSS], [E + 0.36, 4.08, line, 1, GLOSS], [E + 0.36, 4.18, PALE, 0.85], [E + 0.36, 4.56, null], [E - 0.02, 4.8, [70, 72, 72], 0.6], [E - 0.02, 3.34, [84, 86, 86], 0.6], [E + 0.36, 3.34]]);
        for (const d of doors) b.box(P, d - 0.16, d + 0.16, E + 0.36, E + 0.42, 3.38, 3.44, AMBER, 1, LIGHT);
      }
      for (const d of doors) for (const k of [-1, 1]) this.leaves.push({ P, s: d + k * hw / 2, k, moves: side === 0 });
      for (const d of doors) for (const k of [-0.34, 0.34]) {
        // arrows on the floor: stand here, let people off first
        const s = d + k * 3.1, o = E + 1.05;
        b.quad(P(s - 0.09, o, FLOOR + 0.007), P(s + 0.09, o, FLOOR + 0.007), P(s + 0.09, o + 0.8, FLOOR + 0.007), P(s - 0.09, o + 0.8, FLOOR + 0.007), [58, 148, 106], 1);
        b.quad(P(s - 0.26, o + 0.02, FLOOR + 0.0075), P(s, o - 0.3, FLOOR + 0.0075), P(s + 0.26, o + 0.02, FLOOR + 0.0075), P(s, o + 0.04, FLOOR + 0.0075), [58, 148, 106], 1);
      }
    }
    // one leaf: its frame and its glass, drawn many times
    const flat = (s, o, h) => [s, o, h], f = new Build(), c = new Build(), h = top - FLOOR - 0.03, w = hw / 2 - 0.005, low = tall ? 0.12 : 0.55;
    f.box(flat, -w, w, -0.03, 0.03, 0.02, low, tall ? STEEL : WHITE, 0.95, GLOSS); f.box(flat, -w, w, -0.03, 0.03, h - 0.07, h, STEEL, 0.95, GLOSS, { bottom: true });
    for (const s of [-w, w - 0.06]) f.box(flat, s, s + 0.06, -0.03, 0.03, low, h - 0.07, STEEL, 0.95, GLOSS, { top: false });
    c.quad([-w + 0.06, 0, low], [w - 0.06, 0, low], [w - 0.06, 0, h - 0.07], [-w + 0.06, 0, h - 0.07], WHITE);
    const { mats } = this.game.city, many = (geo, mat, order) => { const m = new THREE.InstancedMesh(geo, mat, this.leaves.length); m.frustumCulled = false; m.renderOrder = order; this.root.add(m); this.things.push(m); return m; };
    this.frames = many(f.done(), mats.model, ORDER.close);
    this.panes = many(c.done(), mats.glass, 4);
    this.open(0);
  }

  /** How far the gates are open, 0 to 1. They slide as the train's own doors do. */
  open(e) {
    if (e === this.shut) return;
    const first = this.shut < 0, m = new THREE.Matrix4(), slide = e * (WAY[this.kind] - 0.05);
    this.shut = e;
    this.leaves.forEach((q, i) => {
      if (!q.moves && !first) return;
      const s = q.s + (q.moves ? q.k * slide : 0), o = this.edge + 0.11, a = q.P(s - 0.3, o, FLOOR + 0.015), b = q.P(s + 0.3, o, FLOOR + 0.015), l = hypot(b[0] - a[0], b[1] - a[1]) || 1, fx = (b[0] - a[0]) / l, fy = (b[1] - a[1]) / l;
      m.set(fx, 0, fy, (a[0] + b[0]) / 2, 0, 1, 0, (a[2] + b[2]) / 2, -fy, 0, fx, -(a[1] + b[1]) / 2, 0, 0, 0, 1);
      this.frames.setMatrixAt(i, m); this.panes.setMatrixAt(i, m);
    });
    this.frames.instanceMatrix.needsUpdate = this.panes.instanceMatrix.needsUpdate = true;
  }

  // ---------------------------------------------------------------- signs
  signs() {
    const { at, edge: E, far: F, half, long: L, stop, rail: R, solid: b } = this, L0 = stop.service.line, st = stop.station, shared = stop.mate >= 0, mid = (E + F) / 2;
    const names = nameBoard(st, L0, this.colourOf), n = new Boards(names.mat), up = stop.up;
    // The name, where people look for it from the train and from the platform. face: 1 when it's read by someone looking towards the track, -1 by someone looking away from it.
    const flat = (s, o, h, w, t, face) => { const a = face * w / 2; n.hang(at(s + a, o, h + t), at(s - a, o, h + t), at(s - a, o, h), at(s + a, o, h)); };
    const spots = this.doors.filter((_, i) => i % 4 === 2).map((d) => d + (this.kind === 'mrt' ? 2.65 : 2.4));
    if (up) {
      for (const s of spots) {
        flat(s, mid - 0.03, 3.42, 3.2, 0.4, -1); flat(s, mid + 0.03, 3.42, 3.2, 0.4, 1);
        for (const x of [-1.3, 1.3]) b.box(at, s + x - 0.015, s + x + 0.015, mid - 0.015, mid + 0.015, 3.82, 4.9, STEEL, 1, METAL, { top: false });
        b.box(at, s - 1.62, s + 1.62, mid - 0.026, mid + 0.026, 3.40, 3.84, INK, 0.9);
        // and on the fence across the track, for whoever is looking out of that side
        flat(s, -2.42, 0.87, 4.4, 0.55, 1);
        b.box(at, s - 2.24, s + 2.24, -2.5, -2.43, 0.5, 1.46, INK, 0.9);
      }
    } else {
      for (const s of spots) { flat(s, -2.285, 2.35, 4.8, 0.6, 1); shared ? flat(s, F + E + 2.285, 2.35, 4.8, 0.6, -1) : flat(s, F - 0.02, 2.6, 4.8, 0.6, -1); }
      // over every other door
      for (const [i, d] of this.doors.entries()) if (i % 2) { flat(d, E + 0.372, 3.48, 4, 0.5, 1); if (shared) flat(d, F - 0.372, 3.48, 4, 0.5, -1); }
    }
    this.keep(names, n);
    // which way the trains go, over the platform, to be read by someone walking along it
    const next = R.after(stop), other = shared ? R.services[stop.mate].stops.find((q) => q.station === st && abs(q.d - stop.mateD) < 200) : null, across = other && R.after(other), high = up ? 3.36 : 3.62, wide = min(2.6, (F - E) / 2 - 0.4), tall = wide / 4;
    const hangs = [-half * 0.78, -half * 0.2, half * 0.2, half * 0.78];
    // arrows point at the track each board is about, whichever way you walk
    const over = (stopFor, nextFor, o) => {
      if (!nextFor) return;
      for (const face of [1, -1]) {
        const toward = (o > mid ? 1 : -1) * face, s = wayBoard(stopFor, nextFor, toward > 0 ? 1 : -1), m = new Boards(s.mat);
        for (const x of hangs) {
          const q = (y, h) => at(x + face * 0.03, o + y, h);
          // someone walking towards +s has the track (o = 0) on their right
          m.hang(...(face < 0 ? [q(wide / 2, high + tall), q(-wide / 2, high + tall), q(-wide / 2, high), q(wide / 2, high)] : [q(-wide / 2, high + tall), q(wide / 2, high + tall), q(wide / 2, high), q(-wide / 2, high)]));
        }
        this.keep(s, m);
      }
      for (const x of hangs) { b.box(at, x - 0.025, x + 0.025, o - wide / 2 - 0.02, o + wide / 2 + 0.02, high - 0.02, high + tall + 0.02, INK, 0.9); for (const y of [-wide * 0.38, wide * 0.38]) b.box(at, x - 0.012, x + 0.012, o + y - 0.012, o + y + 0.012, high + tall, up ? 5.4 : 4.55, STEEL, 1, METAL, { top: false }); }
    };
    over(stop, next, shared ? mid - wide / 2 - 0.1 : mid);
    over(other, across, mid + wide / 2 + 0.1);
    // when the next one comes
    if (next) {
      this.clock = clockBoard(stop, this.colourOf);
      const m = new Boards(this.clock.mat), h0 = up ? 2.98 : 3.02;
      for (const s of [-half * 0.5, 0, half * 0.5]) for (const face of [1, -1]) {
        const x = s + face * 0.03, q = (y, h) => at(x, E + 1.75 + y, h);
        m.hang(...(face < 0 ? [q(0.6, h0 + 0.25), q(-0.6, h0 + 0.25), q(-0.6, h0), q(0.6, h0)] : [q(-0.6, h0 + 0.25), q(0.6, h0 + 0.25), q(0.6, h0), q(-0.6, h0)]));
      }
      this.keep(this.clock, m);
      for (const s of [-half * 0.5, 0, half * 0.5]) { b.box(at, s - 0.026, s + 0.026, E + 1.13, E + 2.37, h0 - 0.02, h0 + 0.27, INK, 0.9); for (const y of [1.3, 2.2]) b.box(at, s - 0.012, s + 0.012, E + y - 0.012, E + y + 0.012, h0 + 0.27, up ? 5.2 : 4.55, STEEL, 1, METAL, { top: false }); }
    }
    if (!up) for (let i = 0; i < 3; i++) {
      const p = poster(i + st.i), m = new Boards(p.mat), put = (s, o, face) => m.hang(at(s + face * 0.6, o, 2.98), at(s - face * 0.6, o, 2.98), at(s - face * 0.6, o, 1.38), at(s + face * 0.6, o, 1.38));
      for (let s = -L + 9 + i * 7.7; s < L - 4; s += 23) { if (!spots.some((x) => abs(x - s) < 3.2)) put(s, -2.28, 1); if (!shared && !spots.some((x) => abs(x - s) < 3.2)) put(s, F - 0.02, -1); }
      this.keep(p, m);
    }
  }

  keep(sheet, boards) { const m = boards.done(); this.things.push(sheet); if (m) { this.root.add(m); this.things.push(m.geometry); } }

  finish() {
    const { mats } = this.game.city, a = new THREE.Mesh(this.solid.done(), mats.model);
    a.renderOrder = ORDER.close;
    if (this.stop.up) a.layers.enable(NEAR);
    this.root.add(a);
    this.things.push(a.geometry);
    if (!this.clear.empty) { const g = new THREE.Mesh(this.clear.done(), mats.glass); g.renderOrder = 4; this.root.add(g); this.things.push(g.geometry); }
    // benches, from the street kit
    const mid = this.stop.mate >= 0 ? (this.edge + this.far) / 2 : this.far - 0.7, want = this.doors.filter((_, i) => i % 4 === 0).map((d) => d + (this.kind === 'mrt' ? 5.3 : 1.6)).filter((s) => !this.taken?.some(([p, q]) => s > p - 1.6 && s < q + 1.6) && abs(s) < this.half - 2);
    this.benches = want.slice(0, 4).map((s) => ({ s, o: mid }));
    model('street/Bench', true).then((m) => {
      if (this.gone || !m.body) return;
      for (const q of this.benches) { const d = this.dirs(q.s), p = this.at(q.s, q.o, FLOOR), e = new THREE.Mesh(m.body, mats.model); e.position.set(p[0], p[2], -p[1]); e.rotation.y = atan2(-d.in[0], d.in[1]); if (this.stop.up) e.layers.enable(NEAR); this.root.add(e); }
    }).catch(() => {});
  }

  /** People waiting: a few by the doors, a few on the benches. */
  people(all) {
    const level = this.game.engine.q.level, many = [4, 8, 14, 20][level], { mats } = this.game.city, stand = choose(all, 'stand', this.skip, min(many, 10), this.stop.station.i), sit = choose(all, 'sit', this.skip, 4, this.stop.station.i * 2 + 1);
    const put = (name, s, o, turn, h = 0) => { const g = all.get(name); if (!g) return; const d = this.dirs(s), p = this.at(s, o, FLOOR + h), m = new THREE.Mesh(g, mats.model); m.position.set(p[0], p[2], -p[1]); m.rotation.y = atan2(-d.in[0], d.in[1]) + turn; if (this.stop.up) m.layers.enable(NEAR); this.root.add(m); };
    let k = 0;
    const salt = this.stop.station.i;
    for (const [i, d] of this.doors.entries()) {
      if (k >= stand.length || (i * 7 + salt) % 3 === 0) continue;
      const side = (i + salt) % 2 ? 1 : -1, s = d + side * (1.25 + (i * 13 % 7) / 12);
      if (abs(s) > this.half - 1) continue;
      if (this.keepClear && abs(s - this.keepClear) < 2.6) continue;
      put(stand[k++], s, this.edge + 1.0 + (i * 5 % 4) * 0.42, ((i * 11 + salt) % 5 - 2) * 0.22);
    }
    this.benches.forEach((q, i) => { if (sit[i] && level > 0) put(sit[i], q.s + (i % 2 ? 0.45 : -0.4), q.o, 0, 0.45 - 0.37); });
  }

  /** Lamps near a place, for the game's list: [x, y, height, reach, colour]. */
  lights(x, y, power) {
    return this.lamps.map(([s, o, h]) => { const p = this.place(s, o, h); return [hypot(p[0] - x, p[1] - y), p]; }).sort((a, b) => a[0] - b[0]).slice(0, 4).map(([, p]) => [...p, 15, [1.5 * power, 1.42 * power, 1.25 * power]]);
  }

  remove() {
    this.gone = true;
    this.root.removeFromParent();
    for (const t of this.things) t.dispose?.();
  }
}
