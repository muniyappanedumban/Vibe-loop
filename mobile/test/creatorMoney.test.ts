import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { costReady, linkReady, monthBy, monthName, monthNow, shareReady, slotReady, slotWhen, pct } from '../src/lib/creatorMoney.ts';
const part = (bps: number) => ({ userId: 'x', bps, accepted: false });
test('months step over a year and are the server’s (UTC)', () => { assert.equal(monthBy('2026-01', -1), '2025-12'); assert.equal(monthBy('2026-12', 1), '2027-01'); assert.equal(monthNow(Date.UTC(2026, 11, 31, 23, 59)), '2026-12'); assert.match(monthName('2026-12'), /December 2026/); });
test('a cost is rupees in, paise out', () => { assert.deepEqual(costReady('2026-12', '1,250.50', ' mic '), { ok: true, body: { month: '2026-12', amount: 125050, note: 'mic' } }); for (const a of ['', '0', '-5', 'x', '1000000.01']) assert.equal(costReady('2026-12', a, '').ok, false, a); });
test('links: what the server takes', () => { assert.equal(linkReady('Tee', 'https://shop.example.in/tee').ok, true); for (const u of ['http://x.in', 'https://x', 'https://x .in', 'javascript:alert(1)', 'https://a.in/' + 'x'.repeat(300)]) assert.equal(linkReady('Tee', u).ok, false, u); assert.equal(linkReady(' ', 'https://a.in').ok, false); });
test('a session: time, length and price', () => {
  const now = new Date(2026, 11, 3, 12).getTime(); const r = slotReady('Review', '04-12-2026 18:30', '30', '500', now);
  assert.deepEqual(r, { ok: true, body: { title: 'Review', startAt: new Date(2026, 11, 4, 18, 30).getTime(), minutes: 30, price: 50000 } });
  for (const [w, m, p] of [['03-12-2026 12:30', '30', '500'], ['31-02-2027 10:00', '30', '500'], ['04-12-2026 18:30', '14', '500'], ['04-12-2026 18:30', '30.5', '500'], ['04-12-2026 18:30', '30', '0.5']]) assert.equal(slotReady('R', w, m, p, now).ok, false, w + m + p);
  assert.match(slotWhen({ startAt: Date.UTC(2026, 11, 4, 13), minutes: 30 }), /4 Dec 2026.*6:30.*India time.*30 minutes/);
});
test('shares: the creator keeps 10 percent', () => { assert.deepEqual(shareReady('12.5 %', []), { ok: true, body: 1250 }); assert.equal(shareReady('50', [part(4000)]).ok, true); assert.equal(shareReady('50.01', [part(4000)]).ok, false); for (const s of ['0', '91', '-1', 'x', '']) assert.equal(shareReady(s, []).ok, false, s); assert.equal(pct(1250), '12.5%'); });
test('switched: the rows and the profile part are hidden while off; the refund rule stands before every pay button', () => {
  const f = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'); const s = f('../src/screens/CreatorSales.tsx'), earn = f('../src/screens/Earn.tsx');
  assert.match(earn, /books \? <Row/); assert.match(earn, /sales \? <Row/); assert.match(s, /return useSales\(\) \? <Shelf/);
  for (const path of ['/support`', '/book`']) assert.ok(s.includes(path)); assert.equal((s.match(/<RefundRule creatorId/g) ?? []).length, 2); assert.doesNotMatch(s, /Linking\.openURL/);
});
