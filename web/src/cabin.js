// Inside the plane: row twelve with its two new students, the cockpit with screens that work, and the man on the ground with the wands.
// It's drawn after the city, in a picture of its own, so that something close to your eyes and something ten kilometres away can both be sharp.
import * as THREE from 'three';
import { MIDDLE } from './airfield.js';
import { model } from './assets.js';
import { NEAR, ORDER, facing } from './city.js';
import { RAD } from './flights.js';
import { Person, lean } from './people.js';
import { shapes } from './planes.js';
import { Rig as Pose, restOf } from './rider.js';
import { make } from './shaders.js';
import * as story from './story.js';

const { min, max, abs, sin, cos, atan2, hypot, round, PI } = Math, clamp = (v, lo, hi) => min(hi, max(lo, v));
const V = new THREE.Vector3(), Q = new THREE.Quaternion(), F = new THREE.Vector3(), UP = new THREE.Vector3(), R0 = new THREE.Vector3(), U0 = new THREE.Vector3();
const INK = '#07151a', SOFT = '#7fa39a', PAPER = '#f4efe0', GREEN = '#4fd6a8', SKY = '#3f86c9', LAND = '#8a5a34', YELLOW = '#ffc53d', CORAL = '#ff7a5c';

export class Cabin {
  constructor(game, pilot, who) {
    Object.assign(this, { game, pilot, ready: false, gone: false, people: [], view: 0, wait: 0, screens: {}, parts: {} });
    this.scene = new THREE.Scene();
    this.base = new THREE.Group(); this.base.position.set(MIDDLE[0], 0, -MIDDLE[1]);
    this.root = new THREE.Group(); this.root.matrixAutoUpdate = false;
    this.base.add(this.root); this.scene.add(this.base);
    this.rooms = { 1: new THREE.Group(), 2: new THREE.Group() };
    this.root.add(this.rooms[1], this.rooms[2]);
    game.need(this.load(who)).catch(() => {});
  }

  async load(who) {
    const N = shapes.cabin, C = shapes.cockpit, { mats } = this.game.city;
    if (!N || !C) return;
    const got = await Promise.all([model('planes/PlaneCockpit'), model('planes/PlaneCabin')]).catch((e) => { console.warn('cabin', e); return null; });
    if (!got || this.gone) return;
    got.forEach((m, i) => {
      const room = this.rooms[i + 1], add = (p, to) => {
        if (p.body) { const b = new THREE.Mesh(p.body, mats.model); b.renderOrder = ORDER.close; to.add(b); }
        if (p.glass) { const g = new THREE.Mesh(p.glass, mats.glass); g.renderOrder = 5; to.add(g); }
      };
      add(m, room);
      for (const [n, p] of Object.entries(m.parts)) {
        const g = this.parts[n] = new THREE.Group();
        g.position.set(...p.at);
        add(p, g);
        if (p.screen) g.add(this.screen(n, p.screen));
        room.add(g);
      }
      if (m.screen) room.add(this.screen(i ? 'cabin' : 'dash', m.screen));
    });
    who.forEach((id, i) => {
      const s = N.seats[i], p = new Person(this.game, id);
      this.rooms[2].add(p.group);
      p.group.position.set(s.at[0], s.at[1] - p.seat, s.at[2]);
      p.group.rotation.set(0, (s.turn ?? 0) * RAD, 0);
      p.seated = i ? 'sit_idle' : 'sit_idle';
      p.play('sit_idle', true, 0);
      p.home = s;
      this.people.push(p);
    });
    if (who.length > 1) { this.people[0].look(this.people[1]); this.people[1].look(this.people[0]); }
    const k = this.kaki = new Person(this.game, 'kaki'), at = C.kaki ?? [C.eye[0] - 0.92, C.eye[1] - 0.16, C.eye[2] + 0.62];
    this.rooms[1].add(k.group);
    k.group.position.set(...at); k.group.rotation.set(0, 0.5, 0);
    k.home = { at };
    k.play('hover');
    await Promise.all([k.ready, ...this.people.map((p) => p.ready)]);
    this.ready = this.prime = true;
    // Drawn a few times behind the curtain, so that the first look inside doesn't make the game stumble.
    this.rooms[1].visible = this.rooms[2].visible = true;
    await new Promise((done) => { let n = 0; const next = () => (++n > 3 ? done() : requestAnimationFrame(next)); next(); setTimeout(done, 500); });
    this.prime = false;
    this.show(this.view);
  }

