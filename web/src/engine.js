// The picture: one renderer, one camera, the sky, the city and its shadows.
import * as THREE from 'three';
import { City } from './city.js';
import { Meter } from './meter.js';
import { forget, make, setFine, U } from './shaders.js';
import { Shadows } from './shadow.js';
import { Sky } from './sky.js';
import { World } from './world.js';

const { min, max } = Math;
// The film look: the brightness the meter chose, colours a touch richer than life, then rolled off gently so white walls don't burn out.
THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment.replace(/vec3 CustomToneMapping\( vec3 color \) \{[^}]*\}/, `
uniform sampler2D uGain;
vec3 CustomToneMapping( vec3 color ) {
	vec4 g = texelFetch( uGain, ivec2( 0 ), 0 );
	return ACESFilmicToneMapping( max( mix( vec3( dot( color, vec3( 0.2126, 0.7152, 0.0722 ) ) ), color, 1.16 ), 0.0 ) * ( g.r + g.g / 255.0 ) * 4.0 );
}`);
/** How much to draw. Phones start at 0, laptops at 1, computers with a real graphics card at 2. */
export const LEVELS = [
  { level: 0, reach: 420, trees: [26, 100, 450], shrubs: 45, sparse: 0.6, posts: 110, sharp: 2, near: [1024, 34], far: [1024, 190], fine: false, ratio: [0.7, 1.25], towers: 1500, horizon: 3500, landmarks: 1500 },
  { level: 1, reach: 800, trees: [58, 220, 900], shrubs: 80, sparse: 0.9, posts: 180, sharp: 4, near: [2048, 44], far: [2048, 280], fine: false, ratio: [0.7, 1.5], towers: 5000, horizon: 6000, landmarks: 3000 },
  { level: 2, reach: 1250, trees: [75, 320, 1300], shrubs: 120, sparse: 1, posts: 240, sharp: 8, near: [2048, 48], far: [2048, 380], fine: true, ratio: [0.8, 2], towers: 12000, horizon: 9000, landmarks: 5000 },
  { level: 3, reach: 2000, trees: [100, 460, 2000], shrubs: 160, sparse: 1, posts: 320, sharp: 16, near: [4096, 60], far: [4096, 600], fine: true, ratio: [1, 2], towers: 22000, horizon: 14000, landmarks: 7000 },
];

/** A guess at what this device can manage, from what the browser will say about it. If it's wrong, adapt() puts it right. */
export function guessLevel(gl) {
  const info = gl.getExtension('WEBGL_debug_renderer_info'), name = String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
  const phone = matchMedia('(pointer: coarse)').matches && min(screen.width, screen.height) < 900;
  if (/SwiftShader|llvmpipe|Basic Render/i.test(name)) return 0;
  if (phone) return /Apple (A1[5-9]|M\d)|Adreno \(TM\) (7[3-9]|8)\d|Immortalis/i.test(name) ? 1 : 0;
  if (/Intel.*(\bU?HD\b|Iris\(R\) (Plus|Pro)|Iris\(TM\))|Mali|Adreno|PowerVR/i.test(name)) return 0;  // older laptops, and tablets
  if (/RTX|GTX 1[06]\d\d|Radeon (RX|Pro)|Arc\(TM\) [AB]\d|Apple M\d/i.test(name)) return 2;
  return 1;
}

