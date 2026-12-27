import { test } from 'node:test';
import assert from 'node:assert/strict';
import { appendOlder, latestOnly, once } from '../src/loadGuard.ts';
test('a late answer to an older request never overwrites the newer one; nothing writes after unmount', () => {
  const g = latestOnly(); const a = g.next(); const b = g.next();
  assert.equal(g.current(a), false); assert.equal(g.current(b), true);
  g.stop(); assert.equal(g.current(b), false);
});
test('a second submission while the first runs is ignored; the next one after it runs', async () => {
  const one = once(); let calls = 0; let release!: () => void;
  const slow = () => new Promise<number>(r => { calls++; release = () => r(1); });
  const p1 = one(slow); const p2 = await one(slow);
  assert.deepEqual(p2, { ran: false }); release(); assert.deepEqual(await p1, { ran: true, value: 1 });
  assert.deepEqual(await one(async () => 2), { ran: true, value: 2 }); assert.equal(calls, 1);
});
test('a failing submission frees the lock', async () => {
  const one = once(); await assert.rejects(one(async () => { throw new Error('x'); }));
  assert.deepEqual(await one(async () => 3), { ran: true, value: 3 });
});
test('a remount (StrictMode) lets answers count again; a real unmount drops them', () => {
  const g = latestOnly(); g.stop(); g.start(); const n = g.next(); assert.equal(g.current(n), true);
  g.stop(); assert.equal(g.current(n), false);
});

test('appendOlder: an older page goes below, a row already shown is not doubled, an empty page changes nothing', () => {
  const a = [{ id: 'c1' }, { id: 'c2' }];
  assert.deepEqual(appendOlder(a, [{ id: 'c3' }, { id: 'c2' }]).map(x => x.id), ['c1', 'c2', 'c3']);
  assert.deepEqual(appendOlder(a, []).map(x => x.id), ['c1', 'c2']);
  assert.notEqual(appendOlder(a, []), a);
});
