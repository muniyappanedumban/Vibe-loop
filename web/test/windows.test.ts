import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hasWindows, winTiles } from '../src/windows.ts';
test('no window in the answer: the window view stays hidden', () => {
  assert.equal(hasWindows(null), false); assert.equal(hasWindows({ impressions: 5 }), false); assert.equal(hasWindows({ window: '7d' }), true);
});
test('tiles format paise as rupees and never invent numbers', () => {
  const t = winTiles({ window: '7d', reach: 12004, impressions: 22800, frequency: 1.899, clicks: 412, videoViews: null, cpm: 13300, cpc: 780 });
  assert.deepEqual(t.map(x => x.value), ['12,004', '22,800', '1.9', '412', '—', '₹133', '₹7.80']);
  const h = winTiles({ window: '1h', reach: null }); assert.equal(h[0].value, '—'); assert.match(h[0].note!, /too few people/);
});
