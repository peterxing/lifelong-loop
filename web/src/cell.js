// One square kilometre of the island, from the packed file to triangles. Runs in a worker, so the game never waits for it.
// web/tools/map.py writes the files; tools/osm/build_city.py is where the rules for walls, roofs and road paint come from.
import earcut from 'earcut';
import { unzlibSync } from 'fflate';
import { Ground } from './ground.js';

const PART = 250;                                   // buildings are grouped in squares this wide, so what's out of view can be skipped
const LIFT = 0.05;                                  // roads and paths float this far above the ground
const BAY = [3.3, 3.3, 3.3, 3.6, 3.2, 2.4, 3.0, 4.0, 5.0, 3.4, 4.0, 3.4, 5.0, 3.6, 4.0], FLOOR = [2.8, 2.8, 2.8, 3.1, 3.2, 3.8, 4.0, 4.6, 5.0, 3.6, 4.0, 3.3, 2.9, 3.6, 3.6];
const HDB_WIN = 0, HDB_COR = 1, HDB_END = 2, SHOPFRONT = 13, VOID_DECK = 14, PLAIN = 15, CONCRETE = 16, ROOF = 17, TILE = 18, METAL = 19, SOLAR = 20, DECK = 21, TRACK = 22, MARK = 23;
const SOLID = 1, SLAB = 2, HIP = 4, GABLE = 8, SHOP = 16, HDB = 32, BOXES = 64, NUMBER = 128;
export const PICTURE = 0, ASPHALT = 1, PAVING = 2, CYCLE = 3, WHITE = 4, YELLOW = 5, AREA = 6, KERB = 7, CEMENT = 8, DRAIN = 9;
const BRIDGE = 4;                                    // kinds of path: 0 footpath, 1 cycling path, 3 small road, 4 footbridge
const { hypot, min, max, floor, ceil, round, abs, sin, cos, atan2, PI } = Math;
const hex = (h) => [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4), 16)];
const times = (c, k) => [min(255, c[0] * k), min(255, c[1] * k), min(255, c[2] * k)];
const deckThick = (z) => min(1.5, max(0.4, z - 2.25));  // a hollow bridge is thinner where it's low, so there's room for a head below it

// ------------------------------------------------------------------ growing lists of vertices
class Mesh {
  constructor(extra) {
    this.n = this.m = this.room = this.space = 0;
    this.extra = extra;
  }

  grow() {
    const c = this.room = max(1024, this.room * 2), more = (T, old, k) => { const a = new T(c * k); if (old) a.set(old); return a; };
    this.pos = more(Float32Array, this.pos, 3);
    this.nrm = more(Int8Array, this.nrm, 4);
    this.col = more(Uint8Array, this.col, 4);
    if (this.extra) {
      this.uv = more(Float32Array, this.uv, 2);
      this.kind = more(Uint8Array, this.kind, 4);
    }
  }

  /** A corner at map metres x, y and height z. The picture has y up and south towards the viewer. */
  v(x, y, z, nx, ny, nz, c, a, u = 0, w = 0, kind = 0, rnd = 0) {
    if (this.n === this.room) this.grow();
    const i = this.n++, p = i * 3, q = i * 4;
    this.pos[p] = x; this.pos[p + 1] = z; this.pos[p + 2] = -y;
    this.nrm[q] = nx * 127; this.nrm[q + 1] = nz * 127; this.nrm[q + 2] = -ny * 127;
    this.col[q] = c[0]; this.col[q + 1] = c[1]; this.col[q + 2] = c[2]; this.col[q + 3] = a;
    if (this.extra) {
      this.uv[i * 2] = u; this.uv[i * 2 + 1] = w;
      this.kind[q] = kind; this.kind[q + 1] = rnd * 255;
    }
    return i;
  }

  tri(a, b, c, list) {
    if (list) { list.push(a, b, c); return; }
    if (this.m + 3 > this.space) {
      const old = this.idx;
      this.idx = new Uint32Array(this.space = max(3072, this.space * 2));
      if (old) this.idx.set(old);
    }
    this.idx[this.m++] = a; this.idx[this.m++] = b; this.idx[this.m++] = c;
  }

  done(moved) {
    if (!this.m) return null;
    const { n, m } = this, out = { pos: this.pos.slice(0, n * 3), nrm: this.nrm.slice(0, n * 4), col: this.col.slice(0, n * 4), idx: n < 65536 ? new Uint16Array(this.idx.subarray(0, m)) : this.idx.slice(0, m) };
    if (this.extra) { out.uv = this.uv.slice(0, n * 2); out.kind = this.kind.slice(0, n * 4); }
    const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (let i = 0; i < n * 3; i++) { const k = i % 3, v = out.pos[i]; if (v < lo[k]) lo[k] = v; if (v > hi[k]) hi[k] = v; }
    out.box = [lo, hi];
    for (const k of ['pos', 'nrm', 'col', 'uv', 'kind', 'idx']) if (out[k]) moved.push(out[k].buffer);
    return out;
  }
}

// ------------------------------------------------------------------ walls, roofs and blocks
class City {
  constructor(ground, x0, y0) {
    this.g = (x, y) => ground.at(x + x0, y + y0);
    this.parts = Array.from({ length: 16 }, () => new Mesh(true));
    this.letters = new Mesh(true);
    this.m = this.parts[0];
  }

  at(x, y) { this.m = this.parts[min(3, max(0, floor(x / PART))) + 4 * min(3, max(0, floor(y / PART)))]; }

  quad(ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz, nx, ny, nz, col, a0, a1, kind, rnd, u0, v0, u1, v1) {
    const m = this.m, i = m.v(ax, ay, az, nx, ny, nz, col, a0, u0, v0, kind, rnd);
    m.v(bx, by, bz, nx, ny, nz, col, a0, u1, v0, kind, rnd);
    m.v(cx, cy, cz, nx, ny, nz, col, a1, u1, v1, kind, rnd);
    m.v(dx, dy, dz, nx, ny, nz, col, a1, u0, v1, kind, rnd);
    m.tri(i, i + 1, i + 2);
    m.tri(i, i + 2, i + 3);
  }

  /** A wall from a to b. Seen from outside, b is to the right. */
  wall(kind, ax, ay, bx, by, z0, z1, col, dark, light, rnd, floors) {
    const dx = bx - ax, dy = by - ay, l = hypot(dx, dy);
    if (l < 0.02 || z1 - z0 < 0.01) return;
    let u0 = 0, u1 = l * 0.25, v0 = z0 * 0.25, v1 = z1 * 0.25;
    if (kind < 15) {
      const nf = floors || max(1, round((z1 - z0) / FLOOR[kind]));
      if (l > BAY[kind] * 0.55) {
        u0 = floor(rnd * 4) / 4;
        u1 = u0 + max(1, round(l / BAY[kind])) / 4;
        v1 = floor(rnd * 16) % 4 / 4;
        v0 = v1 + nf / 4;
      } else {
        u1 = l / BAY[kind] / 4;
        v0 = nf / 4;
        v1 = 0;
        kind = HDB_END;
      }
    }
    this.quad(ax, ay, z0, bx, by, z0, bx, by, z1, ax, ay, z1, dy / l, -dx / l, 0, col, dark * 255, light * 255, kind, rnd, u0, v0, u1, v1);
  }

  ring(kind, r, z0, z1, col, dark, light, rnd, floors) {
    for (let i = 0, n = r.length; i < n; i += 2) this.wall(kind, r[i], r[i + 1], r[(i + 2) % n], r[(i + 3) % n], z0, z1, col, dark, light, rnd, floors);
  }

  flat(kind, shape, z, col, light, up = true) {
    const { flat, tris } = shape, m = this.m, first = m.n;
    for (let i = 0; i < flat.length; i += 2) m.v(flat[i], flat[i + 1], z, 0, 0, up ? 1 : -1, col, light * 255, flat[i] * 0.25, flat[i + 1] * 0.25, kind);
    for (let i = 0; i < tris.length; i += 3) up ? m.tri(first + tris[i], first + tris[i + 1], first + tris[i + 2]) : m.tri(first + tris[i], first + tris[i + 2], first + tris[i + 1]);
  }

