// What opens over the game: the menu, settings, the guide for families, Kaki's notebook, the map and the credits.
import { MapView } from './draw.js';
import { button, dial, h, icon, link, niceDate, pick, pill, row } from './kit.js';
import { profile, RULES } from './profile.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { round, hypot } = Math, percent = (v) => `${round(v * 100)}%`;
const REPO = 'https://github.com/peterxing/lifelong-loop';

function sheet(ui, g, heading, note, ...inside) {
  return h('div.veil', { onclick: (e) => { if (e.target === e.currentTarget) g.open(''); } }, h('section.sheet', { role: 'dialog', 'aria-modal': 'true', 'aria-label': heading, tabIndex: -1, data: { first: '' } },
    h('header', h('div', h('h2', heading), note && h('p', note)), button('Close', { icon: 'close', key: 'Esc', small: true }, () => g.open(''))), ...inside));
}

/** Keeps Tab inside whatever is open. */
export function trap(root) {
  root.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const all = [...root.querySelectorAll('button:not([disabled]), a[href], input')].filter((x) => x.offsetParent !== null), first = all[0], last = all.at(-1), on = document.activeElement;
    if (!first) return;
    if (e.shiftKey && (on === first || !root.contains(on) || on.dataset.first !== undefined)) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && on === last) { e.preventDefault(); first.focus(); }
  });
}

const lately = (b) => (!b.tries ? 'Not met yet' : b.knows < 0.42 ? 'Still new to you' : b.knows < 0.74 ? 'Getting there' : 'You know this one');
/** For a fact that has run out, or whose page couldn't be read at the last check. */
const dated = (x) => (story.past(x) ? row('time', `This was right until ${niceDate(x.until)}. Follow the link for what's new.`, 'coral') : x.on && h('p.small', `Last checked on ${niceDate(x.on)}.`));