  screen(name, geo) {
    const c = document.createElement('canvas'), at = shapes.cockpit?.screens?.[name], wide = at ? at.wide / at.tall : 1.25;
    c.width = round(320 * Math.sqrt(wide)); c.height = round(320 / Math.sqrt(wide));
    const t = new THREE.CanvasTexture(c);
    t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.generateMipmaps = false; t.minFilter = THREE.LinearFilter;
    this.screens[name] = { c, t, g: c.getContext('2d', { willReadFrequently: true }) };
    return new THREE.Mesh(geo, make.screen(t, 1.05));
  }

  show(n) { this.view = n; this.rooms[1].visible = n === 1; this.rooms[2].visible = n === 2; this.wait = 0; }

  talk(by, face = 'calm') {
    for (const p of [...this.people, this.kaki]) {
      const on = p && by && story.same(p.id, by);
      if (!p) continue;
      p.talk(on);
      if (on) p.face(face);
      if (p !== this.kaki) p.play(on ? 'sit_idle' : p.home.clip ?? 'sit_idle'); else p.play(on ? 'talk' : 'hover');
    }
    if (by === 'linh' && face === 'thinking') this.people[0]?.look(null);                   // she's looking out of the window
    else if (this.people.length > 1) this.people[0].look(this.people[1]);
  }

  /** Where your eyes are, and which way they look, sitting in the plane. */
  eye(cam, yaw, pitch, m) {
    const N = cam === 1 ? shapes.cockpit : shapes.cabin, at = N.eye, to = N.look ?? [0, -4], a = (to[0] + yaw) * RAD, e = clamp(to[1] + pitch, -80, 80) * RAD;
    V.set(...at).applyMatrix4(m);
    Q.setFromRotationMatrix(m);
    F.set(sin(a) * cos(e), sin(e), cos(a) * cos(e)).applyQuaternion(Q); UP.set(0, 1, 0).applyQuaternion(Q);
    R0.crossVectors(F, U0.set(0, 1, 0)).normalize(); U0.crossVectors(R0, F);
    return { at: [V.x + MIDDLE[0], MIDDLE[1] - V.z, V.y], look: [F.x, -F.z, F.y], roll: -atan2(UP.dot(R0), UP.dot(U0)) };
  }

  lights(m, cam) {
    const N = cam === 1 ? shapes.cockpit : shapes.cabin;
    return (N.lamps ?? []).map(([x, y, z, reach, power = 1]) => { V.set(x, y, z).applyMatrix4(m); return [V.x + MIDDLE[0], MIDDLE[1] - V.z, V.y, reach, [2.1 * power, 1.75 * power, 1.3 * power]]; });
  }

  update(dt) {
    if (!this.ready || this.gone) return;
    const p = this.pilot.p, o = this.pilot;
    this.root.matrix.copy(o.m); this.root.matrixWorldNeedsUpdate = true;
    const eye = this.game.engine.camera.position;
    for (const q of this.view === 2 ? this.people : [this.kaki]) { q.x = p.x; q.y = p.y; q.z = p.z; q.turn = atan2(cos(p.a), -sin(p.a)) + (q.home.turn ?? 0) * RAD; q.update(dt, { x: q.x, y: eye.y, z: -q.y }); }
    if (this.view === 1) { this.kaki.group.position.y = this.kaki.home.at[1] + sin(o.clock * 1.9) * 0.012; this.instruments(dt); } else if ((this.wait -= dt) <= 0) {
      this.wait = 1;
      for (const [n, s] of Object.entries(this.screens)) if (/^screen/.test(n)) { this.seat(s.g, s.c.width, s.c.height); s.t.needsUpdate = true; }
    }
  }

