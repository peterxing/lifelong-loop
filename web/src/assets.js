// Models, pictures and textures. Every model is coloured by its corners, so a whole room or bus becomes one mesh.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { get } from './world.js';

// What each named material is like: roughness, metal, glow and kind (0 paint, 1 smooth, 2 leaf, 3 glass, 4 soft, 5 light).
const SURFACE = {
  LL_Paint: [0.66, 0, 0, 0], LL_Gloss: [0.20, 0, 0, 1], LL_Metal: [0.34, 0.95, 0, 1], LL_Glass: [0.06, 0, 0, 3], LL_Leaf: [0.72, 0, 0, 2], LL_Emit: [0.6, 0, 1, 5],
  LL_Skin: [0.52, 0, 0, 4], LL_Cloth: [0.86, 0, 0, 0], LL_Hair: [0.46, 0, 0, 4], LL_Eye: [0.06, 0, 0, 1], LL_Water: [0.08, 0, 0, 1],
  LL_LiveryA: [0.20, 0, 0.4, 1], LL_LiveryB: [0.20, 0, 0.7, 1],  // an airline's own colours: planes.js paints over these
};
const PERSON = { ...SURFACE, LL_Cloth: [0.86, 0, 0, 4], LL_Paint: [0.6, 0, 0, 4] };

const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const shelf = new Map();
const V = new THREE.Vector3(), N3 = new THREE.Matrix3();

const open = async (path) => gltf.parseAsync(await get(`${path}.glb`, 'arrayBuffer'), '');
/** Load something once, however often it's asked for. A failed try is forgotten, so the next one starts afresh. */
function once(key, make) {
  if (!shelf.has(key)) shelf.set(key, make().catch((e) => { shelf.delete(key); throw e; }));
  return shelf.get(key);
}

/** Joins meshes into one geometry in the space of `root`. */
function join(list, root, uv = false) {
  let n = 0, m = 0;
  for (const { geometry: g, material } of list) { const twice = material.name === 'LL_Leaf' ? 2 : 1; n += g.attributes.position.count * twice; m += g.index.count * twice; }
  const pos = new Float32Array(n * 3), nrm = new Int8Array(n * 4), col = new Uint8Array(n * 4), surf = new Uint8Array(n * 4), tex = uv ? new Float32Array(n * 2) : null, idx = n < 65536 ? new Uint16Array(m) : new Uint32Array(m), back = new THREE.Matrix4().copy(root.matrixWorld).invert(), M = new THREE.Matrix4();
  let at = 0, k = 0;
  for (const mesh of list) {
    const g = mesh.geometry, p = g.attributes.position, q = g.attributes.normal, c = g.attributes.color, t = g.attributes.uv, s = SURFACE[mesh.material.name] ?? SURFACE.LL_Paint;
    M.multiplyMatrices(back, mesh.matrixWorld);
    N3.getNormalMatrix(M);
    for (const flip of mesh.material.name === 'LL_Leaf' ? [1, -1] : [1]) {
      for (let i = 0; i < p.count; i++) {
        const o = at + i;
        V.fromBufferAttribute(p, i).applyMatrix4(M).toArray(pos, o * 3);
        V.fromBufferAttribute(q, i).applyMatrix3(N3).normalize();
        nrm[o * 4] = V.x * 127 * flip; nrm[o * 4 + 1] = V.y * 127 * flip; nrm[o * 4 + 2] = V.z * 127 * flip;
        if (c) { col[o * 4] = c.getX(i) * 255 + 0.5; col[o * 4 + 1] = c.getY(i) * 255 + 0.5; col[o * 4 + 2] = c.getZ(i) * 255 + 0.5; col[o * 4 + 3] = c.itemSize > 3 ? c.getW(i) * 255 + 0.5 : 255; } else col.fill(255, o * 4, o * 4 + 4);
        surf[o * 4] = s[0] * 255; surf[o * 4 + 1] = s[1] * 255; surf[o * 4 + 2] = s[2] * 255; surf[o * 4 + 3] = Math.round(s[3] / 8 * 255);
        if (tex && t) { tex[o * 2] = t.getX(i); tex[o * 2 + 1] = t.getY(i); }
      }
      const I = g.index;
      for (let i = 0; i < I.count; i += 3) { idx[k++] = at + I.getX(i); idx[k++] = at + I.getX(flip > 0 ? i + 1 : i + 2); idx[k++] = at + I.getX(flip > 0 ? i + 2 : i + 1); }
      at += p.count;
    }
  }
  return geometry({ pos, nrm, col, surf, uv: tex, idx });
}

/** Plain arrays to a geometry. */
export function geometry({ pos, nrm, col, uv, kind, surf, idx, box }) {
  const g = new THREE.BufferGeometry(), set = (name, a, size, norm = false) => a && g.setAttribute(name, new THREE.BufferAttribute(a, size, norm));
  set('position', pos, 3); set('normal', nrm, 4, true); set('color', col, 4, true); set('uv', uv, 2); set('kind', kind, 4, true); set('surf', surf, 4, true);
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  if (box) {
    g.boundingBox = new THREE.Box3(new THREE.Vector3(...box[0]), new THREE.Vector3(...box[1]));
    g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
  } else { g.computeBoundingBox(); g.computeBoundingSphere(); }
  return g;
}

/**
 * A model from the kit: its body, any clear glass, its screens, and the parts that move (doors, wheels, fans, lamps).
 * With whole = true the moving parts are left where they are, as one piece with the body.
 */
