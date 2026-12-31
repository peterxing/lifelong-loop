// The arrivals hall: through the gates, find the right belt, and meet somebody with a sign. Then choose how to go on.
// It stands just inside the real terminal, so the plane you landed is there behind the glass.
import * as THREE from 'three';
import { model } from './assets.js';
import { NEAR, ORDER, facing } from './city.js';
import { mod } from './flights.js';
import { Person, lean, turnTo } from './people.js';
import { profile } from './profile.js';
import { make } from './shaders.js';
import { sound } from './sound.js';
import * as story from './story.js';
import place from './arrivals.json';

const { min, max, abs, sin, cos, hypot, PI, floor, round } = Math, rad = PI / 180;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }, mix = (a, b, t) => a + (b - a) * t, norm = (v) => { const l = hypot(...v) || 1; return v.map((c) => c / l); };
const EXTRAS = ['mr_rahman', 'mdm_chua', 'mr_singh', 'crowd_haziq', 'prof_ong', 'hui_min', 'mr_yeo', 'ms_goh'];   // the first is the officer behind the counter
const CASES = [['RiceCookerBox', 'bima'], ['Suitcase_B', 'bima'], ['Suitcase_A', 'linh'], ['Suitcase_D'], ['Suitcase_C'], ['Suitcase_D'], ['Suitcase_C']], FIRST = 6.2;   // in the order they come round, and how far along the belt the first one is

export class Arrivals {
  constructor(game) {
    Object.assign(this, { game, on: false, words: story.arrivalWords, step: null, n: -1, picked: -1, lines: [], cast: {}, others: [], things: [], signs: {}, where: {}, parts: {}, todo: [], after1: null, reach: 5, clock: 0, built: false, cam: null, at: [16900, -1300], origin: null });
    this.hum = sound.loop('belt_loop');
  }

  /** What the screen depends on: it's built again when this changes. */
  get scene() { return this.on ? `${this.step?.id}|${this.picked}|${!!this.lines.length}|${this.asking}` : ''; }
  get line() { return this.lines[0] ?? null; }

  // ---------------------------------------------------------------- where it is
  /** From the hall's own metres (x to the right as you look at it, z towards you) to the map. */
  spot(x, z) { const { o, d } = this.origin; return [o[0] + d[0] * z - d[1] * x, o[1] + d[1] * z + d[0] * x]; }
  world(x, y, z) { const [a, b] = this.spot(x, z); return [a, b, this.origin.floor + y]; }

  begin() {
    const g = this.game;
    g.fadeThrough(() => {
      const P = g.planes, f = P.flights.find((q) => q.stand === 'B2'), s = f.place, d = [cos(s.a), sin(s.a)], w = g.world;
      g.pilot.leave(); g.metro?.leave(); g.cycle.leave();
      P.clock = mod(f.land + f.takes.in + 75, P.cycle);
      let far = 8;
      while (far < 70 && !w.insideBlock(s.x + d[0] * far, s.y + d[1] * far)) far += 0.5;       // the terminal's wall
      const half = place.size[2] / 2, o = [s.x + d[0] * (far + half + 0.4), s.y + d[1] * (far + half + 0.4)];
      this.origin = { o, d, floor: g.air.high(s.x + d[0] * (far - 2), s.y + d[1] * (far - 2)) + 0.12, turn: facing(...d) };
      this.at = o;
      Object.assign(this, { on: true, n: -1, step: null, picked: -1, lines: [], todo: [], after1: null, lane: 0, view: null, clock: 0, cam: null, asking: false, running: 0, opened: 0, found: false, done: false });
      this.root = new THREE.Group();
      this.root.position.set(o[0], this.origin.floor, -o[1]);
      this.root.rotation.y = this.origin.turn;
      g.engine.scene.add(this.root);
      g.need(this.build());
      sound.setPlace('amb_arrivals', 1.5);
      sound.setMusic('mus_ride', 2);
      g.sky.setHour(19.55);
      g.toasts = [];
      g.jump = true;
      this.next();
    });
  }

