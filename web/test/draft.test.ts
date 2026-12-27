import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { autosaveOn, draftKey, dropDrafts, findDraft, keepDraft } from '../src/draftModel.ts';
const store = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, removeItem: (k: string) => { m.delete(k); }, key: (i: number) => [...m.keys()][i] ?? null, get length() { return m.size; } }; };
const fresh = { name: '', budget: '500', placements: ['feed'], extra: { pins: '' } }, base = JSON.stringify(fresh), K = draftKey('a1');
test('a changed form is kept and offered; an untouched one is not', () => {
  const s = store(); keepDraft(s, K, base, fresh, 1); assert.equal(s.length, 0);
  keepDraft(s, K, base, { ...fresh, name: 'Buns' }, 5); assert.deepEqual(findDraft(s, K, fresh, 6, false), { at: 5, d: { ...fresh, name: 'Buns' } });
  keepDraft(s, K, base, fresh, 7); assert.equal(findDraft(s, K, fresh, 8, false), null);      // put back as it was: nothing left to offer
});
test('old drafts, and edits of a campaign that changed since, are never offered', () => {
  const s = store(); keepDraft(s, K, base, { ...fresh, name: 'x' }, 0); assert.equal(findDraft(s, K, fresh, 8 * 864e5, false), null); assert.equal(s.length, 0);
  keepDraft(s, K, base, { ...fresh, name: 'x' }, 0); assert.equal(findDraft(s, K, { ...fresh, budget: '900' }, 1, true), null); assert.equal(s.length, 0);
});
test('only fields of the same kind come back; broken data is ignored', () => {
  const s = store(); s.setItem(K, JSON.stringify({ at: 0, base, d: { name: 5, budget: '700', placements: 'feed', evil: 1 } }));
  assert.deepEqual(findDraft(s, K, fresh, 1, false)!.d, { ...fresh, budget: '700' }); s.setItem(K, '{'); assert.equal(findDraft(s, K, fresh, 1, false), null);
});
test('signing out drops every draft and nothing else', () => { const s = store(); s.setItem(K, 'x'); s.setItem(draftKey('a2', 'c1'), 'x'); s.setItem('adworks.look', 'y'); dropDrafts(s); assert.deepEqual([s.length, s.getItem('adworks.look')], [1, 'y']);
  assert.match(readFileSync(new URL('../src/workspace.tsx', import.meta.url), 'utf8'), /const signOut = \(\) => \{ dropDrafts\(localStorage\);/); });
test('strictly off unless switched on', () => { assert.equal(autosaveOn({ 'adworks.autosave': 'true' }), false); assert.equal(autosaveOn({ 'adworks.autosave': true }), true); });

test('every long form keeps its text and forgets it once sent; tax numbers, addresses and lead notes are never kept', () => {
  const src = (f: string) => readFileSync(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8'), n = (f: string, re: RegExp) => (src(f).match(re) ?? []).length;
  for (const [f, forms] of [['extra', 1], ['support', 2], ['portal', 1], ['reach', 1], ['pages', 2]] as const)
    assert.deepEqual([n(f, /= useKept\(/g), n(f, /\bsent\(\);/g), n(f, /\{kept\}/g)], [forms, forms, forms], f);
  assert.ok(!/useKept/.test(src('leadTools')) && !/useKept/.test(src('pages').slice(src('pages').indexOf('EMPTY_ADV'), src('pages').indexOf('function Refunds')).split('function CreativeForm')[0]));
  assert.match(src('workspace'), /Keeping\.Provider value=\{autosaveOn\(cfg\.data\?\.features\) \?/);
});
