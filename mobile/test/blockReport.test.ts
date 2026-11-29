import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { blockAndReport } from '../src/lib/blockReport.ts';

function deps(block: any, report: any, switchAt?: string) {
  const did: string[] = []; let me = 'a';
  const step = (n: string, x: any) => async () => { did.push(n); await null; if (switchAt === n) me = 'b'; if (x) throw x === 'empty' ? undefined : x; };
  return { did, block: step('block', block), report: step('report', report), account: () => me };
}
test('both', async () => { const d = deps(null, null); assert.deepEqual(await blockAndReport(d), { ok: true, words: 'Blocked & reported' }); assert.deepEqual(d.did, ['block', 'report']); });
test('not confirmed: the report is sent, and it says so', async () => { const d = deps(new Error('They are NOT blocked.'), null); assert.deepEqual(await blockAndReport(d), { ok: false, words: 'They are NOT blocked. The report was sent.' }); assert.deepEqual(d.did, ['block', 'report']); });
test('blocked, not reported', async () => assert.deepEqual(await blockAndReport(deps(null, new Error('x'))), { ok: false, words: 'Blocked. The report wasn’t sent: please try again.' }));
test('neither', async () => assert.deepEqual(await blockAndReport(deps(new Error('NOT blocked.'), new Error('x'))), { ok: false, words: 'NOT blocked. The report wasn’t sent either.' }));
test('a failure without words is a failure too', async () => { assert.deepEqual(await blockAndReport(deps('empty', null)), { ok: false, words: 'Couldn’t confirm the block. The report was sent.' }); assert.equal((await blockAndReport(deps(null, 'empty'))).ok, false); });
test('another account by now: no report as theirs, and never "Blocked"', async () => { for (const e of [null, new Error('x')]) { const d = deps(e, null, 'block'); const r = await blockAndReport(d); assert.equal(r.ok, false); assert.match(r.words, /account was changed/); assert.deepEqual(d.did, ['block']); } });
test('the screen asks for a state, for the other person, and leaves only when both are done', () => {
  const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /edges\/block/); assert.match(s, /blockAndReport\(/); assert.match(s, /setEdge\(\(p, b\) => call\('POST', p, b\), 'block', peer, true\)/);
  assert.match(s, /if \(r\.ok\) navigation\.goBack\(\)/);
});
