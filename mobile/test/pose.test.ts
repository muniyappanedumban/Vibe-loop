import test from 'node:test'; import assert from 'node:assert/strict';
import { angle, begin, holds, MOVES, poseStep, posed, type MoveId, type Points, type Run } from '../src/engines/poseRules.ts';
type P = [number, number]; const rad = (d: number) => (d * Math.PI) / 180;
/** A drawn body: standing, knees bent by `k` degrees each, arms lifted to `a` degrees from the hip line, feet `w` apart. Millimetres, down is plus. */
function man({ kl = 175, kr = 175, al = 12, ar = 12, w = 260 }: Partial<Record<'kl' | 'kr' | 'al' | 'ar' | 'w', number>> = {}): Points {
  const p: Points = Array.from({ length: 33 * 4 }, (_, i) => (i % 4 === 3 ? 90 : 0)), put = (i: number, [x, y]: P, z = 0) => { p[i * 4] = x; p[i * 4 + 1] = y; p[i * 4 + 2] = z; };
  for (const [s, sh, elb, wr, hip, kn, an, k, a] of [[-1, 11, 13, 15, 23, 25, 27, kl, al], [1, 12, 14, 16, 24, 26, 28, kr, ar]] as const) {
    put(hip, [s * 110, 0]); put(sh, [s * 110, -480]); const h = rad(a), e: P = [s * 110 + s * Math.sin(h) * 280, -480 + Math.cos(h) * 280]; put(elb, e); put(wr, [e[0] + s * Math.sin(h) * 250, e[1] + Math.cos(h) * 250]);
    const t = rad((180 - k) / 2); const x = s * (w / 2); put(kn, [(x + s * 110) / 2, Math.cos(t) * 420], -Math.sin(t) * 420); put(an, [x, Math.cos(t) * 420 * 2], 0);
  }
  return p;
}
const play = (id: MoveId, l: Points[], t0 = 1000, every = 83, from: Run = begin()) => { let run = from, reps = 0, tips: string[] = []; l.forEach((p, i) => { const r = poseStep(id, run, p, t0 + i * every); run = r.run; if (r.rep) reps++; if (r.tip) tips.push(r.tip); }); return { run, reps, tips }; };
/** From a to b and back, n times. */
const wave = (n: number, f: (part: number) => Points, len = 24) => Array.from({ length: n * len + 4 }, (_, i) => f(i >= n * len ? 0 : (1 - Math.cos((i / len) * 2 * Math.PI)) / 2));

test('the angles of the drawn body are the ones it was drawn with', () => { const p = man({ kl: 90, al: 90 }); assert.ok(Math.abs(angle(p, 23, 25, 27) - 90) < 4, String(angle(p, 23, 25, 27))); assert.ok(Math.abs(angle(p, 23, 11, 15) - 90) < 2); });
test('squats, lunges, arms and jumping jacks are counted, each once', () => {
  assert.equal(play('squat', wave(5, x => man({ kl: 175 - x * 85, kr: 175 - x * 85 }))).run.n, 5);
  assert.equal(play('lunge', wave(4, x => man({ kl: 175 - x * 85, kr: 175 - x * 65 }))).run.n, 4);
  assert.equal(play('arms', wave(6, x => man({ al: 12 + x * 155, ar: 12 + x * 155 }))).run.n, 6);
  assert.equal(play('jack', wave(3, x => man({ al: 12 + x * 155, ar: 12 + x * 155, w: 190 + x * 420 }))).run.n, 3);
});
test('half a squat is no squat, and the coach says so; standing still counts nothing', () => {
  const r = play('squat', wave(3, x => man({ kl: 175 - x * 48, kr: 175 - x * 48 }))); assert.equal(r.run.n, 0); assert.ok(r.tips.includes('lower'));
  assert.equal(play('squat', Array(200).fill(man())).run.n, 0);
  assert.equal(play('jack', wave(3, x => man({ al: 12 + x * 155, ar: 12 + x * 155 }))).run.n, 0);
});
test('shaking or a wrong look does not count', () => { const l = Array(60).fill(0).map((_, i) => (i % 15 === 7 ? man({ kl: 80, kr: 80 }) : man())); assert.equal(play('squat', l).run.n, 0); });
test('poses: right, wrong with the reason, and the time goes on over a short wobble', () => {
  const tree = man({ kl: 60 }), good: [MoveId, Points][] = [['tree', tree], ['mountain', man({ al: 170, ar: 170 })], ['warrior', man({ kl: 110, al: 90, ar: 90, w: 900 })], ['chair', man({ kl: 115, kr: 115, al: 160, ar: 160 })]];
  for (const [id, p] of good) assert.equal(posed(id, p)?.ok, true, `${id} ${JSON.stringify(posed(id, p))}`);
  assert.equal(posed('tree', man())?.tip, 'knee'); assert.equal(posed('mountain', man())?.tip, 'arms'); assert.equal(posed('warrior', man({ kl: 110, al: 90, ar: 90 }))?.tip, 'apart'); assert.equal(posed('chair', man({ al: 160, ar: 160 }))?.tip, 'lower'); assert.equal(posed('plank', man())?.tip, 'side');
  const h = play('tree', [...Array(24).fill(tree), ...Array(3).fill(man()), ...Array(24).fill(tree)]); assert.ok(h.run.held > 3500 && h.run.held < 4300, String(h.run.held));
  const fell = play('tree', [...Array(24).fill(tree), ...Array(20).fill(man()), ...Array(6).fill(tree)]); assert.ok(fell.run.held < 600 && fell.run.top > 1500, JSON.stringify(fell.run));
});
test('lying down: push-ups and the plank', () => {
  // the standing body turned on its side: x and y change places
  const lie = (p: Points) => { const q = [...p]; for (let i = 0; i < 33; i++) { q[i * 4] = p[i * 4 + 1]!; q[i * 4 + 1] = p[i * 4 + 2]!; q[i * 4 + 2] = p[i * 4]!; } return q; };
  const bent = (part: number) => { const p = lie(man()); for (const [sh, el, wr] of [[11, 13, 15], [12, 14, 16]]) { const x = p[sh! * 4]!, y = p[sh! * 4 + 1]!, h = rad((part * 95) / 2); p[el! * 4] = x + Math.sin(h) * 280; p[el! * 4 + 1] = y + Math.cos(h) * 280; p[wr! * 4] = x; p[wr! * 4 + 1] = y + Math.cos(h) * 560; } return p; };
  assert.equal(play('pushup', wave(4, bent)).run.n, 4); assert.equal(posed('plank', lie(man()))?.ok, true); assert.ok(play('pushup', wave(3, x => man({ kl: 175 - x * 85 }))).tips.includes('side'));
});
test('nobody there: it says so and counts nothing', () => { const r = poseStep('squat', begin(), [], 5); assert.equal(r.tip, 'all'); assert.equal(MOVES.filter(m => holds(m.id)).length, 5); const p = man(); for (let i = 3; i < p.length; i += 4) p[i] = 10; assert.equal(poseStep('squat', begin(), p, 5).tip, 'all'); });
