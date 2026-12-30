// The Loop bike: its moving parts, whoever is riding it, and where their eyes are. cycle.js decides where it goes.
import * as THREE from 'three';
import { model } from './assets.js';
import { NEAR, ORDER, facing } from './city.js';
import { Person, lean as ease } from './people.js';
import { Rig, restOf } from './rider.js';
import { forget, make, U } from './shaders.js';

const { min, max, abs, sin, cos, atan2, hypot, PI, round } = Math, rad = PI / 180, V3 = THREE.Vector3, Quat = THREE.Quaternion;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => t * t * (3 - 2 * t);
// The measurements in tools/blender/kit_bike.py. Here x is to the bike's left, y up and z forward.
const R = 0.335, AXIS = new V3(0, cos(20 * rad), -sin(20 * rad)), BB = new V3(0, 0.285, -0.070), CRANK = 0.165, GRIP = [0.262, 1.040, 0.118], SWEEP = 33 * rad, SEAT = new V3(0, 0.735, -0.232), PEAK = new V3(0, 0.900, -0.274), SADDLE = 0.165;
const UP_TUBE = SEAT.clone().sub(BB).normalize(), BASKET = new V3(0, 0.700, 0.530), RACK = new V3(0, 0.772, -0.462);
export const LONG = 1.06, TURN = 4.15;                 // metres between the wheels, and metres for one turn of the pedals

/** Which way a hand on the grip faces: out along the grip, up, and forwards. m: 1 for the left. */
function gripFrame(m) {
  const out = new V3(m * cos(SWEEP), -0.05, -sin(SWEEP)).normalize(), back = new V3().crossVectors(new V3(0, 1, 0), out).multiplyScalar(-m).normalize(), up = new V3().crossVectors(out, back).multiplyScalar(-m).normalize();
  if (back.z > 0) back.negate();
  if (up.y < 0) up.negate();
  return { out, back, up, turn: new Quat().setFromRotationMatrix(new THREE.Matrix4().makeBasis(out.clone().multiplyScalar(m), up, back.clone().negate())) };
}
const HOLD = { l: gripFrame(1), r: gripFrame(-1) };

export class Bike {
  constructor(game) {
    Object.assign(this, { game, x: 0, y: 0, z: 0, heading: 0, pitch: 0, lean: 0, steer: 0, speed: 0, spin: 0, crank: 0.8, pump: 0, foot: 1, up: 0, stand: 0, look: 0, nod: 0, size: 1, who: null, rig: null, kid: null, pal: null, palTurn: 0, first: false, gone: false, own: [], shown: '' });
    this.group = new THREE.Group(); this.group.rotation.order = 'YXZ';
    this.tilt = new THREE.Group(); this.machine = new THREE.Group();
    this.group.add(this.tilt); this.tilt.add(this.machine);
    game.engine.scene.add(this.group);
    this.ready = this.build();
  }

  async build() {
    const [m, kit] = await Promise.all([model('vehicles/LoopBike'), model('vehicles/RiderKit')]), paint = this.game.city.mats.model;
    if (this.gone) return;
    this.kit = kit.parts;
    const add = (p, at, to = this.machine, mat = paint) => {
      const g = new THREE.Group();
      g.position.set(...at);
      if (p.body) g.add(this.mesh(p.body, mat));
      if (p.screen) { this.dial = this.makeDial(); g.add(new THREE.Mesh(p.screen, this.dial.mat)); }
      to.add(g);
      return g;
    };
    add(m, [0, 0, 0]);
    const P = this.parts = {}, foot = this.pivot = new V3(...m.parts.steer.at), front = new Set(['wheel_f', 'bell', 'lamp_front']);
    P.steer = add(m.parts.steer, m.parts.steer.at);
    for (const [name, p] of Object.entries(m.parts)) {
      if (name === 'steer') continue;
      const lamp = name.startsWith('lamp') && make.model();
      if (lamp) { this.own.push(lamp); (this.lamps_ ??= []).push(lamp); }
      P[name] = front.has(name) ? add(p, p.at.map((v, i) => v - foot.getComponent(i)), P.steer, lamp || paint) : add(p, p.at, this.machine, lamp || paint);
    }
    this.bellAt = P.bell.position.y;
    this.follow();
  }

  mesh(geometry, mat) { const b = new THREE.Mesh(geometry, mat); b.renderOrder = ORDER.close; b.layers.enable(NEAR); return b; }

