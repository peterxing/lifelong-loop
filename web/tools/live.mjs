// Checks the game on the web the way a visitor would meet it. Used after every daily update.
//   node tools/live.mjs [--url=https://peterxing.github.io/lifelong-loop/] [--day=2026-12-28]     Needs Microsoft Edge.
import { chromium } from 'playwright-core';

const arg = (name, other) => process.argv.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3) ?? other;
const url = arg('url', 'https://peterxing.github.io/lifelong-loop/'), day = arg('day', ''), stamp = `?t=${Date.now()}`;
let failed = 0;
const check = (name, ok, more = '') => { if (!ok) failed++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${more ? `  (${more})` : ''}`); };
const MONTHS = 'January February March April May June July August September October November December'.split(' ');
const nice = (s) => { const [y, m, d] = s.split('-'); return `${+d} ${MONTHS[m - 1]} ${y}`; };

const guide = await (await fetch(`${url}data/guide.json${stamp}`)).json(), places = await (await fetch(`${url}a/map/places.json${stamp}`)).json();
check('the facts on the site are the ones just checked', !day || guide.asOf === day, guide.asOf);
check('the schools and preschools are there', places.length > 2500 && places.every((p) => p.n && Number.isFinite(p.x) && Number.isFinite(p.y)), `${places.length} places`);

const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio'] });
const open = async (query, before) => {
  const page = await browser.newPage({ viewport: { width: 1280, height: 760 } }), said = [];
  page.on('pageerror', (e) => said.push(String(e.stack).slice(0, 300)));
  // The page itself must read today's files, not ones the network kept from before.
  await page.route(/(data\/guide|map\/places)\.json$/, (r) => r.continue({ url: r.request().url() + stamp }));
  await before?.(page);
  await page.goto(url + query, { timeout: 90000 });
  return { page, said };
};

try { // The guide, stage by stage, on a page without 3D: quick, and it's the same guide.
  const { page, said } = await open('#guide', (p) => p.addInitScript(() => { const was = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : was.call(this, k, ...a); }; }));
  await page.waitForSelector('.guide .fact', { timeout: 30000 });
  await page.waitForFunction((d) => document.querySelector('.sheet header p')?.textContent.includes(d), nice(guide.asOf), { timeout: 25000 }).catch(() => {});
  check('the guide says when it was checked', (await page.textContent('.sheet header p')).includes(nice(guide.asOf)), await page.textContent('.sheet header p'));
  const wrong = [];
  for (const [i, s] of guide.stages.entries()) {
    await page.click(`.guide nav button:nth-child(${i + 1})`);
    await page.waitForFunction((n) => document.querySelector('.guide .main h3')?.textContent === n, s.name, { timeout: 5000 }).catch(() => {});
    const shown = await page.$$eval('.guide .fact:not(.help) > b', (e) => e.map((x) => x.firstChild.textContent));
    if (shown.length !== s.facts.length || s.facts.some((f) => !shown.includes(f.title))) wrong.push(`${s.id}: ${shown.length} of ${s.facts.length}`);
  }
  check('every fact shows at every stage', !wrong.length, wrong.join(', ') || `${guide.stages.reduce((n, s) => n + s.facts.length, 0)} facts`);
  check('no errors in the guide', !said.length, said[0]);
  await page.close();
} catch (e) { check('the guide opens', false, String(e).slice(0, 200)); }

try { // The game itself: it starts, and finds a preschool from today's list.
  const { page, said } = await open('?test&nosave&q=0');
  await page.waitForFunction(() => window.game && !game.waiting && !game.middle && game.fade < 0.01, null, { timeout: 150000 });
  check('the game starts', true);
  check('with every place on its map', await page.evaluate(() => game.world.places.length) === places.length);
  await page.evaluate(() => game.explore('fly'));
  await page.waitForFunction(() => game.mode === 'explore' && !game.waiting && game.fade < 0.01, null, { timeout: 60000 });
  const one = places.filter((p) => p.s === 'preschool').at(-1).n;
  await page.fill('.find', one);
  check('and finds one by name', (await page.textContent('.results li button b')) === one, one);
  await page.click('.results li button');
  await page.waitForTimeout(1500);
  await page.waitForFunction(() => game.metro, null, { timeout: 90000 }).catch(() => {});
  check('and every MRT station', await page.evaluate(() => game.rail?.stations.length ?? 0) >= 187, `${await page.evaluate(() => game.rail?.stations.length ?? 0)} stations`);
  await page.evaluate(() => { game.setTravel('mrt'); const s = game.rail.stations.find((q) => q.name === 'Dhoby Ghaut'); game.toPlatform(s.stops.find((q) => game.rail.after(q))); });
  await page.waitForFunction(() => game.metro.phase === 'here', null, { timeout: 90000 }).then(() => check('and a train comes', true), () => check('and a train comes', false));
  await page.evaluate(() => game.rideTo('preschool', 'bike'));
  await page.waitForFunction(() => game.mode === 'ride' && game.cycle?.on && !game.waiting && game.fade < 0.01, null, { timeout: 90000 }).catch(() => {});
  await page.keyboard.down('KeyW'); await page.waitForTimeout(6000); await page.keyboard.up('KeyW');
  check('and the bike goes', await page.evaluate(() => game.cycle?.on && game.cycle.s > 5), `${await page.evaluate(() => Math.round(game.cycle?.s ?? 0))} m in six seconds`);
  // Down to Changi with two new students, and into the arrivals hall.
  await page.waitForFunction(() => game.planes?.herds, null, { timeout: 90000 }).catch(() => {});
  check('and the planes are there', await page.evaluate(() => !!game.planes?.herds && game.planes.flights.length >= 16), `${await page.evaluate(() => game.planes?.flights.length ?? 0)} flights`);
  await page.evaluate(() => game.rideTo('overseas'));
  await page.waitForFunction(() => game.flying && game.pilot.cabin?.ready && !game.waiting && game.fade < 0.01, null, { timeout: 90000 }).catch(() => {});
  const far = () => page.evaluate(() => Math.round(game.pilot.end ? game.pilot.from(game.pilot.end).togo : 0)), from = await far(); await page.waitForTimeout(5000);
  check('and one flies', from > 7000 && from - await far() > 200, `${from - await far()} m in five seconds`);
  await page.evaluate(() => game.arrivals.begin());
  await page.waitForFunction(() => game.landed && game.arrivals.built && !game.waiting && game.fade < 0.01, null, { timeout: 90000 }).catch(() => {});
  check('and somebody speaks in the arrivals hall', await page.evaluate(() => !!game.arrivals.line && game.arrivals.things.length === 7), await page.evaluate(() => game.arrivals.line?.say ?? 'nobody'));
  check('no errors in the game', !said.length, said[0]);
} catch (e) { check('the game starts', false, String(e).slice(0, 200)); }
await browser.close();
console.log(failed ? `LIVE CHECK FAILED: ${failed} wrong` : 'LIVE CHECK OK');
process.exit(failed ? 1 : 0);
