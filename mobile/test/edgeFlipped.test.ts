import { test } from 'node:test';
import assert from 'node:assert/strict';
import { setEdgeFor, type EdgeKind } from '../src/lib/edgeCore.ts';

/** A server that turns over: the answers in order; 'lost', a number (refused) or {on}. `switchAt`: the account changes after that many requests. */
function server(answers: any[], switchAt?: number) {
  let n = 0, me = 'a'; const sent: string[] = [];
  const post = async (path: string, b: { on: boolean }) => { sent.push(`${me} ${path} ${b.on}`); const x = answers[n++]; await null; if (switchAt === n) me = 'b'; if (x === 'lost') throw new Error('network'); if (typeof x === 'number') throw Object.assign(new Error('refused'), { status: x }); return x; };
  return { sent, ask: (kind: EdgeKind, want: boolean, id: string) => setEdgeFor(() => me, post as any, kind, id, want) };
}
const off = { on: false }, on = { on: true }; let k = 0; const id = () => `p${++k}`;
const words = async (p: Promise<unknown>) => { try { await p; return 'ok'; } catch (e: any) { return e.message as string; } };
for (const [kind, w] of [['block', 'UNBLOCKED'], ['restrict', 'UNRESTRICTED']] as [EdgeKind, string][]) {
  const says = `They may be ${w} now. Please check.`;
  test(`${kind}: turned over, then lost`, async () => { const s = server([off, 'lost']); assert.equal(await words(s.ask(kind, true, id())), says); assert.equal(s.sent.length, 2); });
  test(`${kind}: turned over, then another account: nothing is sent as theirs`, async () => { const s = server([off, on], 1); assert.equal(await words(s.ask(kind, true, id())), says); assert.equal(s.sent.length, 1); });
  test(`${kind}: turned over, then refused`, async () => { const s = server([off, 403]); assert.equal(await words(s.ask(kind, true, id())), says); });
  test(`${kind}: turned over, then confirmed`, async () => { const s = server([off, on]); assert.equal(await words(s.ask(kind, true, id())), 'ok'); assert.equal(s.sent.length, 2); });
  test(`${kind}: turned over every time`, async () => assert.equal(await words(server([off, off, off]).ask(kind, true, id())), says));
  test(`${kind}: an answer nobody can read after it was turned over`, async () => { for (const x of [{}, null, { on: 'yes' }]) assert.equal(await words(server([off, x, x]).ask(kind, true, id())), says); });
  test(`${kind}: not turned over: the words stay as they were`, async () => {
    assert.match(await words(server(['lost']).ask(kind, true, id())), /as far as we know/); assert.equal(await words(server([403]).ask(kind, true, id())), 'refused');
    assert.match(await words(server([{}, {}, {}]).ask(kind, true, id())), /as far as we know/); assert.match(await words(server([{}, on], 1).ask(kind, true, id())), /account was changed/);
  });
  test(`${kind}: taking it off never says so`, async () => { for (const a of [[on, 'lost'], [on, on, on], [on, 403]]) assert.doesNotMatch(await words(server(a).ask(kind, false, id())), /may be UN/); });
}
test('a follow or a save that is off has nothing to fear', async () => { for (const kind of ['follow', 'save', 'join', 'remind'] as EdgeKind[]) assert.doesNotMatch(await words(server([off, 'lost']).ask(kind, true, id())), /may be UN/); });
