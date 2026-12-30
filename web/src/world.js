// The map while the game runs: which squares are here, and questions about them (how high, which road, is there a wall).
// x runs east and y north, in metres on Singapore's own grid, as in the Unreal game.
import { bring } from './bring.js';
import CellWorker from './cell.js?worker';
import { Ground } from './ground.js';

const { hypot, min, max, floor, abs, atan2 } = Math;
export const BASE = import.meta.env.BASE_URL + 'a/';
export const unit = (x, y) => { const l = hypot(x, y); return l > 1e-9 ? [x / l, y / l] : [0, 0]; };
export const left = ([x, y]) => [-y, x];
export const get = (path, kind = 'json') => bring(BASE + path, kind);

/** Distance from a point to a line from a to b, and how far along it (0 to 1) the nearest point is. */
export function seg(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy, t = l > 1e-9 ? min(max(((px - ax) * dx + (py - ay) * dy) / l, 0), 1) : 0;
  return [hypot(px - ax - dx * t, py - ay - dy * t), t];
}

class Cell {
  constructor(key, x, y, d) {
    Object.assign(this, d);
    this.key = key; this.x = x; this.y = y;
    this.n = this.edges.length / 10;
  }

  /** Numbers of the things near a spot, from one of the square's lists. */
  *near(grid, x, y) {
    const i = floor((x - this.x + 500) / 50), j = floor((y - this.y + 500) / 50);
    if (i < 0 || j < 0 || i > 39 || j > 39) return;
    for (let k = grid.count[j * 40 + i]; k < grid.count[j * 40 + i + 1]; k++) yield grid.list[k];
  }
}

export class World {
  constructor() {
    this.cells = new Map();
    this.asked = new Map();
    this.nodes = new Map();
    this.spans = [];  // bridges that aren't in any square: the taxiways over Airport Boulevard
    this.plaza = null;
    this.onCell = this.offCell = () => {};
    this.ready = 1;
  }

  async load() {
    const [island, land, places] = await Promise.all([get('map/island.json'), get('map/terrain.z', 'arrayBuffer'), get('map/places.json')]);
    Object.assign(this, { island, places, land: Ground.read(land), have: new Set(island.cells), wet: new Set(island.wet) });
    this.towns = places.filter((p) => p.s === 'town');
    this.workers = Array.from({ length: min(3, max(1, (navigator.hardwareConcurrency || 4) - 2)) }, () => {
      const w = new CellWorker();
      w.postMessage({ head: this.land.head, heights: this.land.h });
      w.onmessage = ({ data }) => this.arrived(data);
      w.busy = 0;
      return w;
    });
  }

  ground(x, y) { return this.land.at(x, y); }

  // ---------------------------------------------------------------- squares coming and going
  key(x, y) { return `${floor((x - this.island.x0) / 1000)}_${floor((y - this.island.y0) / 1000)}`; }

  /** Ask for every square within so many metres, nearest first, and let go of those well outside. */
  want(x, y, reach) {
    const { x0, y0 } = this.island, near = [];
    for (let i = floor((x - reach - x0) / 1000); i <= floor((x + reach - x0) / 1000); i++) {
      for (let j = floor((y - reach - y0) / 1000); j <= floor((y + reach - y0) / 1000); j++) {
        const key = `${i}_${j}`, d = hypot(max(0, abs(x - x0 - i * 1000 - 500) - 500), max(0, abs(y - y0 - j * 1000 - 500) - 500));
        if (this.have.has(key) && d <= reach) near.push([d, key, i, j]);
      }
    }
    near.sort((a, b) => a[0] - b[0]);
    let here = 0;
    for (const [, key, i, j] of near) {
      if (this.cells.has(key)) { here++; continue; }
      if (this.asked.has(key)) continue;
      const w = this.workers.reduce((a, b) => (b.busy < a.busy ? b : a));
      if (w.busy > 1) break;
      w.busy++;
      this.asked.set(key, { w, i, j, tries: 0 });
      w.postMessage({ key, url: new URL(`${BASE}map/c/${key}.z`, location.href).href, x: x0 + i * 1000, y: y0 + j * 1000 });
    }
    for (const c of [...this.cells.values()]) {
      if (hypot(max(0, abs(x - c.x - 500) - 500), max(0, abs(y - c.y - 500) - 500)) > reach + 450) this.drop(c);
    }
    this.ready = near.length ? here / near.length : 1;
    return this.ready;
  }

