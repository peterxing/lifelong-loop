// Every cycling path and shared path on the island: which one is this, and where does it go next?
// Fetched only when someone gets on a bike to explore, or looks at the map of the paths.
import { unzlibSync } from 'fflate';
import { get, seg, unit } from './world.js';

const { hypot, floor, min, max, abs, atan2, sin, cos, PI } = Math, SIZE = 100, X0 = -26000, Y0 = -18000;

export class Paths {
  constructor() { this.lines = []; this.grid = new Map(); }

  load() { return (this.loading ??= this.read().catch((e) => { this.loading = null; throw e; })); }

  async read() {
    const b = unzlibSync(new Uint8Array(await get('map/cycle.z', 'arrayBuffer'))), v = new DataView(b.buffer, b.byteOffset, b.byteLength), n = v.getUint32(0, true), head = v.getUint32(4, true), names = JSON.parse(new TextDecoder().decode(b.subarray(8, 8 + head)));
    let at = 8 + head;
    for (let k = 0; k < n; k++) {
      const line = { name: names[v.getUint16(at, true)], kind: b[at + 2], p: new Float32Array(b[at + 3] * 2) }, p = line.p;
      at += 4;
      for (let i = 0; i < p.length; i += 2, at += 4) { p[i] = v.getUint16(at, true) + X0; p[i + 1] = v.getUint16(at + 2, true) + Y0; }
      for (let i = 0; i + 3 < p.length; i += 2) {
        for (let x = floor(min(p[i], p[i + 2]) / SIZE); x <= floor(max(p[i], p[i + 2]) / SIZE); x++) for (let y = floor(min(p[i + 1], p[i + 3]) / SIZE); y <= floor(max(p[i + 1], p[i + 3]) / SIZE); y++) {
          const key = x * 1000 + y, list = this.grid.get(key);
          list ? list.push(k, i) : this.grid.set(key, [k, i]);
        }
      }
      this.lines.push(line);
    }
  }

  /** The nearest path within so many metres: which line, which stretch of it, how far along that, and which way it runs. */
  near(x, y, far, but = null) {
    let best = far, hit = null;
    for (let i = floor((x - far) / SIZE); i <= floor((x + far) / SIZE); i++) for (let j = floor((y - far) / SIZE); j <= floor((y + far) / SIZE); j++) {
      const list = this.grid.get(i * 1000 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 2) {
        const line = this.lines[list[k]], p = line.p, a = list[k + 1];
        if (line === but) continue;
        const [d, t] = seg(x, y, p[a], p[a + 1], p[a + 2], p[a + 3]);
        if (d < best) { best = d; hit = { line, i: a, t, d }; }
      }
    }
    return hit && this.place(hit);
  }

  place(h) { const { p } = h.line, i = h.i; h.x = p[i] + (p[i + 2] - p[i]) * h.t; h.y = p[i + 1] + (p[i + 3] - p[i + 1]) * h.t; h.dir = unit(p[i + 2] - p[i], p[i + 3] - p[i + 1]); return h; }

  /** The path that someone going this way is on: near enough, and not just crossing it. score: how well it fits. */
  along(x, y, [fx, fy], far) {
    let best = -9, hit = null;
    for (let i = floor((x - far) / SIZE); i <= floor((x + far) / SIZE); i++) for (let j = floor((y - far) / SIZE); j <= floor((y + far) / SIZE); j++) {
      const list = this.grid.get(i * 1000 + j) ?? [];
      for (let k = 0; k < list.length; k += 2) {
        const line = this.lines[list[k]], p = line.p, a = list[k + 1], [d, t] = seg(x, y, p[a], p[a + 1], p[a + 2], p[a + 3]);
        if (d > far) continue;
        const u = unit(p[a + 2] - p[a], p[a + 3] - p[a + 1]), same = abs(u[0] * fx + u[1] * fy), score = same - d * 0.15;
        if (same > 0.55 && score > best) { best = score; hit = { line, i: a, t, d, score }; }
      }
    }
    return hit && this.place(hit);
  }