export const model = (path, whole = false) => once(path + (whole ? '!' : ''), async () => {
  const { scene } = await open(path);
  scene.updateMatrixWorld(true);
  const out = { body: null, glass: null, screens: [], parts: {} }, groups = new Map();
  for (const top of scene.children) {
    const moving = !whole && !/^S[MK]_/.test(top.name), key = moving ? top.name : '';
    if (!groups.has(key)) groups.set(key, { root: moving ? top : scene, solid: [], clear: [], screen: [] });
    const g = groups.get(key);
    top.traverse((o) => { if (o.isMesh) (o.material.name === 'LL_GlassClear' ? g.clear : o.material.name === 'LL_Screen' ? g.screen : g.solid).push(o); });
  }
  for (const [name, g] of groups) {
    const part = { at: g.root.position.toArray(), body: g.solid.length ? join(g.solid, g.root) : null, glass: g.clear.length ? join(g.clear, g.root) : null, screen: g.screen.length ? join(g.screen, g.root, true) : null };
    if (name) out.parts[name] = part; else Object.assign(out, { body: part.body, glass: part.glass, screen: part.screen });
  }
  return out;
});

/** A tree at one of three levels of detail. `leaf` marks what moves in the wind. */
export const tree = (path) => once(path, async () => {
  const { scene } = await open(path), leaves = [], wood = [];
  scene.updateMatrixWorld(true);
  scene.traverse((o) => { if (o.isMesh) (/Leaf/.test(o.material.name) ? leaves : wood).push(o); });
  const list = [...leaves, ...wood].map((o) => { const m = o.clone(); m.material = { name: 'LL_Paint' }; m.matrixWorld.copy(o.matrixWorld); return m; });
  const g = join(list, scene), leaf = new Float32Array(g.attributes.position.count), n = leaves.reduce((s, o) => s + o.geometry.attributes.position.count, 0);
  leaf.fill(1, 0, n);
  g.setAttribute('leaf', new THREE.BufferAttribute(leaf, 1));
  g.deleteAttribute('surf');
  return g;
});

/** Someone with bones, a face and things to do. Everyone who uses the same id shares the same geometry. */
export const person = (id) => once('people/' + id, async () => {
  const { scene, animations } = await open('people/' + id), skins = [];
  scene.updateMatrixWorld(true);
  scene.traverse((o) => { if (o.isSkinnedMesh) skins.push(o); });
  const first = skins[0], g = new THREE.BufferGeometry(), names = ['position', 'normal', 'color', 'skinIndex', 'skinWeight'];
  const glue = (list) => {
    const a = list[0], size = a.itemSize, out = new a.array.constructor(list.reduce((n, q) => n + q.count, 0) * size);
    let at = 0;
    for (const q of list) {
      if (q.isInterleavedBufferAttribute) { for (let i = 0; i < q.count; i++) for (let k = 0; k < size; k++) out[at++] = q.data.array[i * q.data.stride + q.offset + k]; } else { out.set(q.array.subarray(0, q.count * size), at); at += q.count * size; }
    }
    return new THREE.BufferAttribute(out, size, a.normalized);
  };
  for (const n of names) g.setAttribute(n, glue(skins.map((s) => s.geometry.attributes[n])));
  const surf = new Uint8Array(g.attributes.position.count * 4), index = [];
  let at = 0;
  for (const s of skins) {
    const q = PERSON[s.material.name] ?? PERSON.LL_Paint, n = s.geometry.attributes.position.count, I = s.geometry.index;
    for (let i = 0; i < n; i++) surf.set([q[0] * 255, q[1] * 255, q[2] * 255, Math.round(q[3] / 8 * 255)], (at + i) * 4);
    for (let i = 0; i < I.count; i++) index.push(at + I.getX(i));
    at += n;
  }
  g.setAttribute('surf', new THREE.BufferAttribute(surf, 4, true));
  g.setIndex(index);
  for (const k of Object.keys(first.geometry.morphAttributes)) {
    g.morphAttributes[k] = first.geometry.morphAttributes[k].map((_, i) => glue(skins.map((s) => s.geometry.morphAttributes[k][i])));
  }
  g.morphTargetsRelative = first.geometry.morphTargetsRelative;
  const box = new THREE.Box3().setFromObject(scene);
  return { geometry: g, skin: first, scene, clips: new Map(animations.map((a) => [a.name, a])), morphs: first.morphTargetDictionary, tall: box.max.y - box.min.y };
});

// ------------------------------------------------------------------ pictures
export const picture = (path) => once('tex/' + path, async () => createImageBitmap(await get(path, 'blob'), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }));

/** A texture whose first row is the top of the picture. */
export function texture(image, { repeat = false, sharp = 1, mips = true } = {}) {
  const t = new THREE.Texture(image);
  t.flipY = false;
  t.premultiplyAlpha = false;
  t.colorSpace = THREE.NoColorSpace;
  t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  t.generateMipmaps = mips;
  t.minFilter = mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
  t.anisotropy = sharp;
  t.needsUpdate = true;
  return t;
}

/** Fifteen square pictures from one sheet, four to a row, as the layers of one texture. */
export function layers(sheet, count, sharp) {
  const s = sheet.width / 4, canvas = document.createElement('canvas'), data = new Uint8Array(s * s * 4 * count);
  canvas.width = canvas.height = s;
  const c = canvas.getContext('2d', { willReadFrequently: true });
  for (let k = 0; k < count; k++) {
    c.drawImage(sheet, k % 4 * s, Math.floor(k / 4) * s, s, s, 0, 0, s, s);
    data.set(c.getImageData(0, 0, s, s).data, k * s * s * 4);
  }
  const t = new THREE.DataArrayTexture(data, s, s, count);
  t.format = THREE.RGBAFormat;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = sharp;
  t.needsUpdate = true;
  t.onUpdate = () => { t.image.data = null; t.onUpdate = null; };
  return t;
}
