// The promo's script: what happens in each scene, when it cuts, and the words on top. tools/film.mjs films it.
// Every "begin" runs inside the game's own page. It sets the scene up, then film.each(seconds, share) runs before every frame.
export const BPM = 108, BEAT = 60 / BPM, FPS = 30, TOTAL = 104;
/** The page's size, how many real pixels each of its pixels gets, how much sharper than that the city is drawn, and how big the game's own text is. */
export const FORMATS = { wide: { w: 1280, h: 720, scale: 1.5, sharp: 1.34, text: 1.3 }, tall: { w: 540, h: 960, scale: 2, sharp: 1.25, text: 1.12 } };

/** The bus goes past on the bridge at Marina Bay, then up and up until there's nothing but city. */
async function city(tall) {
  game.explore('drive', [2960, -8560]);
  await film.ready();
  const b = game.bus, d = b.dir, way = film.lane(b.x, b.y, d, 320), [px, py] = way[4], a = [px + d[0] * 3 + d[1] * 3.3, py + d[1] * 3 - d[0] * 3.3, game.world.surface(px, py, b.z) + 1.55];
  b.display('LL  Lifelong Loop');
  b.setRoute(way, null);
  b.help = true;
  game.sky.setHour(8.9);
  game.traffic.setCount(6);
  // It goes up before it goes across, so it never meets the bridge, and turns by angle: following the bus, or a point close by, would whip it round.
  const a2 = [a[0] + 20, a[1] + 4, a[2] + 130], z3 = [3470, -8690, 335], z4 = [3650, -8700, 400], far = tall ? [2450, -9130, 30] : [2330, -9080, 20], fov = tall ? [41, 47] : [64, 66];
  const rise = (u) => a.map((v, i) => (1 - u) ** 3 * v + 3 * (1 - u) ** 2 * u * a2[i] + 3 * (1 - u) * u * u * z3[i] + u ** 3 * z4[i]), yaw = Math.atan2(b.x - a[0], b.y - a[1]) - (tall ? 0 : 0.06), pitch = tall ? 0.19 : 0.13;
  film.near = () => ({ x: b.x - 200 * film.ease(film.t, 2, 5), y: b.y - 150 * film.ease(film.t, 2, 5) });
  film.each = () => { b.speed = 9.4; };
  film.cam = () => {
    const t = film.t, at = rise(film.ease(t, 1, 6.7)), [x, y, z] = far.map((v, i) => v - at[i]), k = film.ease(t, 0.9, 4.7), h = film.mix(yaw, Math.atan2(x, y), k), p = film.mix(pitch, Math.atan2(z, Math.hypot(x, y)), k);
    return { at, to: [at[0] + Math.sin(h) * Math.cos(p), at[1] + Math.cos(h) * Math.cos(p), at[2] + Math.sin(p)], fov: film.mix(fov[0], fov[1], film.ease(t, 1.5, 6.7)) };
  };
}

/** In the captain's place: the game as you play it, among the pink trees of Toa Payoh. */
async function drive(tall) {
  game.rideTo('secondary');
  await film.ready();
  film.shift = tall ? 0 : 120;
  const b = game.bus, R = b.route, i = Math.round(R.length * 0.36), h = game.world.nearestRoad(...R[i], 1, 20), v = [R[i + 1][0] - R[i][0], R[i + 1][1] - R[i][1]], n = Math.hypot(...v);
  b.place(R[i][0], R[i][1], [v[0] / n, v[1] / n], h?.h ?? 0);
  b.near = i;
  game.toasts = [];
  game.helpClock = game.rideClock = 99;
  Object.assign(game.told, { red: true, bump: true });
  game.sky.setHour(9.2);
  game.traffic.setCount(0);
  game.traffic.focus = [b.x, b.y]; game.traffic.big = [b.x, b.y, b.dir];
  game.traffic.setCount(26);
  game.jump = true;
  input.down.add('up');
  film.each = (t) => { b.speed = Math.max(b.speed, 9 + t * 1.2); game.toasts = []; };
}

/** Out of Clementi on the green line: close to the driver's window, then back and up until the whole train is on the bend. */
async function train(tall) {
  game.explore('mrt');
  await film.ready();
  const M = game.metro, R = game.rail, v = R.services.find((s) => s.line.id === 'EW' && s.sign === 'Pasir Ris'), d0 = 19362, pace = 22, from = v.stops.findLast((s) => s.d < d0);
  game.trains.clock = 36000;  // the same trains about, whenever it's filmed
  M.wait(from);
  await M.train.ready;
  M.arrived(); M.phase = 'stop'; M.depart(); M.setHalt(null); M.setView(2);
  M.d = d0; M.leg = { r: { at: (t) => t * pace, total: 1e9 }, t: 0, from: d0 };
  game.sky.setHour(10.4);
  await film.shown();
  // where the camera is: metres in front of the nose, out to the right and above the rails, and how far back along the train it looks
  const a = tall ? [11, 5.6, 3.2, 8, 50] : [12, 9, 3, 13, 70], z = tall ? [29, 13.5, 11.5, 36, 46] : [33, 30, 14, 26, 61];
  film.near = () => { const o = R.at(v, M.d + v.half); return { x: o.x, y: o.y }; };
  film.cam = () => {
    const [ahead, out, up, back, fov] = film.mix(a, z, film.ease(film.t, 0.1, 2.5)), o = R.at(v, M.d + v.half + ahead), at = [o.x + o.dy * out, o.y - o.dx * out, o.z + up], m = R.at(v, M.d + v.half - back);
    return { at, to: [m.x, m.y, m.z + 1.9], fov };
  };
}