  // ---------------------------------------------------------------- the rider
  /** Puts someone on the bike, and perhaps a small child on the seat behind. */
  seat(id, kid = '') {
    this.clear();
    const p = this.who = new Person(this.game, id);
    this.tilt.add(p.group);
    this.seated = Promise.all([restOf(id), p.ready, this.ready, kid && this.carry(kid)]).then(([rest]) => { if (this.who === p && !this.gone) this.fit(rest); });
    return this.seated;
  }

  async carry(id) {
    const p = this.kid = new Person(this.game, id), [rest] = await Promise.all([restOf(id), p.ready, this.ready]);
    if (this.kid !== p || this.gone) return;
    const chair = this.chair = this.mesh(this.kit.child_seat.body, this.game.city.mats.model);
    chair.position.copy(RACK);
    this.machine.add(chair);
    this.tilt.add(p.group);
    p.seated = 'sit_idle';
    p.play('sit_idle', true, 0);
    this.helmet(p, rest, 0xe4694a);
  }

  /** Kaki rides in the basket, with her tail tucked in. */
  bring(kaki) {
    this.pal = kaki;
    kaki.ready.then(() => { if (kaki.bones?.tail_01) kaki.bones.tail_01.scale.setScalar(0.3); });
  }

  clear() {
    for (const p of [this.who, this.kid]) p?.remove();
    for (const m of [this.chair, ...(this.hands ? Object.values(this.hands) : [])]) m?.removeFromParent();
    for (const m of this.mine ?? []) forget(m);
    this.who = this.rig = this.kid = this.chair = this.hands = null;
    this.mine = [];
  }

  /** The saddle, the reach and the grips, for someone of this size. */
  fit(rest) {
    const p = this.who, A = rest.at, s = this.size = clamp(p.tall / 1.72, 0.6, 1), k = p.tall / 1.6;
    this.k = k; this.rest = rest;
    this.machine.scale.setScalar(s);
    this.rig = new Rig(p, rest);
    this.sole = { up: A.foot_l.y, ball: 0.105 * k, drop: A.pelvis.y - A.thigh_l.y, wide: A.thigh_l.x };
    // The saddle goes up until the leg is nearly straight when its pedal is furthest away.
    const reach = (rest.thigh + rest.shin) * 0.955, far = (o) => { const h = this.saddle(o); let d = 0; for (let a = 0; a < 6.28; a += 0.3) { const f = this.pedal('l', a).at; d = max(d, hypot(f.x - this.sole.wide, f.y - h.y + this.sole.drop, f.z - h.z)); } return d; };
    let lo = 0.02, hi = 0.32;
    for (let i = 0; i < 18; i++) { const o = (lo + hi) / 2; if (far(o) < reach) lo = o; else hi = o; }
    this.high = lo;
    this.hips = this.saddle(lo);
    this.parts.saddle.position.copy(SEAT).addScaledVector(UP_TUBE, lo - SADDLE);
    this.grips(s, rest);
    // Then the back leans until the arms are easy.
    this.bow = 13;
    for (; this.bow < 44; this.bow++) { this.sit(0); const { H } = this.rig; if (H.upperarm_l.distanceTo(this.wrist('l')) < (rest.upper + rest.fore) * 0.88) break; }
    this.turnHands(s, rest);
    this.helmet(p, rest, p.id.startsWith('captain') ? 0xffc53d : [0x0f7c66, 0xe4694a, 0x2c8fa8, 0xfbf4e4, 0x8672be][[...p.id].reduce((n, c) => n + c.charCodeAt(0), 0) % 5]);
    p.pose = (dt) => this.sit(dt);
    this.see(this.first);
  }

  /** Where the hips go with the saddle so far up its tube. */
  saddle(o) { return PEAK.clone().addScaledVector(UP_TUBE, o - SADDLE).multiplyScalar(this.size).add(new V3(0, this.rest.sitting - this.who.seat, -0.030 * this.k)); }

  /** Where an ankle goes for its foot to press the pedal, with the crank at an angle: 0 is up, and it turns forwards. */
  pedal(side, a) {
    const m = side === 'l' ? 1 : -1, t = a + (m > 0 ? 0 : PI), s = this.size, point = 10 - 8 * sin(t), f = point * rad, { up, ball } = this.sole, x = (m > 0 ? 0.122 : -0.142) * s, y = (BB.y + CRANK * cos(t) + 0.011) * s, z = (BB.z + CRANK * sin(t)) * s;
    return { at: new V3(x, y + up * cos(f) + ball * sin(f), z + up * sin(f) - ball * cos(f)), point };
  }

