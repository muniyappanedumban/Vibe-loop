// All of LoopVib (features.allPages, OFF): every page of the Me rows stands in one part or under "More", once; nothing that is closed is offered.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AREAS, areasOf, ringSpot } from '../src/engines/pageRules.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const ME = src('src/screens/MeSections.tsx'), all = [...ME.slice(ME.indexOf('DEFAULT_SECTIONS'), ME.indexOf('export function useMeSections')).matchAll(/route: '(\w+)'/g)].map(m => ({ route: m[1]!, label: m[1]! }));
test('each page once, in one part or under More; no page is lost', () => {
  const { areas, rest } = areasOf(all), got = [...areas.flatMap(a => a.rows), ...rest].map(r => r.route);
  assert.equal(new Set(got).size, got.length); assert.deepEqual([...got].sort(), [...new Set(all.map(r => r.route))].sort()); assert.ok(all.length > 80);
  for (const a of AREAS) for (const r of all) if (a.has.test(r.route)) assert.equal(AREAS.filter(b => b.has.test(r.route)).length, 1, `${r.route} is in two parts`);
  assert.equal(areas.length, 10); assert.ok(rest.length < 40, String(rest.length));
});
test('a part with nothing open is not on the ring; the middle opens the first page that is open', () => {
  const { areas } = areasOf(all.filter(r => !/^(Shop|HomeServices|WorthIt|CartHere|VibeMarket|OneTap|TravelHome)/.test(r.route)));
  assert.ok(!areas.some(a => a.key === 'shop')); assert.equal(areas.find(a => a.key === 'go')!.home.route, 'LiftGo'); assert.deepEqual(areasOf([]), { areas: [], rest: [] });
});
test('ten buttons of 50 on the smallest ring do not touch', () => {
  const size = 320 - 32; for (let n = 2; n <= 10; n++) for (let i = 0; i < n; i++) { const p = ringSpot(i, n), q = ringSpot((i + 1) % n, n); assert.ok(Math.hypot(p.x - q.x, p.y - q.y) / 100 * size >= 52, `${n}`); assert.ok(p.x / 100 * size - 25 >= 0 && p.x / 100 * size + 25 <= size); }
});
test('white words read on every colour', () => {
  for (const { key, tint } of AREAS) { const [r, g, b] = [1, 3, 5].map(i => parseInt(tint.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); assert.ok(1.05 / (0.2126 * r! + 0.7152 * g! + 0.0722 * b! + 0.05) >= 4.49, key); }
});
test('wired: behind its switch, no list of its own', () => {
  assert.match(src('App.tsx'), /AllPages: needs\('allPages', AllPages\)/); assert.match(src('src/components/MenuHost.tsx'), /\.allPages === true/);
  const p = src('src/engines/AllPages.tsx'); assert.match(p, /useMeSections\('social', navigation\)/); assert.match(p, /SETTINGS_INDEX/); assert.doesNotMatch(p, /AsyncStorage|call\(/);
});
