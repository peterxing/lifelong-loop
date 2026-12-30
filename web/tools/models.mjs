// Shrinks the game's Blender models for the web.
//
//   node tools/models.mjs [name ...]
//
// Art/**/*.glb  ->  public/a/<category>/<Name>.glb, about a tenth of the size (meshopt compression).
// Trees and shrubs come out three times, as <Name>_0.glb (close by) to <Name>_2.glb (far away).
import { mkdirSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, resample, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';

const WEB = join(dirname(fileURLToPath(import.meta.url)), '..');
const ART = join(WEB, '..', 'Art'), OUT = join(WEB, 'public', 'a');
const TREES = ['RainTree_A', 'RainTree_B', 'RainTree_C', 'Angsana_A', 'Angsana_B', 'YellowFlame_A', 'Tabebuia_A', 'Frangipani_A', 'RoyalPalm_A', 'CoconutPalm_A', 'Forest_A', 'Forest_B', 'Forest_C', 'Mangrove_A', 'Shrub_A', 'Shrub_B', 'Shrub_C', 'Bougainvillea_Planter'];
const only = process.argv.slice(2);

await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
MeshoptSimplifier.useExperimentalFeatures = true;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });

const triangles = (doc) => doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives()).reduce((n, p) => n + (p.getIndices()?.getCount() ?? 0) / 3, 0);

/** Compression moves a mesh's own transform. Give each mesh a node of its own, so doors and wheels keep their hinges. */
function hinge(doc) {
  for (const node of doc.getRoot().listNodes()) {
    if (node.getMesh() && !node.getSkin()) {
      node.addChild(doc.createNode(node.getName() + '~').setMesh(node.getMesh()));
      node.setMesh(null);
    }
  }
}

/** Fewer triangles, keeping the outline, the shading and the colours. */
function simplify(doc, share, error) {
  for (const prim of doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives())) {
    const pos = prim.getAttribute('POSITION'), index = prim.getIndices();
    if (!pos || !index) continue;
    const n = pos.getCount(), P = new Float32Array(n * 3), A = new Float32Array(n * 6), v = [];
    const nrm = prim.getAttribute('NORMAL'), col = prim.getAttribute('COLOR_0');
    for (let i = 0; i < n; i++) {
      pos.getElement(i, v); P.set(v.slice(0, 3), i * 3);
      if (nrm) { nrm.getElement(i, v); A.set(v.slice(0, 3), i * 6); }
      if (col) { col.getElement(i, v); A.set(v.slice(0, 3), i * 6 + 3); }
    }
    const from = new Uint32Array(index.getArray()), want = Math.max(12, Math.floor(from.length * share / 3) * 3);
    let [to] = MeshoptSimplifier.simplifyWithAttributes(from, P, 3, A, 6, [0.35, 0.35, 0.35, 0.6, 0.6, 0.6], null, want, error, share < 0.2 ? ['Prune'] : []);
    if (share < 0.2 && to.length > want * 1.8) [to] = MeshoptSimplifier.simplifySloppy(from, P, 3, null, want, 1);
    if (to.length < 3) continue;
    prim.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(to)).setBuffer(doc.getRoot().listBuffers()[0]));
  }
}

/** The main shapes of a tree, without the hundreds of loose leaves and twigs that only show close by. */
function core(doc, leaves, wood) {
  for (const prim of doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives())) {
    const pos = prim.getAttribute('POSITION'), from = prim.getIndices().getArray(), id = new Map(), at = [], v = [], leaf = /Leaf/.test(prim.getMaterial()?.getName() ?? '');
    for (let i = 0; i < pos.getCount(); i++) { pos.getElement(i, v); const k = v.map((x) => Math.round(x * 2000)).join(); if (!id.has(k)) id.set(k, id.size); at.push(id.get(k)); }
    const up = Array.from({ length: id.size }, (_, i) => i), root = (a) => { while (up[a] !== a) a = up[a] = up[up[a]]; return a; }, size = new Map();
    for (let i = 0; i < from.length; i += 3) { up[root(at[from[i]])] = root(at[from[i + 1]]); up[root(at[from[i + 1]])] = root(at[from[i + 2]]); }
    for (let i = 0; i < from.length; i += 3) { const r = root(at[from[i]]); size.set(r, (size.get(r) ?? 0) + 1); }
    const most = Math.max(...size.values()), keep = [];
    for (let i = 0; i < from.length; i += 3) if (size.get(root(at[from[i]])) >= most * 0.4) keep.push(from[i], from[i + 1], from[i + 2]);
    prim.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(keep)).setBuffer(doc.getRoot().listBuffers()[0]));
    simplify({ getRoot: () => ({ listMeshes: () => [{ listPrimitives: () => [prim] }], listBuffers: () => doc.getRoot().listBuffers() }), createAccessor: () => doc.createAccessor() }, Math.min(1, (leaf ? leaves : wood) * 3 / keep.length), 0.5);
  }
}

