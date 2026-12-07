import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accepts, budgetProblem, bulkAllowed, canEditBudget, delivered, hiddenNote, inRange, istDay, linePath, pacing, sumByDay, totals, withBudget } from '../src/dashboard.ts';
const arch = (s: string) => ['completed', 'cancelled', 'rejected'].includes(s);
test('pacing: spend and schedule as clamped percentages, ahead/behind beyond 10 points', () => {
  const c = { budget: 1000, spent: 500, startAt: 0, endAt: 100, dailyCap: null };
  assert.deepEqual(pacing(c, 50), { spentPct: 50, timePct: 50, state: 'on' });
  assert.equal(pacing(c, 20).state, 'ahead'); assert.equal(pacing({ ...c, spent: 100 }, 80).state, 'behind');
  assert.deepEqual(pacing({ ...c, spent: 5000 }, 500), { spentPct: 100, timePct: 100, state: 'on' });
  assert.deepEqual(pacing({ ...c, budget: 0 }, -5), { spentPct: 0, timePct: 0, state: 'on' });
});
test('sumByDay adds campaigns per day, oldest first; totals add up', () => {
  const s = sumByDay([[{ day: '2026-12-02', impressions: 5, clicks: 1, spend: 10 }, { day: '2026-11-30', impressions: 1, clicks: 0, spend: 2 }], [{ day: '2026-12-02', impressions: 3, clicks: 2, spend: 4 }]]);
  assert.deepEqual(s.map(d => d.day), ['2026-11-30', '2026-12-02']); assert.deepEqual(s[1], { day: '2026-12-02', impressions: 8, clicks: 3, spend: 14 });
  assert.deepEqual(totals(s), { impressions: 9, clicks: 3, spend: 16 }); assert.deepEqual(totals([]), { impressions: 0, clicks: 0, spend: 0 });
});
test('ranges count IST days, today included', () => {
  const now = Date.parse('2026-12-02T20:00:00Z');   // already 3 Dec in IST
  assert.equal(istDay(now), '2026-12-03');
  const days = ['2026-11-01', '2026-11-26', '2026-11-27', '2026-12-03'].map(day => ({ day, impressions: 1, clicks: 0, spend: 0 }));
  assert.deepEqual(inRange(days, '7', now).map(d => d.day), ['2026-11-27', '2026-12-03']);
  assert.equal(inRange(days, '30', now).length, 3); assert.equal(inRange(days, 'all', now).length, 4);
});
test('linePath: scaled to the peak, one point still draws', () => {
  const p = linePath([0, 10, 5], 100, 50);
  assert.equal(p.d, 'M4 46L50 4L96 25'); assert.equal(p.max, 10);
  assert.equal(linePath([3], 100, 50).d, 'M44 4H56'); assert.equal(linePath([], 100, 50).d, '');
  assert.equal(linePath([0, 0], 100, 50).d, 'M4 46L96 46');
});
test('bulk actions follow the server’s status rules', () => {
  assert.ok(bulkAllowed('pause', 'active', arch) && bulkAllowed('pause', 'approved', arch) && !bulkAllowed('pause', 'paused', arch));
  assert.ok(bulkAllowed('resume', 'paused', arch) && !bulkAllowed('resume', 'active', arch));
  assert.ok(bulkAllowed('archive', 'completed', arch) && !bulkAllowed('archive', 'active', arch));
  assert.ok(canEditBudget('draft') && canEditBudget('changes') && canEditBudget('rejected') && !canEditBudget('active') && !canEditBudget('pending'));
});
test('inline budget: rupees in, minimum and daily cap checked; PUT body changes only the budget', () => {
  assert.equal(budgetProblem('', 10000, null), 'Enter a budget in rupees'); assert.equal(budgetProblem('-3', 10000, null), 'Enter a budget in rupees');
  assert.equal(budgetProblem('50', 10000, null), 'Minimum budget is ₹100'); assert.equal(budgetProblem('100', 10000, null), null);
  assert.equal(budgetProblem('100', undefined, 20000), 'Daily cap can’t exceed the budget'); assert.equal(budgetProblem('200', undefined, 20000), null);
  const c = { id: 'x', status: 'draft', spent: 0, name: 'N', type: 't', objective: 'o', postId: null, creative: { url: 'https://a' }, pricing: 'cpm', budget: 1, dailyCap: null, startAt: 1, endAt: 2, targeting: { countries: ['IN'] }, placements: ['feed'] };
  assert.deepEqual(withBudget(c, 500), { name: 'N', type: 't', objective: 'o', postId: null, creative: { url: 'https://a' }, pricing: 'cpm', budget: 500, dailyCap: null, startAt: 1, endAt: 2, targeting: { countries: ['IN'] }, placements: ['feed'] });
});
test('dropped files are filtered like the picker', () => {
  const acc = 'image/jpeg,image/png,video/*';
  assert.ok(accepts(acc, { type: 'image/png' }) && accepts(acc, { type: 'video/webm' }));
  assert.ok(!accepts(acc, { type: 'application/pdf' }) && !accepts(acc, { type: '' }));
});

test('numbers the server hides (too few people) are left out and said so, never counted as 0', () => {
  const c = (impressions: number | null, clicks: number | null, status = 'active') => ({ impressions, clicks, spent: 0, status }), none = c(null, null), draft = c(null, null, 'draft');
  assert.deepEqual(delivered([c(200, 3), none]), { impressions: 200, clicks: 3, ctr: '1.50%', hidden: 1 });
  assert.deepEqual(delivered([none]), { impressions: null, clicks: null, ctr: null, hidden: 1 });
  assert.deepEqual(delivered([draft]), { impressions: 0, clicks: 0, ctr: null, hidden: 0 });
  assert.deepEqual(delivered([]), { impressions: 0, clicks: 0, ctr: null, hidden: 0 });
  assert.equal(hiddenNote(0), ''); assert.match(hiddenNote(1), /1 campaign .* isn’t/); assert.match(hiddenNote(2), /2 campaigns .* aren’t/);
});
