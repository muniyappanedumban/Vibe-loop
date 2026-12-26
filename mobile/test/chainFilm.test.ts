// The chain film ring (features.chainFilm) and the loop read mark (features.msgMarksLoop), both OFF.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PIECES, firsts, ringPiece } from '../src/engines/chainRules.ts';
import { allowedMarks, markStyle } from '../src/lib/statusMarks.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('the pieces fill one ring in order, with a gap, and never overlap', () => {
  for (let n = 1; n <= PIECES; n++) { let end = 0; for (let i = 0; i < n; i++) { const p = ringPiece(i, n, 264); assert.ok(p.on > 5 && p.from >= end - 1e-9, `${i}/${n}`); end = p.from + p.on; } assert.ok(end <= 264 + 1e-9); }
  assert.deepEqual(ringPiece(0, 1, 264), { from: 0, on: 264 });
});
test('one face per person, at their first part; my own parts count as one', () => {
  assert.deepEqual(firsts([{ by: 'u1', user: { id: 'u1' } }, { by: 'me' }, { by: 'u1', user: { id: 'u1' } }, { by: 'u2', user: { id: 'u2' } }, { by: 'me', user: { id: 'x' } }]), [0, 1, 3]);
});
test('the player keeps its own clock; the ring only holds, repeats and jumps', () => {
  const c = src('screens/Chains.tsx'); assert.match(c, /const ring = useSwitch\('chainFilm'\)/); assert.match(c, /runs=\{!held\}/); assert.match(c, /\{ring \? <ChainRing/);
  assert.doesNotMatch(src('engines/ChainRing.tsx'), /setInterval|setTimeout|call\(/);
});
test('the loop mark is one more style: only when staff allow it', () => {
  assert.deepEqual(allowedMarks({ msgMarks: true, msgMarksLoop: true }), ['loop']); assert.equal(markStyle({ msgMarks: true, msgMarksLoop: true }, null), 'loop'); assert.equal(markStyle({ msgMarksLoop: true }, 'loop'), 'ticks');
});
