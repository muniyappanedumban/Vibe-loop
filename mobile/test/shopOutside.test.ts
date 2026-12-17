import test from 'node:test';
import assert from 'node:assert/strict';
import { ownFits, spanText, spots } from '../src/shop/rules';
const t = (_: string, en: string) => en;
test('how long it takes is said in plain words, whichever end comes first', () => {
  assert.equal(spanText({ from: 10, to: 14 }, t), '10 to 14 minutes'); assert.equal(spanText({ from: 14, to: 10 }, t), '10 to 14 minutes');
  assert.equal(spanText({ from: 1, to: 1 }, t), '1 minute'); assert.equal(spanText({ from: 1, to: 1, unit: 'day' }, t), '1 day'); assert.equal(spanText({ from: 2, to: 4, unit: 'day' }, t), '2 to 4 days');
});
test('an order of our own app is found by what it was, number or app', () => {
  const o = { text: '2 biryani', ref: 'DF-1', name: 'Lunchbox' };
  for (const q of ['', ' BIRYANI ', 'df-1', 'lunchbox']) assert.ok(ownFits(o, q), q);
  assert.ok(!ownFits(o, 'milk')); assert.ok(!ownFits({ ...o, text: null }, 'biryani'));
});
test('drivers on one spot are one mark with a number', () => { assert.deepEqual(spots([{ lat: 1, lng: 2 }, { lat: 1, lng: 2 }, { lat: 1, lng: 3 }]), [{ lat: 1, lng: 2, n: 2 }, { lat: 1, lng: 3, n: 1 }]); });
