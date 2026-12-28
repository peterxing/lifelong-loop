// Sunlight and shade: one sharp shadow map round whatever matters, and a wide one for the streets beyond, redrawn only when needed.
import * as THREE from 'three';
import { FAR, NEAR } from './city.js';
import { U } from './shaders.js';

const HALF = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);

class Map {
  constructor(size, half, layer) {
    this.size = size; this.half = half;
    const depth = new THREE.DepthTexture(size, size, THREE.UnsignedIntType);
    depth.compareFunction = THREE.LessEqualCompare;
    depth.minFilter = depth.magFilter = THREE.LinearFilter;
    this.target = new THREE.WebGLRenderTarget(size, size, { depthTexture: depth, format: THREE.RedFormat, generateMipmaps: false });
    this.cam = new THREE.OrthographicCamera(-half, half, half, -half, 1, half * 2 + 700);
    this.cam.layers.set(layer);
    this.at = new THREE.Vector3(1e9, 0, 0);
  }

  /** Points the map at a spot, in whole texels, so edges don't crawl as it follows. */
  aim(p, sun) {
    const { cam, half, size } = this, px = half * 2 / size, back = half + 500;
    cam.up.set(0, 1, 0);
    cam.position.copy(sun);
    cam.lookAt(0, 0, 0);
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion), up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion), a = Math.round(p.dot(right) / px) * px, b = Math.round(p.dot(up) / px) * px;
    cam.position.copy(right.multiplyScalar(a)).addScaledVector(up, b).addScaledVector(sun, p.dot(sun) + back);
    cam.updateMatrixWorld(true);
    this.at.copy(p);
  }

  matrix(out, eye) { return out.copy(HALF).multiply(this.cam.projectionMatrix).multiply(this.cam.matrixWorldInverse).multiply(new THREE.Matrix4().makeTranslation(eye)); }
}

export class Shadows {
  constructor(renderer, scene, q) {
    this.renderer = renderer; this.scene = scene;
    this.paint = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, colorWrite: false, polygonOffset: true, polygonOffsetFactor: 1.6, polygonOffsetUnits: 3 });
    this.size(q);
  }

  /** Makes both maps, or makes them again when the picture quality changes. */
  size(q) {
    for (const m of [this.near, this.far]) { m?.target.depthTexture.dispose(); m?.target.dispose(); }
    this.near = q.near ? new Map(q.near[0], q.near[1], NEAR) : null;
    this.far = q.far ? new Map(q.far[0], q.far[1], FAR) : null;
    U.uNearMap.value = this.near?.target.depthTexture ?? null;
    U.uFarMap.value = this.far?.target.depthTexture ?? null;
    this.wait = 0;
    this.stale = true;
  }

  draw(map) {
    const { renderer: r, scene } = this, was = scene.overrideMaterial, target = r.getRenderTarget();
    scene.overrideMaterial = this.paint;
    r.setRenderTarget(map.target);
    r.clear(true, true, false);
    r.render(scene, map.cam);
    r.setRenderTarget(target);
    scene.overrideMaterial = was;
  }

  /** focus: what the sharp map should cover. changed: something in the streets came, went or was redrawn finer. */
  update(focus, eye, sky, changed) {
    const on = sky.sunny > 0.02 && sky.deg > 1.5, sun = U.uSun.value;
    this.stale ||= changed || this.stamp !== sky.stamp;
    this.stamp = sky.stamp;
    U.uShade.value.set(on && this.near ? 1 / this.near.size : 0, on && this.far ? 1 / this.far.size : 0);
    if (!on) return;
    if (this.far) {
      this.wait--;
      if (this.far.at.distanceTo(focus) > this.far.half * 0.12 || (this.stale && this.wait < 0)) {
        this.far.aim(focus, sun);
        this.draw(this.far);
        this.stale = false;
        this.wait = 20;
      }
      this.far.matrix(U.uFarMat.value, eye);
    }
    if (this.near) {
      this.near.aim(focus, sun);
      this.draw(this.near);
      this.near.matrix(U.uNearMat.value, eye);
    }
  }
}
