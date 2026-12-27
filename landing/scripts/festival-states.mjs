// The festivals of every state for the website (features.landingRing, page Festcraft), from the app's own list backend/app/data/festivals.json. Only names whose place is certain.
// Run after that list changed: node scripts/festival-states.mjs      tests/unit/ring_feature.test.tsx says when it was forgotten.
import { readFileSync, writeFileSync } from 'node:fs';
const CODE = { TG: 'TS', OD: 'OR' };      // the two codes the website writes differently
export function festivalStates(festivals) {
  const out = {};
  for (const f of festivals.filter(f => f.states?.length && !f.doubt && ['public', 'cultural', 'optional'].includes(f.cls)).sort((a, b) => a.states.length - b.states.length || a.name.localeCompare(b.name)))
    for (const s of f.states) (out[CODE[s] ?? s] ??= []).push(f.name);
  return Object.fromEntries(Object.entries(out).sort(([a], [b]) => (a < b ? -1 : 1)));
}
if (process.argv[1]?.endsWith('festival-states.mjs')) writeFileSync(new URL('../src/content/festivalStates.json', import.meta.url), JSON.stringify(festivalStates(JSON.parse(readFileSync(new URL('../../backend/app/data/festivals.json', import.meta.url), 'utf8')).festivals)) + '\n');
