// Changi Airport on the ground: runways, taxiways, stands, their paint and their lights, as web/tools/air.py laid them.
// The planes themselves are in planes.js, which drives on these.
import * as THREE from 'three';
import { unzlibSync } from 'fflate';
import { geometry } from './assets.js';
import { FAR, NEAR, ORDER } from './city.js';
import { U } from './shaders.js';
import { get } from './world.js';

const { hypot, min, max, abs, sin, cos, atan2, floor, PI } = Math;
const smooth = (t) => t * t * (3 - 2 * t), clamp = (v, lo, hi) => min(hi, max(lo, v));
export const MIDDLE = [17000, -1500], REACH = 9000;   // where the airport is, and from how far away its paving is drawn
// What each layer of air.z looks like: colour, and the kind of surface (see GROUND in shaders.js; 0 takes the colour as it is).
const LOOKS = [[178, 174, 164, 10], [126, 127, 126, 0], [98, 99, 105, 0], [70, 71, 76, 1], [226, 224, 214, 4], [222, 164, 40, 5], [176, 66, 50, 0], [44, 45, 49, 0]];
const LAMPS = [[1, 0.96, 0.86], [0.25, 1, 0.5], [1, 0.16, 0.10], [0.24, 0.42, 1], [1, 0.72, 0.25], [1, 0.98, 0.92]];

/** Differences between neighbours, back into points. */
export function points(list) {
  const out = new Array(list.length / 2);
  for (let i = 0, x = 0, y = 0; i < out.length; i++) out[i] = [(x += list[i * 2]) / 10, (y += list[i * 2 + 1]) / 10];
  return out;
}

/** Many copies of one thing that hardly ever move, all in a single draw. They're placed from the middle of the airport, so nothing has to be sent again when the camera moves. */
export class Herd {
  constructor(root, geo, mat, { shadow = 0, order = 0 } = {}) { Object.assign(this, { root, geo, mat, shadow, order, room: 0, n: 0, mesh: null, tints: null }); }

  begin() { this.n = 0; }
  /** m: a matrix whose place is already counted from the middle of the airport. */
  add(m, tint = null) {
    if (this.n === this.room) this.grow();
    m.toArray(this.mesh.instanceMatrix.array, this.n * 16);
    if (tint && this.tints) this.tints.array.set(tint, this.n * 6);
    this.n++;
  }
  grow() {
    const old = this.mesh, was = this.tints;
    this.room = max(8, this.room * 2);
    let geo = this.geo;
    if (this.mat.tinted) {
      geo = new THREE.BufferGeometry();
      for (const [k, a] of Object.entries(this.geo.attributes)) geo.setAttribute(k, a);
      geo.setIndex(this.geo.index);
      this.tints = new THREE.InstancedInterleavedBuffer(new Float32Array(this.room * 6), 6, 1).setUsage(THREE.DynamicDrawUsage);
      if (was) this.tints.array.set(was.array);
      geo.setAttribute('tintA', new THREE.InterleavedBufferAttribute(this.tints, 3, 0));
      geo.setAttribute('tintB', new THREE.InterleavedBufferAttribute(this.tints, 3, 3));
    }
    const m = this.mesh = new THREE.InstancedMesh(geo, this.mat, this.room);
    m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    m.frustumCulled = false;
    m.renderOrder = this.order;
    if (this.shadow & NEAR) m.layers.enable(NEAR);
    if (this.shadow & FAR) m.layers.enable(FAR);
    if (old) { m.instanceMatrix.array.set(old.instanceMatrix.array); this.root.remove(old); old.dispose(); }
    this.root.add(m);
  }
  end() {
    const m = this.mesh;
    if (!m) return;
    m.visible = this.n > 0;
    m.count = this.n;
    m.instanceMatrix.needsUpdate = true;
    if (this.tints) this.tints.needsUpdate = true;
  }
}

