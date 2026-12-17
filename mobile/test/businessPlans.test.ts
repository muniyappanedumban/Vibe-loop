import test from 'node:test';
import assert from 'node:assert/strict';
import { dayKeys, newId, nextHalf, waitsWord, type Item } from '../src/lib/businessPlans.ts';

test('a week has seven days and a long ad stands on its first day of it', () => {
  const D = 86_400_000, from = 1_000 * D; const item = (id: string, at: number): Item => ({ kind: 'ad', id, title: id, at, until: null, state: 'active', waits: null, route: 'BusinessCampaign', params: {} });
  const w = dayKeys({ from, until: from + 7 * D, items: [item('old', from - 9 * D), item('wed', from + 2 * D + 5)], festivals: [{ name: 'Pongal', at: from + 6 * D }] });
  assert.equal(w.length, 7); assert.deepEqual(w[0].items.map(i => i.id), ['old']); assert.deepEqual(w[2].items.map(i => i.id), ['wed']); assert.equal(w[6].festivals[0].name, 'Pongal');
});
test('ids fit the server, times are half hours ahead', () => {
  assert.match(newId(), /^[a-z0-9]{6,20}$/); assert.match(newId(Date.now(), 0), /^[a-z0-9]{6,20}$/); const n = 1_797_429_000_123; assert.equal(nextHalf(n) % 1_800_000, 0); assert.ok(nextHalf(n) >= n + 1_800_000);
  assert.equal(waitsWord('LoopVib', { you: 'a', second: 'b', staff: 'c' }), 'c'); assert.equal(waitsWord(null, { you: 'a', second: 'b', staff: 'c' }), '');
});
