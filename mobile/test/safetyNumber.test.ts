import test from 'node:test';
import assert from 'node:assert/strict';
import { pairDigits } from '../src/chat/keyPins';

const A = 'A'.repeat(43) + '=', B = 'B'.repeat(43) + '=', P = 'P'.repeat(43) + '=';
test('both phones get the same number for their pair', () => { assert.equal(pairDigits(A, B), pairDigits(B, A)); assert.match(pairDigits(A, B), /^(\d{5} ){11}\d{5}$/); });
test('a key planted for B gives A a number that matches nothing on B\'s phone', () => {
  // B's phone shows, for A, only pairDigits(B, A). A's phone lists B's devices: B and the planted P, each with its own number.
  assert.notEqual(pairDigits(A, P), pairDigits(B, A)); assert.equal(pairDigits(A, B), pairDigits(B, A));
});
