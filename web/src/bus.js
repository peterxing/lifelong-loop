// The learning bus: a 12 m single-decker that pulls away and brakes like something heavy, with help to keep it in its lane.
import * as THREE from 'three';
import { model } from './assets.js';
import { NEAR, ORDER, facing } from './city.js';
import { Person, lean } from './people.js';
import { make, U } from './shaders.js';
import { sound } from './sound.js';
import { left, unit } from './world.js';

const { min, max, abs, sin, cos, tan, atan2, asin, hypot, sign, PI, ceil } = Math, rad = PI / 180;
const clamp = (v, lo, hi) => min(hi, max(lo, v)), smooth = (t) => t * t * (3 - 2 * t), dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const TOP = 16.7, FRONT = 3.25, REAR = -2.85, DOOR = 5.26;

export class Bus {
  constructor(game) {
    Object.assign(this, { game, x: 0, y: 0, z: 0, heading: 0, speed: 0, wheel: 0, accel: 0, lean: 0, pitch: 0, spin: 0, gas: 0, brake: 0, steer: 0, route: [], near: 0, stop: null, remaining: 0, door: 0, doorGoal: 0, bumps: 0, jerks: 0, reds: 0, lastRed: 1e6, hit: 0, locked: true, placed: false, blinker: 0, blink: 0, help: true, time: 0 });
    this.group = new THREE.Group();
    this.group.rotation.order = 'YXZ';
    this.frame = new THREE.Group();
    this.group.add(this.frame);
    game.engine.scene.add(this.group);
    this.idle = sound.loop('engine_idle_loop');
    this.run = sound.loop('engine_run_loop');
    this.tick = sound.loop('indicator_loop');
    this.ready = this.build();
  }

  async build() {
    const m = await model('vehicles/LoopBus'), paint = make.model({ both: true }), glass = make.glass(), glow = (n) => { const g = make.model(); g.uniforms.uLit.value = n; return g; };
    const add = (p, at, mat = paint) => {
      const g = new THREE.Group();
      g.position.set(...at);
      g.rotation.order = 'YXZ';
      if (p.body) { const b = new THREE.Mesh(p.body, mat); b.renderOrder = ORDER.close; b.layers.enable(NEAR); g.add(b); }
      if (p.glass) { const b = new THREE.Mesh(p.glass, glass); b.renderOrder = 5; g.add(b); }
      this.frame.add(g);
      return g;
    };
    add(m, [0, 0, 0]);
    this.parts = {};
    for (const [name, p] of Object.entries(m.parts)) {
      this.parts[name] = add(p, p.at, name.startsWith('lamp_ind') ? glow(9) : name.startsWith('lamp') ? glow(3) : paint);
      if (p.screen) {
        const c = document.createElement('canvas');
        c.width = 1024; c.height = name === 'display_front' ? 160 : 256;
        const t = new THREE.CanvasTexture(c);
        t.flipY = false;  // glTF pictures count down from the top
        t.colorSpace = THREE.SRGBColorSpace;
        t.anisotropy = 4;
        this.parts[name].add(new THREE.Mesh(p.screen, make.screen(t, 1.6)));
        (this.signs ??= []).push({ name, c, t });
      }
    }
    this.at = Object.fromEntries(Object.entries(this.parts).map(([k, g]) => [k, g.position.clone()]));
    this.display(this.text ?? 'LL  Lifelong Loop');
    this.follow();
  }

  get dir() { return [cos(this.heading), sin(this.heading)]; }
  get kmh() { return this.speed * 3.6; }
  hide(on) { this.group.visible = !on; }

