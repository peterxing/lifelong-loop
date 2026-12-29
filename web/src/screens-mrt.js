// The screens for the MRT: the map of the lines, the platform, the ride and the way out.
import * as THREE from 'three';
import { button, choice, h, icon } from './kit.js';
import { MapView } from './draw.js';
import { VIEWS } from './metro.js';
import { codeOn } from './rail.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { min, max, round, hypot } = Math, clamp = (v, lo, hi) => min(hi, max(lo, v));
const far = (m) => (m > 950 ? `${(m / 1000).toFixed(1)} km` : `${max(10, round(m / 10) * 10)} m`), railKind = (line) => line.kind.toUpperCase();
/** A station's code on its line's colour, as on the signs. */
const code = (text, colour) => h('span.code', { style: { '--c': colour } }, text);

export const railScreens = {
  /** Every code a station has, each in its own colour. */
  codes(st) { const R = this.game.rail; return h('span.codes', st.codes.map((c) => code(c, R.lines[R.lineOf(c)].color))); },
  names(st) { return h('p.others', h('span', { lang: 'zh-Hans' }, st.zh), st.ta && h('span', { lang: 'ta' }, st.ta)); },

  // ---------------------------------------------------------------- along the bottom: this stop and the next few
  strip() {
    const g = this.game, m = g.metro, R = g.rail, list = h('ol.beads'), head = h('div.sign'), box = h('section.strip', { 'aria-live': 'off' }, head, list), room = () => (g.tall ? 4 : innerWidth <= 1280 ? 5 : 6);
    this.bind(() => `${m.stop?.service.id}|${m.stop?.k}|${m.stoppedAt === m.stop}|${room()}`, () => {
      const q = m.stop;
      if (!q) return;
      const v = q.service, here = m.stoppedAt === q, all = v.stops, n = all.length, many = min(room(), n), first = v.loop ? q.k - 1 : clamp(q.k - 1, 0, max(0, n - many)), some = Array.from({ length: many }, (_, i) => (v.loop ? all[(first + i + n) % n] : all[first + i])), at = some.indexOf(q);
      box.style.setProperty('--c', v.line.color);
      head.replaceChildren(h('small', here ? 'Now at' : 'Next station'), h('p.name', this.codes(q.station), h('b', q.station.name)), this.names(q.station));
      list.replaceChildren(...some.map((s, i) => h(`li${i < at ? '.done' : i === at ? '.now' : ''}`, h('i'), h('span', s.station.name), R.changes(s.station, v.line).length > 0 && h('span.dots', R.changes(s.station, v.line).slice(0, 3).map((l) => h('i', { style: { '--c': l.color }, title: l.name }))))));
      this.quiet.textContent = here ? `Now at ${q.station.name}` : `Next station: ${q.station.name}`;
    });
    return box;
  },

  viewButton() {
    const m = this.game.metro, b = button('View', { icon: 'camera', kind: 'glass', key: this.input.touch ? '' : 'C', tip: 'Change the view' }, () => m.nextView()), name = b.querySelector('span');
    this.bind(() => m.view(), (v) => { name.textContent = VIEWS[v]; });
    return b;
  },

  mini() {
    const g = this.game, mini = h('canvas.mini', { role: 'img', 'aria-label': 'Map of where you are' }), map = new MapView(mini, g, { mini: true });
    mini.addEventListener('click', () => g.open('map'));
    let wait = 0;
    this.live.push((dt) => { if ((wait -= dt) < 0) { wait = 0.1; map.draw(); } });
    return mini;
  },

  // ---------------------------------------------------------------- the journey, by train
  railRide() {
    const g = this.game, m = g.metro, t = m.tale, s = g.stage, touch = this.input.touch, bar = h('span'), to = t.to.station;
    this.bind(() => round((m.aboard ? clamp(1 - m.left() / t.total, 0, 1) : 0) * 200), (v) => { bar.style.width = `${v / 2}%`; });
    const guest = t.T.guestName;
    return h('div.screen.ride.rail',
      h('section.card.where.dark', h('p.over', code(t.to.code, t.to.service.line.color), `Stop ${story.stageIndex(s.id) + 1} of ${story.stages.length}`), h('h2', { 'data-say': '' }, s.name), h('p.place', `By ${railKind(t.to.service.line)} to ${to.name}`), h('div.bar', bar),
        this.text('p.strong', () => (m.aboard ? (m.stoppedAt === t.to ? "We're here" : `${far(m.left())} to go`) : m.phase === 'boarding' ? 'All aboard' : t.ask ? 'Which platform?' : m.phase === 'here' ? 'Doors open' : 'Your train is coming in'))),
      this.corner(true),
      t.ask && this.question(),
      !t.ask && this.mini(),
      !t.ask && this.strip(),
      h('div.low',
        this.show(h('div.offer', h('p', `${guest} has just got on. The seats are full.`), button('Have my seat', { icon: 'heart', kind: 'go', big: true, key: touch ? '' : 'E', auto: true }, () => m.giveSeat())), () => t.seat === 'asked'),
        this.show(h('div.said', this.text('b', () => (t.by === t.T.guest ? guest : story.nameOf(t.by || 'kaki'))), this.text('p', () => t.said)), () => t.said && t.seat !== 'asked')),
      !t.ask && h('div.tools', this.show(this.viewButton(), () => m.aboard && !m.glide)));
  },

  /** Reading the signs: which of these trains goes our way? */
  question() {
    const g = this.game, m = g.metro, t = m.tale, over = t.picked >= 0, from = t.from.station, to = t.to.station, n = ((t.to.k - t.from.k) + t.to.service.stops.length) % t.to.service.stops.length, good = t.options.find((o) => o.good), bad = over && !t.options[t.picked].good && t.options[t.picked];
    const mixed = new Set(t.options.map((o) => o.stop.service.line)).size > 1, label = (o) => `${mixed ? `${o.stop.service.line.name} ` : /^[A-Z]$/.test(o.stop.letter) ? `Platform ${o.stop.letter}: ` : ''}to ${o.stop.service.sign}`, last = good.stop.service.stops.at(-1).station === to;
    const why = bad ? `That one ${bad.stop.service.line === good.stop.service.line ? 'goes the other way' : 'is another line'}: its next stop is ${bad.next.name}. The signs show where a train ends up, so for ${to.name} look for "${good.stop.service.sign}".` : last ? `Yes. ${to.name} is where this train ends up.` : `Yes. ${to.name} is on the way to ${good.stop.service.sign === to.name ? 'the end' : good.stop.service.sign}.`;
    return h('section.card.ask-train', h('p.over', this.codes(from), h('b', from.name)), h('h2', { 'data-say': '' }, `Which train goes to ${to.name}?`), h('p.note', `It's ${n === 1 ? 'the very next stop' : `${n} stops away`}. The signs show the end of the line, not every stop on the way.`),
      h('div.choices', t.options.map((o, i) => choice(i + 1, label(o), !over ? '' : o.good ? 'right' : t.picked === i ? 'wrong' : 'quiet', (e) => this.chose(e, () => m.answer(i), '.forward')))),
      over && [h('p.why', { 'aria-live': 'polite' }, why), h('div.end', button('Wait for the train', { icon: 'next', kind: 'main.forward', key: 'Enter', auto: true }, () => m.goOn()))]);
  },

  // ---------------------------------------------------------------- exploring: the map of the lines
  railMap() {
    const g = this.game, m = g.metro, R = g.rail, line = m.line, st = m.station, touch = this.input.touch;
    const pickLine = (l) => { const s = l.services[0].stops, near = st.stops.some((q) => q.service.line === l) ? st : s.map((q) => q.station).sort((a, b) => hypot(a.x - st.x, a.y - st.y) - hypot(b.x - st.x, b.y - st.y))[0]; sound.play('ui_tab', 0.6); g.overlook(near, l); };
    const tabs = h('div.lines', { role: 'group', 'aria-label': 'Lines' }, Object.values(R.lines).map((l) => h(`button.line-tab${l === line ? '.on' : ''}`, { type: 'button', style: { '--c': l.color }, 'aria-pressed': String(l === line), 'aria-label': l.name, title: l.name, onclick: () => pickLine(l) }, l.id)));
    // every stop of the line once, in order; branches follow the main run
    const seen = new Set(), stops = [];
    for (const v of line.services) for (const q of v.stops) if (!seen.has(q.station)) { seen.add(q.station); stops.push(q.station); }
    const order = (s) => { const c = codeOn(s, line), n = parseInt(c.replace(/\D/g, ''), 10); return (/^(CG|SW|PW)/.test(c) ? 100 : 0) + (Number.isNaN(n) ? 0 : n); };
    stops.sort((a, b) => order(a) - order(b));
    const list = h('ol.stations.scroll', { style: { '--c': line.color } }, stops.map((s) => h('li', h(`button${s === st ? '.on' : ''}`, { type: 'button', 'aria-current': s === st ? 'true' : undefined, onclick: () => { sound.play('ui_click', 0.7); this.finding = false; g.overlook(s, line); } }, h('i.bead'), h('span.nm', s.name), h('small', codeOn(s, line)), h('span.dots', R.changes(s, line).map((l) => h('i', { style: { '--c': l.color }, title: l.name })))))));
    requestAnimationFrame(() => list.querySelector('.on')?.scrollIntoView({ block: 'nearest' }));
    const panel = h(`section.card.finder.railpanel${this.finding ? '.open' : ''}`, h('h2', { 'data-say': '' }, 'Ride the MRT'), tabs, h('p.linename', h('b', line.name), h('span', `${stops.length} stations. ${line.auto ? 'The trains drive themselves.' : 'Someone is at the front of every train.'}`)), list);
    const toggle = button('Stations', { icon: 'train', kind: 'glass.finds' }, () => { this.finding = panel.classList.toggle('open'); });
    // the station that's picked: where its trains go, and what there is to learn round it
    const ways = R.boards(st), near = g.world.places.filter((p) => p.s !== 'town').map((p) => [min(...st.exits.map((e) => hypot(e.x - p.x, e.y - p.y)), hypot(st.x - p.x, st.y - p.y)), p]).filter(([d]) => d < 900).sort((a, b) => (a[1].s === 'preschool') - (b[1].s === 'preschool') || a[0] - b[0]).slice(0, ways.length < 5 ? 3 : innerHeight < 820 ? 0 : 1);
    const card = h('section.card.found.station.scroll', this.codes(st), h('h3', st.name), this.names(st), h('div.ways', ways.map((w) => this.way(w))),
      near.length > 0 && [h('p.small', 'Places to learn near here'), h('ul.near', near.map(([d, p]) => h('li', h('span', p.n), h('small', far(d)))))],
      button('Walk around here', { icon: 'walk', small: true, wide: true }, () => g.walkOut(null)));
    return h('div.screen.roam.mrt', this.tags(stops), panel, toggle, this.corner(false), h('p.here', this.text('span', () => `${st.name}  ·  ${line.name}`)), card,
      h('div.low', this.howBar('mrt'), !touch && h('p.keys', { 'aria-hidden': 'true' }, 'Click a station, then a train. W A S D to move the map, scroll to go closer.')),
      touch && h('div.touchpad', this.stick('Move'), h('div.lift', this.holder('up', 'up', 'Up'), this.holder('down', 'down', 'Down'))));
  },

  /** One train you could take: where it's going and the stop it makes first. */
  way(w, act) {
    const g = this.game, q = w.stop;
    return h('button.way', { type: 'button', style: { '--c': w.line.color }, onclick: () => { sound.play('ui_click', 0.7); act ? act(q) : g.toPlatform(q); } }, h('span.code', { style: { '--c': w.line.color } }, w.line.id), h('span', h('b', `To ${q.service.sign}`), h('small', `Next stop: ${w.next.name}`)), icon('next'));
  },

  /** Names of the stations, floating over the island. Where two would overlap, the more important one stays. */
  tags(stops) {
    const g = this.game, m = g.metro, R = g.rail, v = new THREE.Vector3(), cam = g.engine.camera, all = stops.map((s) => { const e = h(`button.tag${s === m.station ? '.on' : ''}`, { type: 'button', tabIndex: -1, 'aria-hidden': 'true', onclick: () => { sound.play('ui_click', 0.7); g.overlook(s, m.line); } }, s.name); return { s, e, z: m.net.high(s.x, s.y, s.stops[0]), rank: s === m.station ? 0 : s.stops.length > 4 ? 1 : 2, on: null }; }).sort((a, b) => a.rank - b.rank);
    let tick = 0;
    this.live.push(() => {
      const W = innerWidth, H = innerHeight, left = g.tall ? 0 : W * 0.27, taken = [], check = tick++ % 4 === 0;
      for (const t of all) {
        v.set(t.s.x, t.z, -t.s.y).project(cam);
        const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H - 14;
        if (check) {
          t.w ||= t.e.offsetWidth;
          const b = [x - t.w / 2 - 4, y - 25, x + t.w / 2 + 4, y + 3], on = v.z < 1 && x > left && x < W && y > 60 && y < H - 90 && !taken.some((q) => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]);
          if (on) taken.push(b);
          if (on !== t.on) { t.on = on; t.e.style.visibility = on ? 'visible' : 'hidden'; }
        }
        if (t.on) t.e.style.transform = `translate(${(x - t.w / 2).toFixed(1)}px, ${(y - 22).toFixed(1)}px)`;
      }
    });
    // a tap on the picture picks the nearest station of any line
    this.live.push(() => {
      const p = this.input.tap;
      if (!p) return;
      this.input.tap = null;
      let best = 30, hit = null;
      for (const s of R.stations) { v.set(s.x, m.net.high(s.x, s.y, s.stops[0]), -s.y).project(cam); if (v.z > 1) continue; const d = hypot((v.x + 1) / 2 * innerWidth - p[0], (1 - v.y) / 2 * innerHeight - p[1]) + (stops.includes(s) ? 0 : 8); if (d < best) { best = d; hit = s; } }
      if (hit) { sound.play('ui_click', 0.7); g.overlook(hit, stops.includes(hit) ? m.line : null); }
    });
    return h('div.tags', all.map((t) => t.e));
  },

  // ---------------------------------------------------------------- exploring: on the platform and on the train
  railRoam() {
    const g = this.game, m = g.metro, R = g.rail, touch = this.input.touch, v = m.service, off = m.phase === 'off' || m.phase === 'leaving', st = off ? m.station : null, last = !m.next, hint = (e, get) => this.show(e, get);
    const where = h('section.card.where.dark', h('p.over', h('span.code', { style: { '--c': v.line.color } }, v.line.id), `to ${v.sign}`), h('h2', { 'data-say': '' }, this.text('span', () => (off ? st.name : m.stop.station.name))),
      this.text('p.strong', () => (off ? "You've got off" : m.phase === 'wait' ? 'Your train is coming in' : m.phase === 'here' ? 'The doors are open' : m.phase === 'boarding' ? 'Find a seat' : m.stoppedAt ? (last ? 'The end of the line. Everybody off, please.' : m.doors > 0.5 ? 'Doors open' : 'Doors closing') : `Next station, ${far(m.togo)}`)));
    const act = (label, pic, key, when, fn) => hint(button(label, { icon: pic, kind: 'go', big: true, key: touch ? '' : key, auto: true }, fn), when);
    const quick = h('div.tools', hint(this.viewButton(), () => m.aboard && !m.glide),
      hint(button('Faster', { icon: 'skip', kind: 'glass', key: touch ? '' : 'F', tip: 'Go faster' }, () => m.faster()), () => m.aboard && !m.glide && !m.hands), hint(button(m.hands ? 'Hand back' : 'Take the controls', { icon: 'hands', kind: 'glass', key: touch ? '' : 'R' }, () => m.takeControls()), () => m.aboard && !m.glide && !last));
    this.bind(() => m.rate, (r) => { const s = quick.children[1].querySelector('span'); s.textContent = r > 1 ? `${r} times as fast` : 'Faster'; quick.children[1].classList.toggle('on', r > 1); });
    const out = off && h('section.card.found.station.exitcard.scroll', this.codes(st), h('h3', st.name), this.names(st), h('p.small', 'Walk out'), h('div.exits', (st.exits.length ? st.exits : [null]).map((e) => button(e ? `Exit ${e.ref}` : 'Outside', { small: true }, () => g.walkOut(e)))), h('p.small', 'Or take another train'), h('div.ways', R.boards(st).map((w) => this.way(w, (q) => m.change(q)))), button('Map of the lines', { icon: 'map', small: true, wide: true }, () => g.toMap()));
    return h(`div.screen.roam.rail.riding${m.hands ? '.hands' : ''}`, where, this.corner(false), out, !off && this.mini(), !off && this.strip(),
      h('div.low', this.show(this.text('p.ahead', () => m.said), () => m.said && m.phase !== 'ride'),
        m.hands && this.show(this.text('p.ahead', () => `Stop at ${m.stop.station.name}: ${m.target - m.d > 0 ? `${far(m.target - m.d)} ahead` : `${round(m.d - m.target)} m too far. Hold the brake to back up`}`), () => m.phase === 'ride' && m.target - m.d < 420),
        act('Get on', 'train', 'E', () => m.phase === 'here' && m.doors > 0.8, () => m.board()), act('Get off here', 'door', 'E', () => m.phase === 'stop' && m.doors > 0.8 && !m.glide, () => m.getOff())),
      !off && h('p.speedo', this.text('b', () => String(round(Math.abs(m.kmh)))), h('span', 'km/h')),
      !off && quick, !off && button(`Leave the ${railKind(v.line)}`, { icon: 'back', kind: 'glass.leaverail' }, () => g.toMap()),
      touch && m.hands && !off && this.railPedals());
  },

  railPedals() {
    const I = this.input, hold = (label, cls, key) => {
      const b = h(`button.pedal.${cls}`, { type: 'button' }, label), off = () => { I.held[key] = 0; b.classList.remove('down'); };
      b.addEventListener('pointerdown', (e) => { e.preventDefault(); b.setPointerCapture(e.pointerId); I.held[key] = 1; b.classList.add('down'); sound.wake(); });
      for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, off);
      b.addEventListener('contextmenu', (e) => e.preventDefault());
      return b;
    };
    return h('div.touchpad', h('span'), h('div.pedals', hold('Brake', 'brake', 'brake'), hold('Go', 'go', 'gas')));
  },
};
