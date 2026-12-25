import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { outcomeBillingOn, offeredBids, bidMinimum, possibleDuplicates, dupReason, shownTotals, mergeEvents, eventTotals, canDispute, disputeDays, reasonProblem, outcomesOf, priceWords, DAY_MS, type BillingEvent } from '../src/outcomeModel.ts';
import { WEB_HOOKS } from '../src/configHooks.ts';

const ev = (id: string, dedupKey: string, o: Partial<BillingEvent> = {}): BillingEvent => ({ id, kind: 'lead', ref: 'r' + id, amount: 1000, status: 'billed', at: 0, dedupKey, ...o });

test('switch is OFF unless features.adsOutcomeBilling is exactly true, and listed', () => {
  for (const f of [undefined, null, {}, { adsOutcomeBilling: 'true' }, { adsOutcomeBilling: 1 }, { adsOutcomeBilling: false }]) assert.equal(outcomeBillingOn(f as never), false);
  assert.equal(outcomeBillingOn({ adsOutcomeBilling: true }), true); assert.ok(WEB_HOOKS.some(([k]) => k === 'adsOutcomeBilling'));
});
test('bid types: cpl/cpi/cpd offered only with the switch on', () => {
  assert.deepEqual(offeredBids({}), ['cpm', 'cpc', 'cpv']); assert.deepEqual(offeredBids(null, 'cpm'), ['cpm', 'cpc', 'cpv']);
  assert.deepEqual(offeredBids({ adsOutcomeBilling: true }), ['cpm', 'cpc', 'cpv', 'cpl', 'cpi', 'cpd']);
  assert.deepEqual(offeredBids({}, 'cpl'), ['cpm', 'cpc', 'cpv', 'cpl']);   // a saved outcome bid is shown, never silently swapped
});
test('admin minimum only when exposed', () => {
  assert.equal(bidMinimum('cpl'), null); assert.equal(bidMinimum('cpl', {}, null), null); assert.equal(bidMinimum('cpl', { 'ads.bid_min.cpl': 0 }), null);
  assert.equal(bidMinimum('cpl', { 'ads.bid_min.cpl': 500 }), 500); assert.equal(bidMinimum('cpi', undefined, { cpi: 1200 }), 1200); assert.equal(bidMinimum('cpd', { cpl: 5 }), null);
});
test('shared dedupKey: every row is shown, rows after the first are flagged, totals include all', () => {
  const rows = [ev('1', 'k1'), ev('2', 'k1'), ev('3', 'k2', { kind: 'install', amount: 2500 }), ev('4', '', { amount: 300 }), ev('5', 'k1'), ev('6', '')];
  const m = mergeEvents([], rows); assert.deepEqual(m.map(r => r.id), ['1', '2', '3', '4', '5', '6']);
  assert.deepEqual([...possibleDuplicates(m)], ['2', '5']);
  const t = eventTotals(m); assert.equal(t.count, 6); assert.equal(t.billed, 1000 * 4 + 2500 + 300); assert.equal(t.lead, 5); assert.equal(t.install, 1);
  assert.equal(dupReason('k1'), 'Possible duplicate charge for k1'); assert.equal(reasonProblem(dupReason('k1')), null);
});
test('pages merge by id only: a newer copy replaces, nothing is dropped for its dedupKey', () => {
  const m = mergeEvents([ev('1', 'k1')], [ev('1', 'k1', { status: 'refunded' }), ev('5', 'k1'), ev('6', 'k3')]);
  assert.deepEqual(m.map(r => [r.id, r.status]), [['1', 'refunded'], ['5', 'billed'], ['6', 'billed']]);
});
test('a possible duplicate billed row can be disputed even after the window; never if not billed', () => {
  const at = 0, late = 30 * DAY_MS;
  assert.equal(canDispute({ status: 'billed', at }, late, 7), false); assert.equal(canDispute({ status: 'billed', at }, late, 7, true), true);
  assert.equal(canDispute({ status: 'refunded', at }, late, 7, true), false); assert.equal(canDispute({ status: 'disputed', at }, 1, 7, true), false);
});
test('server totals win; client sum is the fallback', () => {
  const rows = [ev('1', 'a'), ev('2', 'a', { status: 'refunded', amount: 400 })];
  assert.deepEqual(shownTotals(rows, { billed: 9000, refunded: 100, count: 12 }), { count: 12, billed: 9000, refunded: 100, fromServer: true });
  assert.deepEqual(shownTotals(rows, null, { billed: 7000, refunded: 0 }), { count: 2, billed: 7000, refunded: 0, fromServer: true });
  assert.deepEqual(shownTotals(rows, { billed: 'x' }, { billed: 5 }), { count: 2, billed: 1000, refunded: 400, fromServer: false });
  assert.deepEqual(shownTotals(rows), { count: 2, billed: 1000, refunded: 400, fromServer: false });
});
test('totals split billed and refunded', () => {
  const t = eventTotals([ev('1', 'a'), ev('2', 'b', { status: 'refunded', amount: 400 }), ev('3', 'c', { status: 'disputed' }), ev('4', 'd', { status: 'kept', kind: 'download' })]);
  assert.equal(t.billed, 3000); assert.equal(t.refunded, 400); assert.equal(t.download, 1);
});
test('dispute only for billed rows within the window (default 7 days)', () => {
  const at = 1_000_000;
  assert.equal(canDispute({ status: 'billed', at }, at + 7 * DAY_MS), true); assert.equal(canDispute({ status: 'billed', at }, at + 7 * DAY_MS + 1), false);
  assert.equal(canDispute({ status: 'billed', at }, at - 1), false);
  for (const s of ['disputed', 'refunded', 'kept'] as const) assert.equal(canDispute({ status: s, at }, at + 1), false);
  assert.equal(canDispute({ status: 'billed', at }, at + 3 * DAY_MS, 2), false);
  assert.equal(disputeDays(null), 7); assert.equal(disputeDays({ outcomeDisputeDays: 14 }), 14); assert.equal(disputeDays({ outcomeDisputeDays: -1 }), 7); assert.equal(disputeDays({ outcomeDisputeDays: '3' }), 7);
});
test('dispute reason 10..300 characters, trimmed', () => {
  assert.ok(reasonProblem('')); assert.ok(reasonProblem('   short   ')); assert.equal(reasonProblem('x'.repeat(10)), null);
  assert.equal(reasonProblem('x'.repeat(300)), null); assert.ok(reasonProblem('x'.repeat(301))); assert.ok(reasonProblem('  ' + 'x'.repeat(9) + '  '));
});
test('report outcomes only when present', () => {
  assert.equal(outcomesOf({}), null); assert.equal(outcomesOf(null), null);
  assert.deepEqual(outcomesOf({ outcomes: { leads: 3, billed: 900 } }), { leads: 3, installs: 0, downloads: 0, billed: 900, refunded: 0 });
});
test('campaign page wiring: paths from the contract', () => {
  const src = readFileSync(new URL('../src/outcomes.tsx', import.meta.url), 'utf8');
  assert.match(src, /billing-events\?\$\{after != null \? `after=/); assert.match(src, /limit=200/); assert.match(src, /billing-events\/\$\{e\.id\}\/dispute/);
  assert.match(src, /x\.status === 409/); assert.match(src, /initial=\{dups\.has\(e\.id\) \? dupReason\(e\.dedupKey\)/); assert.match(src, /canDispute\(e, now, days, dups\.has\(e\.id\)\)/); assert.match(src, /if \(!outcomeBillingOn\(cfg\.data\?\.features\)\) return null/);
  assert.match(readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8'), /<OutcomeBilling c=\{c\} \/>/);
});

test('outcome bids say they are billed at the full bid, never "most you pay" (vibeloop8 4a7f5e0d8)', async () => {
  const { FULL_BID_NOTE } = await import('../src/outcomeModel.ts');
  assert.match(FULL_BID_NOTE, /exactly this amount/); assert.match(FULL_BID_NOTE, /isn't billed/);
  const src = (await import('node:fs')).readFileSync(new URL('../src/outcomes.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /Most you pay per/); assert.match(src, /FULL_BID_NOTE/);
});

test('#44: the four new ways to pay are offered only while adsMoreBids is on, and a saved one stays listed', async () => {
  const m = await import('../src/outcomeModel.ts');
  assert.deepEqual(m.offeredBids({}), m.BASE_BIDS);
  assert.deepEqual(m.offeredBids({ adsMoreBids: true }), [...m.BASE_BIDS, 'cpa', 'cpe', 'day', 'dur']);
  assert.ok(m.offeredBids({}, 'day').includes('day'));
  for (const t of m.MORE_BIDS) assert.ok(m.BID_LABEL[t] && m.MORE_NOTE[t]);
});

test('how an ad is paid for is said in words, never as a code', () => {
  assert.equal(priceWords('fixed'), 'Fixed budget');
  assert.equal(priceWords('cpm'), 'Per 1,000 views (CPM)');
  assert.equal(priceWords('free'), 'Free ad');
  assert.equal(priceWords('something-new'), 'Paid ad');
});