  /** What's on the back of the seat in front: the way they've come, and how much of it is left. */
  seat(g, w, h) {
    const o = this.pilot, togo = o.end && !o.p.ground && !o.drive ? max(0, o.from(o.end).togo) / 1000 : 0, W = story.flightWords, done = 1 - min(1, togo / 9) * 0.12, at = (t) => [w * (0.17 + 0.66 * t), h * (0.60 - 0.30 * sin(t * PI))];
    g.fillStyle = '#0d3a35'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#14524a'; for (const [x, y, a, b] of [[0.20, 0.42, 0.16, 0.10], [0.52, 0.62, 0.20, 0.13], [0.84, 0.52, 0.13, 0.17]]) { g.beginPath(); g.ellipse(w * x, h * y, w * a, h * b, 0.4, 0, 7); g.fill(); }
    g.lineWidth = h * 0.018; g.strokeStyle = '#7fd0bd'; g.setLineDash([h * 0.03, h * 0.03]); g.beginPath(); for (let i = 0; i <= 20; i++) g.lineTo(...at(i / 20)); g.stroke(); g.setLineDash([]);
    g.strokeStyle = YELLOW; g.beginPath(); for (let i = 0; i <= 20; i++) g.lineTo(...at(i / 20 * done)); g.stroke();
    for (const t of [0, 1]) { g.fillStyle = PAPER; g.beginPath(); g.arc(...at(t), h * 0.022, 0, 7); g.fill(); }
    g.fillStyle = YELLOW; g.beginPath(); g.arc(...at(done), h * 0.036, 0, 7); g.fill();
    g.fillStyle = PAPER; g.textBaseline = 'middle'; g.textAlign = 'center'; g.font = `600 ${h * 0.085}px Lexend, sans-serif`; g.fillText(W.from, at(0)[0] + w * 0.02, h * 0.71); g.fillText('Singapore', at(1)[0] - w * 0.03, h * 0.71);
    g.font = `500 ${h * 0.075}px Lexend, sans-serif`; g.fillStyle = '#7fd0bd'; g.fillText(togo > 0.05 ? `${togo.toFixed(1)} km to go` : 'Welcome', w / 2, h * 0.87);
  }

  // ---------------------------------------------------------------- the cockpit's screens
  instruments(dt) {
    const p = this.pilot.p, set = (n, axis, deg) => { const g = this.parts[n]; if (g) g.rotation[axis] = deg * RAD; }, L = shapes.cockpit.levers;
    if (L) for (const [n, q] of Object.entries(L)) set(n, q.axis ?? 'x', q.from + (q.to - q.from) * (n === 'gearlever' ? p.gearGoal : clamp(p.thrust, 0, 1)));
    if ((this.wait -= dt) > 0) return;
    this.wait = 0.09;
    for (const [n, s] of Object.entries(this.screens)) { const draw = n === 'pfd' ? this.horizon : n === 'nav' ? this.map : n === 'mid' ? this.state : null; if (!draw) continue; s.g.setTransform(1, 0, 0, 1, 0, 0); draw.call(this, s.g, s.c.width, s.c.height); s.t.needsUpdate = true; }
  }

  /** How it's tilted, how fast and how high: the picture every pilot looks at first. */
  horizon(g, w, h) {
    const p = this.pilot.p, k = h / 46, cx = w * 0.5, cy = h * 0.46;
    g.fillStyle = INK; g.fillRect(0, 0, w, h);
    g.save();
    g.beginPath(); g.roundRect(w * 0.24, h * 0.07, w * 0.52, h * 0.78, h * 0.06); g.clip();
    g.translate(cx, cy); g.rotate(-(p.bank ?? 0) * RAD); g.translate(0, p.pitch * k);
    g.fillStyle = SKY; g.fillRect(-w, -h * 3, w * 2, h * 3);
    g.fillStyle = LAND; g.fillRect(-w, 0, w * 2, h * 3);
    g.strokeStyle = PAPER; g.lineWidth = 2.4; g.beginPath(); g.moveTo(-w, 0); g.lineTo(w, 0);
    for (let a = -20; a <= 20; a += 5) if (a) { const q = a % 10 ? w * 0.05 : w * 0.10; g.moveTo(-q, -a * k); g.lineTo(q, -a * k); }
    g.stroke();
    g.restore();
    g.strokeStyle = YELLOW; g.lineWidth = 5; g.beginPath(); g.moveTo(cx - w * 0.16, cy); g.lineTo(cx - w * 0.06, cy); g.lineTo(cx - w * 0.06, cy + h * 0.03); g.moveTo(cx + w * 0.16, cy); g.lineTo(cx + w * 0.06, cy); g.lineTo(cx + w * 0.06, cy + h * 0.03); g.stroke();
    g.fillStyle = YELLOW; g.fillRect(cx - 3, cy - 3, 6, 6);
    const box = (x, t, small) => { g.fillStyle = '#10272c'; g.fillRect(x - w * 0.10, cy - h * 0.075, w * 0.20, h * 0.15); g.fillStyle = PAPER; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `600 ${h * 0.095}px Lexend, sans-serif`; g.fillText(t, x, cy); g.fillStyle = SOFT; g.font = `400 ${h * 0.055}px Lexend, sans-serif`; g.fillText(small, x, cy + h * 0.13); };
    box(w * 0.115, String(round(p.v * 3.6)), 'km/h'); box(w * 0.885, String(round(this.pilot.high / 5) * 5), 'm up');
    const n = this.pilot.papi;
    if (this.pilot.end && !p.ground) for (let i = 0; i < 4; i++) { g.fillStyle = n[i] > 0.5 ? '#ffffff' : '#ff3b2a'; g.beginPath(); g.arc(cx + (i - 1.5) * w * 0.07, h * 0.93, h * 0.028, 0, 7); g.fill(); }
  }