/** A stand-in for a tree far away: a lumpy ball the shape and colour of its crown, on a stick. */
function lump(doc, file) {
  const v = [], P = [], N = [], C = [], I = [], leaves = [], wood = [];
  for (const prim of doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives())) {
    const pos = prim.getAttribute('POSITION'), col = prim.getAttribute('COLOR_0'), leaf = /Leaf/.test(prim.getMaterial()?.getName() ?? '');
    for (let i = 0; i < pos.getCount(); i++) {
      pos.getElement(i, v); const [x, y, z] = v;
      col ? col.getElement(i, v) : v.splice(0, 3, 0.2, 0.3, 0.1);
      (leaf ? leaves : wood).push([x, y, z, v[0], v[1], v[2]]);
    }
  }
  const mean = (list, k) => list.reduce((n, p) => n + p[k], 0) / Math.max(1, list.length);
  const ys = leaves.map((p) => p[1]).sort((a, b) => a - b), lo = ys[Math.floor(ys.length * 0.02)], hi = ys.at(-1), cx = mean(leaves, 0), cz = mean(leaves, 2), SIDES = 7, RINGS = [0.02, 0.3, 0.62, 0.9];
  const tint = [3, 4, 5].map((k) => mean(leaves, k));
  const add = (x, y, z, nx, ny, nz, c) => { const l = Math.hypot(nx, ny, nz) || 1; P.push(x, y, z); N.push(nx / l, ny / l, nz / l); C.push(c[0], c[1], c[2], 1); return P.length / 3 - 1; };
  const under = add(cx, lo, cz, 0, -1, 0, tint.map((c) => c * 0.45));
  const rings = RINGS.map((f) => {
    const y = lo + (hi - lo) * f, near = leaves.filter((p) => Math.abs(p[1] - y) < (hi - lo) * 0.2);
    return Array.from({ length: SIDES }, (_, k) => {
      const a = (k + f) / SIDES * Math.PI * 2, r = near.filter((p) => Math.cos(Math.atan2(p[2] - cz, p[0] - cx) - a) > 0.75).map((p) => Math.hypot(p[0] - cx, p[2] - cz)).sort((s, t) => s - t);
      const R = (r[Math.floor(r.length * 0.86)] ?? (hi - lo) * 0.3) * (f > 0.8 ? 0.8 : 1);
      return add(cx + Math.cos(a) * R, y, cz + Math.sin(a) * R, Math.cos(a), (f - 0.4) * 1.6, Math.sin(a), tint.map((c) => c * (0.62 + 0.5 * f)));
    });
  });
  const top = add(cx, hi, cz, 0, 1, 0, tint.map((c) => c * 1.15));
  for (let k = 0; k < SIDES; k++) {
    const n = (k + 1) % SIDES;
    I.push(under, rings[0][k], rings[0][n], top, rings.at(-1)[n], rings.at(-1)[k]);
    for (let q = 0; q + 1 < rings.length; q++) I.push(rings[q][k], rings[q + 1][k], rings[q + 1][n], rings[q][k], rings[q + 1][n], rings[q][n]);
  }
  const bark = wood.length ? [3, 4, 5].map((k) => mean(wood, k)) : [0.12, 0.09, 0.06], thick = Math.max(0.1, (hi - lo) * 0.035), base = wood.filter((p) => p[1] < 0.5);
  if (lo > 0.6) {
    const bx = mean(base, 0), bz = mean(base, 2), first = P.length / 3;
    for (let k = 0; k < 4; k++) for (const [x, y, z] of [[bx, 0, bz], [cx, lo + (hi - lo) * 0.2, cz]]) add(x + Math.cos(k * 1.5708) * thick, y, z + Math.sin(k * 1.5708) * thick, Math.cos(k * 1.5708), 0, Math.sin(k * 1.5708), bark);
    for (let k = 0; k < 4; k++) { const a = first + k * 2, b = first + (k + 1) % 4 * 2; I.push(a, a + 1, b + 1, a, b + 1, b); }
  }
  const out = new Document(), buf = out.createBuffer(), acc = (type, arr) => out.createAccessor().setType(type).setArray(arr).setBuffer(buf);
  const prim = out.createPrimitive().setIndices(acc('SCALAR', new Uint16Array(I))).setAttribute('POSITION', acc('VEC3', new Float32Array(P))).setAttribute('NORMAL', acc('VEC3', new Float32Array(N))).setAttribute('COLOR_0', acc('VEC4', new Float32Array(C))).setMaterial(out.createMaterial('LL_Leaf'));
  out.createScene().addChild(out.createNode(file).setMesh(out.createMesh(file).addPrimitive(prim)));
  return out;
}

