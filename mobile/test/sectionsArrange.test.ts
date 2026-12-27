import { test } from 'node:test'; import assert from 'node:assert/strict';
import { arranged } from '../src/lib/sectionsArrange';
const list = ['Head', 'a', 'b', 'btn', 'c', 'foot'], at = (x: string) => (/^[abc]$/.test(x) ? x : null), go = (cfg: any) => arranged(list, at, cfg, id => id), own = { title: { en: 'Mine' }, text: {} };
test('as built without a place, moved among their own places, what stands between stays', () => {
  assert.equal(go(undefined), list); assert.equal(go({ a: { shown: false } }), list);
  assert.deepEqual(go({ a: { pos: 3 }, b: { pos: 1 }, c: { pos: 2 } }), ['Head', 'b', 'c', 'btn', 'a', 'foot']);
});
test('own sections: first, between, last; a hidden one is not drawn; nothing is ever lost', () => {
  assert.deepEqual(go({ 'own-1': { pos: 1, own }, a: { pos: 2 }, b: { pos: 3 }, c: { pos: 4 } }), ['Head', 'own-1', 'a', 'btn', 'b', 'c', 'foot']);
  assert.deepEqual(go({ 'own-1': { pos: 99, own }, 'own-2': { pos: 98, own, shown: false } }), ['Head', 'a', 'b', 'btn', 'c', 'own-1', 'foot']);
});