  post(x, y, z0, z1, sx, sy, ang, col, kind = CONCRETE, roof = false) {
    const c = cos(ang), s = sin(ang), r = [];
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) r.push(x + (a * sx * c - b * sy * s) / 2, y + (a * sx * s + b * sy * c) / 2);
    this.ring(kind, r, z0, z1, col, roof ? 0.8 : 0.6, roof ? 1 : 0.85, 0);
    if (roof) this.flat(ROOF, { flat: r, tris: [0, 1, 2, 0, 2, 3] }, z1, times(col, 1.02), 1);
  }

  /** A roof with a low wall round it, as most blocks have. */
  roof(rings, shape, z, col, wall, rim) {
    if (!rim) { this.flat(ROOF, shape, z, col, 1); return; }
    const up = z + 0.95;
    for (const [k, r] of rings.entries()) {
      const q = inset(r, k ? 0.28 : 0.28), n = r.length;
      for (let i = 0; i < n; i += 2) {
        const j = (i + 2) % n;
        this.wall(CONCRETE, r[i], r[i + 1], r[j], r[j + 1], z, up, wall, 1, 1, 0);
        this.wall(CONCRETE, q[j], q[j + 1], q[i], q[i + 1], z, up, times(col, 0.94), 0.7, 1, 0);
        this.quad(r[i], r[i + 1], up, r[j], r[j + 1], up, q[j], q[j + 1], up, q[i], q[i + 1], up, 0, 0, 1, times(col, 1.04), 255, 255, ROOF, 0, 0, 0, 0, 0);
      }
    }
    this.flat(ROOF, shape, z, col, 0.9);
  }

  /** A tiled roof over a rectangle: c holds its corners, long side first. */
  pitched(c, z, col, wall, rnd, hip) {
    let ax = c[2] - c[0], ay = c[3] - c[1], bx = c[6] - c[0], by = c[7] - c[1], L = hypot(ax, ay), S = hypot(bx, by);
    ax /= L; ay /= L; bx /= S; by /= S;
    const e = 0.45, ox = c[0] - (ax + bx) * e, oy = c[1] - (ay + by) * e;
    L += 2 * e; S += 2 * e;
    const rise = S * 0.275, slip = hip ? min(S / 2, L / 2 - 0.05) : 0, lo = z - 0.12, hi = z + rise;
    const P = (u, v, h) => [ox + ax * u + bx * v, oy + ay * u + by * v, h];
    const face = (pts, kind, colour, light = 1) => {
      const [p, q, r] = pts, a = [q[0] - p[0], q[1] - p[1], q[2] - p[2]], b = [r[0] - p[0], r[1] - p[1], r[2] - p[2]];
      let nx = a[1] * b[2] - a[2] * b[1], ny = a[2] * b[0] - a[0] * b[2], nz = a[0] * b[1] - a[1] * b[0];
      const l = hypot(nx, ny, nz) || 1, m = this.m, first = m.n;
      nx /= l; ny /= l; nz /= l;
      for (const t of pts) m.v(t[0], t[1], t[2], nx, ny, nz, colour, light * 255, ((t[0] - ox) * ax + (t[1] - oy) * ay) * 0.5, hypot((t[0] - ox) * bx + (t[1] - oy) * by, t[2] - lo) * 0.5, kind, rnd);
      m.tri(first, first + 1, first + 2);
      if (pts.length > 3) m.tri(first, first + 2, first + 3);
    };
    const A = P(0, 0, lo), B = P(L, 0, lo), C = P(L, S, lo), D = P(0, S, lo), R0 = P(slip, S / 2, hi), R1 = P(L - slip, S / 2, hi);
    face([A, B, R1, R0], TILE, col);
    face([C, D, R0, R1], TILE, times(col, 0.97));
    if (hip) {
      face([B, C, R1], TILE, times(col, 0.95));
      face([D, A, R0], TILE, times(col, 0.95));
    } else {
      face([P(L - e, e, z), P(L - e, S - e, z), P(L - e, S / 2, hi - 0.25)], CONCRETE, wall);
      face([P(e, S - e, z), P(e, e, z), P(e, S / 2, hi - 0.25)], CONCRETE, wall);
    }
    face([D, C, B, A], CONCRETE, [204, 196, 178], 0.6);
  }

  /** Rows of solar panels, as on many flats and factories. */
  solar(ring, z, ang) {
    const c = cos(ang), s = sin(ang);
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (let i = 0; i < ring.length; i += 2) {
      const x = ring[i] * c + ring[i + 1] * s, y = -ring[i] * s + ring[i + 1] * c;
      x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y);
    }
    for (let y = y0 + 2.8; y < y1 - 4.4; y += 3.4) {
      for (let x = x0 + 2.8; x < x1 - 8.4; x += 7.2) {
        const k = [[x - 1.8, y - 1.8], [x + 8.4, y - 1.8], [x + 8.4, y + 4], [x - 1.8, y + 4]];
        if (!k.every(([a, b]) => inside(a * c - b * s, a * s + b * c, ring))) continue;
        const q = [[x, y], [x + 6.6, y], [x + 6.6, y + 2.2], [x, y + 2.2]].map(([a, b]) => [a * c - b * s, a * s + b * c]);
        this.quad(...q[0], z, ...q[1], z, ...q[2], z + 0.45, ...q[3], z + 0.45, s * 0.2, -c * 0.2, 0.98, [23, 36, 61], 255, 255, SOLAR, 0, 0, 0, 3, 1);
      }
    }
  }

  number(text, ax, ay, bx, by, z, col) {
    const glyphs = '0123456789ABCDEFGHJKLMNPQRSTUVWXYZ-/ ', L = hypot(bx - ax, by - ay), dx = (bx - ax) / L, dy = (by - ay) / L, h = min(4.2, (L - 0.8) / (text.length * 0.62)), w = h * 0.62, keep = this.m;
    const ox = ax + dx * (L - w * text.length) / 2 + dy * 0.06, oy = ay + dy * (L - w * text.length) / 2 - dx * 0.06;
    this.m = this.letters;
    for (let k = 0; k < text.length; k++) {
      const g = glyphs.indexOf(text[k]);
      if (g < 0) continue;
      const u = g % 8 / 8, v = floor(g / 8) / 5, pad = 0.02375, x = ox + dx * k * w, y = oy + dy * k * w, p = x + dx * w, q = y + dy * w;
      this.quad(x, y, z - h, p, q, z - h, p, q, z, x, y, z, dy, -dx, 0, col, 255, 255, 0, 0, u + pad, v + 0.2, u + 0.125 - pad, v);
    }
    this.m = keep;
  }

  building(b) {
    const { rings, flags, layer, rnd, shade, h, g, g0, col, roof, ang } = b, ring = rings[0], low = g0 - 0.6, top = g + h, z0 = b.z0 > 0.5 ? g + b.z0 : low;
    this.at(ring[0], ring[1]);
    const shape = fill(rings), dark = min(1, shade + (flags & SLAB ? b.z0 / 40 : 0));
    // Roofs, canopies and platforms are plain. The upper part of a tower has windows, like the rest of it.
    if (flags & SLAB && !(flags & SOLID) && (layer >= PLAIN || h - b.z0 < 2.5)) {
      this.ring(CONCRETE, ring, z0, top, col, 0.8, 1, 0);
      this.flat(ROOF, shape, top, roof, 1);
      this.flat(CONCRETE, shape, z0, col, 0.5, false);
      return;
    }
    if (flags & HDB) { this.flats(b, shape, low, top); return; }
    let body = z0;
    if (flags & SHOP) {
      body = g + 3.7;
      this.ring(SHOPFRONT, ring, low, body, [255, 255, 255], shade * 0.8, shade, rnd, 1);
    }
    this.ring(layer, ring, body, top, col, dark, min(1, shade + h / 40 + 0.1), rnd);
    for (let k = 1; k < rings.length; k++) this.ring(layer, reversed(rings[k]), z0, top, col, dark * 0.7, 1, rnd);
    if (flags & SLAB) this.flat(CONCRETE, shape, z0, col, 0.55, false);
    if (flags & (HIP | GABLE)) this.pitched(b.corners, top, roof, col, rnd, flags & HIP);
    else this.roof(rings, shape, top, roof, times(col, 0.98), h > 8 && shape.area > 120);
    this.tops(b, top);
    if (layer === 8 && shape.area > 900 && rnd < 0.6) this.solar(ring, top + 0.5, ang);
  }

  tops(b, z) {
    for (const [x, y, sx, sy, high] of b.tops) this.post(x, y, z, z + high, sx, sy, b.ang, times(b.roof, 0.98), CONCRETE, true);
  }

  /** A public housing block: open void deck, corridor side, window side, painted bands, its number at the ends. */
  flats(b, shape, low, top) {
    const { rings, rnd, shade, h, g, col, acc, acc2, bits, ang } = b, ring = rings[0], n = ring.length, tall = h > 12, z1 = tall ? g + 3.6 : low;
    const style = bits & 7, band = bits >> 3 & 3, slab = bits >> 5 & 1, old = bits >> 6 & 1, endPaint = bits >> 7 & 1;
    if (tall) {
      if (b.core) this.ring(VOID_DECK, b.core, low, z1, times(col, 0.97), 0.42, 0.5, rnd, 1);
      this.flat(CONCRETE, shape, z1, times(col, 0.92), 0.5, false);
      const q = inset(ring, 0.45);
      for (let i = 0; i < n; i += 2) {
        const ax = q[i], ay = q[i + 1], bx = q[(i + 2) % n], by = q[(i + 3) % n], l = hypot(bx - ax, by - ay), k = max(1, round(l / 6.6));
        for (let j = 0; j < k && l > 2; j++) this.post(ax + (bx - ax) * j / k, ay + (by - ay) * j / k, low, z1, 0.45, 0.75, ang, times(col, 0.96));
      }
    }
    const nf = max(1, round((top - z1) / 2.8)), zb = top - band * 2.8, side = rnd < 0.5 ? 1 : -1, tint = col.map((c, i) => c * 0.35 + acc2[i] * 0.65), ends = [];
    for (let i = 0; i < n; i += 2) {
      const ax = ring[i], ay = ring[i + 1], bx = ring[(i + 2) % n], by = ring[(i + 3) % n], dx = bx - ax, dy = by - ay, l = hypot(dx, dy);
      if (l < 0.05) continue;
      const across = abs(sin(atan2(dy, dx) - ang)), out = dy / l * -sin(ang) - dx / l * cos(ang), end = slab && across > 0.8 && l > 4 && l < 17;
      const kind = end || l < 1.8 ? HDB_END : slab && out * side > 0.5 && old ? HDB_COR : HDB_WIN, light = min(1, shade + (zb - z1) / 45 + 0.12);
      const main = end && endPaint ? acc : (style === 1 || style === 3 || style === 5) && l < 5 && !slab ? tint : col, nb = max(1, round(l / 3.3));
      const shades = new Array(nb).fill(main);
      if (nb >= 4 && kind !== HDB_END) {
        const m = max(1, floor(nb / 5)), a = floor(nb / 2) - floor(m / 2);
        for (let k = 0; k < nb; k++) {
          if (style === 1 && k % 3 === 1 || style === 4 && floor(k * 2 / nb) % 2) shades[k] = tint;
          else if (style === 2 && (k === 0 || k === nb - 1) || style === 3 && k >= a && k < a + m) shades[k] = acc;
          else if (style === 5) shades[k] = k % 6 === 2 ? acc : k % 6 === 3 ? tint : main;
        }
      }
      for (let k = 0, j; k < nb; k = j) {
        for (j = k; j < nb && shades[j] === shades[k]; j++);
        this.wall(kind, ax + dx * k / nb, ay + dy * k / nb, ax + dx * j / nb, ay + dy * j / nb, z1, zb, shades[k], shade, light, rnd, nf - band);
      }
      if (band) this.wall(kind, ax, ay, bx, by, zb, top, end && endPaint ? acc2 : acc, 0.95, 1, rnd, band);
      if ((slab ? across > 0.8 : true) && l > 4.2) ends.push([l, ax, ay, bx, by]);
    }
    for (let k = 1; k < rings.length; k++) this.ring(HDB_COR, reversed(rings[k]), low, top, col, 0.4, 0.9, rnd);
    this.roof(rings, shape, top, b.roof, times(col, 0.98), true);
    this.tops(b, top);
    if (bits >> 8 & 1) this.solar(ring, top + 0.6, ang);
    if (b.text) for (const [, ax, ay, bx, by] of ends.sort((p, q) => q[0] - p[0]).slice(0, 2)) this.number(b.text, ax, ay, bx, by, top - 3.2 - 2.8 * band, endPaint && slab ? [247, 245, 235] : times(acc, 0.75));
  }

  // ---------------------------------------------------------------- bridges, viaducts and covered walkways
  /** kind 6 is a bridge you can pass under, however low. 7 to 9: with a wall below one end, or both, where the solid ramp begins. */
  deck(kind, w, p) {
    const hollow = kind > 5, ends = hollow ? kind - 6 : 0;
    if (hollow) kind = 0;
    const [thick, rail, col, railCol, top] = [[1.5, 0.95, hex('CFC9BC'), 0, DECK], [0.6, 1.05, hex('D8D2C5'), hex('9FB8AE'), CONCRETE], [1.7, 1.1, hex('D3CDC0'), 0, TRACK], [0.3, 0, hex('A49A8A'), 0, TRACK], [0, 0, 0, 0, 0], [0.6, 1.05, hex('D8D2C5'), hex('9FB8AE'), CONCRETE]][kind];
    const s = resample(p, 12), n = s.length / 5, edge = railCol || col;
    if (n < 2) return;
    const gz = [], Z = [];
    for (let i = 0; i < n; i++) { gz.push(this.g(s[i * 5], s[i * 5 + 1])); Z.push(gz[i] + s[i * 5 + 2]); }
    const P = (i, off, z) => [s[i * 5] + s[i * 5 + 3] * off, s[i * 5 + 1] + s[i * 5 + 4] * off, z], h = w / 2;
    const lo = (k) => hollow ? Z[k] - deckThick(s[k * 5 + 2]) : s[k * 5 + 2] < 3 ? gz[k] - 0.4 : Z[k] - thick;
    let along = 0;
    for (let i = 0; i + 1 < n; i++) {
      const j = i + 1, x = s[i * 5], y = s[i * 5 + 1], l = hypot(s[j * 5] - x, s[j * 5 + 1] - y), nx = -(s[j * 5 + 1] - y) / l, ny = (s[j * 5] - x) / l, u0 = along * 0.25, u1 = (along += l) * 0.25;
      this.at(x, y);
      const strip = (a, za, b, zb, k, c) => this.quad(...P(i, a, za(i)), ...P(i, b, zb(i)), ...P(j, b, zb(j)), ...P(j, a, za(j)), 0, 0, 1, c, 255, 255, k, 0, u0, 0, u1, w * 0.25);
      const on = (k) => Z[k], over = (k) => Z[k] + rail, line = (k) => Z[k] + 0.14;
      strip(h, on, -h, on, top, top === DECK ? [92, 94, 102] : col);
      // outer faces: left side looks left, right side looks right
      this.quad(...P(j, h, lo(j)), ...P(i, h, lo(i)), ...P(i, h, over(i)), ...P(j, h, over(j)), nx, ny, 0, edge, 235, 235, CONCRETE, 0, u0, 0, u1, 0.5);
      this.quad(...P(i, -h, lo(i)), ...P(j, -h, lo(j)), ...P(j, -h, over(j)), ...P(i, -h, over(i)), -nx, -ny, 0, edge, 235, 235, CONCRETE, 0, u0, 0, u1, 0.5);
      if (rail > 0.2) {
        const q = h - 0.22;
        this.quad(...P(i, q, Z[i]), ...P(j, q, Z[j]), ...P(j, q, over(j)), ...P(i, q, over(i)), -nx, -ny, 0, edge, 217, 217, CONCRETE, 0, u0, 0, u1, 0.5);
        this.quad(...P(j, -q, Z[j]), ...P(i, -q, Z[i]), ...P(i, -q, over(i)), ...P(j, -q, over(j)), nx, ny, 0, edge, 217, 217, CONCRETE, 0, u0, 0, u1, 0.5);
        strip(h, over, q, over, CONCRETE, edge);
        strip(-q, over, -h, over, CONCRETE, edge);
      }
      if (hollow || s[i * 5 + 2] > 2 || s[j * 5 + 2] > 2) this.quad(...P(i, -h, lo(i)), ...P(i, h, lo(i)), ...P(j, h, lo(j)), ...P(j, -h, lo(j)), 0, 0, -1, times(col, 0.9), 115, 115, CONCRETE, 0, u0, 0, u1, w * 0.25);
      if (ends & 1 && !i) this.quad(...P(i, -h, gz[i] - 0.4), ...P(i, h, gz[i] - 0.4), ...P(i, h, lo(i)), ...P(i, -h, lo(i)), ny, -nx, 0, times(col, 0.94), 130, 130, CONCRETE, 0, 0, 0, w * 0.25, 0.5);
      if (ends & 2 && j === n - 1) this.quad(...P(j, h, gz[j] - 0.4), ...P(j, -h, gz[j] - 0.4), ...P(j, -h, lo(j)), ...P(j, h, lo(j)), -ny, nx, 0, times(col, 0.94), 130, 130, CONCRETE, 0, 0, 0, w * 0.25, 0.5);
      if (top === TRACK) for (const o of [0.75, -0.75]) strip(o + 0.05, line, o - 0.05, line, METAL, [158, 153, 148]);
    }
    if (kind === 5) this.canopy(w + 0.5, p, 2.7, hex('E5E0D4'), true);
  }

  /** The roof over a covered walkway. High up on a bridge its posts stand on the deck. */
  canopy(w, p, up, col, bridge) {
    const s = resample(p, 10), n = s.length / 5, h = w / 2, Z = [];
    for (let i = 0; i < n; i++) Z.push(this.g(s[i * 5], s[i * 5 + 1]) + s[i * 5 + 2] + (bridge ? up : 0));
    const P = (i, off, z) => [s[i * 5] + s[i * 5 + 3] * off, s[i * 5 + 1] + s[i * 5 + 4] * off, z];
    let along = 0.6, done = 0;
    for (let i = 0; i + 1 < n; i++) {
      const j = i + 1, x = s[i * 5], y = s[i * 5 + 1], l = hypot(s[j * 5] - x, s[j * 5 + 1] - y);
      if (l < 0.05) continue;
      const nx = -(s[j * 5 + 1] - y) / l, ny = (s[j * 5] - x) / l;
      this.at(x, y);
      this.quad(...P(i, h, Z[i]), ...P(i, 0, Z[i] + 0.22), ...P(j, 0, Z[j] + 0.22), ...P(j, h, Z[j]), 0, 0, 1, col, 255, 255, ROOF, 0, 0, 0, 0, 0);
      this.quad(...P(i, 0, Z[i] + 0.22), ...P(i, -h, Z[i]), ...P(j, -h, Z[j]), ...P(j, 0, Z[j] + 0.22), 0, 0, 1, col, 255, 255, ROOF, 0, 0, 0, 0, 0);
      this.quad(...P(i, -h, Z[i] - 0.1), ...P(i, h, Z[i] - 0.1), ...P(j, h, Z[j] - 0.1), ...P(j, -h, Z[j] - 0.1), 0, 0, -1, times(col, 0.95), 153, 153, CONCRETE, 0, 0, 0, 0, 0);
      this.quad(...P(j, h, Z[j] - 0.1), ...P(i, h, Z[i] - 0.1), ...P(i, h, Z[i] + 0.02), ...P(j, h, Z[j] + 0.02), nx, ny, 0, col, 255, 255, CONCRETE, 0, 0, 0, 0, 0);
      this.quad(...P(i, -h, Z[i] - 0.1), ...P(j, -h, Z[j] - 0.1), ...P(j, -h, Z[j] + 0.02), ...P(i, -h, Z[i] + 0.02), -nx, -ny, 0, col, 255, 255, CONCRETE, 0, 0, 0, 0, 0);
      for (; along < done + l; along += 5) {
        const t = (along - done) / l, z = Z[i] + (Z[j] - Z[i]) * t;
        for (const o of [h - 0.35, 0.35 - h]) this.post(x + (s[j * 5] - x) * t + nx * o, y + (s[j * 5 + 1] - y) * t + ny * o, z - (bridge ? up : 2.7), z - 0.05, 0.13, 0.13, 0, hex('8FA39C'));
      }
      done += l;
    }
  }

  // ---------------------------------------------------------------- the railway: viaducts, rails, piers and the stations in the open
  /** An outline pulled along a line. at(i, p) is where point p of the outline lies at section i. Going round it the outside is on the left. */
  pull(s, at, outline, from = 0, to = s.length - 1) {
    for (let i = from; i < to; i++) {
      const o = at(i, outline[0]);
      this.at(o[0], o[1]);
      for (let k = 0; k + 1 < outline.length; k++) {
        const [, , , col, light, kind = CONCRETE, soft] = outline[k];
        if (!col) continue;
        const a = at(i, outline[k]), b = at(i, outline[k + 1]), c = at(i + 1, outline[k + 1]), d = at(i + 1, outline[k]);
        const ex = b[0] - a[0], ey = b[1] - a[1], ez = b[2] - a[2], fx = d[0] - a[0], fy = d[1] - a[1], fz = d[2] - a[2];
        let nx = ey * fz - ez * fy, ny = ez * fx - ex * fz, nz = ex * fy - ey * fx, l = hypot(nx, ny, nz);
        if (l < 1e-6) continue;
        if (soft) { nx = fx; ny = fy; nz = 0; l = hypot(fx, fy) || 1; }  // a ceiling, lit by the floor and the lamps under it
        this.quad(...a, ...b, ...c, ...d, nx / l, ny / l, nz / l, col, light * 255, light * 255, kind, 0, s[i] * 0.25, 0, s[i + 1] * 0.25, hypot(ex, ey, ez) * 0.25);
      }
    }
  }

  /** Points of an outline given as [side, metres in from that side's edge, height]: 1 is the left edge, -1 the right. */
  edges(L, R, Z) {
    return (i, p) => {
      const l = L[i], r = R[i], w = hypot(l[0] - r[0], l[1] - r[1]) || 1, e = p[0] > 0 ? l : r, k = -p[0] * p[1] / w;
      return [e[0] + (l[0] - r[0]) * k, e[1] + (l[1] - r[1]) * k, p[2] === null ? this.g(e[0], e[1]) - 0.5 : Z[i] + p[2]];
    };
  }

  /** A stretch of viaduct: a hollow concrete beam with a low wall each side. Near the ground, a bank between two walls. Z is the top of the rails. */
  viaduct(lrt, L, R, Z) {
    [L, R, Z] = rounded(L, R, Z);
    const s = chain(L), at = this.edges(L, R, Z), wall = lrt ? [205, 201, 191] : [204, 198, 186], floor = [150, 147, 139], under = times(wall, 0.9);
    const top = lrt ? -0.34 : -0.55, rim = lrt ? 0.3 : 0.62, tip = top - 0.4, deep = lrt ? -1.8 : -2.6;
    for (let i = 0; i + 1 < s.length; i++) {
      const w = min(hypot(L[i][0] - R[i][0], L[i][1] - R[i][1]), hypot(L[i + 1][0] - R[i + 1][0], L[i + 1][1] - R[i + 1][1])), a = min(1, w * 0.2), b = min(1.8, w * 0.34);
      const low = min(Z[i] - this.g(...L[i]), Z[i + 1] - this.g(...L[i + 1])) < (lrt ? 2.9 : 3.8);
      const mid = [[1, 0.2, rim, wall, 0.8], [1, 0.2, top, floor, 0.85], [-1, 0.2, top, wall, 0.8], [-1, 0.2, rim, wall, 1]];
      this.pull(s, at, low
        ? [[1, 0, null, wall, 0.9], [1, 0, rim, wall, 1], ...mid, [-1, 0, rim, wall, 0.9], [-1, 0, null]]
        : [[1, b, deep, under, 0.55], [1, a, tip - 0.3, under, 0.45], [1, 0, tip, wall, 0.95], [1, 0, rim, wall, 1], ...mid, [-1, 0, rim, wall, 0.95], [-1, 0, tip, under, 0.45], [-1, a, tip - 0.3, under, 0.55], [-1, b, deep, under, 0.42], [1, b, deep]], i, i + 1);
    }
  }

  /** One track: two rails on their plinths and the covered power rail; or, for the LRT, two running strips and a guide beam. */
  rails(lrt, p) {
    p = rounded(p)[0];
    const n = p.length, s = chain(p), left = [];
    for (let i = 0; i < n; i++) {
      const a = p[max(0, i - 1)], b = p[min(n - 1, i + 1)], l = hypot(b[0] - a[0], b[1] - a[1]) || 1;
      left.push([-(b[1] - a[1]) / l, (b[0] - a[0]) / l]);
    }
    const at = (i, q) => [p[i][0] + left[i][0] * q[1], p[i][1] + left[i][1] * q[1], p[i][2] + q[2]];
    const bar = (o, half, z0, z1, side, top, kind) => this.pull(s, at, [[0, o + half, z0, side, 0.6, kind], [0, o + half, z1, top, 1, kind], [0, o - half, z1, side, 0.6, kind], [0, o - half, z0]]);
    if (lrt) {
      for (const o of [0.95, -0.95]) bar(o, 0.3, -0.34, 0, [150, 146, 136], [168, 164, 154], CONCRETE);
      bar(0, 0.1, -0.34, 0.14, [120, 118, 114], [186, 184, 178], METAL);
      return;
    }
    for (const o of [0.72, -0.72]) {
      bar(o, 0.3, -0.55, -0.17, [146, 142, 134], [164, 160, 151], CONCRETE);
      bar(o, 0.05, -0.17, 0, [112, 92, 78], [206, 204, 200], METAL);
    }
    bar(1.5, 0.09, -0.34, 0.1, [196, 184, 150], [214, 204, 172], CONCRETE);
  }

  /** What holds a viaduct up: an eight-sided column that widens under the beam. */
  pier(lrt, x, y, z, half, ang) {
    const g = this.g(x, y), top = z - (lrt ? 1.8 : 2.6), c = cos(ang), s = sin(ang), a = lrt ? 0.5 : 0.8, b = lrt ? 0.6 : 1.05, wide = min(half - (lrt ? 0.6 : 1.5), lrt ? 1.6 : 3.4), tall = top - g > 3.4 && wide > b;
    this.at(x, y);
    const ring = (u, v) => { const e = min(u, v) * 0.4; return [[u, e - v], [u, v - e], [u - e, v], [e - u, v], [-u, v - e], [-u, e - v], [e - u, -v], [u - e, -v]].map(([p, q]) => [x + p * c - q * s, y + p * s + q * c]); };
    const rows = [[g - 1, ring(a, b), 0.62], [tall ? top - (lrt ? 1.1 : 1.7) : top, ring(a, b), 0.8]];
    if (tall) rows.push([top + 0.05, ring(a, wide), 0.5]);
    for (let r = 0; r + 1 < rows.length; r++) for (let k = 0; k < 8; k++) {
      const [z0, p, l0] = rows[r], [z1, q, l1] = rows[r + 1], [ax, ay] = p[k], [bx, by] = p[(k + 1) % 8], l = hypot(bx - ax, by - ay) || 1;
      this.quad(ax, ay, z0, bx, by, z0, ...q[(k + 1) % 8], z1, ...q[k], z1, (by - ay) / l, (ax - bx) / l, 0, [203, 197, 186], l0 * 255, l1 * 255, CONCRETE, 0, 0, z0 * 0.25, l * 0.25, z1 * 0.25);
    }
  }

  /** A station in the open: its platforms, and one long curved roof over them and the tracks. plats: [which edges have gates, left edge, right edge]. */
  hall(lrt, hue, L, R, Z, plats) {
    const n = Z.length, s = chain(L), FLOOR = 1.1, lift = FLOOR + (lrt ? 3.3 : 4.5), wide = hypot(L[n >> 1][0] - R[n >> 1][0], L[n >> 1][1] - R[n >> 1][1]), rise = min(2.8, max(0.7, wide * 0.1)), M = 10;
    const colour = hex(['8FA9A6', 'A9614A', '7F96A8', 'DDD7C8', '7A9684', '9AA3A8'][floor(hue * 5.99)]), white = [238, 235, 226], pale = [214, 210, 200], curve = (t) => lift + rise * (1 - (2 * t - 1) ** 2);
    const over = (i, p) => [L[i][0] + (R[i][0] - L[i][0]) * p[1], L[i][1] + (R[i][1] - L[i][1]) * p[1], Z[i] + p[2]], steps = Array.from({ length: M + 1 }, (_, k) => k / M);
    this.pull(s, over, [[0, 0, curve(0), white, 0.95], ...steps.map((t, k) => [0, t, curve(t) + 0.32, k < M ? colour : white, k < M ? 1 : 0.95, k < M ? METAL : CONCRETE]), ...steps.map((_, k) => [0, 1 - k / M, curve(1 - k / M), k < M ? white : null, 1, CONCRETE, true])]);
    for (const [i, way] of [[0, 1], [n - 1, -1]]) {
      const f = i ? [L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1]] : [L[0][0] - L[1][0], L[0][1] - L[1][1]], l = hypot(...f) || 1;
      this.at(...L[i]);
      for (let k = 0; k < M; k++) {
        const a = over(i, [0, steps[k], curve(steps[k])]), b = over(i, [0, steps[k + 1], curve(steps[k + 1])]), c = [b[0], b[1], b[2] + 0.32], d = [a[0], a[1], a[2] + 0.32];
        this.quad(...(way > 0 ? [a, b, c, d] : [b, a, d, c]).flat(), f[0] / l, f[1] / l, 0, white, 245, 245, CONCRETE, 0, 0, 0, 1, 0.1);
      }
    }
    const roofAt = (i, x, y) => { const w = hypot(R[i][0] - L[i][0], R[i][1] - L[i][1]) || 1; return Z[i] + curve(min(1, max(0, ((x - L[i][0]) * (R[i][0] - L[i][0]) + (y - L[i][1]) * (R[i][1] - L[i][1])) / w / w))); };
    const props = [];
    for (const [gates, a, b] of plats) {
      const floor = [214, 206, 192], amber = [226, 178, 60], fence = (side) => [[side, 0, FLOOR + 1.25, white, 1], [side, 0.14, FLOOR + 1.25, white, 0.85]], at = this.edges(a, b, Z);
      const up = gates & 1 ? [[1, 0, FLOOR, white, 0.95], [1, 0.16, FLOOR, floor, 0.95], [1, 0.55, FLOOR, amber, 0.95], [1, 0.86, FLOOR, floor, 0.92]] : [...fence(1), [1, 0.14, FLOOR, floor, 0.92]];
      const down = gates & 2 ? [[-1, 0.86, FLOOR, amber, 0.95], [-1, 0.55, FLOOR, floor, 0.95], [-1, 0.16, FLOOR, white, 0.95], [-1, 0, FLOOR, white, 0.6]] : [[-1, 0.14, FLOOR, white, 0.85], [-1, 0.14, FLOOR + 1.25, white, 1], [-1, 0, FLOOR + 1.25, white, 0.95]];
      this.pull(s, at, [[1, 0, -1, white, 0.7], ...up, ...down, [-1, 0, -1, times(pale, 0.9), 0.45], [1, 0, -1]]);
      for (const [i, way] of [[0, 1], [n - 1, -1]]) {
        const p = [at(i, [1, 0, -1]), at(i, [-1, 0, -1]), at(i, [-1, 0, FLOOR + 1.2]), at(i, [1, 0, FLOOR + 1.2])], f = i ? [a[i][0] - a[i - 1][0], a[i][1] - a[i - 1][1]] : [a[0][0] - a[1][0], a[0][1] - a[1][1]], l = hypot(...f) || 1;
        this.quad(...(way > 0 ? p : [p[1], p[0], p[3], p[2]]).flat(), f[0] / l, f[1] / l, 0, white, 200, 240, CONCRETE, 0, 0, 0, 2, 0.6);
        this.quad(...(way > 0 ? [p[1], p[0], p[3], p[2]] : p).flat(), -f[0] / l, -f[1] / l, 0, white, 200, 240, CONCRETE, 0, 0, 0, 2, 0.6);
      }
      for (let i = 1; i < n - 1; i += 2) {
        const w = hypot(a[i][0] - b[i][0], a[i][1] - b[i][1]);
        for (const p of gates === 3 ? w > 11 ? [[1, w * 0.3, FLOOR], [-1, w * 0.3, FLOOR]] : [[1, w / 2, FLOOR]] : [[gates & 1 ? -1 : 1, 0.5, FLOOR]]) props.push([i, ...at(i, p), lrt ? 0.3 : 0.46]);
      }
    }
    for (let i = 1; i < n - 1; i += 2) {
      for (const t of [0.02, 0.98]) props.push([i, ...over(i, [0, t, 0]), 0.26]);
      // a rib under the roof, from side to side
      const fx = L[i + 1][0] - L[i - 1][0], fy = L[i + 1][1] - L[i - 1][1], l = hypot(fx, fy) || 1, ux = fx / l * 0.13, uy = fy / l * 0.13;
      this.at(...L[i]);
      for (let k = 0; k < M; k++) {
        const a = over(i, [0, steps[k], curve(steps[k])]), b = over(i, [0, steps[k + 1], curve(steps[k + 1])]), low = 0.34, q = (p, e, z) => [p[0] + ux * e, p[1] + uy * e, p[2] - z];
        this.quad(...q(a, -1, low), ...q(b, -1, low), ...q(b, -1, 0), ...q(a, -1, 0), -fx / l, -fy / l, 0, pale, 190, 190, CONCRETE, 0, 0, 0, 0.5, 0.1);
        this.quad(...q(b, 1, low), ...q(a, 1, low), ...q(a, 1, 0), ...q(b, 1, 0), fx / l, fy / l, 0, pale, 190, 190, CONCRETE, 0, 0, 0, 0.5, 0.1);
        this.quad(...q(b, -1, low), ...q(a, -1, low), ...q(a, 1, low), ...q(b, 1, low), fx / l, fy / l, 0, pale, 150, 150, CONCRETE, 0, 0, 0, 0.5, 0.1);
      }
    }
    for (const [i, x, y, z, w] of props) {
      this.at(x, y);
      this.post(x, y, z, roofAt(i, x, y), w, w, atan2(L[i + 1][1] - L[i][1], L[i + 1][0] - L[i][0]), white);
    }
  }

  /** Where the railway goes underground: a concrete box from the mouth until it's below the grass, dark inside. */
  mouth(L, R, Z) {
    const s = chain(L), at = this.edges(L, R, Z), wall = [196, 190, 179], dark = [6, 6, 7], top = 5.5, open = 4.75, side = 0.45, back = 14;
    this.pull(s, at, [[1, 0, null, wall, 0.85], [1, 0, top, wall, 1], [-1, 0, top, wall, 0.85], [-1, 0, null]]);
    // the way in: a frame round it, a few metres of dark walls, and then nothing to see
    const fx = L[1][0] - L[0][0], fy = L[1][1] - L[0][1], l = hypot(fx, fy) || 1, ux = fx / l, uy = fy / l;
    this.at(...L[0]);
    const P = (sd, inset, z, deep = 0) => { const p = at(0, [sd, inset, z]); return [p[0] + ux * deep, p[1] + uy * deep, p[2]]; };
    const face = (a, b, c, d, nx, ny, nz, col, light) => this.quad(...a, ...b, ...c, ...d, nx, ny, nz, col, light, light, CONCRETE, 0, 0, 0, 1, 1);
    const lx = -uy, ly = ux;
    face(P(1, -0.5, -1.6), P(1, side, -1.6), P(1, side, top + 0.9), P(1, -0.5, top + 0.9), -ux, -uy, 0, wall, 240);
    face(P(-1, side, -1.6), P(-1, -0.5, -1.6), P(-1, -0.5, top + 0.9), P(-1, side, top + 0.9), -ux, -uy, 0, wall, 240);
    face(P(1, side, open), P(-1, side, open), P(-1, side, top + 0.9), P(1, side, top + 0.9), -ux, -uy, 0, wall, 240);
    face(P(1, -0.5, top + 0.9), P(-1, -0.5, top + 0.9), P(-1, -0.5, top + 0.9, 0.8), P(1, -0.5, top + 0.9, 0.8), 0, 0, 1, wall, 250);
    face(P(-1, -0.5, -1.6, 0.8), P(1, -0.5, -1.6, 0.8), P(1, -0.5, top + 0.9, 0.8), P(-1, -0.5, top + 0.9, 0.8), ux, uy, 0, wall, 200);
    face(P(1, -0.5, -1.6, 0.8), P(1, -0.5, -1.6), P(1, -0.5, top + 0.9), P(1, -0.5, top + 0.9, 0.8), lx, ly, 0, wall, 220);
    face(P(-1, -0.5, -1.6), P(-1, -0.5, -1.6, 0.8), P(-1, -0.5, top + 0.9, 0.8), P(-1, -0.5, top + 0.9), -lx, -ly, 0, wall, 220);
    face(P(1, side, -0.6), P(1, side, -0.6, back), P(1, side, open, back), P(1, side, open), -lx, -ly, 0, [70, 68, 64], 110);
    face(P(-1, side, -0.6, back), P(-1, side, -0.6), P(-1, side, open), P(-1, side, open, back), lx, ly, 0, [70, 68, 64], 110);
    face(P(-1, side, open), P(1, side, open), P(1, side, open, back), P(-1, side, open, back), lx, ly, 0, [52, 50, 47], 80);
    face(P(1, side, -0.4), P(-1, side, -0.4), P(-1, side, -0.4, back), P(1, side, -0.4, back), 0, 0, 1, [60, 58, 54], 90);
    face(P(1, side, -0.6, back), P(-1, side, -0.6, back), P(-1, side, open, back), P(1, side, open, back), -ux, -uy, 0, dark, 0);
  }

  pillar(x, y, h, kind, ang, cap) {
    this.at(x, y);
    const g = this.g(x, y), col = kind === 0 ? [204, 199, 186] : hex(kind === 1 ? 'C9C3B6' : kind === 2 ? 'D1CBBF' : 'CDC7BA');
    if (kind === 0) { this.post(x, y, g - 0.4, g + h, 0.26, 0.26, 0, col); return; }
    const [across, along] = [[], [2.4, 1.4], [0.7, 0.7], [2.0, 1.5]][kind];
    this.post(x, y, g - 1, g + h - 0.7, along, across, ang, col);
    this.post(x, y, g + h - 0.9, g + h + 0.05, along * 1.2, min(cap * 0.9, across * 3.2), ang, col);
  }
}

