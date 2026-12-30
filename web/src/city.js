// The city you see: squares of streets, trees, lamps, traffic lights, landmarks and the horizon.
import * as THREE from 'three';
import { unzlibSync } from 'fflate';
import { geometry, layers, model, picture, texture, tree } from './assets.js';
import { U, forget, make } from './shaders.js';
import { get } from './world.js';

const { hypot, floor, min, max, abs, cos, sin, sqrt } = Math;
const TREES = ['RainTree_A', 'RainTree_B', 'RainTree_C', 'Angsana_A', 'Angsana_B', 'YellowFlame_A', 'Tabebuia_A', 'Frangipani_A', 'RoyalPalm_A', 'CoconutPalm_A', 'Forest_A', 'Forest_B', 'Forest_C', 'Mangrove_A', 'Shrub_A', 'Shrub_B', 'Shrub_C', 'Bougainvillea_Planter'];
const SMALL = 14;                    // from here on the kinds are shrubs
export const NEAR = 1, FAR = 2;      // what the two shadow maps draw
// What's drawn when: nearest first, so nothing hidden is ever lit. Rooms, people and buses, then trees, buildings, the
// ground from the top down, and the sky wherever nothing else is. Paving, roads and paint lie on the ground, so they follow it.
export const ORDER = { close: -4, trees: -3, blocks: -2, ground: 10, water: 11, island: 12, sea: 13, paving: 14, road: 15, paint: 16 };
export const facing = (dx, dy) => Math.atan2(dx, -dy);   // models look south; this turns them to look along (dx, dy)

/** Many copies of one thing in a single draw. */
export class Flock {
  constructor(city, geo, mat, { shadow = 0, order = 0 } = {}) {
    Object.assign(this, { city, geo, mat, shadow, order, room: 0, n: 0, mesh: null });
  }

  begin() { this.n = 0; }

  put(x, y, z, turn, size = 1) {
    if (this.n === this.room) this.grow();
    const m = this.mesh.instanceMatrix.array, i = this.n++ * 16, c = cos(turn) * size, s = sin(turn) * size, o = this.city.origin;
    m[i] = c; m[i + 1] = 0; m[i + 2] = -s; m[i + 3] = 0;
    m[i + 4] = 0; m[i + 5] = size; m[i + 6] = 0; m[i + 7] = 0;
    m[i + 8] = s; m[i + 9] = 0; m[i + 10] = c; m[i + 11] = 0;
    m[i + 12] = x - o.x; m[i + 13] = z; m[i + 14] = -y - o.z; m[i + 15] = 1;
  }

  grow() {
    const old = this.mesh;
    this.room = max(32, this.room * 2);
    const m = this.mesh = new THREE.InstancedMesh(this.geo, this.mat, this.room);
    m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    m.frustumCulled = false;
    m.renderOrder = this.order;
    if (this.shadow & NEAR) m.layers.enable(NEAR);
    if (this.shadow & FAR) m.layers.enable(FAR);
    if (old) { m.instanceMatrix.array.set(old.instanceMatrix.array); this.city.root.remove(old); old.dispose(); }
    this.city.root.add(m);
  }

  end() {
    const m = this.mesh;
    if (!m) return;
    m.visible = this.n > 0;
    m.count = this.n;
    m.position.copy(this.city.origin);
    m.instanceMatrix.clearUpdateRanges();
    m.instanceMatrix.addUpdateRange(0, this.n * 16);
    m.instanceMatrix.needsUpdate = true;
  }
}

export class City {
  constructor(scene, world, quality) {
    Object.assign(this, { scene, world, q: quality, shown: new Map(), jobs: [], landmarks: [], flocks: null });
    this.root = new THREE.Group();
    this.origin = new THREE.Vector3();
    this.last = { x: 1e9, y: 1e9, dx: 1, dy: 0, stamp: -1 };
    this.stamp = 0;
    this.clock = 0;
    this.skyAt = { x: 1e9, y: 1e9, stamp: -1 };
    scene.add(this.root);
    world.onCell = (c) => this.arrive(c);
    world.offCell = (c) => this.leave(c);
  }

