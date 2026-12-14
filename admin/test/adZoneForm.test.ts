import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { areaText, bodyOf, emptyZone, formOf, idFor, words, type ZoneRule } from '../src/adZoneForm.ts';
const z: ZoneRule = { id: 'z_kovai', name: 'Kovai', on: true, area: { strict: true, states: [], districts: ['TN:coimbatore'], pins: ['641001'], excludePins: ['641002'], excludeStates: [], excludeDistricts: [] },
  from: Date.parse('2026-12-20T00:00:00+05:30'), to: Date.parse('2026-12-26T00:00:00+05:30'), advertisers: ['adv_1'], products: [], placements: ['feed'], mode: 'free', dailyImpressions: 500, note: 'n', shownToday: 3 };
test('a zone opened and saved unchanged sends the same rules, also the places left out', () => {
  const f = formOf(z); assert.equal(f.from, '2026-12-20'); assert.equal(f.to, '2026-12-25');      // the last day as people read it
  const b = bodyOf(f) as Record<string, unknown>; const { id: _i, shownToday: _s, ...same } = z; assert.deepEqual(b, same);
});
test('what is wrong is said in words', () => {
  assert.match(String(bodyOf(emptyZone())), /name/); assert.match(String(bodyOf({ ...emptyZone(), name: 'Test' })), /state or a district/);
  assert.match(String(bodyOf({ ...emptyZone(), name: 'Test', pins: '641001, 12' })), /12 is not a PIN/);
  assert.match(String(bodyOf({ ...emptyZone(), name: 'Test', pins: '641001', from: '2026-12-21', to: '2026-12-20' })), /before/);
  assert.match(String(bodyOf({ ...emptyZone(), name: 'Test', pins: '641001', cap: '1.5' })), /whole number/);
  assert.equal((bodyOf({ ...emptyZone(), name: 'Test', pins: '641001' }) as { on: boolean }).on, false);
});
test('a new id fits the server and never replaces another zone', () => {
  for (const n of ['Chennai North', 'கோவை', 'A', '--']) assert.match(idFor(n, []), /^z_[a-z0-9][a-z0-9_-]{1,40}$/);
  assert.equal(idFor('Kovai', ['z_kovai', 'z_kovai-2']), 'z_kovai-3');
});
test('words and places', () => { assert.deepEqual(words('a, b;a\nc'), ['a', 'b', 'c']); assert.equal(areaText({ states: ['TN'], pins: ['641001'] }, new Map([['TN', 'Tamil Nadu']])), 'Tamil Nadu, 1 PIN code'); });
test('the cards are on the Ads pricing page', () => {
  const p = readFileSync(new URL('../src/pages/AdsPricing.tsx', import.meta.url), 'utf8'); assert.match(p, /<AdZoneRules \/>/); assert.match(p, /<AdInstalls \/>/);
});