export class Airfield {
  constructor(game) {
    Object.assign(this, { game, world: game.world, root: new THREE.Group(), data: null, built: false, asked: false, pieces: [], papi: null, over: [] });
    this.root.position.set(MIDDLE[0], 0, -MIDDLE[1]);
    this.root.visible = false;
    game.city.root.add(this.root);
  }

  async load() {
    const d = this.data = await get('map/air.json');
    this.over = d.over;
    this.stands = d.stands;
    this.byStand = new Map(d.stands.map((s) => [s.n, s]));
    // Every runway from both ends: where it begins, which way you land on it, and how long it is.
    this.ends = d.runways.filter((r) => r.use || (r.id === '03/21' && !r.home)).flatMap((r) => {
      const [low, high] = r.id.split('/'), l = hypot(r.b[0] - r.a[0], r.b[1] - r.a[1]), dir = [(r.b[0] - r.a[0]) / l, (r.b[1] - r.a[1]) / l];
      return [{ n: low, runway: r, x: r.a[0], y: r.a[1], dir, long: l, w: r.w }, { n: high, runway: r, x: r.b[0], y: r.b[1], dir: dir.map((v) => -v), long: l, w: r.w }];
    });
    return this;
  }
  end(name) { return this.ends.find((e) => e.n === name); }

  /** How high the paving is at a spot: the ground, or the bridge over the road. */
  high(x, y) { return this.world.ground(x, y) + this.lift(x, y); }
  lift(x, y) {
    for (const o of this.over) {
      const dx = x - o.x, dy = y - o.y, s = dx * o.dx + dy * o.dy, t = dy * o.dx - dx * o.dy;
      if (abs(t) > 24 || s < o.back || s > o.fore) continue;
      const end = s < 0 ? -o.back : o.fore;
      return o.top * smooth(clamp((end - abs(s)) / (end - 34), 0, 1));
    }
    return 0;
  }

  // ---------------------------------------------------------------- building it
  async build() {
    if (this.asked) return;
    this.asked = true;
    try {
      const b = unzlibSync(new Uint8Array(await get('map/air.z', 'arrayBuffer')));
      this.unpack(b);
      this.bridges();
      this.lamps();
      this.built = true;
    } catch (e) { console.warn('airfield', e); this.asked = false; }
  }

  /** One mesh for each square kilometre. Its layers are in order, lowest first, so the paint ends up on top. */
  unpack(b) {
    const v = new DataView(b.buffer, b.byteOffset), { x0, y0 } = this.world.island, raised = { pos: [], nrm: [], col: [], surf: [], idx: [] };
    const near = this.game.engine.q.level > 0;
    let at = 2;
    for (let c = v.getUint16(0, true); c > 0; c--) {
      const i = v.getInt16(at, true), j = v.getInt16(at + 2, true), many = b[at + 4], X = x0 + i * 1000, Y = y0 + j * 1000, pos = [], col = [], idx = [];
      at += 5;
      for (let k = 0; k < many; k++) {
        const kind = b[at], n = v.getUint16(at + 1, true), m = v.getUint32(at + 3, true), first = pos.length / 3, [r, g, bl, surf] = LOOKS[kind], up = new Float32Array(n), xs = new Float32Array(n), ys = new Float32Array(n), own = new Map();
        at += 7;
        for (let q = 0, s = 0; q < n; q++, at += 2) xs[q] = X + (s += v.getInt16(at, true)) / 20;
        for (let q = 0, s = 0; q < n; q++, at += 2) ys[q] = Y + (s += v.getInt16(at, true)) / 20;
        for (let q = 0; q < n; q++, at += 2) up[q] = v.getInt16(at, true) / 100;
        for (let q = 0; q < n; q++) { pos.push(xs[q] - MIDDLE[0], this.world.ground(xs[q], ys[q]), MIDDLE[1] - ys[q]); col.push(r, g, bl, surf * 16); }
        const tri = new Int32Array(m);
        for (let q = 0, s = 0; q < m; q++, at += 2) tri[q] = s += v.getInt16(at, true);
        if (kind === 6 && !near) continue;
        for (let q = 0; q < m; q += 3) {
          const t = [tri[q], tri[q + 1], tri[q + 2]];
          if (max(up[t[0]], up[t[1]], up[t[2]]) < 0.03) { idx.push(first + t[0], first + t[1], first + t[2]); continue; }
          for (const p of t) {  // up on the bridge it's a surface of its own
            if (!own.has(p)) { own.set(p, raised.pos.length / 3); raised.pos.push(xs[p] - MIDDLE[0], this.world.ground(xs[p], ys[p]) + up[p] + [0, 0, 0.02, 0.02, 0.05, 0.05, 0.05, 0.035][kind], MIDDLE[1] - ys[p]); raised.nrm.push(0, 127, 0, 0); raised.col.push(r, g, bl, 255); raised.surf.push(210, 0, 0, 0); }
            raised.idx.push(own.get(p));
          }
        }
      }
      if (!idx.length) continue;
      const n = pos.length / 3, nrm = new Int8Array(n * 4);
      for (let q = 0; q < n; q++) nrm[q * 4 + 1] = 127;
      const mesh = new THREE.Mesh(geometry({ pos: new Float32Array(pos), nrm, col: new Uint8Array(col), idx: n < 65536 ? new Uint16Array(idx) : new Uint32Array(idx) }), this.game.city.mats.road);
      mesh.renderOrder = ORDER.paving - 0.5;
      this.root.add(mesh);
      this.pieces.push(mesh);
    }
    if (raised.idx.length) this.solid(raised);
  }

