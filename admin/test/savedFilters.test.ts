import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { addSaved, activeCount, chosen, sameSet, type Choice } from '../src/savedFilters';

test('saves only filters that are on, newest first, same name replaced', () => {
  let l = addSaved([], 'New TN', { state: 'TN', status: '' });
  assert.deepEqual(l, [{ name: 'New TN', f: { state: 'TN' } }]);
  l = addSaved(l, 'new tn', { state: 'KA' });
  assert.equal(l.length, 1); assert.equal(l[0].f.state, 'KA');
});
test('no name or no filters: nothing saved', () => {
  assert.deepEqual(addSaved([], '  ', { a: '1' }), []);
  assert.deepEqual(addSaved([], 'x', { a: '' }), []);
  assert.equal(activeCount({ a: '1', b: '' }), 1);
});
test('a filter counts when something is chosen that is not the normal choice', () => {
  const no = () => {}; const f: Record<string, Choice> = { state: ['open', no, 'open'], days: ['7', no, '30'], source: ['', no], kind: ['spam', no] };
  assert.deepEqual(chosen(f), { days: '7', kind: 'spam' });
  assert.ok(sameSet({ days: '7', kind: 'spam' }, chosen(f))); assert.ok(!sameSet({ days: '7' }, chosen(f)) && !sameSet({ days: '7', kind: 'x' }, chosen(f)));
});
test('every list with two or more choices has the bar, each under its own name, and none keeps what was typed to find a person', () => {
  const src = new URL('../src/', import.meta.url), all = ['App.tsx', ...readdirSync(new URL('pages/', src)).filter(f => f.endsWith('.tsx')).map(f => 'pages/' + f)].map(f => [f, readFileSync(new URL(f, src), 'utf8')] as const);
  const bars = all.flatMap(([f, s]) => [...s.matchAll(/<SavedFilterBar table=(\S+) f=\{(.*) \/>/g)].map(m => [f, m[1], m[2]] as const)); assert.equal(bars.length, 21);
  assert.equal(new Set(bars.map(b => b[1])).size, bars.length, 'one name each');
  for (const [f, , given] of bars) assert.doesNotMatch(given, /setTyped|setWho|setFind\b(?!\(v\); \}\])/, f);
});