/** Someone gets on who needs a seat more than you do, on the way to night class. */
async function seat() {
  game.rideTo('adult', 'mrt');
  await film.ready();
  const M = game.metro, t = M.tale, T = 60 / 108;
  game.sky.setWeather('clear'); game.sky.setHour(16.6);
  M.answer(t.options.findIndex((o) => o.good)); M.goOn();
  t.seat = 'later';  // not until the train's well away
  window.hurry = 6;
  while (M.phase !== 'ride' || 1 - M.left() / t.total < 0.3) await film.shown();
  window.hurry = 1;
  t.seat = '';
  while (t.seat !== 'asked') await film.shown();
  await new Promise((r) => setTimeout(r, 700));
  let given = false;
  film.each = (s) => { game.toasts = []; if (!given && s >= 1.75 * T) { given = true; M.giveSeat(); } };
}

/** Dusk, and the whole network lights up over the island, a line at a time. */
async function lines(tall) {
  game.explore('mrt');
  await film.ready();
  const T = 60 / 108, R = game.rail, N = game.metro.net, all = Object.values(N.lines), ids = Object.keys(N.lines), look = N.beads.geometry.attributes.look, some = (x) => Math.min(1, Math.max(0, x));
  // each line has a sixteenth of a bar to itself before the next one starts, and slows down as it gets to the end
  const begins = ids.map((_, i) => (0.5 + i * 0.25) * T), takes = 1.25 * T, drawn = (x) => 1 - (1 - some(x)) ** 2, moment = (share) => 1 - Math.sqrt(1 - share);
  N.pick(null);
  N.trains.visible = false;
  game.fly = null;
  game.sky.setHour(19.12);
  // from this high the gaps that mean "underground" only look like noise
  for (const m of all) { m.geometry.attributes.uv.array.fill(0); m.geometry.attributes.uv.needsUpdate = true; m.material.uniforms.uWide.value = tall ? 4.6 : 4.4; }
  // a station's bead appears as its line gets there
  const size = R.stations.map((s) => (new Set(s.stops.map((q) => q.service.line)).size > 1 ? 9.5 : 5.5)), when = R.stations.map((s) => Math.min(...all.map((m, i) => {
    if (!s.stops.some((q) => q.service.line.id === ids[i])) return Infinity;
    const p = m.geometry.attributes.position, n = p.count / 2;
    let best = 1e12, at = 0;
    for (let k = 0; k < n; k++) { const d = (p.getX(k * 2) - s.x) ** 2 + (p.getZ(k * 2) + s.y) ** 2; if (d < best) { best = d; at = k; } }
    return begins[i] + takes * moment(at / n);
  })));
  film.each = (t) => {
    all.forEach((m, i) => m.geometry.setDrawRange(0, 6 * Math.round(m.geometry.index.count / 6 * drawn((t - begins[i]) / takes))));
    R.stations.forEach((s, i) => { const k = (t - when[i]) / 0.2; look.setW(s.i, k <= 0 ? 0 : size[i] * (1 + 1.1 * Math.max(0, 1 - k))); });
    look.needsUpdate = true;
  };
  const a = tall ? [[900, -13600, 4200], [700, -7600, 0], 48] : [[700, -14300, 8200], [300, -5400, 0], 60], z = tall ? [[-700, -12600, 24500], [-400, -900, 0], 50] : [[-1500, -19000, 25000], [-1300, -3500, 0], 64];
  film.near = () => ({ x: 1500, y: -8500 });
  film.cam = () => { const k = film.ease(film.t, -0.7, 2.9); return { at: film.mix(a[0], z[0], k), to: film.mix(a[1], z[1], k), fov: film.mix(a[2], z[2], k) }; };
}

/** By bike past the Merlion, with friends in front: they come up the path and ride by. */
async function bike(tall) {
  game.rideTo('alumni', 'bike');
  await film.ready();
  const C = game.cycle, b = C.bike, w = game.world, up = ([x, y, z]) => [x, y, z + w.ground(x, y)];
  for (const q of C.walkers) q.p.remove();
  C.walkers = [];
  game.traffic.setCount(0);
  game.sky.setWeather('clear'); game.sky.setHour(tall ? 11.3 : 9.2);  // with the sun out of the picture
  const p = C.flow(tall ? 351 : 350);
  b.place(p.x, p.y, p.dir, w.ground(p.x, p.y) + 0.05); b.foot = 0; b.speed = 5.6; C.near = p.i; C.track();
  C.friends.forEach((f, i) => { f.gap = 3.6 + i * 3.4; f.s = C.s + f.gap; f.v = 5.6; });
  C.told.foot = true;
  C.setView(1);
  input.down.add('up');
  film.each = () => { game.toasts = []; C.said = ''; C.wait = 9; b.speed = Math.max(b.speed, 5.4); };
  film.near = () => ({ x: b.x, y: b.y });
  // wide: from beside the water, so the riders go by on the right and the words have the paving to themselves. Tall: from the other side, so they cross in front of the Merlion
  const a = up(tall ? [2338.8, -8810.7, 1.5] : [2350, -8808.6, 1.5]), z = up(tall ? [2338.3, -8810.3, 1.5] : [2350.3, -8809.4, 1.5]), from = up(tall ? [2354, -8830.6, 7.7] : [2358.6, -8839, 4.9]), to = up(tall ? [2355.6, -8829, 7.4] : [2356.4, -8839, 4.5]);
  film.cam = () => { const k = film.ease(film.t, -0.6, 2.8); return { at: film.mix(a, z, k), to: film.mix(from, to, k), fov: tall ? 46 : 78 }; };
}

