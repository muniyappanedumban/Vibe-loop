import test from 'node:test';
import assert from 'node:assert/strict';
import { closed, lookOf, type AdsPlan } from '../src/lib/adsPlan.ts';
const P = (x: Partial<AdsPlan>): AdsPlan => ({ on: true, open: false, why: 'plan', until: null, owner: true, plans: [], replaces: null, waiting: null, pausedAds: 0, ...x });
test('a tool closes only when the server says so', () => {
  assert.equal(closed(null), false); assert.equal(closed(P({ on: false, open: true })), false); assert.equal(closed(P({ open: true })), false); assert.equal(closed(P({})), true);
});
test('each state has its own page', () => {
  assert.equal(lookOf(null, true), 'open'); assert.equal(lookOf(P({}), false), 'ask'); assert.equal(lookOf(P({ owner: false }), false), 'team');
  assert.equal(lookOf(P({ waiting: { orderId: 'o', payUrl: 'https://x' } }), true), 'waiting'); assert.equal(lookOf(P({ waiting: { orderId: 'o', payUrl: null, phase: 'utr' } }), true), 'waiting');      // paid to our own UPI ID: no page to open again, and no second payment asked for
  assert.equal(lookOf(P({ open: true }), true), 'done'); assert.equal(lookOf(P({ open: true }), false), 'open');
});