  /** Hands that hold on, in the rider's own skin and sleeves. The long ones, with arms, are for the view over the handlebars. */
  grips(s, rest) {
    const size = rest.fore / 0.2135, H = this.hands = {}, tint = (c) => { const m = make.model({ both: true, tint: [c.r, c.g, c.b] }); this.mine.push(m); return m; }, skin = tint(rest.skin), cloth = rest.sleeve && tint(rest.sleeve);
    this.grasp = size / s;
    for (const [side, m] of [['l', 1], ['r', -1]]) {
      const g = H[side] = new THREE.Group(), K = this.kit;
      g.position.set(m * GRIP[0], GRIP[1], GRIP[2]).sub(this.pivot);
      g.quaternion.copy(HOLD[side].turn);
      g.scale.setScalar(this.grasp);
      const near = this.mesh(K[`hand_${side}`].body, skin), arm = cloth ? this.mesh(K[`sleeve_${side}`].body, cloth) : this.mesh(K[`arm_${side}`].body, skin);
      g.add(near, arm);
      Object.assign(g.userData, { near, arm, whole: !cloth });
      this.parts.steer.add(g);
    }
  }

  /** Where a wrist is, with the bars turned as they are now. */
  wrist(side) {
    const { back, up } = HOLD[side], m = side === 'l' ? 1 : -1, g = this.grasp, w = new V3().addScaledVector(back, 0.080 * g).addScaledVector(up, 0.029 * g);
    if (this.rolls) w.applyQuaternion(this.rolls[side]);
    return w.add(new V3(m * GRIP[0], GRIP[1], GRIP[2])).sub(this.pivot).applyQuaternion(this.parts.steer.quaternion).add(this.pivot).multiplyScalar(this.size);
  }

  /** Rolls each hand round its grip until it's in line with the arm. */
  turnHands() {
    this.rolls = null;
    this.sit(0);
    const rolls = {};
    for (const side of ['l', 'r']) {
      const { out, back, turn } = HOLD[side], arm = this.rig.H[`lowerarm_${side}`].clone().sub(this.wrist(side));
      arm.addScaledVector(out, -arm.dot(out)).normalize();
      const angle = back.angleTo(arm), q = rolls[side] = new Quat().setFromUnitVectors(back, arm);
      if (angle > 0.7) q.slerp(new Quat(), 1 - 0.7 / angle);
      this.hands[side].userData.turns = [q.clone().multiply(turn), new Quat().setFromAxisAngle(out, (side === 'l' ? 1 : -1) * 0.10).multiply(turn)];
    }
    this.rolls = rolls;
  }

  /** A helmet to fit, with whatever hair or hat would poke through it tucked away. */
  helmet(p, rest, colour) {
    const f = rest.face, c = new THREE.Color(colour), mat = make.model({ both: true, tint: [c.r, c.g, c.b] }), hat = this.mesh(this.kit.helmet.body, mat), B = p.bones.head, back = rest.turn.head.clone().invert();
    this.mine.push(mat);
    const half = new V3(f.max.x * 1.03, (f.max.y - f.min.y) / 2 * 0.98, (f.max.z - f.min.z) / 2 * 0.97), mid = new V3(0, (f.max.y + f.min.y) / 2 + half.y * 0.17, (f.max.z + f.min.z) / 2 - half.z * 0.05);
    hat.scale.copy(half);
    hat.quaternion.copy(back);
    hat.position.copy(mid).sub(rest.at.head).applyQuaternion(back);
    B.add(hat);
    p.body.geometry = rest.ready(mid, half, p !== this.who);
    p.hat = hat;
  }

  /** In the view over the handlebars you see your own arms, and not the rest of you. Your shadow stays. */
  see(first) {
    this.first = first;
    if (!this.hands) return;
    // From up there the elbows are lower, so that your arms don't hide your hands.
    for (const g of Object.values(this.hands)) { const { near, arm, whole, turns } = g.userData; arm.visible = first; near.visible = !(first && whole); g.quaternion.copy(turns[first ? 1 : 0]); }
    for (const b of [this.who?.body, this.who?.hat]) b?.layers[first ? 'disable' : 'enable'](0);
  }

