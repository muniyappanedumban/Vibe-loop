import { test } from 'node:test'; import assert from 'node:assert/strict';
import { newest } from '../src/lib/newest.ts';
const later = () => { let ok!: (x: any) => void, no!: (e: any) => void; const p = new Promise<any>((a, b) => { ok = a; no = b; }); return { p, ok, no }; };
test('the answer to the newest question counts, however late the older one comes', async () => {
  const n = newest(() => 1, () => true); const got: string[] = []; const a = later(), b = later();
  const x = n.ask(a.p, v => got.push(v), e => got.push('err ' + e.message)), y = n.ask(b.p, v => got.push(v)); b.ok('open'); await y; a.ok('solved'); await x; assert.deepEqual(got, ['open']);
  const c = later(), d = later(); const z = n.ask(c.p, v => got.push(v), () => got.push('late error')), w = n.ask(d.p, v => got.push(v), e => got.push(e.message)); c.no(new Error('no')); await z; d.no(new Error('the page is away')); await w; assert.deepEqual(got, ['open', 'the page is away']);
});
test('nothing for another account, nothing for a page that was left, and a broken answer is a failure', async () => {
  let who = 'a'; const n = newest(() => who, w => w === who); const got: string[] = []; const a = later(); const x = n.ask(a.p, v => got.push(v)); who = 'b'; a.ok('mail of a'); await x; assert.deepEqual(got, []);
  const b = later(); const y = n.ask(b.p, v => got.push(v)); n.leave(); b.ok('gone'); await y; assert.deepEqual(got, []);
  await n.ask(Promise.resolve(null as any), r => got.push(r.items), () => got.push('failed')); assert.deepEqual(got, ['failed']);
});