  arrived({ key, out, error }) {
    const a = this.asked.get(key);
    if (!a) return;
    a.w.busy--;
    this.asked.delete(key);
    if (error) {
      // A dropped connection: ask again next time round, after a breath.
      console.warn('square', key, error);
      this.asked.set(key, a);
      setTimeout(() => this.asked.delete(key), 1500);
      return;
    }
    const c = new Cell(key, this.island.x0 + a.i * 1000, this.island.y0 + a.j * 1000, out);
    this.cells.set(key, c);
    for (let e = 0; e < c.n; e++) {
      for (const end of [2, 3]) {
        const id = c.edges[e * 10 + end], list = this.nodes.get(id);
        list ? list.push([c, e]) : this.nodes.set(id, [[c, e]]);
      }
    }
    this.onCell(c);
  }

  drop(c) {
    this.cells.delete(c.key);
    for (let e = 0; e < c.n; e++) {
      for (const end of [2, 3]) {
        const id = c.edges[e * 10 + end], list = this.nodes.get(id)?.filter((q) => q[0] !== c);
        list?.length ? this.nodes.set(id, list) : this.nodes.delete(id);
      }
    }
    c.gone = true;
    this.offCell(c);
  }

  *around(x, y) {
    const i = floor((x - this.island.x0) / 1000), j = floor((y - this.island.y0) / 1000);
    for (let a = i - 1; a <= i + 1; a++) for (let b = j - 1; b <= j + 1; b++) { const c = this.cells.get(`${a}_${b}`); if (c) yield c; }
  }

  // ---------------------------------------------------------------- roads
  edge(c, e) {
    const q = c.edges, k = e * 10;
    return { c, e, first: q[k], num: q[k + 1], a: q[k + 2], b: q[k + 3], rank: q[k + 4], oneWay: !!(q[k + 5] & 1), covered: !!(q[k + 5] & 4), lanes: q[k + 6], w: q[k + 7] / 10, name: c.names[q[k + 8]] || '', len: q[k + 9] / 100 };
  }

  /** The nearest road of at least this rank. Give a height to skip roads on another level. */
  nearestRoad(x, y, rank, far, near) {
    let best = far, hit = null;
    const r = Math.ceil(far / 50) * 50;
    for (const c of this.around(x, y)) {
      const seen = new Set();
      for (let gx = -r; gx <= r; gx += 50) for (let gy = -r; gy <= r; gy += 50) {
        for (const s of c.near(c.segGrid, x + gx, y + gy)) {
          if (seen.has(s)) continue;
          seen.add(s);
          const id = c.segs[s], e = id >> 8, k = id & 255;
          if (c.edges[e * 10 + 4] < rank) continue;
          const p = (c.edges[e * 10] + k) * 3, L = c.line, ax = L[p] + c.x, ay = L[p + 1] + c.y, bx = L[p + 3] + c.x, by = L[p + 4] + c.y, [d, t] = seg(x, y, ax, ay, bx, by);
          if (d >= best) continue;
          const h = L[p + 2] + (L[p + 5] - L[p + 2]) * t;
          if (near !== undefined && abs(this.ground(x, y) + h - near) > 2.2) continue;
          best = d;
          hit = { c, e, k, t, d, h, dir: unit(bx - ax, by - ay), x: ax + (bx - ax) * t, y: ay + (by - ay) * t };
        }
      }
    }
    if (hit) {
      let along = 0;
      const { c, e, k, t } = hit, first = c.edges[e * 10];
      for (let i = 0; i <= k; i++) { const p = (first + i) * 3, l = hypot(c.line[p + 3] - c.line[p], c.line[p + 4] - c.line[p + 1]); along += i === k ? l * t : l; }
      Object.assign(hit, { along, side: (x - hit.x) * -hit.dir[1] + (y - hit.y) * hit.dir[0], road: this.edge(c, e) });
    }
    return hit;
  }

