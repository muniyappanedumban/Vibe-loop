import test from 'node:test';
import assert from 'node:assert/strict';
import { sendOldest } from '../src/lib/inOrder.ts';
type Live = { n: number; v: number[] };
const two = () => ({ current: { n: 6, held: { n: 6, v: [2] }, wait: [{ n: 5, v: [1] }, { n: 6, v: [2] }] } as any });
const run = async (from: any, answers: (number | 0)[]) => { const sent: number[] = [], no: [number, number][] = []; let go = true;
  while (go) go = await sendOldest(from, async (m: Live) => { sent.push(m.n); const s = answers.shift(); if (s) throw { status: s }; if (s === undefined) throw new Error('offline'); }, (m, later) => { no.push([m.n, later.length]); });
  return { sent, no }; };

test('events go one after another; without an answer the same one is sent again', async () => {
  const f = two(); assert.deepEqual((await run(f, [0])).sent, [5, 6]); assert.equal(f.current.wait.length, 1);      // the second got no answer
  assert.deepEqual((await run(f, [0])).sent, [6]); assert.deepEqual([f.current.wait.length, f.current.held.n], [0, 6]);
});
test('a refused event takes the later ones with it; when the other phone was first, mine are dropped', async () => {
  const f = two(); const r = await run(f, [422]); assert.deepEqual([r.sent, r.no, f.current.wait], [[5], [[5, 1]], []]);
  const g = two(); const q = await run(g, [409]); assert.deepEqual([q.sent, q.no, g.current], [[5], [], { n: 4, held: null }]);
});
test('an answer that comes after the other phone’s newer event changes nothing', async () => {
  const f = two(); const now = { n: 9, held: null }; await sendOldest(f, async () => { f.current = now; throw { status: 422 }; }, () => assert.fail()); assert.equal(f.current, now);
});
