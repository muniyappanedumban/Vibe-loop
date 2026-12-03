// Badminton and Volleyball on two phones: both always agree on the score, whatever the delay, and the match ends the same way on both.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { BAD_LIVE, badNew, badEvent, badApply, hit, step, reach, type Bad, type Shot } from '../src/lib/games16/badminton';
function match(delay: number, lazy: number) {
  const S: Bad[] = [0, 1].map(i => ({ ...badNew(), friend: true, server: i as 0 | 1 })); const mail: { to: number; at: number; v: number[] }[] = []; let seed = 5; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  let t = 0; const put = (i: number, n: Bad) => { const ev = badEvent(S[i], n); S[i] = n; if (ev) mail.push({ to: 1 - i, at: t + delay, v: ev }); };
  for (let k = 0; k < 60 * 3000 && (S[0].winner == null || S[1].winner == null); k++) { t = k / 60;
    for (let i = mail.length - 1; i >= 0; i--) if (mail[i].at <= t) { const [m] = mail.splice(i, 1); S[m.to] = badApply(S[m.to], m.v); }
    for (const i of [0, 1]) { const s = S[i]; const f = s.sh; let mv = 0, fw = 0;
      if (f && f.by === 1) { mv = Math.sign(Math.abs(f.tx - s.me.x) < 0.02 ? 0 : f.tx - s.me.x); fw = Math.sign(Math.abs(f.ty - s.me.y) < 0.02 ? 0 : f.ty - s.me.y); }
      if ((!s.sh && s.server === 0) || (reach(s, 0) && rnd() > lazy)) put(i, hit(s, (['clear', 'drop', 'drive'] as Shot[])[Math.floor(rnd() * 3)], rnd()));
      put(i, step(S[i], 1 / 60, mv, fw)); } }
  return S;
}
for (const delay of [0, 0.15, 0.6]) test(`badminton: both phones agree with a delay of ${delay} s`, () => {
  const [a, b] = match(delay, 0.9); assert.ok(a.winner != null, `not finished: ${a.score}`); assert.deepEqual(a.score, [...b.score].reverse()); assert.equal(a.winner, 1 - b.winner!); assert.ok(Math.max(...a.score) >= 21);
});
test('a malformed message changes nothing', () => { const s = { ...badNew(), friend: true }; for (const v of [[], [1], [0, 0, 5, -1], [0, 0, 0, -1, 9, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, NaN]]) assert.equal(badApply(s, v), s); });

import { vbNew, vbEvent, vbApply, VB_LIVE, play, step as vbStep, canTouch, ballAt, type VB } from '../src/lib/games16/volleyball';
function volley(delay: number, lazy: number) {
  const S: VB[] = [VB_LIVE.start(true), VB_LIVE.start(false)]; const mail: { to: number; at: number; n: number; v: number[] }[] = []; let seed = 9; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  let t = 0; const put = (i: number, n: VB) => { const ev = vbEvent(S[i], n); S[i] = n; if (ev) mail.push({ to: 1 - i, at: t + delay, n: mail.length, v: ev }); };
  for (let k = 0; k < 60 * 6000 && (S[0].winner == null || S[1].winner == null); k++) { t = k / 60;
    while (mail.length && mail[0].at <= t) { const m = mail.shift()!; S[m.to] = vbApply(S[m.to], m.v); }
    for (const i of [0, 1]) { const s = S[i]; const b = s.ball; let mv = 0, fw = 0;
      if (b && b.side === 0 && b.by !== 0) { mv = Math.abs(b.tx - s.pl[0].x) < 0.02 ? 0 : Math.sign(b.tx - s.pl[0].x); fw = Math.abs(b.ty - s.pl[0].y) < 0.02 ? 0 : Math.sign(b.ty - s.pl[0].y); }
      if (!b && s.server === 0) put(i, play(s, 'serve', rnd())); else if (b && b.side === 0 && canTouch(s, 0) && rnd() > lazy) put(i, play(s, s.touches < 1 ? 'bump' : ballAt(s)!.z > 1 && s.pl[0].y < 0.66 ? 'spike' : 'tip', 0.1 + rnd() * 0.8));
      put(i, vbStep(S[i], 1 / 60, mv, fw)); } }
  return S;
}
for (const delay of [0, 0.15, 0.6]) test(`volleyball: both phones agree with a delay of ${delay} s`, () => {
  const [a, b] = volley(delay, 0.95); assert.ok(a.winner != null, `not finished: ${a.score}`); assert.deepEqual(a.score, [...b.score].reverse()); assert.equal(a.winner, 1 - b.winner!); assert.ok(Math.max(...a.score) >= 15);
});
test('volleyball: a malformed message changes nothing', () => { const s = vbNew(); for (const v of [[], [0, 0, 5, -1], Array(15).fill(9), Array(15).fill(NaN)]) assert.equal(vbApply(s, v), s); });

test('badminton: lost messages and a phone restarting in the middle change nothing', () => {
  type Talk = { n: number; held: { n: number; v: number[] } | null }; const S: Bad[] = [BAD_LIVE.start(true), BAD_LIVE.start(false)]; const T: Talk[] = [{ n: 0, held: null }, { n: 0, held: null }]; const saved = ['', '']; let restarts = 0;
  const mail: { to: number; at: number; m: { n: number; v: number[] } }[] = []; let seed = 3; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647; let t = 0;
  const post = (i: number) => { if (rnd() > 0.3) mail.push({ to: 1 - i, at: t + 0.1, m: T[i].held! }); }; const keep = (i: number) => { saved[i] = JSON.stringify({ t: T[i], s: S[i] }); };
  const put = (i: number, n: Bad) => { const ev = badEvent(S[i], n); S[i] = n; if (ev) { const k = T[i].n + 1; T[i] = { n: k, held: { n: k, v: ev } }; post(i); keep(i); } };
  for (let k = 0; k < 60 * 6000 && (S[0].winner == null || S[1].winner == null); k++) { t = k / 60;
    while (mail.length && mail[0].at <= t) { const { to, m } = mail.shift()!; if (m.n > T[to].n) { T[to] = { n: m.n, held: null }; S[to] = badApply(S[to], m.v); keep(to); } }
    if (k % 60 === 0) for (const i of [0, 1]) if (T[i].held) post(i);
    if (k % 997 === 0 && k) { const i = restarts++ % 2; if (saved[i]) { const o = JSON.parse(saved[i]); T[i] = o.t; S[i] = o.s; } }
    for (const i of [0, 1]) { const s = S[i]; if ((!s.sh && s.server === 0) || (reach(s, 0) && rnd() > 0.9)) put(i, hit(s, 'clear', rnd())); put(i, step(S[i], 1 / 60)); } }
  assert.ok(restarts > 2); assert.ok(S[0].winner != null, `not finished: ${S[0].score} ${S[1].score}`); assert.deepEqual(S[0].score, [...S[1].score].reverse());
});
