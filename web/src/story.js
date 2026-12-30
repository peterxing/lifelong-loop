// The words of the game. They come straight from the Unreal game's own files, so both versions always say the same thing.
// overseas.json is the exception: a stop for students from abroad, reached by plane, that only this version has.
import opportunities from '../../Content/Data/opportunities.json';
import guide from '../../Content/Data/guide.json';
import people from '../../Content/Data/people.json';
import furniture from '../../Content/Data/rooms.json';
import stops from '../../Content/Data/stops.json';
import story from '../../Content/Data/story.json';
import abroad from './overseas.json';

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
export { guide, people };
export const rooms = { ...furniture, ...abroad.rooms }, flightWords = abroad.flight, arrivalWords = abroad.arrivals;
export const scenes = [...opportunities, ...abroad.scenes].map((o) => ({
  ...o,
  notice: { ...o.notice, options: o.notice.options.map((p) => ({ ...p, good: !!(p.good || p.right) })) },
  picks: [o.sense, o.act, o.hand],
  group: { spread: 1, stress: 0.42, belonging: 0.58, energy: 0.66, workload: 1, ...o.group, people: clamp(o.group.people ?? 24, 6, 40), mastery: clamp(o.group.mastery ?? 0.3, 0.1, 0.7) },
}));
const words = new Map(story.stages.map((s) => [s.id, s]));

/** Today in Singapore, as 2026-12-31. Less some days, if asked. */
const today = (less = 0) => new Date(Date.now() + (8 - 24 * less) * 3600e3).toISOString().slice(0, 10);
/** Some facts are only right until a certain day, like fees for one year. */
export const past = (x) => !!x.until && x.until < today();
/** A fact that started saying something new in the last two weeks. */
export const fresh = (x) => !!x.new && x.new >= today(14) && !past(x);
/** The guide built into the game can be weeks old. This swaps in the one on the site, if it's newer. */
export async function newestGuide() {
  try {
    const g = await (await fetch(`${import.meta.env.BASE_URL}data/guide.json`, { cache: 'no-cache', signal: AbortSignal.timeout(20000) })).json();
    if (g.asOf >= guide.asOf && g.help?.length && guide.stages.every((s, i) => g.stages[i]?.id === s.id && g.stages[i].facts.length)) Object.assign(guide, g);
  } catch { /* offline, or not there: the built-in one will do */ }
}
const shaped = (w, p) => {
  const l = Math.hypot(p.anchor[2], p.anchor[3]);
  return { ...w, ...p, recall: w.recall && { ...w.recall, options: w.recall.options.map((o) => ({ ...o, good: !!(o.good || o.right) })) }, at: [p.anchor[0], p.anchor[1]], face: [p.anchor[2] / l, p.anchor[3] / l] };
};
/** The ten stops of the loop. */
export const stages = stops.map((p) => shaped(words.get(p.id), p));
/** One more, for students from abroad. You fly there, and join the loop at the university afterwards. */
export const overseas = shaped(abroad.stage, abroad.stage);
export const stage = (id) => (id === overseas.id ? overseas : stages.find((s) => s.id === id));
export const stageIndex = (id) => stages.findIndex((s) => s.id === id);
export const nextStop = (id) => (id === overseas.id ? stage('university') : stages[stageIndex(id) + 1]);
export const stopLabel = (id, all = true) => (id === overseas.id ? 'From overseas' : `Stop ${stageIndex(id) + 1}${all ? ` of ${stages.length}` : ''}`);
export const scenesFor = (id) => scenes.filter((o) => o.stage === id);
export const goodAt = (pick) => pick.options.findIndex((o) => o.good);
export const finale = story.finale;
export const checkLines = story.kaki_check;
export const helpLines = story.captain_help;

/** Kaki's hint about an idea: 2 explains it, 1 only points, 0 stays quiet. */
export function tip(rule, strength, salt) {
  const t = story.kaki_tips.filter((x) => x.rule === rule);
  if (!t.length || strength <= 0) return '';
  const x = t[Math.abs(salt) % t.length];
  return strength >= 2 ? x.strong : x.light;
}

const NAMES = { nur_aisyah: 'Aisyah', wei_jie: 'Wei Jie', priya: 'Priya', daniel: 'Daniel', ms_goh: 'Ms Goh', mr_rahman: 'Mr Rahman', ms_lee: 'Ms Lee', mr_yeo: 'Mr Yeo', mr_singh: 'Mr Singh', mr_suresh: 'Mr Suresh', mdm_chua: 'Mdm Chua', prof_ong: 'Prof Ong', dr_farid: 'Dr Farid', mdm_siti: 'Mdm Siti', mr_tan: 'Mr Tan', ah_ma: 'Ah Ma', hui_min: 'Hui Min', arjun: 'Arjun', kaki: 'Kaki', captain: 'You', xin_yi: 'Xin Yi', linh: 'Linh', bima: 'Bima', ms_pereira: 'Ms Pereira' };
const base = (id) => id.replace(/_(\d+|crew)$/, '');
export const nameOf = (id) => NAMES[base(id)] ?? base(id);
export const same = (a, b) => nameOf(a) === nameOf(b);

const AGE = { preschool: 5, primary: 10, secondary: 15, jc: 18, polytechnic: 18, ite: 18, overseas: 21, university: 21, research: 30, alumni: 30, adult: 42, finale: 42 };
/** The four friends grow up as the bus goes round, so each stop has its own version of them. */
export const withAge = (id, stageId) => (['nur_aisyah', 'wei_jie', 'priya', 'daniel'].includes(id) ? `${id}_${AGE[stageId]}` : id === 'xin_yi' ? 'xin_yi_5' : id);

/** Which set of little sounds someone speaks with, and how high. */
export function voiceOf(id) {
  const age = Number(id.match(/_(\d+)$/)?.[1] ?? 0), woman = /^(nur_|priya|ms_|mdm_|prof_|hui_|xin_|linh)/.test(id);
  if (id === 'kaki') return ['kaki', 1];
  if (id === 'ah_ma') return ['elder', 1];
  if (age > 0 && age <= 11) return ['child', woman ? 1.08 : 1];
  if (age > 0 && age <= 18) return ['teen', woman ? 1.10 : 0.92];
  return [woman ? 'woman' : 'man', 0.94 + [...id].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 13, 7) * 0.01];
}

export const inGroup = (group) => Object.keys(people).filter((k) => people[k].group === group).sort();