  /** The rider's pose for this frame. */
  sit() {
    const { rig, crank: a, up: u, k } = this, f = smooth(clamp(this.foot, 0, 1)), push = sin(a) * this.pump, hips = this.hips.clone(), tip = this.tilt.rotation.z;
    hips.y += u * 0.10 * k - f * 0.025 * k; hips.z += u * 0.15 * k + f * 0.09 * k; hips.x += f * 0.045 * k + push * 0.008 - sin(a) * u * 0.03;
    const feet = { l: this.pedal('l', a), r: this.pedal('r', a) };
    if (f > 0) {
      // the left foot on the ground, wherever that is with the bike leaning over
      const g = new V3(0.21 * k, this.sole.up + 0.005, 0.03 * k).applyAxisAngle(new V3(0, 0, 1), -tip), l = feet.l;
      l.at.lerp(g, f); l.at.y += sin(f * PI) * 0.07; l.point *= 1 - f; l.out = 5 + 7 * f;
    }
    const turn = this.steer / rad;
    rig.solve({ hips, lean: (this.bow ?? 14) + u * 14 - f * 3, roll: -push * 2.4 - tip / rad * 0.45, twist: turn * 0.22 + push * 1.5, nod: 3 + this.nod, look: clamp(turn * 0.7 + this.look, -60, 60), hands: { l: this.wrist('l'), r: this.wrist('r') }, feet });
  }

  // ---------------------------------------------------------------- the machine
  get dir() { return [cos(this.heading), sin(this.heading)]; }
  get kmh() { return this.speed * 3.6; }
  hide(on) { this.group.visible = !on; }
  remove() { this.gone = true; this.clear(); this.pal?.remove(); for (const m of this.own) forget(m); this.group.removeFromParent(); this.dial?.t.dispose(); }

  place(x, y, dir, z) {
    Object.assign(this, { x, y, z, heading: atan2(dir[1], dir[0]), pitch: 0, lean: 0, steer: 0, speed: 0, pump: 0, foot: 1, up: 0, stand: 0 });
    this.follow();
  }

  /** Turns the wheels and pedals for a step forward. pedalling: 0 to 1. */
  roll(dt, pedalling) {
    const d = this.speed * dt;
    this.spin = (this.spin + d / (R * this.size)) % (2 * PI);
    this.pump = ease(this.pump, pedalling, dt, 7);
    if (pedalling > 0.05 && this.speed > 0) this.crank += d * 2 * PI / (TURN * this.size);
    else {
      // Coasting, the pedals come level. Standing still, the right one waits near the top, ready to push off.
      const t = this.foot > 0.5 ? PI * 1.25 : round((this.crank - PI / 2) / PI) * PI + PI / 2, gap = ((t - this.crank) % (2 * PI) + 3 * PI) % (2 * PI) - PI;
      this.crank += clamp(gap, -4 * dt, 4 * dt);
    }
    this.crank = (this.crank + 2 * PI) % (2 * PI);
  }

  /** Puts everything where the numbers say. */
  follow() {
    const d = this.dir, P = this.parts;
    this.group.position.set(this.x, this.z, -this.y);
    this.group.rotation.set(-this.pitch, facing(d[0], d[1]), 0);
    this.tilt.rotation.z = -(this.lean + smooth(clamp(this.foot, 0, 1)) * (this.who ? 0.115 : 0) + this.stand * 0.05) + sin(this.crank) * this.up * 0.045;
    for (const p of [this.who, this.kid]) if (p) { p.x = this.x; p.y = this.y; p.z = this.z; p.turn = this.group.rotation.y; }
    if (!P) return;
    P.steer.quaternion.setFromAxisAngle(AXIS, this.steer + this.stand * 0.35);
    P.wheel_f.rotation.x = P.wheel_r.rotation.x = this.spin;
    P.crank.rotation.x = this.crank;
    for (const [n, a] of [['pedal_l', this.crank], ['pedal_r', this.crank + PI]]) { P[n].position.y = BB.y + CRANK * cos(a); P[n].position.z = BB.z + CRANK * sin(a); P[n].rotation.x = (10 - 8 * sin(a)) * rad; }
    P.stand.rotation.x = (1 - this.stand) * 1.38;
    if (this.kid) { const g = this.kid.group, s = this.size; g.position.set(0, (RACK.y + 0.012) * s - this.kid.seat, (RACK.z + 0.02) * s); g.rotation.set(0, 0, 0); }
    if (this.pal) {
      // she faces the way you're going, and turns round to talk to you
      const g = this.pal.group, s = 1 / this.size, t = this.palTurn;
      if (g.parent !== P.steer) P.steer.add(g);
      g.position.copy(BASKET).sub(this.pivot); g.position.z += t * 0.012; g.scale.setScalar(s); g.rotation.set(-0.16 * t, t, 0);
    }
    const night = U.uNight.value;
    for (const m of this.lamps_ ?? []) m.uniforms.uLit.value = 0.6 + night * 5;
  }

