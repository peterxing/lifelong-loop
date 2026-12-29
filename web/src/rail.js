// The railway as numbers: where every MRT and LRT track runs, where the trains stop, and where each train is right now.
// web/tools/rail.py makes the files. How it looks is in cell.js (viaducts), trains.js, tunnel.js and station.js.
import { unzlibSync } from 'fflate';
import { get } from './world.js';

const { hypot, min, max, floor, ceil, sqrt } = Math;
export const FLOOR = 1.1;                              // platforms and train floors are this far above the rails
export const EDGE = { mrt: 1.68, lrt: 1.45 };          // from the middle of a track to the platform
const REST = 26, PUSH = 1.0, BRAKE = 0.95;             // seconds with the doors open; metres per second, per second

/** Seconds to cover a distance from standstill to standstill, and how far along the train is after some of them. */
export function run(length, top) {
  const up = top * top / 2 / PUSH, down = top * top / 2 / BRAKE;
  if (up + down > length) top = sqrt(2 * length / (1 / PUSH + 1 / BRAKE));
  const a = top / PUSH, b = top / BRAKE, cruise = (length - top * a / 2 - top * b / 2) / top, total = a + cruise + b;
  return {
    total, top,
    at(t) {
      if (t <= 0) return 0;
      if (t < a) return PUSH * t * t / 2;
      if (t < a + cruise) return top * (t - a / 2);
      if (t < total) return length - BRAKE * (total - t) ** 2 / 2;
      return length;
    },
  };
}

export class Rail {
  async load() {
    const [d, z] = await Promise.all([get('map/rail.json'), get('map/rail.z', 'arrayBuffer')]);
    this.read(d, z);
    return this;
  }

  read(d, z) {
    this.asOf = d.asOf;
    this.rides = d.rides;
    this.lines = Object.fromEntries(d.lines.map((l) => [l.id, { ...l, services: [] }]));
    this.stations = d.stations.map((s, i) => ({ i, name: s.n, zh: s.zh, ta: s.ta, codes: s.c, x: s.x, y: s.y, exits: s.e.map(([ref, x, y]) => ({ ref, x, y })), stops: [] }));
    const b = unzlibSync(new Uint8Array(z)), view = new DataView(b.buffer, b.byteOffset, b.byteLength);
    let at = 0;
    this.services = d.services.map((s, id) => {
      const { n, step, loop } = s, line = this.lines[s.line], p = new Float32Array(n * 4), cover = new Uint8Array(n);
      for (let c = 0; c < 4; c++) {
        let v = view.getInt32(at + c * 4, true), move = 0;
        p[c] = v / 100;
        for (let i = 1; i < n; i++) { move += view.getInt16(at + 16 + (c * (n - 1) + i - 1) * 2, true); v += move; p[i * 4 + c] = v / 100; }
      }
      at += 16 + (n - 1) * 8;
      for (let i = 0; i < n; i++) cover[i] = b[at + (i >> 3)] >> (i & 7) & 1;
      at += ceil(n / 8);
      const v = { id, line, to: s.to, n, step, loop, length: (n - 1) * step, p, cover, half: line.cars * line.car / 2 };
      v.stops = s.stops.map(([station, code, d, way, letter, wide, mate, mateD, pass, up, gates], k) => {
        const q = { k, service: v, station: this.stations[station], code, d, way, letter, wide, mate, mateD, pass, up: !!up, gates: gates ? gates.split('|') : [] };
        q.station.stops.push(q);
        return q;
      });
      line.services.push(v);
      this.times(v);
      return v;
    });
    // what the front of the train and the signs say
    for (const v of this.services) v.sign = v.loop && v.line.kind === 'lrt' ? `${v.to} via ${v.stops[1].station.name}` : v.to;
  }

  /** When each train leaves and reaches every stop, counted from the moment one sets out. */
  times(v) {
    const top = v.line.speed / 3.6 * 0.86, legs = [], all = v.stops, last = v.loop ? all.length : all.length - 1;
    let t = 0;
    for (let k = 0; k < last; k++) {
      const a = all[k], b = all[(k + 1) % all.length], gap = (b.d - a.d + v.length) % v.length || v.length, r = run(gap, min(top, 9 + gap / 90));
      legs.push({ d: a.d, gap, leave: t + REST, r });
      t += REST + r.total;
    }
    v.legs = legs;
    v.lap = t + (v.loop ? 0 : REST);
    v.trains = max(1, v.loop ? Math.round(v.lap / v.line.every) : ceil(v.lap / v.line.every));
    v.every = v.loop ? v.lap / v.trains : v.line.every;
  }

  /** Where the middle of a train is so many seconds after setting out: metres along, and the stop it's standing at (or -1). */
  when(v, t) {
    const L = v.legs;
    let a = 0, b = L.length - 1;
    while (a < b) { const m = (a + b + 1) >> 1; if (L[m].leave - REST <= t) a = m; else b = m - 1; }
    const q = L[a], s = t - q.leave;
    if (s <= 0) return [q.d, a];
    return s >= q.r.total ? [q.d + q.gap, (a + 1) % v.stops.length] : [q.d + q.r.at(s), -1];
  }

