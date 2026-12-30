// Puts people on bikes: hips on the saddle, hands round the grips, feet turning the pedals.
// The sums are the ones that posed everyone's other moves, in tools/blender/people_moves.py. Here they run every frame, because
// the bars, pedals and ground are never in the same place twice.
import * as THREE from 'three';
import { person } from './assets.js';

const { cos, sin, min, max, sqrt, floor, PI } = Math, rad = PI / 180;
const V3 = THREE.Vector3, Quat = THREE.Quaternion, X = new V3(1, 0, 0), Y = new V3(0, 1, 0), DOWN = new V3(0, -1, 0);
const PARENT = { pelvis: 'root', spine_01: 'pelvis', spine_02: 'spine_01', neck: 'spine_02', head: 'neck' };
for (const s of ['l', 'r']) Object.assign(PARENT, { [`clavicle_${s}`]: 'spine_02', [`upperarm_${s}`]: `clavicle_${s}`, [`lowerarm_${s}`]: `upperarm_${s}`, [`hand_${s}`]: `lowerarm_${s}`, [`thigh_${s}`]: 'pelvis', [`calf_${s}`]: `thigh_${s}`, [`foot_${s}`]: `calf_${s}` });
const BONES = Object.keys(PARENT), clamp = (v, lo, hi) => min(hi, max(lo, v));
const M4 = new THREE.Matrix4();
const pitch = (deg) => new Quat().setFromAxisAngle(X, deg * rad), yawed = (deg) => new Quat().setFromAxisAngle(Y, deg * rad), rolled = (deg) => new Quat().setFromAxisAngle(new V3(0, 0, 1), deg * rad);

/** A frame whose first axis is a and whose second is h, made square to it. */
function frame(a, h) {
  const x = a.clone().normalize(), y = h.clone().addScaledVector(x, -h.dot(x)).normalize();
  return new Quat().setFromRotationMatrix(M4.makeBasis(x, y, new V3().crossVectors(x, y)));
}
/** The turn that takes a limb lying along a0, bending about h0, to one lying along a1 and bending about h1. */
const swing = (a1, h1, a0, h0) => frame(a1, h1).multiply(frame(a0, h0).invert());

const SURFACE = { skin: floor(0.52 * 255), cloth: floor(0.86 * 255), hair: floor(0.46 * 255) };

/** How someone stands at rest, and what the bike needs to know about them: skin, sleeves and the size of their head. */
class Rest {
  constructor(id, p) {
    this.id = id; this.p = p; this.at = {}; this.turn = {};
    const bones = p.skin.skeleton.bones, spare = new V3();
    for (const b of bones) b.matrixWorld.decompose(this.at[b.name] = new V3(), this.turn[b.name] = new Quat(), spare);
    const A = this.at, line = (a, b) => A[b].clone().sub(A[a]);
    this.upper = line('upperarm_l', 'lowerarm_l').length(); this.fore = line('lowerarm_l', 'hand_l').length();
    this.thigh = line('thigh_l', 'calf_l').length(); this.shin = line('calf_l', 'foot_l').length();
    this.limb = {};
    for (const s of ['l', 'r']) {
      for (const [k, a, b] of [['upperarm', 'upperarm', 'lowerarm'], ['lowerarm', 'lowerarm', 'hand']]) {
        const d = line(`${a}_${s}`, `${b}_${s}`).normalize();
        this.limb[`${k}_${s}`] = [d, X.clone().applyQuaternion(new Quat().setFromUnitVectors(d, DOWN).invert())];   // hanging down, an elbow bends about x
      }
      this.limb[`thigh_${s}`] = [line(`thigh_${s}`, `calf_${s}`).normalize(), X];
      this.limb[`calf_${s}`] = [line(`calf_${s}`, `foot_${s}`).normalize(), X];
    }
    // How far the hips are above a seat, from the way they sit on a chair.
    const sit = p.clips.get('sit_idle')?.tracks.find((t) => /pelvis\.position/.test(t.name));
    this.sitting = sit ? sit.values[1] : A.pelvis.y * 0.55;

    const g = p.geometry, C = g.attributes.color, S = g.attributes.surf, I = g.attributes.skinIndex, W = g.attributes.skinWeight, P = g.attributes.position, n = P.count, main = new Uint8Array(n);
    for (let i = 0; i < n; i++) { let best = -1; for (let k = 0; k < 4; k++) { const w = W.getComponent(i, k); if (w > best) { best = w; main[i] = I.getComponent(i, k); } } }
    const of = (name) => bones.findIndex((b) => b.name === name), mean = (bone, kind) => {
      let r = 0, q = 0, b = 0, m = 0;
      for (let i = 0; i < n; i++) if (main[i] === bone && S.array[i * 4] === kind) { r += C.getX(i); q += C.getY(i); b += C.getZ(i); m++; }
      return m ? { m, c: new THREE.Color().setRGB(r / m, q / m, b / m, THREE.SRGBColorSpace) } : { m: 0 };
    };
    this.skin = mean(of('hand_l'), SURFACE.skin).c ?? new THREE.Color(0.6, 0.35, 0.22);
    const cloth = mean(of('lowerarm_l'), SURFACE.cloth), bare = mean(of('lowerarm_l'), SURFACE.skin);
    this.sleeve = cloth.m > bare.m ? cloth.c : null;
    // The head: from ear to ear, from brow to back, and up to the crown. Points are packed into whole numbers in the file; this unpacks them.
    const head = of('head'), real = new THREE.Matrix4().multiplyMatrices(bones[0].matrixWorld, p.skin.skeleton.boneInverses[0]).multiply(p.skin.bindMatrix), at = this.points = new Float32Array(n * 3), v = new V3();
    for (let i = 0; i < n; i++) v.fromBufferAttribute(P, i).applyMatrix4(real).toArray(at, i * 3);
    const box = (kind) => { const b = new THREE.Box3(); for (let i = 0; i < n; i++) if (main[i] === head && (!kind || S.array[i * 4] === kind)) b.expandByPoint(v.fromArray(at, i * 3)); return b; };
    this.face = box(SURFACE.skin);
    this.top = box().max.y;
    Object.assign(this, { main, head, real, neck: of('neck'), names: bones.map((b) => b.name) });
  }