/** A jumbo from Hanoi comes down out of the last of the light, straight at you, and lands. */
async function plane(tall) {
  game.explore('plane');
  await film.ready();
  const P = game.planes, f = P.flights.find((q) => q.stand === 'B2'), e = f.landing, d = e.dir, r = [d[1], -d[0]], land = 0.6;
  const at = (s, right, up) => { const x = e.x + d[0] * s + r[0] * right, y = e.y + d[1] * s + r[1] * right; return [x, y, game.air.high(x, y) + up]; };
  // It's on the timetable, so its wheels touch exactly when the music says.
  P.skip = new Set(P.flights.filter((q) => q !== f && (q.landing === e || q.leaving === e)));
  film.each = (t) => { P.clock = (f.land - land + t - 1 / 30 + P.cycle) % P.cycle; };
  film.each(0);
  P.update(0, game.view.at);
  game.pilot.see(f);
  game.sky.setWeather('clear'); game.sky.setHour(19.22);
  const o = () => P.state(f), a = at(672, tall ? 47 : 50, 1.9), z = at(668, tall ? 47 : 50, 2.3);
  film.near = () => { const q = o(); return { x: q.x, y: q.y }; };
  film.cam = () => {
    const q = o(), k = film.share, c = [Math.cos(q.a), Math.sin(q.a)], on = film.mix(20, 12, k), aside = tall ? film.mix(0, -5, k) : film.mix(13, 10, k);
    // the picture keeps the plane right of the middle, where the words aren't
    return { at: film.mix(a, z, k), to: [q.x + c[0] * (on - aside), q.y + c[1] * (on - aside), q.z + (tall ? film.mix(14.5, 12.5, k) : film.mix(6.4, 7.2, k))], fov: tall ? film.mix(25, 50, film.ease(k)) : film.mix(36, 72, film.ease(k)) };
  };
}

/** Wei Jie brings it in to its stand: a bit more, a bit more, and stop. */
async function wands(tall) {
  game.rideTo('overseas');
  await film.ready();
  game.pilot.skip();
  await new Promise((r) => setTimeout(r, 900));
  await film.ready();
  const F = game.pilot, P = game.planes, D = F.drive, to = D.d.time - 0.78, from = P.clock - D.t;
  await F.rig.ready; await F.crew.p.ready;
  Object.assign(F.told, { wave: true, stop: true });
  game.sky.setWeather('clear'); game.sky.setHour(19.3);
  const s = F.tale.f.place, c = Math.cos(s.a), n = Math.sin(s.a), at = (ahead, side, up) => { const x = s.x + c * ahead - n * side, y = s.y + n * ahead + c * side; return [x, y, game.air.high(x, y) + up]; };
  film.each = (t) => { F.wait = 99; F.said = ''; D.t = to + t - 1 / 30; P.clock = from + D.t; };
  film.near = () => ({ x: s.x, y: s.y });
  film.cam = () => { const k = film.share; return { at: film.mix(at(21.4, tall ? -0.7 : -1.9, 1.62), at(20.5, tall ? -0.65 : -1.8, 1.66), k), to: at(-6, tall ? -0.1 : -2.4, tall ? 6.2 : 5.9), fov: tall ? 47 : 72 }; };
}

/** In the arrivals hall, somebody's holding up a sign with their names on it. */
async function hall(tall) {
  game.rideTo('overseas');
  await film.ready();
  game.arrivals.begin();
  await film.ready();
  const A = game.arrivals;
  while (!A.built) await film.shown();
  A.skip();
  await film.shown();
  A.lines = []; A.todo = []; A.asking = false;
  const { linh, bima, daniel_21: dan } = A.cast;
  await Promise.all([linh, bima, dan].map((p) => p.ready));
  game.you.hide(true); game.kaki.hide(true);
  // They come up with their cases, and find him. He looks up from his sign.
  A.stand(dan, 12.6, 2.35, 36); A.stand(linh, 14.6, 2.7, -84); A.stand(bima, 15.6, 2.3, -86);
  for (const q of A.things) q.now = null;
  dan.play('read', true, 0);
  for (const p of [dan, linh, bima]) p.face('happy');
  A.greet(dan, linh); linh.look(dan); bima.look(dan);
  game.sky.setHour(19.4);
  let off = false;
  film.each = () => {
    A.lines = [];
    if (off) return;
    off = true;
    A.walk('linh', [[13.55, 2.58]], -48, () => linh.play('wave', true, 0.2)); A.walk('bima', [[14.35, 2.18]], -34);
  };
  film.near = () => A.near();
  film.cam = () => { const k = film.ease(film.t, -0.4, 2.1); return { at: A.world(...film.mix(tall ? [13.45, 1.6, 7.7] : [13.0, 1.5, 7.3], tall ? [13.4, 1.55, 7.0] : [13.0, 1.46, 6.75], k)), to: A.world(...(tall ? [13.42, 1.57, 2.3] : [12.8, 1.28, 2.3])), fov: tall ? 31 : 56 }; };
}

