import { test } from 'node:test'; import assert from 'node:assert/strict';
import { failedPosts, moneySplit, plannedThisWeek, weekStrip, workDue } from '../src/lib/creatorCards';

const NOW = Date.parse('2026-12-26T06:00:00+05:30'), DAY = 86_400_000;
test('the week strip starts today in India time and counts each day', () => {
  const s = weekStrip(NOW, [{ id: 'a', publishAt: NOW + 3600_000 }, { id: 'b', publishAt: NOW + 2 * DAY }, { id: 'c', publishAt: NOW + 2 * DAY + 60_000 }, { id: 'd', publishAt: NOW + 9 * DAY }]);
  assert.equal(s.length, 7); assert.equal(s[0].key, '2026-12-26'); assert.ok(s[0].today); assert.equal(s[0].count, 1); assert.equal(s[2].count, 2); assert.equal(s[6].key, '2027-01-01');
});
test('only posts of the next seven days, soonest first', () => {
  const r = plannedThisWeek(NOW, [{ id: 'late', publishAt: NOW + 8 * DAY }, { id: 'b', publishAt: NOW + 2 * DAY }, { id: 'a', publishAt: NOW + 60_000 }, { id: 'none', publishAt: null }]);
  assert.deepEqual(r.map(p => p.id), ['a', 'b']);
});
test('brand work due: accepted or asked to change, within the days or past', () => {
  const b = (d: number) => ({ title: 't', deadline: NOW + d * DAY });
  const r = workDue(NOW, [{ id: 'far', status: 'accepted', brief: b(20) }, { id: 'soon', status: 'fix', brief: b(2) }, { id: 'past', status: 'accepted', brief: b(-1) }, { id: 'done', status: 'delivered', brief: b(1) }, { id: 'gone', status: 'accepted', brief: null }]);
  assert.deepEqual(r.map(w => [w.id, w.late]), [['past', true], ['soon', false]]);
});
test('failed posts of this account only', () => {
  const it = (id: string, kind: string, status: string, account: string) => ({ id, kind, status, account, label: id });
  assert.deepEqual(failedPosts([it('1', 'post', 'failed', 'me'), it('2', 'msg', 'failed', 'me'), it('3', 'post', 'queued', 'me'), it('4', 'post', 'failed', 'other')], 'me').map(x => x.id), ['1']);
});
test('money split needs real numbers', () => {
  assert.deepEqual(moneySplit({ pending: 500, held: 100, paid: 2000 }), { waiting: 500, held: 100, paid: 2000 });
  assert.equal(moneySplit({ pending: '5', paid: 1 }), null); assert.equal(moneySplit(null), null);
});

import { briefSteps, readyToOpen } from '../src/lib/deals';
test('brief progress: not answered, waiting, handed in of taken', () => {
  const s = briefSteps({ invited: 3, applied: 2, accepted: 1, delivered: 1, fix: 1, verified: 1, paid: 2, rejected: 4 });
  assert.deepEqual(s, { notAnswered: 3, waitingForYou: 2, taken: 6, handedIn: 4, toCheck: 1, sentBack: 1, paid: 2 });
  assert.equal(briefSteps(null).taken, 0);
  assert.ok(readyToOpen(undefined)); assert.ok(readyToOpen([{ key: 'room', ok: true }])); assert.ok(!readyToOpen([{ key: 'room', ok: true }, { key: 'verified', ok: false }]));
});
