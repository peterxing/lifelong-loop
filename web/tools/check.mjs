// Checks the squares and the simulation without a browser:  node tools/check.mjs
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from '../src/cell.js';
import { Ground } from '../src/ground.js';

const A = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'a');
const bytes = (f) => { const b = readFileSync(join(A, f)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const ground = Ground.read(bytes('map/terrain.z')), island = JSON.parse(readFileSync(join(A, 'map/island.json')));
const pick = process.argv[2] === 'all' ? readdirSync(join(A, 'map/c')).map((f) => f.slice(0, -2)) : ['33_22', '29_8', '27_8', '28_11', '30_20', '8_15'];
let worst = 0, most = 0, bad = 0, stops = 0, lights = 0, roads = 0;
for (const key of pick) {
  const [x, y] = key.split('_').map(Number), t = performance.now();
  const [out] = build(bytes(`map/c/${key}.z`), ground, island.x0 + x * 1000, island.y0 + y * 1000), ms = performance.now() - t;
  const verts = out.parts.reduce((n, p) => n + (p?.pos.length ?? 0) / 3, 0), tris = out.parts.reduce((n, p) => n + (p?.idx.length ?? 0) / 3, 0);
  for (const p of [...out.parts, out.floor, out.letters]) if (p && (p.pos.some((v) => !Number.isFinite(v)) || p.idx.some((i) => i >= p.pos.length / 3))) { bad++; console.log('bad numbers in', key); }
  worst = Math.max(worst, ms); most = Math.max(most, verts); stops += out.stops.length; lights += out.lights.length / 7; roads += out.edges.length / 10;
  if (pick.length < 20) console.log(key, `${ms.toFixed(0)} ms, ${verts} corners, ${tris} triangles; floor ${(out.floor?.pos.length ?? 0) / 3} corners, ${out.floor?.counts}; ${out.blocks.length / 2} outlines, ${out.trees.length / 5} trees, ${out.lamps.length / 4} lamps, ${out.shelters.length / 4} shelters`);
}
console.log(`${pick.length} squares: slowest ${worst.toFixed(0)} ms, most corners ${most}, ${stops} stops, ${lights} traffic lights, ${roads} roads, ${bad} bad`);
if (existsSync(join(A, '..', '..', 'src', 'sim.js'))) await import('./check-sim.mjs');
process.exit(bad ? 1 : 0);
