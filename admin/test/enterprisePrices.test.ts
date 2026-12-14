import { test } from 'node:test';
import assert from 'node:assert/strict';
import { billing, bodyOf, buildModel, dayMs, kindsFor, modelWords, state, type EntPrice } from '../src/enterprisePrices.ts';

const P: EntPrice = { id: 'p1', companyId: 'c1', brandId: '', module: '', zone: '', charge: 'view', model: { type: 'per_unit', unit: 12000 }, on: true, startAt: null, endAt: null, by: 'a', approvedBy: 'b', at: 1, applied: true };

test('only an applied price changes the bill; the others are quote only', () => {
  assert.equal(billing(P), 'Changes the bill'); assert.equal(billing({ applied: false }), 'Quote only');
});
test('a price is built in whole paise, and views keep the server range', () => {
  assert.deepEqual(buildModel('rate', 'view', '120.50', []).model, { type: 'per_unit', unit: 12050 });
  assert.ok(buildModel('rate', 'view', '0.50', []).error); assert.ok(buildModel('rate', 'view', '100001', []).error); assert.ok(buildModel('rate', 'lead', 'ten', []).error);
  assert.deepEqual(buildModel('fixed', 'package', '5,000', []).model, { type: 'flat', amount: 500000 });
  assert.deepEqual(kindsFor('view'), ['rate', 'steps']); assert.ok(kindsFor('branch').includes('fixed'));
});
test('steps follow one another with no gap, and the last has no upper end', () => {
  assert.deepEqual(buildModel('steps', 'view', '', [{ upTo: '100', rupees: '150' }, { upTo: '1,000', rupees: '120' }, { upTo: '', rupees: '90' }]).model,
    { type: 'volume', tiers: [{ from: 1, to: 100, unit: 15000 }, { from: 101, to: 1000, unit: 12000 }, { from: 1001, unit: 9000 }] });
  assert.ok(buildModel('steps', 'view', '', [{ upTo: '100', rupees: '150' }, { upTo: '50', rupees: '120' }, { upTo: '', rupees: '90' }]).error);
  assert.ok(buildModel('steps', 'view', '', [{ upTo: '100', rupees: '150' }]).error); assert.ok(buildModel('steps', 'view', '', []).error);
});
test('a price is said in words, and an unknown kind is named, not guessed', () => {
  assert.equal(modelWords(P.model, 'view'), '₹120 per 1,000 views');
  assert.equal(modelWords({ type: 'volume', tiers: [{ from: 1, to: 100, unit: 15000 }, { from: 101, unit: 9000 }] }, 'lead'), '1–100: ₹150 · 101+: ₹90 per lead');
  assert.equal(modelWords({ type: 'pct_cap', bps: 100, cap: 5 }, 'lead'), 'Price of type "pct_cap"');
});
test('turning a price off sends everything it has, and its state follows its dates', () => {
  assert.deepEqual(bodyOf(P, { on: false }, 'paused'), { companyId: 'c1', brandId: '', module: '', zone: '', charge: 'view', model: P.model, on: false, startAt: null, endAt: null, reason: 'paused' });
  assert.equal(state(P, 5), 'on'); assert.equal(state({ ...P, on: false }, 5), 'off'); assert.equal(state({ ...P, startAt: 9 }, 5), 'not started'); assert.equal(state({ ...P, endAt: 5 }, 5), 'ended');
  assert.equal(dayMs('2026-12-14'), Date.UTC(2026, 11, 13, 18, 30)); assert.equal(dayMs('14-12-2026'), null);
});

test('a price may name only a brand of the chosen company, and says which part it covers', async () => {
  const { brandsOf, partWords } = await import('../src/enterprisePrices.ts');
  const all = [{ id: 'b1', advertiserId: 'c1' }, { id: 'b2', advertiserId: 'c2' }, { id: 'b3', advertiserId: null }];
  assert.deepEqual(brandsOf(all, 'c1').map(b => b.id), ['b1']); assert.deepEqual(brandsOf(all, ''), []); assert.deepEqual(brandsOf(null, 'c1'), []);
  assert.equal(partWords('', ' ', ''), ''); assert.equal(partWords('Tiffin', ' South ', 'hush'), 'brand Tiffin, zone South, Hush only');
});
