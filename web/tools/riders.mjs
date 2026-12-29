// Passengers for the MRT: people from the game, caught in one pose and made light enough to fill a train with.
//
//   node tools/riders.mjs
//
// public/a/people/*.glb  ->  public/a/people/Riders.glb. Someone who only sits or waits doesn't need bones or a face that moves.
import { dirname, join } from 'node:path';
import { statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { Matrix4, Quaternion, Vector3 } from 'three';

const PEOPLE = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'a', 'people');
// who, what they're doing, and how many seconds into it
const RIDERS = [
  ['mr_tan', 'sit_idle', 0.4], ['mdm_siti', 'sit_type', 0.7], ['hui_min', 'sit_type', 1.3], ['arjun', 'sit_idle', 1.1], ['prof_ong', 'sit_write', 0.8], ['wei_jie_15', 'sit_type', 0.3], ['nur_aisyah_30', 'sit_idle', 1.7], ['mr_suresh', 'sit_idle', 0.9], ['priya_10', 'sit_idle', 0.6], ['daniel_30', 'sit_type', 1.0],
  ['crowd_haziq', 'phone', 0.6], ['ms_goh', 'phone', 1.2], ['mr_yeo', 'idle', 0.5], ['daniel_42', 'phone', 0.9], ['priya_30', 'listen', 0.7], ['mdm_chua', 'idle', 1.4], ['dr_farid', 'read', 0.8], ['wei_jie_30', 'phone', 1.6], ['nur_aisyah_15', 'idle', 1.0], ['ms_lee', 'read', 1.5],
];
const TRIANGLES = 1900;

await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
MeshoptSimplifier.useExperimentalFeatures = true;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const out = new Document(), buffer = out.createBuffer(), scene = out.createScene(), materials = new Map();

/** Where a joint is at a moment of an animation. */
function sample(sampler, t, turn) {
  const T = sampler.getInput(), V = sampler.getOutput(), n = T.getCount(), a = [], b = [];
  let i = 0;
  while (i + 2 < n && T.getScalar(i + 1) < t) i++;
  V.getElement(i, a); V.getElement(Math.min(i + 1, n - 1), b);
  const t0 = T.getScalar(i), t1 = T.getScalar(Math.min(i + 1, n - 1)), k = t1 > t0 ? Math.min(1, Math.max(0, (t - t0) / (t1 - t0))) : 0;
  return turn ? new Quaternion(...a).normalize().slerp(new Quaternion(...b).normalize(), k) : new Vector3(...a).lerp(new Vector3(...b), k);
}

