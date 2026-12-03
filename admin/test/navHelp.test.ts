// R94 evidence (audit C rows 22 and 24): the admin left nav has exactly the 20 spec groups, every page in the app's page list sits in one
// of them (none falls to "Other"), and every page has contextual help text. Red if a group is renamed/dropped or a new page ships without both.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { NAV_GROUPS, NAV_GROUP, HELP } from '../src/nav.ts';

const app = readFileSync('src/App.tsx', 'utf8');
const pageList = app.slice(app.indexOf('export const PAGES = ['), app.indexOf('];', app.indexOf('export const PAGES = [')));
const slugs = [...pageList.matchAll(/\['([a-z0-9-]+)',/g)].map(m => m[1]);

test('20 groups, as the spec lists them', () => {
  assert.equal(NAV_GROUPS.length, 20);
  assert.equal(NAV_GROUPS[0], 'Overview'); assert.equal(NAV_GROUPS[19], 'Admin Academy');
  assert.equal(new Set(NAV_GROUPS).size, 20);
});
test('every page is in a group', () => {
  assert.ok(slugs.length > 50, `found ${slugs.length} pages`);
  const loose = slugs.filter(s => !NAV_GROUP[s]);
  assert.deepEqual(loose, [], `pages that would show under Other: ${loose.join(', ')}`);
  for (const s of slugs) assert.ok((NAV_GROUPS as readonly string[]).includes(NAV_GROUP[s]), `${s} → unknown group ${NAV_GROUP[s]}`);
});
test('every page has help text', () => {
  const missing = slugs.filter(s => !(HELP[s] && HELP[s].trim().length >= 10));
  assert.deepEqual(missing, [], `pages without contextual help: ${missing.join(', ')}`);
});
