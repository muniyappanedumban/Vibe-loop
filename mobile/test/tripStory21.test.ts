import test from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/screens/TripStory.tsx', import.meta.url), 'utf8');
test('flight bends each leg into an arc; others are straight lines', () => {
  assert.match(src, /arc \? .*|if \(!arc\) return `L/); assert.match(src, /flight: \{[^}]*arc: true/);
});
test('ten ways of travelling, each with its own look', () => {
  assert.equal((src.match(/word: '/g) || []).length, 10);
});
test('the maker opens only behind routeStory and posts through the server', () => {
  assert.match(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8'), /needs\('routeStory', TripStory\)/);
  assert.match(src, /'\/me\/route-story'/); assert.match(src, /'\/me\/route-story\/preview'/);
});
test('twelve story cards, all admin-listed', () => {
  const keys = (src.match(/CARD_WORDS: Record<string, string> = \{([^}]*)\}/)![1].match(/(\w+):/g) || []).length; assert.equal(keys, 12);
  assert.match(readFileSync(new URL('../../backend/app/user_app.py', import.meta.url), 'utf8'), /defaults\.travel\.routeCards/);
});
