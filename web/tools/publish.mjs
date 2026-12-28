// Builds the game and puts it on GitHub Pages:  node tools/publish.mjs [--dry]
// The built game goes on its own branch, gh-pages, as a single commit that replaces the last one. The big map and model
// files would otherwise pile up in the history. Main only ever holds the source.
import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB = join(dirname(fileURLToPath(import.meta.url)), '..'), DIST = join(WEB, 'dist'), dry = process.argv.includes('--dry');
const git = (cwd, ...a) => execFileSync('git', a, { cwd, encoding: 'utf8', maxBuffer: 1e8, stdio: ['ignore', 'pipe', 'inherit'] }).trim();
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));

for (const f of ['a/map/island.json', 'a/people/kaki.glb', 'a/sound/mus_title.webm', 'a/tex/walls.webp', 'a/fonts/icons.woff2', 'card.jpg', 'loading.jpg']) if (!existsSync(join(WEB, 'public', f))) throw new Error(`public/${f} is missing. Make the assets first: see docs/BUILD.md.`);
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