/** The same four people at 5, 10, 15, 18, 21, 30 and 42, on the Promontory, while the sun goes across. */
async function grow(tall) {
  // The hours keep them out of the shade of the towers across the road, which reaches here at about half past two.
  const T = 60 / 108, AGES = [[0, 5, 'Preschool', 10.2], [4, 10, 'Primary School', 11.1], [6, 15, 'Secondary School', 12.2], [8, 18, 'JC, Poly and ITE', 13.2], [10, 21, 'University', 14], [12, 30, 'Research', 18.95], [14, 42, 'Adult Learning', 19.35]];
  const base = [2262, -9416], u = [0.946, 0.324], r = [u[1], -u[0]], g = game.world.ground(...base), spot = (ahead, right) => [base[0] + u[0] * ahead + r[0] * right, base[1] + u[1] * ahead + r[1] * right];
  game.explore('fly', [base[0], base[1]]);
  await film.ready();
  game.traffic.setCount(0);
  const { Person } = await import('/src/people.js'), b = game.bus, who = ['nur_aisyah', 'wei_jie', 'priya', 'daniel'], casts = [];
  b.hide(false); b.locked = true;
  b.place(...spot(tall ? 13.2 : 15.5, tall ? -1.25 : -2.7), [-u[0], -u[1]].map((v, i) => v * 0.985 + r[i] * (tall ? 0.12 : 0.17)));
  b.seatCaptain('captain_a');
  for (const [, age] of AGES) {
    const c = who.map((n) => new Person(game, `${n}_${age}`));
    await Promise.all(c.map((p) => p.ready));
    casts.push(c);
    c.forEach((p, i) => { p.stand(...spot(6.3 + (i % 3 ? 0 : 0.25), (i - 1.5) * (tall ? 0.7 : 0.8) + (tall ? 0.1 : 0.12)), [-u[0], -u[1]]); p.face('happy'); p.hide(true); game.cast.push(p); });
  }
  let now = -1;
  film.near = () => { const [x, y] = spot(8, 0); return { x, y }; };
  film.each = (t) => {
    const k = Math.max(0, AGES.findLastIndex(([b0]) => t >= b0 * T - 1e-3));
    if (k !== now) {
      casts[now]?.forEach((p) => p.hide(true));
      casts[now = k].forEach((p, i) => { p.hide(false); p.start(k === 0 ? 'wave' : ['idle', 'wave', 'idle', 'cheer', 'wave', 'idle', 'wave'][(k + i * 2) % 7], true, 0, 1); if (p.action) p.action.time = 0.35 + i * 0.22; });
      b.display(`LL  ${AGES[k][2]}`);
      game.sky.setHour(AGES[k][3]);
      film.cutting = true;
    }
    const next = AGES[k + 1]?.[0] ?? 16, share = (t / T - AGES[k][0]) / (next - AGES[k][0]);
    game.sky.setHour(AGES[k][3] + share * 0.2);
    engine.shadows.wait = 0;
  };
  film.cam = () => { const s = film.share, [x, y] = spot(tall ? -0.9 + s * 0.9 : -0.3 + s * 0.7, 0), [tx, ty] = spot(20, tall ? 0.6 : -4.4); return { at: [x, y, g + 1.28], to: [tx, ty, g + (tall ? 5.0 : 3.3)], fov: tall ? 38 : 58 }; };
}

/** Into the homework scene at the primary school stop. */
async function room() {
  game.stageId = 'primary';
  game.enterStage('primary', true);
  await film.ready();
  game.openRoom(game.rooms.findIndex((r) => r.what.id === 'op-05'));
  await film.ready();
  game.toasts = [];
}
/** "The app did the thinking. I did the writing. Teamwork." */
async function talk() {
  await film.scenes.room();
  await new Promise((r) => setTimeout(r, 2600));
  game.lineAt = -1; game.lines = [game.lines[0], game.lines[2], ...game.lines.slice(3)]; game.shown = 1e6;
  game.nextLine();
  let second = false;
  film.each = (t) => { game.lineClock += 0.5 / 30; if (t > 1.15 && !second) { second = true; game.shown = 1e6; game.nextLine(); } };
}

/** Three choices: what the agent sees, what it does, and who decides. */
async function design() {
  await film.scenes.room();
  game.skipTalk();
  await film.ready();
  game.chooseNotice(2); game.afterNotice();
  await new Promise((r) => setTimeout(r, 3200));
  const good = (i) => game.what.picks[i].options.findIndex((o) => o.good), T = 60 / 108;
  const plan = [[0.75, () => game.choosePick(0, good(0))], [2, () => game.pickDone()], [2.75, () => game.choosePick(1, good(1))], [4, () => game.pickDone()], [4.75, () => game.choosePick(2, good(2))]];
  film.each = (t) => { while (plan.length && t >= plan[0][0] * T - 1e-3) plan.shift()[1](); };
}

/** Picks well, and gets to the start of the ten weeks. */
async function ready() {
  await film.scenes.room();
  game.skipTalk();
  await film.ready();
  game.chooseNotice(2); game.afterNotice();
  for (let i = 0; i < 3; i++) { game.choosePick(i, game.what.picks[i].options.findIndex((o) => o.good)); game.pickDone(); }
  const was = game.updateLoop.bind(game);
  game.updateLoop = (dt) => { was(dt); if (game.mode === 'check') game.adjustLoop(true); };
}

