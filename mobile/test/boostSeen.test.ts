import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { boostCount, boostViews, campaignCounts, makeBoostSeen, type SeenEvent } from '../src/lib/boostRules.ts';
const P = { id: 'p1', boostToken: 'tok1', boostSeen: 'drop' };
function rig(reply: () => Promise<unknown> = async () => ({})) {
  let now = 0, n = 0, page = 'Home', clear = true; const jobs: { at: number; f: () => void; id: number }[] = []; const sent: SeenEvent[][] = [];
  const b = makeBoostSeen({ now: () => now, later: (f, ms) => { const j = { at: now + ms, f, id: ++n }; jobs.push(j); return j; }, cancel: t => { const i = jobs.indexOf(t); if (i >= 0) jobs.splice(i, 1); },
    newId: () => `e${++n}`, page: () => page, clear: () => clear, send: e => { sent.push(e); return reply(); } });
  const run = async (ms: number) => { const end = now + ms; for (;;) { const j = jobs.filter(x => x.at <= end).sort((a, c) => a.at - c.at)[0]; if (!j) break; jobs.splice(jobs.indexOf(j), 1); now = Math.max(now, j.at); j.f(); for (let k = 0; k < 5; k++) await Promise.resolve(); } now = Math.max(now, end); };
  return { b, sent, run, go: (p: string) => { page = p; b.check(); }, cover: (c: boolean) => { clear = !c; b.check(); }, sleep: (ms: number) => { now += ms; } };
}
const shown = (reply?: () => Promise<unknown>) => { const r = rig(reply); r.b.remember('feed', [P], true); r.b.start('p1', 'feed'); return r; };
test('on screen for a second: told once, with the token as it came', async () => {
  const r = shown(); await r.run(5000); r.b.end('p1'); r.b.start('p1', 'feed'); await r.run(5000);
  assert.equal(r.sent.length, 1); assert.deepEqual(r.sent[0].map(e => [e.boostId, e.kind]), [['tok1', 'drop']]);
});
test('scrolled past, another page in front, covered or in the background: not told', async () => {
  const a = shown(); await a.run(900); a.b.end('p1'); await a.run(9000); assert.equal(a.sent.length, 0);
  const c = shown(); c.go('Comments'); await c.run(9000); assert.equal(c.sent.length, 0);
  const d = shown(); d.cover(true); await d.run(9000); assert.equal(d.sent.length, 0);
});
test('away and back within a second starts a new second', async () => {
  for (const [out, back] of [['cover', 'cover'], ['go', 'go']] as const) { const r = shown(); await r.run(200); out === 'cover' ? r.cover(true) : r.go('Comments'); await r.run(300); back === 'cover' ? r.cover(false) : r.go('Home');
    await r.run(800); assert.equal(r.b.waiting().length, 0, out); await r.run(300); assert.equal(r.b.waiting().length, 1, out); }
});
test('a timer the phone held back does not count; the next full second does', async () => {
  const r = shown(); await r.run(200); r.sleep(3_600_000); await r.run(0); assert.equal(r.b.waiting().length, 0); await r.run(1000); assert.equal(r.b.waiting().length, 1);
});
test('the same post outside the list that brought the token is an ordinary view', async () => {
  const a = rig(); a.b.remember('feed', [P], true); a.b.start('p1', 'other'); await a.run(9000); assert.equal(a.sent.length, 0);
  const c = rig(); c.b.remember('feed', [P], true); c.b.remember('feed', [{ id: 'p1' }], true); c.b.start('p1', 'feed'); await c.run(9000); assert.equal(c.sent.length, 0);   // came back without a token
  const d = rig(); d.b.remember('feed', [{ id: 'p1' }], true); d.b.remember('feed', [P], false); d.b.start('p1', 'feed'); await d.run(9000); assert.equal(d.sent.length, 0);   // the ordinary card is the one on screen
  const f = shown(); await f.run(500); f.b.forget('feed'); await f.run(9000); assert.equal(f.sent.length, 0);   // its page closed
  const e = shown(); await e.run(500); e.b.drop('feed'); await e.run(9000); assert.equal(e.sent.length, 0);   // the list went away during the second
});
test('busy or offline: told again with the same event; refused: dropped', async () => {
  let left = 2; const r = shown(async () => { if (left-- > 0) throw Object.assign(new Error('busy'), left ? { status: 503 } : {}); }); await r.run(60_000);
  assert.equal(r.sent.length, 3); assert.equal(new Set(r.sent.map(x => x[0].eventId)).size, 1); assert.equal(r.b.waiting().length, 0);
  const off = shown(async () => { throw Object.assign(new Error('off'), { status: 404 }); }); await off.run(60_000); assert.equal(off.sent.length, 1);
});
test('a switch of account takes everything with it, also while an answer is on its way', async () => {
  let fail: (e: any) => void = () => {}; const r = shown(() => new Promise((_, no) => { fail = no; })); await r.run(4000); assert.equal(r.sent.length, 1);
  r.b.leave(); fail(new Error('offline')); await r.run(60_000); assert.equal(r.sent.length, 1); assert.equal(r.b.waiting().length, 0);
});
test('every list with tokens remembers them under its own name, and forgets them when it is emptied or fails', () => {
  const read = (f: string) => readFileSync(f, 'utf8'); const s = read('src/screens/Social.tsx'), w = read('src/screens/useWatch.tsx');
  assert.equal((s.match(/rememberBoosts\('feed', r\.items, !cursor\)/g) ?? []).length, 1); assert.equal((s.match(/rememberBoosts\('flicks', r\.items[,.]/g) ?? []).length, 2);
  assert.match(s, /rememberBoosts\('flicks', srv\.items as any, true\); return; \} dropBoosts\('flicks'\); load\(\)/);      // a tab found again as it was left: the server's own cards, with their tokens
  assert.match(s, /r\.items\.filter\(\(p: any\) => !keep\.some\(q => q\.id === p\.id\)\), !cursor\)/);      // never for the phone's own copy that stayed on the screen
  assert.equal((s.match(/dropBoosts\('feed'\)/g) ?? []).length, 2); assert.equal((s.match(/dropBoosts\('flicks'\)/g) ?? []).length, 2);
  assert.match(w, /gen\.current\+\+; forgetBoosts\(mine\); \}, \[\]\)/); assert.match(w, /rememberBoosts\(mine, r\.items\.filter\(\(q: any\) => q\.id !== p\?\.id\), !cursor\)/); assert.match(read('src/components/WatchFeed.tsx'), /viewStart\(id, 'feed', list\)/);
  assert.match(s, /rememberBoosts\('blink', \[sp as any\], true\); boostStart\(sp\.id, 'blink'\); return \(\) => boostEnd\(sp\.id\)/);
  assert.match(read('src/lib/views.ts'), /boostStart\(postId, list\)/); assert.match(read('src/lib/boostSeen.ts'), /addEventListener\('change', b\.check\); useRoute\.subscribe\(b\.check\)/);
});
test('a hidden boost count says "fewer than 50", never 0; a real or missing count is a number', () => {
  assert.equal(boostCount(null), 'fewer than 50'); assert.equal(boostCount(0), '0'); assert.equal(boostCount(73), '73'); assert.equal(boostCount(undefined), '0');
  assert.equal(boostViews(null), 'Hidden'); assert.equal(boostViews(120), '120'); assert.match(readFileSync('src/screens/Boost.tsx', 'utf8'), /boostViews\(b\.paid\?\.impressions\)/);
  assert.doesNotMatch(readFileSync('src/screens/Boost.tsx', 'utf8'), /(reach|impressions) \?\? 0/);
});
test('an advertiser\'s hidden campaign numbers never read as 0 or "No delivery yet"', () => {
  const s = readFileSync('src/screens/Business.tsx', 'utf8'); assert.doesNotMatch(s, /c\.(impressions|clicks|reach) \?\? 0/); assert.match(s, /!c\.byDay\?\.length && c\.impressions === null \?/); assert.equal(boostViews(1200), '1,200');
  const none = { impressions: null, clicks: null, reach: null };
  assert.deepEqual(campaignCounts({ ...none, startAt: 10, spent: 0 }, 5), { impressions: '0', clicks: '0', reach: '0' });
  assert.deepEqual(campaignCounts({ ...none, startAt: 1, spent: 0 }, 5), { impressions: 'Hidden', clicks: 'Hidden', reach: 'fewer than 50' });
});
