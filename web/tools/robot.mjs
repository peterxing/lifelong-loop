// Plays the browser game by itself and takes pictures:
//   node tools/robot.mjs <out folder> tour|stops|panels|play|touch|mrt|bike|air|paths|speed [name ...] [--q=1] [--size=1280x720] [--url=http://localhost:5731/] [--browser=firefox|webkit]
// tour: one picture of every screen. stops: every stop and room. panels: everything that opens over the game.
// play: the whole journey with the keyboard, start to finish. touch: the first stop with fingers. mrt: every ride by train, and two free ones.
// bike: every ride by bike, and free ones. air: from overseas, start to finish, and flying in Explore. paths: a while on each of the island's named cycling paths. speed: how long frames take.
// Needs the dev server (npm run dev) and Microsoft Edge. Exits with 1 if anything went wrong.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { chromium, firefox, webkit } from 'playwright-core';

const args = process.argv.slice(2), opt = Object.fromEntries(args.filter((a) => a.startsWith('--')).map((a) => a.slice(2).split(/=(.*)/s))), [out, job = 'tour', ...only] = args.filter((a) => !a.startsWith('--'));
const [w, h] = (opt.size ?? '1280x720').split('x').map(Number), phone = job === 'touch' || 'touch' in opt, problems = [], edge = !opt.browser;
mkdirSync(out, { recursive: true });

const browser = edge ? await chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--hide-scrollbars', '--mute-audio', ...('smooth' in opt ? [] : ['--disable-gpu-vsync', '--disable-frame-rate-limit'])] })
  : opt.browser === 'firefox' ? await firefox.launch({ headless: true, firefoxUserPrefs: { 'webgl.force-enabled': true, 'media.volume_scale': '0.0' } }) : await webkit.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: phone, ...(opt.browser === 'firefox' ? {} : { isMobile: phone }), deviceScaleFactor: Number(opt.dpr ?? 1), reducedMotion: 'calm' in opt ? 'reduce' : 'no-preference' });
const page = await context.newPage(), began = Date.now();
await page.addInitScript(() => performance.setResourceTimingBufferSize(9000));  // or the count of what was downloaded stops at 250 files
const wrong = (s) => { problems.push(s); console.log('  PROBLEM', s); };
// What Firefox says about its own way of doing things isn't a fault in the game.
const chatter = /GPU stall|GL Driver Message|lazy initialization|no further warnings will be reported|WEBGL_debug_renderer_info is deprecated|KHR_parallel_shader_compile|Depth texture comparison requests/;
page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !chatter.test(m.text())) wrong(`[${m.type()}] ${m.text().slice(0, 900)}`); });
page.on('pageerror', (e) => wrong(`[page] ${String(e.stack ?? e).slice(0, 1200)}`));
page.on('requestfailed', (r) => { if (!/ERR_ABORTED/.test(r.failure()?.errorText)) wrong(`[net] ${r.url()} ${r.failure()?.errorText}`); });
page.on('response', (r) => { if (r.status() >= 400) wrong(`[net] ${r.status()} ${r.url()}`); });
// The game loads itself again if the graphics card lets go of it. A player keeps their place, but it shouldn't happen here.
let loads = 0;
page.on('framenavigated', (f) => { if (f === page.mainFrame() && ++loads > 1) wrong('the page loaded itself again'); });
await page.addInitScript(() => addEventListener('webglcontextlost', (e) => console.warn(`the graphics card let go: ${e.statusMessage || 'no reason given'}`), true));

const run = (f, a) => page.evaluate(f, a), sleep = (ms) => page.waitForTimeout(ms), want = (name) => !only.length || only.some((o) => name.includes(o));
/** Everything downloaded so far, counting each file once: some are asked for again later, and come from the browser's own store. */
const fetched = () => run(() => +([...new Map(performance.getEntriesByType('resource').map((r) => [r.name, r.encodedBodySize])).values()].reduce((n, b) => n + b, 0) / 1e6).toFixed(1));
/** Waits until the curtain is open again. */
const settle = async (ms = 900) => { await page.waitForFunction(() => window.game && !game.waiting && !game.middle && game.fade < 0.01, null, { timeout: 90000 }).catch(() => wrong('the curtain never opened')); await sleep(ms); };
let count = 0;
const snap = async (name) => {
  await page.screenshot({ path: join(out, `${name}.jpg`), type: 'jpeg', quality: 86 });
  // Nothing should poke out of the window, and no two things that can be pressed should sit on top of each other.
  const bad = await run(() => {
    const W = innerWidth, H = innerHeight, found = [], shown = [...document.querySelectorAll('#ui button, #ui a, #ui input, #ui h1, #ui h2, #ui p')].filter((e) => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && !e.closest('.unseen, .curtain, .scroll, .route, .mark, .title, .tags') && !e.closest('[inert]')), say = (e) => `${e.tagName.toLowerCase()}.${e.className} "${(e.textContent || e.title || '').slice(0, 30)}"`, boxes = shown.map((e) => [e, e.getBoundingClientRect()]).filter(([, r]) => r.width && r.height);
    for (const [e, r] of boxes) if (r.left < -1 || r.top < -1 || r.right > W + 1 || r.bottom > H + 1) found.push(`off the screen: ${say(e)} ${[r.left, r.top, r.right, r.bottom].map(Math.round)}`);
    const keys = boxes.filter(([e]) => /^(BUTTON|INPUT)$/.test(e.tagName));
    for (let i = 0; i < keys.length; i++) for (let j = i + 1; j < keys.length; j++) { const [a, p] = keys[i], [b, q] = keys[j]; if (!a.contains(b) && !b.contains(a) && Math.min(p.right, q.right) - Math.max(p.left, q.left) > 3 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 3) found.push(`overlap: ${say(a)} and ${say(b)}`); }
    if (game.panel && ui.curtain.style.visibility === 'visible' && !ui.panelHost.matches('.over')) found.push(`the curtain is in front of the ${game.panel}`);
    return found.slice(0, 6);
  });
  for (const b of bad) wrong(`${name}: ${b}`);
  count++;
};
const finish = async (mode, ms = 0) => { await page.waitForFunction((m) => game.mode === m, mode, { timeout: 60000 }).catch(async () => wrong(`never reached ${mode}, still in ${await run(() => game.mode)}`)); if (ms) await sleep(ms); };
/** Waits for something to be true in the game. */
const until = async (what, f, ms = 240000, a) => { for (const end = Date.now() + ms; !(await run(f, a)); await sleep(60)) if (Date.now() > end) { wrong(`never happened: ${what}`); return; } };