  leave() {
    if (!this.on) return;
    this.on = false;
    for (const p of [...Object.values(this.cast), ...this.others]) if (p !== this.game.you && p !== this.game.kaki) p.remove();
    for (const s of Object.values(this.signs)) s.t.dispose();
    this.root?.removeFromParent();
    this.game.you.hide(true); this.game.kaki.hide(true);
    this.hum(0);
    Object.assign(this, { root: null, cast: {}, others: [], things: [], signs: {}, parts: {}, lines: [], step: null, built: false });
  }

  async build() {
    const g = this.game, { mats } = g.city, root = this.root, level = g.engine.q.level, N = place;
    const m = await model('airport/ArrivalsHall').catch((e) => { console.warn('hall', e); return null; });
    if (!m || this.root !== root) return;
    const add = (p, to) => {
      if (p.body) { const b = new THREE.Mesh(p.body, mats.model); b.renderOrder = ORDER.close; b.layers.enable(NEAR); to.add(b); }
      if (p.glass) { const q = new THREE.Mesh(p.glass, mats.glass); q.renderOrder = 5; to.add(q); }
    };
    add(m, root);
    for (const [n, p] of Object.entries(m.parts)) { const q = this.parts[n] = new THREE.Group(); q.position.set(...p.at); q.home = p.at; add(p, q); if (p.screen) q.add(this.screen(n, p.screen, p.at)); root.add(q); }
    if (m.screen) root.add(this.screen('all', m.screen));
    this.paint();
    const T = this.words, put = (id, [x, z, turn], who) => { const p = who ?? new Person(g, id); if (!who) g.need(p.ready); this.stand(p, x, z, turn); this.cast[id] = p; return p; };
    put('linh', N.gates.stand[1]); put('bima', N.gates.stand[2]);
    g.you.hide(false); put('captain', N.gates.stand[3], g.you);
    g.kaki.hide(false); this.cast.kaki = g.kaki; g.kaki.play('hover'); this.kakiAt = null;
    put('daniel_21', this.exits[5]);
    this.board(T.sign);
    N.extras.slice(0, [2, 4, 6, 8][level]).forEach(([x, z, turn, clip, seat], i) => { const p = new Person(g, EXTRAS[i]); g.need(p.ready); this.stand(p, x, z, turn); if (seat) { p.z = this.origin.floor + seat - p.seat; p.seated = clip; } p.play(clip, true, 0); p.place(); this.others.push(p); });
    // Suitcases, going round until somebody lifts them off.
    const L = this.loop = [0], B = N.belt.path;
    for (let i = 1; i <= B.length; i++) { const a = B[i - 1], b = B[i % B.length]; L.push(L[i - 1] + hypot(b[0] - a[0], b[2] - a[2])); }
    await Promise.all(CASES.map(async ([n, owner = null], i) => {
      const q = await model(`airport/${n}`, true).catch(() => null);
      if (!q || this.root !== root) return;
      const b = new THREE.Mesh(q.body, mats.model); b.renderOrder = ORDER.close; b.layers.enable(NEAR);
      const o = new THREE.Group(); o.add(b); o.visible = false; root.add(o);
      this.things.push({ n, o, i, s: -1, owner, side: n === 'RiceCookerBox' ? -0.46 : 0.46, taken: 0 });
    }));
    this.built = true;
  }

  stand(p, x, z, turn = 0) { const [a, b] = this.spot(x, z); Object.assign(p, { x: a, y: b, z: this.origin.floor, turn: this.origin.turn + turn * rad, goal: undefined, seated: '', path: [], way: null, hall: [x, z] }); p.play(p === this.game.kaki ? 'hover' : 'idle'); p.place(); }

  /** A walk through the hall: places to pass, and which way to face at the end. */
  walk(id, way, turn = 0, then = null) { const p = this.cast[id]; if (!p) { then?.(); return; } p.way = way.map((q) => [...q]); p.then = then; p.face1 = turn; p.play('walk', true, 0.2, 1.35); }

  /** Something to do a little later, on the game's own clock, so that a pause pauses it too. */
  soon(t, act) { this.todo.push({ t, act }); }

