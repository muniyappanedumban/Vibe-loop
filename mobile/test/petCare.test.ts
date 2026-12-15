import test from 'node:test';
import assert from 'node:assert/strict';
import { guessLine, tabsOf, week, words } from '../src/lib/petCare';
test('a feeling is a guess, and disagreement is said plainly', () => {
  assert.match(guessLine({ mood: 'playful', agree: 2, of: 3 }, 'Bruno'), /^Bruno may be playful\. 2 of 3/); assert.match(guessLine({ mood: null, agree: 0, of: 3 }, 'Bruno'), /^Not sure/); assert.match(guessLine({ mood: null, agree: 0, of: 1 }, 'Bruno'), /Add another/);
});
test('the week counts only the last 7 days, and parts that are off have no tab', () => {
  const now = 1e12, d = 86_400_000; assert.deepEqual(week([{ mood: 'calm', at: now - 8 * d }, { mood: 'sad', at: now - d }, { mood: 'happy', at: now - d }, { mood: 'happy', at: now }], now), [['happy', 2], ['sad', 1]]);
  assert.deepEqual(tabsOf({ mood: true, health: false, food: true, raji: false }), ['mood', 'food']); assert.equal(words('short_high'), 'Short high');
});