await page.goto(`${opt.url ?? 'http://localhost:5731/'}?test&nosave&q=${opt.q ?? 1}${opt.hash ? '#' + opt.hash : ''}`);
await settle(1500);
const first = await run(() => ({ card: (() => { const g = engine.renderer.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); return x && g.getParameter(x.UNMASKED_RENDERER_WEBGL); })(), files: performance.getEntriesByType('resource').length, programs: engine.renderer.info.programs.length }));
console.log(`up after ${((Date.now() - began) / 1000).toFixed(1)} s, ${await fetched()} MB,`, JSON.stringify(first));

/** Answers for the current room: the good one everywhere. */
const good = () => run(() => ({ notice: game.what.notice.options.findIndex((o) => o.good), picks: game.what.picks.map((p) => p.options.findIndex((o) => o.good)) }));
const STOPS = ['preschool', 'primary', 'secondary', 'jc', 'polytechnic', 'ite', 'university', 'research', 'alumni', 'adult', 'overseas'];

const jobs = {
  async tour() {
    for (let i = 0; i < 6; i++) if (want(`a${i + 1}_title`)) { await run((i) => { game.shot = i; game.shotClock = 0; game.waiting = true; game.fade = 1; game.fadeGoal = 0; game.frames = 0; game.waitClock = 0; }, i); await settle(1200); await snap(`a${i + 1}_title`); }
    if (['b', 'ride'].some(want) || only.some((o) => o.startsWith('b'))) {
      await run(() => game.rideTo('preschool'));
      await sleep(700); await settle(1500); await snap('b1_ride_start');
      await page.keyboard.down('KeyW'); await sleep(9000); await snap('b2_ride_going');
      await page.keyboard.press('KeyC'); await sleep(700); await snap('b3_ride_high');
      await page.keyboard.press('KeyC'); await sleep(700); await snap('b4_ride_inside');
      await page.keyboard.press('KeyC'); await page.keyboard.up('KeyW');
      await run(() => { const b = game.bus, R = b.route, p = R.at(-28), q = R.at(-24); b.place(p[0], p[1], ((x, y) => { const l = Math.hypot(x, y); return [x / l, y / l]; })(q[0] - p[0], q[1] - p[1])); game.jump = true; });
      await sleep(1200); await snap('b5_ride_near');
    }
    const s = only.find((o) => o.startsWith('at='))?.slice(3) ?? 'preschool';
    await run((s) => { game.stageId = s; game.enterStage(s); }, s);
    await sleep(700); await settle(2500); await snap('c1_talk');
    await run(() => { game.nextLine(); game.nextLine(); }); await sleep(2500); await snap('c2_talk');
    await run(() => game.skipTalk()); await sleep(500); await settle(1500); await snap('d1_walk');
    await run(() => game.openRoom(0)); await sleep(2600); await snap('e1_room_talk');
    await run(() => game.skipTalk()); await sleep(1600); await snap('e2_notice');
    let a = await good();
    await run((i) => game.chooseNotice(i), (a.notice + 1) % 3); await sleep(700); await snap('e3_notice_wrong');
    await run(() => game.afterNotice()); await sleep(700); await snap('e4_design');
    for (let i = 0; i < 3; i++) { await run(([i, k]) => game.choosePick(i, k), [i, a.picks[i]]); await sleep(300); if (i === 0) await snap('e5_design_picked'); await run(() => game.pickDone()); await sleep(300); }
    await sleep(500); await snap('e6_dials');
    await run(() => game.runLoop()); await sleep(4200); await snap('e7_loop');
    await finish('check', 1200); await snap('e8_check');
    await run(() => game.adjustLoop(true)); await sleep(3500); await snap('e9_loop_late');
    await finish('result', 1400); await snap('f1_result');
    await run(() => document.querySelector('.board').scrollTo(0, 1e5)); await sleep(300); await snap('f2_result_end');
    await run(() => game.closeLoop()); await sleep(1400); await snap('f3_walk_after');
    await run(() => game.leaveStage()); await sleep(400); await run(() => game.skipTalk()); await sleep(900); await snap('g1_recall');
    await run(() => game.answerRecall(0)); await sleep(700); await snap('g2_recall_answered');
    await run(() => game.afterRecall()); await sleep(1300); await snap('g3_stamp');
    await run(() => game.explore()); await sleep(900); await settle(2000); await snap('h1_explore_fly');
    await run(() => { document.querySelector('.results button')?.click(); }); await sleep(7500); await snap('h2_explore_found');
    await run(() => game.setTravel('drive')); await sleep(3500); await snap('h3_explore_drive');
    await run(() => game.setTravel('walk')); await sleep(2500); await snap('h4_explore_walk');
    await run(() => { game.sky.setHour(20); game.sky.setWeather('rain', 0.1); }); await sleep(2500); await snap('h5_explore_rain');
  },

  /** How long each frame takes, with nothing holding it back, in the scenes that work the graphics card hardest. */
  async speed() {
    const time = (ms = 2500) => run((ms) => new Promise((done) => { const all = [], t0 = performance.now(); let last = t0; const f = (t) => { all.push(t - last); last = t; if (t - t0 < ms) requestAnimationFrame(f); else { all.sort((a, b) => a - b); const at = (q) => +all[Math.floor((all.length - 1) * q)].toFixed(1); done([at(0.5), at(0.95), at(1), engine.renderer.info.render.calls, Math.round(engine.renderer.info.render.triangles / 1000)]); } }; requestAnimationFrame(f); }), ms);
    const say = (name, r) => console.log(`  ${name.padEnd(14)} middle ${r[0]} ms, slowest twentieth ${r[1]} ms, worst ${r[2]} ms, ${r[3]} draws, ${r[4]}k triangles`);
    for (const i of [0, 1, 3, 4]) { await run((i) => { game.shot = i; game.shotClock = 0; game.waiting = true; game.fade = 1; game.fadeGoal = 0; game.frames = 0; game.waitClock = 0; }, i); await settle(1200); say(`title ${i + 1}`, await time()); }
    await run(() => game.rideTo('preschool')); await sleep(700); await settle(800);
    await page.keyboard.down('KeyW'); await sleep(2500); say('driving', await time(6000)); await page.keyboard.up('KeyW');
    await run(() => game.skipRide()); await sleep(700); await settle(800); say('talking', await time());
    await run(() => game.skipTalk()); await sleep(500); await settle(800); say('plaza', await time());
    await run(() => { game.openRoom(0); game.skipTalk(); }); await sleep(1500); say('room', await time());
    await run(() => game.explore()); await sleep(900); await settle(1500); say('flying still', await time());
    await run(() => game.flyTo(2360, -8700, 160)); await sleep(1500); say('flying fast', await time(6000)); await sleep(4000); say('the Bay', await time());
    await run(() => { game.sky.setHour(20); game.sky.setWeather('rain', 0.1); }); await sleep(2000); say('rain at night', await time());
    await run(() => { game.sky.setHour(16.5); game.sky.setWeather('clear', 0.1); game.explore('mrt'); }); await sleep(900); await settle(4500); say('map of lines', await time());
    for (const [line, station, what] of [['EW', 'Clementi', 'viaduct'], ['NE', 'Serangoon', 'tunnel'], ['PG', 'Cove', 'LRT']]) {
      await run(([l, n]) => { const s = game.rail.stations.find((x) => x.name === n); game.overlook(s, game.rail.lines[l]); game.toPlatform(s.stops.find((q) => q.service.line.id === l && game.rail.after(q))); }, [line, station]);
      await sleep(900); await settle(600); say(`${what}: waiting`, await time());
      await until('the doors open', () => game.metro.phase === 'here' && game.metro.doors > 0.9); await run(() => game.metro.board());
      await until('under way', () => game.metro.phase === 'ride' && game.metro.kmh > 30); say(`${what}: seat`, await time(4000));
      for (const [i, name] of [[1, 'front'], [2, 'outside'], [3, 'above']]) { await run((i) => game.metro.setView(i), i); await sleep(900); say(`${what}: ${name}`, await time()); }
      await run(() => game.toMap()); await sleep(900); await settle(900);
    }
    await run(() => game.rideTo('alumni', 'bike')); await sleep(900); await settle(900); await page.keyboard.down('KeyW'); await sleep(3000); say('bike: eyes', await time(5000));
    for (const [i, name] of [[1, 'behind'], [2, 'further']]) { await run((i) => game.cycle.setView(i), i); await sleep(900); say(`bike: ${name}`, await time()); }
    await page.keyboard.up('KeyW');
  },

  /** The MRT: every ride of the story, answered well, and then two free rides: on, faster, at the controls, off and out. */
  async mrt() {
    const key = (k) => page.keyboard.press(k), tap = async (what, name, by) => {
      if (by && !phone) return key(by);
      const b = (typeof name === 'string' ? page.locator(name) : page.getByRole('button', { name })).locator('visible=true').first();
      await (phone ? b.tap({ timeout: 9000 }) : b.click({ timeout: 9000 })).catch((e) => wrong(`${what}: ${String(e).slice(0, 260)}`));
    };
    await until('the railway', () => !!game.metro);
    if (want('choose')) { await tap('take the MRT', /^MRT$/); await sleep(300); await snap('m_title'); if (await run(() => game.by) !== 'mrt') wrong('the title did not switch to the MRT'); }
    for (const id of await run(() => Object.keys(game.rail.rides))) {
      if (!want(id)) continue;
      const t0 = Date.now();
      await run((id) => { profile.data.by = 'mrt'; game.rideTo(id, 'mrt', true); }, id); await sleep(700); await settle(700); await snap(`m_${id}_1_ask`);
      const i = await run(() => game.metro.tale.options.findIndex((o) => o.good));
      await tap('answer', `.choices .choice:nth-child(${i + 1})`, `Digit${i + 1}`); await sleep(500); await snap(`m_${id}_2_right`);
      await tap('wait for the train', '.forward', 'Enter');
      await until(`${id}: somebody who needs the seat`, () => game.metro.tale?.seat === 'asked'); await sleep(1000); await snap(`m_${id}_3_seat`);
      await tap('give up the seat', /Have my seat/, 'KeyE'); await sleep(300);
      if (await run(() => game.metro.tale.seat) !== 'given') wrong(`${id}: the seat wasn't given`);
      await until(`${id}: talk on the way`, () => game.metro.phase === 'ride' && game.metro.tale.said && game.metro.left() / game.metro.tale.total < 0.55); await sleep(900); await snap(`m_${id}_4_talk`);
      await run(() => { window.hurry = 6; }); await finish('talk'); await run(() => { window.hurry = 1; });
      const stars = await run(() => game.rideStars);
      if (stars !== 3) wrong(`${id}: a good ride only got ${stars} stars`);
      console.log(`  ${id}: ${stars} stars (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
      await settle(300);
    }
    if (want('free')) for (const [line, station] of [['NS', 'Bishan'], ['PG', 'Oasis']]) {
      const n = `n_${line}`, until_ = (p, f) => until(`${line}: ${p}`, f);
      await run(() => game.explore('mrt')); await sleep(900); await settle(1500);
      await run(([l, s]) => game.overlook(game.rail.stations.find((x) => x.name === s), game.rail.lines[l]), [line, station]); await sleep(5000); await snap(`${n}_1_map`);
      if (phone) { await tap('the list', '.finds'); await sleep(500); await snap(`${n}_2_list`); await tap('the list', '.finds'); await sleep(300); }
      await tap('a train', '.found .way'); await sleep(900); await settle(900); await snap(`${n}_3_platform`);
      await until_('doors open', () => game.metro.phase === 'here' && game.metro.doors > 0.85); await sleep(200); await snap(`${n}_4_doors`);
      await tap('get on', /Get on/, 'KeyE'); await until_('under way', () => game.metro.phase === 'ride' && game.metro.kmh > 25); await snap(`${n}_5_seat`);
      await tap('faster', /Faster/, 'KeyF');
      for (const v of ['front', 'outside', 'above']) { await tap('view', '.tools button', 'KeyC'); await sleep(1800); await snap(`${n}_6_${v}`); }
      await until_('the next station', () => game.metro.phase === 'stop'); await tap('take the controls', /Take the controls/, 'KeyR'); await until_('away again', () => game.metro.phase === 'ride');
      // Drive to the mark: power until it's time, then brake.
      let now = '';
      const hold = async (k) => { if (k === now) return; for (const [name, on] of [[now, false], [k, true]]) if (name) { if (phone) await run(([n, on]) => { input.held[n] = on ? 1 : 0; }, [name, on]); else await page.keyboard[on ? 'down' : 'up'](name === 'gas' ? 'KeyW' : 'KeyS'); } now = k; };
      for (const end = Date.now() + 170000; await run(() => game.metro.phase === 'ride');) {
        if (Date.now() > end) { wrong(`${line}: never came to a stop`); break; }
        const [left, v] = await run(() => [game.metro.target - game.metro.d, game.metro.speed]), need = v * v / 2 / Math.max(left - 0.2, 0.1);
        await hold(left < -0.4 || need > 1 ? 'brake' : need < 0.75 && (v < 3 || need < 0.55) ? 'gas' : ''); await sleep(30);
        if (!('half' in opt) && v > 9 && left > 300) { opt.half = ''; await snap(`${n}_7_drive`); }
      }
      delete opt.half; await hold(''); await sleep(1800); await snap(`${n}_8_stopped`);
      await tap('get off', /Get off here/, 'KeyE'); await until_('off', () => game.metro.phase === 'off'); await sleep(2500); await snap(`${n}_9_off`);
      await tap('another train', '.exitcard .way:last-child'); await sleep(900); await settle(600); if (await run(() => game.metro.phase) !== 'wait' && await run(() => game.metro.phase) !== 'here') wrong(`${line}: changing trains didn't work`);
      await tap('leave', /Leave the [ML]RT/); await sleep(900); await settle(900);
      await run(() => game.walkOut(game.metro.station.exits[0] ?? null)); await sleep(900); await settle(900); await snap(`${n}_z_walk`);
    }
  },

  /** By bike: every ride of the story, ridden with care, and then free ones: along a path, from the list, off the path, and on foot again. */
  async bike() {
    const key = (k) => page.keyboard.press(k), tap = async (what, name, by) => {
      if (by && !phone) return key(by);
      const b = (typeof name === 'string' ? page.locator(name) : page.getByRole('button', { name })).locator('visible=true').first();
      await (phone ? b.tap({ timeout: 9000, force: name === '.pedal.ring' }) : b.click({ timeout: 9000 })).catch((e) => wrong(`${what}: ${String(e).slice(0, 260)}`));  // the bell never keeps still when it wants to be rung
    };
    let gas = false, brake = false;
    const hold = async (g, b) => {
      if (g !== gas) { gas = g; if (phone) await run((v) => { input.held.gas = v; }, +g); else await page.keyboard[g ? 'down' : 'up']('KeyW'); }
      if (b !== brake) { brake = b; if (phone) await run((v) => { input.held.brake = v; }, +b); else await page.keyboard[b ? 'down' : 'up']('KeyS'); }
    };
    const look = () => run(() => { const c = game.cycle, b = c.bike, t = c.tale; return { mode: game.mode, phase: c.phase, hint: c.hint, s: c.s, share: c.s / c.total, left: c.left, v: b.speed, gate: c.gate ? c.gate.a - c.s : 99, heard: !!c.block?.heard, rung: c.rung, said: c.said, off: Math.abs(c.off), up: b.z - game.world.ground(b.x, b.y), high: t && c.spot(c.s).h, done: t?.done, slips: c.slips.join(), wall: game.world.insideBlock(b.x, b.y) }; });
    await until('the rides', () => !!game.cycle.rides);
    if (want('choose')) { await tap('go by bike', /^Bike$/); await sleep(300); await snap('b_title'); if (await run(() => game.by) !== 'bike') wrong('the title did not switch to the bike'); }
    for (const id of await run(() => Object.keys(game.cycle.rides))) {
      if (!want(id)) continue;
      const t0 = Date.now(), shots = new Set(), pic = async (n) => { if (!shots.has(n)) { shots.add(n); await snap(`b_${id}_${n}`); } };
      await run((id) => { profile.data.by = 'bike'; game.rideTo(id, 'bike', true); }, id); await sleep(700); await settle(700); await pic('1_start');
      await run((h) => { window.hurry = h; }, Number(opt.hurry ?? 2));
      await run(() => { const c = game.cycle; window.drawn = 0; window.since = c.clock; c.bike.tell = function (...a) { const was = this.shown; Object.getPrototypeOf(this).tell.apply(this, a); drawn += this.shown !== was; }; });
      let off = 0, stuck = 0, last = -1;
      for (const end = Date.now() + 400000; ;) {
        const q = await look();
        if (q.mode !== 'ride' || !q.phase || q.done) break;
        if (Date.now() > end || stuck > 400) { wrong(`${id}: the bike got stuck ${Math.round(q.left)} m from the end`); await snap(`stuck_${id}`); await run(() => game.skipRide()); break; }
        const room = q.v * q.v / 5 + 1.6, stop = (q.hint === 'gate' && q.gate < room + 5.5) || q.hint === 'scan' || (q.left < room - 1.2);
        await hold(!stop, stop && q.v > 0.05);
        if (q.hint === 'bell' && !q.heard && q.rung > 0.6) { await pic('2_bell'); await tap('the bell', '.pedal.ring', 'KeyH'); }
        if (q.hint === 'gate' && q.v < 0.4) await pic('3_stop');
        if (q.said && q.share > 0.4 && q.v > 3) await pic('4_talk');
        if (q.hint === 'scan' && q.v < 0.1) { await pic('5_box'); await tap('scan', /Scan the code/, 'KeyF'); await sleep(200); }
        off = Math.max(off, q.off); stuck = Math.abs(q.s - last) < 0.02 ? stuck + 1 : 0; last = q.s;
        if (q.wall) wrong(`${id}: inside a wall at ${Math.round(q.s)} m`);
        if (Math.abs(q.up - q.high) > 0.7) wrong(`${id}: ${(q.up - q.high).toFixed(1)} m off the path at ${Math.round(q.s)} m`);
        await sleep(30);
      }
      await hold(false, false); await run(() => { window.hurry = 4; });
      await finish('talk'); await run(() => { window.hurry = 1; });
      const [stars, slips, often] = await run(() => [game.rideStars, game.cycle.slips.join(), drawn / (game.cycle.clock - since)]);
      if (stars !== 3) wrong(`${id}: a careful ride only got ${stars} stars`);
      if (often > 4) wrong(`${id}: the handlebar display was redrawn ${often.toFixed(0)} times a second, so its number must be flickering`);
      console.log(`  ${id}: ${stars} stars, at most ${off.toFixed(1)} m off the line, display redrawn ${often.toFixed(1)} times a second${slips ? `, slips: ${slips}` : ''} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
      await settle(300);
    }
    if (want('free')) {
      const where = () => run(() => { const b = game.cycle.bike; return [b.x, b.y]; }), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
      await run(() => game.explore('fly')); await sleep(900); await settle(900);
      await tap('cycle', /^Cycle/, 'Digit5'); await sleep(900); await settle(1200);
      if (await run(() => game.travel) !== 'cycle') wrong('exploring did not change to the bike');
      await snap('c_1_start');
      const kindly = async (what, f) => { for (const end = Date.now() + 120000; !(await run(f)); await sleep(80)) { if (Date.now() > end) { wrong(`never happened: ${what}`); return; } if (await run(() => game.cycle.hint === 'bell' && !game.cycle.block?.heard && game.cycle.rung > 0.6)) await tap('the bell', '.pedal.ring', 'KeyH'); } };
      const a = await where(); await hold(true, false); await kindly('six seconds of riding', () => game.cycle.trip.t > 6); await snap('c_2_riding'); await kindly('fifteen seconds of riding', () => game.cycle.trip.t > 15); const b = await where();
      if (far(a, b) < 30) wrong(`fifteen seconds of pedalling only went ${far(a, b).toFixed(0)} m`);
      if (!(await run(() => [0, 1, 2].includes(game.cycle.kind)))) wrong('the bike left the path by itself');
      await hold(false, true); await until('standing still', () => Math.abs(game.cycle.bike.speed) < 0.1); await hold(false, false);
      await tap('choose a path', /Choose a path/); await sleep(500); await snap('c_3_list');
      await page.locator('.paths .find').fill('rail corridor'); await sleep(300); await snap('c_4_found');
      await tap('the path', '.paths .results button'); await sleep(900); await settle(1500); await snap('c_5_path');
      if (!/Rail Corridor/.test(await run(() => game.cycle.paths.near(...game.cycle.at, 9)?.line.name ?? ''))) wrong('the list went to a different path');
      const from = await run(() => game.cycle.trip.d); await hold(true, false); await kindly('off along the path', () => game.cycle.trip.d > 25); await hold(false, false);
      if (from > 1) wrong('the new ride did not start from nothing');
      for (const v of ['behind', 'far']) { await tap('view', '.touchpad .side .b', 'KeyC'); await sleep(1500); await snap(`c_6_${v}`); }
      await tap('view', '.touchpad .side .b', 'KeyC'); await sleep(500);
      await run(() => game.open('map')); await sleep(1300); await snap('c_7_map'); await run(() => game.open('')); await sleep(300);
      for (const [how, k] of [['drive', 1], ['walk', 2], ['cycle', 5], ['fly', 3], ['cycle', 5]]) { await run((how) => game.setTravel(how), how); await sleep(1200); await settle(500); if (await run(() => game.travel) !== how) wrong(`could not change to ${how} (${k})`); if (await run(() => game.cycle.on) !== (how === 'cycle')) wrong(`the bike is ${how === 'cycle' ? 'missing' : 'still there'} in ${how}`); }
      await snap('c_8_again');
    }
  },

  /** From overseas, start to finish: fly in, through the arrivals hall, on by bike, bus or MRT, and the whole stop. Then somebody else's flight, and one of your own.
   *  --on=mrt|bus|bike chooses the way on. Names: story, wrong, watch, free. */
  async air() {
    const key = (k) => page.keyboard.press(k), hold = (k, on) => (phone ? run(([k, on]) => { input.held[k] = +on; }, [{ w: 'gas', s: 'brake' }[k], on]) : page.keyboard[on ? 'down' : 'up'](k === 'w' ? 'KeyW' : 'KeyS')), pull = (y) => (phone ? run((y) => { input.stick[1] = y; }, y) : page.keyboard[y ? 'down' : 'up']('KeyW'));
    const tap = async (what, name, by) => {
      if (by && !phone) return key(by);
      const b = (typeof name === 'string' ? page.locator(name) : page.getByRole('button', { name })).locator('visible=true').first();
      await (phone ? b.tap({ timeout: 9000 }) : b.click({ timeout: 9000 })).catch((e) => wrong(`${what}: ${String(e).slice(0, 260)}`));
    };
    const land = async (n) => {
      await run(() => { window.hurry = 4; }); await until(`${n}: time for the wheels`, () => game.pilot.hint === 'gear' || game.pilot.p.gearGoal > 0.5); if (await run(() => game.pilot.hint === 'gear')) await tap('wheels', /Put the wheels down/, 'KeyF');
      await until(`${n}: over the runway`, () => game.pilot.hint === 'flare'); await run(() => { window.hurry = 1; }); await pull(1); await until(`${n}: wheels on the ground`, () => game.pilot.p.ground); await pull(0); await snap(`a_${n}_down`);
      await hold('s', true); await until(`${n}: slow`, () => game.pilot.phase !== 'down' && (game.pilot.phase !== 'mine' || game.pilot.touched?.stopped)); await hold('s', false);
      const [stars, marks, t] = await run(() => [game.pilot.stars, game.pilot.marks, game.pilot.touched]);
      if (stars !== 3) wrong(`${n}: a careful landing only got ${stars} stars ${JSON.stringify(marks)}`);
      console.log(`  ${n}: ${stars} stars, came down at ${t.sink.toFixed(1)} m/s, ${Math.abs(t.off).toFixed(1)} m off the middle`);
    };
    await until('the planes', () => !!game.planes?.herds && !!game.cycle.rides && !!game.rail);
    if (want('story')) {
      const t0 = Date.now(), on = opt.on ?? 'bike';
      await tap('coming from overseas', /Coming from overseas/); await sleep(700); await settle(700); await snap('a_story_1_air');
      if (!(await run(() => game.flying && !!game.pilot.tale))) wrong('the title button did not start the flight');
      for (const v of ['cockpit', 'window', 'tower', 'behind']) { await tap('view', '.viewpick, .touchpad .side .b', 'KeyC'); await sleep(900); if (v !== 'behind') await snap(`a_story_2_${v}`); }
      await land('story');
      await until('the stand', () => game.pilot.phase === 'stand'); await sleep(900); await settle(1500); await snap('a_story_4_stand');
      await until('the arrivals hall', () => game.landed && game.arrivals.built); await sleep(700); await settle(1200);
      for (const step of ['gates', 'belt', 'ways']) {
        await until(`somebody says something at the ${step}`, () => !!game.arrivals.line); await snap(`a_story_5_${step}`);
        while (await run(() => !!game.arrivals.line)) { await tap('the next line', '.speech', 'Space'); await sleep(160); }
        if (step === 'ways') break;
        await until(`${step}: the question`, () => game.arrivals.asking); await sleep(1200); await snap(`a_story_6_${step}`);
        const i = await run(() => game.arrivals.step.ask.options.findIndex((o) => o.right));
        await tap('answer', `.choices .choice:nth-child(${i + 1})`, `Digit${i + 1}`); await sleep(300); await snap(`a_story_7_${step}`); await tap('go on', '.forward', 'Enter');
        await until(`${step}: what they say next`, () => !!game.arrivals.line);
        while (await run(() => !!game.arrivals.line)) { await tap('the next line', '.speech', 'Space'); await sleep(160); }
        await until(`${step}: on to the next part`, (s) => game.arrivals.step?.id !== s, 60000, step);
      }
      await sleep(1500); await snap('a_story_8_ways');
      await tap('the way on', `.way:nth-child(${['mrt', 'bus', 'bike'].indexOf(on) + 1})`, `Digit${['mrt', 'bus', 'bike'].indexOf(on) + 1}`); await sleep(700); await settle(700); await snap(`a_story_9_${on}`);
      if (await run(() => (game.railed ? 'mrt' : game.biked ? 'bike' : 'bus')) !== on) wrong(`choosing ${on} went by something else`);
      await run(() => game.skipRide()); await finish('talk'); await settle(300);
      for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) { await tap('talk', '.speech', 'Space'); await sleep(60); }
      await finish('walk'); await settle(300); await snap('a_story_a_stop');
      const got = [];
      for (let r = 0; r < await run(() => game.rooms.length); r++) {
        await run((r) => game.openRoom(r), r); await finish('talk'); await run(() => game.skipTalk()); await finish('notice', 80);
        const a = await good(), choose = async (n) => { await tap('choice', `.choices .choice:nth-child(${n})`, `Digit${n}`); await sleep(90); await tap('forward', '.forward', 'Enter'); };
        await run(() => { window.hurry = 8; });
        await choose(a.notice + 1); await finish('design', 60); for (const p of a.picks) { await choose(p + 1); await sleep(60); }
        await finish('dials', 60); await tap('run it', '.forward', 'Enter'); await finish('check', 60); await tap('check', '.forward', 'Enter'); await finish('result', 60); got.push(await run(() => game.outcome.stars)); await snap(`a_story_b_${r}`);
        await tap('done', '.forward', 'Enter'); await finish('walk', 60); await run(() => { window.hurry = 1; });
      }
      if (got.some((n) => n < 3)) wrong(`the good answers only got ${got} stars`);
      await tap('back to the bus', /Back to the (bus|MRT|bike)/, 'KeyB'); await sleep(200);
      for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) { await tap('talk', '.speech', 'Space'); await sleep(60); }
      await finish('recall', 60); await tap('recall', '.choices .choice:nth-child(1)', 'Digit1'); await sleep(90); await tap('forward', '.forward', 'Enter'); await finish('stamp', 400); await snap('a_story_c_stamp');
      const next = await run(() => [game.nextUp?.id, profile.data.stages.overseas]);
      if (next[0] !== 'university') wrong(`after the airport comes the university, not ${next[0]}`);
      console.log(`  the whole stop: rooms ${got}, landing ${next[1].ride} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
      await run(() => game.goTitle()); await sleep(900); await settle(600);
    }
    if (want('wrong')) {
      // Someone who never touches a thing still gets there, and so does someone who does it all wrong, or won't stop pulling up.
      for (const [n, stick] of [['nobody', null], ['wild', [1, -1]], ['up', [0, 0]]]) {
        await run(() => game.rideTo('overseas')); await sleep(900); await settle(500); await run((s) => { window.hurry = 6; window.push = s && setInterval(() => { if (!s[0]) input.stick = [0, 1]; else if (Math.random() < 0.3) input.stick = [s[0] * (Math.random() * 2 - 1), s[1] * (Math.random() * 2 - 1)]; }, 120); }, stick);
        await until(`${n}: at the stand`, () => game.pilot.phase === 'stand' || game.landed); await run(() => { clearInterval(window.push); input.stick = [0, 0]; window.hurry = 1; });
        const [stars, t] = await run(() => [game.pilot.stars, game.pilot.touched]);
        console.log(`  ${n}: ${stars} stars, came down at ${t.sink.toFixed(1)} m/s, ${Math.abs(t.off).toFixed(1)} m off the middle`);
        if (Math.abs(t.off) > 32) wrong(`${n}: came down off the runway`);
        await run(() => game.goTitle()); await sleep(900); await settle(400);
      }
    }
    if (want('watch')) {
      await run(() => game.explore('fly')); await sleep(900); await settle(700); await tap('plane', /^Plane$/, 'Digit6'); await sleep(900); await settle(900); await snap('a_watch_1');
      if (await run(() => game.travel) !== 'plane') wrong('exploring did not change to the plane');
      const all = await run(() => game.planes.flights.length), seen = new Set();
      for (let i = 0; i < all + 2; i++) { seen.add(await run(() => game.pilot.watch.name)); await tap('the next one', '.found .pair .b:last-child', 'KeyE'); await sleep(260); }
      if (seen.size < all - 4) wrong(`only ${seen.size} of ${all} flights could be watched`);
      await tap('the tower', '.found .pair .b:nth-child(2)', 'KeyC'); await sleep(1500); await snap('a_watch_2_tower'); await tap('the tower', '.found .pair .b:nth-child(2)', 'KeyC');
      if (phone) { await tap('the list', '.finds'); await sleep(400); await snap('a_watch_3_list'); await tap('the list', '.finds'); }
      for (const how of ['drive', 'plane', 'walk', 'plane', 'mrt', 'plane', 'cycle', 'plane', 'fly']) { await run((how) => game.setTravel(how), how); await sleep(900); await settle(400); if (await run(() => game.travel) !== how) wrong(`could not change to ${how}`); if (await run(() => game.flying) !== (how === 'plane')) wrong(`the plane is ${how === 'plane' ? 'missing' : 'still there'} in ${how}`); }
    }
    if (want('free')) {
      await run(() => game.explore('plane')); await sleep(900); await settle(900); await tap('take off', /Take off yourself/, 'Enter'); await sleep(900); await settle(700); await snap('a_free_1_ready');
      await run(() => { window.hurry = 2; }); await hold('w', true); await until('off the ground', () => !game.pilot.p.ground, 90000); await hold('w', false); await sleep(900); await snap('a_free_2_up'); await until('the wheels tuck in', () => game.pilot.p.gear < 0.1, 60000); await run(() => { window.hurry = 1; });
      for (const [n, home] of [['20C', true], ['03', false]]) {
        await run((n) => { const f = game.pilot, e = game.air.end(n), p = f.p; Object.assign(p, { ground: false, x: e.x - e.dir[0] * 6400 + 120, y: e.y - e.dir[1] * 6400, a: Math.atan2(e.dir[1], e.dir[0]) + 0.1, v: 95, path: 0, gear: 0, gearGoal: 0, nose: 0 }); p.z = game.air.high(e.x, e.y) + 330; f.end = e; f.touched = null; game.jump = true; }, n);
        await sleep(900); await land(`free_${home ? 'changi' : 'seletar'}`); await snap(`a_free_3_${n}`);
        if (await run(() => game.pilot.hint) !== 'again') wrong(`${n}: no way to take off again`);
        await run(() => { const p = game.pilot.p; p.ground = false; });
      }
      await run(() => game.explore('fly')); await sleep(900); await settle(400);
    }
  },

  /** Every named path, by someone who only pedals: where the bike gets stuck, leaves the path or runs into something. --metres=600. --part=0 --of=3 shares the work out. */
  async paths() {
    const part = Number(opt.part ?? 0), of = Number(opt.of ?? 1), most = Number(opt.metres ?? 600), tally = { stuck: 0, astray: 0, bumped: 0, ended: 0 };
    await until('the paths', () => !!game.cycle.rides); await run(() => game.explore('fly', [2350, -9750])); await sleep(900); await settle(300);
    const names = await run(async () => {
      const c = game.cycle, update = c.update.bind(c);
      await c.paths.load();
      window.log = null;
      c.update = (dt, I) => {
        const L = window.log;
        if (c.trip) c.trip.more = 1e9;  // nobody else about
        update(dt, I);
        if (!L || !c.trip) return;
        const b = c.bike, at = `${Math.round(c.trip.d)} m (${Math.round(b.x)}, ${Math.round(b.y)})`;
        L.t += dt; L.still = Math.abs(b.speed) < 0.3 && L.t > 3 ? L.still + dt : 0; L.grass = c.kind === 5 && !(c.trail.on && c.trail.gap < 2) ? L.grass + dt : 0;
        if (c.ending) L.ended = at;
        if (L.still > 3) L.stuck ??= at;
        if (L.grass > 2.2) L.astray ??= at;
        if (c.slips.at(-1) === 'bump' && c.slips.length > L.slips) L.bumped ??= at;
        L.slips = c.slips.length;
      };
      return c.list.map((q) => q.n);
    });
    for (const n of names.filter((n, i) => (only.length ? want(n) : i % of === part))) {
      await run((n) => { window.hurry = 1; window.log = null; game.rideFrom(game.cycle.list.find((q) => q.n === n)); }, n);
      await sleep(600); await until(`the start of ${n}`, () => game.cycle.trip?.d < 1); await settle(400);
      await run(() => { window.log = { t: 0, still: 0, grass: 0, slips: 0 }; input.down.add('up'); window.hurry = 4; });
      await page.waitForFunction((m) => log.stuck || log.t > 300 || game.cycle.trip.d > m || (log.ended && !game.cycle.ending), most, { timeout: 240000 }).catch(() => wrong(`${n}: never finished`));
      const L = await run(() => { const L = window.log; window.log = null; input.down.clear(); window.hurry = 1; return { ...L, d: Math.round(game.cycle.trip.d) }; });
      if (L.ended) { tally.ended++; console.log(`  ${n}: ends after ${L.ended}`); if (L.stuck) delete L.stuck; }
      for (const k of ['stuck', 'astray', 'bumped']) if (L[k]) { tally[k]++; wrong(`${n}: ${k} at ${L[k]}`); if (k === 'stuck') await snap(`stuck_${n.replace(/\W+/g, '_')}`); }
    }
    console.log(`  ${JSON.stringify(tally)}`);
  },

  async panels() {
    await run(() => { for (const k of ['privacy', 'human', 'feedback']) for (let i = 0; i < 4; i++) profile.answer(k, i % 3 !== 1); game.toasts = []; });
    for (const p of ['pause', 'settings', 'guide', 'notebook', 'map', 'credits']) if (want(p)) { await run((p) => { game.open(p); }, p); await sleep(1300); await snap(`p_${p}`); await run(() => game.open('')); await sleep(200); }
    if (want('stages')) for (const s of STOPS) { await run((s) => { ui.guideStage = s; game.open('guide'); }, s); await sleep(500); await snap(`p_guide_${s}`); }
    if (want('zoom')) { await run(() => game.open('map')); await sleep(600); await page.mouse.move(w * 0.6, h * 0.55); for (let i = 0; i < 9; i++) { await page.mouse.wheel(0, -120); await sleep(120); } await sleep(1500); await snap('p_map_zoom'); }
  },

  async stops() {
    for (const [i, id] of STOPS.entries()) {
      const n = String(i).padStart(2, '0');
      if (!want(id)) continue;
      console.log(id);
      await run((id) => { game.stageId = id; game.enterStage(id); }, id);
      await sleep(700); await settle(2200); await snap(`${n}_${id}_a`);
      await run(() => { while (game.mode === 'talk' && game.line && !(game.facingYou && game.lineDone) && game.lineAt < game.lines.length - 1) game.nextLine(); game.nextLine; }); await sleep(1500); await snap(`${n}_${id}_b`);
      await run(() => game.skipTalk()); await sleep(500); await settle(1300); await snap(`${n}_${id}_c`);
      for (let r = 0; r < await run(() => game.rooms.length); r++) {
        await run((r) => { game.openRoom(r); }, r); await sleep(2300); await snap(`${n}_${id}_d${r}`);
        await run(() => game.skipTalk()); await sleep(1500); await snap(`${n}_${id}_e${r}`);
        await run(() => { game.room = -1; game.go('walk'); }); await sleep(200);
      }
    }
    if (want('finale')) { await run(() => { game.stageId = 'adult'; game.after = 'next'; game.lines = []; game.endTalk(); }); await sleep(900); await settle(2500); await snap('11_finale_a'); await run(() => { for (let i = 0; i < 7; i++) game.nextLine(); }); await sleep(2500); await snap('11_finale_b'); }
  },

  /** Everything with the keyboard, the way someone without a mouse would. */
  async play() {
    const press = async (k, ms = 60) => { await page.keyboard.press(k); await sleep(ms); }, stats = [];
    await run(() => { window.hurry = 8; });
    await press('Enter', 500);
    for (let stop = 0; stop < Number(opt.stops ?? 10); stop++) {
      await finish('ride'); await settle(200);
      const id = await run(() => game.stageId), t0 = Date.now();
      // Drive: hold W, ease off for the stop, and open the doors.
      let gas = false, brake = false, stuck = 0, lastLeft = 1e9, took = 0;
      const hold = async (g, b) => { if (g !== gas) { await page.keyboard[g ? 'down' : 'up']('KeyW'); gas = g; } if (b !== brake) { await page.keyboard[b ? 'down' : 'up']('KeyS'); brake = b; } };
      for (;;) {
        const b = await run(() => { const u = game.bus, d = u.dir, [light, far] = game.city.signalAhead(u.x + d[0] * 5.5, u.y + d[1] * 5.5, d[0], d[1], 60); return { mode: game.mode, left: u.remaining, v: Math.abs(u.kmh) / 3.6, stop: game.atStop, red: light >= 0 && light < 2 ? far - 1.5 : 1e9, open: u.doorGoal > 0.5, done: game.rideDone, t: game.time, bumps: u.bumps, reds: u.reds }; });
        if (b.mode !== 'ride' || b.done) { stats.push(`${id}: ${Math.round(took)} s drive, ${b.bumps} bumps, ${b.reds} reds`); break; }
        took = b.t;
        const need = b.v * b.v / (2 * 1.7) + 2.5, near = Math.min(b.left, b.red);
        if (b.stop) { await hold(false, true); if (!b.open) await press('KeyF', 200); } else await hold((near > need + 6 && b.v < 15) || (b.v < 1.2 && near > 3), near < need);
        if (b.left < lastLeft - 1) { lastLeft = b.left; stuck = b.t; }
        if (b.t - stuck > 90) { wrong(`${id}: the bus got stuck with ${Math.round(b.left)} m to go`); await snap(`stuck_${id}`); await press('KeyK'); break; }
        await sleep(40);
      }
      await hold(false, false);
      if (stop === 0 || 'all' in opt) await snap(`play_${id}_arrive`);
      await finish('talk'); await settle(100);
      for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) await press('Space', 50);
      await finish('walk'); await settle(100);
      const rooms = await run(() => game.rooms.length), got = [];
      for (let r = 0; r < rooms; r++) {
        // Walk there: turn the camera towards the room with the mouse, then hold W.
        if (stop === 0 && r === 0) {
          await run(() => { window.hurry = 2; });
          await page.keyboard.down('KeyW'); await sleep(4200); await page.keyboard.up('KeyW');
          if (await run(() => game.nearRoom) < 0) wrong('walking forward did not reach a room');
          await run(() => { window.hurry = 8; });
        }
        if (await run(() => game.nearRoom) === r) await press('KeyE'); else { await run((r) => [...document.querySelectorAll('.rooms button')][r].focus(), r); await press('Enter'); }
        await finish('talk');
        for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) await press('Space', 40);
        await finish('notice', 80);
        const a = await good();
        await press(`Digit${a.notice + 1}`); await press('Enter'); await finish('design', 60);
        for (const p of a.picks) { await press(`Digit${p + 1}`); await press('Enter', 90); }
        await finish('dials', 60); await press('Enter'); await finish('check', 60); await press('Enter'); await finish('result', 60);
        got.push(await run(() => game.outcome.stars));
        if (stop === 0 || 'all' in opt) await snap(`play_${id}_${r}`);
        await press('Enter'); await finish('walk', 60);
      }
      stats.at(-1) && (stats[stats.length - 1] += `, stars ${got}`);
      if (got.some((n) => n < 3)) wrong(`${id}: the good answers only got ${got} stars`);
      console.log(`  ${stats.at(-1)} (${((Date.now() - t0) / 1000).toFixed(0)} s real)`);
      await press('KeyB', 100);
      for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) await press('Space', 40);
      await finish('recall', 60); await press('Digit1'); await press('Enter'); await finish('stamp', 200);
      if (stop === 0 || 'all' in opt) await snap(`play_${id}_stamp`);
      await press('Enter', 300);
    }
    if (Number(opt.stops ?? 10) === 10) {
      await finish('finale'); await settle(1500); await snap('play_finale');
      for (let i = 0; i < 120 && await run(() => game.mode === 'finale'); i++) await press('Space', 50);
      await finish('title'); await settle(800); await snap('play_end');
      console.log(await run(() => JSON.stringify({ stars: profile.totalStars(), helped: profile.data.helped, hours: Math.round(profile.data.hours), finale: profile.data.finale, panel: game.panel })));
    }
  },

  /** The first stop by touch, on a phone. */
  async touch() {
    const tap = async (sel, ms = 350) => { const b = page.locator(sel).first(); await b.waitFor({ state: 'visible', timeout: 15000 }).catch(() => wrong(`${sel} never showed`)); await b.tap({ timeout: 8000 }).catch((e) => wrong(`tap ${sel}: ${String(e).slice(0, 300)}`)); await sleep(ms); };
    /** Taps through a conversation until it's over. */
    const listen = async () => { for (let i = 0; i < 80 && await run(() => game.mode === 'talk'); i++) { await page.locator('.speech').first().tap({ timeout: 1500 }).catch(() => {}); await sleep(90); } };
    await snap('t0_title');
    await tap('.menu .go', 700); await finish('ride'); await settle(900); await snap('t1_ride');
    const cdp = await context.newCDPSession(page), at = async (sel) => { const b = await page.locator(sel).first().boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
    // Two fingers: one on Go, one on the wheel.
    const go = await at('.pedal.go'), steer = await at('.stick');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ ...go, id: 1 }] });
    await sleep(400);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ ...go, id: 1 }, { ...steer, id: 2 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ ...go, id: 1 }, { x: steer.x + 30, y: steer.y, id: 2 }] });
    await sleep(500);
    const both = await run(() => [game.input.held.gas, game.input.stick[0], game.bus.kmh]);
    if (both[0] !== 1 || both[1] < 0.3 || both[2] < 1) wrong(`two fingers didn't drive and steer: ${both}`);
    await snap('t2_ride_go');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await sleep(200);
    const none = await run(() => [game.input.held.gas, game.input.stick[0]]);
    if (none[0] || none[1]) wrong(`letting go didn't stop: ${none}`);
    await tap('.corner button', 900); await finish('talk'); await settle(1500); await snap('t3_talk');
        await listen();
    await finish('walk'); await settle(900); await snap('t4_walk');
    // Walk with the stick, look round by dragging.
    const s = await at('.stick');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ ...s, id: 1 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: s.x, y: s.y - 50, id: 1 }] });
    const from = await run(() => [game.you.x, game.you.y]); await sleep(1500);
    const to = await run(() => [game.you.x, game.you.y]);
    if (Math.hypot(to[0] - from[0], to[1] - from[1]) < 1.5) wrong(`the walking stick only moved ${from} to ${to}`);
    await snap('t5_walk_near');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await tap('.rooms button', 2200); await snap('t5_z_room_talk');
    await listen();
    await finish('notice', 1400); await snap('t6_notice');
    const a = await good();
    await tap(`.choices .choice:nth-child(${a.notice + 1})`, 600); await snap('t7_notice_done'); await tap('.forward', 700); await snap('t8_design');
    for (const p of a.picks) { await tap(`.choices .choice:nth-child(${p + 1})`); await tap('.forward'); }
    await finish('dials', 500); await snap('t9_dials'); await tap('.forward', 3500); await snap('u1_loop');
    await finish('check', 900); await snap('u2_check'); await tap('.forward'); await finish('result', 1200); await snap('u3_result'); await tap('.forward', 1200); await snap('u4_walk');
    await tap('.leave button', 500);
    await listen();
    await finish('recall', 800); await snap('u5_recall'); await tap('.choices .choice', 600); await tap('.forward', 1200); await snap('u6_stamp');
    await run(() => game.explore()); await sleep(900); await settle(1500); await snap('u7_explore');
    await tap('.finds', 600); await snap('u8_find'); await tap('.results button', 6500); await snap('u9_found');
    await run(() => game.setTravel('drive')); await sleep(2500); await snap('v1_drive'); await run(() => game.setTravel('walk')); await sleep(2000); await snap('v2_walk');
    for (const p of ['pause', 'settings', 'guide', 'notebook', 'map', 'credits']) { await run((p) => game.open(p), p); await sleep(900); await snap(`v3_${p}`); await run(() => game.open('')); }
  },
};
try { await jobs[job](); } catch (e) { wrong(`the robot stopped: ${String(e.stack ?? e).slice(0, 900)}`); await page.screenshot({ path: join(out, 'stopped.jpg'), type: 'jpeg' }).catch(() => {}); }
const last = await run(() => ({ heap: Math.round((performance.memory?.usedJSHeapSize ?? 0) / 1e6), draws: engine.renderer.info.render.calls, triangles: engine.renderer.info.render.triangles, geometries: engine.renderer.info.memory.geometries, textures: engine.renderer.info.memory.textures, programs: engine.renderer.info.programs.length, ratio: +engine.ratio.toFixed(2), level: engine.q.level })).catch(() => ({}));
console.log(`${count} pictures in ${((Date.now() - began) / 1000).toFixed(0)} s, ${await fetched().catch(() => '?')} MB,`, JSON.stringify(last), problems.length ? `${problems.length} PROBLEMS` : 'no problems');
await browser.close();
process.exit(problems.length ? 1 : 0);
