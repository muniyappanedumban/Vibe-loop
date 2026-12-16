import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(new URL(`../src/pages/${f}.tsx`, import.meta.url), 'utf8');
test('our team: says that no salary is paid, tells about admin rights that stay, and asks why', () => {
  const s = read('TeamDesk');
  for (const w of ['No salary is paid here', 'Their admin rights are still on', '#/roles', 'stillHasAdminRights', 'This is yours: somebody else answers']) assert.ok(s.includes(w), w);
  assert.ok(!/\b(rank|score|leaderboard)\b/i.test(s.replace('No ranking of people, on purpose', '')));
});
test('brand figures: a file is checked before it is written, and a missing number is a dash', () => {
  const s = read('BrandFigures'); assert.ok(s.includes('check: true') && s.includes('check: false') && s.includes("'–'") && s.includes('null : /') === false);
  assert.ok(s.indexOf('check: true') < s.indexOf('check: false'));
});