  /** Every train out on a service now: calls back with metres along, stop and number. */
  *running(v, clock) {
    const whole = v.trains * v.every;
    for (let k = 0; k < v.trains; k++) {
      const t = (clock + k * v.every + v.id * 37) % whole;
      if (t <= v.lap) { const [d, stop] = this.when(v, t); yield [d, stop, k, t]; }
    }
  }

  /** Seconds until the next train is standing at a stop. */
  wait(q, clock) {
    const v = q.service, whole = v.trains * v.every, there = q.k < v.legs.length ? v.legs[q.k].leave - REST : v.lap - REST;
    let best = 1e9;
    for (let k = 0; k < v.trains; k++) { const t = (clock + k * v.every + v.id * 37) % whole; best = min(best, (there - t + whole) % whole); }
    return best;
  }

  /** A place so many metres along a service: x, y, z of the rails, g of the ground, and which way the track runs. */
  at(v, d, o = {}) {
    const { p, n, step } = v, m = n - 1, t = v.loop ? ((d % v.length) + v.length) % v.length / step : min(max(d / step, 0), m - 1e-5), i = min(m - 1, floor(t)), f = t - i;
    const a = (i ? i - 1 : v.loop ? m - 1 : 0) * 4, b = i * 4, c = b + 4, e = (i + 2 <= m ? i + 2 : v.loop ? 1 : m) * 4, ff = f * f, fff = ff * f;
    const A = (-f + 2 * ff - fff) / 2, B = (2 - 5 * ff + 3 * fff) / 2, C = (f + 4 * ff - 3 * fff) / 2, D = (fff - ff) / 2;
    const s = (-1 + 4 * f - 3 * ff) / 2, u = (-10 * f + 9 * ff) / 2, w = (1 + 8 * f - 9 * ff) / 2, y = (3 * ff - 2 * f) / 2;
    o.x = p[a] * A + p[b] * B + p[c] * C + p[e] * D;
    o.y = p[a + 1] * A + p[b + 1] * B + p[c + 1] * C + p[e + 1] * D;
    o.z = p[a + 2] * A + p[b + 2] * B + p[c + 2] * C + p[e + 2] * D;
    o.g = p[b + 3] + (p[c + 3] - p[b + 3]) * f;
    const dx = p[a] * s + p[b] * u + p[c] * w + p[e] * y, dy = p[a + 1] * s + p[b + 1] * u + p[c + 1] * w + p[e + 1] * y, dz = p[a + 2] * s + p[b + 2] * u + p[c + 2] * w + p[e + 2] * y, l = hypot(dx, dy) || 1;
    o.dx = dx / l; o.dy = dy / l; o.dz = dz / l;
    o.cover = v.cover[i] & v.cover[i + 1];
    return o;
  }

  /** Metres along a service, brought back into its length. */
  wrap(v, d) { return v.loop ? ((d % v.length) + v.length) % v.length : min(max(d, 0), v.length); }

  /** How far ahead one place on a service is from another. Round a loop it's always the way the train is going. */
  ahead(v, from, to) { return v.loop ? (((to - from) % v.length) + v.length) % v.length : to - from; }

  /** The stop a train at d comes to next (or is at). */
  next(v, d, slack = 2) {
    let best = null, gap = 1e9;
    for (const q of v.stops) { const g = this.ahead(v, d - slack, q.d) - slack; if (g >= -slack && g < gap) { gap = g; best = q; } }
    return best && { stop: best, gap };
  }

  /** The stop after this one, or null at the end of the line. */
  after(q) { const s = q.service.stops; return s[q.k + 1] ?? (q.service.loop ? s[0] : null); }

  /** From a station: each line there and the ways its trains go, each with the stop to wait at. Services over the same track are one way. */
  boards(station) {
    const out = [];
    for (const q of station.stops) {
      const next = this.after(q);
      if (!next) continue;
      const same = out.find((o) => o.line === q.service.line && this.after(o.stop).station === next.station);
      if (same) { same.others.push(q); continue; }
      out.push({ line: q.service.line, stop: q, next: next.station, others: [] });
    }
    return out;
  }

  /** The nearest station to a place, and how far it is. */
  nearest(x, y) {
    let best = null, d = 1e9;
    for (const s of this.stations) {
      let e = hypot(s.x - x, s.y - y);
      for (const q of s.exits) e = min(e, hypot(q.x - x, q.y - y));
      if (e < d) { d = e; best = s; }
    }
    return [best, d];
  }

  /** Other lines to change to at a station. */
  changes(station, line) { return [...new Set(station.stops.map((q) => q.service.line))].filter((l) => l !== line); }
  /** Which line a station's code belongs to. */
  lineOf(code) { return byCode(code); }
}

/** A station's own code on one line. */
export const codeOn = (station, line) => station.stops.find((q) => q.service.line === line)?.code ?? station.codes[0];
export const byCode = (code) => (code[0] === 'S' ? 'SK' : code[0] === 'P' ? 'PG' : code.startsWith('CG') ? 'EW' : code.slice(0, 2));