  /** How high the road or ground under a spot is, choosing the level nearest to a height. With paths, footbridges count too. */
  surface(x, y, near, paths = false) {
    const g = this.ground(x, y);
    let best = g, gap = abs(near - g);
    for (const c of this.around(x, y)) {
      for (const s of c.near(c.segGrid, x, y)) {
        const id = c.segs[s], e = id >> 8, p = (c.edges[e * 10] + (id & 255)) * 3, L = c.line;
        if (max(L[p + 2], L[p + 5]) < 0.05) continue;
        const [d, t] = seg(x - c.x, y - c.y, L[p], L[p + 1], L[p + 3], L[p + 4]), z = g + L[p + 2] + (L[p + 5] - L[p + 2]) * t;
        if (d < c.edges[e * 10 + 7] / 20 + 0.6 && abs(z - near) < gap) { gap = abs(z - near); best = z; }
      }
      if (paths) for (const s of c.near(c.wayGrid, x, y)) {
        const q = s * 8, W = c.ways;
        if (max(W[q + 2], W[q + 5]) < 0.05) continue;
        const [d, t] = seg(x - c.x, y - c.y, W[q], W[q + 1], W[q + 3], W[q + 4]), z = g + W[q + 2] + (W[q + 5] - W[q + 2]) * t;
        if (d < W[q + 6] + 0.3 && abs(z - near) < gap) { gap = abs(z - near); best = z; }
      }
    }
    return best;
  }

  /** The nearest path within so many metres: kind 0 is a footpath, 1 a cycling path, 3 a small road and 4 a footbridge. Give a height to skip other levels. */
  nearestPath(x, y, far, near) {
    let best = far, hit = null;
    const g = this.ground(x, y), r = far > 0.6 ? Math.ceil(far / 50) * 50 : 0;
    for (const c of this.around(x, y)) {
      for (let gx = -r; gx <= r; gx += 50) for (let gy = -r; gy <= r; gy += 50) for (const s of c.near(c.wayGrid, x + gx, y + gy)) {
        const q = s * 8, W = c.ways, [d, t] = seg(x - c.x, y - c.y, W[q], W[q + 1], W[q + 3], W[q + 4]);
        if (d >= best) continue;
        const h = W[q + 2] + (W[q + 5] - W[q + 2]) * t;
        if (near !== undefined && abs(g + h - near) > 1.6) continue;
        best = d;
        hit = { d, h, kind: W[q + 7], half: W[q + 6], dir: unit(W[q + 3] - W[q], W[q + 4] - W[q + 1]), x: c.x + W[q] + (W[q + 3] - W[q]) * t, y: c.y + W[q + 1] + (W[q + 4] - W[q + 1]) * t };
      }
    }
    return hit;
  }

  /** Trees, shrubs and the pillars of bridges near a spot: x, y and how wide each is from its middle. z: how high you are, to ride over what's below a footbridge. */
  trunks(x, y, r, z) {
    const out = this.piers(x, y, r, z);
    for (const c of this.around(x, y)) {
      const T = c.trees, X = x - c.x, Y = y - c.y;
      if (X < -r || Y < -r || X > 1000 + r || Y > 1000 + r) continue;
      for (let i = 0, n = c.kinds[14] * 5; i < n; i += 5) if (abs(T[i] - X) < r && abs(T[i + 1] - Y) < r) out.push([c.x + T[i], c.y + T[i + 1], 0.24 * T[i + 4]]);
    }
    return out;
  }

