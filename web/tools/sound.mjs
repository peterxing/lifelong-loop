// Shrinks the game's sound for the web:  node tools/sound.mjs [bike_ mus_ride]    only names that start like this
//
// Art/audio/*.wav  ->  public/a/sound/<name>.webm (Opus) and <name>.m4a (AAC, for browsers without Opus).
import { execFile } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import ffmpeg from 'ffmpeg-static';

const run = promisify(execFile);
const WEB = join(dirname(fileURLToPath(import.meta.url)), '..'), SRC = join(WEB, '..', 'Art', 'audio'), OUT = join(WEB, 'public', 'a', 'sound');
mkdirSync(OUT, { recursive: true });
const known = new Set(JSON.parse(readFileSync(join(WEB, '..', 'Content', 'Data', 'audio.json'), 'utf8')).map((a) => a.name));
const want = process.argv.slice(2), files = readdirSync(SRC).filter((f) => f.endsWith('.wav') && known.has(basename(f, '.wav')) && (!want.length || want.some((w) => f.startsWith(w))));
let done = 0;
async function work() {
  for (let f; (f = files.pop());) {
    const name = basename(f, '.wav'), long = /^(mus|amb)_/.test(name), src = join(SRC, f);
    await run(ffmpeg, ['-y', '-loglevel', 'error', '-i', src, '-c:a', 'libopus', '-b:a', long ? '72k' : '40k', '-vbr', 'on', ...(long ? [] : ['-ac', '1']), join(OUT, name + '.webm')]);
    await run(ffmpeg, ['-y', '-loglevel', 'error', '-i', src, '-c:a', 'aac', '-b:a', long ? '96k' : '56k', ...(long ? [] : ['-ac', '1']), '-movflags', '+faststart', join(OUT, name + '.m4a')]);
    done++;
  }
}
await Promise.all([1, 2, 3, 4].map(work));
const total = (ext) => (readdirSync(OUT).filter((f) => f.endsWith(ext)).reduce((n, f) => n + statSync(join(OUT, f)).size, 0) / 1e6).toFixed(1);
console.log(`${done} sounds: ${total('.webm')} MB as Opus, ${total('.m4a')} MB as AAC`);
