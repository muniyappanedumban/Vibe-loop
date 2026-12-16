import test from 'node:test'; import assert from 'node:assert/strict';
import { ideaOf, placeOf } from '../src/lib/rajiFolders.ts';
test('what a draft starts from: the last day and the words, never an account or phone number', () => {
  const s = ideaOf({ kind: 'School fee', due: '2026-12-22', amount: 120000, text: 'Green School\nAccount 1234 5678 9012\nCall 98765-43210\nAnnual day on 22 December' });
  assert.match(s, /^School fee\. Last day: 22 December 2026\. Green School/); assert.ok(!/5678|43210/.test(s)); assert.match(s, /Annual day on 22 December$/);
  assert.equal(ideaOf({ kind: null, due: null, amount: null, text: '' }), ''); assert.ok(ideaOf({ kind: null, due: null, amount: null, text: 'word '.repeat(400) }).length <= 401);
});
test('everything opens where it lives', () => {
  assert.deepEqual(placeOf({ kind: 'chat', id: 'c1', title: '' }), { to: 'RjiAi', params: { cid: 'c1' } }); assert.equal(placeOf({ kind: 'draft', id: 'd', title: '', type: 'film' })!.to, 'StudioEditor');
  assert.equal(placeOf({ kind: 'draft', id: 'd', title: '', type: 'thought' })!.params.params.mode, 'thought'); assert.equal(placeOf({ kind: 'file', id: 'f', title: '' }), null);
});