/** Ten weeks in two seconds. */
async function loop(tall) {
  await film.scenes.ready();
  film.shift = tall ? 0 : 200;
  game.runLoop();
  await new Promise((r) => setTimeout(r, 900));
  game.runLoop.call(Object.assign(game, { mode: 'dials' }));
  film.each = (t) => { game.weekClock = game.sim.week < 9 && t / (60 / 108) >= 0.25 + 0.4 * game.sim.week ? 2 : 0; };
}

/** Did it help? */
async function result(tall) {
  await film.scenes.ready();
  if (!tall) game.kaki.hide(true);  // she'd stand on the words
  game.runLoop();
  for (let k = 0; k < 400 && game.sim.week < 9; k++) { game.weekClock = 2; await film.shown(); }
  game.weekClock = 0;
  await new Promise((r) => setTimeout(r, 500));
  let done = false;
  film.each = () => { game.weekClock = done ? game.weekClock : 2; done = true; };
}

/** The guide for families, flicked through stage by stage, then read. */
async function guide(tall) {
  const T = 60 / 108, stages = ['preschool', 'primary', 'secondary', 'jc', 'polytechnic', 'ite', 'university', 'research', 'alumni', 'adult', 'overseas'];
  ui.guideStage = 'preschool';
  game.open('guide');
  await new Promise((r) => setTimeout(r, 1500));
  film.each = (t) => {
    const b = t / T, k = b < 0.8 ? 0 : b < 4.4 ? Math.min(10, 1 + Math.floor((b - 0.8) / 0.36)) : 0, stage = b < 4.4 ? stages[k] : 'primary';
    if (ui.guideStage !== stage) { ui.guideStage = stage; ui.keepScroll = false; }
    const nav = document.querySelector('.guide nav'), on = nav?.querySelector('.on'), box = document.querySelector('.guide .scroll.main');
    if (nav && on && tall) nav.scrollLeft = on.offsetLeft - nav.clientWidth / 2 + on.offsetWidth / 2;
    if (nav && !tall && b >= 4.4) nav.scrollTop = 0;
    if (box) box.scrollTop = b < 4.4 ? 0 : film.ease(b, 4.9, 8.4) * (tall ? 420 : 300);
  };
}

/** Typing the name of a town, then flying to a school there. */
async function find(tall) {
  const T = 60 / 108, from = [6250, 1650];
  game.explore('fly', from);
  await film.ready();
  game.drone = [from[0], from[1], game.world.ground(...from) + 430];
  game.droneYaw = 47; game.dronePitch = -15; game.jump = true;
  game.sky.setHour(9.2);
  ui.finding = true; ui.last = '';
  await new Promise((r) => setTimeout(r, 900));
  const word = 'Punggol', box = () => document.querySelector('.find');
  let typed = 0, gone = false;
  film.each = (t) => {
    const b = t / T, n = Math.min(word.length, Math.max(0, Math.floor((b - 0.5) / 0.2)));
    if (n > typed && !gone) { typed = n; box().value = word.slice(0, n); box().dispatchEvent(new Event('input')); }
    if (b > 3 && !gone) {
      gone = true;
      const p = ui.found.find((x) => x.s === 'town' && x.n === word) ?? ui.found[0];
      ui.chosen = p; if (tall) ui.finding = false;
      game.flyTo(p.x, p.y, 190, 2.7);
      // End further back and lower than the game does, so there's a town in view and not a roof.
      const d = Math.hypot(p.x - from[0], p.y - from[1]), c = [(p.x - from[0]) / d, (p.y - from[1]) / d];
      game.fly.to = [p.x - c[0] * 520, p.y - c[1] * 520, game.world.ground(p.x, p.y) + 165]; game.fly.pitch1 = tall ? -14 : -17;
    }
  };
}

/** Lights coming on. */
async function end(tall) {
  game.explore('fly', [3700, -9700]);
  await film.ready();
  game.traffic.setCount(0);
  game.sky.setHour(19.2);
  const w = game.world, up = ([x, y, z]) => [x, y, z + w.ground(x, y)], a = up([4060, -9880, 120]), b = up([3930, -9650, 96]);
  film.near = () => ({ x: 3480, y: -9400 });
  film.cam = () => ({ at: film.mix(a, b, film.share), to: up(tall ? [3180, -9270, 85] : [3180, -9270, 70]), fov: tall ? 46 : 60 });
}

