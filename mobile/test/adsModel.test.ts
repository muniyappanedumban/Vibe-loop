// Ads Manager app (APP_VARIANT=ads): money text, status tones and the dashboard totals, as pure functions.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { rupees, statusLabel, statusOf, summarize, toneOf } from '../src/ads/model.ts';

test('rupees: paise to rupees, Indian grouping, no decimals', () => {
  assert.equal(rupees(0), '₹0');
  assert.equal(rupees(50000), '₹500');
  assert.equal(rupees(1234500), '₹12,345');
  assert.equal(rupees(1_000_000_00), '₹10,00,000');
  assert.equal(rupees(-250000), '-₹2,500');
  assert.equal(rupees(null), '₹0');
  assert.equal(rupees(undefined), '₹0');
});

test('tones: approved-type states are ok, waiting states warn, rejected is bad, the rest muted', () => {
  assert.equal(toneOf('active'), 'ok');
  assert.equal(toneOf('pending'), 'warn');
  assert.equal(toneOf('changes'), 'warn');
  assert.equal(toneOf('rejected'), 'bad');
  assert.equal(toneOf('draft'), 'muted');
  assert.equal(toneOf('something_new'), 'muted');
  assert.deepEqual([statusOf({ status: 'approved', startAt: 2 }, 1), statusOf({ status: 'approved', startAt: 1 }, 2), statusOf({ status: 'paused', startAt: 2 }, 1)], ['scheduled', 'approved', 'paused']);
  assert.equal(statusLabel('changes_requested'), 'changes requested');
});

test('summary: counts by status and sums spend and what is left', () => {
  const s = summarize([
    { status: 'active', spent: 1000, remaining: 4000 },
    { status: 'pending', spent: 0, remaining: 9000 },
    { status: 'changes', spent: 0, remaining: 0 },
    { status: 'rejected', spent: 0, remaining: 0 },
    { status: 'draft', spent: 500, remaining: 500 },
  ]);
  assert.deepEqual(s, { total: 5, active: 1, needsAttention: 2, rejected: 1, spent: 1500, remaining: 13500 });
  assert.deepEqual(summarize([]), { total: 0, active: 0, needsAttention: 0, rejected: 0, spent: 0, remaining: 0 });
});