  /** The way to the runway, from above. */
  map(g, w, h) { chart(g, w, h, this.game, this.pilot); }

  /** Wheels, flaps and engines. */
  state(g, w, h) {
    const p = this.pilot.p, row = (y, name, say, col) => { g.fillStyle = SOFT; g.textAlign = 'left'; g.font = `400 ${h * 0.08}px Lexend, sans-serif`; g.fillText(name, w * 0.08, y); g.fillStyle = col; g.textAlign = 'right'; g.font = `600 ${h * 0.085}px Lexend, sans-serif`; g.fillText(say, w * 0.92, y); };
    g.fillStyle = INK; g.fillRect(0, 0, w, h); g.textBaseline = 'middle';
    for (let i = 0; i < 4; i++) { const x = w * (0.17 + i * 0.22), v = clamp(p.thrust + sin(this.pilot.clock * 3 + i) * 0.006, 0, 1); g.strokeStyle = '#1f3b41'; g.lineWidth = h * 0.045; g.beginPath(); g.arc(x, h * 0.27, h * 0.13, 2.4, 2.4 + 4.6); g.stroke(); g.strokeStyle = GREEN; g.beginPath(); g.arc(x, h * 0.27, h * 0.13, 2.4, 2.4 + 4.6 * max(0.05, v)); g.stroke(); }
    row(h * 0.58, 'Wheels', p.gear > 0.98 ? 'Down' : p.gear < 0.02 ? 'Up' : 'Moving', p.gear > 0.98 ? GREEN : p.gear < 0.02 ? PAPER : YELLOW);
    row(h * 0.72, 'Flaps', p.flap > 0.9 ? 'Full' : p.flap > 0.1 ? 'Part' : 'In', PAPER);
    row(h * 0.86, 'Row twelve', this.pilot.tale ? 'Talking' : 'Asleep', PAPER);
  }

  /** Wei Jie, out on the ground with two glowing wands. */
  crew(place) { return new Marshal(this.game, place); }

  remove() {
    this.gone = true;
    for (const p of [...this.people, this.kaki]) p?.remove();
    for (const s of Object.values(this.screens)) s.t.dispose();
  }
}

/** The runways ahead, the way down to one of them, and the other planes, seen from above. The captain's screen shows it, and so does the corner of the picture. */
export function chart(g, w, h, game, pilot) {
  const p = pilot.mine ? pilot.p : pilot.seen, e = pilot.mine ? pilot.end : null, s = h / (pilot.high < 60 ? 2600 : 9500), cx = w / 2, cy = h * (e ? 0.80 : 0.6);
  g.fillStyle = INK; g.fillRect(0, 0, w, h);
  if (!p) return;
  g.save();
  g.translate(cx, cy); g.rotate(p.a - PI / 2);
  const at = (x, y) => [(x - p.x) * s, -(y - p.y) * s];
  g.lineCap = 'round';
  for (const r of game.air.data.runways) { g.strokeStyle = e?.runway === r ? PAPER : '#4b636a'; g.lineWidth = e?.runway === r ? 7 : 4; g.beginPath(); g.moveTo(...at(...r.a)); g.lineTo(...at(...r.b)); g.stroke(); }
  if (e) { g.strokeStyle = GREEN; g.lineWidth = 2.4; g.setLineDash([9, 8]); g.beginPath(); g.moveTo(...at(e.x, e.y)); g.lineTo(...at(e.x - e.dir[0] * 9000, e.y - e.dir[1] * 9000)); g.stroke(); g.setLineDash([]); }
  for (const q of game.planes.states) { if (q === p) continue; const [x, y] = at(q.x, q.y); g.fillStyle = q.h > 5 ? YELLOW : '#5d7a80'; g.beginPath(); g.arc(x, y, 4, 0, 7); g.fill(); }
  g.restore();
  g.strokeStyle = CORAL; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.moveTo(cx, cy - 14); g.lineTo(cx, cy + 12); g.moveTo(cx - 12, cy); g.lineTo(cx + 12, cy); g.stroke();
  const q = e && !p.ground && pilot.from(e);
  g.fillStyle = PAPER; g.textAlign = 'left'; g.textBaseline = 'top'; g.font = `600 ${h * 0.085}px Lexend, sans-serif`;
  if (q && q.togo > 0) g.fillText(`${(q.togo / 1000).toFixed(1)} km`, w * 0.06, h * 0.05);
  if (e) { g.textAlign = 'right'; g.fillText(e.n, w * 0.94, h * 0.05); }
}

