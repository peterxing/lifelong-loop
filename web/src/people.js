// People: how they stand, sit, walk, talk, look at each other and show what they feel.
import * as THREE from 'three';
import * as Skeletons from 'three/addons/utils/SkeletonUtils.js';
import { person } from './assets.js';
import { NEAR, ORDER, facing } from './city.js';
import { make } from './shaders.js';
import { people } from './story.js';
import { unit } from './world.js';

const { min, max, sin, cos, atan2, hypot, PI, random } = Math;
const lean = (v, to, dt, speed) => v + (to - v) * min(1, dt * speed), turnTo = (a, b) => { const d = (b - a) % (2 * PI); return d > PI ? d - 2 * PI : d < -PI ? d + 2 * PI : d; };
const Q = new THREE.Quaternion(), P = new THREE.Quaternion(), V = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0), SIDE = new THREE.Vector3(1, 0, 0);
let skin;

export class Person {
  constructor(game, id) {
    Object.assign(this, { game, id, x: 0, y: 0, z: 0, turn: 0, lift: 0, path: [], running: false, talking: false, clock: random() * 9, mouth: 0, blink: 1 + random() * 3, hold: 0, faceNow: 'calm', rest: id === 'kaki' ? 'hover' : 'idle', seated: '', once: false, clip: '', rate: 1, watching: null, yaw: 0, pitch: 0, level: {}, gone: false });
    const book = people[id] ?? {};
    this.tall = book.tall ?? 1.6;
    this.walkSpeed = book.walk ?? 0.68 * this.tall;
    this.runSpeed = book.run ?? 2.2;
    this.seat = book.seat > 0.05 ? book.seat : 0.21 * this.tall;
    this.group = new THREE.Group();
    this.group.rotation.order = 'YXZ';
    game.engine.scene.add(this.group);
    this.ready = this.load(id);
  }

  async load(id) {
    let p;
    try { p = await person(id); } catch (e) { console.warn('person', id, e); }
    if (!p || this.gone) return;
    const copy = Skeletons.clone(p.scene), old = [];
    copy.traverse((o) => { if (o.isSkinnedMesh) old.push(o); });
    skin ??= make.model({ both: true });
    const body = this.body = new THREE.SkinnedMesh(p.geometry, skin);
    body.bind(old[0].skeleton, old[0].bindMatrix);
    body.position.copy(old[0].position); body.quaternion.copy(old[0].quaternion); body.scale.copy(old[0].scale);
    body.frustumCulled = false;
    body.renderOrder = ORDER.close - 1;
    body.layers.enable(NEAR);
    old[0].parent.add(body);
    for (const o of old) o.removeFromParent();
    this.bones = Object.fromEntries(old[0].skeleton.bones.map((b) => [b.name, b]));
    this.mixer = new THREE.AnimationMixer(copy);
    this.clips = p.clips;
    this.morphs = p.morphs ?? {};
    this.group.add(copy);
    this.inner = copy;
    const c = this.clip || this.rest;
    this.clip = '';
    this.start(c, true, 0, this.rate);
    if (this.action) this.action.time = random() * 2;
    this.mixer.update(0);
  }

  remove() { this.gone = true; this.group.removeFromParent(); this.mixer?.stopAllAction(); this.body?.skeleton.dispose(); }
  get hidden() { return !this.group.visible; }
  hide(on) { this.group.visible = !on; }
  get dir() { return [sin(this.turn), -cos(this.turn)]; }

