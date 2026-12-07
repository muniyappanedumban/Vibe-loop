import test from 'node:test';
import assert from 'node:assert/strict';
import { boardWidth } from '../src/lib/boardFit.ts';

test('a board leaves room for the buttons under it', () => {
  for (const [w, h] of [[390, 844], [360, 640], [412, 915]]) { const rest = 300, W = boardWidth(w, h - rest, 360, 1.5); assert.ok(W * 1.5 + rest <= h, `${w}x${h}`); assert.ok(W >= 200); }
  assert.equal(boardWidth(390, 2000, 360, 1.5), 358); assert.equal(boardWidth(600, 2000, 360, 1.5), 360); assert.equal(boardWidth(390, 10, 360, 1.5), 160);
});
