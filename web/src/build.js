// Builds things out of flat pieces, straight into one mesh: tunnels, stations, signs and the simple trains far away.
// Corners are map metres from an origin (x east, y north, z up), anticlockwise as seen from outside.
import { geometry } from './assets.js';

const { hypot, cos, sin, PI } = Math;
/** Roughness, metal, glow and kind, as in assets.js. */
export const PAINT = [0.66, 0, 0, 0], GLOSS = [0.22, 0, 0, 1], METAL = [0.34, 0.95, 0, 1], TILES = [0.30, 0, 0, 1], LIGHT = [0.6, 0, 1, 5];
export const hex = (h) => [parseInt(h.slice(-6, -4), 16), parseInt(h.slice(-4, -2), 16), parseInt(h.slice(-2), 16)];
export const shade = (c, k) => c.map((v) => Math.min(255, v * k));

export class Build {
  constructor() { this.p = []; this.n = []; this.c = []; this.s = []; this.i = []; }

  corner(v, n, col, light, surf) {
    this.p.push(v[0], v[2], -v[1]);
    this.n.push(n[0] * 127, n[2] * 127, -n[1] * 127, 0);
    this.c.push(col[0], col[1], col[2], light * 255);
    this.s.push(surf[0] * 255, surf[1] * 255, surf[2] * 255, Math.round(surf[3] / 8 * 255));
    return this.p.length / 3 - 1;
  }

  /** light: how open the spot is, 0 to 1, or one number for each corner. */
  quad(a, b, c, d, col, light = 1, surf = PAINT, normal = null) {
    const e = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], f = [d[0] - a[0], d[1] - a[1], d[2] - a[2]];
    let n = normal ?? [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
    const l = hypot(...n);
    if (l < 1e-9) return;
    n = n.map((v) => v / l);
    const L = Array.isArray(light) ? light : [light, light, light, light], i = this.corner(a, n, col, L[0], surf);
    this.corner(b, n, col, L[1], surf); this.corner(c, n, col, L[2], surf); this.corner(d, n, col, L[3], surf);
    this.i.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }

  /** A box between two corners of a frame: at(s, o, h) turns metres along, left and up into a place. */
  box(at, s0, s1, o0, o1, h0, h1, col, light = 1, surf = PAINT, { bottom = false, top = true, ends = true, sides = true } = {}) {
    const A = at(s0, o0, h0), B = at(s1, o0, h0), C = at(s1, o1, h0), D = at(s0, o1, h0), E = at(s0, o0, h1), F = at(s1, o0, h1), G = at(s1, o1, h1), H = at(s0, o1, h1);
    if (sides) { this.quad(A, B, F, E, col, light * 0.94, surf); this.quad(C, D, H, G, col, light * 0.94, surf); }
    if (ends) { this.quad(B, C, G, F, col, light * 0.9, surf); this.quad(D, A, E, H, col, light * 0.9, surf); }
    if (top) this.quad(E, F, G, H, col, light, surf);
    if (bottom) this.quad(D, C, B, A, col, light * 0.6, surf);
  }

  /** A round post. */
  post(at, s, o, r, h0, h1, col, light = 1, surf = PAINT, sides = 12) {
    for (let k = 0; k < sides; k++) {
      const a = k / sides * 2 * PI, b = (k + 1) / sides * 2 * PI, p = (q, h) => at(s + cos(q) * r, o + sin(q) * r, h);
      this.quad(p(a, h0), p(b, h0), p(b, h1), p(a, h1), col, light, surf);
    }
  }

  /** An outline of [across, up] points swept along a list of distances. Going round it, the outside is on the left. Each point: across, up, colour, light, surface. */
  sweep(at, along, outline) {
    for (let i = 0; i + 1 < along.length; i++) for (let k = 0; k + 1 < outline.length; k++) {
      const [o, h, col, light = 1, surf = PAINT] = outline[k], [p, q] = outline[k + 1];
      if (col) this.quad(at(along[i], o, h), at(along[i], p, q), at(along[i + 1], p, q), at(along[i + 1], o, h), col, light, surf);
    }
  }

  get empty() { return !this.i.length; }
  done() {
    const n = this.p.length / 3;
    return geometry({ pos: new Float32Array(this.p), nrm: new Int8Array(this.n), col: new Uint8Array(this.c), surf: new Uint8Array(this.s), idx: n < 65536 ? new Uint16Array(this.i) : new Uint32Array(this.i) });
  }
}

/** Numbers from a to b, at most so far apart. */
export function steps(a, b, most) { const n = Math.max(1, Math.ceil((b - a) / most - 1e-6)); return Array.from({ length: n + 1 }, (_, i) => a + (b - a) * i / n); }
