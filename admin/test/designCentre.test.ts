import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PARTS, backTo, lookChanges, looksIn, type Change } from '../src/designCentre.ts';
const c = (before: any, after: any, version = 1): Change => ({ version, by: 'a', at: 0, before, after });
test('23 parts, and each opens a page the admin has', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); const all = PARTS.flatMap(([, p]) => p);
  assert.equal(all.length, 23); assert.equal(new Set(all.map(p => p.name)).size, 23);
  for (const p of all) assert.ok(app.includes(`['${p.page.split('?')[0]}', '`), p.page);
});
test('only changes of the look are listed', () => assert.deepEqual(lookChanges([c({ features: { a: true } }, { features: {} }, 3), c({ motion: { a: 1, b: 2 } }, { motion: { b: 2, a: 1 } }, 2), c(null, { areas: { shop: false } }, 1)]).map(x => x.version), [1]));
test('one press back changes the look and nothing else', () => {
  const x = c({ theme: { a: 1 }, features: { f: false } }, { theme: { a: 2 }, areas: { shop: false }, features: { f: true } });
  assert.deepEqual(backTo({ theme: { a: 2 }, areas: { shop: false }, features: { f: true }, limits: { n: 5 } }, x), { theme: { a: 1 }, features: { f: true }, limits: { n: 5 } });
  assert.equal(backTo({ theme: { a: 1 } }, x), null);
});
test('a waiting change of the look is known', () => { assert.ok(looksIn([{ path: ['theme', 'social'] }])); assert.ok(!looksIn([{ path: ['fees'] }, { path: [] }])); });
