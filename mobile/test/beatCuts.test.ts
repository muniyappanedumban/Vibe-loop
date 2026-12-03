import test from 'node:test';
import assert from 'node:assert/strict';
import { cutToBeats } from '../src/lib/beatCuts.ts';
const c = (start: number, end: number | '', dur = 10) => ({ start: String(start), end: String(end), dur });
const beats = Array.from({ length: 40 }, (_, i) => i * 0.5);
/** When each clip but the last ends, in seconds of music. */
const cuts = (xs: { start: string; end: string }[], speed = 1) => { let t = 0; return xs.slice(0, -1).map(x => (t += (Number(x.end) - Number(x.start)) / speed)); };
test('every cut lands on a beat, and the last clip is left alone', () => {
  const out = cutToBeats([c(0, 2.3), c(1, 2.9), c(0, 3.3)], 1, beats); assert.deepEqual(out.map(x => x.end), ['2', '2.5', '3.3']); assert.deepEqual(cuts(out), [2, 3.5]);
  assert.deepEqual(cutToBeats(out, 1, beats), out);
});
test('speed counts, rounding doesn’t add up, and nothing gets longer', () => {
  for (const speed of [0.5, 1, 1.5, 2]) { const b = Array.from({ length: 90 }, (_, i) => i * 0.47), inn = Array.from({ length: 9 }, (_, i) => c(i / 3, i / 3 + 2.71)), out = cutToBeats(inn, speed, b);
    for (const t of cuts(out, speed)) assert.ok(b.some(x => Math.abs(x - t) < 0.02), `${speed}: ${t}`); out.forEach((x, i) => assert.ok(Number(x.end) <= Number(inn[i].end))); }
});
test('no beat inside a clip, no beats at all, or a clip of unknown length: kept as it was', () => {
  const xs = [c(0, 0.4), c(0, 2)]; assert.deepEqual(cutToBeats(xs, 1, beats), xs); assert.deepEqual(cutToBeats([c(0, 2.3), c(0, 2)], 1, []), [c(0, 2.3), c(0, 2)]);
  const u = [c(0, '', 0), c(0, 2.3), c(0, 2)]; assert.deepEqual(cutToBeats(u, 1, beats), u);
});
