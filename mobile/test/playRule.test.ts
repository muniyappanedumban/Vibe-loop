// Google Play payment (playBilling, OFF): what is sold, how a plan paid there stands, and that nothing of it is in any other build.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { onSale, periodWords, standing, toTell } from '../src/lib/playRule.ts';
import { canCancel, canResume, offer, says, type Sub } from '../src/lib/myPlan.ts';

const items = [{ item: 'plan:p1', name: 'Backstage', product: 'backstage', base: 'monthly' }, { item: 'rji:plus:month', name: 'RAJI Plus', product: 'raji_plus', base: 'monthly' }];
test('sold only when our server and Google both have it, at Google’s price in rupees', () => {
  const price = { product: 'backstage', base: 'monthly', price: '₹99.00', period: 'P1M', currency: 'INR' };
  assert.deepEqual(onSale(items, [price], 'plan').map(x => [x.item, x.price]), [['plan:p1', '₹99.00']]);
  assert.deepEqual(onSale(items, [price], 'rji'), []); assert.deepEqual(onSale(items, [{ ...price, base: 'yearly' }], 'plan'), []); assert.deepEqual(onSale(items, [{ ...price, currency: 'USD' }], 'plan'), []);
});
test('Google’s periods', () => { assert.deepEqual(periodWords('P1M'), { n: 1, unit: 'month' }); assert.deepEqual(periodWords('P4W'), { n: 4, unit: 'week' }); assert.equal(periodWords('P1Y3M'), null); assert.equal(periodWords(''), null); });
test('each purchase is told once', () => { assert.deepEqual(toTell([{ token: 'a', products: [], waiting: false }, { token: 'a', products: [], waiting: false }, { token: 'b', products: [], waiting: true }], new Set(['b'])), ['a']); });
test('how it stands', () => { assert.deepEqual([['pending', false], ['hold', true], ['paused', true], ['grace', true], ['active', true], ['cancelled', false]].map(([state, renewsItself]) => standing({ state, renewsItself } as any)), ['waiting', 'hold', 'hold', 'grace', 'renews', 'ends']); });
test('My plan: nothing here pays, stops or takes back a plan that Google renews', () => {
  const s = { id: 's', planId: 'p1', planName: 'Backstage', period: 'month', status: 'active', renewsAt: Date.UTC(2027, 0, 25), cancelAtPeriodEnd: false, graceUntil: null, pendingPlan: null, via: 'play', renewsItself: true } as unknown as Sub;
  assert.equal(canCancel(s), false); assert.equal(canResume({ ...s, cancelAtPeriodEnd: true }), false); assert.equal(offer(s, true, Date.now()), null);
  assert.match(says(s).line, /It renews it|app store/); assert.doesNotMatch(says(s).line, /Nothing is taken by itself/); assert.match(says({ ...s, cancelAtPeriodEnd: true }).line, /ends/);
});
test('only the build for the Play Store asks for Google’s part', () => { const t = readFileSync(new URL('../src/lib/playBilling.ts', import.meta.url), 'utf8'); assert.match(t, /EXPO_PUBLIC_STORE === 'play' \? requireOptionalNativeModule/); });
