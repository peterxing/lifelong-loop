// Makes the pictures that aren't part of the game: the loading screen, the card people see when the link is shared, and the app icons.
//   node tools/cover.mjs [out folder, default public]     Needs the dev server (npm run dev) and Microsoft Edge.
import { mkdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const [out = 'public'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', '--disable-gpu-vsync', '--disable-frame-rate-limit'] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
page.on('pageerror', (e) => console.log(String(e.stack).slice(0, 500)));
const settle = async (ms) => { await page.waitForFunction(() => window.game && !game.waiting && !game.middle && game.fade < 0.01, null, { timeout: 120000 }); await page.waitForTimeout(ms); };
const save = async (name, how) => { const path = join(out, name); await page.screenshot({ path, ...how }); console.log(name, `${Math.round(statSync(path).size / 1024)} KB`); };

// The loading screen is the first thing the title shows, so one melts into the other.
await page.goto('http://localhost:5731/?test&nosave&q=3');
await settle(300);
await page.addStyleTag({ content: '#ui > :not(.cover), #ui > :not(.cover) * { visibility: hidden !important; } .cover * { margin: 0; }' });
await page.evaluate(() => { game.updateTitle = () => {}; game.shotClock = 0.01; });
await page.waitForTimeout(2500);
await save('loading.jpg', { type: 'jpeg', quality: 52 });

// The card: the bus on Bayfront Avenue, with the title over the sky.
await page.setViewportSize({ width: 1200, height: 630 });
await page.evaluate(() => { game.explore('drive', [2960, -8560]); });
await page.waitForTimeout(900);
await settle(2500);
await page.evaluate(() => {
  const b = game.bus, from = [-15.5, 6.2, 1.7], to = [3, -1.5, 5.6];
  b.display('LL  Lifelong Loop');
  game.sky.setHour(16.9);
  game.traffic.setCount(5);
  engine.shift = 170;
  game.frame = () => { const d = b.dir, l = [-d[1], d[0]], put = ([back, left, up]) => [b.x - d[0] * back + l[0] * left, b.y - d[1] * back + l[1] * left, b.z + up], a = put(from), v = put(to).map((c, i) => c - a[i]), n = Math.hypot(...v); game.view = { at: a, look: v.map((c) => c / n), fov: 66 }; engine.see(a, game.view.look, 66); };
  const d = document.createElement('div');
  d.className = 'cover';
  d.style.cssText = 'position:absolute;inset:0;color:#fbf4e4;padding:64px 60px;background:linear-gradient(90deg, rgb(11 47 41 / .93), rgb(11 47 41 / .72) 34%, transparent 62%)';
  d.innerHTML = '<h1 style="font:400 104px/.98 \'Young Serif\';letter-spacing:-.01em">Lifelong<br>Loop</h1><p style="font:400 30px/1.35 Lexend;margin:26px 0 0;width:470px">Drive Singapore\'s learning bus, and design AI helpers that keep people in charge.</p><p style="position:absolute;left:60px;bottom:58px;font:600 27px/1 Lexend;background:#ffc53d;color:#12312b;padding:18px 26px;border-radius:18px">Play free in your browser</p><p style="position:absolute;right:20px;bottom:14px;font:400 15px/1 Lexend;opacity:.9">Map © OpenStreetMap contributors</p>';
  document.querySelector('#ui').append(d);
});
await page.waitForTimeout(4000);
await save('card.jpg', { type: 'jpeg', quality: 82 });

const svg = readFileSync('public/icon.svg', 'utf8');
for (const size of [180, 512]) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(`<style>*{margin:0}svg{display:block;width:100vw;height:100vh;background:#0f7c66}</style>${svg}`);
  await save(`icon-${size}.png`, { type: 'png' });
}
await browser.close();
