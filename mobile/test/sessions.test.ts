import test from 'node:test'; import assert from 'node:assert/strict';
import { dealSays, dealSteps, parsePaise, saysItIsPaid, type DealStatus } from '../src/lib/sessions';
const ALL: DealStatus[] = ['applied', 'accepted', 'rejected', 'withdrawn', 'delivered', 'fix', 'verified', 'paid'];
test('a partnership that isn’t over always has a next step for somebody, and only "paid" says paid', () => {
  for (const s of ALL) { const n = dealSteps(s, 'creator').length + dealSteps(s, 'business').length; assert.equal(n > 0, !['rejected', 'withdrawn', 'paid'].includes(s), s);
    for (const side of ['creator', 'business'] as const) { assert.ok(dealSays(s, side).length > 3); if (s !== 'paid') assert.doesNotMatch(dealSays(s, side), /^Paid/); } }
});
test('a typed price is whole paise or nothing', () => {
  assert.equal(parsePaise('₹1,499.50'), 149950); assert.equal(parsePaise('1'), 100); for (const x of ['0', '', '0.5', '12.345', '-5', 'abc', '999999']) assert.equal(parsePaise(x), null, x);
});
test('only a post that says it is paid can be handed in', () => {
  assert.equal(saysItIsPaid({ text: 'Loving this chai #ad!' }), true); assert.equal(saysItIsPaid({ text: 'x', tags: ['PaidPartnership'] }), true); assert.equal(saysItIsPaid({ text: 'nice #adventure' }), false);
});
