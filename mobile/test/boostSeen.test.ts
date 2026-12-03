import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeBoostSeen, type SeenEvent } from '../src/lib/boostRules.ts';
const P = { id: 'p1', boostToken: 'tok1', boostSeen: 'drop' };
function rig(reply: () => Promise<unknown> = async () => ({})) {
  let now = 0, n = 0, page: string | null = 'Home'; const jobs: { at: number; f: () => void; id: number }[] = []; const sent: SeenEvent[][] = [];
  const b = makeBoostSeen({ now: () => now, later: (f, ms) => { const j = { at: now + ms, f, id: ++n }; jobs.push(j); return j; }, cancel: t => { const i = jobs.indexOf(t); if (i >= 0) jobs.splice(i, 1); },
    newId: () => `e${++n}`, front: () => page, send: e => { sent.push(e); return reply(); } });
  const run = async (ms: number) => { const end = now + ms; for (;;) { const j = jobs.filter(x => x.at <= end).sort((a, c) => a.at - c.at)[0]; if (!j) break; jobs.splice(jobs.indexOf(j), 1); now = j.at; j.f(); for (let k = 0; k < 5; k++) await Promise.resolve(); } now = end; };
  return { b, sent, run, go: (p: string | null) => { page = p; } };
}
test('on screen for a second: told once, with the token as it came', async () => {
  const r = rig(); r.b.remember([P]); r.b.start('p1'); await r.run(5000); r.b.end('p1'); r.b.start('p1'); await r.run(5000);
  assert.equal(r.sent.length, 1); assert.deepEqual(r.sent[0].map(e => [e.boostId, e.kind]), [['tok1', 'drop']]);
});
test('not told: scrolled past, another page in front, app in the background, no token', async () => {
  const a = rig(); a.b.remember([P]); a.b.start('p1'); await a.run(900); a.b.end('p1'); await a.run(9000); assert.equal(a.sent.length, 0);
  const c = rig(); c.b.remember([P]); c.b.start('p1'); c.go('Comments'); await c.run(9000); assert.equal(c.sent.length, 0);
  const d = rig(); d.b.remember([P]); d.b.start('p1'); d.go(null); await d.run(9000); assert.equal(d.sent.length, 0);
  const e = rig(); e.b.remember([{ id: 'p1' }]); e.b.start('p1'); await e.run(9000); assert.equal(e.sent.length, 0);
});
test('busy or offline: told again with the same event; refused: dropped', async () => {
  let left = 2; const r = rig(async () => { if (left-- > 0) throw Object.assign(new Error('busy'), left ? { status: 503 } : {}); }); r.b.remember([P]); r.b.start('p1'); await r.run(60_000);
  assert.equal(r.sent.length, 3); assert.equal(new Set(r.sent.map(x => x[0].eventId)).size, 1); assert.equal(r.b.waiting().length, 0);
  const off = rig(async () => { throw Object.assign(new Error('off'), { status: 404 }); }); off.b.remember([P]); off.b.start('p1'); await off.run(60_000); assert.equal(off.sent.length, 1);
});
test('a switch of account takes everything with it, also while an answer is on its way', async () => {
  let fail: (e: any) => void = () => {}; const r = rig(() => new Promise((_, no) => { fail = no; })); r.b.remember([P]); r.b.start('p1'); await r.run(4000); assert.equal(r.sent.length, 1);
  r.b.leave(); fail(new Error('offline')); await r.run(60_000); assert.equal(r.sent.length, 1); assert.equal(r.b.waiting().length, 0);
});
test('every list with tokens remembers them; posts, Flicks, the viewer and Blinks report', () => {
  const read = (f: string) => readFileSync(f, 'utf8'); const s = read('src/screens/Social.tsx');
  assert.equal((s.match(/rememberBoosts\(r\.items\)/g) ?? []).length, 3); assert.match(read('src/screens/useWatch.tsx'), /rememberBoosts\(r\.items\)/);
  assert.match(read('src/lib/views.ts'), /viewStart\(postId: string, source: ViewSource\) \{\n  boostStart\(postId\);/); assert.match(read('src/lib/views.ts'), /viewEnd\(postId: string, completed = false\) \{\n  boostEnd\(postId\);/);
  assert.match(s, /rememberBoosts\(\[sp as any\]\); boostStart\(sp\.id\); return \(\) => boostEnd\(sp\.id\)/);
});
