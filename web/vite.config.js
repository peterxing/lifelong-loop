import { readFileSync } from 'node:fs';
import { defineConfig } from 'vite';

/** The guide for families is a file of its own too, so that a daily update of the facts doesn't need a new build. */
const guide = () => {
  const read = () => readFileSync(new URL('../Content/Data/guide.json', import.meta.url));
  return {
    name: 'guide',
    configureServer(s) { s.middlewares.use('/data/guide.json', (q, r) => { r.setHeader('Content-Type', 'application/json'); r.end(read()); }); },
    generateBundle() { this.emitFile({ type: 'asset', fileName: 'data/guide.json', source: read() }); },
  };
};

/** The licences of everything in the finished game, in one file beside it. Squeezing the code strips the notices that have to stay with it. */
const licences = () => ({
  name: 'licences',
  generateBundle() {
    const read = (f) => readFileSync(new URL(f, import.meta.url), 'utf8').trim(), parts = [
      ['Lifelong Loop: the code, models, pictures, music, sounds and writing', read('../LICENSE')],
      ['The map: everything in a/map', `Streets, buildings, land, trees, bus stops, railways, stations and traffic lights are made from OpenStreetMap data.\n© OpenStreetMap contributors. https://www.openstreetmap.org/copyright\nThe files in a/map are a database made from it, and are available under the Open Database Licence 1.0:\nhttps://opendatacommons.org/licenses/odbl/1-0/\nThe scripts that made them are at https://github.com/peterxing/lifelong-loop.\n\nThey also contain information from HDB Property Information, accessed on 27 December 2026, and from General Information of Schools,\nListing of Centres and Pre-Schools Location, fetched again most days: the latest date is on the game's credits page. All are from data.gov.sg,\nand made available under the terms of the Open Data Licence version 1.0:\nhttps://data.gov.sg/open-data-licence\n\na/map/rail.json also contains information from LTA MRT Station Exit (data.gov.sg) and Train Station Codes and Chinese Names (LTA DataMall,\nhttps://datamall.lta.gov.sg), accessed on 28 December 2026 from the Land Transport Authority and made available under the terms of the\nSingapore Open Data Licence version 1.0. The Tamil names of stations are from Wikidata, which has given up its rights to them (CC0).\n\nThe height of the land comes from Mapzen terrain tiles on AWS, made from SRTM and other public sources:\nhttps://github.com/tilezen/joerd/blob/master/docs/attribution.md`],
      ['three.js', read('node_modules/three/LICENSE')],
      ['meshoptimizer', read('node_modules/meshoptimizer/LICENSE.md')],
      ['fflate', read('node_modules/fflate/LICENSE')],
      ['earcut', read('node_modules/earcut/LICENSE')],
      ['Fonts', 'Lexend: SIL Open Font Licence 1.1, in a/fonts/Lexend-OFL.txt\nYoung Serif: SIL Open Font Licence 1.1, in a/fonts/YoungSerif-OFL.txt\nMaterial Icons Round, by Google: Apache Licence 2.0, in a/fonts/MaterialIcons-LICENSE.txt\nEach file holds only the characters this game uses.'],
    ];
    this.emitFile({ type: 'asset', fileName: 'licences.txt', source: parts.map(([name, text]) => `${'='.repeat(78)}\n${name}\n${'='.repeat(78)}\n\n${text}\n`).join('\n\n') });
  },
});

export default defineConfig(({ command, isPreview }) => ({
  base: command === 'build' || isPreview ? '/lifelong-loop/' : '/',
  build: { target: 'es2022', assetsInlineLimit: 0, chunkSizeWarningLimit: 1400, sourcemap: false },
  worker: { format: 'es' },
  plugins: [guide(), licences()],
  // The words come straight from the Unreal game's data files, one folder up.
  server: { port: 5731, strictPort: true, hmr: false, fs: { allow: ['.', '../Content/Data'] } },
  preview: { port: 5732, strictPort: true },
}));
