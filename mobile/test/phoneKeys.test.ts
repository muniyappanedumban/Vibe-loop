import test from 'node:test';
import assert from 'node:assert/strict';
import { dropKey, keepKey, keyOf, readKeys, MAX_KEYS } from '../src/lib/phoneKeyList';
test('R153 phone keys: one an account, newest ten', () => {
  let l = keepKey(keepKey([], 'u1.a'), 'u2.b'); l = keepKey(l, 'u1.c');
  assert.deepEqual(l, ['u2.b', 'u1.c']); assert.equal(keyOf(l, 'u1'), 'u1.c'); assert.equal(keyOf(l, 'u'), undefined);
  for (let i = 0; i < 20; i++) l = keepKey(l, `x${i}.k`);
  assert.equal(l.length, MAX_KEYS); assert.equal(keyOf(l, 'u1'), undefined);
  assert.deepEqual(dropKey(['u1.a', 'u2.b'], 'u1'), ['u2.b']);
  assert.deepEqual(keepKey(['u1.a'], 'nodot'), ['u1.a']);
});
test('R153 phone keys: whatever is stored, reading never fails', () => {
  for (const v of [null, undefined, '', '{', '{}', '[1,null,"x"]']) assert.deepEqual(readKeys(v), []);
  assert.deepEqual(readKeys('["u1.a", 5]'), ['u1.a']);
});
