import { test } from 'node:test';
import assert from 'node:assert/strict';
import { istToMs, msToIst, scheduleProblem } from '../src/schedules.ts';

test('India time round trip', () => {
  const ms = Date.UTC(2026, 11, 4, 14, 30); assert.equal(msToIst(ms), '2026-12-04T20:00'); assert.equal(istToMs('2026-12-04T20:00'), ms);
  assert.equal(msToIst(null), ''); assert.equal(istToMs(''), null);
});

test('the same checks as the server, before saving', () => {
  const ok = { key: 'night', feature: 'live', on: false, startAt: 1, endAt: 2 };
  assert.equal(scheduleProblem([ok]), null);
  assert.match(scheduleProblem([ok, { ...ok }])!, /unique/);
  assert.match(scheduleProblem([{ ...ok, key: 'Bad Key' }])!, /unique/);
  assert.match(scheduleProblem([{ ...ok, endAt: 1 }])!, /after/);
  assert.equal(scheduleProblem([{ ...ok, endAt: null }]), null);
});

test('a zone that does not exist is caught (vibeloop3 LOW)', () => {
  const ok = { key: 'night', feature: 'live', on: false, startAt: 1, endAt: 2, zones: ['south'] };
  assert.equal(scheduleProblem([ok], ['south', 'north']), null);
  assert.match(scheduleProblem([{ ...ok, zones: ['sout'] }], ['south'])!, /zone/);
});

test('comma lists (Glow discovery limits)', async () => {
  const { parseList } = await import('../src/schedules.ts');
  assert.deepEqual(parseList(' 5, 10 ,,20 '), ['5', '10', '20']); assert.deepEqual(parseList(''), []);
});

test('one emoji incl. ZWJ sequences fits; more is flagged (vibeloop3 LOW)', async () => {
  const { emojiTooLong } = await import('../src/schedules.ts');
  assert.equal(emojiTooLong('👨‍👩‍👧‍👦'), false); assert.equal(emojiTooLong('🙂'), false); assert.equal(emojiTooLong('🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂'), true);
});
