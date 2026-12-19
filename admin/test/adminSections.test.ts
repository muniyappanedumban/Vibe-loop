// Owner decision 34 and the approved redesign (12 Dec): every admin page sits once, in a sub-section of one of the 20 numbered sections.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SECTION_OF, SECTIONS, SUB_OF, TREE, sectionOf, subsOf } from '../src/adminSections.ts';

const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
const a = app.indexOf('export const PAGES = [');
const pages = [...app.slice(a, app.indexOf('\n];', a)).matchAll(/^\s*\['([a-z0-9]+)',\s*'/gm)].map(m => m[1]);

test('every admin page has a numbered section, and the sections run 01 to 12', () => {
  assert.ok(pages.length > 150);
  assert.deepEqual(pages.filter(k => !SECTION_OF[k]), []);
  assert.equal(SECTIONS.length, 12);
  SECTIONS.forEach((s, i) => assert.ok(s.startsWith(String(i + 1).padStart(2, '0') + ' '), s));
  assert.equal(sectionOf('nope'), 'Other');
});

test('no section is empty, every page has a sub-section, and nothing in the tree is a page that does not exist', () => {
  for (let n = 1; n <= 12; n++) assert.ok(TREE[n].length && TREE[n].every(([sub, keys]) => sub && keys.trim()), 'section ' + n);
  assert.deepEqual(pages.filter(k => !SUB_OF[k]), []);
  assert.deepEqual(Object.keys(SECTION_OF).filter(k => !pages.includes(k)), []);
  assert.deepEqual(subsOf('10 Configuration'), ['Switches', 'Features and settings', 'Locations and languages', 'Websites', 'Keys and integrations']);
  assert.ok(subsOf('06 Finance').includes('Payments'));
});

test('the numbered sidebar is on unless an admin switched it off (a server that never saved the switch still shows it)', async () => {
  const { readFileSync } = await import('node:fs');
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /const n20 = layers\.data\?\.layers\.base\?\.features\?\.adminNav20 !== false;/);
  assert.doesNotMatch(app, /adminNav20 === true/);
});
