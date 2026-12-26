import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { firstPick, importedSay, numbers, type Utr } from '../src/utrModel.ts';
const u = (x: Partial<Utr> = {}): Utr => ({ orderId: 'ord_1', utr: '333333333333', amount: 100, kind: 'tip', at: 1, ...x });
const before = [{ utr: '111111111111' }, { utr: '222222222222' }];

test('every number a payer sent can be the one that was found, the newest first; the bank\'s own is chosen', () => {
  assert.deepEqual(numbers(u()), ['333333333333']); assert.deepEqual(numbers(u({ before })), ['333333333333', '222222222222', '111111111111']);
  assert.equal(firstPick(u({ before })), '333333333333'); assert.equal(firstPick(u({ before, inBank: '111111111111' })), '111111111111'); assert.equal(firstPick(u({ before, inBank: '999999999999' })), '333333333333', 'never a number the payer did not send');
});
test('one line says what a bank statement led to, also what was turned down before', () => {
  const r = { rows: 9, matched: ['a', 'b'], amountDifferent: 0, duplicates: 0, noOrder: 0, alreadyPaid: 0 };
  assert.equal(importedSay(r), '9 credits: 2 paid.'); assert.equal(importedSay({ ...r, foundLater: 1, noOrder: 3 }), '9 credits: 2 paid, 1 turned down before and now in the bank: look again below, 3 without a payment here.');
});
test('the page sends the number staff chose, and asks once more before it completes one that was turned down', () => {
  const page = readFileSync(new URL('../src/pages/PayWays.tsx', import.meta.url), 'utf8');
  assert.match(page, /utr-checks\?state=refused/); assert.match(page, /\.\.\.\(utr \? \{ utr \} : \{\}\)/); assert.match(page, /past && !await sure\(/);
});