  display(text) {
    this.text = text;
    for (const { name, c, t } of this.signs ?? []) {
      const g = c.getContext('2d'), say = name === 'display_front' ? text : 'LL';
      g.fillStyle = '#060606'; g.fillRect(0, 0, c.width, c.height);
      g.fillStyle = '#ffbe46'; g.textAlign = 'center'; g.textBaseline = 'middle';
      let px = c.height * 0.66;
      do g.font = `600 ${px}px Lexend, sans-serif`; while (g.measureText(say).width > c.width * 0.92 && (px -= 4) > 20);
      g.fillText(say, c.width / 2, c.height * 0.54);
      t.needsUpdate = true;
    }
  }

  seatCaptain(id) {
    if (this.captain?.id === id) return;
    this.captain?.remove();
    const p = this.captain = new Person(this.game, id);
    this.frame.add(p.group);
    p.group.position.set(-0.68, 0.62, 4.55);
    p.group.rotation.set(0, 0, 0);
    p.seated = 'sit_idle';
    p.play('sit_idle', true, 0);
  }

  /** up: how high the road is above the ground there, for bridges. */
  place(x, y, dir, up = 0) {
    Object.assign(this, { x, y, heading: atan2(dir[1], dir[0]), speed: 0, wheel: 0, accel: 0, lean: 0, pitch: 0, z: this.game.world.ground(x, y) + up + 0.05, door: 0, doorGoal: 0, bumps: 0, jerks: 0, reds: 0, lastRed: 1e6, placed: true });
    this.follow();
  }

