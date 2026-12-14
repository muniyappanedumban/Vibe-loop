import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pollPct, canVote, cleanOptions, pollReady, closesAtFrom } from '../src/lib/townPolls.ts';
const p = { id: 'p', q: 'Q', options: [{ text: 'a', votes: 1 }, { text: 'b', votes: 3 }], myVote: null, total: 4, closed: false, mine: false };
test('results and who can vote', () => {
  assert.equal(pollPct(1, 4), 25); assert.equal(pollPct(0, 0), 0);
  assert.equal(canVote(p, 10), true); assert.equal(canVote({ ...p, myVote: 0 }, 10), false);
  assert.equal(canVote({ ...p, closed: true }, 10), false); assert.equal(canVote({ ...p, closesAt: 5 }, 10), false);
});
test('composer', () => {
  assert.deepEqual(cleanOptions([' a ', '', 'b']), ['a', 'b']); assert.equal(pollReady('Q', ['a', '']), false); assert.equal(pollReady('Q', ['a', 'b']), true);
  assert.equal(closesAtFrom(0, 1), null); assert.equal(closesAtFrom(2, 0), 7_200_000);
});
