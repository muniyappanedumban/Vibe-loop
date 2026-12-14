import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ALL_KEYS, cls, enabledKeys } from '../src/motion/runtime.ts';
const css = readFileSync(new URL('../src/motion/motions.css', import.meta.url), 'utf8');
test('all 326 R72 + 43 R132 + 4 r132-ads owner-approved Ads Manager motions are in the catalogue, once each', () => {
  assert.equal(ALL_KEYS.length, 373); assert.equal(new Set(ALL_KEYS).size, 373);
  assert.equal(ALL_KEYS.filter(k => k.startsWith('ads.r72_ads_manager_web_')).length, 326);   // the R72 list is unchanged
  assert.equal(ALL_KEYS.filter(k => k.startsWith('ads.r132_ads_manager_web_')).length, 43);
});
test('every motion is OFF unless the server switches it on exactly', () => {
  const k = ALL_KEYS[0]; assert.match(k, /^ads\.r72_ads_manager_web_/);
  assert.deepEqual(enabledKeys(null), []); assert.deepEqual(enabledKeys({ motion: { places: { [k]: 'true' } } }), []);
  assert.deepEqual(enabledKeys({ motion: { places: { [k]: true, 'not.a.key': true } } }), [k]);
  assert.deepEqual(enabledKeys({ motion: { places: { [k]: true }, areas: { 'r72-ads-manager-web': false } } }), [], 'area off');
  assert.deepEqual(enabledKeys({ motion: { places: { [k]: true } }, theme: { social: { motion: { enabled: false } } } }), [], 'Theme Studio master off');
});
test('every rule only runs without reduced motion, and only behind its own class', () => {
  assert.match(css, /^\/\* GENERATED[^\n]*\n@media \(prefers-reduced-motion: no-preference\)\{/); assert.ok(css.trimEnd().endsWith('}'));
  assert.equal((css.match(/@media/g) ?? []).length, 1);
  for (const k of ALL_KEYS) assert.ok(css.includes(`html.${cls(k)}`), k);
});
test('a place switched off stops at once, whichever list it came from', async () => {
  const { applyMotion } = await import('../src/motion/runtime.ts'); const set = new Set<string>(['other']);
  const root = { classList: { add: (c: string) => { set.add(c); }, remove: (c: string) => { set.delete(c); }, [Symbol.iterator]: () => set[Symbol.iterator]() } } as any;
  const ks = enabledKeys({ motion: { places: Object.fromEntries(ALL_KEYS.map(k => [k, true])) } }); assert.ok(ks.some(k => k.startsWith('ads.r132')));
  applyMotion({ motion: { places: Object.fromEntries(ks.map(k => [k, true])) } }, root, {}); assert.equal(set.size, ks.length + 1);
  applyMotion({ motion: { places: {} } }, root, {}); assert.deepEqual([...set], ['other']);
});
