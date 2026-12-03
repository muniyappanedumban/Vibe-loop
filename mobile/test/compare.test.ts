import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { offerTags, cheapestIndex, byPrice, avgWords, reviewProblem, isOffer, ago, money, type Offer } from '../src/lib/compare.ts';
const o = (p: number, x: Partial<Offer> = {}): Offer => ({ partner: { id: 'p' + p, name: 'P' + p }, priceMinor: p, currency: 'INR', url: 'https://x', inStock: true, asOf: 0, source: 'partner_feed', sponsored: false, affiliate: false, ...x });
test('sponsored and earning links are always labelled', () => { assert.deepEqual(offerTags(o(1, { sponsored: true, affiliate: true, inStock: false })), ['Sponsored', 'We may earn from this link', 'Out of stock']); assert.deepEqual(offerTags(o(1)), []); });
test('cheapest is the lowest IN-STOCK price; sponsored never jumps the queue', () => {
  const l = [o(500, { sponsored: true }), o(300, { inStock: false }), o(400)];
  assert.equal(cheapestIndex(l), 2); assert.deepEqual(byPrice(l).map(x => x.priceMinor), [400, 500, 300]); assert.equal(cheapestIndex([o(1, { inStock: false })]), -1);
});
test('no average under 3 reviews; review checks', () => { assert.equal(avgWords(4.5, 2), '2 reviews'); assert.equal(avgWords(null, 0), 'No reviews yet'); assert.equal(avgWords(4.25, 3), '4.3 out of 5 · 3 reviews'); assert.match(reviewProblem(0, '')!, /1 to 5/); assert.match(reviewProblem(5, 'x'.repeat(1001))!, /1000/); assert.equal(reviewProblem(4, 'ok'), null); });
test('shapes and words', () => { assert.equal(isOffer({ ...o(1), priceMinor: -1 }), false); assert.equal(isOffer(o(1)), true); assert.equal(money(12900), '₹129'); assert.equal(ago(0, 90 * 60_000), '2 h ago'); });
test('screens are strictly gated and click out through the counted endpoint', () => {
  const s = readFileSync(new URL('../src/screens/Compare.tsx', import.meta.url), 'utf8');
  assert.match(s, /oneTap === true && \(x\.cfg\.features as any\)\.priceCompare === true/); assert.match(s, /features as any\)\.reviews === true && \(x\.cfg\.features as any\)\.partnerReviews === true/);
  assert.match(s, /call<\{ url: string \}>\('POST', `\/compare\/products\/\$\{encodeURIComponent\(id\)\}\/out`/); assert.match(s, /offerTags\(/); assert.match(s, /Prices come from the partners/);
});
