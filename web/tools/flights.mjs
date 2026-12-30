// Chooses when each plane at Changi leaves, so that no two ever get in each other's way, and says which stands have to stay empty.
//
//   node tools/flights.mjs [--draw <file.json>]
//
// Reads what tools/air.py laid (public/a/map/air.json) and writes src/flights.json. Run it after air.py, or when planes.json or src/flights.js changes.
import { readFileSync, writeFileSync } from 'node:fs';
import { EVERY, Flight, KINDS, measure, mod } from '../src/flights.js';

const at = (p) => new URL('../' + p, import.meta.url), read = (p) => JSON.parse(readFileSync(at(p), 'utf8'));
const air = read('public/a/map/air.json'), { hypot, cos, sin, max, min, abs, PI } = Math;
measure(read('src/planes.json'));

const points = (list) => { const out = []; for (let i = 0, x = 0, y = 0; i < list.length; i += 2) out.push([(x += list[i]) / 10, (y += list[i + 1]) / 10]); return out; };
const ends = Object.fromEntries(air.runways.filter((r) => r.use).map((r) => { const l = hypot(r.b[0] - r.a[0], r.b[1] - r.a[1]); return [r.id, { x: r.a[0], y: r.a[1], dir: [(r.b[0] - r.a[0]) / l, (r.b[1] - r.a[1]) / l], long: l }]; }));
const stands = new Map(air.stands.map((s) => [s.n, s]));
const list = air.flights.map((f) => new Flight({ stand: f.stand, kind: stands.get(f.stand).k, into: points(f.into), push: points(f.push), away: points(f.away), landing: ends[f.land], leaving: ends[f.leave] }));
const N = list.length, CYCLE = N * EVERY;

// Two planes are as far apart as the nearest parts of them: body to body, wing to wing, wing to body.
const parts = (o, K) => { const c = cos(o.a), s = sin(o.a), P = (f, l) => [o.x + c * f - s * l, o.y + s * f + c * l]; return [[P(K.nose, 0), P(-K.tail, 0)], [P(2, 0), P(K.tip, K.half)], [P(2, 0), P(K.tip, -K.half)]]; };
const reach = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = min(1, max(0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t); };
const side = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
const gap = ([a, b], [c, d]) => (side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0 ? 0 : min(reach(a, c, d), reach(b, c, d), reach(c, a, b), reach(d, a, b)));
const apart = (a, b) => { let m = 1e9; for (const p of a) for (const q of b) m = min(m, gap(p, q)); return m; };

// Landings: one runway, then the other. Leaving: one take-off fits in after each landing on the same runway.
const west = list.filter((f) => f.landing === ends['02L/20R']), east = list.filter((f) => f.landing !== ends['02L/20R']);
const order = []; for (let i = 0; i < max(west.length, east.length); i++) order.push(west[i], east[i]);
order.filter(Boolean).forEach((f, i) => { f.land = i * EVERY; });
const slots = order.map((f) => ({ end: f.landing, at: f.land + 80, by: null }));
const ROOM = 9, STEP = 3, ground = (o) => o && o.h < 30;

/** Where a flight is every few seconds, while it's on the ground: a track to compare with the others'. */
const track = (f) => { const out = new Array(CYCLE / STEP).fill(null); for (let i = 0; i < out.length; i++) { const o = f.at(i * STEP, CYCLE); if (ground(o)) out[i] = { x: o.x, y: o.y, parts: parts(o, f.K), phase: o.phase }; } return out; };
const clash = (A, B) => { let n = 0; for (let i = 0; i < A.length; i++) { const a = A[i], b = B[i]; if (a && b && hypot(a.x - b.x, a.y - b.y) < 110 && apart(a.parts, b.parts) < ROOM) n++; } return n; };

function* tries(f) {
  const T = f.takes, stay = 250;
  for (const s of slots) {
    if (s.by || s.end !== f.leaving) continue;
    let roll = s.at;
    while (roll < f.land + T.in + stay + T.out + 26 + T.off + T.line + 10) roll += CYCLE;
    if (roll + 165 > f.land - 185 + CYCLE) continue;
    for (let wait = 6; wait <= 126; wait += 12) {
      const push = roll - 4 - T.line - wait - T.off - 26 - T.out;
      if (push - f.land - T.in < stay) break;
      yield { slot: s, roll, push, wait, stay: push - f.land - T.in };
    }
  }
}