  /** Only the pillars that hold up bridges and viaducts. */
  piers(x, y, r, z) {
    const out = [];
    for (const c of this.around(x, y)) { const P = c.piers; for (let i = 0; i < P.length; i += 4) if (abs(c.x + P[i] - x) < r && abs(c.y + P[i + 1] - y) < r && P[i + 3] > z + 0.3) out.push([c.x + P[i], c.y + P[i + 1], P[i + 2]]); }
    return out;
  }

  /** A place so far along a road and so far to its left: position, direction and height above the ground. */
  onEdge(r, along, side) {
    const L = r.c.line;
    let s = min(max(along, 0), r.len);
    for (let k = 0; k < r.num - 1; k++) {
      const p = (r.first + k) * 3, dx = L[p + 3] - L[p], dy = L[p + 4] - L[p + 1], l = hypot(dx, dy);
      if (s <= l || k + 2 === r.num) {
        const t = l > 0.001 ? min(s / l, 1) : 0, d = unit(dx, dy);
        return { x: r.c.x + L[p] + dx * t - d[1] * side, y: r.c.y + L[p + 1] + dy * t + d[0] * side, dir: d, h: L[p + 2] + (L[p + 5] - L[p + 2]) * t };
      }
      s -= l;
    }
  }

  /** Singapore drives on the left. Lane 0 is the one beside the kerb. */
  laneSide(r, lane, forward) {
    const m = r.rank >= 5 ? 0.45 : 0.15;
    if (r.oneWay) return r.w / 2 - m - (r.w - 2 * m) / r.lanes * (min(lane, r.lanes - 1) + 0.5);
    const half = max(1, floor(r.lanes / 2)), s = r.w / 2 - m - (r.w / 2 - m) / half * (min(lane, half - 1) + 0.5);
    return forward ? s : -s;
  }

  // ---------------------------------------------------------------- buildings
  *blocks(x, y, pad = 0) {
    for (const c of this.around(x, y)) {
      const seen = pad ? new Set() : null;
      for (const gx of pad ? [-pad, pad] : [0]) for (const gy of pad ? [-pad, pad] : [0]) {
        for (const k of c.near(c.blockGrid, x + gx, y + gy)) { if (seen?.has(k)) continue; seen?.add(k); yield [c, k]; }
      }
    }
  }

  insideBlock(x, y) {
    for (const [c, k] of this.blocks(x, y)) if (measure(c, k, x - c.x, y - c.y)[0]) return true;
    return false;
  }

  /** Moves a circle out of any building it touches. Returns where it ends up, and whether it moved. */
  pushOut(x, y, r, z) {
    let hit = false;
    for (let pass = 0; pass < 2; pass++) {
      for (const [c, k] of this.blocks(x, y, r)) {
        if (z > c.tall[k]) continue;
        const [inside, d, cx, cy] = measure(c, k, x - c.x, y - c.y);
        if (!inside && d >= r) continue;
        let [nx, ny] = unit(x - c.x - cx, y - c.y - cy);
        if (inside) { nx = -nx; ny = -ny; }
        if (!nx && !ny) nx = 1;
        x = c.x + cx + nx * (r + 0.01); y = c.y + cy + ny * (r + 0.01);
        hit = true;
      }
    }
    return [x, y, hit];
  }

  /** The highest roof within a few metres. */
  roofNear(x, y, r) {
    let top = 0;
    for (const [c, k] of this.blocks(x, y, max(r, 0.1))) { const [inside, d] = measure(c, k, x - c.x, y - c.y); if (inside || d < r) top = max(top, c.tall[k]); }
    return top;
  }

  /** How high a camera may be before it meets the underside of a bridge above this level. room: bridges lower than this don't count. */
  overhead(x, y, level, room = 3) {
    let top = 1e6;
    const g = this.ground(x, y), duck = (away, under) => { if (away < 6 && under > level + room) { const t = min(1, max(0, (away - 1.5) / 4.5)); top = min(top, under - 0.5 + 4 * t * t * (3 - 2 * t)); } };
    for (const s of this.spans) {
      const dx = x - s.x, dy = y - s.y, a = dx * s.dx + dy * s.dy, b = abs(dy * s.dx - dx * s.dy) - s.half;
      if (a > s.from - 6 && a < s.to + 6 && b < 6) duck(max(b, s.from - a, a - s.to), s.under());
    }
    for (const c of this.around(x, y)) {
      for (const k of c.near(c.deckGrid, x, y)) {
        const q = k * 6, D = c.decks;
        duck(seg(x - c.x, y - c.y, D[q], D[q + 1], D[q + 2], D[q + 3])[0] - D[q + 4], g + D[q + 5]);
      }
    }
    return top;
  }

