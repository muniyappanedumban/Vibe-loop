// Badminton on two phones: both always agree on the score, whatever the delay, and the match ends the same way on both.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { badNew, badEvent, badApply, hit, step, reach, type Bad, type Shot } from '../src/lib/games16/badminton';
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
for (const delay of [0, 0.15, 0.6]) test(`both phones agree with a delay of ${delay} s`, () => {
  const [a, b] = match(delay, 0.9); assert.ok(a.winner != null, `not finished: ${a.score}`); assert.deepEqual(a.score, [...b.score].reverse()); assert.equal(a.winner, 1 - b.winner!); assert.ok(Math.max(...a.score) >= 21);
});
test('a malformed message changes nothing', () => { const s = { ...badNew(), friend: true }; for (const v of [[], [1], [0, 0, 5, -1], [0, 0, 0, -1, 9, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, NaN]]) assert.equal(badApply(s, v), s); });
