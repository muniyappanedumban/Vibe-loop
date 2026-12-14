// Audit 5C tab editor (features.tabEditor, OFF): reorder and hide optional Glow tabs; Home, Create and Me can never go.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { arrange, move, toggleHidden, tabEditorOn, LOCKED } from '../src/lib/tabOrder';
const N = ['Home', 'Explore', 'Create', 'Motion', 'Profile'];
test('switch OFF (default, missing, truthy non-true): the tabs are exactly as today, whatever is saved', () => {
  const saved = { order: ['Profile', 'Motion'], hidden: ['Explore'] };
  for (const f of [{}, null, { tabEditor: 'true' }, { tabEditor: 1 }]) { assert.equal(tabEditorOn(f as any), false); assert.deepEqual(arrange(N, saved, tabEditorOn(f as any)), N); }
});
test('switch ON: the saved order and hides apply; new tabs go to the end; locked tabs are never hidden', () => {
  assert.deepEqual(arrange(N, { order: ['Motion', 'Home'], hidden: ['Explore'] }, true), ['Motion', 'Home', 'Create', 'Profile']);
  assert.deepEqual(arrange([...N, 'Live'], { order: ['Motion'], hidden: [] }, true), ['Motion', 'Home', 'Explore', 'Create', 'Profile', 'Live']);
  assert.deepEqual(arrange(N, { order: [], hidden: ['Home', 'Create', 'Profile'] }, true), N);
  for (const n of ['Home', 'Create', 'Profile', 'Me', 'Today']) { assert.ok(LOCKED.has(n)); assert.deepEqual(toggleHidden({ order: [], hidden: [] }, n).hidden, []); }
});
test('move swaps neighbours and stops at the ends', () => {
  const p0 = { order: [], hidden: [] };
  assert.deepEqual(move(N, p0, 'Motion', -1).order, ['Home', 'Explore', 'Motion', 'Create', 'Profile']);
  assert.deepEqual(move(N, p0, 'Home', -1), p0); assert.deepEqual(move(N, p0, 'Profile', 1), p0);
});
test('the tab bar uses the rules in both looks and keeps the focused tab by key', () => {
  const s = readFileSync(new URL('../src/navigation/TabBar.tsx', import.meta.url), 'utf8');
  assert.match(s, /arrange\(state\.routes\.map\(r => r\.name\), prefs, editOn\)/); assert.doesNotMatch(s, /state\.routes\.map\(\(r, i\)/);
  assert.equal((s.match(/state\.routes\[state\.index\]\?\.key === r\.key/g) ?? []).length, 4);   // today's two bars + the design bar (R110) + the Skyline bar (R190, same rule)
});
