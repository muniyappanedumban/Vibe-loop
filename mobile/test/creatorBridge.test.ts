import test from 'node:test';
import assert from 'node:assert/strict';
import { bridgeHandles } from '../src/lib/bridgeHandles';

test('handles: @ and commas, lower case, once each, at most 5', () => {
  assert.deepEqual(bridgeHandles('@Asha, ravi  @asha'), ['asha', 'ravi']);
  assert.deepEqual(bridgeHandles('a b c d e f g'), ['a', 'b', 'c', 'd', 'e']);
  assert.deepEqual(bridgeHandles('  '), []);
});