// ------------------------------------------------------------------ roads, paths and paint
class Floor {
  constructor(ground, x0, y0) {
    this.m = new Mesh(false);
    this.x0 = x0; this.y0 = y0;
    this.ground = ground;
    this.g = (x, y) => ground.at(x + x0, y + y0);
    this.pave = []; this.road = []; this.mark = [];
  }

  dot(x, y, col, kind) {
    const e = 5, nx = (this.g(x - e, y) - this.g(x + e, y)) / (2 * e), ny = (this.g(x, y - e) - this.g(x, y + e)) / (2 * e), l = hypot(nx, ny, 1);
    return this.m.v(x, y, this.g(x, y) + LIFT, nx / l, ny / l, 1 / l, col, kind * 16);
  }

  /** A strip along a line, left metres to its left and right metres to its right, following every fold of the ground. */
  ribbon(list, p, left, right, kind, ends = 0, col = [128, 128, 128]) {
    const n = p.length / 3, o = offsets(p), wide = left + right > 3.2, cut = [];
    let last = -1;
    const row = (x, y, ox, oy) => {
      const a = this.dot(x + ox * left, y + oy * left, col, kind), b = wide ? this.dot(x + ox * (left - right) / 2, y + oy * (left - right) / 2, col, kind) : -1, c = this.dot(x - ox * right, y - oy * right, col, kind);
      if (last >= 0) {
        if (wide) {
          this.m.tri(last, last + 1, a, list); this.m.tri(last + 1, b, a, list);
          this.m.tri(last + 1, last + 2, b, list); this.m.tri(last + 2, c, b, list);
        } else { this.m.tri(last, last + 1, a, list); this.m.tri(last + 1, c, a, list); }
      }
      last = a;
    };
    for (let i = 0; i + 1 < n; i++) {
      const x = p[i * 3], y = p[i * 3 + 1], dx = p[i * 3 + 3] - x, dy = p[i * 3 + 4] - y, l = hypot(dx, dy);
      if (!i) row(x, y, o[0], o[1]);
      // the ground folds along 50 m lines and their diagonals
      cut.length = 0;
      const X = (x + this.x0) / 50, Y = (y + this.y0) / 50;
      for (const [a, d] of [[X, dx / 50], [Y, dy / 50], [X - Y, (dx - dy) / 50]]) {
        if (abs(d) > 1e-6) for (let k = ceil(min(a, a + d) + 1e-4); k < max(a, a + d) - 1e-4; k++) cut.push((k - a) / d);
      }
      for (let k = 1, q = ceil(l / 14); k < q; k++) cut.push(k / q);
      cut.sort((a, b) => a - b);
      for (const t of cut) row(x + dx * t, y + dy * t, o[i * 2] + (o[i * 2 + 2] - o[i * 2]) * t, o[i * 2 + 1] + (o[i * 2 + 3] - o[i * 2 + 1]) * t);
      row(x + dx, y + dy, o[i * 2 + 2], o[i * 2 + 3]);
    }
    if (ends) {
      this.cap(list, p[0], p[1], atan2(p[1] - p[4], p[0] - p[3]), ends, kind, col);
      this.cap(list, p[n * 3 - 3], p[n * 3 - 2], atan2(p[n * 3 - 2] - p[n * 3 - 5], p[n * 3 - 3] - p[n * 3 - 6]), ends, kind, col);
    }
  }

