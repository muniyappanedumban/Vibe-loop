// L1513: the browser's stored E2EE key pair is wrapped by a non-extractable AES-GCM key; plain older values still read; a wrapped value always opens.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { memory } from '../src/chat/sealed/keep.ts';
import { wrap, unwrap, PREFIX } from '../src/chat/keyWrap.ts';

const pair = JSON.stringify({ pk: 'public-part', sk: 'secret-part-never-in-the-clear' });
test('with the switch on, the stored text holds no key and opens back to it', async () => {
  const d = memory(); const s = await wrap(d, pair, true, true);
  assert.ok(s.startsWith(PREFIX)); assert.ok(!s.includes('secret-part')); assert.equal(await unwrap(d, s), pair);
  assert.notEqual(await wrap(d, pair, true, true), s);                                  // a fresh IV every save
});
test('the browser key cannot be read out', async () => {
  const d = memory(); await wrap(d, pair, true, true); const k = await d.get('e2ee-wrap-key');
  assert.equal(k.extractable, false); await assert.rejects(globalThis.crypto.subtle.exportKey('raw', k));
});
test('switch off: stored as before; an older plain value and a wrapped one both still read', async () => {
  const d = memory(); assert.equal(await wrap(d, pair, false), pair); assert.equal(await unwrap(d, pair), pair);
  const s = await wrap(d, pair, true, true); assert.equal(await unwrap(d, s), pair);  // wrapped earlier, switch off now: still opens
});
test('another browser (no key) or a changed text opens nothing', async () => {
  const s = await wrap(memory(), pair, true, true); assert.equal(await unwrap(memory(), s), null);
  const d = memory(); const t = await wrap(d, pair, true, true); assert.equal(await unwrap(d, t.slice(0, -4) + 'AAAA'), null);
});
test('a browser that cannot keep the key (no IndexedDB) stores it as before, never a value that would not open after a reload', async () => {
  assert.equal(await wrap(memory(), pair, true, false), pair);
});
test('a storage failure while locking never throws: the key is stored as before, so encrypted chats still start', async () => {
  const broken = { ...memory(), add: async () => { throw new Error('blocked'); }, get: async () => undefined } as any;
  assert.equal(await wrap(broken, pair, true, true), pair);
});
