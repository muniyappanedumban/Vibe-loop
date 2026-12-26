import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { curveLength, curvePath, curveSpeed } from '../src/lib/speedCurve';
import { endOf, rowOf, typedAt, wordAt, wordsOf } from '../src/lib/movingWords';
import { beatsFor, cutToBeats, tempoBeats } from '../src/lib/beatCuts';

test('the speed line: slow at its place, fast away from it, and the same numbers as on the server', () => {
  const c = { slow: 25, fast: 150, at: 50, w: 16 };
  assert.equal(curveSpeed(c, 0.5), 0.25); assert.equal(curveSpeed(c, 0), 1.5); assert.equal(curveSpeed(c, 1), 1.5);
  assert.ok(Math.abs(curveLength({ ...c, slow: 100, fast: 100 }, 10) - 10) < 1e-9); assert.ok(curveLength(c, 10) > 6.7);
  const py = readFileSync(new URL('../../backend/app/render.py', import.meta.url), 'utf8');
  for (const bit of ['(d - 1.6) / (0.55 - 1.6)', 'k * k * (3 - 2 * k)', 'max(0.05, min(4.0', 'CURVE_STEPS = 24']) assert.ok(py.includes(bit), bit);
  assert.ok(curvePath(c, 100, 40).startsWith('M0.0 25.0L'));
});
test('moving captions: longer words get more time, every word has its turn, the last one stays', () => {
  const w = wordsOf('  You only need one  good loop '); assert.equal(w.length, 6);
  const seen = new Set<number>(); for (let u = 0; u <= 1; u += 0.01) seen.add(wordAt(w, u).i); assert.equal(seen.size, 6);
  assert.deepEqual(wordAt(w, -1).i, 0); assert.deepEqual(wordAt(w, 2), { i: 5, f: 1 }); assert.equal(wordAt([], 0.5).i, 0);
  assert.deepEqual(rowOf(w, 4).map(x => x.w), ['one', 'good', 'loop']); assert.equal(typedAt('வணக்கம்', 1), 'வணக்கம்'); assert.equal(typedAt('abc', 0), '');
  assert.equal(endOf({ text: 'a b', at: 2, until: 4 }, []), 4); assert.equal(endOf({ text: 'a b', at: 2 }, [{ at: 3 }]), 3); assert.equal(endOf({ text: 'a b', at: 2 }, []), 3.5);
});
test('beat cuts: the change starts on a beat, whatever the cut takes', () => {
  assert.deepEqual(beatsFor([0, 1, 2, 3], 'two'), [0, 2]); assert.deepEqual(beatsFor([0, 1, 2], 'half'), [0, 0.5, 1, 1.5, 2]); assert.equal(tempoBeats(120, 2).length, 5);
  const clips = [1, 2, 3].map(() => ({ start: '0', end: '3', dur: 3 })); const beats = tempoBeats(118, 30);
  for (const over of [0, 0.2]) for (const speed of [0.5, 1, 2]) { let t = 0; const out = cutToBeats(clips, speed, beats, over);
    out.slice(0, 2).forEach(c => { t += (Number(c.end) - over) / speed; assert.ok(Math.min(...beats.map(b => Math.abs(b - t))) < 0.03, `${over} ${speed} ${t}`); assert.ok(Number(c.end) >= 3 * over); });
    assert.equal(out[2].end, '3'); }
});