  cap(list, x, y, a, r, kind, col) {
    const c = this.dot(x, y, col, kind), n = r > 1.8 ? 6 : 4;
    let last = this.dot(x + cos(a - PI / 2) * r, y + sin(a - PI / 2) * r, col, kind);
    for (let k = 1; k <= n; k++) {
      const q = this.dot(x + cos(a - PI / 2 + k * PI / n) * r, y + sin(a - PI / 2 + k * PI / n) * r, col, kind);
      this.m.tri(c, last, q, list);
      last = q;
    }
  }

  stripe(ax, ay, bx, by, w, kind) {
    const l = hypot(bx - ax, by - ay) || 1, nx = -(by - ay) / l * w / 2, ny = (bx - ax) / l * w / 2, c = [255, 255, 255];
    const i = this.dot(ax - nx, ay - ny, c, kind);
    this.dot(bx - nx, by - ny, c, kind); this.dot(bx + nx, by + ny, c, kind); this.dot(ax + nx, ay + ny, c, kind);
    this.m.tri(i, i + 1, i + 2, this.mark); this.m.tri(i, i + 2, i + 3, this.mark);
  }

  line(p, off, from, to, w, kind, on = 7, gap = 0) {
    const q = shifted(p, off), s = lengths(q), L = s[s.length - 1], full = lengths(p).at(-1), k = L / full;
    if (L < 4) return;
    for (let a = 0; a < L; a += on + gap) {
      const b = min(L, a + on), m = (a + b) / 2 / k;
      if (m < from || m > full - to) continue;
      const [x, y] = along(q, s, a), [u, v] = along(q, s, b);
      this.stripe(x, y, u, v, w, kind);
    }
  }