  /** So many metres further on from a spot on a path, going the way of (dx, dy). Where a path ends it carries on along the straightest one. */
  on(from, dx, dy, metres) {
    let { line, i, t } = from, way = from.dir[0] * dx + from.dir[1] * dy >= 0 ? 1 : -1, left = metres, last = from.dir.map((v) => v * way);
    for (let hops = 0; hops < 60; hops++) {
      const { p } = line, ax = p[i], ay = p[i + 1], bx = p[i + 2], by = p[i + 3], l = hypot(bx - ax, by - ay), room = way > 0 ? l * (1 - t) : l * t;
      if (l > 0.01) last = [(bx - ax) / l * way, (by - ay) / l * way];
      if (left <= room) { t += way * left / max(l, 0.01); return this.place({ line, i, t, d: 0, way, end: false }); }
      left -= room;
      const next = i + way * 2;
      if (next >= 0 && next + 3 < p.length) { i = next; t = way > 0 ? 0 : 1; continue; }
      // the end of this line: which others start or pass here, and which is the straightest?
      const ex = way > 0 ? bx : ax, ey = way > 0 ? by : ay, go = this.fork(ex, ey, last, line);
      if (!go) return { line, i, t: way > 0 ? 1 : 0, d: 0, way, x: ex + last[0] * left, y: ey + last[1] * left, dir: last.map((v) => v * way), end: true };
      ({ line, i, t, way } = go);
    }
    return this.place({ line, i, t, d: 0, way, end: false });
  }

  /** Where a path ends, the one to carry on along: the straightest that passes here, or else one that starts again across a gap. Null: it really ends. */
  fork(x, y, last, but) {
    let best = -9, go = null;
    for (let gx = floor((x - 3.5) / SIZE); gx <= floor((x + 3.5) / SIZE); gx++) for (let gy = floor((y - 3.5) / SIZE); gy <= floor((y + 3.5) / SIZE); gy++) {
      const list = this.grid.get(gx * 1000 + gy) ?? [];
      for (let k = 0; k < list.length; k += 2) {
        const line = this.lines[list[k]], p = line.p, a = list[k + 1];
        if (line === but) continue;
        const [d, t] = seg(x, y, p[a], p[a + 1], p[a + 2], p[a + 3]);
        if (d > 3.5) continue;
        const u = unit(p[a + 2] - p[a], p[a + 3] - p[a + 1]), along = u[0] * last[0] + u[1] * last[1], ways = abs(along) < 0.3 ? [1, -1] : [along >= 0 ? 1 : -1];
        for (const way of ways) {
          if ((way > 0 && t > 0.98 && a + 5 > p.length) || (way < 0 && t < 0.02 && !a)) continue;  // that one ends here as well
          const score = along * way - d * 0.08 + (line.name && line.name === but.name ? 0.3 : 0);
          if (score > best) { best = score; go = { line, i: a, t, way }; }
        }
      }
    }
    if (go) return go;
    let near = 28;
    for (let gx = floor((x - near) / SIZE); gx <= floor((x + near) / SIZE); gx++) for (let gy = floor((y - near) / SIZE); gy <= floor((y + near) / SIZE); gy++) {
      const list = this.grid.get(gx * 1000 + gy) ?? [];
      for (let k = 0; k < list.length; k += 2) {
        const line = this.lines[list[k]], p = line.p, a = list[k + 1];
        if (line === but || (a && a + 5 < p.length)) continue;
        for (const way of [1, -1]) {
          if (way > 0 ? a : a + 5 < p.length) continue;
          const s = way > 0 ? a : a + 2, e = way > 0 ? a + 2 : a, d = hypot(p[s] - x, p[s + 1] - y), u = unit(p[s] - x, p[s + 1] - y), v = unit(p[e] - p[s], p[e + 1] - p[s + 1]);
          if (d < near && d > 0.5 && u[0] * last[0] + u[1] * last[1] > 0.7 && v[0] * last[0] + v[1] * last[1] > 0.3) { near = d; go = { line, i: a, t: way > 0 ? 0 : 1, way }; }
        }
      }
    }
    return go;
  }

