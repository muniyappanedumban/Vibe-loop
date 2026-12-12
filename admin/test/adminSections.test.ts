// Owner decision 34: every admin page sits in one of the 20 numbered sections; behind adminNav20, OFF by default.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SECTION_OF, SECTIONS, sectionOf } from '../src/adminSections.ts';

const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
const a = app.indexOf('export const PAGES = [');
const pages = [...app.slice(a, app.indexOf('\n];', a)).matchAll(/^\s*\['([a-z0-9]+)',\s*'/gm)].map(m => m[1]);

test('every admin page has a numbered section, and the sections run 01 to 20', () => {
  assert.ok(pages.length > 150);
  assert.deepEqual(pages.filter(k => !SECTION_OF[k]), []);
  assert.equal(SECTIONS.length, 20);
  SECTIONS.forEach((s, i) => assert.ok(s.startsWith(String(i + 1).padStart(2, '0') + ' '), s));
  assert.equal(sectionOf('nope'), 'Other');
});

test('the numbered sidebar is behind a strict switch, OFF by default', () => {
  assert.match(app, /features\?\.adminNav20 === true/);
});