  /** Lane lines, edge lines and centre lines for one piece of road. */
  paint(p, r) {
    const { w, lanes: n, rank, oneWay, trimA: a, trimB: b } = r, main = rank >= 5;
    if (oneWay) {
      const edge = main ? 0.45 : 0.15, lw = (w - 2 * edge) / n;
      for (let k = 1; k < n; k++) this.line(p, w / 2 - edge - k * lw, a, b, 0.13, WHITE, 3, 6);
    } else if (n >= 2) {
      this.line(p, 0, a, b, 0.13, WHITE, n >= 4 ? 7 : 3, n >= 4 ? 0 : 3);
      for (const side of [-1, 1]) for (let k = 1; k < floor(n / 2); k++) this.line(p, side * k * w / n, a, b, 0.13, WHITE, 3, 6);
    }
    if (rank >= 4) {
      this.line(p, w / 2 - 0.28, a, b, 0.1, YELLOW);
      this.line(p, w / 2 - 0.48, a, b, 0.1, YELLOW);
      this.line(p, 0.28 - w / 2, a, b, 0.1, oneWay ? WHITE : YELLOW);
    }
  }

  crossing(x, y, ang, half, flags) {
    const dx = cos(ang), dy = sin(ang), nx = -dy, ny = dx, hw = half - 0.3, oneWay = flags & 2, back = flags & 4;
    if (flags & 1) {
      for (let o = 0.3 - hw; o < hw; o++) this.stripe(x + nx * o - dx * 1.6, y + ny * o - dy * 1.6, x + nx * o + dx * 1.6, y + ny * o + dy * 1.6, 0.5, WHITE);
      return;
    }
    for (const off of [-1.9, 1.9]) for (let o = -hw; o < hw; o += 0.9) this.stripe(x + dx * off + nx * o, y + dy * off + ny * o, x + dx * off + nx * (o + 0.5), y + dy * off + ny * (o + 0.5), 0.16, WHITE);
    for (const s of oneWay ? [back ? 1 : -1] : [-1, 1]) {
      const [a, b] = oneWay ? [-hw, hw] : s < 0 ? [0.15, hw] : [-hw, -0.15];
      this.stripe(x + dx * s * 3.4 + nx * a, y + dy * s * 3.4 + ny * a, x + dx * s * 3.4 + nx * b, y + dy * s * 3.4 + ny * b, 0.32, WHITE);
    }
  }

