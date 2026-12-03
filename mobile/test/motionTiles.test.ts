import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { tracks } from '../src/lib/motionTiles.ts';
test('a movement becomes ranges of the same length, in the tile’s own size', () => {
  const k = tracks([[1, 1, 0, 0, 0, 1], [0.5, 2, -1, 0.5, 90, 0], [1, 1, 0, 0, 0, 1]], 100);
  assert.deepEqual(k.x, { inputRange: [0, 0.5, 1], outputRange: [0, -100, 0] }); assert.deepEqual(k.y.outputRange, [0, 50, 0]);
  assert.deepEqual(k.turn.outputRange, ['0deg', '90deg', '0deg']); assert.deepEqual(k.opacity.outputRange, [1, 0, 1]);
});
test('strictly OFF', () => { assert.match(readFileSync('src/screens/StudioFx.tsx', 'utf8'), /motionLibrary === true/); });
