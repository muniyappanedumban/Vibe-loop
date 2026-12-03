// The quick reactions follow the admin's list (defaults.glow.reactions); a VibeMoji reaction has a picture too (it crashed Flicks).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { quickPicks, reactionMoji } from '../src/lib/vibemoji.ts';

test('quick reactions: what the admin left on, and always the heart', () => {
  const keys = (on?: string[]) => quickPicks(on).map(r => r.key);
  assert.equal(keys().length, 6); assert.deepEqual(keys(['fire', 'gone']), ['heart', 'fire']); assert.deepEqual(keys([]), ['heart']); assert.equal(keys(['heart', 'wow']).length, 6);
});
test('every reaction has a picture', () => { assert.deepEqual(['m42', 'fire', 'gone'].map(reactionMoji), [42, 42, 7]); });