  /** The yellow box where the bus should stop, with BUS STOP in letters stretched for drivers to read. */
  busStop(x, y, ang, half) {
    const ux = cos(ang), uy = sin(ang), lx = -uy, ly = ux, cx = x + lx * (half - 1.75), cy = y + ly * (half - 1.75), at = (f, s) => [cx + ux * f + lx * s, cy + uy * f + ly * s];
    for (const [a, b] of [[at(-11, -1.45), at(7, -1.45)], [at(-11, 1.45), at(7, 1.45)], [at(-11, -1.45), at(-11, 1.45)], [at(7, -1.45), at(7, 1.45)]]) this.stripe(...a, ...b, 0.16, YELLOW);
    const FONT = { B: '110101110101110', U: '101101101101111', S: '111100111001111', T: '111010010010010', O: '111101101101111', P: '111101111100100' };
    for (const [word, f] of [['BUS', 1.2], ['STOP', -5.2]]) {
      const lw = 2.3 / (word.length * 4 - 1);
      for (let k = 0; k < word.length; k++) for (let q = 0; q < 15; q++) {
        if (FONT[word[k]][q] === '0') continue;
        const s = 1.15 - (k * 4 + q % 3 + 0.5) * lw, v = f + (4 - floor(q / 3)) * 0.62;
        this.stripe(...at(v, s), ...at(v + 0.63, s), lw * 1.02, YELLOW);
      }
    }
  }

  area(col, r) {
    const { flat, tris } = fill([r]), first = this.m.n;
    for (let i = 0; i < flat.length; i += 2) this.dot(flat[i], flat[i + 1], col, AREA);
    for (let i = 0; i < tris.length; i += 3) this.m.tri(first + tris[i], first + tris[i + 1], first + tris[i + 2], this.pave);
  }

  done(moved) {
    this.m.idx = new Uint32Array([...this.pave, ...this.road, ...this.mark]);
    this.m.m = this.m.idx.length;
    const out = this.m.done(moved);
    if (out) out.counts = [this.pave.length, this.road.length, this.mark.length];
    return out;
  }
}

// ------------------------------------------------------------------ geometry helpers
function fill(rings) {
  const flat = [], holes = [];
  for (const [k, r] of rings.entries()) { if (k) holes.push(flat.length / 2); for (const v of r) flat.push(v); }
  const tris = earcut(flat, holes, 2);
  let area = 0;
  for (let i = 0; i < tris.length; i += 3) {
    const a = tris[i] * 2, b = tris[i + 1] * 2, c = tris[i + 2] * 2, t = (flat[b] - flat[a]) * (flat[c + 1] - flat[a + 1]) - (flat[b + 1] - flat[a + 1]) * (flat[c] - flat[a]);
    area += abs(t) / 2;
    if (t < 0) { const q = tris[i + 1]; tris[i + 1] = tris[i + 2]; tris[i + 2] = q; }
  }
  return { flat, tris, area };
}

function reversed(r) {
  const q = [];
  for (let i = r.length - 2; i >= 0; i -= 2) q.push(r[i], r[i + 1]);
  return q;
}

/** The ring moved d metres inwards (for one that runs anticlockwise). */
function inset(r, d) {
  const n = r.length, q = new Array(n);
  for (let i = 0; i < n; i += 2) {
    const px = r[(i + n - 2) % n], py = r[(i + n - 1) % n], x = r[i], y = r[i + 1], nx = r[(i + 2) % n], ny = r[(i + 3) % n];
    const a = hypot(x - px, y - py) || 1, b = hypot(nx - x, ny - y) || 1, ax = -(y - py) / a, ay = (x - px) / a, bx = -(ny - y) / b, by = (nx - x) / b, k = d / max(0.3, 1 + ax * bx + ay * by);
    q[i] = x + (ax + bx) * k;
    q[i + 1] = y + (ay + by) * k;
  }
  return q;
}

export function inside(x, y, r) {
  let hit = false;
  for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) if (r[i + 1] > y !== r[j + 1] > y && x < (r[j] - r[i]) * (y - r[i + 1]) / (r[j + 1] - r[i + 1]) + r[i]) hit = !hit;
  return hit;
}

/** For every point of a line (x, y, z), the way to its left, stretched at bends so that both sides stay parallel. */
function offsets(p) {
  const n = p.length / 3, o = new Array(n * 2);
  let ax = 0, ay = 0;
  for (let i = 0; i < n; i++) {
    let bx = 0, by = 0;
    if (i + 1 < n) { const dx = p[i * 3 + 3] - p[i * 3], dy = p[i * 3 + 4] - p[i * 3 + 1], l = hypot(dx, dy) || 1; bx = -dy / l; by = dx / l; }
    if (!i) { ax = bx; ay = by; }
    if (i + 1 === n) { bx = ax; by = ay; }
    const k = 1 / max(0.6, 1 + ax * bx + ay * by);
    o[i * 2] = (ax + bx) * k; o[i * 2 + 1] = (ay + by) * k;
    ax = bx; ay = by;
  }
  return o;
}

function shifted(p, off) {
  const o = offsets(p), q = [];
  for (let i = 0; i < p.length / 3; i++) q.push(p[i * 3] + o[i * 2] * off, p[i * 3 + 1] + o[i * 2 + 1] * off, p[i * 3 + 2]);
  return q;
}

function lengths(p) {
  const s = [0];
  for (let i = 3; i < p.length; i += 3) s.push(s.at(-1) + hypot(p[i] - p[i - 3], p[i + 1] - p[i - 2]));
  return s;
}

function along(p, s, d) {
  let i = 0;
  while (i + 2 < s.length && s[i + 1] < d) i++;
  const t = min(1, max(0, (d - s[i]) / max(1e-6, s[i + 1] - s[i]))), k = i * 3;
  return [p[k] + (p[k + 3] - p[k]) * t, p[k + 1] + (p[k + 4] - p[k + 1]) * t, p[k + 2] + (p[k + 5] - p[k + 2]) * t];
}

