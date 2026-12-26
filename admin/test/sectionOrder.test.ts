import { test } from 'node:test'; import assert from 'node:assert/strict';
import { asBuilt, cleanOwn, inOrder, moved, newOwnId, numbered, ownProblem } from '../src/sectionOrder.ts';
const own = { title: { en: 'Mine' }, text: {} };
test('move, add and put back', () => {
  const o = inOrder(['a', 'b', 'c'], {}); assert.deepEqual(o, ['a', 'b', 'c']); const n = numbered(moved(o, 'c', -1), { a: { open: true } });
  assert.deepEqual(n, { a: { open: true, pos: 1 }, c: { pos: 2 }, b: { pos: 3 } }); assert.deepEqual(inOrder(['a', 'b', 'c'], n), ['a', 'c', 'b']);
  assert.deepEqual(moved(o, 'a', -1), o); assert.deepEqual(inOrder(['a', 'b'], { 'own-1': { own, pos: 1 }, a: { pos: 2 }, b: { pos: 3 } }), ['own-1', 'a', 'b']);
  assert.deepEqual(asBuilt({ ...n, 'own-1': { own, pos: 1 } }), { a: { open: true }, 'own-1': { own, pos: 99 } }); assert.equal(newOwnId(['own-1', 'own-3']), 'own-2');
});
test('own words: empty ones are not sent', () => {
  assert.match(ownProblem({ title: { en: ' ' }, text: {} })!, /title/); assert.match(ownProblem({ ...own, page: 'rules' })!, /button/); assert.equal(ownProblem(own), null);
  assert.deepEqual(cleanOwn({ title: { en: ' A ', ta: '' }, text: { en: '' }, button: { en: 'x' } }), { title: { en: 'A' }, text: {} });
});
test('the admin menu: another name, another place in both menus, and back', async () => {
  const { applyMenu, byTreeOrder, sectionOf, subOf } = await import('../src/adminSections.ts'), { part14 } = await import('../src/adminMenu14.ts');
  const pages: [string, string][] = [['ideas', 'Ideas'], ['push', 'Messages']]; const was = [sectionOf('ideas'), subOf('ideas'), part14('ideas')];
  applyMenu(pages, { names: { ideas: 'Wishes' }, after: { ideas: 'push' } });
  assert.equal(pages[0][1], 'Wishes'); assert.deepEqual([sectionOf('ideas'), subOf('ideas'), part14('ideas')], [sectionOf('push'), subOf('push'), part14('push')]);
  assert.deepEqual(['announcements', 'ideas', 'push'].sort(byTreeOrder), ['push', 'ideas', 'announcements']);
  applyMenu(pages, { names: {}, after: {} }); assert.equal(pages[0][1], 'Ideas'); assert.deepEqual([sectionOf('ideas'), subOf('ideas'), part14('ideas')], was);
});
