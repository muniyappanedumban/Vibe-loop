import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chatSync, keepPlace, SWEEP_MS } from '../src/lib/chatSync.ts';

const row = (n: number, x: any = {}) => ({ id: `m${String(n).padStart(4, '0')}`, at: n, ...x });
const range = (a: number, b: number) => Array.from({ length: Math.max(0, b - a + 1) }, (_, i) => row(a + i));
const tick = () => new Promise(r => setTimeout(r, 0));
/** A chat on a server; `gate` holds answers back so the test decides the order they arrive in. */
function rig(n: number) {
  const r: any = { srv: range(1, n), list: [] as any[], more: undefined, acc: 'a', calls: [] as any[], hold: false, waiting: [] as any[], fail: 0 };
  const answer = (cur: any) => r.srv.filter((m: any) => !cur || m.at < cur.at).slice(-100);
  r.s = chatSync<any>({ get: () => r.list, set: (_, l, o) => { r.list = l; r.more = o; }, older: () => r.more, account: () => r.acc, random: () => 0.5,
    page: (_, cur) => { r.calls.push(cur?.at ?? 'new'); const a = answer(cur); if (r.fail-- > 0) return Promise.reject(new Error('net')); r.fail = 0;
      return r.hold ? new Promise(res => r.waiting.push(() => res(a))) : Promise.resolve(a); } });
  r.span = () => [r.list[0]?.at, r.list.at(-1)?.at, r.list.length];
  return r;
}
async function loaded3() { const r = rig(400); await r.s.open('c'); await r.s.loadOlder('c'); await r.s.loadOlder('c'); assert.deepEqual(r.span(), [101, 400, 300]); return r; }

test('reconnect: an event during the resync does not replace the list, and both finish', async () => {
  const r = await loaded3(); r.srv.push(row(401)); r.s.markStale(); r.hold = true;
  const a = r.s.resync('c'); await tick(); r.srv.push(row(402)); const b = r.s.open('c'), b2 = r.s.open('c');
  while (r.waiting.length) { r.waiting.shift()(); await tick(); await tick(); }
  r.hold = false; await Promise.all([a, b, b2]); assert.deepEqual(r.span(), [101, 402, 302]);
});
test('reconnect: the event first, then the resync, keeps the loaded history', async () => {
  const r = await loaded3(); r.srv.push(row(401)); r.s.markStale();
  await Promise.all([r.s.open('c'), r.s.resync('c')]); await tick(); assert.deepEqual(r.span(), [101, 401, 301]);
});
test('polling every few seconds cannot starve a slow resync', async () => {
  const r = await loaded3(); r.srv = r.srv.filter((m: any) => m.at !== 150); r.hold = true; const p = r.s.resync('c'); let done = false; p.then(() => { done = true; });
  for (let i = 0; i < 6 && !done; i++) { r.s.open('c').catch(() => {}); r.waiting.shift()?.(); await tick(); await tick(); }
  assert.ok(done); assert.equal(r.list.some((m: any) => m.at === 150), false);
});
test('a failed resync keeps the list; the next good load retries it', async () => {
  const r = await loaded3(); r.srv = r.srv.filter((m: any) => m.at !== 120); r.s.markStale(); r.fail = 1;
  await assert.rejects(r.s.resync('c')); assert.equal(r.list.length, 300);
  await r.s.open('c'); await tick(); await tick(); await tick(); assert.deepEqual(r.span(), [101, 400, 299]);
});
test('a slower, older newest-page answer cannot undo a newer one', async () => {
  const r = rig(50); r.hold = true; const a = r.s.open('c'); r.srv.push(row(51)); const b = r.s.open('c');
  r.waiting[1](); await b; r.waiting[0](); await a; assert.deepEqual(r.span(), [1, 51, 51]);
});
test('a live delete during a resync is not overwritten by the page read before it', async () => {
  const r = await loaded3(); r.hold = true; const p = r.s.resync('c'); await tick();
  r.s.put('c', row(150, { deleted: true })); while (r.waiting.length) { r.waiting.shift()(); await tick(); await tick(); } await p;
  assert.equal(r.list.find((m: any) => m.at === 150).deleted, true);
});
test('saved rows that no longer exist are dropped on first load; another account never gets the answer', async () => {
  const r = rig(400); r.list = range(200, 400).filter(m => m.at !== 350); await r.s.open('c'); assert.deepEqual(r.span(), [301, 400, 100]);
  const q = rig(5); q.hold = true; const p = q.s.open('c'); q.acc = 'b'; q.waiting[0](); await p; assert.deepEqual(q.list, []);
});
test('an empty chat and an exact page end cleanly', async () => {
  const e = rig(0); await e.s.open('c'); assert.equal(e.more, false); await e.s.loadOlder('c'); assert.equal(e.calls.length, 1);
  const x = rig(100); await x.s.open('c'); assert.equal(x.more, true); await x.s.loadOlder('c'); assert.equal(x.more, false); assert.equal(x.list.length, 100);
});
test('the socket-down refresh asks for one page at a time and backs off', async () => {
  const r = await loaded3(); r.calls.length = 0; assert.equal(await r.s.sweep('c', 1), true); assert.equal(r.calls.length, 1);
  assert.equal(await r.s.sweep('c', 2), false); assert.equal(await r.s.sweep('c', 1 + SWEEP_MS), true);
  r.fail = 1; await r.s.sweep('c', 1e9); assert.equal(await r.s.sweep('c', 1e9 + SWEEP_MS), false); assert.equal(await r.s.sweep('c', 1e9 + 2 * SWEEP_MS), true);
});
test('a delete on an older page shows up through the refresh', async () => {
  const r = await loaded3(); r.srv = r.srv.filter((m: any) => ![120, 250].includes(m.at)); for (let t = 1; t < 4; t++) await r.s.sweep('c', t * 1e9);
  assert.equal(r.list.some((m: any) => m.at === 250 || m.at === 120), false); assert.equal(r.list.length, 298);
});
test('the reading place moves with rows added or removed above', () => { assert.equal(keepPlace(500, 1000, 1400), 900); assert.equal(keepPlace(500, 1000, 900), 400); assert.equal(keepPlace(50, 1000, 900), 0); });
test('a refresh that fails on its own (no dropped connection) is also retried', async () => {
  const r = await loaded3(); r.srv = r.srv.filter((m: any) => m.at !== 120); r.fail = 1;
  await assert.rejects(r.s.resync('c')); await r.s.open('c'); await tick(); await tick(); await tick(); assert.equal(r.list.some((m: any) => m.at === 120), false);
});