  /**
   * The same person, ready to ride. Their own hands go, because the bike has a pair that can hold on (a child on the back seat
   * keeps theirs). Hair, hats and tudungs are drawn in until they fit under a helmet. mid and half: the middle of the head and its half-sizes.
   */
  ready(mid, half, passenger = false) {
    const known = passenger ? 'carried' : 'dressed';
    if (this[known]) return this[known];
    const g = this.p.geometry, S = g.attributes.surf.array, P = this.points, I = g.index, n = P.length / 3, keep = [], A = this.at, k = this.fore / 0.2135, back = this.real.clone().invert(), pos = new Float32Array(n * 3), v = new V3(), gone = new Uint8Array(n);
    const arms = ['l', 'r'].map((s) => { const e = A[`lowerarm_${s}`], d = A[`hand_${s}`].clone().sub(e).normalize(); return [e, d, this.names.indexOf(`lowerarm_${s}`), this.names.indexOf(`hand_${s}`)]; });
    for (let i = 0; i < n; i++) {
      v.fromArray(P, i * 3);
      const skin = S[i * 4] === SURFACE.skin, part = this.main[i];
      if (skin && !passenger) for (const [e, d, fore, hand] of arms) if (part === hand || (part === fore && v.clone().sub(e).dot(d) > this.fore - 0.034 * k)) gone[i] = 1;
      if (part === this.head || part === this.neck) {
        const x = (v.x - mid.x) / half.x, y = (v.y - mid.y) / half.y, z = (v.z - mid.z) / half.z, rim = 0.06 - 0.16 * clamp(0.5 - z * 0.7, 0, 1), far = Math.hypot(x / 1.05, (y - 0.05) / 0.98, (z + 0.02) / 1.07), most = (skin ? 0.94 : 0.99) + max(0, rim - y) * 1.1;  // ears stay inside a tudung
        if (far > most) { const q = most / far; v.set(mid.x + x * q * half.x, mid.y + (0.05 + (y - 0.05) * q) * half.y, mid.z + z * q * half.z); }
      }
      v.applyMatrix4(back).toArray(pos, i * 3);
    }
    for (let i = 0; i < I.count; i += 3) { const a = I.getX(i), b = I.getX(i + 1), c = I.getX(i + 2); if (!(gone[a] || gone[b] || gone[c])) keep.push(a, b, c); }
    const q = this[known] = new THREE.BufferGeometry();
    for (const [k2, a] of Object.entries(g.attributes)) q.setAttribute(k2, a);
    q.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    Object.assign(q.morphAttributes, g.morphAttributes);
    q.morphTargetsRelative = g.morphTargetsRelative;
    q.setIndex(keep);
    return q;
  }
}

const rests = new Map();
export function restOf(id) {
  if (!rests.has(id)) rests.set(id, person(id).then((p) => new Rest(id, p)).catch((e) => { rests.delete(id); throw e; }));
  return rests.get(id);
}

/** One person's bones, and the sums that move them. Everything is in the bike's own space: x to its left, y up, z forward. */
export class Rig {
  constructor(who, rest) {
    this.who = who; this.rest = rest;
    this.M = Object.fromEntries(BONES.map((k) => [k, new Quat()])); this.M.root = new Quat();
    this.H = Object.fromEntries(BONES.map((k) => [k, new V3()])); this.H.root = new V3();
    this.bones = who.bones;
  }

