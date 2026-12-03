import test from 'node:test';
import assert from 'node:assert/strict';
import { badgeName, byRound, canWithdraw, fromSaved, matchWords, myMatch, rewardLine, roundName, toSend, type CompFull, type Match } from '../src/lib/competitions';
const m = (x: Partial<Match>): Match => ({ id: 'm', round: 1, slot: 0, a: 'asha', b: 'ravi', winner: null, state: 'waiting', sessionId: null, ...x });
test('rounds and matches in words', () => {
  assert.deepEqual([1, 2, 3, 4].map(r => roundName(r, 4)), ['Round 1', 'Quarter-finals', 'Semi-finals', 'Final']);
  assert.deepEqual(byRound([m({ round: 2 }), m({}), m({ slot: 1 })]).map(([r, x]) => [r, x.length]), [[1, 2], [2, 1]]);
  assert.equal(matchWords(m({ winner: 'asha' })), 'asha won'); assert.equal(matchWords(m({ winner: 'asha', b: null })), 'asha goes through'); assert.match(matchWords(m({ state: 'needs_staff' })), /staff/); assert.match(matchWords(m({ state: 'empty', a: null, b: null })), /Nobody/);
});
test('my match to play: only a running competition, only one I can open, and the other side by name', () => {
  const c = { status: 'running', myName: 'ravi', matches: [m({ winner: 'x', sessionId: 'old' }), m({ sessionId: 'g1', state: 'playing' })] } as unknown as CompFull;
  assert.deepEqual(myMatch(c), { id: 'g1', other: 'asha' }); assert.equal(myMatch({ ...c, status: 'done' }), null); assert.equal(myMatch({ ...c, matches: [m({})] }), null);
});
test('prizes, badges, applications and details', () => {
  assert.equal(rewardLine({ type: 'cash', amount: 5000, status: 'pending_payout' }), 'Cash · ₹50 · Waiting to be paid'); assert.equal(badgeName('comp_winner'), 'Competition winner'); assert.equal(badgeName('fair_play'), 'Fair play');
  assert.deepEqual(['applied', 'selected', 'withdrawn'].map(canWithdraw), [true, false, false]);
  const d = fromSaved({ saved: true, name: 'Asha', skills: ['python', 'art'], location: null }); assert.equal(d.skills, 'python, art'); assert.equal(d.location, ''); assert.deepEqual(toSend({ ...d, skills: ' python, ,art ' }).skills, ['python', 'art']);
});
