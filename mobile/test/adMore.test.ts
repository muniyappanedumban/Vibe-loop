import test from 'node:test';
import assert from 'node:assert/strict';
import { ageRows, bodyOf, canCopy, canEdit, changesOf, copyBody, deliveryRows, editOf, editProblem, lastAppeal, refused, type AdCamp } from '../src/lib/adMore.ts';
const DAY = 86_400_000, NOW = 1_000 * DAY;
const C: AdCamp = { id: 'c1', name: 'Dosa', type: 'sponsored_post', objective: 'reach', postId: 'p1', creative: { brandId: 'b' }, pricing: 'cpm', budget: 50050, dailyCap: 10000, startAt: NOW + DAY, endAt: NOW + 8 * DAY, targeting: { countries: ['IN'], slotPrices: { a: 1 } }, placements: ['feed', 'flicks'], status: 'changes' };
test('an edit keeps everything the person did not touch', () => {
  const b = bodyOf(C, editOf(C), NOW);
  assert.deepEqual(b, { name: 'Dosa', type: 'sponsored_post', objective: 'reach', postId: 'p1', creative: { brandId: 'b' }, pricing: 'cpm', budget: 50050, dailyCap: 10000, startAt: C.startAt, endAt: C.endAt, targeting: { countries: ['IN'] }, placements: ['feed', 'flicks'] });
  const late = bodyOf({ ...C, startAt: NOW - DAY, endAt: NOW + 6 * DAY }, { ...editOf(C), days: '3', daily: '' }, NOW); assert.ok(late.startAt > NOW); assert.equal(late.endAt - late.startAt, 3 * DAY); assert.equal(late.dailyCap, null);
});
test('a copy starts new, as long as the first one', () => { const b = copyBody(C, NOW); assert.equal(b.name, 'Dosa (copy)'); assert.ok(b.startAt > NOW && b.startAt < NOW + DAY); assert.equal(b.endAt - b.startAt, 7 * DAY); assert.ok(copyBody({ ...C, name: 'x'.repeat(120) }, NOW).name.length <= 120); });
test('what cannot be sent is said first', () => {
  const e = editOf(C); assert.equal(editProblem(e), null); assert.equal(editProblem({ ...e, name: ' ' }), 'name'); assert.equal(editProblem({ ...e, budget: '5,00' }), 'budget'); assert.equal(editProblem({ ...e, daily: '900' }), 'daily');
  assert.equal(editProblem({ ...e, days: '91' }), 'days'); assert.equal(editProblem({ ...e, days: '0' }), 'days');
});
test('only a draft or one sent back is edited; a package is chosen again', () => { assert.ok(canEdit(C)); assert.ok(!canEdit({ ...C, status: 'active' })); assert.ok(!canEdit({ ...C, pricing: 'fixed' }) && !canCopy({ ...C, pricing: 'fixed' })); });
test('numbers: too few people stay unsaid', () => {
  assert.deepEqual(deliveryRows({ totals: null, auctions: null, winRate: null, tips: [], note: '' }), []);
  assert.equal(deliveryRows({ totals: { won: 5, outranked: 2, freqCapped: 0, pacedOut: 0, belowFloor: 0 }, auctions: 7, winRate: 0.7, tips: [], note: '' }).length, 6);
  assert.deepEqual(ageRows({ reach: 60, byAge: { unknown: 3, '25-34': 'Fewer than 50', '18-24': 60 }, note: '' }), [['18-24', '60'], ['25-34', 'Fewer than 50']]);
  assert.deepEqual(refused({ ...C, invalid: { byReason: { token: 1, inactive: 4, no_view: 0 } } }), [['inactive', '4'], ['token', '1']]);
});
test('history and appeals', () => {
  const s = (x: object) => ({ action: 'edit', note: '', by: 'riya', at: 1, snapshot: { name: 'a', budget: 1, status: 'draft', ...x } });
  assert.deepEqual(changesOf([s({ budget: 2, status: 'pending' }), s({})]).map(x => x.changed), [['budget'], null]);
  const a = (id: string, at: number, target = 'c1') => ({ id, kind: 'campaign', target, status: 'open', at }); assert.equal(lastAppeal([a('1', 1), a('2', 5), a('3', 9, 'c2')], 'campaign', 'c1')?.id, '2'); assert.equal(lastAppeal([], 'campaign', 'c1'), null);
});
