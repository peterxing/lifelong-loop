// Checks what pictures can't show: sound, saving, dropped connections, a lost graphics card, links to the guide, and browsers without 3D.
//   node tools/robust.mjs [--url=http://localhost:5732/lifelong-loop/]     Needs a server (npm run preview) and Microsoft Edge.
import { chromium } from 'playwright-core';

const url = process.argv.find((a) => a.startsWith('--url='))?.slice(6) ?? 'http://localhost:5732/lifelong-loop/';
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--autoplay-policy=user-gesture-required'] });
let failed = 0;
const check = (name, ok, more = '') => { if (!ok) failed++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${more ? `  (${more})` : ''}`); };
const open = async (query, { before, context = {} } = {}) => {
  const c = await browser.newContext({ viewport: { width: 1280, height: 720 }, ...context }), page = await c.newPage(), said = [];
  page.on('console', (m) => { if (m.type() === 'error') said.push(m.text().slice(0, 200)); });
  page.on('pageerror', (e) => said.push(String(e.stack).slice(0, 300)));
  await before?.(page, c);
  await page.goto(url + query);
  return { page, said, c };
};
const ready = (page) => page.waitForFunction(() => window.game && !game.waiting && !game.middle && game.fade < 0.01, null, { timeout: 90000 });

{ // Sound: nothing before the first press, then music, engine, voices and effects, and silence when the tab is hidden.
  const { page, said, c } = await open('?test&nosave&q=0');
  await ready(page);
  const loud = (ms = 1200) => page.evaluate((ms) => new Promise((done) => {
    const x = sound.ctx, a = window.ear ??= (() => { const n = x.createAnalyser(); n.fftSize = 2048; sound.out.connect(n); return n; })(), d = new Float32Array(2048); let top = 0; const t0 = performance.now();
    const f = () => { a.getFloatTimeDomainData(d); for (const v of d) top = Math.max(top, Math.abs(v)); performance.now() - t0 < ms ? setTimeout(f, 25) : done(+top.toFixed(3)); }; f();
  }), ms);
  check('no sound before anyone presses anything', await page.evaluate(() => !sound.ctx || sound.ctx.state !== 'running'));
  await page.mouse.click(1100, 300);
  await page.waitForTimeout(2500);
  check('the sound engine starts', await page.evaluate(() => sound.ctx?.state === 'running'));
  let v = await loud(2500); check('title music plays', v > 0.01 && v <= 1, `peak ${v}`);
  await page.evaluate(() => game.rideTo('preschool')); await page.waitForTimeout(900); await ready(page);
  await page.keyboard.down('KeyW'); await page.waitForTimeout(2500);
  v = await loud(2000); check('driving has sound', v > 0.01 && v <= 1.02, `peak ${v}`);
  await page.keyboard.up('KeyW');
  // On the train: the doors, the wheels and the tunnel, and quiet while a menu is open.
  await page.waitForFunction(() => game.metro, null, { timeout: 60000 });
  await page.evaluate(() => { profile.data.music = 0; sound.setMusic(''); game.explore('mrt'); }); await page.waitForTimeout(900); await ready(page);
  await page.evaluate(() => { const s = game.rail.stations.find((q) => q.name === 'Serangoon'); game.toPlatform(s.stops.find((q) => q.service.line.id === 'NE' && game.rail.after(q)?.station.name === 'Kovan')); });
  await page.waitForFunction(() => game.metro.phase === 'here' && game.metro.doors > 0.2, null, { timeout: 60000 });
  v = await loud(1200); check('the train doors have a sound', v > 0.01 && v <= 1, `peak ${v}`);
  await page.waitForFunction(() => game.metro.doors > 0.9); await page.evaluate(() => game.metro.board());
  await page.waitForFunction(() => game.metro.phase === 'ride' && game.metro.kmh > 45, null, { timeout: 60000 });
  v = await loud(1500); check('riding through the tunnel has sound', v > 0.01 && v <= 1, `peak ${v}`);
  await page.evaluate(() => { sound.setPlace(''); game.open('pause'); }); await page.waitForTimeout(2600);
  const hush = await loud(1200); check('and the train is quiet while a menu is open', hush < v * 0.15, `peak ${hush}`);
  await page.evaluate(() => { game.open(''); profile.data.music = 0.6; game.rideTo('preschool'); }); await page.waitForTimeout(900); await ready(page);
  await page.evaluate(() => { profile.data.music = 0; sound.setMusic(''); game.skipRide(); }); await page.waitForTimeout(900); await ready(page);
  v = await loud(1500); check('people talk in little sounds', v > 0.003, `peak ${v}`);
  // On the bike: tyres, then the bell, which won't ring the first time.
  await page.evaluate(() => { profile.data.voices = 0; sound.setPlace(''); game.rideTo('jc', 'bike'); }); await page.waitForTimeout(900); await ready(page);
  await page.evaluate(() => { sound.setPlace(''); sound.setMusic(''); }); await page.waitForTimeout(3500);
  const still = await loud(900); await page.keyboard.down('KeyW'); await page.waitForTimeout(5000);
  v = await loud(1200); check('riding a bike has sound', v > still * 1.5 && v <= 1, `peak ${v}, standing still ${still}`);
  await page.keyboard.up('KeyW'); await page.keyboard.press('KeyH'); await page.waitForTimeout(900); await page.keyboard.press('KeyH');
  const ring = await loud(700); check('and a bell', ring > v, `peak ${ring}`);
  // In the air: engines, louder from outside than from a seat, and hushed by a menu.
  await page.keyboard.up('KeyW'); await page.waitForFunction(() => game.planes?.herds, null, { timeout: 60000 }).catch(() => {});
  await page.evaluate(() => { game.rideTo('overseas'); }); await page.waitForTimeout(900); await ready(page);
  await page.evaluate(() => { sound.setPlace(''); sound.setMusic(''); }); await page.waitForTimeout(4500);
  v = await loud(1200); check('flying has sound', v > 0.01 && v <= 1, `peak ${v}`);
  await page.evaluate(() => { game.open('pause'); }); await page.waitForTimeout(1200);
  const calm = await loud(900); check('and the plane is quiet while a menu is open', calm < v * 0.2, `peak ${calm}`);
  await page.evaluate(() => { game.open(''); });
  await page.evaluate(() => { game.rideTo('preschool', 'bus'); }); await page.waitForTimeout(900); await ready(page);
  await page.evaluate(() => { profile.data.effects = 0; }); await page.waitForTimeout(1500);
  v = await loud(1200); check('turning both sliders down is silent', v < 0.004, `peak ${v}`);
  check('no errors with sound on', !said.length, said[0]);
  await c.close();
}

{ // Saving: progress survives a reload, and starting again keeps settings.
  const { page, said, c } = await open('?test&q=0');
  await ready(page);
  await page.evaluate(() => { profile.stage('preschool').finished = true; profile.stage('preschool').visited = true; profile.stage('preschool').stars.x = 3; profile.data.text = 1.2; profile.save(); });
  await page.reload(); await ready(page); await page.waitForTimeout(300);
  check('progress is still there after a reload', await page.evaluate(() => profile.totalStars() === 3 && /Continue to Primary/.test(document.querySelector('.menu').textContent) && document.documentElement.style.getPropertyValue('--text') === '1.2'), await page.evaluate(() => document.querySelector('.menu .go').textContent));
  const kept = await page.evaluate(() => Object.keys(localStorage)), cookies = await c.cookies();
  check('one saved item and no cookies', kept.length === 1 && !cookies.length, kept.join());
  // Losing the graphics card: saves, then starts again.
  await Promise.all([page.waitForEvent('load', { timeout: 20000 }), page.evaluate(() => { profile.stage('primary').visited = true; engine.renderer.getContext().getExtension('WEBGL_lose_context').loseContext(); })]);
  await ready(page);
  check('it comes back after the graphics card is lost', await page.evaluate(() => profile.data.stages.primary?.visited === true));
  check('no errors while saving', !said.filter((s) => !/context lost/i.test(s)).length, said[0]);
  await c.close();
}

{ // A shaky connection: the first try of half the files fails, some by dropping out and some with an unwell server.
  const seen = new Set(); let dropped = 0;
  const { page, c } = await open('?test&nosave&q=0', { before: (p) => p.route(/\/a\//, (r) => { const u = r.request().url(), n = [...u].reduce((s, x) => s + x.charCodeAt(0), 0); if (!seen.has(u) && n % 2) { seen.add(u); dropped++; return n % 4 === 1 ? r.abort('connectionreset') : r.fulfill({ status: 503, body: '' }); } return r.continue(); }) });
  await ready(page);
  check('the title comes up on a shaky connection', true, `${dropped} files failed first time`);
  await page.mouse.click(1100, 300);
  await page.evaluate(() => { game.stageId = 'primary'; game.enterStage('primary'); }); await page.waitForTimeout(900); await ready(page); await page.waitForTimeout(4000);
  const s = await page.evaluate(() => ({ people: game.cast.filter((p) => p.body).length, cast: game.cast.length, missing: game.scenery.filter((g) => !g.children?.length && g.isGroup).length, scenery: game.scenery.length, squares: engine.city.shown.size, bare: [...engine.city.shown.values()].filter((q) => !q.pic).length, music: sound.tracks.some((t) => t.music && t.node) }));
  check('and everyone, every room and the music still turn up', s.people === s.cast && !s.missing && s.squares > 2 && !s.bare && s.music, `${JSON.stringify(s)}, ${dropped} failed`);
  await page.evaluate(() => { game.skipTalk(); game.open('map'); }); await page.waitForTimeout(3500);
  await c.close();
}

{ // Straight to the guide.
  const { page, said, c } = await open('?test&nosave&q=0#guide/primary');
  await ready(page); await page.waitForTimeout(500);
  check('a link to the guide opens at that stage', await page.evaluate(() => game.panel === 'guide' && document.querySelector('.guide .main h3').textContent.includes('Primary')), await page.evaluate(() => document.querySelector('.guide .main h3')?.textContent));
  await page.keyboard.press('Tab'); await page.keyboard.press('Tab');
  check('Tab stays inside the panel', await page.evaluate(() => !!document.activeElement.closest('.sheet')));
  await page.keyboard.press('Escape'); await page.waitForTimeout(300);
  check('Escape closes it', await page.evaluate(() => !game.panel && !document.querySelector('.sheet')));
  const names = await page.evaluate(() => [...document.querySelectorAll('button, a, input')].filter((e) => !(e.getAttribute('aria-label') || e.textContent.trim() || e.title || e.labels?.length)).length);
  check('every button and link has a name', names === 0, `${names} without`);
  check('no errors in the guide', !said.length, said[0]);
  await c.close();
}

{ // No 3D at all: a message, and the guide still works.
  const { page, said, c } = await open('', { before: (p) => p.addInitScript(() => { const was = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : was.call(this, k, ...a); }; }) });
  await page.waitForSelector('.sorry', { timeout: 15000 });
  await page.click('.sorry button'); await page.waitForSelector('.sheet .fact', { timeout: 5000 });
  await page.click('.guide nav button:nth-child(3)'); await page.waitForTimeout(200);
  check('without 3D, the guide still opens', await page.evaluate(() => document.querySelectorAll('.guide .fact').length > 3), await page.evaluate(() => document.querySelector('.guide .main h3').textContent));
  await page.keyboard.press('Escape'); await page.waitForTimeout(200);
  check('and closes', await page.evaluate(() => !document.querySelector('.sheet')));
  check('without errors', !said.length, said[0]);
  await c.close();
}

{ // The railway never arrives: the bus still runs, and nobody is offered a train.
  const { page, said, c } = await open('?test&nosave&q=0', { before: (p) => p.route(/map\/rail\.(json|z)/, (r) => r.abort('connectionreset')) });
  await ready(page); await page.waitForTimeout(6000);
  check("without the railway, the title doesn't offer the MRT", await page.evaluate(() => !game.metro && game.by === 'bus' && !/MRT</.test(document.querySelector('.menu').innerHTML)));
  await page.evaluate(() => { profile.data.by = 'mrt'; game.start(); }); await page.waitForTimeout(900); await ready(page);
  check('and the journey goes by bus', await page.evaluate(() => game.mode === 'ride' && !game.railed && game.bus.remaining > 100));
  await page.evaluate(() => game.explore()); await page.waitForTimeout(900); await ready(page); await page.keyboard.press('4'); await page.waitForTimeout(800);
  check('and exploring has no MRT', await page.evaluate(() => game.travel === 'fly' && !/>MRT</.test(document.querySelector('.how').innerHTML)));
  check('without errors of its own', !said.filter((s) => !/Failed to load|net::/.test(s)).length, said.find((s) => !/Failed to load|net::/.test(s)));
  await c.close();
}

{ // The bike's rides never arrive: the bus still runs, and nobody is offered a bike.
  const { page, said, c } = await open('?test&nosave&q=0', { before: (p) => p.route(/map\/(bike\.json|cycle\.z)/, (r) => r.abort('connectionreset')) });
  await ready(page); await page.waitForTimeout(9000);
  check("without its rides, the title doesn't offer the bike", await page.evaluate(() => !game.cycle.rides && !/Bike</.test(document.querySelector('.menu').innerHTML)));
  await page.evaluate(() => { profile.data.by = 'bike'; game.start(); }); await page.waitForTimeout(900); await ready(page);
  check('and the journey goes by bus', await page.evaluate(() => game.mode === 'ride' && !game.biked && game.bus.remaining > 100));
  await page.evaluate(() => game.explore()); await page.waitForTimeout(900); await ready(page); await page.keyboard.press('5'); await page.waitForTimeout(800);
  check('and exploring has no bike', await page.evaluate(() => game.travel === 'fly' && !/>Cycle</.test(document.querySelector('.how').innerHTML)));
  check('without errors of its own', !said.filter((s) => !/Failed to load|net::/.test(s)).length, said.find((s) => !/Failed to load|net::/.test(s)));
  await c.close();
}

{ // The airport never arrives: nobody is offered a plane, and the stop for students from overseas is still there, by bus.
  const { page, said, c } = await open('?test&nosave&q=0', { before: (p) => p.route(/map\/air\.(json|z)/, (r) => r.abort('connectionreset')) });
  await ready(page); await page.waitForTimeout(9000);
  check("without the airport, the title doesn't offer the flight", await page.evaluate(() => !game.planes && !/Fly in/.test(document.querySelector('.menu').innerHTML)));
  await page.evaluate(() => game.rideTo('overseas')); await page.waitForTimeout(900); await ready(page);
  check('and that stop is reached by bus', await page.evaluate(() => game.mode === 'ride' && game.stageId === 'overseas' && !game.flying && game.bus.remaining > 100));
  await page.evaluate(() => game.explore()); await page.waitForTimeout(900); await ready(page); await page.keyboard.press('6'); await page.waitForTimeout(800);
  check('and exploring has no plane', await page.evaluate(() => game.travel === 'fly' && !/>Plane</.test(document.querySelector('.how').innerHTML)));
  check('without errors of its own', !said.filter((s) => !/Failed to load|net::/.test(s)).length, said.find((s) => !/Failed to load|net::/.test(s)));
  await c.close();
}

{ // Nothing leaves for anywhere else.
  const outside = [], { page, c } = await open('?test&nosave&q=0', { before: (p) => p.on('request', (r) => { if (!r.url().startsWith(new URL(url).origin) && !/^(blob|data):/.test(r.url())) outside.push(r.url()); }) });
  await ready(page); await page.evaluate(() => { game.open('credits'); }); await page.waitForTimeout(800);
  check('nothing is fetched from, or sent to, any other site', !outside.length, outside[0]);
  await c.close();
}
await browser.close();
console.log(failed ? `${failed} FAILED` : 'all fine');
process.exit(failed ? 1 : 0);
