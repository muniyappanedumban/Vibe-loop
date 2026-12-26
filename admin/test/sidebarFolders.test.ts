// The sidebar is section > category > page. No open category may be a long list again, and the directions of Learn Route match what the menu draws.
import test from 'node:test';
import assert from 'node:assert/strict';
import { TREE } from '../src/adminSections.ts';
import { MENU20, hasFolders } from '../src/adminMenu14.ts';
import { asText } from '../src/wayfinder.ts';

test('a category holds at most 12 pages and never repeats the name of its section', () => {
  MENU20.parts.forEach((part, i) => { for (const [sub, keys] of TREE[i + 1]) { assert.ok(keys.split(' ').length <= 12, `${part} / ${sub}`); assert.notEqual(part.slice(3), sub); } });
});
test('only a section with more than one category has dropdowns inside it', () => {
  assert.equal(hasFolders(MENU20, '09 Analytics and reports'), false); assert.equal(hasFolders(MENU20, '03 Application management'), true);
  const page = { key: 'bi', name: 'Business', help: '', section: '09 Analytics and reports', sub: '', needs: null };
  assert.match(asText(page, 'x'), /\n2\. Press "Business"/); assert.match(asText({ ...page, sub: 'Payments' }, 'x'), /2\. Below it, open "Payments"\.\n3\. Press/);
});
