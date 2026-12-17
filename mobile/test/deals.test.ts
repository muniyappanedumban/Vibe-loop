import test from 'node:test'; import assert from 'node:assert/strict';
import { dealSays, dealSteps, findQuery, joinPage, offerSlip, saysItIsPaid, stepsNow, type DealStatus } from '../src/lib/deals';
const ALL: DealStatus[] = ['applied', 'accepted', 'rejected', 'withdrawn', 'delivered', 'fix', 'verified', 'paid'];
test('a partnership that isn’t over always has a next step for somebody, and only "paid" says paid', () => {
  for (const s of ALL) { const n = dealSteps(s, 'creator').length + dealSteps(s, 'business').length; assert.equal(n > 0, !['rejected', 'withdrawn', 'paid'].includes(s), s);
    for (const side of ['creator', 'business'] as const) { assert.ok(dealSays(s, side).length > 3); if (s !== 'paid') assert.doesNotMatch(dealSays(s, side), /^Paid/); } }
});
test('only a post that says it is paid can be handed in', () => {
  assert.equal(saysItIsPaid({ text: 'Loving this chai #ad!' }), true); assert.equal(saysItIsPaid({ text: 'x', tags: ['PaidPartnership'] }), true); assert.equal(saysItIsPaid({ text: 'nice #adventure' }), false);
});
test('with the campaigns on only the server’s `can` draws a button; without it everything stays as it was', () => {
  assert.deepEqual(stepsNow({ status: 'applied' }, 'business'), ['accept', 'reject']); assert.deepEqual(stepsNow({ status: 'applied', can: [] }, 'business'), []);
  assert.deepEqual(stepsNow({ status: 'applied', can: ['offer', 'reject', 'made-up'] }, 'business'), ['reject']);
  assert.ok(dealSays('invited', 'creator').length > 3 && !dealSteps('invited', 'creator').length);
});
test('an offer needs an amount, words and a day to come', () => {
  assert.equal(offerSlip(250000, 'Two photos', 200, 100), null); assert.equal(offerSlip(null, 'Two photos', 200, 100), 'amount'); assert.equal(offerSlip(0, 'Two photos', 200, 100), 'amount');
  assert.equal(offerSlip(5, ' a ', 200, 100), 'what'); assert.equal(offerSlip(5, 'Two photos', NaN, 100), 'day'); assert.equal(offerSlip(5, 'Two photos', 100, 100), 'day');
});
test('a second page never shows a campaign twice, and empty filters are not sent', () => {
  assert.deepEqual(joinPage([{ id: 'a' }, { id: 'b' }], [{ id: 'b' }, { id: 'c' }]).map(x => x.id), ['a', 'b', 'c']);
  assert.equal(findQuery({ q: ' ', lang: null, after: undefined }), ''); assert.equal(findQuery({ q: 'chai & tea', lang: 'ta' }), '?q=chai%20%26%20tea&lang=ta');
});