export const panels = {
  pause(ui, g) {
    const go = (label, pic, act) => button(label, { icon: pic, wide: true }, act), full = document.fullscreenEnabled && button(document.fullscreenElement ? 'Leave full screen' : 'Full screen', { icon: document.fullscreenElement ? 'small' : 'full', wide: true }, () => { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); g.open(''); });
    return h('div.veil', { onclick: (e) => { if (e.target === e.currentTarget) g.open(''); } }, h('section.sheet.little', { role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Paused' }, h('h2', 'Paused'), button('Carry on', { icon: 'play', kind: 'main', key: 'Esc', wide: true, big: true, data: { first: '' } }, () => g.open('')),
      go('Map', 'map', () => g.open('map')), go('Onboarding guide', 'book', () => ui.openGuide(g.stageId)), go("Kaki's notebook", 'mind', () => g.open('notebook')), go('Settings', 'settings', () => g.open('settings')), full,
      g.mode !== 'explore' && go('Explore the island', 'explore', () => g.explore()), go('Save and go to the title', 'home', () => g.goTitle())));
  },

  settings(ui, g) {
    const d = profile.data, save = () => profile.save(), yes = [[true, 'On'], [false, 'Off']];
    const line = (name, note, ...e) => h('div.setting', h('div', h('b', name), note && h('p', note)), ...e);
    return sheet(ui, g, 'Settings', '', h('div.cols.scroll.main', h('div', h('h3', 'Sound and reading'),
      dial('Music', { low: 0, high: 1, value: d.music, says: percent }, (v) => { d.music = v; save(); }), dial('Effects and voices', { low: 0, high: 1, value: d.effects, says: percent }, (v) => { d.effects = v; save(); }),
      dial('Text size', { low: 0.85, high: 1.4, step: 0.05, value: d.text, says: percent }, (v) => { d.text = v; document.documentElement.style.setProperty('--text', v); save(); }),
      line('Calmer camera', 'Less drifting and zooming, for anyone who gets motion sick.', pick('Calmer camera', yes, d.calm, (v) => { d.calm = v; document.body.classList.toggle('calm', v); save(); }))),
    h('div', h('h3', 'Getting around, and the picture'), line('Steering help', 'The bus keeps to its lane, the bike to its path, and the plane to its runway. You go and you brake.', pick('Steering help', yes, d.steer, (v) => { d.steer = v; if (g.mode === 'ride') g.bus.help = v; save(); })),
      line('Your captain', 'Changes the next time you go to the title.', pick('Your captain', [[false, 'Captain Lina', 'person'], [true, 'Captain Hock', 'person']], d.captainB, (v) => { d.captainB = v; save(); })),
      line('Picture quality', 'Auto picks a level for this device. Best needs a strong graphics card. The page reloads to change it, and your progress is kept.', pick('Picture quality', [[-1, 'Auto'], [0, 'Low'], [1, 'Medium'], [2, 'High'], [3, 'Best']], d.quality, (v) => { d.quality = v; d.least = 3; save(); setTimeout(() => location.reload(), 350); })),
      line('Start again', 'Clears your stars and stamps. Your settings and checklists stay.', (() => { let sure = false; const b = button('Start from stop 1', { icon: 'retry', small: true }, () => { if (!sure) { sure = true; b.querySelector('span').textContent = 'Clear my stars? Press again'; return; } profile.restart(); g.goTitle(); ui.last = ''; g.toast('A fresh passport, Captain.'); }); return b; })()))));
  },

  guide(ui, g) {
    const G = story.guide.stages, s = G.find((x) => x.id === ui.guideStage) ?? G[0], d = profile.data, who = [['', 'Everyone'], ['parent', 'Parents'], ['student', 'Students'], ['teacher', 'Teachers'], ['adult', 'Adult learners']];
    const fits = (f, k) => !k || f.for?.some((q) => q.includes(k)), facts = s.facts.filter((f) => fits(f, ui.guideFor)).sort((a, b) => story.past(a) - story.past(b)), name = (x) => story.stage(x.id)?.name ?? x.name;
    const changes = s.changes.filter((c, i) => !story.past({ until: s.changesUntil?.[i] })), list = s.checklist.filter((c) => !story.past(c)).map((c) => {
      const id = `${s.id}|${c.text}`, on = () => d.ticked.includes(id), box = h('input', { type: 'checkbox', checked: on(), onchange: () => { d.ticked = box.checked ? [...d.ticked, id] : d.ticked.filter((x) => x !== id); profile.save(); sound.play('ui_toggle', 0.7); } });
      return h('li', h('label', box, h('span.tick', icon('box'), icon('ticked')), h('span', c.text)), c.url && link('Open the page', c.url));
    });
    return sheet(ui, g, 'Onboarding guide', `Real information from official sources, checked on ${niceDate(story.guide.asOf)}. Dates and fees change, so follow the link before you decide.`, h('div.guide',
      h('nav.scroll', { 'aria-label': 'Stages' }, G.map((x) => button(name(x), { on: x === s, small: true, wide: true }, () => { ui.guideStage = x.id; history.replaceState(null, '', `#guide/${x.id}`); }))),
      h('div.scroll.main', { tabIndex: 0 }, h('h3', s.name), h('p.ages', s.ages), h('div.chips', who.filter(([k]) => !k || s.facts.some((f) => fits(f, k))).map(([k, n]) => button(n, { on: ui.guideFor === k, small: true }, () => { ui.guideFor = k; }))),
        facts.map((f) => h('article.fact', h('b', f.title, story.fresh(f) && pill('New')), h('p', f.text), dated(f), h('p', link([f.source, niceDate(f.published)].filter(Boolean).join(', '), f.url)))), !facts.length && h('p.note', 'Nothing just for you at this stop. Try Everyone.'),
        changes.length > 0 && [h('h3', "What's changing"), changes.map((c) => row('time', c))],
        h('div.aside', list.length > 0 && [h('h3', 'Your list'), h('ul.ticks', list)], h('h3', 'If someone needs help'), story.guide.help.map((x) => h('article.fact.help', h('b', x.name), h('p', x.contact), h('p.small', x.who), dated(x), h('p', link('Website', x.url))))))));
  },

  notebook(ui, g) {
    const d = profile.data, redraw = () => { ui.keepScroll = true; ui.lastPanel = 'notebook|'; };
    return sheet(ui, g, "Kaki's notebook", "What I think you know. It's only a guess, so tell me when I'm wrong.", h('div.cols.notes.scroll.main', h('div', RULES.map(([k, name]) => {
      const b = d.beliefs[k];
      return h('div.belief', h('div', h('b', name), h('p', b.tries ? `${lately(b)}. ${b.right} of ${b.tries} right` : lately(b))), h('div.bar', { role: 'img', 'aria-label': `${round(b.knows * 100)} percent` }, h(`span${!b.tries ? '.none' : b.knows > 0.74 ? '.good' : ''}`, { style: { width: `${4 + b.knows * 96}%` } })), h('div.pair', button('I know this', { small: true }, () => { profile.correct(k, true); redraw(); }), button('Not yet', { small: true }, () => { profile.correct(k, false); redraw(); })));
    })), h('div.soft', row('loop', 'How I use this', 'head'), h('p', 'When you answer, I update my guess. If an idea is new to you, I explain it first. If you know it, I keep quiet. After a few stops I ask again, because coming back to something is how it lasts.'), h('p', h('b', "It's the same loop you design for everyone else.")),
      h('h4', 'Let me adapt my hints'), pick('Let me adapt my hints', [[true, 'Yes'], [false, 'No, the same for everyone']], d.adapt, (v) => { d.adapt = v; profile.save(); }), button('Forget what you know about me', { icon: 'retry', small: true }, () => { profile.forget(); g.toast('Forgotten. Nice to meet you, Captain.'); redraw(); }), h('p.small', 'This is saved in this browser only, and never sent anywhere. Your stars stay either way.'))));
  },

  map(ui, g) {
    const roam = g.mode === 'explore', c = h('canvas.island', { tabIndex: 0, role: 'application', 'aria-label': 'Map of Singapore. Arrow keys move it, plus and minus zoom.', data: { first: '' } });
    const go = ([x, y], s) => {
      if (roam) {
        // A tap close to a marked place means that place.
        const near = g.travel === 'cycle' ? null : (ui.found ?? []).map((p) => [hypot(p.x - x, p.y - y), p]).sort((a, b) => a[0] - b[0])[0];
        if (near && near[0] < 12 / s) ui.chosen = near[1];
        g.open('');
        const to = near && near[0] < 12 / s ? [near[1].x, near[1].y] : [x, y];
        g.travel === 'cycle' ? g.rideAt(...to) : g.flyTo(...to);
        return;
      }
      const best = [...story.stages, story.overseas].map((q) => [hypot(q.at[0] - x, q.at[1] - y), q]).sort((a, b) => a[0] - b[0])[0];
      if (best[0] < Math.max(1300, 24 / s)) { g.open(''); g.rideTo(best[1].id); }
    };
    const v = new MapView(c, g, { pickAt: go, dots: () => (roam && g.travel !== 'cycle' ? (ui.found ?? []).slice(0, 1800).map((p) => [p.x, p.y, p === ui.chosen ? '#e4694a' : '#7fd0bd']) : []) });
    ui.panelLive.push(() => v.draw());
    addEventListener('resize', () => { v.dirty = true; }, { once: true });
    return sheet(ui, g, 'The island', g.travel === 'cycle' && roam ? 'Pick anywhere to ride there. The orange lines are real cycling paths and shared paths. Scroll or pinch to zoom, drag to move.' : roam ? 'Pick anywhere to fly there. Scroll or pinch to zoom, drag to move.' : 'Pick a numbered stop to go there, or the plane to fly in from overseas. Scroll or pinch to zoom, drag to move.', h('div.mapbox', c, h('div.zooms', button('', { icon: 'up', tip: 'Closer', small: true }, () => v.zoom(1.5, v.w / 2, v.h / 2)), button('', { icon: 'down', tip: 'Further out', small: true }, () => v.zoom(0.67, v.w / 2, v.h / 2))), h('p.osm', h('a', { href: 'https://www.openstreetmap.org/copyright', target: '_blank', rel: 'noopener' }, '© OpenStreetMap contributors'))));
  },

  credits(ui, g) {
    const d = profile.data, block = (head, text, url, label) => h('div.block', h('b', head), h('p', text), url && h('p', link(label ?? url.replace('https://', ''), url)));
    return sheet(ui, g, 'Credits', '', h('div.cols.scroll.main', { tabIndex: 0 }, h('div',
      d.finale && h('div.journey', h('h3', 'Your journey'), h('p', `${profile.totalStars()} stars. ${d.helped} people helped by designs that worked. ${round(d.hours)} hours a week given back to the people who look after them.`)),
      block('The map', 'Streets, buildings, parks and railways are © OpenStreetMap contributors, under the Open Database Licence. Height of the land from Mapzen terrain tiles on AWS.', 'https://www.openstreetmap.org/copyright'),
      g.rail && block('The MRT', `Every track and platform comes from OpenStreetMap. Station codes, exits and Chinese names come from the Land Transport Authority, and Tamil names from Wikidata, as they were on ${niceDate(g.rail.asOf)}. How deep the tunnels go, and when trains come, are our own estimates. LTA, SMRT and SBS Transit took no part in this game.`, 'https://datamall.lta.gov.sg', 'LTA DataMall, under the Singapore Open Data Licence'),
      g.cycle?.rides && block('The cycling paths', "Where the paths go comes from OpenStreetMap, and how fast you may ride from the Land Transport Authority's rules. The bikes and the yellow boxes are our own. On a real ride, follow the signs.", 'https://www.lta.gov.sg/content/ltagov/en/getting_around/active_mobility/rules_and_public_education/rules_and_code_of_conduct.html', "LTA's rules for cyclists"),
      g.air?.data && block('The airport', "The runways, taxiways and gates come from OpenStreetMap. The airlines, their flights and the timetable are made up. What new students show at immigration comes from the Immigration & Checkpoints Authority. The authority, Changi Airport and the airlines that really fly there took no part in this game.", 'https://www.ica.gov.sg/information-and-e-services/long-term-visit-and-study/student-s-pass/completion-of-formalities-and-issuance-of-student\'s-pass', "ICA's page for new students"),
      block('Schools, preschools and flats', `The school directory, preschool locations and HDB building heights come from data.gov.sg, under Singapore's Open Data Licence. The lists of schools and preschools were fetched on ${niceDate(story.guide.places)}.`, 'https://data.gov.sg/open-data-licence'),
      block('What inspired it', 'Driving real Singapore streets, with doors, a yellow box and chatty passengers, was inspired by Bus Driver SG by zeyu2001. No code or art was copied.', 'https://busdriver.sg'),
      block('And the trains', "Seeing the whole network in 3D, and riding it, was inspired by Singapore's MRT in 3D by Satvik Sinha. No code or art was copied.", 'https://sg-mrt-3d.vercel.app'),
      block('And the bike', 'Cycling through the real city, looking over the handlebars, was inspired by Ride Around Singapore by Rajiv Cheriyan. No code, map data or art was copied.', 'https://singaride.com'),
      block('And the plane', 'A whole small airport with its planes coming and going, and seats by the window, was inspired by Tiny Changi by Shaowen. No code or art was copied.', 'https://www.tinychangi.com'),
      block("Who's in it", 'Every person and story here is made up. No school, campus or agency shown on the map took part in, or endorses, this game.')),
    h('div', block('Two versions', "This one runs in your browser, and it's the one with the MRT, the bike and the plane. There's a more detailed one for Windows, made with Unreal Engine. Both use the same map, people, stories and simulation, and all of it is open source.", REPO),
      block('Made with', 'three.js, meshoptimizer, fflate and earcut draw the browser version. The models were made in Blender 5.3.', 'https://peterxing.github.io/lifelong-loop/licences.txt', 'All the licences'),
      block('People, buildings and music', "The characters, landmarks, vehicles, trees, textures, music and sounds were all generated by scripts written for this game. They're in the project's repository."),
      block('Lettering', 'Lexend and Young Serif, under the SIL Open Font Licence. Material Icons by Google, under Apache 2.0.'),
      block('The science', "Each result links to a study. The simulation is a teaching tool built from published findings. It can't predict what would happen in a real class."),
      block('Your privacy', "There are no accounts, cookies or trackers. Your progress stays in this browser. GitHub hosts the page, so it sees your internet address, as any website does."))));
  },
};
