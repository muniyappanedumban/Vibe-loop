import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { test } from 'node:test';
import { ADS_GROUPS, COMING } from '../src/adsGroups.ts';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('every ad switch on Reach control exists on the server once, or is on the list of parts being built', () => {
  const lines = JSON.parse(read('../../backend/app/data/switch_lines.json')), reg = read('../../backend/app/feature_registry.py') + read('../../backend/app/config_resolver.py'), keys = ADS_GROUPS.flatMap(g => g.keys);
  const has = (k: string) => k in lines || reg.includes(`"${k}"`) || reg.includes(`"${k.split('.').pop()}"`);
  assert.deepEqual(keys.filter((k, i) => keys.indexOf(k) !== i), []); assert.deepEqual(keys.filter(k => !has(k) && !COMING.includes(k)), []); assert.deepEqual(COMING.filter(has), [], 'built now: take it out of COMING');
});
test('every page a group points to is a page of the panel', () => {
  const pages = new Set(JSON.parse(read('../../backend/app/data/admin_pages.json')).pages.map((p: { key: string }) => p.key)); assert.deepEqual(ADS_GROUPS.flatMap(g => g.pages.map(p => p[0])).filter(k => !pages.has(k)), []);
});
test('the rules of the ad place in Handy answers are in the list, and the switch rows of a page ask again together', () => {
  assert.ok(ADS_GROUPS.find(g => g.id === 'prices')!.keys.includes('handyAds')); const s = read('../src/TurnOn.tsx');
  assert.match(s, /addEventListener\(FLIPPED, f\); return \(\) => removeEventListener\(FLIPPED, f\)/); assert.match(s, /reload=\{\(\) => dispatchEvent\(new Event\(FLIPPED\)\)\}/);
});