  /** The bell gives a little when it's pressed. */
  ring() { this.rung = 1; }
  shake(dt) { if (this.rung > 0 && this.parts) { this.rung = max(0, this.rung - dt * 3); this.parts.bell.position.y = this.bellAt - 0.0015 * this.rung + sin(this.rung * 60) * 0.0012 * this.rung; } }

  /** A place on the bike (metres left, up and forward) as a place on the map. straight: as if it weren't leaning. */
  spot(x, h, z, straight = false) { const v = (straight ? this.group : this.tilt).localToWorld(new V3(x, h, z)); return [v.x, -v.z, v.y]; }

  /** At night: the lamp's light on the path ahead. */
  lamps() {
    const n = U.uNight.value;
    if (!this.group.visible || n < 0.05) return [];
    const d = this.dir;
    return [[this.x + d[0] * 5.5, this.y + d[1] * 5.5, this.z + 1.5, 11, [5.2 * n, 5.0 * n, 4.4 * n]]];
  }

  // ---------------------------------------------------------------- the speedometer
  makeDial() {
    const c = document.createElement('canvas');
    c.width = 296; c.height = 216;
    c.getContext('2d', { willReadFrequently: true });  // drawn by the processor: handing over one drawn on the graphics card holds up the whole picture
    const t = new THREE.CanvasTexture(c);
    t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    const mat = make.screen(t, 1.1);
    this.own.push(mat);
    return { c, t, mat };
  }

  /** How fast, how fast you may go here, and a line underneath. */
  tell(kmh, limit, line = '') {
    if (!this.dial) return;
    const over = limit && kmh > limit + 1.5, say = `${round(abs(kmh))}|${limit}|${line}|${over}`;
    if (say === this.shown) return;
    this.shown = say;
    const { c, t } = this.dial, g = c.getContext('2d'), W = c.width, H = c.height;
    g.fillStyle = over ? '#5a2a00' : '#0b2f29'; g.fillRect(0, 0, W, H);
    // an arc that fills as you go faster, with a mark at the limit
    const cx = 108, cy = 104, r = 78, from = PI * 0.75, most = PI * 1.5, at = (v) => from + most * clamp(v / 36, 0, 1);
    g.lineWidth = 13; g.lineCap = 'round';
    g.strokeStyle = 'rgba(251,244,228,.18)'; g.beginPath(); g.arc(cx, cy, r, from, from + most); g.stroke();
    if (kmh > 0.5) { g.strokeStyle = over ? '#ffb02e' : '#5fd3ae'; g.beginPath(); g.arc(cx, cy, r, from, at(kmh)); g.stroke(); }
    if (limit) { const a = at(limit); g.strokeStyle = '#ffc53d'; g.lineWidth = 6; g.beginPath(); g.moveTo(cx + cos(a) * (r - 14), cy + sin(a) * (r - 14)); g.lineTo(cx + cos(a) * (r + 14), cy + sin(a) * (r + 14)); g.stroke(); }
    g.fillStyle = '#fbf4e4'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = '600 82px Lexend, sans-serif'; g.fillText(String(round(abs(kmh))), cx, cy + 2);
    g.font = '400 22px Lexend, sans-serif'; g.fillText('km/h', cx, cy + 54);
    if (limit) {
      g.fillStyle = '#fbf4e4'; g.beginPath(); g.arc(242, 66, 40, 0, 7); g.fill();
      g.strokeStyle = '#d8412f'; g.lineWidth = 9; g.beginPath(); g.arc(242, 66, 35, 0, 7); g.stroke();
      g.fillStyle = '#12312b'; g.font = '600 38px Lexend, sans-serif'; g.fillText(String(limit), 242, 69);
    }
    g.fillStyle = '#ffc53d'; g.font = '500 26px Lexend, sans-serif'; g.textAlign = 'center';
    g.fillText(line, line && limit ? 236 : W / 2, limit ? 140 : 196);
    t.needsUpdate = true;
  }
}

export { R };