const NOTES = '.speech .go, kbd, .here { display: none !important; }', LESS = '.board .steps, .board .kaki, .board .numbers, .board .small, .board .proof, .board .end { display: none !important; }', NO_TITLE = '.screen.title, .screen.title * { visibility: hidden !important; } .guide .aside, .sheet header p { display: none !important; } .guide .main { grid-template-columns: 1fr !important; }';
export const SCENES = [
  { name: 'city', from: 0, to: 12, begin: city },
  { name: 'drive', from: 12, to: 16, begin: drive, ui: true, before: 2, css: { wide: '.speed { display: none !important; }', tall: '.touchpad { opacity: .92; }' } },
  { name: 'train', from: 16, to: 19, begin: train },
  { name: 'seat', from: 19, to: 24, begin: seat, ui: true, css: `${NOTES} .where, .tools, .mini { display: none !important; }` },
  { name: 'bike', from: 24, to: 28, begin: bike },
  { name: 'plane', from: 28, to: 31, begin: plane },
  { name: 'wands', from: 31, to: 33, begin: wands },
  { name: 'hall', from: 33, to: 36, begin: hall },
  { name: 'grow', from: 36, to: 52, begin: grow },
  { name: 'talk', from: 52, to: 58, begin: talk, ui: true, css: NOTES },
  { name: 'design', from: 58, to: 64, begin: design, ui: true, css: { wide: `${NOTES} .board .steps, .board .kaki, .board .end { display: none !important; }`, tall: NOTES + LESS } },
  { name: 'loop', from: 64, to: 68, begin: loop, ui: true, css: NOTES },
  { name: 'result', from: 68, to: 72, begin: result, ui: true, css: { wide: `${NOTES} .board .steps, .board .end { display: none !important; }`, tall: NOTES + LESS } },
  { name: 'guide', from: 72, to: 80, begin: guide, ui: true, css: { wide: `${NOTES} ${NO_TITLE} .veil { padding: 40px 44px 40px 470px !important; }`, tall: `${NOTES} ${NO_TITLE} .veil { padding: 348px 28px 130px !important; }` } },
  { name: 'find', from: 80, to: 88, begin: find, ui: true, css: { wide: `${NOTES} .found, .low, .mini { display: none !important; }`, tall: `${NOTES} .found, .low, .mini, .finds, .touchpad { display: none !important; } .finder { top: 326px !important; bottom: 170px !important; }` } },
  { name: 'lines', from: 88, to: 92, begin: lines },
  { name: 'end', from: 92, to: TOTAL, begin: end },
];
/** Pieces that several scenes begin with. */
export const SHARED = { room, ready };