  solid({ pos, nrm, col, surf, idx }, shadow = NEAR | FAR) {
    const n = pos.length / 3, m = new THREE.Mesh(geometry({ pos: new Float32Array(pos), nrm: new Int8Array(nrm), col: new Uint8Array(col), surf: new Uint8Array(surf), idx: n < 65536 ? new Uint16Array(idx) : new Uint32Array(idx) }), this.game.city.mats.model);
    if (shadow & NEAR) m.layers.enable(NEAR);
    if (shadow & FAR) m.layers.enable(FAR);
    this.root.add(m);
    return m;
  }

  /** What holds the taxiways up over Airport Boulevard: grass banks either side, and a bridge in the middle. */
  bridges() {
    const B = { pos: [], nrm: [], col: [], surf: [], idx: [] }, W = this.world, GRASS = [88, 104, 52], STONE = [196, 190, 178], DARK = [140, 137, 130];
    const quad = (a, b, c, d, tint, shade = 255) => {
      const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], w = [d[0] - a[0], d[1] - a[1], d[2] - a[2]], n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], l = hypot(...n) || 1, first = B.pos.length / 3;
      for (const p of [a, b, c, d]) { B.pos.push(p[0] - MIDDLE[0], p[2], MIDDLE[1] - p[1]); B.nrm.push(n[0] / l * 127, n[2] / l * 127, -n[1] / l * 127, 0); B.col.push(...tint, shade); B.surf.push(225, 0, 0, 0); }
      B.idx.push(first, first + 1, first + 2, first, first + 2, first + 3);
    };
    const both = (a, b, c, d, tint, shade) => { quad(a, b, c, d, tint, shade); quad(d, c, b, a, tint, shade); };
    for (const o of this.over) {
      const HALF = 19.6, at = (s, t) => [o.x + o.dx * s - o.dy * t, o.y + o.dy * s + o.dx * t], [open0, open1] = [-31, 27], thick = 1.4;
      const top = (s, t) => { const [x, y] = at(s, t); return [x, y, this.high(x, y)]; }, foot = (s, t) => { const [x, y] = at(s, t); return [x, y, W.ground(x, y) - 0.05]; };
      const steps = []; for (let s = o.back; s < o.fore; s += 12) steps.push(s); steps.push(open0, open1, o.fore); steps.sort((a, b) => a - b);
      for (let k = 0; k + 1 < steps.length; k++) {
        const a = steps[k], b = steps[k + 1], bridge = a >= open0 && b <= open1;
        if (b - a < 0.1) continue;
        for (const m of [-1, 1]) {
          const A = top(a, m * HALF), C = top(b, m * HALF), ha = A[2] - foot(a, m * HALF)[2], hb = C[2] - foot(b, m * HALF)[2];
          if (bridge) {
            const low = (p) => [p[0], p[1], p[2] - thick], lip = (p, u) => [p[0], p[1], p[2] + u];
            both(low(A), low(C), lip(C, 0.9), lip(A, 0.9), STONE);
          } else if (max(ha, hb) > 0.1) {
            const near = k + 1 < steps.length && (b === open0 || a === open1);  // a wall holds back the bank beside the road
            const D = foot(b, m * (HALF + hb * 2.1)), E = foot(a, m * (HALF + ha * 2.1));
            both(A, C, D, E, GRASS);
            if (near) { const s = b === open0 ? b : a, p = top(s, m * HALF), q = foot(s, m * (HALF + (p[2] - foot(s, m * HALF)[2]) * 2.1)); both(p, q, q, foot(s, m * HALF), STONE, 210); }
          }
        }
        if (bridge) { const A = top(a, -HALF), C = top(b, -HALF), D = top(b, HALF), E = top(a, HALF), low = (p) => [p[0], p[1], p[2] - thick]; both(low(A), low(C), low(D), low(E), DARK, 120); }
      }
      for (const s of [open0, open1]) { const A = top(s, -HALF), C = top(s, HALF), low = (p) => [p[0], p[1], p[2] - thick + 0.05]; both(foot(s, -HALF), foot(s, HALF), low(C), low(A), STONE, 190); }
      for (let t = -HALF + 3; t < HALF; t += 6.6) {  // columns between the two carriageways
        const s = -2.2, w = 0.55, z = top(s, t)[2] - thick, c = [[-w, -w], [w, -w], [w, w], [-w, w]].map(([p, q]) => at(s + p, t + q)), g = W.ground(...at(s, t)) - 0.1;
        for (let i = 0; i < 4; i++) { const p = c[i], q = c[(i + 1) % 4]; both([...p, g], [...q, g], [...q, z], [...p, z], STONE, 215); }
      }
      // Buses are 4.4 m tall. The camera behind them has to duck.
      W.spans.push({ x: o.x, y: o.y, dx: o.dx, dy: o.dy, from: open0, to: open1, half: HALF, under: () => this.high(o.x, o.y) - thick });
    }
    if (B.idx.length) this.solid(B);
  }

  // ---------------------------------------------------------------- lights
  lamps() {
    const { lamps, kinds } = this.data, list = points(lamps), n = list.length, pos = new Float32Array(n * 3), col = new Float32Array(n * 4), each = kinds.flatMap((c, k) => Array(c).fill(k));
    list.forEach(([x, y], i) => { const k = each[i]; pos.set([x - MIDDLE[0], this.high(x, y) + (k === 5 ? 1.2 : 0.25), MIDDLE[1] - y], i * 3); col.set([...LAMPS[k], k === 5 ? 2.4 : k === 1 || k === 3 ? 0.62 : 1], i * 4); });
    this.glow = this.cloud(pos, col, 0.02);
    this.root.add(this.glow);
    // The four lights beside each runway that say if you're too high or too low: white from above, red from below.
    const P = this.papi = { at: [], pos: [], col: null };
    for (const e of this.ends) {
      const s = min(400, e.long * 0.16), left = [-e.dir[1], e.dir[0]];
      for (let k = 0; k < 4; k++) { const o = e.w / 2 + 15 + (3 - k) * 9, x = e.x + e.dir[0] * s + left[0] * o, y = e.y + e.dir[1] * s + left[1] * o, z = this.world.ground(x, y) + 0.8; P.at.push({ e, k, x, y, z }); P.pos.push(x - MIDDLE[0], z, MIDDLE[1] - y); }
    }
    P.mesh = this.cloud(new Float32Array(P.pos), new Float32Array(P.at.length * 4), 0.9);
    P.col = P.mesh.geometry.attributes.lamp;
    this.root.add(P.mesh);
  }

  /** Points of light. least: how much of them shows by day. */
  cloud(pos, col, least) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('lamp', new THREE.BufferAttribute(col, 4));
    const m = new THREE.Points(g, new THREE.ShaderMaterial({
      uniforms: { uNight: U.uNight, uDusk: U.uDusk, uLeast: { value: least }, uTall: { value: 800 } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      vertexShader: `attribute vec4 lamp; uniform float uTall, uNight, uDusk, uLeast; varying vec3 c;
void main() {
	vec4 q = modelViewMatrix * vec4(position, 1.0);
	float far = max(-q.z, 1.0), size = uTall * projectionMatrix[1][1] * 0.5 * lamp.a * (0.55 + far * 0.0009) / far, on = max(max(uNight, uDusk * 0.75), uLeast);
	gl_PointSize = clamp(size, 1.6, 22.0);
	c = lamp.rgb * on * min(1.0, size / 1.6) * exp(-far * 0.00007) * smoothstep(0.3, 2.5, far);
	gl_Position = projectionMatrix * q;
}`,
      fragmentShader: 'varying vec3 c; void main() { float r = max(0.0, 1.0 - length(gl_PointCoord * 2.0 - 1.0)); gl_FragColor = vec4(c * (r * r * 0.9 + smoothstep(0.45, 0.8, r) * 1.5), 1.0); }',
    }));
    m.frustumCulled = false;
    m.renderOrder = 61;
    return m;
  }

  /** How far off the path a plane is that comes in to a runway: degrees above or below three. */
  static slope(e, x, y, z, ground) { const s = min(400, e.long * 0.16), d = hypot(x - e.x - e.dir[0] * s, y - e.y - e.dir[1] * s); return atan2(z - ground, d) * 180 / PI - 3; }

  // ---------------------------------------------------------------- every frame
  update(dt, eye) {
    if (!this.data) return;
    const d = hypot(eye[0] - MIDDLE[0], eye[1] - MIDDLE[1]), away = this.game.pilot?.mine && this.ends.some((e) => !e.runway.home && hypot(eye[0] - e.x, eye[1] - e.y) < REACH);   // or flying near the other airport
    if (d < REACH + 3000 && !this.asked && !this.game.waiting) this.build();
    this.root.visible = this.built && (d < REACH + 2500 || away);
    if (!this.root.visible) return;
    const tall = this.game.engine.renderer.getContext().drawingBufferHeight;
    this.glow.material.uniforms.uTall.value = this.papi.mesh.material.uniforms.uTall.value = tall;
    const { at, col } = this.papi, a = col.array, me = this.game.pilot, own = me?.mine && !me.p.ground && me.end;
    at.forEach(({ e, k, x, y, z }, i) => {
      const dx = eye[0] - x, dy = eye[1] - y, along = -(dx * e.dir[0] + dy * e.dir[1]), aside = abs(dy * e.dir[0] - dx * e.dir[1]), up = atan2(eye[2] - z, hypot(dx, dy)) * 180 / PI, on = e === own || (along > 30 && along < 14000 && aside < along * 0.3 + 60) ? 1 : 0;
      const white = e === own ? me.papi[k] : clamp((up - [2.5, 2.83, 3.17, 3.5][k]) / 0.06 + 0.5, 0, 1);  // seen from behind the plane, they show what its captain sees
      a[i * 4] = on; a[i * 4 + 1] = on * (0.05 + 0.93 * white); a[i * 4 + 2] = on * (0.03 + 0.85 * white); a[i * 4 + 3] = 4.2;
    });
    col.needsUpdate = true;
  }
}
