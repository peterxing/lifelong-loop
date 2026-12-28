import { readFileSync } from 'node:fs';
import { defineConfig } from 'vite';

/** The licences of everything in the finished game, in one file beside it. Squeezing the code strips the notices that have to stay with it. */
const licences = () => ({
  name: 'licences',
  generateBundle() {
    const read = (f) => readFileSync(new URL(f, import.meta.url), 'utf8').trim(), parts = [
      ['Lifelong Loop: the code, models, pictures, music, sounds and writing', read('../LICENSE')],
      ['The map: everything in a/map', `Streets, buildings, land, trees, bus stops, stations and traffic lights are made from OpenStreetMap data.\n© OpenStreetMap contributors. https://www.openstreetmap.org/copyright\nThe files in a/map are a database made from it, and are available under the Open Database Licence 1.0:\nhttps://opendatacommons.org/licenses/odbl/1-0/\nThe scripts that made them are at https://github.com/peterxing/lifelong-loop.\n\nThey also contain information from HDB Property Information, General Information of Schools, Listing of Centres and Pre-Schools Location,\naccessed on 27 December 2026 from data.gov.sg, which is made available under the terms of the Open Data Licence version 1.0:\nhttps://data.gov.sg/open-data-licence\n\nThe height of the land comes from Mapzen terrain tiles on AWS, made from SRTM and other public sources:\nhttps://github.com/tilezen/joerd/blob/master/docs/attribution.md`],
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
  build: { target: 'es2022', assetsInlineLimit: 0, chunkSizeWarningLimit: 1200, sourcemap: false },
  worker: { format: 'es' },
  plugins: [licences()],
  // The words come straight from the Unreal game's data files, one folder up.
  server: { port: 5731, strictPort: true, hmr: false, fs: { allow: ['.', '../Content/Data'] } },
  preview: { port: 5732, strictPort: true },
}));