/** The one who stands in front of a plane twenty times his height, and tells it where to stop. */
class Marshal {
  constructor(game, s) {
    const c = cos(s.a), n = sin(s.a), x = s.x + c * 15.5, y = s.y + n * 15.5;
    this.game = game; this.t = 0; this.stop = 0;
    const p = this.p = new Person(game, 'wei_jie_crew');
    game.need(p.ready);
    p.stand(x, y, [-c, -n], game.air.high(x, y) - game.world.floor(x, y));
    this.wands = [1, -1].map(() => {
      const g = new THREE.CylinderGeometry(0.021, 0.026, 0.44, 8), m = g.attributes.position.count, col = new Uint8Array(m * 4), surf = new Uint8Array(m * 4);
      for (let i = 0; i < m; i++) { const top = g.attributes.position.getY(i) > -0.1; col.set([255, 116, 32, 255], i * 4); surf.set([150, 0, 255, 159], i * 4); if (!top) col.set([255, 90, 20, 255], i * 4); }
      g.setAttribute('color', new THREE.BufferAttribute(col, 4, true)); g.setAttribute('surf', new THREE.BufferAttribute(surf, 4, true));
      const mat = make.model(); mat.uniforms.uLit.value = 5.5;
      const w = new THREE.Mesh(g, mat);
      w.layers.enable(NEAR);
      return w;
    });
    Promise.all([p.ready, restOf('wei_jie_crew')]).then(([, rest]) => {
      if (this.gone || !p.bones) return;
      this.pose = new Pose(p, rest);
      const A = rest.at, k = p.tall / 1.73, l = new THREE.Vector3(), r = new THREE.Vector3(), foot = (s2) => ({ at: A[`foot_${s2}`].clone().add(new THREE.Vector3(s2 === 'l' ? 0.05 : -0.05, 0, 0)), out: 8, point: 0 }), feet = { l: foot('l'), r: foot('r') };
      this.wands.forEach((w, i) => { const b = p.bones[i ? 'hand_r' : 'hand_l']; b.add(w); const d = A[i ? 'hand_r' : 'hand_l'].clone().sub(A[i ? 'lowerarm_r' : 'lowerarm_l']).normalize(), q = rest.turn[i ? 'hand_r' : 'hand_l'].clone().invert(); d.applyQuaternion(q); w.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d); w.position.copy(d).multiplyScalar(0.27); });
      p.pose = () => {
        // Come on, come on... and crossed above his head: stop.
        const go = 0.5 + 0.5 * sin(this.t * 4.4), x = this.stop, up = 1.72 + 0.10 * go, wide = 0.44 - 0.02 * go, mix = (a, b) => a + (b - a) * x;
        l.set(mix(wide, -0.10) * k, mix(up, 2.03) * k, mix(0.06 + 0.30 * go, 0.16) * k); r.set(mix(-wide, 0.10) * k, mix(up, 2.03) * k, mix(0.06 + 0.30 * go, 0.20) * k);
        this.pose.solve({ hips: A.pelvis, lean: 0, nod: -6, tuck: 0, hands: { l, r }, feet });
      };
    }).catch((e) => console.warn('wands', e));
  }
  wave(dt, left) { this.t += dt; this.stop = lean(this.stop, left < 0.5 ? 1 : 0, dt, 7); this.p.update(dt, this.game.engine.camera.position); }
  get at() { return [this.p.x, this.p.y, this.p.z]; }
  remove() { this.gone = true; this.p.remove(); }
}
