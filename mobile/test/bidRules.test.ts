import test from 'node:test';
import assert from 'node:assert/strict';
import { bidSay, clockLeft, keepsBuy, limitOf, partLeft, type Bid } from '../src/shop/bidRules';
const b = (x: Partial<Bid> = {}): Bid => ({ open: true, now: 0, state: 'open', from: 100, until: 1100, start: 10000, step: 1000, price: null, next: 10000, people: 0, mine: 'none', most: null, payBy: null, seller: false, moreS: 15, again: 10, ...x });
test('what a person is told', () => {
  assert.equal(bidSay(b(), 50), 'soon'); assert.equal(bidSay(b(), 200), 'join'); assert.equal(bidSay(b({ mine: 'first' }), 200), 'first'); assert.equal(bidSay(b({ mine: 'out' }), 200), 'out'); assert.equal(bidSay(b(), 1100), 'over');
  assert.equal(bidSay(b({ state: 'won', mine: 'first' }), 2000), 'yours'); assert.equal(bidSay(b({ state: 'won', mine: 'out' }), 2000), 'other'); assert.equal(bidSay(b({ state: 'sold', mine: 'first' }), 2000), 'mine'); assert.equal(bidSay(b({ state: 'unsold' }), 2000), 'none');
});
test('the usual price makes room only while the thing is kept', () => {
  assert.equal(keepsBuy(null, 200), false); assert.equal(keepsBuy(b(), 50), false); assert.equal(keepsBuy(b(), 200), true); assert.equal(keepsBuy(b({ state: 'won', mine: 'first' }), 2000), false); assert.equal(keepsBuy(b({ state: 'won', mine: 'out' }), 2000), true); assert.equal(keepsBuy(b({ state: 'unpaid' }), 2000), false);
});
test('a limit is whole rupees and not under the next bid', () => {
  assert.equal(limitOf('1,200', 10000), 120000); assert.equal(limitOf('99', 10000), null); assert.equal(limitOf('100', 10000), 10000); assert.equal(limitOf('100.5', 100), null); assert.equal(limitOf('', 100), null); assert.equal(limitOf('99999999', 100), null);
});
test('the ring and the clock', () => { assert.equal(partLeft(b(), 600), 0.5); assert.equal(partLeft(b(), 5000), 0); assert.equal(clockLeft(14_200), '0:15'); assert.equal(clockLeft(3_725_000), '1:02:05'); assert.equal(clockLeft(-5), '0:00'); });