  stroll(p, dt) {
    if (!p.way && p.goal === undefined) return;
    if (p.way) {
      // Nobody has to watch them cross the whole hall: out of the picture they nearly run.
      const [x, z] = p.hall, [tx, tz] = p.way[0], dx = tx - x, dz = tz - z, d = hypot(dx, dz), pace = p.walkSpeed * 1.45 * dt, off = this.view ? abs(x - this.view[0]) - this.reach : 0, v = off > 0.9 ? max(pace, min(pace * 6, off - 0.9)) : pace;
      if (d <= v) { p.hall = [tx, tz]; p.way.shift(); if (!p.way.length) { p.way = null; p.goal = this.origin.turn + p.face1 * rad; p.play('idle', true, 0.25); const then = p.then; p.then = null; then?.(); } } else { p.hall = [x + dx / d * v, z + dz / d * v]; p.goal = this.origin.turn + Math.atan2(dx, dz); }
      [p.x, p.y] = this.spot(...p.hall);
    }
    if (p.goal !== undefined) { const t = turnTo(p.turn, p.goal); p.turn += t * min(1, dt * 7); if (!p.way && abs(t) < 0.01) p.goal = undefined; }
    p.place();
  }

  // ---------------------------------------------------------------- signs
  screen(name, geo, from = [0, 0, 0]) {
    const box = new THREE.Box3().setFromBufferAttribute(geo.attributes.position), size = box.getSize(new THREE.Vector3()), wide = max(size.x, size.z) / max(0.05, size.y), c = document.createElement('canvas');
    this.where[name] = { at: box.getCenter(new THREE.Vector3()).toArray().map((v, i) => v + from[i]), wide: size.x, high: size.y };
    c.width = clamp(round(256 * Math.sqrt(wide) * (name === 'board' ? 2 : 1.3)), 128, 1024); c.height = round(c.width / wide);
    const t = new THREE.CanvasTexture(c);
    t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    this.signs[name] = { c, t, g: c.getContext('2d') };
    return new THREE.Mesh(geo, make.screen(t, 1.15));
  }

  paint() {
    const T = this.words, each = (n, draw) => { const s = this.signs[n]; if (!s) return; const { c, g } = s; g.fillStyle = '#0b3b33'; g.fillRect(0, 0, c.width, c.height); g.textBaseline = 'middle'; draw(g, c.width, c.height); s.t.needsUpdate = true; };
    const word = (g, t, x, y, px, fill = '#fbf4e4', weight = 600, align = 'left', most = 1e9) => { g.font = `${weight} ${px}px Lexend, sans-serif`; g.fillStyle = fill; g.textAlign = align; g.fillText(t, x, y, most); };
    each('sign_gates', (g, w, h) => { word(g, T.signs.gates, w * 0.05, h * 0.54, h * 0.48, '#ffc53d', 600, 'left', w * 0.72); word(g, '1 – 5', w * 0.95, h * 0.54, h * 0.44, '#fbf4e4', 500, 'right'); });
    each('sign_out', (g, w, h) => { word(g, T.signs.out, w * 0.5, h * 0.54, h * 0.5, '#ffc53d', 600, 'center', w * 0.9); });
    each('belt_no', (g, w, h) => { word(g, T.signs.belt, w / 2, h * 0.26, h * 0.20, '#fbf4e4', 500, 'center'); if (this.found) word(g, String(T.belt), w / 2, h * 0.64, h * 0.56, '#ffc53d', 700, 'center'); else for (const k of [0.36, 0.64]) { g.fillStyle = '#7f7440'; g.fillRect(w * k - w * 0.09, h * 0.61, w * 0.18, h * 0.07); } });
    each('board', (g, w, h) => {
      word(g, T.signs.board, w * 0.05, h * 0.13, h * 0.12, '#ffc53d');
      T.board.forEach(([no, from, belt], i) => { const y = h * (0.33 + i * 0.155); g.fillStyle = i % 2 ? '#0b3b33' : '#0f4a40'; g.fillRect(w * 0.03, y - h * 0.072, w * 0.94, h * 0.144); word(g, no, w * 0.05, y, h * 0.092, '#fbf4e4', 500); word(g, from, w * 0.46, y, h * 0.092, '#fbf4e4', 500); word(g, String(belt), w * 0.95, y, h * 0.10, '#7fd0bd', 700, 'right'); });
    });
    for (let i = 1; i <= 5; i++) each(`lane_${i}`, (g, w, h) => { const open = this.lane === i; g.fillStyle = open ? '#0f7c66' : '#123c45'; g.fillRect(0, 0, w, h); word(g, open ? T.signs.go : String(i), w / 2, h * 0.52, h * (open ? 0.34 : 0.6), '#fbf4e4', 700, 'center', w * 0.9); });
  }

