import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deliveryOn, deliveryRows } from '../src/deliveryModel.ts';
const t = { won: 1200, outranked: 300, freqCapped: 0, pacedOut: 5, belowFloor: 0 };
test('shown only while features.adsDelivery is exactly true', () => { for (const f of [null, undefined, {}, { adsDelivery: 'true' }, { adsDelivery: 1 }]) assert.equal(deliveryOn(f as never), false); assert.equal(deliveryOn({ adsDelivery: true }), true); });
test('real numbers; no win rate is made up when there was no auction', () => {
  const r = deliveryRows({ totals: t, auctions: 1505, winRate: 0.797, tips: [], note: '' }); assert.deepEqual(r.slice(0, 2), [{ label: 'Auctions entered', value: '1,505', note: 'won 79.7%' }, { label: 'Won', value: '1,200' }]); assert.equal(r.length, 6);
  assert.deepEqual(deliveryRows({ totals: null, auctions: null, winRate: null, tips: ['Too few'], note: '' }), []);
  assert.equal(deliveryRows({ totals: { ...t, won: 0 }, auctions: 0, winRate: null, tips: [], note: '' })[0].note, undefined);
});
