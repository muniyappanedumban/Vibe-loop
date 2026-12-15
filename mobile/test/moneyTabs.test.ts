import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { moneyTabs } from '../src/lib/moneyTabs.ts';
test('access and wallet are tabs only while switched on; an old link always has its own tab', () => {
  assert.deepEqual(moneyTabs(false, false, 'plan'), ['plan', 'payments', 'receipts']);
  assert.deepEqual(moneyTabs(true, true, 'plan'), ['plan', 'payments', 'receipts', 'access', 'wallet']);
  assert.deepEqual(moneyTabs(false, false, 'wallet'), ['plan', 'payments', 'receipts', 'wallet']);
});
test('all five screens are in the one page, and an empty payments list leads on to plans', () => {
  const f = (n: string) => readFileSync(new URL(`../src/screens/${n}.tsx`, import.meta.url), 'utf8');
  for (const [n, t] of [['MyPlan', 'plan'], ['Payments', 'payments'], ['MyReceipts', 'receipts'], ['MyAccess', 'access'], ['MyAccess', 'wallet']]) assert.ok(f(n).includes(`moneyPage('${t}',`), t);
  assert.match(f('Payments'), /navigate\('BackstagePass'\) : go\('plan'\)/);
  assert.equal((f('MyAccess').match(/wallet credits/gi) ?? []).length, 0);
});
