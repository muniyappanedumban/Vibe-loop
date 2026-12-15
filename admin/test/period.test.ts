import { test } from 'node:test';
import assert from 'node:assert/strict';
import { keptPeriod, lastDay } from '../src/period';
test('the money pages share one period and fall back to the usual dates', () => {
  const usual = { from: '2026-12-01', to: '2026-12-16' }; const kept = { from: '2026-11-01', to: '2026-11-30' };
  assert.deepEqual(keptPeriod(JSON.stringify(kept), usual), kept);
  for (const bad of [null, 'x', '{}', JSON.stringify({ from: '2026-12-09', to: '2026-12-01' }), JSON.stringify({ from: 1, to: 2 })]) assert.deepEqual(keptPeriod(bad, usual), usual);
  assert.equal(lastDay('2028-02'), '2028-02-29'); assert.equal(lastDay('2026-12'), '2026-12-31');
});
