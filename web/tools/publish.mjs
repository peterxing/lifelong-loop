// Puts the game on GitHub Pages.
//   node tools/publish.mjs [--dry]   Builds the game and replaces the whole site.
//   node tools/publish.mjs --data    Only sends today's facts, schools and preschools, then checks the live game. If something's
//                                    wrong with it, the old ones go back. Needs GitHub's command line tool, gh (or LL_GH=where it is).
// The built game goes on its own branch, gh-pages, as a single commit that replaces the last one. The big map and model
// files would otherwise pile up in the history. Main only ever holds the source.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cpSync, existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB = join(dirname(fileURLToPath(import.meta.url)), '..'), DIST = join(WEB, 'dist'), dry = process.argv.includes('--dry');
const git = (cwd, ...a) => execFileSync('git', a, { cwd, encoding: 'utf8', maxBuffer: 1e8, stdio: ['ignore', 'pipe', 'inherit'] }).trim();
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));

if (process.argv.includes('--data')) {
  const repo = git(WEB, 'remote', 'get-url', 'origin').replace(/^.*github\.com[/:]|\.git$/g, ''), [owner, name] = repo.split('/'), site = `https://${owner}.github.io/${name}/`;
  const nap = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
  const api = (path, body, method = body ? 'POST' : 'GET') => {
    for (let k = 1; ; k++) {
      try { return JSON.parse(execFileSync(process.env.LL_GH ?? 'gh', ['api', `repos/${repo}/${path}`, '-X', method, ...(body ? ['--input', '-'] : [])], { input: body && JSON.stringify(body), encoding: 'utf8', maxBuffer: 1e8, stdio: ['pipe', 'pipe', 'inherit'] })); } catch (e) { if (k === 4) throw e; nap(k * 6000); }  // connections drop now and then
    }
  };
  const point = (sha) => api('git/refs/heads/gh-pages', { sha, force: true }, 'PATCH'), sha = (b) => createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
  const files = [['../Content/Data/guide.json', 'data/guide.json'], ['../Content/World/places.json', 'a/map/places.json']].map(([from, path]) => ({ path, body: readFileSync(join(WEB, from)) }));
  const day = JSON.parse(files[0].body).asOf, was = api('git/ref/heads/gh-pages').object.sha, old = api(`git/commits/${was}`), have = new Map(api(`git/trees/${old.tree.sha}?recursive=1`).tree.map((f) => [f.path, f.sha])), send = files.filter((f) => have.get(f.path) !== sha(f.body));
  if (!have.has('index.html')) throw new Error('gh-pages has no game on it yet. Publish the whole game first.');
  if (send.length) {
    const tree = api('git/trees', { base_tree: old.tree.sha, tree: send.map((f) => ({ path: f.path, mode: '100644', type: 'blob', sha: api('git/blobs', { content: f.body.toString('base64'), encoding: 'base64' }).sha })) }).sha;
    point(api('git/commits', { message: `${old.message.split('\n')[0].replace(/, facts checked on .*/, '')}, facts checked on ${day}`, tree, parents: [] }).sha);
    console.log(`Sent ${send.map((f) => `${f.path} (${Math.round(f.body.length / 1024)} KB)`).join(' and ')}. Waiting for GitHub to show it.`);
  } else console.log('The site already has these files.');
  const shown = async (f) => { try { return sha(Buffer.from(await (await fetch(`${site}${f.path}?t=${Date.now()}`)).arrayBuffer())) === sha(f.body); } catch { return false; } };
  let there = false;
  for (let k = 0; k < 90 && !there; k++) { if (k) await new Promise((go) => setTimeout(go, 10000)); there = (await Promise.all(files.map(shown))).every(Boolean); }
  if (!there) { console.log('NOT SHOWN YET: GitHub took the files, but after 15 minutes the site still has the old ones. Nothing is broken. Try again later.'); process.exit(2); }
  if (spawnSync(process.execPath, [join(WEB, 'tools/live.mjs'), `--url=${site}`, `--day=${day}`], { cwd: WEB, stdio: 'inherit' }).status === 0) process.exit(0);
  if (send.length) { point(was); console.log('PUT BACK: the live game failed its check with the new files, so the old ones are on the site again.'); }
  process.exit(1);
}

for (const f of ['a/map/island.json', 'a/map/rail.json', 'a/map/rail.z', 'a/map/bike.json', 'a/map/cycle.z', 'a/people/kaki.glb', 'a/people/Riders.glb', 'a/vehicles/LrtCar.glb', 'a/vehicles/LoopBike.glb', 'a/vehicles/RiderKit.glb', 'a/street/BikeSign.glb', 'a/sound/mus_title.webm', 'a/sound/train_doors.webm', 'a/sound/bike_bell.webm', 'a/tex/walls.webp', 'a/fonts/icons.woff2', 'card.jpg', 'loading.jpg']) if (!existsSync(join(WEB, 'public', f))) throw new Error(`public/${f} is missing. Make the assets first: see docs/BUILD.md.`);
// A sound that was made again has to be shrunk again too.
const wavs = join(WEB, '..', 'Art', 'audio'), age = (f) => (existsSync(f) ? statSync(f).mtimeMs : 0);
const old = (existsSync(wavs) ? readdirSync(wavs) : []).filter((f) => f.endsWith('.wav')).map((f) => f.slice(0, -4)).filter((n) => ['webm', 'm4a'].some((e) => { const web = age(join(WEB, 'public/a/sound', `${n}.${e}`)); return web && web < age(join(wavs, `${n}.wav`)); }));
if (old.length) throw new Error(`These sounds are newer than their web copies: ${old.join(', ')}. Run: node tools/sound.mjs`);
execFileSync(process.execPath, [join(WEB, 'node_modules/vite/bin/vite.js'), 'build'], { cwd: WEB, stdio: 'inherit' });

const files = walk(DIST), total = files.reduce((n, f) => n + statSync(f).size, 0), big = files.filter((f) => statSync(f).size > 45e6);
console.log(`${files.length} files, ${(total / 1e6).toFixed(0)} MB`);
if (big.length) throw new Error(`GitHub won't take files this big: ${big}`);

const from = git(WEB, 'rev-parse', '--short', 'HEAD'), remote = git(WEB, 'remote', 'get-url', 'origin'), work = mkdtempSync(join(tmpdir(), 'll-pages-'));
try {
  cpSync(DIST, work, { recursive: true });
  writeFileSync(join(work, '.nojekyll'), '');
  git(work, 'init', '--quiet', '--initial-branch=gh-pages');
  for (const k of ['user.name', 'user.email']) { let v = ''; try { v = git(WEB, 'config', k); } catch { /* not set */ } if (v) git(work, 'config', k, v); }
  git(work, 'config', 'core.autocrlf', 'false');
  git(work, 'add', '--all');
  git(work, 'commit', '--quiet', '-m', `Lifelong Loop in the browser, built from ${from}`, ...(process.env.LL_TRAILERS ? ['-m', process.env.LL_TRAILERS] : []));
  if (dry) console.log('Not pushed (--dry).'); else { git(work, ...(process.env.LL_GIT_AUTH ? ['-c', 'credential.helper=', '-c', `credential.helper=${process.env.LL_GIT_AUTH}`] : []), 'push', '--force', '--quiet', remote, 'gh-pages'); console.log('Pushed to gh-pages. GitHub takes a minute or two to show it.'); }
} finally { rmSync(work, { recursive: true, force: true }); }
