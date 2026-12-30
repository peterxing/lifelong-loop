// Does the web version's simulation give the same stars as the Unreal game? The same test as ALLDirector::TestSimulation.
import { readFileSync } from 'node:fs';
import { addEffect, freshDials, noEffect, Sim } from '../src/sim.js';

const list = JSON.parse(readFileSync(new URL('../../Content/Data/opportunities.json', import.meta.url)));
const harm = (f = {}) => -(f.Trust ?? 0) + (f.Privacy ?? 0) + (f.Mirage ?? 0) - (f.Learn ?? 0) - (f.Calm ?? 0) + Math.abs(f.Hours ?? 0) * 0.05;
const total = { best: 0, 'one mistake': 0, tempting: 0, timid: 0 }, low = [];

function stars(o, picks, choice) {
  let sum = 0;
  for (let seed = 1; seed <= 20; seed++) {
    const fx = noEffect(), sim = new Sim();
    choice.forEach((k, i) => addEffect(fx, picks[i].options[k].fx));
    sim.begin({ spread: 1, stress: 0.42, belonging: 0.58, energy: 0.66, workload: 1, ...o.group }, fx, freshDials(), o.goal, seed * 31);
    while (!sim.done) sim.step();
    sum += sim.result().stars / 20;
  }
  return sum;
}

for (const o of list) {
  const picks = [o.sense, o.act, o.hand], best = picks.map((p) => p.options.findIndex((x) => x.good)), wrong = picks.map((p, i) => p.options.map((_, k) => k).filter((k) => k !== best[i]));
  const by = (sign) => picks.map((p, i) => wrong[i].reduce((a, b) => (sign * harm(p.options[b].fx) > sign * harm(p.options[a].fx) ? b : a)));
  const slips = [0, 1, 2].flatMap((i) => wrong[i].map((k) => best.map((b, j) => (j === i ? k : b))));
  const row = { best: stars(o, picks, best), 'one mistake': slips.reduce((n, c) => n + stars(o, picks, c) / slips.length, 0), tempting: stars(o, picks, by(1)), timid: stars(o, picks, by(-1)) };
  for (const k in row) total[k] += row[k] / list.length;
  if (row.best < 2.8) low.push(`${o.id} ${row.best.toFixed(2)}`);
}
const want = { best: 3.0, 'one mistake': 2.48, tempting: 0.29, timid: 1.03 };
console.log(`stars out of three over ${list.length} scenes (the Unreal game's in brackets): ${Object.keys(total).map((k) => `${k} ${total[k].toFixed(2)} (${want[k].toFixed(2)})`).join(', ')}${low.length ? '; the best design falls short in ' + low.join(', ') : ''}`);
if (Object.keys(total).some((k) => Math.abs(total[k] - want[k]) > 0.15)) { console.log('NOT the same'); process.exitCode = 1; }

// The four scenes that only this version has: the best design should earn three stars, one mistake fewer, and the tempting one hardly any.
for (const o of JSON.parse(readFileSync(new URL('../src/overseas.json', import.meta.url))).scenes) {
  const picks = [o.sense, o.act, o.hand], best = picks.map((p) => p.options.findIndex((x) => x.good)), others = picks.map((p, i) => p.options.map((_, k) => k).filter((k) => k !== best[i])), worst = picks.map((p, i) => others[i].reduce((a, b) => (harm(p.options[b].fx) > harm(p.options[a].fx) ? b : a)));
  const top = stars(o, picks, best), bad = stars(o, picks, worst);
  console.log(`${o.id} ${o.title}: best ${top.toFixed(2)}, tempting ${bad.toFixed(2)}`);
  if (top < 2.8 || bad > 1.2) { console.log('  out of line with the other scenes'); process.exitCode = 1; }
}