  async load() {
    const { q } = this, big = q.level >= 2;
    const [walls, masks, noise, detail, waves, clouds, letters, far] = await Promise.all([`tex/walls${big ? '-big' : ''}.webp`, `tex/walls${big ? '-big' : ''}-m.webp`, 'tex/noise.webp', 'tex/grounddetail.webp', 'tex/waves_n.webp', 'tex/clouds.webp', 'tex/letters.webp', `map/far${q.level ? '' : '-small'}.webp`].map(picture));
    U.uNoise.value = texture(noise, { repeat: true });
    U.uDetail.value = texture(detail, { repeat: true, sharp: q.sharp });
    U.uWaves.value = texture(waves, { repeat: true, sharp: 2 });
    U.uClouds.value = texture(clouds, { repeat: true });
    // The wall colours are kept as light, so small and far copies of them mix properly.
    const w = layers(walls, 15, q.sharp);
    w.colorSpace = THREE.SRGBColorSpace;
    this.mats = { city: make.city(w, layers(masks, 15, q.sharp)), road: make.road(), letters: make.letters(texture(letters)), tree: make.tree(), model: make.model(), glass: make.glass(), marks: make.model({ rooms: true }), box: make.box() };
    this.island(texture(far, { sharp: 4 }));
    await this.kit();
    this.horizon().catch((e) => console.warn('horizon', e));
  }

  // ---------------------------------------------------------------- far away
  island(pic) {
    const { land } = this.world, step = 4, nx = floor((land.nx - 1) / step) + 1, ny = floor((land.ny - 1) / step) + 1, pos = new Float32Array(nx * ny * 3), nrm = new Int8Array(nx * ny * 4), uv = new Float32Array(nx * ny * 2), idx = new Uint32Array((nx - 1) * (ny - 1) * 6);
    const H = (i, j) => land.h[min(land.ny - 1, max(0, j)) * land.nx + min(land.nx - 1, max(0, i))] * 0.05;
    let k = 0;
    for (let j = 0; j < ny; j++) {
      for (let i = 0; i < nx; i++) {
        const v = j * nx + i, gi = i * step, gj = j * step, dx = (H(gi - 2, gj) - H(gi + 2, gj)) / 200, dy = (H(gi, gj - 2) - H(gi, gj + 2)) / 200, l = hypot(dx, dy, 1);
        pos.set([land.x0 + gi * 50, H(gi, gj) - 0.3, -(land.y0 + gj * 50)], v * 3);
        nrm.set([dx / l * 127, 127 / l, -dy / l * 127], v * 4);
        uv.set([gi * 50 / 56000, 1 - gj * 50 / 34000], v * 2);
        if (i + 1 < nx && j + 1 < ny) { idx.set([v, v + 1, v + nx + 1, v, v + nx + 1, v + nx], k); k += 6; }
      }
    }
    this.here = new THREE.DataTexture(new Uint8Array(56 * 34), 56, 34, THREE.RedFormat);
    this.here.magFilter = this.here.minFilter = THREE.NearestFilter;
    this.here.needsUpdate = true;
    const m = new THREE.Mesh(geometry({ pos, nrm, uv, idx }), make.island(pic, this.here));
    m.renderOrder = ORDER.island;
    m.frustumCulled = false;
    this.root.add(m);
    // open sea all round it
    const x0 = land.x0, x1 = x0 + 56000, y0 = land.y0, y1 = y0 + 34000, R = 90000, P = [], I = [];
    for (const [a, b, c, d] of [[x0 - R, y0 - R, x1 + R, y0], [x0 - R, y1, x1 + R, y1 + R], [x0 - R, y0, x0, y1], [x1, y0, x1 + R, y1]]) {
      const v = P.length / 3;
      P.push(a, 1.9, -b, c, 1.9, -b, c, 1.9, -d, a, 1.9, -d);
      I.push(v, v + 1, v + 2, v, v + 2, v + 3);
    }
    const sea = new THREE.Mesh(geometry({ pos: new Float32Array(P), nrm: new Int8Array(P.length / 3 * 4).map((_, i) => (i % 4 === 1 ? 127 : 0)), idx: new Uint16Array(I) }), make.water());
    sea.renderOrder = ORDER.sea;
    sea.frustumCulled = false;
    this.root.add(sea);
  }

