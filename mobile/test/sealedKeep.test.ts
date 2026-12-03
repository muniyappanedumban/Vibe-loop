// R90 faults 1 and 4: who may get a sealed chat's keys, and the key that locks the engine's store.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { decideMember, dropAccount, dropOldStores, members, memory, storeKey } from '../src/chat/sealed/keep.ts';
test('somebody added later gets no keys until the person says yes; a no stays a no; who left is asked about again', async () => {
  const d = memory(), A = '@a:vibeloop', now = (l: string[]) => members(d, A, 'c', l);
  assert.deepEqual(await now(['b', 'c']), { ok: ['b', 'c'], ask: [] });
  assert.deepEqual(await now(['b', 'c', 'spy']), { ok: ['b', 'c'], ask: ['spy'] });
  await decideMember(d, A, 'c', 'spy', false); assert.deepEqual(await now(['b', 'c', 'spy']), { ok: ['b', 'c'], ask: [] });
  await decideMember(d, A, 'c', 'spy', true); assert.deepEqual(await now(['b', 'c', 'spy']), { ok: ['b', 'c', 'spy'], ask: [] });
  assert.deepEqual(await now(['b']), { ok: ['b'], ask: [] }); assert.deepEqual(await now(['b', 'c']), { ok: ['b'], ask: ['c'] });
  assert.deepEqual(await members(d, '@z:vibeloop', 'c', ['x']), { ok: ['x'], ask: [] }, 'per account');
});
test('a store that can’t be read stops the send', async () => { await assert.rejects(members({ ...memory(), get: async () => { throw new Error('broken'); } }, 'a', 'c', ['b'])); });
test('the store key: 32 bytes, the same each time, locked by a key no script can read out, one per account and device', async () => {
  const m = new Map<string, any>(), d = memory(m), [a, b] = await Promise.all([storeKey(d, '@a:vibeloop', '1'), storeKey(d, '@a:vibeloop', '1')]);
  assert.equal(a.length, 32); assert.deepEqual(a, b); assert.deepEqual(await storeKey(d, '@a:vibeloop', '1'), a); assert.notDeepEqual(await storeKey(d, '@a:vibeloop', '2'), a);
  const v = m.get('@a:vibeloop|key|1'); assert.equal(v.key.extractable, false); await assert.rejects(crypto.subtle.exportKey('raw', v.key)); assert.ok(!Buffer.from(v.data).includes(Buffer.from(a)));
  await storeKey(d, '@ab:vibeloop', '1'); assert.equal(await dropAccount(d, '@a:vibeloop'), true); assert.deepEqual([...m.keys()], ['@ab:vibeloop|key|1']);
});
test('the engine: locked store, nothing of an account that left, members checked before any key is shared', () => {
  const s = readFileSync('src/chat/sealed/machine.ts', 'utf8');
  assert.match(s, /StoreHandle\.openWithKey\(/); assert.match(s, /onLeave\(\(\) => \{ starting = null; stopSealed\(\); \}\)/); assert.match(s, /if \(!same\(mine\)\) \{ m\.close\(\); return false; \}/);
  assert.match(s, /if \(ask\.length\) throw new NewDeviceError[\s\S]*return sealMessage\(convId, ok, text\)/);
});
test('the old open stores are deleted, nothing else', async () => {
  const gone: string[] = []; const names = ['vl-sealed-@a:vibeloop-1::matrix-sdk-crypto', 'vl-sealed-@a:vibeloop-1::matrix-sdk-crypto-meta', 'vl-sealed2-@a:vibeloop-1::matrix-sdk-crypto', 'vl-sealed-keep', 'other'];
  await dropOldStores({ databases: async () => names.map(name => ({ name })), deleteDatabase: (n: string) => { gone.push(n); } }); assert.deepEqual(gone, names.slice(0, 2)); await dropOldStores({});
});
