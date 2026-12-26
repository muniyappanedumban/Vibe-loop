import test from 'node:test'; import assert from 'node:assert/strict';
import { ago, stateOf, type Service } from '../src/outsideHealth';
const s = (x: Partial<Service>): Service => ({ name: 'msg91', configured: true, counted: true, keyAgeDays: 1, rotateDue: false, lastOk: null, lastFail: null, failsInRow: 0, alert: false, okToday: 0, badToday: 0, hooks: false, lastHook: null, hooks24h: 0, ...x });
test('a service that was never used is not called good', () => {
  assert.equal(stateOf(s({}))[1], 'Not used yet'); assert.equal(stateOf(s({ configured: false }))[1], 'No key'); assert.equal(stateOf(s({ lastOk: 5 }))[0], 'mint');
  assert.equal(stateOf(s({ lastOk: 5, failsInRow: 1 }))[0], 'amber'); assert.deepEqual(stateOf(s({ failsInRow: 4, alert: true })), ['red', 'Fails: 4 in a row']); });
test('times in words', () => { const n = 10 * 86_400_000; assert.equal(ago(null, n), '—'); assert.equal(ago(n - 5_000, n), 'just now'); assert.equal(ago(n - 7 * 60_000, n), '7 min ago'); assert.equal(ago(n - 25 * 3_600_000, n), '1 day ago'); });
