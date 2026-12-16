import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('pages shared by Glow and Hush wear the colours of the side they were opened from', () => {
  const app = read('App.tsx');
  for (const c of ['Accounts', 'LanguageRegion', 'FollowRequests']) assert.ok(app.includes(`bySide(${c})`), c);
  const s = read('src/theme/openSide.tsx');
  assert.match(s, /module === 'chat' \? 'hush'/); assert.match(s, /SkySide\.Provider value=\{side\}/);
});
