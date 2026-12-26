import { test } from 'node:test';
import assert from 'node:assert/strict';
import { callsPath, callWords } from '../src/chat/callList';
test('the call list asks for its kind and for calls older than the last one shown', () => {
  assert.equal(callsPath('all'), '/calls?limit=50'); assert.equal(callsPath('missed'), '/calls?limit=50&kind=missed'); assert.equal(callsPath('out', 'call_1'), '/calls?limit=50&kind=out&before=call_1');
});
test('a call is told in plain words: how long it was, or why nobody spoke', () => {
  const t = (_: string, w: string) => w, w = (c: object) => callWords(c, t);
  assert.equal(w({ direction: 'out', status: 'missed' }), 'Outgoing · No answer'); assert.equal(w({ direction: 'in', status: 'missed' }), 'Incoming · Missed');
  assert.equal(w({ direction: 'out', status: 'rejected' }), 'Outgoing · Declined'); assert.equal(w({ direction: 'in', status: 'ringing' }), 'Incoming · Ringing');
  assert.equal(w({ direction: 'out', status: 'ended', answeredAt: 1000, endedAt: 43_000 }), 'Outgoing · 42 sec'); assert.equal(w({ direction: 'in', status: 'ended', answeredAt: 1000, endedAt: 1000 + 3 * 60_000 }), 'Incoming · 3 min');
  assert.equal(w({ direction: 'in', status: 'ended', answeredAt: 1000, endedAt: 1000 + 65 * 60_000 }), 'Incoming · 1 h 5 min'); assert.equal(w({ direction: 'out', status: 'ended', answeredAt: null, endedAt: 5000 }), 'Outgoing');
  assert.equal(w({ direction: 'out', status: 'answered', answeredAt: 1000, endedAt: null }), 'Outgoing · On the call now');
});
