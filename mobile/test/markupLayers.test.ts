// CALLS_15DEC #12: words and stickers put on a chat photo by hand go to /media/markup as plain layers.
import test from 'node:test';
import assert from 'node:assert/strict';
import { toLayers, HINT, slotAfterDrag } from '../src/lib/touchLayers';

test('hint and empty words are left out; only the fields the server takes are sent', () => {
  const out = toLayers([
    { kind: 'text', value: 'Your text' + HINT, x: 0.5, y: 0.5 },
    { kind: 'text', value: '  ', x: 0.5, y: 0.5 },
    { kind: 'text', value: 'Hi', x: 0.2, y: 0.3, scale: 2, rot: 15, color: '#FFFFFF', outline: true, id: 'a', anim: null },
    { kind: 'emoji', value: '❤', x: 0.7, y: 0.7, scale: 2 },
  ] as any);
  assert.deepEqual(out, [
    { kind: 'text', value: 'Hi', x: 0.2, y: 0.3, scale: 2, rot: 15, color: '#FFFFFF', outline: true },
    { kind: 'emoji', value: '❤', x: 0.7, y: 0.7, scale: 2 },
  ]);
});

test('a dragged photo lands on the nearest place, never outside the row', () => {
  assert.equal(slotAfterDrag(0, 100, 94, 4), 1); assert.equal(slotAfterDrag(2, -200, 94, 4), 0);
  assert.equal(slotAfterDrag(1, 1000, 94, 4), 3); assert.equal(slotAfterDrag(1, 20, 94, 4), 1);
});
