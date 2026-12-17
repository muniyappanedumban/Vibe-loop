import { test } from 'node:test'; import assert from 'node:assert/strict';
import { clean, makeEngine, toMessages } from '../src/lib/rjiEngine.ts';
const wait = (ms: number) => new Promise(r => setTimeout(r, ms));
function fake() {
  const log: string[] = []; let busy = 0, most = 0, stop: (() => void) | null = null;
  const init = async (p: any) => { log.push('open ' + p.model); return { completion: (q: any) => new Promise<any>(done => { busy++; most = Math.max(most, busy); const end = (t: string) => { busy--; done({ text: t }); }; stop = () => end('cut');
    if (q.messages.at(-1).content !== 'hang') setTimeout(() => end('hi ' + q.messages.at(-1).content), 5); }), stopCompletion: async () => { stop?.(); }, release: async () => { log.push('release'); } }; };
  return { log, init, most: () => most };
}
test('the words reach the model in order, and its own thinking is never shown', () => {
  assert.deepEqual(toMessages('S', [{ from: 'user', text: 'a' }, { from: 'rji', text: 'b' }, { from: 'user', text: ' ' }]), [{ role: 'system', content: 'S' }, { role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]);
  assert.equal(clean('<think>hmm</think> Yes.'), 'Yes.'); assert.equal(clean('<think>cut off'), '');
});
test('one question at a time, put away when idle, opened again by the next question', async () => {
  const f = fake(); const e = makeEngine(f.init as any, 200); await e.load('m'); const ask = (t: string) => e.complete('S', [{ from: 'user', text: t }], 50);
  assert.deepEqual(await Promise.all([ask('1'), ask('2')]), ['hi 1', 'hi 2']); assert.equal(f.most(), 1);
  await wait(500); assert.deepEqual(f.log, ['open m', 'release']); assert.equal(await ask('3'), 'hi 3'); assert.equal(f.log.at(-1), 'open m');
  await e.unload(); assert.equal(f.log.at(-1), 'release'); await assert.rejects(ask('4'));
});
test('an answer that takes too long is stopped', async () => { const f = fake(); const e = makeEngine(f.init as any, 20, 15); await e.load('m'); assert.equal(await e.complete('S', [{ from: 'user', text: 'hang' }], 50), 'cut'); await e.unload(); });
