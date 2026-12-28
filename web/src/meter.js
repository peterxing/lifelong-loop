// A camera that adapts, like an eye: brighter in the shade, dimmer among white walls. A few times a second it copies the
// picture, averages it, and moves a brightness setting that lives in a one-pixel texture. Everything stays on the
// graphics card. Reading even one line of the picture back to the page made the whole game stutter.
import * as THREE from 'three';
import { U } from './shaders.js';

const VERTEX = 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }';
// A number from 0 to 4 in two bytes, so this works on phones that can't draw to finer textures.
const CODE = `
vec4 pack(float v) { v = clamp(v / 4.0, 0.0, 0.9999) * 255.0; return vec4(floor(v) / 255.0, fract(v), 0.0, 1.0); }
float read(sampler2D t) { vec4 c = texelFetch(t, ivec2(0), 0); return (c.r + c.g / 255.0) * 4.0; }
`;

export class Meter {
  constructor(renderer) {
    const dot = () => new THREE.WebGLRenderTarget(1, 1, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false, generateMipmaps: false }), one = new THREE.DataTexture(new Uint8Array([63, 191, 0, 255]), 1, 1);
    one.needsUpdate = true;
    Object.assign(this, { renderer, now: dot(), next: dot(), want: dot(), wait: 0, seen: false, broken: false, scene: new THREE.Scene(), cam: new THREE.Camera() });
    this.look = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false, uniforms: { uPic: { value: null }, uGain: { value: one }, uNight: U.uNight, uBlur: { value: 5 } }, vertexShader: VERTEX,
      fragmentShader: `uniform sampler2D uPic, uGain; uniform float uNight, uBlur; ${CODE}
void main() {
	float sum = 0.0;
	for (int i = 0; i < 8; i++) for (int j = 0; j < 5; j++) sum += dot(textureLod(uPic, vec2((float(i) + 0.5) / 8.0, 0.20 + float(j) * 0.15), uBlur).rgb, vec3(0.2126, 0.7152, 0.0722));
	float seen = max(sum / 40.0, 0.02), room = exp2(0.95 - 0.60 * uNight);
	gl_FragColor = pack(clamp(read(uGain) * pow((0.50 - 0.20 * uNight) / seen, 1.3), pow(room, -0.75), room));
}`,
    });
    this.lean = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false, uniforms: { uGain: { value: one }, uWant: { value: one }, uUp: { value: 1 }, uDown: { value: 1 } }, vertexShader: VERTEX,
      fragmentShader: `uniform sampler2D uGain, uWant; uniform float uUp, uDown; ${CODE}
void main() { float g = read(uGain), w = read(uWant); gl_FragColor = pack(mix(g, w, w > g ? uUp : uDown)); }`,
    });
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.look);
    this.quad.frustumCulled = false;
    this.scene.add(this.quad);
    U.uGain.value = one;
  }

  pass(material, target) {
    const r = this.renderer;
    this.quad.material = material;
    r.setRenderTarget(target);
    r.render(this.scene, this.cam);
    r.setRenderTarget(null);
  }

  /** Before drawing: move a little towards the brightness it wants. hurry: behind the curtain, so there's no need to be gentle. */
  adapt(dt, hurry) {
    if (!this.seen || this.broken) return;
    const u = this.lean.uniforms;
    u.uUp.value = hurry ? 0.7 : 1 - Math.exp(-dt * 2.0);
    u.uDown.value = hurry ? 0.7 : 1 - Math.exp(-dt * 1.5);
    u.uGain.value = U.uGain.value;
    u.uWant.value = this.want.texture;
    this.pass(this.lean, this.next);
    [this.now, this.next] = [this.next, this.now];
    U.uGain.value = this.now.texture;
    this.wait -= hurry ? 1 : dt;
  }

  /** Straight after drawing, while the picture is still there. */
  measure() {
    if (this.wait > 0 || this.broken) return;
    const gl = this.renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    if (this.pic?.image.width !== w || this.pic.image.height !== h) {
      this.pic?.dispose();
      this.pic = new THREE.FramebufferTexture(w, h);
      this.pic.minFilter = THREE.LinearMipmapLinearFilter;
      this.pic.magFilter = THREE.LinearFilter;
      this.pic.generateMipmaps = true;
    }
    const r = this.renderer;
    r.copyFramebufferToTexture(this.pic);
    r.state.bindTexture(gl.TEXTURE_2D, r.properties.get(this.pic).__webglTexture);
    gl.generateMipmap(gl.TEXTURE_2D);
    r.state.unbindTexture();
    const u = this.look.uniforms;
    u.uPic.value = this.pic;
    u.uGain.value = U.uGain.value;
    u.uBlur.value = Math.max(0, Math.log2(h / 12));
    this.pass(this.look, this.want);
    this.seen = true;
    this.wait = 0.16;
  }
}
