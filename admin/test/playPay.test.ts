import { test } from 'node:test';
import assert from 'node:assert/strict';
import { filled, periodName, planName, wrong } from '../src/playPay.ts';

test('what is typed for Google Play', () => {
  assert.equal(wrong({ a: { product: '', base: '' }, b: { product: 'backstage', base: 'monthly' } }), '');
  assert.match(wrong({ a: { product: 'backstage', base: '' } }), /both/); assert.match(wrong({ a: { product: 'Back Stage', base: 'm' } }), /small letters/);
  assert.match(wrong({ a: { product: 'x', base: 'm' }, b: { product: ' x', base: 'm' } }), /same/);
  assert.deepEqual(filled({ a: { product: ' x ', base: 'm' }, b: { product: '', base: '' } }), { a: { product: 'x', base: 'm' } });
});
test('names', () => { assert.equal(periodName('15d'), 'every 15 days'); assert.equal(planName({ item: 'rji:plus:month', name: 'RAJI Plus', period: 'month', amount: 1, on: true }), 'RAJI Plus, monthly (RAJI)'); });
