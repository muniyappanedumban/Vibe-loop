import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LOCAL_KEY, RECOVER_FOR_MS, sameDraft, worthOffering } from '../src/lib/draftLocal';
import { KEEP_MOST, dropFiles, keepFiles, openFiles } from '../src/lib/draftFiles';

test('a device copy is offered only when recent and not empty', () => {
  const now = 1_000_000_000_000;
  assert.equal(worthOffering(null, now), false);
  assert.equal(worthOffering({ kind: 'post', body: { text: '  ' }, media: [], at: now }, now), false);
  assert.equal(worthOffering({ kind: 'post', body: { text: 'hi' }, media: [], at: now - 1000 }, now), true);
  assert.equal(worthOffering({ kind: 'post', body: {}, media: [{ uri: 'file://a', kind: 'image' }], at: now }, now), true);
  assert.equal(worthOffering({ kind: 'post', body: { text: 'hi' }, media: [], at: now - RECOVER_FOR_MS - 1 }, now), false);
});

test('each account on the phone has its own copy', () => {
  assert.notEqual(LOCAL_KEY('compose', 'usr_a'), LOCAL_KEY('compose', 'usr_b'));
  assert.equal(LOCAL_KEY('compose', null), 'vl.draft.local.anon.compose');
  assert.equal(LOCAL_KEY('compose', 'a/b'), 'vl.draft.local.a_b.compose');
});

test('Continue goes on with the same saved draft, and never over a newer one', () => {
  const d = { kind: 'compose', body: { text: 'hi' }, media: [], draftId: 'dr_1', at: 1_000_000 }, s = { id: 'dr_1', device: 'web', updatedAt: 1_002_000 };
  assert.equal(sameDraft(d, [s], 'web'), s);
  assert.equal(sameDraft(d, [{ ...s, updatedAt: 1_100_000 }], 'web'), null);      // changed later, elsewhere
  assert.equal(sameDraft(d, [{ ...s, device: 'android' }], 'web'), null);
  assert.equal(sameDraft(d, [], 'web'), null);
});

test('in a browser the draft keeps its files, for its own account, until it is sent', async () => {
  const m = new Map<string, any>(), st = { get: async (k: string) => m.get(k), set: async (k: string, v: unknown) => { m.set(k, v); }, keys: async () => [...m.keys()], remove: async (k: string) => { m.delete(k); } };
  const read = async (u: string) => { if (u === 'blob:bad') throw Error('gone'); return { size: u === 'blob:big' ? KEEP_MOST + 1 : 5, u }; };
  await keepFiles(st, 'a', ['blob:1', 'blob:2', 'blob:bad', 'blob:big'], read); await keepFiles(st, 'b', ['blob:9'], read);
  const pics = ['blob:1', 'blob:2', 'blob:bad', 'blob:big'].map(uri => ({ uri, kind: 'image' }));
  const o = await openFiles(st, 'a', pics, b => 'new:' + b.u); assert.deepEqual(o.kept.map(x => x.uri), ['new:blob:1', 'new:blob:2']); assert.equal(o.gone, 2);
  assert.equal((await openFiles(st, 'b', pics, b => b.u)).gone, 4);      // never another account's
  await keepFiles(st, 'a', ['blob:2'], read); assert.deepEqual([...m.keys()], ['a|blob:2', 'b|blob:9']);
  void keepFiles(st, 'a', ['blob:3'], read, () => false); await dropFiles(st, 'a'); assert.deepEqual([...m.keys()], ['b|blob:9']);
});
