import test from 'node:test';
import assert from 'node:assert/strict';
import { newKey, sealWith, openWith, PREFIX } from '../src/chat/cacheSealCore';

const json = JSON.stringify({ owner: 'u1', msgs: { c1: [{ text: 'meet at 6 near the station' }] } });
test('a sealed cache opens with its key and shows no words', () => {
  const k = newKey(), s = sealWith(k, json);
  assert.ok(s.startsWith(PREFIX)); assert.ok(!s.includes('station')); assert.equal(openWith(k, s), json);
});
test('a new nonce every save', () => { const k = newKey(); assert.notEqual(sealWith(k, json), sealWith(k, json)); });
test('without the key (signed out) or with another key, nothing opens', () => {
  const s = sealWith(newKey(), json); assert.equal(openWith(null, s), null); assert.equal(openWith(newKey(), s), null);
});
test('an older plain cache is read as it is', () => { assert.equal(openWith(null, json), json); });
