// How long a first visit takes on different connections:  node tools/slow.mjs [url]
import { chromium } from 'playwright-core';
const url = process.argv[2] ?? 'http://localhost:5732/lifelong-loop/';
for (const [name, mbps, ms, size] of [['home broadband', 100, 15, [1440, 900]], ['ordinary 4G', 20, 50, [390, 844]], ['slow 4G', 5, 120, [390, 844]]]) {
  const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio'] });
  const c = await browser.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: size[0] < 800, isMobile: size[0] < 800, deviceScaleFactor: size[0] < 800 ? 3 : 1 }), page = await c.newPage(), cdp = await c.newCDPSession(page);
  page.on('pageerror', (e) => console.log(String(e.stack).slice(0, 300)));
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: ms, downloadThroughput: mbps * 125000, uploadThroughput: mbps * 60000 });
  const t0 = Date.now(), took = () => ((Date.now() - t0) / 1000).toFixed(1), mb = () => page.evaluate(() => (performance.getEntriesByType('resource').reduce((n, r) => n + r.encodedBodySize, 0) / 1e6).toFixed(1));
  await page.goto(`${url}?test&nosave`, { waitUntil: 'commit' });
  await page.waitForFunction(() => { const b = document.querySelector('#first .bar span'); return b && parseFloat(b.style.width) > 8; }, null, { timeout: 120000 }).catch(() => {});
  const moving = took();
  await page.waitForFunction(() => window.game && !game.waiting, null, { timeout: 180000 });
  const title = took(), first = await mb();
  await page.waitForTimeout(3000);
  const t1 = Date.now();
  await page.evaluate(() => game.start());
  await page.waitForFunction(() => game.mode === 'ride' && !game.waiting && game.fade < 0.05, null, { timeout: 180000 });
  const ride = ((Date.now() - t1) / 1000).toFixed(1);
  await page.waitForTimeout(6000);
  const t2 = Date.now();
  await page.evaluate(() => game.skipRide());
  await page.waitForFunction(() => game.mode === 'talk' && !game.waiting && game.fade < 0.05, null, { timeout: 180000 });
  console.log(`${name.padEnd(15)} ${mbps} Mbps: bar moving ${moving} s, title ${title} s (${first} MB), press start to driving ${ride} s, then stop 1 ${((Date.now() - t2) / 1000).toFixed(1)} s, ${await mb()} MB so far, level ${await page.evaluate(() => engine.q.level)}`);
  await browser.close();
}
