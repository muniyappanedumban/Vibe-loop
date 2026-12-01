import { test } from 'node:test';
import assert from 'node:assert/strict';
import { feeText, quoteBody, shownRange } from '../src/quote.ts';
test('no request until the form can be priced', () => {
  const d = { pricing: 'cpm', placements: [] as string[] };
  assert.equal(quoteBody(d, NaN, null, 1, 2), null); assert.equal(quoteBody(d, 50, null, 1, 2), null); assert.equal(quoteBody(d, 50000, null, null, 2), null);
  assert.deepEqual(quoteBody(d, 50000, 10000, 1, 2), { pricing: 'cpm', budget: 50000, dailyCap: 10000, startAt: 1, endAt: 2, placements: ['feed'] });
  assert.equal(quoteBody({ pricing: 'fixed', placements: ['explore'] }, 50000, null, 1, 2)!.pricing, 'fixed');
});
test('estimates and fees read plainly, never invented', () => {
  assert.equal(shownRange({ estImpressions: { min: 18000, max: 30000 } } as never), '18,000–30,000'); assert.equal(shownRange({} as never), null);
  assert.equal(feeText({ percent: 2.5 }), '2.5%'); assert.equal(feeText({ amount: 9900 }), '₹99'); assert.equal(feeText({}), '—');
});
