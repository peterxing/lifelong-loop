// Takes pictures of the city through a real browser:  node tools/shots.mjs <out folder> [name ...] [--q=1] [--size=1280x720]
// Needs the dev server (npm run dev) and Microsoft Edge.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const args = process.argv.slice(2), opt = Object.fromEntries(args.filter((a) => a.startsWith('--')).map((a) => a.slice(2).split('='))), [out, ...only] = args.filter((a) => !a.startsWith('--'));
const SHOTS = {
  '1_punggol': { from: [7790, 4300, 9], to: [7900, 4345, 3], hour: 8.9, fov: 70 },
  '2_street': { from: [7060, 3890, 5], to: [7110, 3990, 4], hour: 10.2, fov: 68 },
  '3_bay': { from: [2250, -8560, 95], to: [3040, -9170, 92], hour: 17.2, fov: 50 },
  '4_town': { from: [7650, 3350, 190], to: [8900, 4700, 10], hour: 8.7, fov: 55 },
  '5_jewel': { from: [17130, -1100, 135], to: [17407, -712, 28], hour: 15.4, fov: 58 },
  '6_toapayoh': { from: [850, -4150, 170], to: [1650, -3350, 20], hour: 17.1, fov: 55 },
  '7_night': { from: [3950, -9950, 150], to: [3407, -9370, 30], hour: 19.35, fov: 52 },
  '8_onenorth': { from: [-5450, -7900, 170], to: [-5000, -7400, 60], hour: 17.9, fov: 52 },
  '9_bras': { from: [2440, -8440, 6], to: [2390, -8480, 4], hour: 19.4, fov: 72 },
  '10_rain': { from: [6620, -5290, 6], to: [6560, -5310, 3], hour: 18.6, weather: 'rain', fov: 70 },
  '11_forest': { from: [-6100, 600, 30], to: [-5600, 1100, 10], hour: 12, fov: 62 },
  '12_ntu': { from: [-16960, -2060, 14], to: [-17020, -2090, 5], hour: 16.8, fov: 66 },
};
mkdirSync(out, { recursive: true });
const [w, h] = (opt.size ?? '1280x720').split('x').map(Number);
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--hide-scrollbars', '--disable-gpu-vsync', '--disable-frame-rate-limit'] });
const page = await browser.newPage({ viewport: { width: w, height: h } });
page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) console.log(`[${m.type()}]`, m.text().slice(0, 1500)); });
page.on('pageerror', (e) => console.log('[page]', String(e).slice(0, 1500)));
await page.goto(`${opt.url ?? 'http://localhost:5731/bench.html'}?q=${opt.q ?? 1}`);
await page.waitForFunction('window.up', null, { timeout: 60000 });
console.log(await page.evaluate(() => { const g = engine.renderer.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); return x && g.getParameter(x.UNMASKED_RENDERER_WEBGL); }));
for (const [name, s] of Object.entries(SHOTS)) {
  if (only.length && !only.some((o) => name.includes(o))) continue;
  const r = await page.evaluate((s) => window.look(s), s);
  await page.screenshot({ path: join(out, `${name}.jpg`), type: 'jpeg', quality: 88 });
  console.log(name, JSON.stringify(r));
}
await browser.close();
