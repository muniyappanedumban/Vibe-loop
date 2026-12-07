// Admin Manager V2 (owner approved the preview, 7 Dec): every admin page has a V2 group, and the switch is OFF by default.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { V2_GROUP_OF, V2_GROUPS, v2GroupOf } from '../src/layoutV2Groups.ts';

const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
const pages = [...app.slice(app.indexOf('export const PAGES = ['), app.indexOf('\n];', app.indexOf('export const PAGES = ['))).matchAll(/^\s*\['([a-z0-9]+)',\s*'/gm)].map(m => m[1]);

test('every existing admin page has one of the six V2 groups', () => {
  assert.ok(pages.length > 150, 'PAGES list read');
  const missing = pages.filter(k => !V2_GROUP_OF[k]);
  assert.deepEqual(missing, [], 'pages with no V2 group');
  for (const k of pages) assert.ok((V2_GROUPS as readonly string[]).includes(v2GroupOf(k)), k);
});

test('the V2 layout is behind a strict switch that is OFF by default', () => {
  assert.match(app, /layers\.data\?\.layers\.base\?\.features\?\.adminLayoutV2 === true/);
});
