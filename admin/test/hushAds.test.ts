import { test } from 'node:test';
import assert from 'node:assert/strict';
import { HUSH_PLACES, withPlace } from '../src/hushAds.ts';

test('R149: one Hush place is switched, the other places stay', () => {
  assert.deepEqual(withPlace(['feed', 'explore'], 'hush_inbox', true), ['feed', 'explore', 'hush_inbox']);
  assert.deepEqual(withPlace(['feed', 'hush_inbox'], 'hush_inbox', true), ['feed', 'hush_inbox']);
  assert.deepEqual(withPlace(['feed', 'hush_inbox'], 'hush_inbox', false), ['feed']);
  assert.equal(withPlace(['hush_inbox'], 'hush_inbox', false), null);
  assert.ok(HUSH_PLACES.every(([k]) => !/chat|call|vault/.test(k)));   // never inside chats, calls or the Vault
});