  /** Inside the side of a road on its way up to a bridge, with no way through underneath? Then this is the way out: metres east and north. */
  ramp(x, y, z) {
    const g = this.ground(x, y);
    let deep = 0, out = null;
    for (const c of this.around(x, y)) {
      for (const s of c.near(c.segGrid, x, y)) {
        const id = c.segs[s], e = id >> 8, p = (c.edges[e * 10] + (id & 255)) * 3, L = c.line;
        if (max(L[p + 2], L[p + 5]) < 0.5) continue;
        const X = x - c.x, Y = y - c.y, [d, t] = seg(X, Y, L[p], L[p + 1], L[p + 3], L[p + 4]), h = L[p + 2] + (L[p + 5] - L[p + 2]) * t, inside = c.edges[e * 10 + 7] / 20 + 0.4 - d;
        if (inside <= deep || h >= 3 || g + h <= z + 0.55) continue;
        const ex = X - L[p] - (L[p + 3] - L[p]) * t, ey = Y - L[p + 1] - (L[p + 4] - L[p + 1]) * t, [nx, ny] = d > 0.05 ? [ex / d, ey / d] : left(unit(L[p + 3] - L[p], L[p + 4] - L[p + 1]));
        deep = inside; out = [nx * (inside + 0.01), ny * (inside + 0.01)];
      }
      for (const k of c.near(c.deckGrid, x, y)) {
        const q = k * 6, D = c.decks;
        if (D[q + 5] > 1.7 && seg(x - c.x, y - c.y, D[q], D[q + 1], D[q + 2], D[q + 3])[0] < D[q + 4] + 0.5) return null;
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- where people stand
  setPlaza(x, y, r, up) {
    if (!r) { this.plaza = null; return; }
    const e = this.ground(x + r, y), w = this.ground(x - r, y), n = this.ground(x, y + r), s = this.ground(x, y - r);
    this.plaza = { x, y, r, sx: (e - w) / (2 * r), sy: (n - s) / (2 * r), top: (e + w + n + s) / 4 + up };
  }

  floor(x, y) {
    const p = this.plaza;
    return p && hypot(x - p.x, y - p.y) < p.r ? p.top + (x - p.x) * p.sx + (y - p.y) * p.sy : this.ground(x, y) + 0.05;
  }

  placeName(x, y) {
    let best = 'Singapore', d = 2600;
    for (const t of this.towns) { const e = hypot(t.x - x, t.y - y); if (e < d) { d = e; best = t.n; } }
    return best;
  }

  streetName(x, y) { return this.nearestRoad(x, y, 2, 30)?.road.name || ''; }
}

/** For a building outline: is the spot inside, how far is its edge, and the nearest point on it. */
function measure(c, k, x, y) {
  const n = c.blocks[k * 2 + 1], o = c.outline, first = c.blocks[k * 2] * 2;
  let inside = false, best = 1e9, bx = 0, by = 0;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const ax = o[first + i * 2], ay = o[first + i * 2 + 1], cx = o[first + j * 2], cy = o[first + j * 2 + 1];
    if (ay > y !== cy > y && x < (cx - ax) * (y - ay) / (cy - ay) + ax) inside = !inside;
    const [d, t] = seg(x, y, ax, ay, cx, cy);
    if (d < best) { best = d; bx = ax + (cx - ax) * t; by = ay + (cy - ay) * t; }
  }
  return [inside, best, bx, by];
}

export const angleOf = ([x, y]) => atan2(y, x);