/** Draws the words. Runs in an empty page with a clear background: draw(seconds) puts everything where it belongs at that moment. */
export function words([format, beat, base]) {
  const tall = format === 'tall', { min, max } = Math, clamp = (v) => min(1, max(0, v)), out = (x) => 1 - (1 - clamp(x)) ** 3;
  const css = `${[400, 500, 600].map((w) => `@font-face { font-family: Lexend; font-weight: ${w}; src: url('${base}a/fonts/lexend-${w}.woff2'); }`).join('')} @font-face { font-family: 'Young Serif'; src: url('${base}a/fonts/young-serif.woff2'); }
    * { margin: 0; box-sizing: border-box; } body { width: 100vw; height: 100vh; overflow: hidden; color: #fbf4e4; -webkit-font-smoothing: antialiased; }
    .shade, .cap, .card, .flash { position: absolute; } .flash { inset: 0; background: #fffdf6; }
    .cap { font: 400 ${tall ? 47 : 60}px/1.12 'Young Serif', serif; letter-spacing: -.01em; text-shadow: 0 2px 5px rgb(11 47 41 / .55), 0 0 34px rgb(11 47 41 / .5); } .cap div { white-space: nowrap; } .cap em { font-style: normal; color: #ffc53d; }
    .cap .note { display: block; font: 500 ${tall ? 22 : 24}px/1.42 Lexend, sans-serif; letter-spacing: 0; margin-top: ${tall ? 12 : 18}px; white-space: normal; }
    .low { left: 62px; bottom: 54px; } .up { left: 62px; top: 58px; } .mid { left: 56px; top: 214px; width: 380px; font-size: 54px; } .right { left: 524px; bottom: 54px; } .small { font-size: ${tall ? 47 : 50}px; }
    .top { left: 38px; top: 142px; } .over { left: 38px; }
    .age { display: flex; align-items: baseline; gap: ${tall ? 18 : 22}px; } .age small { font-size: ${tall ? 44 : 54}px; } .age b { font-weight: 400; font-size: ${tall ? 150 : 190}px; line-height: .9; color: #ffc53d; transform-origin: 0 80%; }
    .card { inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: ${tall ? '0 34px 150px' : '0 60px 46px'}; background: linear-gradient(rgb(11 47 41 / .2), rgb(11 47 41 / .4) 55%, rgb(11 47 41 / .82)); text-shadow: 0 2px 18px rgb(11 47 41 / .6); }
    .card svg { width: ${tall ? 92 : 88}px; border-radius: 22px; margin-bottom: ${tall ? 26 : 20}px; } .card h1 { font: 400 ${tall ? 82 : 112}px/1 'Young Serif', serif; letter-spacing: -.015em; }
    .card .go { font: 600 ${tall ? 29 : 32}px/1 Lexend, sans-serif; background: #ffc53d; color: #12312b; text-shadow: none; padding: ${tall ? '21px 28px' : '21px 32px'}; border-radius: 20px; margin-top: ${tall ? 40 : 34}px; } .card .url { font: 500 ${tall ? 25 : 30}px/1.2 Lexend, sans-serif; margin-top: ${tall ? 28 : 24}px; } .card .no { font: 400 ${tall ? 21 : 22}px/1.4 Lexend, sans-serif; margin-top: 10px; opacity: .92; }
    .card .fine { position: absolute; left: ${tall ? 40 : 60}px; right: ${tall ? 40 : 60}px; bottom: ${tall ? 104 : 26}px; font: 400 ${tall ? 14.5 : 15}px/1.45 Lexend, sans-serif; text-wrap: balance; opacity: .85; }`;
  document.head.innerHTML = `<style>${css}</style>`;
  document.body.innerHTML = '';
  const el = (cls, html, parent = document.body) => { const e = document.createElement('div'); e.className = cls; e.innerHTML = html; parent.append(e); return e; };
  // [from, to, place, [when each line arrives, the line], ...], in beats
  const low = tall ? 'top' : 'low', above = (px) => (tall ? `over:${px}` : 'low small');
  const CAPS = [
    [-2, 5.7, low, [-2, 'This is Singapore,'], [1.4, '<em>in your browser.</em>']],
    [6.3, 11.7, low, [6.3, '128,000 buildings,'], [7.3, tall ? 'mapped from<br>OpenStreetMap.' : 'mapped from OpenStreetMap.']],
    [12.2, 15.8, low, [12.2, 'You drive'], [12.7, '<em>the learning bus.</em>']],
    [16.15, 18.9, low, [16.15, 'Or take'], [16.6, '<em>the MRT.</em>']],
    [19.2, 23.8, tall ? 'top' : 'up', [19.2, 'Someone needs'], [19.7, '<em>your seat.</em>']],
    [24.15, 27.8, low, [24.15, 'Or ride a bike'], [24.6, '<em>past the Merlion.</em>']],
    [28.15, 32.85, low, [28.15, 'Or fly in'], [28.6, '<em>from overseas,</em>']],
    [33.1, 35.85, low, [33.1, 'with two'], [33.4, '<em>new students.</em>']],
    [36.3, 39.85, tall ? 'top' : 'low small', [36.3, 'Four friends get on'], [37.3, '<em>at age five.</em>']],
    [58.1, 63.9, above(486), [58.1, 'Design a better one.']],
    [64.1, 67.9, tall ? above(346) : 'up small', [64.1, 'Test it for ten weeks.']],
    [68.6, 71.8, above(500), [68.6, 'Did it help everyone?']],
    [72.3, 79.8, tall ? 'top' : 'mid', [72.3, 'Real answers'], [72.9, '<em>for families.</em>'], [74.4, '<span class="note">Fees, dates and forms, each linked to its official page.</span>']],
    [80.2, 87.8, tall ? 'top' : 'right', [80.2, tall ? 'Find a school<br>near you,' : 'Find a school near you,'], [83, '<em>then fly there.</em>']],
    [88.15, 91.85, low, [88.15, tall ? 'Nine MRT<br>and LRT lines,' : 'Nine MRT and LRT lines,'], [89, '<em>187 stations.</em>']],
  ].map(([from, to, place, ...lines]) => {
    const [cls, y] = place.split(':'), box = el(`cap ${cls}`, ''), rows = lines.map(([when, html]) => [when, el('', html, box)]);
    if (y) box.style.top = `${y}px`;
    return { from, to, box, rows, cls };
  });
  const swap = el(`cap ${tall ? 'over' : 'low small'}`, '');   // the second line of the design scene
  if (tall) swap.style.top = '540px';
  const SWAPS = [[58.5, 60, 'What it looks at.'], [60, 62, 'What it does.'], [62, 63.9, 'Who decides.']];
  if (!tall) CAPS.find((c) => c.from === 58.1).box.style.bottom = '112px';
  const age = el(`cap ${low} age`, '<small>Age</small><b></b>'), AGES = [[40, 10], [42, 15], [44, 18], [46, 21], [48, 30], [50, 42]], flash = el('flash', '');
  // A little dark behind the words, in the same corner, that stays while they change.
  const shade = document.createElement('div'); shade.className = 'shade'; document.body.prepend(shade);
  const SHADES = tall
    ? [[0, 6, 'top'], [6, 12, 'top'], [12, 16, 'top'], [16, 19, 'top'], [19, 24, 'top'], [24, 28, 'top'], [28, 33, 'top'], [33, 36, 'top'], [36, 52, 'top'], [58, 64, 'over', 452, 150], [64, 68, 'over', 312, 108], [68.3, 72, 'over', 470, 118], [80, 88, 'top', 0, 322], [88, 92, 'top', 0, 380]]
    : [[0, 12, 'low'], [12, 16, 'low'], [16, 19, 'low'], [19, 24, 'up'], [24, 28, 'low'], [28, 33, 'low'], [33, 36, 'low'], [36, 52, 'low'], [58, 64, 'low'], [64, 68, 'up'], [68.3, 72, 'low'], [80, 88, 'right'], [88, 92, 'low']];
  const PAINT = {
    low: 'inset: auto auto 0 0; width: 1000px; height: 430px; background: radial-gradient(ellipse 100% 100% at 0% 100%, rgb(11 47 41 / .82), rgb(11 47 41 / .5) 42%, transparent 72%)',
    up: 'inset: 0 auto auto 0; width: 900px; height: 330px; background: radial-gradient(ellipse 100% 100% at 0% 0%, rgb(11 47 41 / .84), rgb(11 47 41 / .5) 45%, transparent 74%)',
    right: 'inset: auto 0 0 486px; height: 330px; background: linear-gradient(transparent, rgb(11 47 41 / .66)); mask-image: linear-gradient(90deg, transparent, #000 90px)',
    top: 'inset: 0 0 auto 0; height: 430px; background: linear-gradient(rgb(11 47 41 / .56), rgb(11 47 41 / .4) 50%, transparent)',
    over: 'left: 0; right: 0; background: linear-gradient(transparent, rgb(11 47 41 / .66) 34%, rgb(11 47 41 / .66) 68%, transparent)',
  };
  const icon = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="#0f7c66"/><circle cx="32" cy="32" r="17.5" fill="none" stroke="#ffc53d" stroke-width="7"/><g fill="#fbf4e4" stroke="#0f7c66" stroke-width="3"><circle cx="32" cy="14.5" r="8"/><circle cx="47.2" cy="40.8" r="8"/><circle cx="16.8" cy="40.8" r="8"/></g></svg>';
  const card = el('card', `${icon}<h1>${tall ? 'Lifelong<br>Loop' : 'Lifelong Loop'}</h1><p class="go">Play free in your browser</p><p class="url">peterxing.github.io/lifelong-loop</p><p class="no">No download. No account.</p><p class="fine">Map © OpenStreetMap contributors. Contains data from LTA, MOE, ECDA and HDB under the Singapore Open Data Licence. The people and their stories are made up. No school, agency, airport, airline or train company took part in or endorses the game.</p>`), parts = [...card.children];
  const rise = (e, b, when, far = 16) => { const k = out((b - when) / 0.75); e.style.opacity = k; e.style.transform = `translateY(${(1 - k) * far}px)`; };
  window.draw = (seconds) => {
    const b = (seconds + 0.0166) / beat;  // half a frame ahead, like the pictures
    for (const { from, to, box, rows } of CAPS) { const on = b >= from && b < to; box.style.visibility = on ? 'visible' : 'hidden'; if (on) { box.style.opacity = clamp((to - b) / 0.4); for (const [when, e] of rows) rise(e, b, when); } }
    const s = SWAPS.find(([from, to]) => b >= from && b < to);
    swap.style.visibility = s ? 'visible' : 'hidden';
    if (s) { swap.innerHTML = `<div><em>${s[2]}</em></div>`; const k = out((b - s[0]) / 0.4); swap.firstChild.style.transform = `translateY(${(1 - k) * 12}px)`; swap.style.opacity = min(k, s[1] > 63 ? clamp((s[1] - b) / 0.4) : 1); }
    const a = AGES.findLast(([from]) => b >= from), old = a && b < 51.85;
    age.style.visibility = old ? 'visible' : 'hidden';
    if (old) { age.lastChild.textContent = a[1]; const k = out((b - a[0]) / 0.45); age.lastChild.style.transform = `scale(${1.16 - 0.16 * k})`; age.style.opacity = clamp((51.85 - b) / 0.35); }
    const shot = [36, 40, 42, 44, 46, 48, 50].findLast((x) => b >= x);
    flash.style.opacity = shot === undefined ? 0 : 0.62 * max(0, 1 - (b - shot) / 0.5) ** 2;
    const z = SHADES.find(([from, to]) => b >= from && b < to);
    shade.style.cssText = z ? `${PAINT[z[2]]}; ${z.length > 3 ? `top: ${z[3]}px; height: ${z[4]}px;` : ''} opacity: ${z[0] <= 36 ? 1 : clamp((b - z[0]) / 0.5)}` : 'display: none';
    card.style.display = b >= 92 ? 'flex' : 'none';
    if (b >= 92) { card.style.opacity = clamp((b - 92) / 0.6); [92.1, 92.3, 93.4, 94.2, 94.8, 95.6].forEach((when, i) => { rise(parts[i], b, when); if (i === 5) parts[i].style.opacity *= 0.85; }); }
  };
}