let best = null;
const rand = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
for (let round = 0; round < 400 && best?.bad !== 0; round++) {
  for (const s of slots) s.by = null;
  const line = [...list].sort(() => rand() - 0.5), done = [];
  // everyone's way in is fixed, so it's there from the start
  const mine = new Map(list.map((f) => { f.push = f.land + f.takes.in + 400; f.roll = f.push + 1e5; return [f, track(f).map((o) => (o && (o.phase === 'land' || o.phase === 'taxi' || o.phase === 'final') ? o : null))]; }));
  let bad = 0, waits = 0;
  for (const f of line) {
    let pick = null;
    for (const t of [...tries(f)].sort((a, b) => a.wait + abs(a.stay - 520) / 12 - b.wait - abs(b.stay - 520) / 12)) {
      f.push = mod(t.push, CYCLE); f.roll = mod(t.roll, CYCLE);
      const A = track(f);
      let n = 0;
      for (const g of list) if (g !== f) n += clash(A, mine.get(g));
      if (!pick || n < pick.n) pick = { ...t, n, A };
      if (!n) break;
    }
    if (!pick) { bad += 1000; continue; }
    f.push = mod(pick.push, CYCLE); f.roll = mod(pick.roll, CYCLE);
    pick.slot.by = f; mine.set(f, pick.A); bad += pick.n; waits += pick.wait; done.push(f);
    if (best && bad >= best.bad) break;
  }
  if (done.length === N && (!best || bad < best.bad)) { best = { bad, waits, times: list.map((f) => [f.land, f.push, f.roll]) }; console.log(`round ${round}: ${bad * STEP} s too close, ${waits} s waiting`); }
}
if (!best) { console.log('no timetable fits'); process.exit(1); }
list.forEach((f, i) => { [f.land, f.push, f.roll] = best.times[i]; });

// Which stands no parked plane fits on without being brushed by the ones that move.
const own = new Set(list.map((f) => f.stand)), clear = new Set(), tracks = list.map(track), size = (s) => KINDS[s.k];
for (const s of air.stands) {
  if (own.has(s.n)) continue;
  const o = { a: s.a, x: s.x - cos(s.a) * size(s).base, y: s.y - sin(s.a) * size(s).base }, P = parts(o, size(s));
  if (tracks.some((t) => t.some((q) => q && hypot(q.x - o.x, q.y - o.y) < 110 && apart(P, q.parts) < 6))) clear.add(s.n);
}
const flights = list.map((f) => ({ stand: f.stand, land: Math.round(f.land), push: Math.round(f.push), roll: Math.round(f.roll) }));
// When planes roll over the bridges on Airport Boulevard: which flight, which bridge, and the moment it's halfway across. The bus from the airport drives underneath.
const over = list.flatMap((f, i) => air.over.map((b, k) => { for (let t = 0; t < CYCLE; t += 0.5) { const o = f.at(t, CYCLE); if (o && hypot(o.x - b.x, o.y - b.y) < 7) return [i, k, t]; } return null; }).filter(Boolean));
writeFileSync(at('src/flights.json'), JSON.stringify({ cycle: CYCLE, flights, clear: [...clear], over }) + '\n');
console.log(`over the road: ${over.map(([i, k, t]) => `${list[i].stand} (${list[i].kind}) on bridge ${k} at ${t}`).join(', ')}`);
for (const f of [...list].sort((a, b) => a.land - b.land)) {
  const T = f.takes, v = f.in.v[Math.min(f.in.n, Math.round((f.turn + 20) / f.in.ds))], need = (f.K.app ** 2 - v ** 2) / 2 / max(1, f.turn - 70);
  console.log(`${f.stand.padEnd(5)} ${f.kind} lands ${String(f.land).padStart(4)} on ${f.landing === ends['02L/20R'] ? '02L' : '02C'}, turns off at ${(TOUCHED(f)).toFixed(0)} m doing ${v.toFixed(0)} m/s (brakes ${need.toFixed(1)}), ${T.in.toFixed(0)} s to the stand, there for ${mod(f.push - f.land - T.in, CYCLE).toFixed(0)}, pushed ${T.out.toFixed(0)}, out ${T.off.toFixed(0)}, waits ${(mod(f.roll - f.push, CYCLE) - T.out - 26 - T.off - T.line - 4).toFixed(0)}, rolls ${String(Math.round(f.roll)).padStart(4)} on ${f.leaving === ends['02L/20R'] ? '02L' : '02C'}`);
}
function TOUCHED(f) { return 540 + f.K.base + f.turn; }
const busy = Array.from({ length: CYCLE / 10 }, (_, i) => list.filter((f) => { const o = f.at(i * 10, CYCLE); return o && o.phase !== 'gate'; }).length);
console.log(`${N} flights, one landing every ${EVERY} s; ${best.bad * STEP} s with two planes under ${ROOM} m apart; ${clear.size} stands stay empty (${[...clear].join(' ')}); moving at once: ${min(...busy)} to ${max(...busy)}`);
const k = process.argv.indexOf('--draw');
if (k > 0) writeFileSync(process.argv[k + 1], JSON.stringify(list.map((f) => Array.from({ length: CYCLE / 5 }, (_, i) => { const o = f.at(i * 5, CYCLE); return o && [Math.round(o.x), Math.round(o.y), +(o.a * 180 / PI).toFixed(1), Math.round(o.h), o.phase, +o.v.toFixed(1)]; }))));
