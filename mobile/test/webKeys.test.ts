import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canKeepKeys, openInApp } from '../src/chat/webKeys.ts';
import { memory } from '../src/chat/sealed/keep.ts';

test('a browser that keeps a locked key passes, and nothing is left behind', async () => {
  const d = memory(); assert.equal(await canKeepKeys(d, true), true); assert.deepEqual(await d.keys(), []);
});
test('no lasting storage, no secure page, or storage that fails: not safe', async () => {
  assert.equal(await canKeepKeys(memory(), false), false);
  assert.equal(await canKeepKeys(memory(), true, {} as any), false);
  const broken = { ...memory(), set: async () => { throw new Error('blocked'); } }; assert.equal(await canKeepKeys(broken, true), false);
  const forgets = { ...memory(), get: async () => undefined }; assert.equal(await canKeepKeys(forgets, true), false);
});
test('the app card shows only for an encrypted chat on such a browser, with the switch on', () => {
  const x = { web: true, on: true, sealed: true, keeps: false as boolean | null };
  assert.equal(openInApp(x), true);
  for (const y of [{ web: false }, { on: false }, { sealed: false }, { keeps: true }, { keeps: null }]) assert.equal(openInApp({ ...x, ...y }), false);
});