/** The picture people see before they press play: a moment from a scene, in beats, with the name on it. */
export const COVER = { scene: 'grow', beat: 41 };
export function cover([format, base, picture]) {
  const tall = format === 'tall';
  document.head.innerHTML = `<style>@font-face { font-family: Lexend; font-weight: 500; src: url('${base}a/fonts/lexend-500.woff2'); } @font-face { font-family: 'Young Serif'; src: url('${base}a/fonts/young-serif.woff2'); }
    * { margin: 0; } body { width: 100vw; height: 100vh; overflow: hidden; color: #fbf4e4; background: url(${picture}) 0 0 / 100% 100%; -webkit-font-smoothing: antialiased; }
    body::before { content: ''; position: absolute; inset: 0; background: ${tall ? 'linear-gradient(rgb(11 47 41 / .66), rgb(11 47 41 / .52) 34%, transparent 50%)' : 'radial-gradient(ellipse 64% 130% at 0% 78%, rgb(11 47 41 / .9), rgb(11 47 41 / .68) 50%, transparent 82%)'}; }
    main { position: absolute; ${tall ? 'left: 0; right: 0; top: 206px; text-align: center' : 'left: 58px; bottom: 66px'}; text-shadow: 0 2px 20px rgb(11 47 41 / .6); }
    h1 { font: 400 ${tall ? 72 : 110}px/.98 'Young Serif', serif; letter-spacing: -.015em; } p { font: 500 ${tall ? 27 : 32}px/1.3 Lexend, sans-serif; color: #ffc53d; margin-top: ${tall ? 9 : 24}px; }</style>`;
  document.body.innerHTML = `<main><h1>${tall ? 'Lifelong Loop' : 'Lifelong<br>Loop'}</h1><p>Drive, ride or fly<br>across Singapore</p></main>`;
}
