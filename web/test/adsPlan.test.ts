import test from 'node:test';
import assert from 'node:assert/strict';
import { needsPlan, sayOpen, type AdsPlan } from '../src/adsPlanModel.ts';
const P = (x: Partial<AdsPlan>): AdsPlan => ({ on: true, open: false, why: 'plan', until: null, owner: true, replaces: null, waiting: null, pausedAds: 0, plans: [], ...x });
test('only paid tools wait for a plan', () => {
  for (const r of [['create'], ['campaigns', 'new'], ['campaigns', 'c1', 'edit'], ['easy']]) assert.equal(needsPlan(P({}), r), true, r.join('/'));
  for (const r of [[], ['campaigns'], ['campaigns', 'c1'], ['billing'], ['invoices'], ['leads'], ['support'], ['analytics']]) assert.equal(needsPlan(P({}), r), false, r.join('/'));
  for (const p of [null, undefined, P({ open: true }), P({ on: false })]) assert.equal(needsPlan(p, ['create']), false);
});
test('the end date is the Indian day', () => { assert.match(sayOpen(P({ open: true, until: Date.UTC(2026, 11, 31, 20) })), /1 Jan 2027/); assert.match(sayOpen(P({ open: true })), /^Open, here/); });