  /** A path that leaves from here further to one side (1 left, -1 right) than the way on, for someone arriving in the direction of (dx, dy). on: how far the way on turns, in radians. */
  branch(x, y, [dx, dy], side, on, but) {
    let best = null, least = 4.7;
    for (let i = floor((x - 2.6) / SIZE); i <= floor((x + 2.6) / SIZE); i++) for (let j = floor((y - 2.6) / SIZE); j <= floor((y + 2.6) / SIZE); j++) {
      const list = this.grid.get(i * 1000 + j) ?? [];
      for (let k = 0; k < list.length; k += 2) {
        const line = this.lines[list[k]], p = line.p, a = list[k + 1];
        if (line === but) continue;
        const [d, t] = seg(x, y, p[a], p[a + 1], p[a + 2], p[a + 3]);
        if (d > 2.6) continue;
        const u = unit(p[a + 2] - p[a], p[a + 3] - p[a + 1]);
        for (const way of [1, -1]) {
          const angle = atan2(dx * u[1] - dy * u[0], dx * u[0] + dy * u[1]) + (way < 0 ? PI : 0), turn = atan2(sin(angle), cos(angle)), more = side * (turn - on);
          if (abs(turn) > 2.3 || more < 0.35 || more > least) continue;
          let rest = hypot(p[a + 2] - p[a], p[a + 3] - p[a + 1]) * (way > 0 ? 1 - t : t);
          for (let i = a + way * 2; rest < 8 && i >= 0 && i + 3 < p.length; i += way * 2) rest += hypot(p[i + 2] - p[i], p[i + 3] - p[i + 1]);
          if (rest < 8) continue;
          least = more; best = { line, i: a, t, d, way };
        }
      }
    }
    return best && this.place(best);
  }

  /** How far you could ride from here, this way, before the path runs out. */
  run(h, [dx, dy], most = 1500) {
    let m = 0, d = [dx, dy];
    for (; m < most; m += 25) { h = this.on(h, ...d, 25); if (h.end) break; d = h.dir.map((v) => v * h.way); }
    return m;
  }

  /** A place to begin on a named path, facing the way that goes on longest. Some of the map's paths are in short pieces. */
  start(q) {
    const first = this.near(q.x, q.y, 8), rate = (h, d) => this.run(h, d) + (h.line.name === q.n ? 200 : 0);
    let best = null, most = -1;
    const tryAt = (h) => { for (const way of [1, -1]) { const d = h.dir.map((v) => v * way), far = rate(h, d) + (h === first && way * (h.dir[0] * q.dx + h.dir[1] * q.dy) > 0 ? 150 : 0); if (far > most) { most = far; best = { x: h.x, y: h.y, dx: d[0], dy: d[1] }; } } };
    if (first) tryAt(first);
    if (most < 900) for (const line of this.lines) if (line.name === q.n) for (const [i, t] of [[0, 0.02], [line.p.length - 4, 0.98]]) tryAt(this.place({ line, i, t, d: 0 }));
    return best ?? q;
  }

  /** The lines that pass through a rectangle, for drawing. */
  *inside(l, b, r, t) {
    const seen = new Set();
    if ((r - l) * (t - b) > 4e8) { yield* this.lines; return; }
    for (let i = floor(l / SIZE); i <= floor(r / SIZE); i++) for (let j = floor(b / SIZE); j <= floor(t / SIZE); j++) {
      const list = this.grid.get(i * 1000 + j) ?? [];
      for (let k = 0; k < list.length; k += 2) if (!seen.has(list[k])) { seen.add(list[k]); yield this.lines[list[k]]; }
    }
  }
}
