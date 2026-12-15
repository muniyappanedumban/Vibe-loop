import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isNow, nowWords } from '../src/lib/changeNow.ts';
const q = { planId: 'p', planName: 'Gold', amount: 5000, display: '₹50', days: 15 };
test('an odd answer shows no price; the words give the price, the days and the date rule', () => {
  assert.equal(isNow(q), true); for (const x of [null, {}, { ...q, amount: 0 }, { ...q, amount: 1.5 }, { ...q, days: 0 }]) assert.equal(isNow(x), false);
  assert.equal(nowWords(q), 'Or start Gold today: ₹50 covers the difference for the 15 days left. Your renewal date stays the same.');
  assert.match(nowWords({ ...q, days: 1 }), /the last day left/);
});