/** How far along each point of a line is. */
function chain(p) {
  const s = [0];
  for (let i = 1; i < p.length; i++) s.push(s[i - 1] + hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  return s;
}

/** Lines that run side by side, with a point added on the curve halfway along each stretch where the first of them bends. */
function rounded(...lines) {
  const p = lines[0], n = p.length, out = lines.map((q) => [q[0]]);
  const turn = (a, b, c) => abs(((atan2(c[1] - b[1], c[0] - b[0]) - atan2(b[1] - a[1], b[0] - a[0])) + 3 * PI) % (2 * PI) - PI);
  const half = (a, b, c, d) => (b + c) * 0.5625 - (a + d) * 0.0625;
  for (let i = 0; i + 1 < n; i++) {
    const a = max(0, i - 1), d = min(n - 1, i + 2), bent = max(i ? turn(p[a], p[i], p[i + 1]) : 0, d > i + 1 ? turn(p[i], p[i + 1], p[d]) : 0) > 0.014 && i && d > i + 1;
    lines.forEach((q, k) => {
      if (bent) out[k].push(typeof q[0] === 'number' ? half(q[a], q[i], q[i + 1], q[d]) : q[i].map((_, c) => half(q[a][c], q[i][c], q[i + 1][c], q[d][c])));
      out[k].push(q[i + 1]);
    });
  }
  return out;
}

/** Points at most so many metres apart: x, y, z and the way to the left. */
function resample(p, step) {
  const o = offsets(p), out = [], n = p.length / 3;
  for (let i = 0; i + 1 < n; i++) {
    const l = hypot(p[i * 3 + 3] - p[i * 3], p[i * 3 + 4] - p[i * 3 + 1]), q = max(1, ceil(l / step));
    for (let k = i ? 1 : 0; k <= q; k++) {
      const t = k / q;
      out.push(...[0, 1, 2].map((c) => p[i * 3 + c] + (p[i * 3 + 3 + c] - p[i * 3 + c]) * t), o[i * 2] + (o[i * 2 + 2] - o[i * 2]) * t, o[i * 2 + 1] + (o[i * 2 + 3] - o[i * 2 + 1]) * t);
    }
  }
  return out;
}

/** Which things lie near which 50 m square: item numbers in one list, and where each square's share starts. */
function index(boxes) {
  const count = new Uint32Array(1601), at = (v) => min(39, max(0, floor((v + 500) / 50)));
  const each = (fn) => { for (let i = 0; i < boxes.length; i++) { const [x0, y0, x1, y1] = boxes[i]; for (let y = at(y0); y <= at(y1); y++) for (let x = at(x0); x <= at(x1); x++) fn(y * 40 + x, i); } };
  each((c) => count[c + 1]++);
  for (let i = 0; i < 1600; i++) count[i + 1] += count[i];
  const next = count.slice(), list = new Uint32Array(count[1600]);
  each((c, i) => { list[next[c]++] = i; });
  return { count, list };
}

const boundsOf = (p, step, pad = 0) => {
  let a = 1e9, b = 1e9, c = -1e9, d = -1e9;
  for (let i = 0; i < p.length; i += step) { a = min(a, p[i]); c = max(c, p[i]); b = min(b, p[i + 1]); d = max(d, p[i + 1]); }
  return [a - pad, b - pad, c + pad, d + pad];
};

// ------------------------------------------------------------------ reading a square
export function build(buffer, ground, x0, y0) {
  const b = unzlibSync(new Uint8Array(buffer)), v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  let at = 4;
  const u8 = () => b[at++], i8 = () => v.getInt8(at++), u16 = () => (at += 2, v.getUint16(at - 2, true)), i16 = () => (at += 2, v.getInt16(at - 2, true)), u32 = () => (at += 4, v.getUint32(at - 4, true));
  const rgb = () => [u8(), u8(), u8()], pts = (n) => { const p = new Array(n * 2); for (let i = 0; i < n * 2; i++) p[i] = i16() / 10; return p; }, turn = () => i8() / 127 * PI;
  const line = (n, high) => { const p = new Array(n * 3); for (let i = 0; i < n; i++) { p[i * 3] = i16() / 10; p[i * 3 + 1] = i16() / 10; p[i * 3 + 2] = high ? i16() / 100 : 0; } return p; };
  const [nBuild, nRoad, nPath, nDeck, nPost, nArea, nCross, nStop, nLight, nName] = Array.from({ length: 10 }, u16), nTree = u32();
  const names = ['', ...(nName ? new TextDecoder().decode(b.subarray(at, at + nName)).split('\n') : [])];
  at += nName;
  const city = new City(ground, x0, y0), road = new Floor(ground, x0, y0), g = city.g, moved = [];

  // buildings, and their outlines for bumping into
  const outline = [], blocks = [], tall = [], foot = [];
  for (let k = 0; k < nBuild; k++) {
    const q = { layer: u8(), flags: u8(), rnd: u8() / 255, shade: u8() / 255, ang: turn(), h: u16() / 10, z0: u16() / 10, g: i16() / 20, g0: i16() / 20, col: rgb(), roof: rgb(), tops: [] };
    if (q.flags & HDB) { q.acc = rgb(); q.acc2 = rgb(); q.bits = u16(); const n = u8(); q.core = n ? pts(n) : null; }
    if (q.flags & NUMBER) { const n = u8(); q.text = String.fromCharCode(...b.subarray(at, at += n)); }
    if (q.flags & (HIP | GABLE)) q.corners = pts(4);
    if (q.flags & BOXES) for (let n = u8(); n > 0; n--) q.tops.push([i16() / 10, i16() / 10, u8() / 5, u8() / 5, u8() / 10]);
    q.rings = Array.from({ length: u8() }, () => pts(u8()));
    city.building(q);
    if (q.flags & SOLID && q.z0 <= 0.5) {
      blocks.push(outline.length / 2, q.rings[0].length / 2);
      tall.push(q.g + q.h);
      foot.push(boundsOf(q.rings[0], 2));
      for (const c of q.rings[0]) outline.push(c);
    }
  }
  const blockGrid = index(foot);
  const hitsBlock = (x, y) => {
    const c = min(39, max(0, floor((y + 500) / 50))) * 40 + min(39, max(0, floor((x + 500) / 50)));
    for (let i = blockGrid.count[c]; i < blockGrid.count[c + 1]; i++) { const k = blockGrid.list[i]; if (inside(x, y, outline.slice(blocks[k * 2] * 2, (blocks[k * 2] + blocks[k * 2 + 1]) * 2))) return true; }
    return false;
  };

  // roads
  const lamps = [], line3 = [], edges = [], segs = [], segBox = [];
  const roads = [];
  for (let k = 0; k < nRoad; k++) {
    const r = { rank: u8(), flags: u8(), lanes: u8(), w: u8() / 10, name: u8(), trimA: u8() / 10, trimB: u8() / 10, a: u32(), b: u32() };
    r.p = line(u8(), true);
    r.oneWay = !!(r.flags & 1);
    r.hidden = !!(r.flags & 4);
    roads.push(r);
  }
  for (const r of roads) {
    const { p, w, rank } = r, n = p.length / 3, s = lengths(p), L = s[n - 1];
    edges.push(line3.length / 3, n, r.a, r.b, rank, r.flags, r.lanes, w * 10, r.name, round(L * 100));
    for (let i = 0; i + 1 < n; i++) { segs.push((edges.length / 10 - 1) * 256 + i); segBox.push(boundsOf(p.slice(i * 3, i * 3 + 6), 3, w / 2 + 1)); }
    for (const c of p) line3.push(c);
    if (r.hidden) continue;
    // the parts on the ground are painted on it; the parts on a bridge already have their deck
    for (let i = 0; i + 1 < n;) {
      const up = max(p[i * 3 + 2], p[i * 3 + 5]) > 0.28;
      let j = i + 1;
      while (j + 1 < n && max(p[j * 3 + 2], p[j * 3 + 5]) > 0.28 === up) j++;
      const q = p.slice(i * 3, (j + 1) * 3);
      if (up) {
        if (rank >= 5 && r.lanes > 1) {
          const lw = (w - 0.9) / r.lanes, sq = lengths(q), Lq = sq.at(-1);
          for (let l = 1; l < r.lanes; l++) {
            const o = shifted(q, w / 2 - 0.45 - l * lw), so = lengths(o), f = so.at(-1) / Lq;
            for (let d = 2; d < Lq - 3; d += 9) {
              const A = along(o, so, d * f), B = along(o, so, (d + 3) * f), e = hypot(B[0] - A[0], B[1] - A[1]) || 1, nx = -(B[1] - A[1]) / e * 0.065, ny = (B[0] - A[0]) / e * 0.065, za = g(A[0], A[1]) + A[2] + 0.03, zb = g(B[0], B[1]) + B[2] + 0.03;
              city.at(A[0], A[1]);
              city.quad(A[0] - nx, A[1] - ny, za, B[0] - nx, B[1] - ny, zb, B[0] + nx, B[1] + ny, zb, A[0] + nx, A[1] + ny, za, 0, 0, 1, [237, 235, 224], 255, 255, MARK, 0, 0, 0, 0, 0);
            }
          }
        }
      } else {
        r.low = true;
        if (rank >= 3 && rank <= 7) {
          road.ribbon(road.pave, q, w / 2 + (r.oneWay ? 2.3 : 2.1), r.oneWay ? 0 : w / 2 + 2.1, PAVING, r.oneWay ? 0 : w / 2 + 2.1);
        }
        (r.q ??= []).push(q);
        if (rank >= 3) road.paint(q, { ...r, trimA: i ? 0 : r.trimA, trimB: j + 1 < n ? 0 : r.trimB });
      }
      i = j;
    }
    if (rank >= 3 && L >= 18) {
      const gap = rank >= 5 ? 34 : 38;
      for (let d = gap / 2; d < L; d += gap) {
        let i = 0;
        while (i + 2 < n && s[i + 1] < d) i++;
        const [x, y, z] = along(p, s, d), e = hypot(p[i * 3 + 3] - p[i * 3], p[i * 3 + 4] - p[i * 3 + 1]) || 1, lx = -(p[i * 3 + 4] - p[i * 3 + 1]) / e, ly = (p[i * 3 + 3] - p[i * 3]) / e, X = x + lx * (w / 2 + 0.7), Y = y + ly * (w / 2 + 0.7);
        lamps.push(X, Y, g(X, Y) + z + 0.05, atan2(-ly, -lx));
      }
    }
  }
  // Every path, for riding and walking on: where each stretch starts and ends (x, y and height), half its width and its kind.
  // keep is the same with the paths of the squares next door, where they run on into this one: nothing with a trunk or a post may stand there.
  const ways = [], wayBox = [], keep = [], keepBox = [], spare = (kind, half, p) => { for (let i = 0; i + 5 < p.length; i += 3) { keep.push(p[i], p[i + 1], p[i + 2], p[i + 3], p[i + 4], p[i + 5], half, kind); keepBox.push(boundsOf(p.slice(i, i + 6), 3, max(half + 0.6, 2.4))); } };
  const way = (kind, half, p) => { spare(kind, half, p); for (let i = 0; i + 5 < p.length; i += 3) { ways.push(p[i], p[i + 1], p[i + 2], p[i + 3], p[i + 4], p[i + 5], half, kind); wayBox.push(boundsOf(p.slice(i, i + 6), 3, half + 0.6)); } };
  for (let k = 0; k < nPath; k++) {
    const kind = u8(), w = u8() / 10, p = line(u8());
    if (kind > 4) {  // from next door: 5 a footpath, 6 a cycling path, 7 a footbridge
      if (kind === 7) for (let i = 2; i < p.length; i += 3) p[i] = 5;
      spare(kind === 7 ? BRIDGE : kind - 5, w / 2, p);
      continue;
    }
    if (kind !== 2) way(kind, w / 2, p);
    if (kind === 2) { road.ribbon(road.pave, p, w / 2 + 0.9, w / 2 + 0.9, CEMENT); road.ribbon(road.pave, p, w / 2 - 0.3, w / 2 - 0.3, DRAIN); }
    else if (kind === 3) road.ribbon(road.road, p, w / 2, w / 2, ASPHALT, w / 2);
    else road.ribbon(road.pave, p, w / 2, w / 2, kind ? CYCLE : PAVING, w / 2);
  }
  for (const r of roads) if (r.q && r.rank >= 3 && r.rank <= 7) for (const q of r.q) road.ribbon(road.pave, q, r.w / 2 + 0.2, r.oneWay ? r.w / 2 : r.w / 2 + 0.2, KERB, r.w / 2 + 0.2);
  for (const r of roads) if (r.q) for (const q of r.q) road.ribbon(road.road, q, r.w / 2, r.w / 2, ASPHALT, r.w / 2);

  const deckLine = [], decks = [], deckBox = [];
  for (let k = 0; k < nDeck; k++) {
    const kind = u8(), w = u8() / 10, p = line(u8(), true);
    if (kind === 4) {
      const m = p.length > 3 ? floor((p[0] + x0) / 500) * 7 + floor((p[1] + y0) / 500) * 13 : 0;
      city.canopy(w, p, 0, hex(['E8E3D7', 'DAD6CC', 'C9D6CD', 'E3D3C1', 'C7D3DA'][(m % 5 + 5) % 5]), false);
      continue;
    }
    city.deck(kind, w, p);
    if (kind === 1 || kind === 5) way(BRIDGE, w / 2 - 0.22, p);
    if (kind === 3) continue;
    for (let i = 0; i + 5 < p.length; i += 3) {
      const lo = min(p[i + 2], p[i + 5]), hi = max(p[i + 2], p[i + 5]);
      if ((hi > 3.2 || kind > 5) && lo < 8.4) {
        deckBox.push(boundsOf(p.slice(i, i + 6), 3, w / 2 + 6));
        decks.push(p[i], p[i + 1], p[i + 3], p[i + 4], w / 2, lo - (kind > 5 ? deckThick(lo) : kind === 0 ? 1.5 : kind === 2 ? 1.7 : 0.6));
      }
    }
  }
  // room says how close to the middle of a path is too close, and low how high a path may be before it doesn't matter.
  const keepGrid = index(keepBox), onPath = (x, y, room, low = 2.5) => {
    const c = min(39, max(0, floor((y + 500) / 50))) * 40 + min(39, max(0, floor((x + 500) / 50)));
    for (let i = keepGrid.count[c]; i < keepGrid.count[c + 1]; i++) {
      const q = keepGrid.list[i] * 8, ax = keep[q], ay = keep[q + 1], dx = keep[q + 3] - ax, dy = keep[q + 4] - ay, t = min(1, max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      if (hypot(x - ax - dx * t, y - ay - dy * t) < room(keep[q + 6], keep[q + 7]) && keep[q + 2] + (keep[q + 5] - keep[q + 2]) * t < low) return true;
    }
    return false;
  };
  const piers = [], stands = (x, y, wide, top) => { if (onPath(x, y, (half, kind) => (kind === 3 ? 0 : wide + 0.9))) return false; piers.push(x, y, wide, top); return true; };
  for (let k = 0; k < nPost; k++) { const x = i16() / 10, y = i16() / 10, h = u16() / 10, kind = u8(), ang = turn(), cap = u8() / 5; if (!kind || stands(x, y, [0, 1.05, 0.38, 0.9][kind], g(x, y) + h)) city.pillar(x, y, h, kind, ang, cap); }
  for (let k = 0; k < nArea; k++) { const col = rgb(); road.area(col, pts(u8())); }
  for (let k = 0; k < nCross; k++) { const x = i16() / 10, y = i16() / 10, ang = turn(); road.crossing(x, y, ang, u8() / 10, u8()); }

  const stops = [], shelters = [], poles = [], lights = [];
  for (let k = 0; k < nStop; k++) {
    const x = i16() / 10, y = i16() / 10, ang = turn(), half = u8() / 10, roofed = u8(), code = String.fromCharCode(...b.subarray(at, at += 5)).trim(), n = u8(), name = new TextDecoder().decode(b.subarray(at, at += n));
    const dx = cos(ang), dy = sin(ang), lx = -dy, ly = dx;
    stops.push({ code, name, x: x + x0, y: y + y0, dx, dy, half });
    road.busStop(x, y, ang, half);
    const sx = x + lx * (half + 2.3), sy = y + ly * (half + 2.3), px = x + lx * (half + 0.55) + dx * 4.5, py = y + ly * (half + 0.55) + dy * 4.5;
    if (roofed && !hitsBlock(sx, sy)) shelters.push(sx - dx * 2, sy - dy * 2, g(sx, sy) + 0.06, atan2(-ly, -lx));
    poles.push(px, py, g(px, py) + 0.05, ang + PI);
  }
  for (let k = 0; k < nLight; k++) {
    const x = i16() / 10, y = i16() / 10, ang = turn(), half = u8() / 10, px = x - sin(ang) * (half + 0.6), py = y + cos(ang) * (half + 0.6);
    lights.push(x, y, ang, half, px, py, g(px, py) + 0.05);
  }

  // trees, already sorted by kind. The few that would stand on a path, or grow up through a footbridge, are left out.
  const trees = new Float32Array(nTree * 5), kinds = new Uint32Array(19), k0 = at, k1 = at + nTree, k2 = k1 + nTree, k3 = k2 + nTree, k4 = k3 + nTree * 2;
  let stand = 0;
  for (let i = 0; i < nTree; i++) {
    const x = v.getUint16(k3 + i * 2, true) / 64, y = v.getUint16(k4 + i * 2, true) / 64;
    if (onPath(x, y, (half) => half + 0.3, b[k0 + i] < 14 ? 9 : 2.5)) continue;
    kinds[b[k0 + i] + 1]++;
    trees.set([x, y, g(x, y) - 0.05, b[k1 + i] / 256 * PI * 2, b[k2 + i] / 100], stand++ * 5);
  }
  for (let i = 0; i < 18; i++) kinds[i + 1] += kinds[i];

  // the railway, where it crosses this square in the open
  at = k4 + nTree * 2;
  if (at < b.length) {
    let [nBeam, nTrack, nPier, nHall, nBox] = Array.from({ length: 5 }, u16);
    const xy = () => [i16() / 20, i16() / 20];
    for (; nBeam > 0; nBeam--) {
      const lrt = u8() & 1, n = u8(), L = [], R = [], Z = [];
      for (let i = 0; i < n; i++) { L.push(xy()); R.push(xy()); Z.push(i16() / 100); }
      city.viaduct(lrt, L, R, Z);
      for (let i = 0; i + 1 < n; i++) {
        const x = (L[i][0] + R[i][0]) / 2, y = (L[i][1] + R[i][1]) / 2, X = (L[i + 1][0] + R[i + 1][0]) / 2, Y = (L[i + 1][1] + R[i + 1][1]) / 2, half = hypot(L[i][0] - R[i][0], L[i][1] - R[i][1]) / 2, under = min(Z[i] - g(x, y), Z[i + 1] - g(X, Y)) - (lrt ? 1.8 : 2.6);
        if (under < 1.6 || under > 6.8) continue;
        deckBox.push(boundsOf([x, y, X, Y], 2, half + 6));
        decks.push(x, y, X, Y, half, under);
      }
    }
    for (; nTrack > 0; nTrack--) { const lrt = u8() & 1, n = u8(); city.rails(lrt, Array.from({ length: n }, () => [...xy(), i16() / 100])); }
    for (; nPier > 0; nPier--) { const lrt = u8() & 1, half = u8() / 10, ang = turn(), [x, y] = xy(), z = i16() / 100; if (stands(x, y, lrt ? 0.55 : 0.95, z - (lrt ? 1.8 : 2.6))) city.pier(lrt, x, y, z, half, ang); }
    for (; nHall > 0; nHall--) {
      const lrt = u8() & 1, n = u8(), m = u8(), hue = u8() / 255, plats = Array.from({ length: m }, () => [u8(), [], []]), L = [], R = [], Z = [];
      for (let i = 0; i < n; i++) { L.push(xy()); R.push(xy()); Z.push(i16() / 100); for (const p of plats) { p[1].push(xy()); p[2].push(xy()); } }
      city.hall(lrt, hue, L, R, Z, plats);
    }
    for (; nBox > 0; nBox--) {
      const n = (u8(), u8()), L = [], R = [], Z = [];
      for (let i = 0; i < n; i++) { L.push(xy()); R.push(xy()); Z.push(i16() / 100); }
      city.mouth(L, R, Z);
    }
  }

  const pack = (T, a) => { const t = new T(a); moved.push(t.buffer); return t; }, packGrid = (q) => (moved.push(q.count.buffer, q.list.buffer), q);
  const lit = lamps.filter((_, i) => { const k = i - i % 4; return !onPath(lamps[k], lamps[k + 1], (half, kind) => (kind === 1 ? half + 0.1 : kind === 3 ? 0 : 0.45)); });
  moved.push(trees.buffer, kinds.buffer);
  return [{
    parts: city.parts.map((m) => m.done(moved)), letters: city.letters.done(moved), floor: road.done(moved), names, stops, trees, kinds,
    outline: pack(Float32Array, outline), blocks: pack(Uint32Array, blocks), tall: pack(Float32Array, tall), blockGrid: packGrid(blockGrid),
    line: pack(Float32Array, line3), edges: pack(Uint32Array, edges), segs: pack(Uint32Array, segs), segGrid: packGrid(index(segBox)),
    decks: pack(Float32Array, decks), deckGrid: packGrid(index(deckBox)), ways: pack(Float32Array, ways), wayGrid: packGrid(index(wayBox)),
    lamps: pack(Float32Array, lit), piers: pack(Float32Array, piers), shelters: pack(Float32Array, shelters), poles: pack(Float32Array, poles), lights: pack(Float32Array, lights),
  }, moved];
}

if (typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope) {
  let ground;
  self.onmessage = async ({ data }) => {
    if (data.heights) { ground = new Ground(data.head, data.heights); return; }
    try {
      const r = await fetch(data.url);
      if (!r.ok) throw new Error(`${r.status} ${data.url}`);
      const [out, moved] = build(await r.arrayBuffer(), ground, data.x, data.y);
      self.postMessage({ key: data.key, out }, moved);
    } catch (e) {
      self.postMessage({ key: data.key, error: String(e) });
    }
  };
}
