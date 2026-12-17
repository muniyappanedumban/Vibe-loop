import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { GOALS, goalsOffered, isGoalResults, goalLabel, resultView, returnView, canArchive, pkgSummary } from '../src/goals.ts';

const rs = (p: number) => `₹${(p / 100).toFixed(2)}`;

test('the web offers exactly the server goals (ads_goals.OBJECTIVES)', () => {
  const py = readFileSync(new URL('../../backend/app/ads_goals.py', import.meta.url), 'utf8');
  const server = /OBJECTIVES = \(([^)]*)\)/.exec(py)![1].match(/"([a-z_]+)"/g)!.map(s => s.slice(1, -1));
  assert.deepEqual(GOALS.map(g => g[0]), server);
  assert.equal(goalLabel('events'), 'Event sign-ups'); assert.equal(goalLabel('odd_one'), 'odd one');
});

test('a goal the server cannot measure shows no number, not even 0', () => {
  const v = resultView({ objective: 'events', label: 'Event sign-ups', measured: false, count: null, costPer: null, note: 'Not measured yet.' }, rs);
  assert.equal(v.value, 'Not measured'); assert.equal(v.note, 'Not measured yet.');
  const m = resultView({ objective: 'leads', label: 'Leads', measured: true, count: 1234, costPer: 5000, note: null }, rs);
  assert.equal(m.value, '1,234'); assert.equal(m.note, '₹50.00 per result');
  assert.equal(resultView({ objective: 'leads', label: 'Leads', measured: true, count: null, costPer: null, note: null }, rs).value, 'Hidden');
  assert.equal(resultView({ objective: 'leads', label: 'Leads', measured: true, count: 0, costPer: null, note: null }, rs).value, '0');
});

test('only finished, cancelled or rejected campaigns can be archived', () => {
  for (const s of ['completed', 'cancelled', 'rejected']) assert.equal(canArchive(s), true);
  for (const s of ['draft', 'pending', 'active', 'approved', 'paused', 'archived']) assert.equal(canArchive(s), false);
});

test('a package says its price, length and goal', () => {
  assert.equal(pkgSummary({ id: 'p1', name: 'Starter', price: 99900, days: 7, objective: 'reach', impressions: 20000 }, rs), '₹999.00 · 7 days · Reach · about 20,000 impressions');
  assert.equal(pkgSummary({ id: 'p2', name: 'Day', price: 10000, days: 1, objective: 'followers' }, rs), '₹100.00 · 1 day · Followers');
});

test('an unexpected /results answer is not shown and never breaks the page (e2e stubs answer [])', () => {
  for (const r of [[], {}, null, 'x', { objective: 'reach' }]) assert.equal(isGoalResults(r), false);
  assert.equal(isGoalResults({ objective: 'leads', label: 'Leads', measured: true, count: 1, costPer: null, note: null }), true);
  assert.equal(goalLabel(undefined as unknown as string), '');
});

test('a goal the admin switched off is not offered; one already chosen stays, marked', () => {
  assert.equal(goalsOffered(undefined, 'reach').length, GOALS.length); assert.ok(!goalsOffered(['leads'], 'reach').some(g => g[0] === 'leads'));
  assert.deepEqual(goalsOffered(['reach'], 'reach')[0], ['reach', 'Reach (not offered now)']);
});

test('the R169 and R191 goals are off until the admin offers them (server ads_goals.goals_off)', () => {
  const py = readFileSync(new URL('../../backend/app/ads_goals.py', import.meta.url), 'utf8');
  assert.match(py, /NEW_GOALS = OBJECTIVES\[9:\]/);
  assert.deepEqual(GOALS.slice(9).map(g => g[0]), ['discovery', 'enquiries', 'creator_promo', 'subscriptions', 'sales', 'conversions', 'products', 'app_engagement', 'store_visits', 'local', 'word_link']);
  assert.ok(!goalsOffered(['local'], 'reach').some(g => g[0] === 'local'));
  assert.ok(!goalsOffered(['subscriptions'], 'reach').some(g => g[0] === 'subscriptions'));
});

test('return on ad spend shows only what was reported', () => {
  const r = { objective: 'sales', label: 'Sales', measured: true, count: 12, costPer: 100, note: null }; const rs = (p: number) => `₹${p / 100}`;
  assert.equal(returnView(r, rs), null); assert.equal(returnView({ ...r, valuePaise: null, returnOnSpend: null }, rs), null);
  assert.deepEqual(returnView({ ...r, valuePaise: 300000, returnOnSpend: 2.5 }, rs), { value: '2.5×', note: '₹3000 in results you reported, for what was spent.' });
});
