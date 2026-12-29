// What someone has brought onto the train with them, standing on the floor beside them. A few plain shapes each.
import { Build, GLOSS, METAL, PAINT, hex } from './build.js';

const { cos, sin, PI } = Math;
// along, left and up, for something that faces forward in a car
const P = (s, o, h) => [o, -s, h];
const shifted = (ds, dO, dh = 0, lean = 0) => (s, o, h) => P(s * cos(lean) + h * sin(lean) + ds, o + dO, h * cos(lean) - s * sin(lean) + dh);

function tub(b, at, r, h0, h1, col, surf = GLOSS, n = 18, top = true) {
  b.post(at, 0, 0, r, h0, h1, col, 1, surf, n);
  if (top) for (let k = 0; k < n; k++) { const p = (a) => at(cos(a) * r, sin(a) * r, h1), a = k / n * 2 * PI, c = (k + 1) / n * 2 * PI; b.quad(at(0, 0, h1), p(a), p((a + c) / 2), p(c), col, 1, surf); }
}

const MAKE = {
  bags(b) {
    for (const [s, o, col] of [[0.02, 0.16, 'E4694A'], [-0.05, -0.17, '2C8FA8']]) {
      const at = shifted(s, o), c = hex(col);
      b.box(at, -0.08, 0.08, -0.14, 0.14, 0, 0.34, c, 1, PAINT, { top: false });
      b.box(at, -0.07, 0.07, -0.13, 0.13, 0.30, 0.37, hex('8FB36B'), 0.9);
      for (const x of [-0.07, 0.07]) { b.box(at, x - 0.006, x + 0.006, -0.07, -0.055, 0.34, 0.47, c); b.box(at, x - 0.006, x + 0.006, 0.055, 0.07, 0.34, 0.47, c); b.box(at, x - 0.006, x + 0.006, -0.07, 0.07, 0.46, 0.475, c); }
    }
  },
  bag(b) {
    b.box(P, -0.06, 0.06, -0.2, 0.2, 0, 0.29, hex('6B4A34'), 1, GLOSS);
    b.box(P, -0.066, 0.066, -0.205, 0.205, 0.17, 0.2, hex('4E3525'), 1, GLOSS);
    for (const o of [-0.06, 0.05]) b.box(P, -0.012, 0.012, o, o + 0.012, 0.29, 0.35, hex('4E3525'));
    b.box(P, -0.012, 0.012, -0.06, 0.062, 0.345, 0.36, hex('4E3525'));
  },
  trolley(b) {
    const at = shifted(0, 0, 0.05, -0.16);
    b.box(at, -0.13, 0.13, -0.17, 0.17, 0.03, 0.62, hex('B8492C'));
    b.box(at, -0.135, 0.135, -0.175, 0.175, 0.54, 0.64, hex('8C3520'));
    for (const o of [-0.13, 0.12]) b.box(at, -0.16, -0.145, o, o + 0.014, 0, 0.98, [150, 154, 156], 1, METAL);
    b.box(at, -0.165, -0.14, -0.13, 0.134, 0.97, 1.0, [40, 44, 46], 1, GLOSS);
    for (const o of [-0.2, 0.17]) { const n = 12; for (let k = 0; k < n; k++) { const a = k / n * 2 * PI, c = (k + 1) / n * 2 * PI, q = (x, y) => P(-0.12 + cos(x) * 0.075, y, 0.08 + sin(x) * 0.075); b.quad(q(a, o), q(c, o), q(c, o + 0.03), q(a, o + 0.03), [38, 40, 42]); b.quad(P(-0.12, o + 0.03, 0.08), q(a, o + 0.03), q((a + c) / 2, o + 0.03), q(c, o + 0.03), [120, 122, 124]); b.quad(P(-0.12, o, 0.08), q(c, o), q((a + c) / 2, o), q(a, o), [120, 122, 124]); } }
  },
  box(b) {
    b.box(P, -0.18, 0.18, -0.24, 0.24, 0, 0.36, hex('C08A4B'));
    b.box(P, -0.183, 0.183, -0.03, 0.03, 0, 0.362, hex('E2C48C'), 1, GLOSS);
    b.box(P, -0.184, 0.184, -0.17, -0.08, 0.2, 0.28, hex('F6F1E2'));
  },
  tools(b) {
    b.box(P, -0.1, 0.1, -0.23, 0.23, 0, 0.2, hex('C93A2B'), 1, GLOSS);
    b.box(P, -0.104, 0.104, -0.234, 0.234, 0.13, 0.15, [60, 62, 64], 1, METAL);
    for (const o of [-0.1, 0.085]) b.box(P, -0.012, 0.012, o, o + 0.015, 0.2, 0.27, [60, 62, 64], 1, METAL);
    b.box(P, -0.015, 0.015, -0.1, 0.1, 0.265, 0.29, [44, 46, 48], 1, GLOSS);
  },
  cooker(b) {
    tub(b, P, 0.155, 0, 0.2, [240, 240, 236]);
    tub(b, P, 0.162, 0.2, 0.225, [196, 200, 202], METAL);
    tub(b, P, 0.12, 0.225, 0.262, [236, 238, 240]);
    tub(b, P, 0.03, 0.262, 0.292, [40, 42, 44]);
    b.box(P, 0.15, 0.168, -0.05, 0.05, 0.05, 0.14, hex('E4694A'), 1, GLOSS);
    for (const k of [-1, 1]) b.box(P, -0.03, 0.03, k > 0 ? 0.155 : -0.2, k > 0 ? 0.2 : -0.155, 0.13, 0.155, [44, 46, 48], 1, GLOSS);
  },
  books(b) {
    const cols = ['0F7C66', 'E4694A', '3A5FA8', 'C98A08', '8672BE', '12312B', 'B8492C'];
    let h = 0;
    cols.forEach((c, i) => { const t = 0.028 + (i * 7 % 4) * 0.008, at = shifted((i * 5 % 3 - 1) * 0.012, (i * 3 % 5 - 2) * 0.009); b.box(at, -0.1, 0.1, -0.075, 0.075, h, h + t, hex(c), 1, GLOSS); b.box(at, -0.097, 0.101, -0.077, 0.071, h + 0.004, h + t - 0.004, [246, 240, 224]); h += t; });
  },
  painting(b) {
    const at = shifted(0.03, 0, 0, -0.1), S = 0.66;
    b.box(at, -0.014, 0.014, -0.4 * S, 0.4 * S, 0.01, 0.72 * S, hex('D8B27A'));
    const f = (o0, o1, h0, h1, col, k) => { const s = 0.015 + k * 0.0008; b.quad(at(s, o0 * S, h0 * S), at(s, o1 * S, h0 * S), at(s, o1 * S, h1 * S), at(s, o0 * S, h1 * S), hex(col)); };
    f(-0.38, 0.38, 0.03, 0.70, 'F4D9A6', 0); f(-0.38, 0.38, 0.03, 0.30, '2C8FA8', 1); f(-0.38, 0.1, 0.24, 0.40, '4F9A6B', 2); f(-0.05, 0.38, 0.28, 0.36, '7FB24B', 3); f(0.12, 0.24, 0.50, 0.62, 'E4694A', 4); f(-0.30, -0.24, 0.34, 0.60, '6B4A34', 5); f(-0.36, -0.16, 0.50, 0.66, '0F7C66', 6);
  },
  satchel(b) {
    b.box(P, -0.09, 0.09, -0.16, 0.16, 0, 0.42, hex('1F7891'));
    b.box(P, 0.09, 0.125, -0.12, 0.12, 0.03, 0.22, hex('14586B'));
    b.box(P, -0.094, 0.094, -0.164, 0.164, 0.30, 0.33, hex('FFC53D'));
    for (const o of [-0.1, 0.07]) b.box(P, -0.115, -0.09, o, o + 0.035, 0.05, 0.38, hex('12312B'));
    b.box(P, -0.02, 0.0, -0.035, 0.035, 0.42, 0.455, hex('12312B'));
  },
};

export function parcel(kind) { const b = new Build(); (MAKE[kind] ?? MAKE.bag)(b); return b.done(); }