for (const [n, [who, clip, time]] of RIDERS.entries()) {
  const doc = await io.read(join(PEOPLE, `${who}.glb`)), root = doc.getRoot(), moves = root.listAnimations().find((a) => a.getName() === clip), pose = new Map();
  for (const c of moves.listChannels()) {
    const p = pose.get(c.getTargetNode()) ?? {}, path = c.getTargetPath();
    if (path !== 'weights') p[path] = sample(c.getSampler(), time, path === 'rotation');
    pose.set(c.getTargetNode(), p);
  }
  const world = new Map(), place = (node, up) => {
    const p = pose.get(node) ?? {}, m = new Matrix4().compose(p.translation ?? new Vector3(...node.getTranslation()), p.rotation ?? new Quaternion(...node.getRotation()), p.scale ?? new Vector3(...node.getScale())).premultiply(up);
    world.set(node, m);
    for (const c of node.listChildren()) place(c, m);
  };
  for (const node of root.listScenes()[0].listChildren()) place(node, new Matrix4());
  const mesh = out.createMesh(), pieces = [];
  let all = 0;
  for (const node of root.listNodes()) {
    if (!node.getMesh() || !node.getSkin()) continue;
    const skin = node.getSkin(), joints = skin.listJoints(), back = skin.getInverseBindMatrices(), M = joints.map((j, i) => new Matrix4().multiplyMatrices(world.get(j), new Matrix4().fromArray(back.getElement(i, []))));
    for (const prim of node.getMesh().listPrimitives()) {
      const P = prim.getAttribute('POSITION'), N = prim.getAttribute('NORMAL'), C = prim.getAttribute('COLOR_0'), J = prim.getAttribute('JOINTS_0'), W = prim.getAttribute('WEIGHTS_0'), c = P.getCount(), pos = new Float32Array(c * 3), nrm = new Float32Array(c * 3), col = new Float32Array(c * 4), v = [], j = [], w = [], p = new Vector3(), q = new Vector3();
      for (let i = 0; i < c; i++) {
        J.getElement(i, j); W.getElement(i, w);
        P.getElement(i, v); const a = new Vector3(...v); N.getElement(i, v); const b = new Vector3(...v);
        p.set(0, 0, 0); q.set(0, 0, 0);
        for (let k = 0; k < 4; k++) if (w[k] > 0) { p.addScaledVector(a.clone().applyMatrix4(M[j[k]]), w[k]); q.addScaledVector(b.clone().transformDirection(M[j[k]]), w[k]); }
        p.toArray(pos, i * 3); q.normalize().toArray(nrm, i * 3);
        if (C) { C.getElement(i, v); col.set([v[0], v[1], v[2], v[3] ?? 1], i * 4); } else col.set([1, 1, 1, 1], i * 4);
      }
      const idx = new Uint32Array(prim.getIndices().getArray());
      all += idx.length / 3;
      pieces.push({ pos, nrm, col, idx, name: prim.getMaterial()?.getName() ?? 'LL_Cloth' });
    }
  }
  // something in their hands: a phone, or a book
  const spot = (n) => new Vector3().setFromMatrixPosition(world.get(root.listNodes().find((q) => q.getName() === n))), l = spot('hand_l'), r = spot('hand_r'), head = spot('head'), book = clip === 'read';
  if (book || clip === 'phone' || clip === 'sit_type') {
    const at = clip === 'phone' ? (l.y > r.y ? l : r).clone().add(new Vector3(0, 0.075, 0.02)) : l.clone().add(r).multiplyScalar(0.5).add(new Vector3(0, 0.055, 0.045)), N = head.clone().add(new Vector3(0, 0.08, 0.02)).sub(at).normalize(), X = new Vector3(1, 0, 0).addScaledVector(N, -N.x).normalize(), Y = new Vector3().crossVectors(N, X), [w, h, d] = book ? [0.105, 0.075, 0.009] : [0.037, 0.076, 0.0045];
    const box = (hw, hh, hd, lift, col, name) => {
      const pos = [], nrm = [], idx = [], c = [];
      for (const [A, B, C, a, b, k] of [[X, Y, N, hw, hh, hd], [Y, X, N.clone().negate(), hh, hw, hd], [Y, N, X, hh, hd, hw], [N, Y, X.clone().negate(), hd, hh, hw], [N, X, Y, hd, hw, hh], [X, N, Y.clone().negate(), hw, hd, hh]]) {
        const i = pos.length / 3;
        for (const [p, q] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const v = at.clone().addScaledVector(N, lift).addScaledVector(A, p * a).addScaledVector(B, q * b).addScaledVector(C, k); pos.push(v.x, v.y, v.z); nrm.push(C.x, C.y, C.z); c.push(...col, 1); }
        idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
      }
      pieces.push({ pos: new Float32Array(pos), nrm: new Float32Array(nrm), col: new Float32Array(c), idx: new Uint32Array(idx), name, whole: true });
    };
    if (book) { box(w, h, d, 0, [[0.89, 0.41, 0.29], [0.23, 0.37, 0.66], [0.53, 0.45, 0.75]][n % 3], 'LL_Paint'); box(w * 0.96, h * 0.94, 0.002, d, [0.97, 0.95, 0.89], 'LL_Paint'); } else { box(w, h, d, 0, [0.07, 0.08, 0.09], 'LL_Gloss'); box(w * 0.9, h * 0.93, 0.0006, d, [0.62, 0.80, 0.92], 'LL_Emit'); }
  }
  let kept = 0;
  for (const { pos, nrm, col, idx, name, whole } of pieces) {
    const want = Math.max(12, Math.floor(idx.length * TRIANGLES / all / 3) * 3), A = new Float32Array(pos.length / 3 * 6);
    for (let i = 0; i < pos.length / 3; i++) { A.set(nrm.subarray(i * 3, i * 3 + 3), i * 6); A.set(col.subarray(i * 4, i * 4 + 3), i * 6 + 3); }
    const [to] = whole ? [idx] : MeshoptSimplifier.simplifyWithAttributes(idx, pos, 3, A, 6, [0.3, 0.3, 0.3, 0.8, 0.8, 0.8], null, want, 0.12, ['Prune']);
    if (to.length < 3) continue;
    kept += to.length / 3;
    // only the corners still in use, and one for all that are nearly the same
    const at = new Map(), keys = new Map(), index = new Uint32Array(to.length);
    to.forEach((v, i) => {
      const key = [...pos.subarray(v * 3, v * 3 + 3)].map((x) => Math.round(x * 500)).join() + [...nrm.subarray(v * 3, v * 3 + 3)].map((x) => Math.round(x * 2.4)).join() + [...col.subarray(v * 4, v * 4 + 3)].map((x) => Math.round(x * 14)).join();
      if (!keys.has(key)) { keys.set(key, v); at.set(v, at.size); }
      index[i] = at.get(keys.get(key));
    });
    const few = (a, k) => { const b = new Float32Array(at.size * k); for (const [v, i] of at) b.set(a.subarray(v * k, v * k + k), i * k); return b; };
    if (!materials.has(name)) materials.set(name, out.createMaterial(name));
    const make = (type, array) => out.createAccessor().setType(type).setArray(array).setBuffer(buffer);
    mesh.addPrimitive(out.createPrimitive().setMaterial(materials.get(name)).setIndices(make('SCALAR', index)).setAttribute('POSITION', make('VEC3', few(pos, 3))).setAttribute('NORMAL', make('VEC3', few(nrm, 3))).setAttribute('COLOR_0', make('VEC4', few(col, 4))));
  }
  const name = `${clip.startsWith('sit') ? 'sit' : 'stand'}_${who}`;
  mesh.setName(name);
  scene.addChild(out.createNode(name).addChild(out.createNode(`${name}~`).setMesh(mesh)));
  console.log(name.padEnd(24), clip.padEnd(9), `${all} -> ${kept} triangles`);
}
await out.transform(weld(), dedup(), prune(), meshopt({ encoder: MeshoptEncoder, level: 'high' }));
await io.write(join(PEOPLE, 'Riders.glb'), out);
console.log('Riders.glb', Math.round(statSync(join(PEOPLE, 'Riders.glb')).size / 1024), 'kB');