/** Colours are stored as light. In eight bits that leaves few steps for dark hair and shade, so store them as seen instead. */
function asSeen(doc) {
  const done = new Set(), v = [];
  for (const prim of doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives())) {
    if (prim.getMaterial()?.getName() !== 'LL_Screen') prim.setAttribute('TEXCOORD_0', null);
    const col = prim.getAttribute('COLOR_0');
    if (!col || done.has(col)) continue;
    done.add(col);
    const out = new Float32Array(col.getCount() * 4);
    for (let i = 0; i < col.getCount(); i++) {
      v[3] = 1;
      col.getElement(i, v);
      for (let k = 0; k < 3; k++) out[i * 4 + k] = Math.min(1, Math.max(0, v[k])) ** (1 / 2.2);
      out[i * 4 + 3] = v[3];
    }
    col.setNormalized(false).setType('VEC4').setArray(out);
  }
}

/** named: keep materials that look the same but are called something else. Planes have two that the game paints over, one for each of an airline's colours. */
async function make(src, out, { share = 1, error = 0.01, people = false, bits = 14, far = false, main = null, named = false } = {}) {
  let doc = await io.read(src);
  const was = triangles(doc);
  if (far) doc = lump(doc, basename(out, '.glb'));
  if (people) await doc.transform(resample());
  else {
    hinge(doc);
    await doc.transform(weld());
    if (main) core(doc, ...main);
    if (share < 1) simplify(doc, share, error);
  }
  asSeen(doc);
  await doc.transform(dedup({ keepUniqueNames: named }), prune({ keepAttributes: true, keepLeaves: true }), meshopt({ encoder: MeshoptEncoder, level: people ? 'medium' : 'high', quantizePosition: bits, quantizeNormal: 10, quantizeColor: 8 }));
  mkdirSync(dirname(out), { recursive: true });
  const bytes = await io.writeBinary(doc);
  writeFileSync(out, bytes);
  return [was, triangles(doc), bytes.byteLength];
}

let before = 0, after = 0, count = 0;
const book = {};
for (const cat of ['street', 'school', 'sets', 'vehicles', 'planes', 'airport', 'nature', 'people', 'landmarks']) {
  for (const f of readdirSync(join(ART, cat)).filter((f) => f.endsWith('.glb')).sort()) {
    const name = basename(f, '.glb').replace(/^S[MK]_(LM_)?/, ''), src = join(ART, cat, f);
    if (only.length && !only.some((o) => name.includes(o) || cat === o)) continue;
    const size = statSync(src).size;
    const jobs = [];
    if (cat === 'nature' && TREES.includes(name)) {
      jobs.push([join(OUT, cat, `${name}_0.glb`), {}], [join(OUT, cat, `${name}_1.glb`), { main: [420, 80] }], [join(OUT, cat, `${name}_2.glb`), { far: true }]);
    } else if (cat === 'landmarks') {
      const tris = triangles(await io.read(src));
      jobs.push([join(OUT, cat, `${name}.glb`), { share: Math.min(1, Math.max(0.35, 24000 / tris)), error: 0.0012, bits: 16 }]);
    } else jobs.push([join(OUT, cat, `${name}.glb`), { people: f.startsWith('SK_'), named: cat === 'planes' || cat === 'airport' }]);
    before += size;
    for (const [out, how] of jobs) {
      const [was, now, bytes] = await make(src, out, how);
      after += bytes; count++;
      (book[cat] ??= []).push(`${basename(out, '.glb')} ${Math.round(was)}>${Math.round(now)} ${Math.round(bytes / 1024)}K`);
    }
  }
}
for (const [cat, list] of Object.entries(book)) console.log(`== ${cat}: ${list.join(', ')}`);
console.log(`${count} files, ${(before / 1e6).toFixed(1)} MB became ${(after / 1e6).toFixed(1)} MB`);
