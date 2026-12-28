// For looking at the city without playing: tools/shots.mjs drives this page.
import { Engine } from './engine.js';

const q = new URLSearchParams(location.search), e = new Engine(document.getElementById('c'), Number(q.get('q') ?? 1));
window.engine = e;
let near = { x: 2350, y: -9000 }, last = performance.now(), hurry = true, ms = [];
await e.load();
e.see([2350, -9750, 200], [0.4, 0.9, -0.2], 60);
/** from and to: map metres and height above the ground there. */
window.look = async ({ from, to, hour = 9, weather = 'clear', fov = 60, wait = 60000 }) => {
  const g = (p) => [p[0], p[1], p[2] + e.world.ground(p[0], p[1])], a = g(from), b = g(to), L = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
  e.sky.setHour(hour);
  e.sky.setWeather(weather);
  near = L > 250 ? { x: a[0] + (b[0] - a[0]) * 0.5, y: a[1] + (b[1] - a[1]) * 0.5 } : { x: b[0], y: b[1] };
  e.see(a, [(b[0] - a[0]) / L, (b[1] - a[1]) / L, (b[2] - a[2]) / L], fov);
  hurry = true;
  const t = performance.now();
  await new Promise((r) => setTimeout(r, 300));
  while (performance.now() - t < wait && !(e.city.flocks && e.city.ready(near.x, near.y, e.q.reach) >= 1 && e.city.marksReady(near.x, near.y, e.q.landmarks) && !e.city.jobs.length)) await new Promise((r) => setTimeout(r, 100));
  hurry = false;
  await new Promise((r) => setTimeout(r, 700));
  ms = [];
  await new Promise((r) => setTimeout(r, 1200));
  ms.sort((x, y) => x - y);
  const i = e.renderer.info;
  return { waited: Math.round(performance.now() - t), ready: e.city.ready(near.x, near.y, e.q.reach), frame: +ms[ms.length >> 1]?.toFixed(1), calls: i.render.calls, triangles: i.render.triangles, geometries: i.memory.geometries, textures: i.memory.textures, programs: i.programs.length, ratio: e.ratio };
};
const tick = (now) => {
  const d = now - last;
  last = now;
  ms.push(d);
  e.frame(Math.min(0.1, d / 1000), near, hurry);
  requestAnimationFrame(tick);
};
requestAnimationFrame(tick);
window.up = true;