  async horizon() {
    const b = unzlibSync(new Uint8Array(await get('map/skyline.z', 'arrayBuffer'))), v = new DataView(b.buffer, b.byteOffset), n = b.length / 13;
    this.towers = Array.from({ length: n }, (_, i) => { const o = i * 13, x = v.getInt16(o, true) + 2000, y = v.getInt16(o + 2, true) - 1000; return { x, y, key: this.world.key(x, y), g: v.getInt16(o + 4, true) / 10, l: b[o + 6], w: b[o + 7], h: b[o + 8] / 0.85, a: v.getInt8(o + 9) / 127 * Math.PI, c: [b[o + 10] / 255, b[o + 11] / 255, b[o + 12] / 255] }; });
    const g = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), most = this.q.towers;
    this.tint = new THREE.InstancedBufferAttribute(new Float32Array(most * 3), 3);
    g.setAttribute('tint', this.tint);
    this.boxes = new THREE.InstancedMesh(g, this.mats.box, most);
    this.boxes.frustumCulled = false;
    this.boxes.count = 0;
    this.root.add(this.boxes);
    this.skyAt.stamp = -1;
  }

  /** Stand-ins for the towers beyond the streets that are loaded. At most twice a second: there are thousands of them. */
  skyline(x, y) {
    const s = this.skyAt;
    if (!this.towers || (s.stamp === this.stamp && hypot(x - s.x, y - s.y) < 600) || this.clock - (s.time ?? -9) < 0.5) return;
    Object.assign(s, { x, y, stamp: this.stamp, time: this.clock });
    const m = this.boxes.instanceMatrix.array, o = this.origin, far = this.q.horizon, room = this.tint.count, near = [];
    for (const t of this.towers) { const dx = t.x - x, dy = t.y - y, d = dx * dx + dy * dy; if (d < far * far && !this.shown.has(t.key)) near.push([d, t]); }
    if (near.length > room) near.sort((a, b) => a[0] - b[0]).length = room;
    near.forEach(([, t], n) => {
      const c = cos(t.a), q = sin(t.a), i = n * 16;
      m[i] = c * t.l; m[i + 1] = 0; m[i + 2] = -q * t.l; m[i + 3] = 0; m[i + 4] = 0; m[i + 5] = t.h + 2; m[i + 6] = 0; m[i + 7] = 0;
      m[i + 8] = q * t.w; m[i + 9] = 0; m[i + 10] = c * t.w; m[i + 11] = 0; m[i + 12] = t.x - o.x; m[i + 13] = t.g - 2; m[i + 14] = -t.y - o.z; m[i + 15] = 1;
      this.tint.array.set(t.c, n * 3);
    });
    this.boxes.count = near.length;
    this.boxes.position.copy(o);
    this.boxes.instanceMatrix.needsUpdate = this.tint.needsUpdate = true;
  }

  // ---------------------------------------------------------------- a square arrives
  async arrive(c) {
    let pic;
    try { pic = await createImageBitmap(await get(`map/g/${c.key}.webp`, 'blob'), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); } catch (e) { console.warn('picture', c.key, e); }
    if (c.gone) return;
    const g = c.group = new THREE.Group(), add = (geo, mat, order = 0, shadow = 0) => {
      const m = new THREE.Mesh(geo, mat);
      m.renderOrder = order;
      if (shadow & 1) m.layers.enable(NEAR);
      if (shadow & 2) m.layers.enable(FAR);
      // Drawn once wherever it is, so it goes to the graphics card now and not all at once when the camera turns round.
      m.frustumCulled = false;
      m.onAfterRender = () => { m.frustumCulled = true; m.onAfterRender = () => {}; };
      g.add(m);
      return m;
    };
    g.position.set(c.x, 0, -c.y);
    this.root.add(g);
    const jobs = [], weigh = (p) => Object.values(p).reduce((s, a) => s + (a?.byteLength ?? 0), 0), later = (bytes, run) => jobs.push({ c, bytes, run });
    for (const p of c.parts) if (p) later(weigh(p), () => add(geometry(p), this.mats.city, ORDER.blocks, 3));
    if (c.letters) later(weigh(c.letters), () => add(geometry(c.letters), this.mats.letters));
    if (c.floor) {
      later(weigh(c.floor), () => {
        const all = geometry(c.floor), [a, b, d] = c.floor.counts, I = c.floor.idx;
        let from = 0;
        for (const [n, order] of [[a, ORDER.paving], [b, ORDER.road], [d, ORDER.paint]]) {
          if (n) {
            const q = new THREE.BufferGeometry();
            for (const k of ['position', 'normal', 'color']) q.setAttribute(k, all.attributes[k]);
            q.setIndex(new THREE.BufferAttribute(I.slice(from, from + n), 1));
            q.boundingBox = all.boundingBox; q.boundingSphere = all.boundingSphere;
            add(q, this.mats.road, order);
          }
          from += n;
        }
      });
    }
    later(1.4e6, () => {
      const wet = this.world.wet.has(c.key), t = pic && texture(pic, { sharp: this.q.sharp }), geo = geometry(this.tile(c));
      if (t) {
        c.own = [add(geo, make.terrain(t, wet), ORDER.ground).material];
        if (wet) { const w = add(geo, make.water(t), ORDER.water); w.position.y = -1.1; c.own.push(w.material); }
        c.pic = t;
      }
      c.parts = c.letters = c.floor = null;
      this.shown.set(c.key, c);
      this.mask(c, 255);
      this.stamp++;
    });
    this.jobs.push(...jobs);
  }

  mask(c, v) {
    const [i, j] = c.key.split('_').map(Number);
    this.here.image.data[(33 - j) * 56 + i] = v;
    this.here.needsUpdate = true;
  }

  /** The ground of one square, with a skirt round it to hide the seam where the far ground takes over. */
  tile(c) {
    const n = 21, pos = [], nrm = [], uv = [], idx = [], H = (x, y) => this.world.ground(c.x + x, c.y + y);
    const dot = (x, y, drop) => {
      const dx = (H(x - 12, y) - H(x + 12, y)) / 24, dy = (H(x, y - 12) - H(x, y + 12)) / 24, l = hypot(dx, dy, 1);
      pos.push(x, H(x, y) - drop, -y); nrm.push(dx / l * 127, 127 / l, -dy / l * 127, 0); uv.push(x / 1000, 1 - y / 1000);
      return pos.length / 3 - 1;
    };
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) dot(i * 50, j * 50, 0);
    for (let j = 0; j + 1 < n; j++) for (let i = 0; i + 1 < n; i++) { const v = j * n + i; idx.push(v, v + 1, v + n + 1, v, v + n + 1, v + n); }
    for (const at of [(k) => k, (k) => k * n + n - 1, (k) => n * n - 1 - k, (k) => (n - 1 - k) * n]) {
      for (let k = 0; k + 1 < n; k++) {
        const a = at(k), b = at(k + 1), p = dot(a % n * 50, floor(a / n) * 50, 14), q = dot(b % n * 50, floor(b / n) * 50, 14);
        idx.push(a, p, q, a, q, b);
      }
    }
    return { pos: new Float32Array(pos), nrm: new Int8Array(nrm), uv: new Float32Array(uv), idx: new Uint16Array(idx) };
  }

  leave(c) {
    this.jobs = this.jobs.filter((j) => j.c !== c);
    if (c.group) {
      this.root.remove(c.group);
      c.group.traverse((o) => o.geometry?.dispose());
      for (const m of c.own || []) forget(m);
      c.pic?.dispose();
      c.pic?.image.close?.();
    }
    if (this.shown.delete(c.key)) { this.mask(c, 0); this.stamp++; }
  }

  /** The share of the squares within reach that can be seen already. */
  ready(x, y, reach) {
    const w = this.world, { x0, y0 } = w.island;
    let all = 0, here = 0;
    for (let i = floor((x - reach - x0) / 1000); i <= floor((x + reach - x0) / 1000); i++) for (let j = floor((y - reach - y0) / 1000); j <= floor((y + reach - y0) / 1000); j++) {
      if (!w.have.has(`${i}_${j}`) || hypot(max(0, abs(x - x0 - i * 1000 - 500) - 500), max(0, abs(y - y0 - j * 1000 - 500) - 500)) > reach) continue;
      all++;
      here += this.shown.has(`${i}_${j}`);
    }
    return all ? here / all : 1;
  }

  /** Is this spot open water? The picture of the ground is clear there. */
  water(x, y) {
    const c = this.shown.get(this.world.key(x, y)), n = 500;
    if (!c?.pic || !this.world.wet.has(c.key)) return false;
    if (!c.clear) {
      const k = document.createElement('canvas'), g = k.getContext('2d', { willReadFrequently: true });
      k.width = k.height = n;
      g.drawImage(c.pic.image, 0, 0, n, n);
      const d = g.getImageData(0, 0, n, n).data;
      c.clear = new Uint8Array(n * n).map((_, i) => d[i * 4 + 3]);
    }
    return c.clear[min(n - 1, floor((1000 - (y - c.y)) / 2)) * n + min(n - 1, floor((x - c.x) / 2))] < 128;
  }

  // ---------------------------------------------------------------- trees, lamps, shelters, traffic lights
  async kit() {
    const { mats } = this, kit = {}, load = async (name, whole) => { kit[name] = await model('street/' + name, whole); };
    await Promise.all([load('LampPost', true), load('BusShelter', true), load('BusStopPole', true), load('TrafficLight', false), ...TREES.map(async (n, k) => { kit[n] = await Promise.all((k < SMALL ? [0, 1, 2] : [0, 1, 2]).map((l) => tree(`nature/${n}_${l}`))); })]);
    const flock = (geo, mat, how) => new Flock(this, geo, mat, how), T = kit.TrafficLight;
    this.flocks = {
      trees: TREES.map((n, k) => kit[n].map((g, l) => flock(g, mats.tree, { order: ORDER.trees, shadow: k < SMALL ? (l < 2 ? 3 : 2) : l < 1 ? 1 : 0 }))),
      lamp: flock(kit.LampPost.body, mats.model, { shadow: 1 }),
      shelter: flock(kit.BusShelter.body, mats.model, { shadow: 1 }),
      shelterGlass: kit.BusShelter.glass && flock(kit.BusShelter.glass, mats.glass),
      pole: flock(kit.BusStopPole.body, mats.model, { shadow: 1 }),
      light: flock(T.body, mats.model, { shadow: 1 }),
      signal: ['lamp_red', 'lamp_amber', 'lamp_green'].map((n) => { const m = make.model(); m.uniforms.uLit.value = 7; const g = T.parts[n].body.clone(); g.translate(...T.parts[n].at); return flock(g, m); }),
      pool: flock(new THREE.PlaneGeometry(26, 26).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
        uniforms: { uNight: U.uNight, uGlow: U.uGlow }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -90,
        vertexShader: 'varying vec2 p; varying float far; void main() { p = uv * 2.0 - 1.0; vec4 q = modelViewMatrix * instanceMatrix * vec4(position, 1.0); far = -q.z; gl_Position = projectionMatrix * q; }',
        fragmentShader: 'uniform float uNight, uGlow; varying vec2 p; varying float far; void main() { float r = max(0.0, 1.0 - dot(p, p)); gl_FragColor = vec4(vec3(1.0, 0.70, 0.40) * r * r * 0.20 * uNight * uGlow * exp(-far * 0.0022), 1.0); }',
      }), { order: -5 }),
      bulb: flock(new THREE.PlaneGeometry(1.5, 1.5), new THREE.ShaderMaterial({
        uniforms: { uNight: U.uNight }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
        vertexShader: 'varying vec2 p; varying float far; void main() { p = uv * 2.0 - 1.0; vec4 q = modelViewMatrix * vec4(instanceMatrix[3].xyz, 1.0); far = -q.z; q.xy += position.xy * (1.0 + far * 0.006); gl_Position = projectionMatrix * q; }',
        fragmentShader: 'uniform float uNight; varying vec2 p; varying float far; void main() { float r = max(0.0, 1.0 - length(p)); gl_FragColor = vec4(vec3(1.0, 0.76, 0.48) * (r * r * r * 1.6 + smoothstep(0.80, 0.95, r) * 2.0) * uNight * exp(-far * 0.0016), 1.0); }',
      }), { order: 60 }),
    };
    this.stamp++;
  }

  /** Trees between the camera and the bus fade out while it's being driven. */
  clearWay(on) {
    const m = this.mats?.tree;
    if (!m || on === ('WAY' in m.defines)) return;
    if (on) m.defines.WAY = 1; else delete m.defines.WAY;
    m.needsUpdate = true;
  }

  /** Chooses which trees and posts to draw, and how finely, for where the camera is. */
  scatter(x, y, dx, dy, high) {
    const { flocks: F, q } = this, night = U.uNight.value > 0.02, all = [...F.trees.flat(), F.lamp, F.shelter, F.shelterGlass, F.pole, F.light, F.pool, F.bulb].filter(Boolean);
    for (const f of all) f.begin();
    const near = q.trees[0], mid = q.trees[1], far = q.trees[2] + high * 2, sparse = q.sparse;
    this.signals = [];
    for (const c of this.shown.values()) {
      const cx = x - c.x, cy = y - c.y, { trees, kinds } = c;
      if (hypot(max(0, abs(cx - 500) - 500), max(0, abs(cy - 500) - 500)) > far) continue;
      for (let k = 0; k < 18; k++) {
        const small = k >= SMALL, reach = small ? min(far, q.shrubs) : far, level = F.trees[k];
        for (let i = kinds[k]; i < kinds[k + 1]; i++) {
          const p = i * 5, tx = trees[p] - cx, ty = trees[p + 1] - cy, d2 = tx * tx + ty * ty;
          if (d2 > reach * reach || (sparse < 1 && i * 0.6180339 % 1 > sparse && d2 > 2500)) continue;
          if (d2 > 6400 && tx * dx + ty * dy < sqrt(d2) * 0.05) continue;  // behind us
          const d = sqrt(d2 + high * high * 0.6);
          level[small ? (d < near * 0.6 ? 0 : d < near * 2 ? 1 : 2) : d < near ? 0 : d < mid ? 1 : 2].put(c.x + trees[p], c.y + trees[p + 1], trees[p + 2], trees[p + 3], trees[p + 4]);
        }
      }
      const each = (list, size, range, fn) => { for (let i = 0; i < list.length; i += size) { const ax = list[i] - cx, ay = list[i + 1] - cy; if (ax * ax + ay * ay < range * range) fn(i); } };
      each(c.lamps, 4, night ? 900 : q.posts, (i) => {
        const [lx, ly, z, a] = c.lamps.subarray(i, i + 4), X = c.x + lx, Y = c.y + ly, ax = cos(a), ay = sin(a);
        if (hypot(lx - cx, ly - cy) < q.posts) F.lamp.put(X, Y, z, facing(ax, ay));
        if (night) { F.pool.put(X + ax * 2.4, Y + ay * 2.4, z + 0.04, 0); F.bulb.put(X + ax * 2.2, Y + ay * 2.2, z + 8.5, 0); }
      });
      each(c.shelters, 4, q.posts * 1.6, (i) => { const [sx, sy, z, a] = c.shelters.subarray(i, i + 4); F.shelter.put(c.x + sx, c.y + sy, z, facing(cos(a), sin(a))); F.shelterGlass?.put(c.x + sx, c.y + sy, z, facing(cos(a), sin(a))); });
      each(c.poles, 4, q.posts, (i) => { const [sx, sy, z, a] = c.poles.subarray(i, i + 4); F.pole.put(c.x + sx, c.y + sy, z, facing(cos(a), sin(a))); });
      each(c.lights, 7, q.posts * 1.6, (i) => {
        const [, , a, , px, py, z] = c.lights.subarray(i, i + 7), turn = facing(-cos(a), -sin(a));
        F.light.put(c.x + px, c.y + py, z, turn);
        this.signals.push({ c, i, x: c.x + px, y: c.y + py, z, turn });
      });
    }
    for (const f of all) f.end();
    this.showing = '';
  }

  // Lights at one junction share a clock: 12 s green, 3 s amber, then red while the other road goes.
  stateOf(c, i, time) {
    const x = c.x + c.lights[i], y = c.y + c.lights[i + 1], a = c.lights[i + 2];
    const s = sin(floor(x / 90) * 12.99 + floor(y / 90) * 78.2) * 437.5, phase = (s - floor(s)) * 26, t = (time + phase + (abs(cos(a)) > abs(sin(a)) ? 15 : 0)) % 30;
    return t < 12 ? 2 : t < 15 ? 1 : 0;
  }

  /** Moves the clock on until the next light ahead has just turned green, so a drive doesn't begin with a wait. */
  greenAhead(x, y, dx, dy) {
    for (let k = 0, was = 2; k < 61; k++, this.clock += 0.5) { const [s] = this.signalAhead(x, y, dx, dy, 90); if (s < 0 || (s === 2 && was !== 2)) return; was = s; }
  }

  /** The next traffic light someone heading this way must obey: 0 red, 1 amber, 2 green. */
  signalAhead(x, y, dx, dy, range) {
    let state = -1, far = range;
    for (const c of this.world.around(x, y)) {
      const L = c.lights;
      for (let i = 0; i < L.length; i += 7) {
        const ox = c.x + L[i] - x, oy = c.y + L[i + 1] - y;
        if (abs(ox) > range || abs(oy) > range) continue;
        const ahead = ox * dx + oy * dy;
        if (cos(L[i + 2]) * dx + sin(L[i + 2]) * dy > 0.75 && ahead > 0.5 && ahead < far && abs(oy * dx - ox * dy) < L[i + 3] + 2.5) { far = ahead; state = this.stateOf(c, i, this.clock); }
      }
    }
    return [state, far];
  }

  blink() {
    if (!this.signals) return;
    const now = this.signals.map((s) => this.stateOf(s.c, s.i, this.clock)).join('');
    if (now === this.showing) return;
    this.showing = now;
    for (const f of this.flocks.signal) f.begin();
    this.signals.forEach((s, k) => this.flocks.signal[+now[k]].put(s.x, s.y, s.z, s.turn));
    for (const f of this.flocks.signal) f.end();
  }

  /** The street lamps that light up whoever is passing. */
  lampsNear(x, y, n) {
    const out = [];
    for (const c of this.world.around(x, y)) for (let i = 0; i < c.lamps.length; i += 4) {
      const lx = c.x + c.lamps[i] + cos(c.lamps[i + 3]) * 2.2, ly = c.y + c.lamps[i + 1] + sin(c.lamps[i + 3]) * 2.2, d = hypot(lx - x, ly - y);
      if (d < 60) out.push([d, lx, ly, c.lamps[i + 2] + 8.3]);
    }
    return out.sort((a, b) => a[0] - b[0]).slice(0, n);
  }

  // ---------------------------------------------------------------- landmarks
  async marks(x, y) {
    if (this.fetching) return;
    const reach = this.q.landmarks, next = this.world.island.landmarks.filter((m) => !m.made && hypot(m.x - x, m.y - y) < reach).sort((a, b) => hypot(a.x - x, a.y - y) - hypot(b.x - x, b.y - y))[0];
    for (const m of this.world.island.landmarks) if (m.group) m.group.visible = hypot(m.x - x, m.y - y) < reach * 1.5;
    if (!next) return;
    this.fetching = true;
    try {
      const M = await model('landmarks/' + next.file), g = next.group = new THREE.Group(), z = this.world.ground(next.x, next.y);
      const add = (p, at = [0, 0, 0]) => {
        const h = new THREE.Group();
        h.position.set(...at);
        if (p.body) { const m = new THREE.Mesh(p.body, this.mats.marks); m.layers.enable(NEAR); m.layers.enable(FAR); h.add(m); }
        if (p.glass) h.add(new THREE.Mesh(p.glass, this.mats.glass));
        g.add(h);
        return h;
      };
      add(M);
      for (const [name, p] of Object.entries(M.parts)) { const h = add(p, p.at); if (name === 'wheel' && next.axis) this.wheel = { h, axis: new THREE.Vector3(next.axis[0], next.axis[2], -next.axis[1]).normalize() }; }
      g.position.set(next.x, z, -next.y);
      this.root.add(g);
      this.stamp++;
      next.made = true;
    } catch (e) {
      console.warn('landmark', next.file, e);
      next.tries = (next.tries || 0) + 1;
      if (next.tries > 2) next.made = true;
    }
    this.fetching = false;
  }

  /** Are the landmarks that belong in this view here yet? */
  marksReady(x, y, reach) { return this.world.island.landmarks.every((m) => m.made || hypot(m.x - x, m.y - y) > min(reach, this.q.landmarks)); }

  // ---------------------------------------------------------------- every frame
  /** eye: where the camera is (map metres and height above the ground); dir: which way it looks; focus: the middle of what matters. */
  update(dt, eye, dir, focus, hurry) {
    this.clock += dt;
    const reach = this.q.reach + min(this.q.reach * 0.8, eye.high * 2);
    this.world.want(focus.x, focus.y, reach);
    // A little at a time, so new streets arrive without a stutter. Behind the curtain there's no need to be careful.
    const stop = performance.now() + (hurry ? 40 : 4);
    for (let room = hurry ? 3e7 : 1.6e6; this.jobs.length && room > 0 && performance.now() < stop;) { const j = this.jobs.shift(); room -= j.bytes; j.run(); }
    this.marks(focus.x, focus.y);
    if (!this.flocks) return;
    const L = this.last, moved = hypot(eye.x - L.x, eye.y - L.y), step = max(9, eye.high * 0.12);
    if (moved > step || this.stamp !== L.stamp || dir[0] * L.dx + dir[1] * L.dy < 0.97 || abs(eye.high - L.high) > max(6, L.high * 0.15) || L.night !== U.uNight.value > 0.02) {
      const ox = Math.round(eye.x / 500) * 500, oz = -Math.round(eye.y / 500) * 500;
      if (this.origin.x !== ox || this.origin.z !== oz) { this.origin.set(ox, 0, oz); this.skyAt.stamp = -1; }
      Object.assign(L, { x: eye.x, y: eye.y, dx: dir[0], dy: dir[1], high: eye.high, stamp: this.stamp, night: U.uNight.value > 0.02 });
      this.scatter(eye.x, eye.y, dir[0], dir[1], max(0, eye.high - 12));
      this.changed = true;
    }
    this.skyline(eye.x, eye.y);
    this.blink();
    if (this.wheel) this.wheel.h.quaternion.setFromAxisAngle(this.wheel.axis, this.clock * Math.PI * 2 / 240);
  }
}