  setRoute(points, stop) {
    this.route = points;
    this.near = 0;
    this.stop = stop;
    this.tail = new Array(points.length).fill(0);
    for (let i = points.length - 2; i >= 0; i--) this.tail[i] = this.tail[i + 1] + hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]);
    this.remaining = this.tail[0] ?? 0;
  }

  /** How far the front door is past the pole, and how far the bus is from the kerb. */
  offset() {
    const s = this.stop, d = this.dir, sd = [s.dx, s.dy], dx = this.x + d[0] * DOOR - s.x - s.dx * 4.5, dy = this.y + d[1] * DOOR - s.y - s.dy * 4.5, side = dot([this.x - s.x, this.y - s.y], left(sd));
    return [dot([dx, dy], sd), s.half - (side + 1.28)];
  }

  inTheBox() {
    if (!this.stop || hypot(this.x - this.stop.x, this.y - this.stop.y) > 25) return false;
    const [a, b] = this.offset();
    return abs(a) < 4.5 && b < 2.6 && b > -1;
  }

  turnAhead(far) {
    const R = this.route;
    if (R.length < 3) return 0;
    let s = 0, i = this.near;
    while (i + 1 < R.length && s < far) { s += this.tail[i] - this.tail[i + 1]; i++; }
    const a = this.dir, p = R[max(0, i - 1)], q = R[min(i + 1, R.length - 1)], b = unit(q[0] - p[0], q[1] - p[1]);
    return asin(clamp(a[0] * b[1] - a[1] * b[0], -1, 1));
  }

  toggleDoors() {
    if (abs(this.speed) > 0.4) return;
    this.doorGoal = this.doorGoal > 0.5 ? 0 : 1;
    sound.play(this.doorGoal ? 'door_open' : 'door_close');
  }
  get doorsOpen() { return this.door > 0.9; }
  get doorsShut() { return this.door < 0.05; }
  drive(gas, brake, steer) { this.gas = gas; this.brake = brake; this.steer = steer; }

  step(h) {
    const w = this.game.world, hold = this.doorGoal > 0.5 || this.door > 0.05 || this.locked, gas = hold ? 0 : this.gas, stop = hold ? 1 : this.brake, R = this.route, F = this.dir;
    // Follow the route: find the nearest point ahead, then how far we are off it.
    let help = 0;
    if (R.length > 1) {
      const mx = this.x + F[0] * REAR, my = this.y + F[1] * REAR, d2 = (p) => (p[0] - mx) ** 2 + (p[1] - my) ** 2;
      while (this.near + 1 < R.length - 1 && d2(R[this.near + 1]) <= d2(R[this.near])) this.near++;
      const n = this.near, a = R[max(0, n - 1)], b = R[min(n + 1, R.length - 1)], rd = unit(b[0] - a[0], b[1] - a[1]), look = 6.5 + abs(this.speed) * 0.85;
      let s = 0, i = n;
      while (i + 1 < R.length && s < look) { s += this.tail[i] - this.tail[i + 1]; i++; }
      let [ax, ay] = R[i];
      if (i + 1 === R.length && s < look) { ax += rd[0] * (look - s); ay += rd[1] * (look - s); }
      const tx = ax - mx, ty = ay - my, alpha = atan2(F[0] * ty - F[1] * tx, F[0] * tx + F[1] * ty);
      help = atan2(2 * (FRONT - REAR) * sin(alpha), max(4, hypot(tx, ty)));
      this.remaining = this.tail[n] - ((this.x - R[n][0]) * rd[0] + (this.y - R[n][1]) * rd[1]);
    }
    const most = (40 + (9 - 40) * clamp(abs(this.speed) / 16, 0, 1)) * rad;
    let want = -this.steer * most;  // left is positive on the map
    if (this.help && R.length > 1 && this.speed > -0.2) want = clamp(help * (1 - 0.65 * abs(this.steer)) + want * 0.75, -42 * rad, 42 * rad);
    this.wheel = lean(this.wheel, want, h, 5.5);

    // Push and brake like something heavy.
    const before = this.speed;
    let a = gas * 2.3 * (1 - clamp(this.speed / TOP, 0, 1) ** 2);
    if (stop > 0) {
      if (this.speed > 0.05) a -= stop * 4.6;
      else if (!hold && stop > 0.2) a -= stop * 1.2 * (1 - clamp(-this.speed / 3, 0, 1));  // reverse, gently
    }
    a -= sign(this.speed) * (0.10 + 0.05 * abs(this.speed)) * (gas > 0 ? 0.35 : 1);
    this.speed += a * h;
    if ((hold && before > 0 && this.speed < 0) || (gas <= 0 && stop <= 0.2 && abs(this.speed) < 0.06)) this.speed = 0;
    const road = this.speed ? w.nearestRoad(this.x, this.y, 1, 24) : { d: 0, road: { w: 9 } };
    if (!road || road.d > road.road.w / 2 + 1.6) this.speed = clamp(this.speed, -2, max(5, this.speed - 6 * h));  // grass and kerbs are slow

    // It turns about its rear axle.
    const rx = this.x + F[0] * REAR + F[0] * this.speed * h, ry = this.y + F[1] * REAR + F[1] * this.speed * h;
    this.heading += this.speed / (FRONT - REAR) * tan(this.wheel) * h;
    const G = this.dir;
    this.x = rx - G[0] * REAR; this.y = ry - G[1] * REAR;
    this.lean = lean(this.lean, this.speed * this.speed * tan(this.wheel) / (FRONT - REAR), h, 4);
    this.accel = lean(this.accel, (this.speed - before) / max(h, 1e-4), h, 6);
    this.spin += this.speed * h / 0.49;
    let hit = false;
    if (this.speed) {
      for (const o of [4.6, 0, -4.6]) {
        const cx = this.x + G[0] * o, cy = this.y + G[1] * o, [qx, qy, moved] = w.pushOut(cx, cy, 1.3, this.z + 1);
        if (!moved) continue;
        const px = qx - cx, py = qy - cy;
        this.x += px; this.y += py;
        if (o) this.heading += (G[0] * o * py - G[1] * o * px) / max(8, o * o) * 0.4;
        hit = true;
      }
    }
    if (hit) {
      if (abs(this.speed) > 2 && this.hit <= 0) { this.bumps++; this.hit = 1.5; sound.play('gentle_fail', 0.6); }
      this.speed *= 0.08 ** h;
    }
    const f = w.surface(this.x + G[0] * FRONT, this.y + G[1] * FRONT, this.z) + 0.05, r = w.surface(this.x + G[0] * REAR, this.y + G[1] * REAR, this.z) + 0.05;
    this.z = lean(this.z, (f + r) / 2, h, 14);
    this.pitch = lean(this.pitch, atan2(f - r, FRONT - REAR), h, 8);
    this.hit = max(0, this.hit - h);
  }

  update(dt) {
    if (!this.placed) return;
    const was = this.speed, n = clamp(ceil(dt / 0.0167), 1, 4);
    this.time += dt;
    for (let i = 0; i < n; i++) this.step(min(dt, 0.1) / n);
    if (was > 7 && (was - this.speed) / max(dt, 1e-3) > 4.2 && this.time * 0.5 % 1 < dt) this.jerks++;

    // Traffic lights: did we just roll over a red?
    const d = this.dir, [state, far] = this.game.city.signalAhead(this.x + d[0] * 5.5, this.y + d[1] * 5.5, d[0], d[1], 22);
    if (this.lastRed < 3 && (state !== 0 || far > this.lastRed + 4) && this.speed > 2) { this.reds++; this.lastRed = 1e6; }
    this.lastRed = state === 0 ? far : 1e6;

    // Indicators switch themselves on for the player.
    const turn = this.turnAhead(26);
    this.blinker = this.stop && this.remaining < 70 && this.remaining > -4 && this.speed > 0.3 ? 1 : abs(turn) > 0.45 && this.speed > 0.5 ? (turn > 0 ? 1 : -1) : 0;
    this.blink = this.blinker ? this.blink + dt : 0;
    this.door += clamp(this.doorGoal - this.door, -dt * 1.4, dt * 1.4);
    this.follow();
    this.captain?.update(dt);

    const on = this.group.visible && !this.locked && !this.game.held, run = clamp(abs(this.speed) / TOP, 0, 1);
    this.idle(on ? 0.45 * (1 - 0.6 * run) : 0, 0.95 + 0.15 * this.gas);
    this.run(on && run > 0.01 ? 0.10 + 0.55 * run : 0, 0.62 + 0.85 * run + 0.06 * this.gas);
    this.tick(on && this.blinker ? 0.35 : 0);
  }

  follow() {
    const d = this.dir;
    this.group.position.set(this.x, this.z, -this.y);
    this.group.rotation.set(-this.pitch, facing(d[0], d[1]), 0);
    this.frame.rotation.set(-clamp(this.accel * 0.42, -2.2, 2.2) * rad, 0, clamp(this.lean * 0.75, -3.5, 3.5) * rad);
    const P = this.parts;
    if (!P) return;
    for (const [n, steer] of [['wheel_fl', this.wheel], ['wheel_fr', this.wheel], ['wheel_rl', 0], ['wheel_rr', 0]]) P[n]?.rotation.set(this.spin % (2 * PI), steer, 0);
    const e = smooth(this.door);
    // Plug doors: out a little, then back along the side.
    for (const n of ['door_front', 'door_rear']) if (P[n]) P[n].position.set(this.at[n].x + 0.13 * sign(this.at[n].x) * min(e * 3, 1), this.at[n].y, this.at[n].z - 1.08 * e);
    const lit = this.blink % 0.72 < 0.38;
    if (P.lamp_ind_l) P.lamp_ind_l.visible = this.blinker > 0 && lit;
    if (P.lamp_ind_r) P.lamp_ind_r.visible = this.blinker < 0 && lit;
  }

  /** At night the bus lights up its cabin and the road ahead: [x, y, height, reach, colour]. */
  lamps() {
    if (!this.group.visible || U.uNight.value < 0.05) return [];
    const d = this.dir, k = U.uNight.value;
    return [[this.x + d[0] * 12, this.y + d[1] * 12, this.z + 3.2, 24, [9 * k, 8.4 * k, 7.0 * k]], [this.x, this.y, this.z + 2.3, 8, [1.7 * k, 1.4 * k, 1.0 * k]]];
  }
}