export class Engine {
  /** wanted: a level from the settings, or -1 to choose. least: a level that an earlier visit had to come down to. */
  constructor(canvas, wanted = -1, least = 3) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', stencil: false });
    this.auto = wanted < 0;
    this.q = LEVELS[this.auto ? min(guessLevel(this.renderer.getContext()), least) : wanted];
    setFine(this.q.fine);
    const r = this.renderer;
    r.toneMapping = THREE.CustomToneMapping;
    r.info.autoReset = false;
    r.debug.checkShaderErrors = import.meta.env.DEV;  // asking whether each one worked makes the browser stop and wait
    this.meter = new Meter(r);
    this.shift = 0;
    this.scene = new THREE.Scene();
    this.scene.matrixWorldAutoUpdate = true;
    this.camera = new THREE.PerspectiveCamera(60, 1, 0.3, 90000);
    this.world = new World();
    this.sky = new Sky(this.scene);
    this.city = new City(this.scene, this.world, this.q);
    this.shadows = new Shadows(r, this.scene, this.q);
    this.focus = new THREE.Vector3();
    this.ratio = min(devicePixelRatio, this.q.ratio[1]);
    this.slow = 0;
    this.poor = 0;
    this.buried = this.soon = false;
    this.inner = null;
    this.dark = this.wasDark = 0;
    this.times = [];
    this.spent = 0;
    this.resize();
    addEventListener('resize', () => this.resize());
  }

  async load(progress = () => {}) {
    await this.world.load();
    progress(0.35);
    await this.city.load();
    progress(0.8);
    await this.warm();
    progress(1);
  }

  /** Has every material made ready while the loading screen is up, so none of them stops the game later on. */
  async warm() {
    const { mats } = this.city, r = this.renderer, stage = new THREE.Scene(), bytes = (n) => new THREE.BufferAttribute(new Uint8Array(12 * n / 4), n, true), geo = new THREE.BufferGeometry();
    for (const [k, a] of Object.entries({ position: new THREE.BufferAttribute(new Float32Array(9), 3), normal: new THREE.BufferAttribute(new Int8Array(12), 4, true), color: bytes(4), kind: bytes(4), surf: bytes(4), uv: new THREE.BufferAttribute(new Float32Array(6), 2), leaf: new THREE.BufferAttribute(new Float32Array(3), 1), tint: new THREE.InstancedBufferAttribute(new Float32Array(3), 3), skinIndex: new THREE.BufferAttribute(new Uint16Array(12), 4), skinWeight: new THREE.BufferAttribute(new Float32Array(12), 4) })) geo.setAttribute(k, a);
    const one = (m) => stage.add(new THREE.Mesh(geo, m)), many = (m) => stage.add(new THREE.InstancedMesh(geo, m, 1)),     own = [make.model({ both: true }), make.terrain(null, true), make.terrain(null, false), make.water(U.uNoise.value), make.screen(null), make.plane()], fleet = make.plane({ many: true });
        for (const k of ['tintA', 'tintB']) geo.setAttribute(k, new THREE.InstancedBufferAttribute(new Float32Array(3), 3));
    for (const m of [mats.city, mats.road, mats.letters, mats.model, mats.glass, mats.marks, ...own]) one(m);
        for (const m of [mats.tree, mats.model, mats.glass, mats.box, fleet]) many(m);
    for (const f of Object.values(this.city.flocks).flat(2)) if (f && !Object.values(mats).includes(f.mat)) many(f.mat);
    try {
      await r.compileAsync(stage, this.camera, this.scene);
      this.city.clearWay(true);
      await r.compileAsync(stage, this.camera, this.scene);
      this.city.clearWay(false);
      stage.traverse((o) => { if (o.isMesh) o.material = this.shadows.paint; });
      r.setRenderTarget(this.shadows.near.target);
      await r.compileAsync(stage, this.shadows.near.cam);
    } catch (e) { console.warn('warm', e); }
    r.setRenderTarget(null);
    for (const m of [...own, fleet]) forget(m);
  }

  resize() {
    const w = innerWidth, h = innerHeight;
    this.renderer.setPixelRatio(this.ratio);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / max(1, h);
    this.camera.updateProjectionMatrix();
  }

  /** Points the camera. at: map metres and height; look: a direction in map axes; fov: how wide, in degrees across. */
  see(at, look, across, roll = 0) {
    const c = this.camera;
    c.position.set(at[0], at[2], -at[1]);
    c.up.set(0, 1, 0);
    c.lookAt(at[0] + look[0], at[2] + look[2], -at[1] - look[1]);
    if (roll) c.rotateZ(roll);
    const fov = 2 * Math.atan(Math.tan(across * Math.PI / 360) / c.aspect) * 180 / Math.PI;
    if (Math.abs(fov - c.fov) > 0.01) { c.fov = fov; c.updateProjectionMatrix(); }
    // When something covers the left of the picture, its middle moves over by this many pixels.
    if (this.shift > 0.5) c.setViewOffset(innerWidth, innerHeight, -this.shift, 0, innerWidth, innerHeight); else if (c.view?.enabled) c.clearViewOffset();
    c.updateMatrixWorld(true);
    this.look = look;
  }

  /**
   * Keeps the picture smooth: a little less sharp when frames take too long, sharper again when there's time to spare.
   * If the softest picture is still slow, and the level was ours to choose, it draws less of the city instead.
   */
  adapt(ms) {
    const t = this.times;
    if (document.hidden) return;
    t.push(min(ms, 250));
    this.spent += min(ms, 250);
    if (t.length < 45 && (this.spent < 2500 || t.length < 7)) return;
    const mid = t.sort((a, b) => a - b)[t.length >> 1];
    t.length = this.spent = 0;
    const [lo, hi] = this.q.ratio, top = min(devicePixelRatio, hi), low = min(lo, top), was = this.ratio;
    if (mid > 24) {
      this.ratio = max(low, was * (mid > 40 ? 0.8 : 0.9));
      if (was > low || mid < 30) this.poor = 0; else if (++this.poor > 2) this.lower();
    } else if (mid < 17.5 && was < top && ++this.slow > 3) { this.ratio = min(top, was * 1.08); this.slow = 0; }
    if (this.ratio !== was) this.resize();
  }

  /** One level down, there and then. onLower lets the game remember it for next time. */
  lower() {
    this.poor = 0;
    if (!this.auto || !this.q.level) return;
    this.q = this.city.q = LEVELS[this.q.level - 1];
    setFine(this.q.fine);
    this.shadows.size(this.q);
    this.city.stamp++;
    this.onLower?.(this.q.level);
  }

  /** For the MRT. buried: the camera is underground, so the city isn't drawn. dark: how far the light has changed over, 0 to 1. soon: daylight isn't far ahead, so keep the streets coming. */
  below(buried, dark, soon) { Object.assign(this, { buried, dark, soon }); }

  /** Draws one frame. near: the spot the sharp shadows and nearest streets belong to (map metres). */
  frame(dt, near, hurry = false) {
    const { camera: c, world: w, city, sky, renderer: r } = this, p = c.position, g = w.ground(p.x, -p.z);
    U.uEye.value.copy(p);
    c.near = p.y - g > 60 ? 2 : 0.25;
    c.updateProjectionMatrix();
    sky.update(dt, p);
    if (this.dark || this.wasDark) { sky.apply(); if (this.dark) sky.sink(this.dark); this.wasDark = this.dark; }
    city.root.visible = sky.dome.visible = !this.buried;
    if (this.buried) sky.rain.visible = false;
    const l = Math.hypot(this.look[0], this.look[1]) || 1;
    if (!this.buried || this.soon) city.update(dt, { x: p.x, y: -p.z, high: max(0, p.y - g) }, [this.look[0] / l, this.look[1] / l], near, hurry);
    this.focus.set(near.x, near.z ?? w.ground(near.x, near.y) + 1, -near.y);
    r.info.reset();
    if (this.buried) U.uShade.value.set(0, 0); else this.shadows.update(this.focus, p, sky, city.changed);
    city.changed = false;
    r.toneMappingExposure = sky.exposure;
    this.meter.adapt(dt, hurry);
    r.render(this.scene, c);
    if (this.inner) {
      // Inside a plane: drawn over the city, with depths of its own, so a seat an arm's length away is as sharp as the runway.
      const near = c.near;
      c.near = 0.05; c.updateProjectionMatrix();
      r.autoClear = false; r.clearDepth();
      r.render(this.inner, c);
      r.autoClear = true;
      c.near = near; c.updateProjectionMatrix();
    }
    this.meter.measure();
  }
}
