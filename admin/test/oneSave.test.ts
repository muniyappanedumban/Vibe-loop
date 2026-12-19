import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { careful, noted, SAVED } from '../src/noted.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('an ordinary setting asks nothing; its note is honest and long enough for the server', async () => {
  assert.equal(SAVED, 'Saved successfully.');
  const n = await noted('Change: Home.\nWhy? (5 characters or more; kept in the activity record)'); assert.equal(n, 'Changed in the admin, no reason typed: Change: Home.');
  assert.ok((await noted('x'.repeat(900))).length <= 300); assert.ok((await noted('')).trim().length >= 10);
});
test('money, keys and staff rights still ask', () => {
  for (const k of ['payments', 'pay_shop_order', 'joinFee Joining fee', 'shopPlans', '/admin/shop/desks/fees', 'staffRoles', 'apiKeys']) assert.ok(careful(k), k);
  for (const k of ['videosClean', 'homeLayout', 'display', 'playerEverywhere', 'monkey']) assert.ok(!careful(k), k);
});
test('one Save: the review is left for money only', () => {
  assert.match(src('pages/ReviewSave.tsx'), /!!careful &&/); const a = src('App.tsx');
  assert.equal((a.match(/<SaveBar careful /g) ?? []).length, 5); assert.doesNotMatch(a, /Confirm and save|Review and save/); assert.match(a, /onClick=\{e\.save\}>Save</);
});
test('closing a whole part or website still asks', () => {
  assert.match(src('pages/MainSwitches.tsx'), /!on && !await sure\(/); assert.match(src('pages/WebProperties.tsx'), /body\.enabled === false \? ask\(/);
});