  start(name, loop, fade, rate) {
    if (!this.clips) { this.clip = name; this.rate = rate; return; }
    const clip = this.clips.get(name) ?? this.clips.get('idle') ?? this.clips.get('hover');
    if (!clip) return;
    if (this.clip === name && loop && !this.once) { if (this.action) this.action.timeScale = rate; return; }
    const was = this.action, a = this.mixer.clipAction(clip);
    a.reset();
    a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity);
    a.clampWhenFinished = true;
    a.timeScale = rate;
    a.play();
    if (was && was !== a) { fade > 0 ? a.crossFadeFrom(was, fade, false) : was.stop(); }
    this.action = a;
    this.clip = name;
    this.once = !loop;
  }

  play(name, loop = true, fade = 0.3, rate = 1) {
    // Someone sitting stays sitting: they stop what they're doing to talk or listen, then go back to it.
    const c = !this.seated || name.startsWith('sit_') ? name : name === 'idle' ? this.seated : 'sit_idle';
    if (loop) this.rest = c;
    this.start(c, loop, fade, rate);
  }

  playOnce(name) {
    if (this.seated || !this.clips?.has(name)) return;
    const rest = this.rest;
    this.start(name, false, 0.25, 1);
    this.rest = rest;
  }

  stand(x, y, dir, lift = 0) {
    this.seated = '';
    this.path = [];
    this.lift = lift;
    this.x = x; this.y = y;
    this.z = this.game.world.floor(x, y) + lift;
    this.turn = facing(dir[0], dir[1]);
    this.place();
  }

  sit(x, y, dir, clip, seat, lift) {
    this.stand(x, y, dir, lift + seat - this.seat);
    this.seated = clip;
    this.play(clip, true, 0);
  }

  walkTo(points, run = false) {
    this.path = points;
    this.running = run;
    if (points.length) this.play(run ? 'run' : 'walk', true, 0.2);
  }

  place() { this.group.position.set(this.x, this.z, -this.y); this.group.rotation.y = this.turn; }
  look(who) { this.watching = who; }
  face(name) { this.faceNow = name; }
  talk(on) { this.talking = on; }

  /** Where the middle of the head is: map metres and height. */
  head() {
    if (this.bones?.head) { this.bones.head.getWorldPosition(V); return [V.x, -V.z, V.y + this.tall * 0.07]; }
    const seated = this.seated ? 0.80 : 0.92;
    return [this.x, this.y, this.z + this.tall * seated];
  }

  morph(name, goal, dt, speed = 8) {
    const i = this.morphs[name];
    if (i === undefined) return;
    const v = this.level[name] = lean(this.level[name] ?? 0, goal, dt, speed);
    this.body.morphTargetInfluences[i] = v < 0.002 ? 0 : v;
  }

  update(dt, eye) {
    if (this.once && this.action && this.action.time >= this.action.getClip().duration - 0.05) { this.once = false; this.clip = ''; this.play(this.rest, true); }
    if (this.path.length) {
      const [tx, ty] = this.path[0], dx = tx - this.x, dy = ty - this.y, d = hypot(dx, dy), speed = this.running ? this.runSpeed : this.walkSpeed;
      if (d < max(0.12, speed * dt * 1.5)) {
        this.path.shift();
        if (!this.path.length) this.play('idle');
      } else {
        this.x += dx / d * speed * dt; this.y += dy / d * speed * dt;
        this.z = lean(this.z, this.game.world.floor(this.x, this.y) + this.lift, dt, 14);
        this.turn += turnTo(this.turn, facing(dx, dy)) * min(1, dt * 7);
      }
      this.place();
    }
    if (!this.mixer || this.hidden) return;
    const far = eye ? hypot(eye.x - this.x, -eye.z - this.y) : 0;
    if (far > 90) return;
    if (this.pose) this.pose(dt); else this.mixer.update(dt);  // someone on a bike is posed by the bike
    if (!dt) return;  // while time stands still the pose isn't made afresh, so a turn of the head would be added again and again
    // Turn the head and neck towards whoever they're watching.
    let yaw = 0, pitch = 0;
    if (this.watching && !this.watching.gone) {
      const [ax, ay, az] = this.head(), [bx, by, bz] = this.watching.head(), y = turnTo(this.turn, facing(bx - ax, by - ay)), d = hypot(bx - ax, by - ay);
      if (Math.abs(y) < 1.83 && d < 12) { yaw = max(-1.08, min(1.08, y)); pitch = max(-0.49, min(0.49, atan2(bz - az, d))); }
    }
    this.yaw = lean(this.yaw, yaw, dt, 4);
    this.pitch = lean(this.pitch, pitch, dt, 4);
    if (Math.abs(this.yaw) + Math.abs(this.pitch) > 0.01 && this.bones?.head) {
      this.inner.updateWorldMatrix(true, true);
      for (const b of [this.bones.neck, this.bones.head]) {
        if (!b) continue;
        b.parent.getWorldQuaternion(P);
        SIDE.set(cos(this.turn), 0, -sin(this.turn));
        Q.setFromAxisAngle(UP, this.yaw * 0.5).multiply(new THREE.Quaternion().setFromAxisAngle(SIDE, -this.pitch * 0.5));
        const back = P.clone().invert();
        b.quaternion.premultiply(P).premultiply(Q).premultiply(back);
        b.updateMatrixWorld(true);
      }
    }
    if (far > 30) return;
    const f = this.faceNow, tired = f === 'tired';
    if ((this.blink -= dt) <= 0) { this.hold = 0.11; this.blink = tired ? 0.8 + random() * 1.4 : 1.8 + random() * 3.4; }
    this.hold -= dt;
    this.morph('blink', this.hold > 0 ? 1 : tired ? 0.38 : 0, dt, 32);
    this.morph('smile', f === 'happy' ? 1 : f === 'calm' ? 0.28 : 0, dt);
    this.morph('sad', f === 'sad' ? 1 : tired ? 0.45 : f === 'worried' ? 0.35 : 0, dt);
    this.morph('brows_up', f === 'surprised' ? 1 : f === 'thinking' ? 0.45 : f === 'happy' ? 0.3 : 0, dt);
    this.morph('brows_worried', f === 'worried' ? 1 : f === 'sad' ? 0.7 : 0, dt);
    if (this.id === 'kaki') {
      // Kaki's face is a little screen with its own expressions.
      this.morph('happy', f === 'happy' ? 1 : 0, dt);
      this.morph('curious', f === 'thinking' || f === 'surprised' ? 1 : 0, dt);
      this.morph('worried', f === 'worried' || f === 'sad' ? 1 : 0, dt);
    }
    if (this.talking) { this.clock += dt; this.mouth = max(0, min(1, 0.45 + 0.55 * sin(this.clock * 21) * sin(this.clock * 7.3 + 1))); } else this.mouth = f === 'surprised' ? 0.35 : 0;
    this.morph('mouth_open', this.mouth, dt, 22);
  }
}

export { lean, turnTo, unit };
