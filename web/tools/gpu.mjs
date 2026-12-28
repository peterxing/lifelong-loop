// How long the graphics card itself spends on each part of a frame:  node tools/gpu.mjs [quality] [WxH] [what to switch off ...]
import { chromium } from 'playwright-core';
const [q = '1', size = '1920x1080', ...off] = process.argv.slice(2), [width, height] = size.split('x').map(Number), flat = off.includes('flat');
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', ...(flat ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])] });
const page = await browser.newPage({ viewport: { width, height } });
page.on('pageerror', (e) => console.log(String(e.stack).slice(0, 600)));
await page.goto(`http://localhost:5731/?test&nosave&q=${q}`);
const settle = async (ms) => { await page.waitForFunction(() => window.game && !game.waiting && !game.middle && game.fade < 0.01, null, { timeout: 90000 }); await page.waitForTimeout(ms); };
await settle(1500);
console.log(await page.evaluate((off) => {
  const gl = engine.renderer.getContext(), ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  if (!ext) return 'no timer on this browser';
  engine.adapt = () => {};
  if (off.includes('meter')) engine.meter.broken = true;
  const open = [], spent = window.spent = {};
  const wrap = (o, k, name) => { const was = o[k].bind(o); o[k] = (...a) => { if (window.busy) return was(...a); window.busy = true; const t = gl.createQuery(); gl.beginQuery(ext.TIME_ELAPSED_EXT, t); const v = was(...a); gl.endQuery(ext.TIME_ELAPSED_EXT); window.busy = false; open.push([name, t]); return v; }; };
  window.wrap = wrap;
  const draw = engine.shadows.draw.bind(engine.shadows);
  engine.shadows.draw = (...a) => { const o = { f: () => draw(...a) }; wrap(o, 'f', a[0] === engine.shadows.near ? 'near shadows' : 'far shadows'); return o.f(); };
  wrap(engine.renderer, 'render', 'picture');
  setInterval(() => { for (let i = open.length - 1; i >= 0; i--) { const [n, t] = open[i]; if (gl.getQueryParameter(t, gl.QUERY_RESULT_AVAILABLE)) { (spent[n] ??= []).push(gl.getQueryParameter(t, gl.QUERY_RESULT) / 1e6); gl.deleteQuery(t); open.splice(i, 1); } } }, 60);
  return 'timing';
}, off));
const time = async (name, ms = 2500) => {
  await page.evaluate(() => { for (const k in spent) delete spent[k]; });
  await page.waitForTimeout(ms);
  const r = await page.evaluate((s) => { const o = {}; for (const k in spent) { const a = spent[k].slice().sort((x, y) => x - y); o[k] = [a.length / s, a[a.length >> 1], a[Math.floor(a.length * 0.95)]]; } return [o, engine.renderer.info.render.calls, Math.round(engine.renderer.info.render.triangles / 1000), engine.ratio]; }, ms / 1000);
  const each = Object.entries(r[0]).map(([k, [n, mid, high]]) => `${k} ${mid.toFixed(1)} ms (${high.toFixed(1)}) x${Math.round(n)}/s`).join(' | '), busy = Object.values(r[0]).reduce((s, [n, mid]) => s + n * mid, 0) / 10;
  console.log(`${name.padEnd(14)} busy ${busy.toFixed(0).padStart(3)}%  ${each}  [${r[1]} draws, ${r[2]}k]`);
};
for (const i of [0, 3]) { await page.evaluate((i) => { game.shot = i; game.shotClock = 0; game.waiting = true; game.fade = 1; game.fadeGoal = 0; game.frames = 0; game.waitClock = 0; }, i); await settle(1000); await time(`title ${i + 1}`); }
await page.evaluate(() => game.rideTo('preschool')); await page.waitForTimeout(700); await settle(1200); await time('ride, waiting');
await page.keyboard.down('KeyW'); await page.waitForTimeout(2500); await time('ride, driving', 5000); await page.keyboard.up('KeyW');
await page.evaluate(() => game.skipRide()); await page.waitForTimeout(700); await settle(1000); await time('talking');
await page.evaluate(() => game.skipTalk()); await page.waitForTimeout(500); await settle(1000); await time('plaza');
await page.evaluate(() => { game.openRoom(0); game.skipTalk(); }); await page.waitForTimeout(1500); await time('room');
await page.evaluate(() => game.explore()); await page.waitForTimeout(900); await settle(1500); await time('flying');
await browser.close();