  /** What Daniel's holding up. */
  board(text) {
    const c = document.createElement('canvas'), g = c.getContext('2d');
    c.width = 512; c.height = 340;
    g.fillStyle = '#fffaf0'; g.fillRect(0, 0, 512, 340); g.strokeStyle = '#0f7c66'; g.lineWidth = 16; g.strokeRect(8, 8, 496, 324);
    g.fillStyle = '#12312b'; g.textAlign = 'center'; g.textBaseline = 'middle';
    text.forEach((t, i) => { g.font = `${i ? 700 : 500} ${i ? 88 : 54}px Lexend, sans-serif`; g.fillText(t, 256, i ? 208 : 92, 450); });
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.50, 0.33), make.screen(t, 0.62)), p = this.cast.daniel_21;
    this.signs.card = { c, t };
    m.position.set(0, p.tall * 0.60, 0.33); m.rotation.x = -0.16;
    p.group.add(m);
    p.ready.then(() => p.play('read', true, 0));
  }

  // ---------------------------------------------------------------- what happens
  next() {
    const S = this.words.steps[++this.n];
    if (!S) return;
    Object.assign(this, { step: S, picked: -1, asking: false });
    this.lines = [...(S.lines ?? [])];
    this.speak();
    if (S.id === 'belt') this.running = 0;
    if (S.id === 'ways') { this.opened = max(this.opened, 0.001); sound.play('success', 0.4); }
  }

  /** Daniel, up from his sign to somebody's face. He's bent over it, so he has to aim higher than they are. He keeps both hands on it, even when he's talking. */
  greet(dan, who) { dan.look({ head: () => { const [x, y, z] = who.head(); return [x, y, z + 0.9]; } }); }

  speak() {
    const l = this.line, who = l && this.cast[story.withAge(l.by, 'overseas')], dan = this.cast.daniel_21;
    for (const p of [...Object.values(this.cast)]) { p.talk(false); if (p !== who && !p.way && p !== this.game.kaki && p !== dan) p.look(who ?? null); }
    if (dan && this.step?.id === 'ways') this.greet(dan, who && who !== dan && who !== this.game.kaki ? who : this.cast.linh);
    if (!l) {
      this.asking = !!this.step?.ask;
      // Everyone looks up at the board to read it.
      if (this.asking && this.step.id === 'belt' && this.where.board) { const up = this.world(...this.where.board.at); for (const p of Object.values(this.cast)) if (p !== this.game.kaki && p !== dan) p.look({ head: () => up }); }
      if (!this.asking && this.step?.id !== 'ways') this.after();
      return;
    }
    if (who) { who.face(l.face ?? 'calm'); who.talk(true); if (!who.way && who !== this.game.kaki && who !== dan) who.play(l.face === 'thinking' ? 'think' : l.face === 'worried' ? 'worried' : 'talk'); }
    if (l.act) this.act(l.act);
    sound.blip(story.voiceOf(story.withAge(l.by, 'overseas')));
    this.typed = 0;
  }

  /** Space, a tap or the button: the next line, or on from an answer. */
  go() {
    if (!this.on || this.game.middle) return;
    if (this.lines.length) {
      const p = this.cast[story.withAge(this.line.by, 'overseas')];
      p?.talk(false); if (p && !p.way && p !== this.game.kaki && p !== this.cast.daniel_21) p.play('idle');
      this.lines.shift(); sound.play('page_turn', 0.25); this.speak(); return;
    }
    if (this.step?.ask && this.picked >= 0) {
      // What they say next waits for the thing it's about.
      this.after1 = this.step.then ?? null;
      Object.assign(this, { asking: false, picked: -1, lines: [], step: { ...this.step, ask: null, then: null } });
      this.act(this.step.act);
    }
  }

  tell() { const t = this.after1; if (!t) return; this.after1 = null; this.lines = [...t]; this.speak(); }

  press(n, go) {
    if (this.lines.length) { if (go) this.go(); return; }
    if (this.step?.id === 'ways') { const w = ['mrt', 'bus', 'bike'][n]; if (w) this.choose(w); return; }
    if (this.asking) { if (this.picked < 0) { if (n >= 0) this.answer(n); } else if (go) this.go(); }
  }

  answer(i) {
    const o = this.asking && this.picked < 0 && this.step.ask.options[i];
    if (!o) return;
    this.picked = i;
    if (this.step.id === 'belt') { this.found = true; this.paint(); }
    sound.play(o.right ? 'success' : 'gentle_fail', 0.7);
    this.game.kaki.playOnce(o.right ? 'happy' : 'think');
  }

  act(what) {
    const N = place, close = this.game.tall ? 0.7 : 1, at = (n) => { const [x, z, turn] = N.belt.stand[n]; return [x * close, z, turn]; }, officer = this.others[0], desk = [-17.45, -0.75];
    if (what === 'gates') {
      // One at a time: the officer looks at the letter, then the nearest gate opens.
      const through = (id, to, turn, then) => this.walk(id, [desk], 192, () => {
        const p = this.cast[id], g = N.gates.lanes[0];
        officer?.look(p); officer?.play('talk'); officer?.talk(true); sound.blip(story.voiceOf('mr_rahman'));
        this.soon(1.1, () => {
          officer?.talk(false); officer?.play('idle'); p.playOnce('happy');
          this.walk(id, [[g.at[0] + 0.12, g.at[2] + 1.35]], 180, () => { this.lane = 1; this.paint(); sound.play('gate_open', 0.8); this.soon(0.5, () => this.walk(id, [[g.at[0], g.at[2] + 0.3], g.through, [-9.4, -3.6], [-6.0, 1.9], to], turn, () => {})); this.soon(1.5, then); });
        });
      });
      through('linh', [at(2)[0], at(2)[1]], -48, () => { this.lane = 0; this.paint(); this.tell(); });
      this.soon(2.3, () => through('bima', [at(1)[0], at(1)[1]], 48, () => { this.lane = 0; this.paint(); }));
      this.soon(3.6, () => this.walk('captain', [[-8.6, 3.4], [at(3)[0] + 0.7, at(3)[1] + 0.2]], -58));
    } else if (what === 'belt') { this.running = 0.001; this.things.forEach((q) => { q.s = FIRST - q.i * 1.12; }); sound.play('case_down', 0.7); } else if (what === 'out' && this.cast.linh.hall[0] < 9) {
      const s = this.exits;
      this.walk('linh', [[6.4, 2.6], [10.2, 3.4], [s[0][0], s[0][1]]], s[0][2]); this.walk('bima', [[6.8, 3.0], [10.6, 3.8], [s[1][0], s[1][1]]], s[1][2]); this.walk('captain', [[7.4, 3.6], [11.4, 4.2], [s[2][0], s[2][1] + 0.3]], s[2][2]);
    }
  }

  /** Where everyone stands by the way out: closer together on an upright phone, which sees less from side to side. */
  get exits() { const mid = place.out.camera.look[0], close = this.game.tall ? 0.72 : 1; return place.out.stand.map(([x, z, turn]) => [mid + (x - mid) * close, z, turn]); }

  /** Nothing left to say here: on to the next part. */
  after() { if (this.step && this.words.steps[this.n + 1]) { const n = this.n; this.pause = 0.7; this.pausing = n; } }

  choose(how) {
    if (this.done || this.game.middle) return;
    const g = this.game;
    if ((how === 'mrt' && !g.rail?.rides.overseas) || (how === 'bike' && !g.cycle.rides?.overseas)) return;
    this.done = true;
    profile.data.by = how; profile.save();
    g.rideTo('overseas', how, true);
  }

  skip() {
    if (this.done || this.game.middle) return;
    if (this.step?.id === 'ways') { this.lines = []; this.done = true; this.game.enterStage('overseas'); return; }
    this.n = this.words.steps.length - 2;
    this.todo = []; this.after1 = null; this.lane = 0; this.found = true; this.paint();
    const s = this.exits;
    this.stand(this.cast.linh, ...s[0]); this.stand(this.cast.bima, ...s[1]); this.stand(this.cast.captain, s[2][0], s[2][1] + 0.3, s[2][2]);
    this.running = 1;
    for (const q of this.things) { q.taken = q.owner ? 1 : 0; q.now = null; q.s = FIRST - q.i * 1.12; }
    this.game.jump = true;
    this.next();
  }

  // ---------------------------------------------------------------- every frame
  update(dt) {
    if (!this.on || !this.built) return;
    this.clock += dt;
    const g = this.game, N = place, eye = g.engine.camera.position;
    for (const q of [...this.todo]) if ((q.t -= dt) <= 0) { this.todo.splice(this.todo.indexOf(q), 1); q.act(); if (!this.on) return; }
    for (const p of Object.values(this.cast)) if (p !== g.kaki) this.stroll(p, dt);
    for (const p of [...Object.values(this.cast), ...this.others]) if (p !== g.you && p !== g.kaki) p.update(dt, eye);
    // the paddles of whichever gate is open, and the doors when there's somebody on the way out
    N.gates.lanes.forEach((q, i) => { const open = this.lane === i + 1 ? 1 : 0; for (const s of ['l', 'r']) { const o = this.parts[`gate_${i + 1}_${s}`]; if (o) { o.swing = lean(o.swing ?? 0, open, dt, 6); o.rotation.y = o.swing * q.paddles[s].open * rad; } } });
    if (this.opened > 0) this.opened = min(1, this.opened + dt * 0.8);
    for (const s of ['l', 'r']) { const o = this.parts[`door_${s}`]; if (o) o.position.x = mix(o.home[0], N.out.doors[`door_${s}`][0], smooth(this.opened)); }
    this.luggage(dt);
    if (this.pause > 0 && !this.todo.length && !Object.values(this.cast).some((p) => p.way) && (this.step?.id !== 'belt' || this.lifted()) && (this.pause -= dt) <= 0 && this.pausing === this.n) this.next();
    // Kaki keeps the captain company, on the side away from the others.
    const y = g.you, k = g.kaki, [kx, ky] = this.spot(y.hall[0] + 0.62, y.hall[1] - 0.06), goal = [kx, ky, y.z + y.tall * 0.86 + sin(this.clock * 1.9) * 0.04];
    this.kakiAt = this.kakiAt && !g.jump ? this.kakiAt.map((v, i) => lean(v, goal[i], dt, 3.4)) : goal;
    [k.x, k.y, k.z] = this.kakiAt; k.group.rotation.x = 0; k.turn += turnTo(k.turn, this.line?.by === 'kaki' ? facing(eye.x - k.x, -eye.z - k.y) : y.turn) * min(1, dt * 5); k.place();
  }

  lifted() { return this.running > 0 && this.things.filter((q) => q.owner).every((q) => q.taken >= 1); }

  luggage(dt) {
    const N = place.belt, B = N.path, L = this.loop, long = L?.at(-1);
    if (!L) return;
    const go = this.running > 0 && !(this.step?.id === 'ways' && this.lifted());
    this.pace = lean(this.pace ?? 0, go ? 0.74 : 0, dt, 1.5);
    this.hum(this.on && !this.game.held && !this.game.waiting ? clamp(this.pace, 0, 1) * 0.8 : 0, 0.9 + this.pace * 0.15);
    for (const q of this.things) {
      if (q.taken > 0 && q.owner) {
        // lifted off, down on to the floor, and along beside whoever owns it
        q.taken = min(1, q.taken + dt * 1.6);
        const p = this.cast[q.owner], k = smooth(q.taken), side = q.side, a = p.turn - this.origin.turn, x = p.hall[0] + cos(a) * side - sin(a) * 0.12, z = p.hall[1] - sin(a) * side - cos(a) * 0.12, f = q.from ?? [x, 0, z];
        q.now = q.now && q.taken >= 1 ? [lean(q.now[0], x, dt, 9), 0, lean(q.now[2], z, dt, 9)] : [mix(f[0], x, k), mix(f[1], 0, k) + sin(k * PI) * 0.35, mix(f[2], z, k)];
        q.o.visible = true; q.o.position.set(...q.now); q.o.rotation.set(0, lean(q.o.rotation.y, a, dt, 6), lean(q.o.rotation.z, 0, dt, 9));
        continue;
      }
      if (this.running > 0) q.s += this.pace * dt;
      q.o.visible = q.s > 0;
      if (q.s <= 0) continue;
      const s = q.s % long;
      let i = 0; while (i < L.length - 2 && L[i + 1] < s) i++;
      const a = B[i % B.length], b = B[(i + 1) % B.length], t = (s - L[i]) / max(1e-6, L[i + 1] - L[i]), x = mix(a[0], b[0], t), z = mix(a[2], b[2], t);
      q.o.position.set(x, a[1] + 0.02, z); q.o.rotation.set(0, Math.atan2(b[0] - a[0], b[2] - a[2]), 0);
      const p = q.owner && this.cast[q.owner];
      if (p && !p.way && z > -0.4 && abs(x - (p.hall[0] + (q.owner === 'linh' ? 0.3 : -0.3))) < 0.12 && q.s > 1.5) { q.taken = 0.01; q.from = [x, a[1], z]; sound.play('case_down', 0.8); p.playOnce('cheer'); if (this.things.every((o) => o.owner !== 'bima' || o.taken)) this.tell(); }
    }
  }

  // ---------------------------------------------------------------- where you look from
  near() { const s = this.view ?? [0, 2]; const [x, y] = this.spot(s[0], s[1]); return { x, y }; }

  camera(dt) {
    const g = this.game, tall = g.tall, id = this.step?.id ?? 'gates', card = !this.lines.length && (this.asking || id === 'ways'), a = g.aspect, fov = g.across(tall ? 58 : 52), wide = Math.tan(fov * rad / 2), B = card && id === 'belt' && this.where.board;
    let { at, look } = (id === 'gates' ? place.gates : id === 'belt' ? place.belt : place.out).camera;
    // Everyone in the picture. For the question about the belt, it's the board that you need to read.
    if (B) { const d = B.wide * (tall ? 0.56 : innerHeight <= 520 ? 1.36 : 0.98) / wide; at = [B.at[0], B.at[1] - 0.8, B.at[2] + d]; look = B.at; } else at = [at[0], at[1], at[2] + (a >= 1.6 ? 0 : tall ? -1.2 : 0.4) + (id === 'belt' && !tall ? 0.6 : 0)];
    // A card at the side takes nearly half of the picture, and one along the bottom more than half: what matters goes in the middle of what's left.
    const d = hypot(at[2] - look[2], at[0] - look[0]), over = card && !tall ? d * wide * (innerHeight <= 520 ? 0.54 : 0.44) : 0, up = tall ? (card ? -d * wide / a * 0.56 : 0.1) : card ? 0 : -0.26, sway = profile.data.calm ? 0 : sin(this.clock * 0.21) * 0.12;
    const want = [at[0] + over + sway, at[1], at[2], look[0] + over, look[1] + up, look[2]], c = this.cam = !this.cam || g.jump ? want : this.cam.map((v, i) => lean(v, want[i], dt, 1.9));
    this.view = [c[3], c[5]]; this.reach = d * wide;
    const p = this.world(c[0], c[1], c[2]), q = this.world(c[3], c[4], c[5]);
    return { at: p, look: norm(q.map((v, i) => v - p[i])), fov, roll: 0, ease: 1e9 };
  }

  lights() { return place.lamps.map(([x, y, z, r]) => [...this.world(x, y, z), r, [3.3, 2.85, 2.2]]); }
}
