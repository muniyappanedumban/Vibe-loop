import test from 'node:test';
import assert from 'node:assert/strict';
import { keyPairOf, readPair } from '../src/lib/firstKey.ts';
const k = (c: string) => c.repeat(43) + '=';
function world() {
  const m = new Map<string, string>(); let made = 0, gets = 0; const tick = () => new Promise(r => setTimeout(r, 1));
  return { m, n: () => made, gets: () => gets, d: { get: async (id: string) => { gets++; await tick(); return m.get(id) ?? null; }, set: async (id: string, v: string) => { await tick(); m.set(id, v); }, make: () => { made++; return { pk: k(String(made)), sk: k('s') }; } } };
}
test('two first calls at once make one pair', async () => { const w = world(); const [a, b] = await Promise.all([keyPairOf('u', w.d), keyPairOf('u', w.d)]); assert.equal(w.n(), 1); assert.deepEqual(a, b); assert.deepEqual(JSON.parse(w.m.get('u')!), a); });
test('later calls read the kept pair', async () => { const w = world(); const a = await keyPairOf('u', w.d); assert.deepEqual(await keyPairOf('u', w.d), a); assert.equal(w.n(), 1); });
test('a finished call is forgotten: the store is asked again', async () => { const w = world(); await keyPairOf('u', w.d); const g = w.gets(); await keyPairOf('u', w.d); assert.ok(w.gets() > g); });
test('two accounts have two pairs', async () => { const w = world(); const [a, b] = await Promise.all([keyPairOf('a', w.d), keyPairOf('b', w.d)]); assert.notEqual(a.pk, b.pk); assert.equal(w.n(), 2); });
test('a failed call is forgotten and can be tried again', async () => { const w = world(); const bad = { ...w.d, set: async () => { throw new Error('full'); } }; await assert.rejects(keyPairOf('u', bad), /full/); assert.ok((await keyPairOf('u', w.d)).pk); });
for (const raw of ['', '{', 'null', '{}', JSON.stringify({ pk: k('p'), sk: '' }), JSON.stringify({ pk: 'short', sk: k('s') }), JSON.stringify({ pk: k('p'), sk: 'short' })])
  test(`damaged record ${raw.slice(0, 12)}: an error, no new key, nothing changed`, async () => { const w = world(); w.m.set('u', raw); await assert.rejects(keyPairOf('u', w.d), /can’t be read/); assert.equal(w.n(), 0); assert.equal(w.m.get('u'), raw); });
test('unreadable store: an error, no new key', async () => { const w = world(); await assert.rejects(keyPairOf('u', { ...w.d, get: async () => { throw new Error('locked'); } }), /locked/); assert.equal(w.n(), 0); });
test('a store that forgets: an error', async () => { const w = world(); await assert.rejects(keyPairOf('u', { ...w.d, set: async () => {} }), /couldn’t keep/); });
test('a store that keeps another public half: an error', async () => { const w = world(); await assert.rejects(keyPairOf('u', { ...w.d, set: async (id: string) => { w.m.set(id, JSON.stringify({ pk: k('z'), sk: k('s') })); } }), /couldn’t keep/); });
test('a store that keeps another secret half: an error', async () => { const w = world(); await assert.rejects(keyPairOf('u', { ...w.d, set: async (id: string, v: string) => { w.m.set(id, JSON.stringify({ ...JSON.parse(v), sk: k('z') })); } }), /couldn’t keep/); });
test('no random source: an error, nothing kept', async () => { const w = world(); await assert.rejects(keyPairOf('u', { ...w.d, make: () => { throw new Error('no PRNG'); } }), /no PRNG/); assert.equal(w.m.size, 0); });
test('nobody signed in: an error', async () => { await assert.rejects(keyPairOf('', world().d), /Nobody/); });
test('a good record is read as it is', () => assert.deepEqual(readPair(JSON.stringify({ pk: k('p'), sk: k('s'), x: 1 })), { pk: k('p'), sk: k('s') }));
