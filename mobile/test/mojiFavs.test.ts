import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cleanFavs, MAX_FAVS, MOJIS, toggleMoji } from '../src/lib/mojiFavRules';
import { BUBBLEMOJI } from '../src/chat/bubblemoji';

test('a tap keeps it, newest first; a second tap takes it out; a full list drops nothing by itself', () => {
  assert.deepEqual(toggleMoji([1, 2], 3), [3, 1, 2]); assert.deepEqual(toggleMoji([1, 2], 1), [2]);
  const full = Array.from({ length: MAX_FAVS }, (_, i) => i + 1); assert.deepEqual(toggleMoji(full, 99), full); assert.equal(toggleMoji(full, 1).length, MAX_FAVS - 1);
});
test('what was saved is cleaned: only BubbleMojis that exist, each once', () => { assert.deepEqual(cleanFavs([5, 5, 0, 1001, '7', null, 9]), [5, 9]); assert.deepEqual(cleanFavs('x'), []); assert.equal(BUBBLEMOJI.length, MOJIS); });
test('off unless the server says true', () => { assert.match(readFileSync('src/chat/FavMojis.tsx', 'utf8'), /features\?\.mojiFavs === true/); assert.match(readFileSync('src/chat/screens/Chats.tsx', 'utf8'), /\{(secOn\('moji-favs'\) && )?mojiFavsOn \? <CollapsibleSection/); });
