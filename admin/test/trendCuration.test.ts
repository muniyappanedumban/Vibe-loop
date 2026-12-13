import test from 'node:test';
import assert from 'node:assert/strict';
import { addPin, addBlock, statesOf, untilOf, dayOf, type Cur } from '../src/trendCuration.ts';

const c: Cur = { pinned: [{ tag: 'pongal', states: ['TN'] }], blocked: ['spam'] };
test('a pin is cleaned, checked and added', () => {
  const r = addPin(c, ' #Onam ', 'kl, ka', '2026-12-31') as Cur;
  assert.deepEqual(r.pinned[1], { tag: 'onam', states: ['KL', 'KA'], until: Date.parse('2026-12-31T23:59:59+05:30') });
  assert.deepEqual((addPin(c, 'diwali', '', '') as Cur).pinned[1], { tag: 'diwali' });
  assert.match(addPin(c, 'pongal', '', '') as string, /already pinned/); assert.match(addPin(c, 'spam', '', '') as string, /blocked/);
  assert.match(addPin(c, 'x', 'tamil nadu state', '') as string, /short codes/); assert.match(addPin(c, '#', '', '') as string, /Type a hashtag/);
  assert.deepEqual(c.pinned.length, 1);
});
test('blocking a pinned tag removes the pin', () => {
  assert.deepEqual(addBlock(c, '#Pongal'), { pinned: [], blocked: ['spam', 'pongal'] }); assert.match(addBlock(c, 'spam') as string, /already/);
});
test('dates go there and back in India time', () => { assert.equal(dayOf(untilOf('2026-01-14')), '2026-01-14'); assert.equal(dayOf(undefined), ''); assert.deepEqual(statesOf('tn,TN  ka'), ['TN', 'KA']); });
