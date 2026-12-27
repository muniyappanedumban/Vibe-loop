import { test } from 'node:test'; import assert from 'node:assert/strict';
import { isOffer, isParts, partState, type Parts } from '../src/lib/payParts.ts';
const P = [{ n: 1, amount: 40, due: 1, paidAt: 1 }, { n: 2, amount: 30, due: 2 }, { n: 3, amount: 30, due: 3 }];
test('an offer must add up', () => { assert.ok(isOffer({ parts: P, total: 100, wait: 5 })); for (const x of [null, {}, { parts: P, total: 99, wait: 5 }, { parts: [P[0]], total: 40, wait: 5 }, { parts: [{ n: 1 }], total: 0 }]) assert.equal(isOffer(x), false); });
test('what each part is', () => {
  const x: Parts = { id: 'o', state: 'open', total: 100, paid: 40, left: 60, parts: P, next: { n: 2, amount: 30, due: 2, endsAt: 9 }, canStop: true }; assert.ok(isParts(x)); assert.equal(isParts({ ...x, state: 'x' }), false);
  assert.deepEqual(P.map(p => partState(p, x)), ['paid', 'next', 'later']); assert.equal(partState({ ...P[1], late: true }, x), 'late'); assert.equal(partState(P[1], { ...x, state: 'ended', next: null }), 'none');
});