  place(k) { const { M, H, rest: { at } } = this, up = PARENT[k]; H[k].copy(at[k]).sub(at[up]).applyQuaternion(M[up]).add(H[up]); }

  /**
   * hips: where the pelvis goes. lean: how far the back tips forward, in degrees. hands and feet: l and r.
   * A hand is where the wrist goes; a foot is where the ankle goes, how far the toes point down and how far the knee turns out.
   */
  solve({ hips, lean, roll = 0, twist = 0, nod = 4, look = 0, hands, feet, tuck = 8 }) {
    const { M, H } = this;
    H.pelvis.copy(hips);
    M.pelvis.copy(yawed(twist)).multiply(pitch(lean * 0.42)).multiply(rolled(roll));
    this.place('spine_01'); M.spine_01.copy(M.pelvis).multiply(pitch(lean * 0.33)).multiply(rolled(-roll * 0.7));
    this.place('spine_02'); M.spine_02.copy(M.spine_01).multiply(pitch(lean * 0.25)).multiply(rolled(-roll * 0.6)).multiply(yawed(-twist * 1.4));
    this.place('neck');
    M.head.copy(yawed(look)).multiply(pitch(nod));
    M.neck.copy(M.spine_02).slerp(M.head, 0.45);
    this.place('head');
    for (const [s, m] of [['l', 1], ['r', -1]]) {
      this.place(`thigh_${s}`); this.leg(s, m, feet[s]);
      this.place(`clavicle_${s}`); M[`clavicle_${s}`].copy(M.spine_02).multiply(yawed(-tuck * m));
      this.place(`upperarm_${s}`); this.arm(s, m, hands[s]);
    }
    this.apply(hips);
  }

  /** Where the middle joint of a limb goes, bending towards pole. Returns the way along each half. */
  bend(from, to, a, b, pole) {
    const d = to.clone().sub(from), L = max(d.length(), 1e-6), l = min(L, (a + b) * 0.998), x = clamp((a * a + l * l - b * b) / (2 * a * l), -1, 1);
    d.divideScalar(L);
    const side = pole.clone().addScaledVector(d, -pole.dot(d)).normalize(), one = d.clone().multiplyScalar(x).addScaledVector(side, sqrt(max(0, 1 - x * x))), mid = from.clone().addScaledVector(one, a), two = from.clone().addScaledVector(d, l).sub(mid).normalize();
    return [one, two, side];
  }

  arm(s, m, to) {
    const { M, H, rest: R } = this, U = `upperarm_${s}`, F = `lowerarm_${s}`, [one, two] = this.bend(H[U], to, R.upper, R.fore, new V3(m * 0.62, -0.62, -0.42)), hinge = new V3().crossVectors(two, one);
    if (hinge.lengthSq() < 1e-5) hinge.copy(X);
    M[U].copy(swing(one, hinge, ...R.limb[U])); this.place(F);
    M[F].copy(swing(two, hinge, ...R.limb[F])); this.place(`hand_${s}`);
    M[`hand_${s}`].copy(M[F]);
  }

  leg(s, m, { at, point = 0, out = 5 }) {
    const { M, H, rest: R } = this, T = `thigh_${s}`, K = `calf_${s}`, o = out * rad, pole = new V3(sin(o) * m, 0, cos(o)), [one, two, side] = this.bend(H[T], at, R.thigh, R.shin, pole), hinge = new V3().crossVectors(side, one).normalize();
    if (hinge.dot(new V3(cos(o), 0, -sin(o) * m)) < 0) hinge.negate();
    M[T].copy(swing(one, hinge, ...R.limb[T])); this.place(K);
    M[K].copy(swing(two, hinge, ...R.limb[K])); this.place(`foot_${s}`);
    M[`foot_${s}`].copy(yawed(out * m * 0.6)).multiply(pitch(point));
  }

  /** Gives the bones their turns. */
  apply(hips) {
    const { M, rest: { turn }, bones: B } = this, W = this.W ??= Object.fromEntries(BONES.map((k) => [k, new Quat()])), back = new Quat();
    if (B.root) { B.root.position.set(0, 0, 0); B.root.quaternion.identity(); }
    B.pelvis.position.copy(hips);
    for (const k of BONES) {
      W[k].copy(M[k]).multiply(turn[k]);
      B[k].quaternion.copy(PARENT[k] === 'root' ? W[k] : back.copy(W[PARENT[k]]).invert().multiply(W[k]));
    }
  }
}

export { pitch, rolled, yawed };
