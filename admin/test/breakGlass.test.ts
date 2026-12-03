import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canApprove, canView, maySeeInfo, minutesLeft, normId, requestProblem, type Req } from '../src/breakGlass.ts';

test('R138: a request needs a real short ID, a listed reason and a proof reference', () => {
  const ok = { userShortId: ' k7 m2p ', reason: 'risk_to_life', proofRef: 'TKT-991', note: '' };
  assert.equal(normId(ok.userShortId), 'K7M2P'); assert.equal(requestProblem(ok), null);
  assert.notEqual(requestProblem({ ...ok, userShortId: 'ABCDE' }), null);   // no digit
  assert.notEqual(requestProblem({ ...ok, userShortId: 'AB0DE' }), null);   // 0 is not in the alphabet
  assert.notEqual(requestProblem({ ...ok, reason: 'police' }), null);       // no police reason (legal-order desk)
  assert.notEqual(requestProblem({ ...ok, proofRef: '' }), null);
});

test('R138: two people; the requester alone sees the data, only inside the window', () => {
  const now = 1_000_000; const r: Req = { id: 'e1', userShortId: 'K7M2P', reason: 'risk_to_life', proofRef: 'x', status: 'pending', requestedAt: 1, mine: true };
  assert.equal(canApprove(r), false); assert.equal(canApprove({ ...r, mine: false }), true);
  const a = { ...r, status: 'approved', approvedUntil: now + 15 * 60_000 };
  assert.equal(canView(a, now), true); assert.equal(canView({ ...a, status: 'viewed' }, now), true); assert.equal(canView({ ...a, mine: false }, now), false); assert.equal(canView(a, now + 16 * 60_000), false);
  assert.equal(minutesLeft(a, now), 15);
  assert.ok(maySeeInfo('super_admin') && maySeeInfo('owner') && !maySeeInfo('support') && !maySeeInfo(undefined));
});
